from __future__ import annotations

import copy
import json
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import delivery_tools  # noqa: E402
from effect_guard import EffectGuard  # noqa: E402
from test_delivery_tools import FakeGitHub  # noqa: E402


class FakeDelivery:
    def __init__(self, result):
        self.result = result

    def run(self):
        if isinstance(self.result, BaseException):
            raise self.result
        return copy.deepcopy(self.result)


class DeliveryFactory:
    def __init__(self, results):
        self.results = list(results)
        self.specs = []

    def __call__(self, spec):
        self.specs.append(spec)
        if not self.results:
            raise AssertionError("delivery adapter was invoked unexpectedly")
        return FakeDelivery(self.results.pop(0))


def delivery_result(status="complete", *, reason_code=None, summary=None, pr_url=None, effect_state=None):
    return {
        "status": status,
        "effect_state": effect_state or ("settled" if status in {"complete", "pending"} else "not-applied"),
        "reason_code": reason_code,
        "summary": summary or f"delivery {status}",
        "pr_url": pr_url,
        "head_sha": "a" * 40,
        "checked_head_sha": "a" * 40 if status == "complete" else None,
    }


class EffectGuardTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.journal = self.root / "state" / "effects.sqlite"
        self.registry = self.root / "shared" / "targets.sqlite"

    def tearDown(self):
        self.temporary.cleanup()

    def effect(self, repository="github.com/example/api", branch="feat/task", fingerprint="1" * 64):
        slug = repository.rsplit("/", 1)[-1]
        return {
            "kind": "github-pull-request",
            "change_set": "archive-filter",
            "delivery": {
                "repository": repository,
                "remote": "origin",
                "worktree": str(self.root / slug),
                "baseline": "b" * 40,
                "base_branch": "main",
                "branch": branch,
                "task_files": ["src/change.py", "tests/test_change.py"],
                "expected_fingerprint": fingerprint,
                "local_validation_status": "passed",
                "local_validation_summary": "Archive filter returned only archived items; unit tests passed.",
                "ui_evidence": {"non_ui_reason": "Only changes the CLI archive filter."},
                "commit_message": "Implement change",
                "pr_title": "Implement change",
                "pr_body": "Implements and verifies the requested behavior.",
                "git_write_timeout_seconds": 60,
                "check_timeout_seconds": 0,
            },
        }

    def real_delivery(self, name):
        repository = self.root / name
        repository.mkdir()

        def git(*args):
            return subprocess.check_output(
                ["git", *args],
                cwd=repository,
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()

        git("init", "-q", "-b", "main")
        git("config", "user.name", "Tests")
        git("config", "user.email", "tests@example.test")
        (repository / "README.md").write_text("baseline\n")
        git("add", "README.md")
        git("commit", "-qm", "initial")
        baseline = git("rev-parse", "HEAD")
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        git("remote", "add", "origin", "git@github.com:example/task.git")
        git("push", "-q", str(remote), "main")
        git("switch", "-qc", "feat/test")
        (repository / "feature.txt").write_text("implemented\n")

        forge = FakeGitHub(repository)
        guard = EffectGuard(
            self.journal,
            registry=self.registry,
            delivery_factory=lambda spec: delivery_tools.Delivery(spec, run_process=forge),
        )
        effect = {
            "kind": "github-pull-request",
            "delivery": {
                "repository": "github.com/example/task",
                "remote": "origin",
                "worktree": str(repository),
                "baseline": baseline,
                "base_branch": "main",
                "branch": "feat/test",
                "task_files": ["feature.txt"],
                "expected_fingerprint": delivery_tools.content_fingerprint(repository),
                "local_validation_status": "passed",
                "local_validation_summary": "Read feature.txt: implemented.",
                "ui_evidence": {"non_ui_reason": "Only changes feature.txt."},
                "commit_message": "feat: implement task",
                "pr_title": "Implement task",
                "pr_body": "Tested change.",
                "check_timeout_seconds": 0,
            },
        }
        return repository, git, forge, guard, effect

    def capture(self, repository, *args, success=True):
        result = subprocess.run([sys.executable, str(SCRIPTS / "effect_guard.py"), *args,
                                 "--journal", str(self.journal), str(repository)], capture_output=True, text=True)
        if success:
            self.assertEqual(0, result.returncode, result.stderr)
            return result.stdout.strip()
        self.assertNotEqual(0, result.returncode)
        self.assertNotIn("Traceback", result.stderr)

    def test_non_ui_requires_a_reason_and_checks_actual_changes(self):
        repository, git, forge, guard, effect = self.real_delivery("non-ui")
        delivery = effect["delivery"]
        for invalid in (False, None, 0, {}, {"non_ui_reason": "  "}, {"non_ui_reason": True}):
            delivery["ui_evidence"] = invalid
            self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        delivery["ui_evidence"] = {"non_ui_reason": "Only changes the CLI."}
        for path in ("index.html", "app.CSS", "Panel.tsx", "components/card.js", "Page.vue"):
            with self.subTest(path=path):
                file = repository / path
                file.parent.mkdir(exist_ok=True)
                file.write_text("changed\n")
                delivery.update(task_files=["feature.txt", path], expected_fingerprint=delivery_tools.content_fingerprint(repository))
                self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
                file.unlink()
        self.assertEqual(delivery["baseline"], git("rev-parse", "HEAD"))
        self.assertIsNone(forge.pr)

    def test_follow_up_cannot_hide_ui_by_advancing_the_baseline(self):
        repository, git, forge, guard, effect = self.real_delivery("narrow-baseline")
        (repository / "index.html").write_text("<p>Orders</p>")
        git("add", "index.html")
        git("commit", "-qm", "Add orders screen")
        ui_head = git("rev-parse", "HEAD")
        git("push", "-q", str(forge.remote), "feat/test")
        delivery = effect["delivery"]
        delivery.update(baseline=ui_head, expected_fingerprint=delivery_tools.content_fingerprint(repository))
        delivery["task_files"].append("index.html")
        self.assertEqual("baseline-mismatch", guard.ensure(effect)["reason_code"])
        delivery["baseline"] = git("rev-parse", "main")
        self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        self.assertEqual(ui_head, git("rev-parse", "HEAD"))
        self.assertEqual(ui_head, git("ls-remote", str(forge.remote), "refs/heads/feat/test").split()[0])
        self.assertIsNone(forge.pr)

    def test_follow_up_cannot_switch_the_existing_pr_base_before_push(self):
        repository, git, forge, guard, effect = self.real_delivery("changed-base")
        self.assertEqual("complete", guard.ensure(effect)["status"])
        head = git("rev-parse", "HEAD")
        git("push", "-q", str(forge.remote), "HEAD:refs/heads/other")
        (repository / "feature.txt").write_text("follow-up\n")
        effect["delivery"].update(base_branch="other", baseline=head,
                                  expected_fingerprint=delivery_tools.content_fingerprint(repository))
        self.assertEqual("unexpected-pr-identity", guard.ensure(effect)["reason_code"])
        self.assertEqual(head, git("rev-parse", "HEAD"))
        self.assertEqual(head, git("ls-remote", str(forge.remote), "refs/heads/feat/test").split()[0])

    def test_ui_delivery_requires_screenshots_and_video_for_each_revision(self):
        repository, git, forge, guard, effect = self.real_delivery("ui")
        delivery = effect["delivery"]
        (repository / "index.html").write_text("<p>Orders</p>")
        delivery["task_files"].append("index.html")
        delivery["expected_fingerprint"] = delivery_tools.content_fingerprint(repository)
        del delivery["ui_evidence"]
        self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])

        screenshot = self.root / "orders.png"
        video = self.root / "search.mp4"
        seal = ["seal-ui", "--screenshot", str(screenshot), "--video", str(video)]
        self.assertEqual(delivery["expected_fingerprint"], self.capture(repository, "begin-ui"))
        ffmpeg = ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=size=64x48:rate=5"]
        subprocess.run([*ffmpeg, "-frames:v", "1", "-threads", "1", str(screenshot)], check=True)
        for invalid in (b"", screenshot.read_bytes(), b"\x00\x00\x00\x20ftypisom\x00\x00\x02\x00"):
            video.write_bytes(invalid)
            self.capture(repository, *seal, success=False)
        subprocess.run([*ffmpeg, "-frames:v", "1", "-c:v", "mpeg4", str(video)], check=True)
        self.capture(repository, *seal, success=False)
        subprocess.run([*ffmpeg, "-frames:v", "5", "-c:v", "mpeg4", str(video)], check=True)
        image = screenshot.read_bytes()
        screenshot.write_bytes(image[:16])
        self.capture(repository, *seal, success=False)
        screenshot.write_bytes(image)
        evidence = json.loads(self.capture(repository, *seal))
        for invalid in ({"manifest": "a" * 64}, evidence | {"non_ui_reason": "CLI"},
                        {"fingerprint": delivery["expected_fingerprint"], "screenshots": [str(screenshot)], "video": str(video)}):
            delivery["ui_evidence"] = invalid
            self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        delivery["ui_evidence"] = evidence
        screenshot.unlink()
        self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        screenshot.write_bytes(image + b"changed")
        self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        screenshot.write_bytes(image)

        self.assertEqual(delivery["baseline"], git("rev-parse", "HEAD"))
        self.assertEqual("", git("ls-remote", str(forge.remote), "refs/heads/feat/test"))
        self.assertIsNone(forge.pr)
        published = guard.ensure(effect)
        self.assertEqual("complete", published["status"], published)
        self.assertNotIn(str(self.root), forge.pr["body"])
        self.assertEqual(published, guard.ensure(effect))

        (repository / "feature.txt").write_text("review fix\n")
        delivery["expected_fingerprint"] = delivery_tools.content_fingerprint(repository)
        self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        self.capture(repository, *seal, success=False)
        self.capture(repository, "begin-ui")
        self.capture(repository, *seal, success=False)
        screenshot.touch()
        video.touch()
        self.capture(repository, *seal, success=False)
        fresh = self.root / "fresh.png"
        subprocess.run([*ffmpeg, "-vf", "hflip", "-frames:v", "1", "-threads", "1", str(fresh)], check=True)
        new_seal = ["seal-ui", "--screenshot", str(fresh), "--video", str(video)]
        self.capture(repository, *new_seal, success=False)
        subprocess.run([*ffmpeg, "-frames:v", "8", "-c:v", "mpeg4", str(video)], check=True)
        self.capture(repository, *seal, success=False)
        self.capture(repository, *new_seal, "--screenshot", str(screenshot), success=False)
        delivery["ui_evidence"] = {"non_ui_reason": "Just the review fix."}
        self.assertEqual("ui-evidence-required", guard.ensure(effect)["reason_code"])
        self.assertEqual(published["receipt"]["head_sha"], git("ls-remote", str(forge.remote), "refs/heads/feat/test").split()[0])
        delivery["ui_evidence"] = json.loads(self.capture(repository, *new_seal))
        self.assertEqual("complete", guard.ensure(effect)["status"])
        self.assertEqual(1, forge.create_count)

    def test_publication_requires_passing_evidence_for_the_current_content(self):
        repository, git, forge, guard, effect = self.real_delivery("pre-push")
        proposal = copy.deepcopy(effect)
        delivery = proposal["delivery"]
        del delivery["local_validation_status"], delivery["local_validation_summary"]
        for evidence in (
            {},
            {"local_validation_status": "failed", "local_validation_summary": "Tests failed"},
            {"local_validation_status": "inconclusive", "local_validation_summary": "No service"},
            {"local_validation_status": "passed", "local_validation_summary": "  "},
            {"local_validation_status": "passed"},
            {"local_validation_summary": "Tests ran"},
        ):
            with self.subTest(evidence=evidence):
                result = guard.ensure(proposal | {"delivery": delivery | evidence})
                self.assertEqual("stopped", result["status"])
                self.assertEqual("local-verification-required", result["reason_code"])

        (repository / "feature.txt").write_text("revised\n")
        self.assertEqual("validated-content-changed", guard.ensure(effect)["reason_code"])
        self.assertEqual(effect["delivery"]["baseline"], git("rev-parse", "HEAD"))
        self.assertEqual("?? feature.txt", git("status", "--porcelain"))
        self.assertEqual("", git("ls-remote", str(forge.remote), "refs/heads/feat/test"))
        self.assertIsNone(forge.pr)

        self.assertEqual("revised\n", (repository / "feature.txt").read_text())
        effect["delivery"]["expected_fingerprint"] = delivery_tools.content_fingerprint(repository)
        effect["delivery"]["local_validation_summary"] = "Read feature.txt: revised."
        self.assertEqual("complete", guard.ensure(effect)["status"])
        self.assertEqual(git("rev-parse", "HEAD"), git("ls-remote", str(forge.remote), "refs/heads/feat/test").split()[0])

    def test_completed_effect_is_returned_without_repeating_the_adapter(self):
        factory = DeliveryFactory([delivery_result(pr_url="https://github.com/example/api/pull/1")])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        first = guard.ensure(self.effect())
        second = guard.ensure(self.effect())

        self.assertEqual("complete", first["status"])
        self.assertEqual(first, second)
        self.assertEqual(1, len(factory.specs))
        self.assertEqual(first, guard.inspect(first["effect_id"]))

    def test_runtime_fields_do_not_change_effect_identity(self):
        factory = DeliveryFactory([delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        first_effect = self.effect()
        second_effect = copy.deepcopy(first_effect)
        second_effect["delivery"]["check_timeout_seconds"] = 120
        second_effect["delivery"]["git_write_timeout_seconds"] = 300

        first = guard.ensure(first_effect)
        second = guard.ensure(second_effect)

        self.assertEqual(first["effect_id"], second["effect_id"])
        self.assertEqual(1, len(factory.specs))

    def test_task_file_order_does_not_change_effect_identity(self):
        factory = DeliveryFactory([delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        reordered = self.effect()
        reordered["delivery"]["task_files"].reverse()

        first = guard.ensure(self.effect())
        second = guard.ensure(reordered)

        self.assertEqual(first["effect_id"], second["effect_id"])
        self.assertEqual(1, len(factory.specs))

    def test_exact_approval_is_required_before_intent_or_adapter_execution(self):
        effect = self.effect()
        effect["approval_required"] = True
        factory = DeliveryFactory([delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        decision = guard.ensure(effect)
        unknown = guard.inspect(decision["effect_id"])
        rejected = guard.ensure(
            effect,
            approval={"proposal_digest": "0" * 64, "actor": "user", "text": "approve"},
        )
        completed = guard.ensure(
            effect,
            approval={
                "proposal_digest": decision["proposal_digest"],
                "actor": "user",
                "text": "Approve publication of this exact change.",
            },
        )

        self.assertEqual("decision-required", decision["status"])
        self.assertEqual("unknown-effect", unknown["reason_code"])
        self.assertEqual("invalid-effect", rejected["reason_code"])
        self.assertEqual("complete", completed["status"])
        self.assertEqual(1, len(factory.specs))

    def test_a_recorded_approval_cannot_be_replaced_on_a_later_attempt(self):
        effect = self.effect()
        effect["approval_required"] = True
        factory = DeliveryFactory([
            delivery_result("pending", reason_code="required-ci-pending"),
            delivery_result(),
        ])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        decision = guard.ensure(effect)
        first_approval = {
            "proposal_digest": decision["proposal_digest"],
            "actor": "user-a",
            "text": "Approve this proposal.",
        }
        different_approval = {
            "proposal_digest": decision["proposal_digest"],
            "actor": "user-b",
            "text": "I also approve it.",
        }

        pending = guard.ensure(effect, approval=first_approval)
        mismatch = guard.ensure(effect, approval=different_approval)
        replacement = self.effect(fingerprint="2" * 64)
        replacement["approval_required"] = True
        replacement_decision = guard.ensure(replacement)
        replacement_result = guard.ensure(
            replacement,
            approval={
                "proposal_digest": replacement_decision["proposal_digest"],
                "actor": "user-a",
                "text": "Approve the revised proposal.",
            },
        )

        self.assertEqual("pending", pending["status"])
        self.assertEqual("authorization-mismatch", mismatch["reason_code"])
        self.assertEqual("complete", replacement_result["status"])
        self.assertEqual(2, len(factory.specs))

    def test_recorded_approval_authorizes_retry_and_completed_receipt_replay(self):
        effect = self.effect()
        effect["approval_required"] = True
        factory = DeliveryFactory([
            delivery_result("pending", reason_code="required-ci-pending"),
            delivery_result("complete", pr_url="https://github.com/example/api/pull/1"),
        ])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        decision = guard.ensure(effect)

        pending = guard.ensure(
            effect,
            approval={
                "proposal_digest": decision["proposal_digest"],
                "actor": "user",
                "text": "Approve publication of this exact change.",
            },
        )
        completed = guard.ensure(effect)
        replayed = guard.ensure(effect)

        self.assertEqual("pending", pending["status"])
        self.assertEqual("complete", completed["status"])
        self.assertEqual(completed, replayed)
        self.assertEqual(2, len(factory.specs))

    def test_pending_effect_is_reobserved_until_complete(self):
        factory = DeliveryFactory([
            delivery_result("pending", reason_code="required-ci-pending"),
            delivery_result("complete", pr_url="https://github.com/example/api/pull/1"),
        ])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        pending = guard.ensure(self.effect())
        completed = guard.ensure(self.effect())

        self.assertEqual("pending", pending["status"])
        self.assertEqual("complete", completed["status"])
        self.assertEqual(2, len(factory.specs))

    def test_crash_leaves_indeterminate_intent_and_identical_retry_reconciles(self):
        factory = DeliveryFactory([KeyboardInterrupt(), delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        with self.assertRaises(KeyboardInterrupt):
            guard.ensure(self.effect())
        effect_id = EffectGuard._normalise(self.effect())[1]
        observed = guard.inspect(effect_id)
        completed = guard.ensure(self.effect())

        self.assertEqual("pending", observed["status"])
        self.assertEqual("effect-outcome-indeterminate", observed["reason_code"])
        self.assertEqual(EffectGuard._normalise(self.effect())[0], observed["proposal"])
        self.assertEqual("complete", completed["status"])

    def test_real_delivery_adapter_adopts_pr_created_before_a_crash(self):
        repository = self.root / "real-repository"
        repository.mkdir()

        def git(*args):
            return subprocess.check_output(
                ["git", *args],
                cwd=repository,
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()

        git("init", "-q", "-b", "main")
        git("config", "user.name", "Tests")
        git("config", "user.email", "tests@example.test")
        (repository / "README.md").write_text("baseline\n")
        git("add", "README.md")
        git("commit", "-qm", "initial")
        baseline = git("rev-parse", "HEAD")
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        git("remote", "add", "origin", "git@github.com:example/task.git")
        git("push", "-q", str(remote), "main")
        git("switch", "-qc", "feat/test")
        (repository / "feature.txt").write_text("implemented\n")

        forge = FakeGitHub(repository)
        forge.crash_after = "pr-create"
        guard = EffectGuard(
            self.journal,
            registry=self.registry,
            delivery_factory=lambda spec: delivery_tools.Delivery(spec, run_process=forge),
        )
        effect = {
            "kind": "github-pull-request",
            "delivery": {
                "repository": "github.com/example/task",
                "remote": "origin",
                "worktree": str(repository),
                "baseline": baseline,
                "base_branch": "main",
                "branch": "feat/test",
                "task_files": ["feature.txt"],
                "expected_fingerprint": delivery_tools.content_fingerprint(repository),
                "local_validation_status": "passed",
                "local_validation_summary": "Read feature.txt: implemented.",
                "ui_evidence": {"non_ui_reason": "Only changes feature.txt."},
                "commit_message": "feat: implement task",
                "pr_title": "Implement task",
                "pr_body": "Tested change.",
                "check_timeout_seconds": 0,
            },
        }

        with self.assertRaises(KeyboardInterrupt):
            guard.ensure(effect)
        effect_id = EffectGuard._normalise(effect)[1]
        self.assertEqual("pending", guard.inspect(effect_id)["status"])

        recovered = guard.ensure(effect)

        self.assertEqual("complete", recovered["status"], recovered)
        self.assertEqual(1, forge.create_count)

    def test_real_delivery_keeps_target_claim_when_pr_observation_is_malformed(self):
        repository = self.root / "malformed-observation-repository"
        repository.mkdir()

        def git(*args):
            return subprocess.check_output(
                ["git", *args],
                cwd=repository,
                text=True,
                stderr=subprocess.DEVNULL,
            ).strip()

        git("init", "-q", "-b", "main")
        git("config", "user.name", "Tests")
        git("config", "user.email", "tests@example.test")
        (repository / "README.md").write_text("baseline\n")
        git("add", "README.md")
        git("commit", "-qm", "initial")
        baseline = git("rev-parse", "HEAD")
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
        git("remote", "add", "origin", "git@github.com:example/task.git")
        git("push", "-q", str(remote), "main")
        git("switch", "-qc", "feat/test")
        (repository / "feature.txt").write_text("implemented\n")

        forge = FakeGitHub(repository)
        malformed = True

        def run_process(command, cwd, timeout):
            result = forge(command, cwd, timeout)
            if malformed and command[:3] == ["gh", "pr", "view"] and forge.create_count:
                return subprocess.CompletedProcess(command, 0, "not-json", "")
            return result

        guard = EffectGuard(
            self.journal,
            registry=self.registry,
            delivery_factory=lambda spec: delivery_tools.Delivery(spec, run_process=run_process),
        )
        effect = {
            "kind": "github-pull-request",
            "delivery": {
                "repository": "github.com/example/task",
                "remote": "origin",
                "worktree": str(repository),
                "baseline": baseline,
                "base_branch": "main",
                "branch": "feat/test",
                "task_files": ["feature.txt"],
                "expected_fingerprint": delivery_tools.content_fingerprint(repository),
                "local_validation_status": "passed",
                "local_validation_summary": "Read feature.txt: implemented.",
                "ui_evidence": {"non_ui_reason": "Only changes feature.txt."},
                "commit_message": "feat: implement task",
                "pr_title": "Implement task",
                "pr_body": "Tested change.",
                "check_timeout_seconds": 0,
            },
        }

        uncertain = guard.ensure(effect)
        revised = copy.deepcopy(effect)
        revised["delivery"]["pr_title"] = "Revised task"
        conflict = guard.ensure(revised)
        with sqlite3.connect(self.registry) as connection:
            claims = connection.execute("SELECT COUNT(*) FROM target_claims").fetchone()[0]

        self.assertEqual("pending", uncertain["status"])
        self.assertEqual("effect-outcome-indeterminate", uncertain["reason_code"])
        self.assertEqual("target-conflict", conflict["reason_code"])
        self.assertEqual(1, claims)
        self.assertEqual(1, forge.create_count)

        malformed = False
        recovered = guard.ensure(effect)

        self.assertEqual("complete", recovered["status"], recovered)
        self.assertEqual(1, forge.create_count)

    def test_indeterminate_effect_blocks_a_different_effect_on_the_same_target(self):
        factory = DeliveryFactory([KeyboardInterrupt(), delivery_result(), delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        original = self.effect(fingerprint="1" * 64)
        replacement = self.effect(fingerprint="2" * 64)

        with self.assertRaises(KeyboardInterrupt):
            guard.ensure(original)
        conflict = guard.ensure(replacement)
        recovered = guard.ensure(original)
        replacement_after_recovery = guard.ensure(replacement)

        self.assertEqual("target-conflict", conflict["reason_code"])
        self.assertEqual("complete", recovered["status"])
        self.assertEqual("complete", replacement_after_recovery["status"])

    def test_settled_indeterminate_observation_still_blocks_a_revised_effect(self):
        factory = DeliveryFactory([
            delivery_result(
                "blocked",
                reason_code="indeterminate-delivery-evidence",
                effect_state="indeterminate",
            ),
            delivery_result(),
            delivery_result(),
        ])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        original = self.effect(fingerprint="1" * 64)
        replacement = self.effect(fingerprint="2" * 64)

        uncertain = guard.ensure(original)
        conflict = guard.ensure(replacement)
        recovered = guard.ensure(original)
        replacement_after_recovery = guard.ensure(replacement)

        self.assertEqual("pending", uncertain["status"])
        self.assertEqual("effect-outcome-indeterminate", uncertain["reason_code"])
        self.assertEqual("target-conflict", conflict["reason_code"])
        self.assertEqual("complete", recovered["status"])
        self.assertEqual("complete", replacement_after_recovery["status"])

    def test_unexpected_adapter_error_is_a_durable_indeterminate_outcome(self):
        factory = DeliveryFactory([RuntimeError("adapter failed"), delivery_result(), delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        original = self.effect(fingerprint="1" * 64)
        replacement = self.effect(fingerprint="2" * 64)

        uncertain = guard.ensure(original)
        conflict = guard.ensure(replacement)
        recovered = guard.ensure(original)

        self.assertEqual("pending", uncertain["status"])
        self.assertEqual("effect-outcome-indeterminate", uncertain["reason_code"])
        self.assertEqual("target-conflict", conflict["reason_code"])
        self.assertEqual("complete", recovered["status"])

    def test_shared_registry_blocks_the_same_target_across_task_journals(self):
        first_factory = DeliveryFactory([KeyboardInterrupt(), delivery_result()])
        second_factory = DeliveryFactory([delivery_result()])
        first = EffectGuard(
            self.root / "task-a" / "effects.sqlite",
            registry=self.registry,
            delivery_factory=first_factory,
        )
        second = EffectGuard(
            self.root / "task-b" / "effects.sqlite",
            registry=self.registry,
            delivery_factory=second_factory,
        )
        original = self.effect(fingerprint="1" * 64)
        replacement = self.effect(fingerprint="2" * 64)

        with self.assertRaises(KeyboardInterrupt):
            first.ensure(original)
        conflict = second.ensure(replacement)
        recovered = first.ensure(original)
        completed = second.ensure(replacement)

        self.assertEqual("target-conflict", conflict["reason_code"])
        self.assertEqual(EffectGuard._normalise(original)[1], conflict["blocking_effect_id"])
        self.assertEqual(str(first.journal), conflict["blocking_journal"])
        self.assertEqual("complete", recovered["status"])
        self.assertEqual("complete", completed["status"])

    def test_concurrent_identical_call_is_stopped_before_adapter_execution(self):
        started = threading.Event()
        release = threading.Event()
        results = []
        test_case = self

        class BlockingFactory:
            calls = 0

            def __call__(self, spec):
                del spec
                self.calls += 1

                class Delivery:
                    @staticmethod
                    def run():
                        started.set()
                        test_case.assertTrue(release.wait(5))
                        return delivery_result()

                return Delivery()

        factory = BlockingFactory()
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        thread = threading.Thread(target=lambda: results.append(guard.ensure(self.effect())))
        thread.start()
        self.assertTrue(started.wait(5))

        concurrent = guard.ensure(self.effect())
        release.set()
        thread.join(5)

        self.assertFalse(thread.is_alive())
        self.assertEqual("target-busy", concurrent["reason_code"])
        self.assertEqual("complete", results[0]["status"])
        self.assertEqual(1, factory.calls)

    def test_settled_failure_releases_target_for_a_revised_effect(self):
        factory = DeliveryFactory([
            delivery_result("blocked", reason_code="validated-content-changed"),
            delivery_result(),
        ])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        stopped = guard.ensure(self.effect(fingerprint="1" * 64))
        revised = guard.ensure(self.effect(fingerprint="2" * 64))

        self.assertEqual("stopped", stopped["status"])
        self.assertEqual("complete", revised["status"])

    def test_red_ci_fix_is_published_to_the_same_pr_after_the_failure_settles(self):
        repository, git, forge, guard, effect = self.real_delivery("red-ci-repository")
        forge.check_state = "failure"

        red = guard.ensure(effect)
        settled = guard.ensure(effect)
        (repository / "feature.txt").write_text("implemented and fixed\n")
        (repository / "regression.txt").write_text("covers the failure\n")
        forge.check_state = "success"
        fix = copy.deepcopy(effect)
        fix["delivery"]["task_files"].append("regression.txt")
        fix["delivery"]["expected_fingerprint"] = delivery_tools.content_fingerprint(repository)
        fix["delivery"]["commit_message"] = "fix: repair the failing check"
        fix["delivery"]["local_validation_status"] = "failed"
        fix["delivery"]["local_validation_summary"] = "Regression still fails."
        self.assertEqual("local-verification-required", guard.ensure(fix)["reason_code"])
        self.assertEqual(red["receipt"]["head_sha"], git("ls-remote", str(forge.remote), "refs/heads/feat/test").split()[0])
        fix["delivery"]["local_validation_status"] = "passed"
        fix["delivery"]["local_validation_summary"] = "Read feature.txt: implemented and fixed."
        fixed = guard.ensure(fix)

        self.assertEqual("effect-outcome-indeterminate", red["reason_code"])
        self.assertEqual("required-ci-failed", settled["reason_code"])
        self.assertEqual("stopped", settled["status"])
        self.assertEqual("complete", fixed["status"], fixed)
        self.assertEqual(1, forge.create_count)
        self.assertEqual(red["receipt"]["head_sha"], git("rev-parse", "HEAD~1"))
        self.assertEqual(git("rev-parse", "HEAD"), fixed["receipt"]["pushed_head_sha"])

    def test_base_merge_is_published_with_the_merged_base_as_baseline(self):
        repository, git, forge, guard, effect = self.real_delivery("base-merge-repository")
        published = guard.ensure(effect)
        git("switch", "-q", "main")
        (repository / "README.md").write_text("base moved on\n")
        git("commit", "-qam", "advance base")
        base = git("rev-parse", "HEAD")
        git("push", "-q", str(forge.remote), "main")
        git("switch", "-q", "feat/test")
        git("merge", "-q", "--no-edit", "main")
        stale = copy.deepcopy(effect)
        stale["delivery"]["expected_fingerprint"] = delivery_tools.content_fingerprint(repository)
        stale["delivery"]["commit_message"] = "Merge main into feat/test"
        merged = copy.deepcopy(stale)
        merged["delivery"]["baseline"] = base

        refused = guard.ensure(stale)
        updated = guard.ensure(merged)

        self.assertEqual("complete", published["status"], published)
        self.assertEqual("baseline-mismatch", refused["reason_code"])
        self.assertEqual("complete", updated["status"], updated)
        self.assertEqual(1, forge.create_count)
        self.assertEqual(base, git("rev-parse", "HEAD^2"))
        self.assertEqual(git("rev-parse", "HEAD"), updated["receipt"]["pushed_head_sha"])

    def test_multi_repository_change_set_settles_each_repository_independently(self):
        factory = DeliveryFactory([
            delivery_result("complete", pr_url="https://github.com/example/api/pull/1"),
            delivery_result("blocked", reason_code="permission-denied"),
        ])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        api = guard.ensure(self.effect(repository="github.com/example/api", branch="feat/api"))
        web = guard.ensure(self.effect(repository="github.com/example/web", branch="feat/web"))

        self.assertEqual("complete", api["status"])
        self.assertEqual("stopped", web["status"])
        self.assertNotEqual(api["effect_id"], web["effect_id"])
        self.assertEqual("complete", guard.inspect(api["effect_id"])["status"])
        self.assertEqual("stopped", guard.inspect(web["effect_id"])["status"])

    def test_guard_owns_runtime_evidence_locations(self):
        factory = DeliveryFactory([delivery_result()])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)
        effect = self.effect()
        effect["delivery"].update(
            log_dir="/untrusted/logs",
            run_id="caller-controlled",
            pr_intent_path="/untrusted/intent.json",
        )

        result = guard.ensure(effect)

        spec = factory.specs[0]
        self.assertEqual(result["effect_id"], spec["run_id"])
        self.assertTrue(Path(spec["log_dir"]).is_relative_to(self.journal.parent))
        self.assertTrue(Path(spec["pr_intent_path"]).is_relative_to(self.journal.parent))

    def test_unknown_kind_stops_without_creating_a_journal(self):
        factory = DeliveryFactory([])
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=factory)

        result = guard.ensure({"kind": "shell-command", "delivery": {}})

        self.assertEqual("stopped", result["status"])
        self.assertEqual("invalid-effect", result["reason_code"])
        self.assertFalse(self.journal.exists())

    def test_unrecognised_delivery_field_is_not_journaled(self):
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=DeliveryFactory([]))
        effect = self.effect()
        effect["delivery"]["access_token"] = "must-not-be-stored"

        result = guard.ensure(effect)

        self.assertEqual("invalid-effect", result["reason_code"])
        self.assertFalse(self.journal.exists())

    def test_inspect_rejects_a_tampered_persisted_proposal(self):
        guard = EffectGuard(
            self.journal,
            registry=self.registry,
            delivery_factory=DeliveryFactory([delivery_result("pending")]),
        )
        pending = guard.ensure(self.effect())
        with sqlite3.connect(self.journal) as connection:
            connection.execute(
                "UPDATE effects SET proposal = ? WHERE effect_id = ?",
                ('{"kind":"github-pull-request","delivery":{}}', pending["effect_id"]),
            )

        inspected = guard.inspect(pending["effect_id"])

        self.assertEqual("journal-integrity-violation", inspected["reason_code"])

    def test_inspect_of_unknown_effect_is_read_only(self):
        guard = EffectGuard(self.journal, registry=self.registry, delivery_factory=DeliveryFactory([]))

        result = guard.inspect("1" * 64)

        self.assertEqual("unknown-effect", result["reason_code"])
        self.assertFalse(self.journal.exists())
        self.assertFalse(self.journal.parent.exists())


if __name__ == "__main__":
    unittest.main()
