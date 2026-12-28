# GitHub delivery effects

Read this whenever using normal GitHub PR completion. Requesting the skill for a repository change includes ordinary task-scoped commit, push, and PR creation/update without a second invitation or approval, subject to explicit opt-outs, repository policy, exact-approval requirements, and tool/sandbox permissions. `EffectGuard` protects publication from duplicate or conflicting retries; it does not grant authorization, choose what to build, repair source, or orchestrate development.

Establish the appropriate task branch, remote, repository, and base before mutation. Reuse and update an existing open task PR rather than duplicate it. No-change requests need evidence, not empty PRs; explicit local-only/no-push/no-PR instructions limit delivery to the actual permitted result. Missing authentication or remote, ambiguous destination, denied permission, or failed required verification/review must be reported as blocked or partial with the next needed action, not silently treated as local-only completion. Continue useful local work while remote delivery is blocked.

The helper requires Python 3.11+, Git, and authenticated `gh`. Sealing UI captures also requires `ffmpeg` on PATH. Complete review, then verify the reviewed revision locally before publication. Keep unrelated user changes intact.

## Capture verified content

Fetch the selected remote's base branch. Use the single commit from `git merge-base --all HEAD <remote>/<base_branch>` as `baseline` for the full PR, including watcher fixes. Never substitute a previous task commit. If the guard reports `baseline-mismatch`, fetch the base, deepen shallow history if necessary and review the corrected diff before verifying again. Stop if the merge-base is still missing or ambiguous.

