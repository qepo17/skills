# Development Workflow Skills

[![skills.sh](https://skills.sh/b/qepo17/skills)](https://skills.sh/qepo17/skills)
[![CI](https://github.com/qepo17/skills/actions/workflows/ci.yml/badge.svg)](https://github.com/qepo17/skills/actions/workflows/ci.yml)

Agent Skills for taking a software request through implementation, verification, and an open task PR watched until green and mergeable by default with `end-to-end-development`.

| Skill | Use it for |
| --- | --- |
| `idea-to-ticket` | Optional research and a ticket draft for an unticketed idea; publish only when authorized. |
| [`solve-problem`](skills/solve-problem/SKILL.md) | Compare designs from independent subagents, get the orchestrator's recommendation, and choose an approach before implementation. |
| `end-to-end-development` | Orchestrator-first development with bounded workers across repositories, through verified changes and open task PRs watched until mergeable by default. |
| [`setup-development-models`](skills/setup-development-models/SKILL.md) | Choose or reset models for orchestration, implementation, and independent review. Setup is optional. |

## See it in action

![One request, three repos, three open PRs — end-to-end development demo](skills/end-to-end-development/assets/end-to-end-development-preview.gif)

[Try the multi-repository example](skills/end-to-end-development/README.md).

Start from a workspace root containing UI, backend, and contract repositories. Describe the feature; the agent discovers the affected repositories and assigns task owners in its plan. This illustrated demo follows that plan through implementation, verification, and three open PRs watched until green and mergeable.

## Development model

```text
Understand → implement → review and resolve findings → verify locally → commit → push → create or update task PR → watch until mergeable
```

The current agent owns understanding, decomposition, consequential decisions, coordination, integration, final acceptance, and authorized delivery. It defaults to bounded workers for substantive independently executable implementation, useful tests, research or inspection, independent review, and PR watching. There is no workflow engine, prescribed phase graph, worker packet protocol, or automatic retry state machine.

- Reuse the request, repository evidence, and settled decisions. Ask only consequential unresolved questions.
- Let each worker own a coherent change with a compact assignment covering goal and acceptance, repository/worktree/baseline, exact scope and owner, constraints and dependencies, evidence and checks, and expected files or revisions, actual checks and unresolved issues. Inspect results before acceptance; workers report consequential choices, scope expansion, missing evidence or ownership conflicts and avoid recursive delegation unless explicitly authorized.
- Keep one concise optional task record with active worker targets, scopes, ownership, dependencies and pending results when useful. Reconcile existing workers before launching duplicates.
- Preserve existing changes and use an isolated worktree when needed.
- Keep one active source writer per repository across all worktrees, including the orchestrator. Settle and release ownership before integration or repair. Independent repositories and safe read-only investigations may progress concurrently; dependent changes proceed in dependency order.
- Use native runtime collaboration or launch facilities and honor [model choices](#choose-models-by-role). Execute directly for tiny reversible tasks, unavailable workers, or genuinely inseparable integration and decisions.
- Treat multi-repository delivery as independently observable effects rather than a fictional atomic transaction.
- Use [independent review](skills/end-to-end-development/DEVELOPMENT.md#review-the-integrated-change) for substantive changes. Report unavailable independent review honestly and preserve repository-required review gates.
- [After review](skills/end-to-end-development/DEVELOPMENT.md#verify-before-every-push), exercise the changed behavior and record the steps and observed results. If the code changes, review the edits and verify again. Failed or inconclusive required checks block every push, including PR watcher fixes.
- [UI changes](skills/end-to-end-development/DEVELOPMENT.md#ui-evidence) require screenshots of each affected state and a short video of the running app, even for static changes. Review both before pushing and share them in the handoff.
- After review and local verification, the orchestrator commits task-scoped changes, pushes to the established task branch and remote, creates or updates an open task PR, has it watched until mergeable, and returns its URL with its actual merge state. Reuse an existing open task PR. Worker completion, local edits, a commit, a pushed branch, or a created PR alone is not normal completion.
- Once the PR exists, a fresh bounded PR watcher takes writer ownership of the task branch. It waits for every check; fixes red checks, conflicts and an out-of-date base within task scope by publishing verified revisions; and stops only when the PR is mergeable or genuinely blocked. The orchestrator confirms the PR's actual state before finishing.

Using `end-to-end-development` for a repository change requests the full PR workflow without a separate reminder or invitation. Read its [delivery guidance](skills/end-to-end-development/DELIVERY.md) for normal GitHub PR completion. Honor explicit local-only/no-push/no-PR instructions, repository policy, exact-approval requirements, and tool/sandbox permissions; publication must be task-scoped with an unambiguous destination. This does not authorize merge, auto-merge, deployment, migrations, permissions changes, tracker writes, creating remote repositories, or destructive work.

No-change requests end with evidence and no empty PR; explicit opt-outs end with the actual local result. Missing authentication or remote, ambiguous destinations, denied permissions, or failed required verification/review yield explicit blocked or partial results with the next needed action. Continue useful local development when remote access is missing, without silently downgrading delivery or claiming completion. A PR with pending or failing checks, conflicts, or another unmet merge requirement is not complete even if it exists; gates only a human can satisfy, such as a required approval, are reported as the remaining blockers.

## Durable external effects

GitHub publication uses the skill's `EffectGuard`. Its local verification commands (`fingerprint`, `begin-ui`, `seal-ui`) prepare evidence without publishing. It exposes two operations for external effects:

```text
ensure(effect, approval?) → outcome
inspect(effect_id) → outcome
```

It stores external-effect intent and bounded observations in a task-local SQLite journal, coordinates branch ownership through a shared target registry, reconciles existing Git and GitHub state before retrying, and returns immutable completion receipts. It does not persist model reasoning or orchestrate development.

The first supported effect is a GitHub pull request with required-check observation. The PR watcher observes the remaining merge requirements with `gh` and publishes each fix as a revised effect. Additional effect kinds should be added only when their external postconditions can be observed reliably.

## Install with `npx skills`

The catalog follows the [Agent Skills specification](https://agentskills.io/specification) and `skills/<name>/SKILL.md` layout. Review skills and executable resources before installing.

List available skills:

```bash
npx skills add qepo17/skills --list
```

Install the development and design skills together for Codex:

```bash
npx skills add qepo17/skills --global --agent codex --skill end-to-end-development solve-problem --yes
```

Update installed skills:

```bash
npx skills update --global end-to-end-development idea-to-ticket solve-problem setup-development-models
```

## Choose models by role

`end-to-end-development` uses your runtime's defaults without setup. To save preferences across projects, install the optional setup skill and invoke `$setup-development-models` in Codex:

```bash
npx skills add qepo17/skills --global --agent codex --skill setup-development-models --yes
```

Choose any combination of roles. Setup shows the models your host offers and asks before saving to `~/.agents/end-to-end-development-models.json`. You can also edit this file directly. Replace the example IDs with ones your host supports:

```json
{
  "orchestrator": "chat-model-id",
  "implementer": "coding-model-id",
  "reviewer": "review-model-id"
}
```

The orchestrator runs in your active chat. If your host can't switch it, the skill asks you to select the requested model or continue with the current one. The implementer handles code, tests, and PR fixes. Independent review uses a separate worker, even if you choose the same model for both roles.

A model you request for one task overrides the saved choice for that role. To restore a runtime default, remove the key or rerun setup and choose `runtime default`.

## Requirements

Orchestrator-first development uses the repository's normal tools and available native runtime collaboration or worker launch facilities. When workers are unavailable, direct execution remains possible, with any independent review gap reported. Independent review requires an available independent reviewer when the change or repository requires it.

GitHub delivery requires Python 3.11+, Git, and authenticated `gh`. UI verification and repository tests also need `ffmpeg` on PATH to decode captures. The skill uses only the Python standard library.

## Development

```bash
./scripts/check.sh
```

Checks validate the catalog and supporting links, exercise `EffectGuard` and its GitHub adapter, verify fingerprinting does not mutate a repository, and test standalone skill discovery.