Resolve `SKILL_DIR` to this skill directory. Run this command on the revision submitted for [code review](DEVELOPMENT.md#review-the-integrated-change), including each follow-up:

```bash
python3 "$SKILL_DIR/scripts/effect_guard.py" fingerprint "$WORKTREE"
```

After review, start [local verification](DEVELOPMENT.md#verify-before-every-push) with [begin-ui](DEVELOPMENT.md#ui-evidence) for UI changes or the fingerprint command for non-UI changes. Run the fingerprint command again after the last check. Both values must match the reviewed fingerprint. If either differs, review the changes and restart verification. Use the matching value as `expected_fingerprint`.

Set `local_validation_status` to `passed` only after verification succeeds. Summarize the actual commands or steps and observed results in `local_validation_summary`. For example: `orders --id 42 returned only order 42. Without --id both fixture orders appeared. make test passed.` Include that evidence in the new PR's `pr_body` under `## Verification`. For an existing PR, report updated evidence in the handoff and preserve human edits.

Write the effect proposal outside source. For [UI changes](DEVELOPMENT.md#ui-evidence), paste the exact object printed by `seal-ui` into `ui_evidence`. Only when the full change has no UI impact, explain why instead: `"ui_evidence": {"non_ui_reason": "Only the CLI order filter and its unit tests changed."}`. The guard requires captures for likely UI paths, including HTML, stylesheets, JSX, TSX and Vue files. Assess other paths by behavior, even when the guard cannot infer UI impact.

```json
{
  "kind": "github-pull-request",
  "change_set": "request-slug",
  "approval_required": false,
  "delivery": {
    "repository": "github.com/owner/repository",
    "remote": "origin",
    "worktree": "/absolute/task/checkout",
    "baseline": "<recorded baseline commit>",
    "base_branch": "main",
    "branch": "feat/request-slug",
    "task_files": ["src/changed.py", "tests/test_changed.py"],
    "expected_fingerprint": "<reviewed fingerprint confirmed before and after verification>",
    "local_validation_status": "passed",
    "local_validation_summary": "",
    "ui_evidence": {"manifest": "<digest from seal-ui>"},
    "commit_message": "Implement the requested behavior",
    "pr_title": "Implement the requested behavior",
    "pr_body": "<problem and change>\n\n## Verification\n\n<local verification evidence>",
    "git_write_timeout_seconds": 300,
    "check_timeout_seconds": 1800
  }
}
```

The helper checks the reported status, nonempty summary and content fingerprint before publishing. It matches the sealed manifest to this checkout and revision and rechecks file hashes before staging and pushing. If `ensure` stops with `local-verification-required` or `ui-evidence-required`, complete the missing verification and revise the proposal.

`task_files` includes every task change, including deleted and renamed paths. The helper refuses unrelated index/worktree changes, credential files, mismatched destinations, or changed verification fingerprints. Use an isolated checkout when necessary; never discard or stage unrelated work to satisfy delivery.

The selected remote's fetch and push destinations must resolve to the declared GitHub repository. For forks, GitLab, or another forge, use its established tooling with equivalent safety checks; do not rewrite remotes to fit this helper.

## Ensure and reconcile

Use one journal for the task or change set. The guard also maintains a shared target registry under `${XDG_STATE_HOME:-$HOME/.local/state}/end-to-end-development/` so separate tasks cannot concurrently own the same repository branch:

```bash
python3 "$SKILL_DIR/scripts/effect_guard.py" ensure \
  --journal "$TASK_DIR/effects.sqlite" \
  --input "$TASK_DIR/api-pr-effect.json" \
  --output "$TASK_DIR/api-pr-outcome.json"
```

The effect identity is derived from its kind, target, desired content, and requested pull-request state. Runtime timeouts do not change that identity. Before mutation, the guard records durable intent and locks the target repository branch. The delivery adapter then observes existing commits and pull requests before applying anything.

Calling `ensure` again with the identical proposal is the resume mechanism. A completed effect returns its stored receipt without contacting GitHub. An interrupted effect is reconciled through the same delivery adapter. A different effect—or the same effect from another task journal—targeting a branch with an indeterminate prior effect stops with `target-conflict`; its outcome identifies the blocking effect and original journal to reconcile first.

The journal stores the bounded canonical proposal as well as its digest. `inspect` returns that proposal for incomplete effects, so recovery does not depend on preserving the original input file.

Use read-only inspection when needed:

```bash
python3 "$SKILL_DIR/scripts/effect_guard.py" inspect \
  --journal "$TASK_DIR/effects.sqlite" \
  "$EFFECT_ID" \
  --output "$TASK_DIR/api-pr-inspection.json"
```

## Exact approval when required

Ordinary PR-default task authorization covers scoped commit/push/PR delivery to an established, unambiguous destination; it does not require separate user confirmation. Set `approval_required` when repository instructions require an exact publication decision or a proposed external effect exceeds the authorized task scope. Obtain that approval before mutation; an explicit opt-out is not permission to publish. Tool/sandbox permissions remain enforced. Never infer authorization for merge, deployment, migrations, permissions changes, tracker writes, creating a remote repository, or destructive work.

The first `ensure` returns `decision-required` with a proposal digest and performs no external work. After the user approves that exact proposal, write:

```json
{
  "proposal_digest": "<digest returned by ensure>",
  "actor": "user",
  "text": "<the user's exact approval wording>"
}
```

Then repeat `ensure` with `--approval "$TASK_DIR/approval.json"`. A stale digest is rejected. The accepted approval is stored with the intent, so identical retries and receipt reads do not require the approval file again.

## Multi-repository delivery

Use one effect per repository and the same `change_set` value. Repository effects settle independently; no tool can make separate Git repositories and pull requests atomic. Publish in dependency order when one pull request depends on another, and cross-link their bodies where helpful.

If one effect completes and another stops, preserve the completed receipt and resolve or report only the remaining repository. Re-running the completed proposal never duplicates its pull request.

## Outcomes

- Exit **0 / `complete`**: local, pushed, pull-request, and checked revisions agree; required checks passed or positive policy evidence established that none are configured. This proves publication, not mergeability; the watch below still applies.
- Exit **8 / `pending`**: the effect awaits external state or its prior outcome is indeterminate. Keep any PR URL visible. For an indeterminate outcome, recover the proposal through `inspect` if necessary and call `ensure` again with that exact proposal before attempting a revision.
- Exit **9 / `decision-required`**: exact approval is needed before intent is recorded.
- Exit **1 / `stopped`**: the attempt reached a known non-success state and released target ownership. Inspect `reason_code` and the receipt. Fix related source only after understanding the evidence, then revalidate and create a revised effect proposal if content changed.

A created PR alone does not prove verified success. Pending, missing, failed, skipped, cancelled, unknown, or changed-head check evidence cannot complete verified delivery. Empty check output or permission errors do not prove that checks are absent. Human changes to pull-request ownership, content, destination, or readiness are preserved and surfaced as conflicts rather than overwritten.

## Watch until mergeable

`ensure` gates only on required checks, and with none configured it completes as soon as the PR exists. It does not wait for other checks or observe conflicts and merge requirements, so the PR watcher from [DEVELOPMENT.md](DEVELOPMENT.md) takes over once the PR exists. A short `check_timeout_seconds` keeps publication from delaying that handoff.

Observe the PR on its current head:

```bash
gh pr checks "$PR_URL" --watch --interval 30
gh pr checks "$PR_URL" --json name,bucket,link
gh pr view "$PR_URL" --json state,isDraft,headRefOid,mergeable,mergeStateStatus,reviewDecision
```

It is mergeable when `state` is `OPEN`, `isDraft` is `false`, `headRefOid` is the verified head, every check's `bucket` is `pass` or `skipping`, `mergeable` is `MERGEABLE`, and `mergeStateStatus` is `CLEAN` or `HAS_HOOKS`. `UNKNOWN` means GitHub is still computing; observe again. No checks right after a push usually means they have not registered yet; treat absence as evidence only when the repository defines no checks that run for the PR.

- A `fail` or `cancel` bucket, or `UNSTABLE`: read the failed steps with `gh run view "$RUN_ID" --log-failed`, taking the run ID from the check's `link`, and fix the cause. Use `gh run rerun "$RUN_ID" --failed` only for an infrastructure flake unrelated to the change.
- `CONFLICTING`, `DIRTY` or `BEHIND`: fetch the base, merge it into the task branch, resolve conflicts, and commit the merge.
- `BLOCKED` after checks finish: identify the unmet requirement. Address `CHANGES_REQUESTED` feedback within scope; report `REVIEW_REQUIRED` and any other requirement only a human can satisfy as the remaining gate.
- A draft: `ensure` publishes an owned draft once its required checks pass; report a human-drafted PR rather than marking it ready.

For every fix or base merge, repeat [review followed by local verification](#capture-verified-content) before publishing a revised effect proposal. Add newly touched paths to `task_files` and give the fix its own commit message. After merging the base, use the merged base commit as `baseline`. The previous effect must be settled first: one that published and then saw red CI in the same run stays indeterminate, so re-run its identical proposal until it settles. `ensure` then reuses the open PR, commits the fix, and fast-forwards the branch. Task authorization covers these scoped fixes and flake reruns; never merge, enable auto-merge, approve, dismiss reviews, rebase, or force-push.

Return each PR URL with its final head, check results and merge state, the fixes made, and any blocker with the next needed action. A pending, red, conflicting or blocked PR is reported as such, never as complete.
