# Contributing

## Skill structure

- Put distributable skills under `skills/<skill-name>/`.
- Keep the directory name and the `name` in `SKILL.md` identical.
- Include a specific description that says what the skill does and when it should be used.
- Keep supporting files inside the skill directory and reference them with relative links.
- Add product-specific metadata under `agents/`; keep portable instructions in `SKILL.md`.
- Do not commit virtual environments, caches, logs, credentials, or generated effect state.

## Validation

Install `ffmpeg` on PATH for the UI evidence tests. CI pins the binary provider in `.github/workflows/ci.yml`.

Before opening a pull request, run:

```bash
./scripts/check.sh
```

For a quick installability check:

```bash
npx skills add . --list
```

The current agent owns coordination, integration, final acceptance, and authorized delivery. Keep [one implementer per changed repository](skills/end-to-end-development/DEVELOPMENT.md#coordinate-workers) and run ready work in parallel. [Isolate every worker](skills/end-to-end-development/DEVELOPMENT.md#isolate-every-handoff), including separate code review and verification workers. Direct execution fits tiny reversible single-repository tasks, unavailable workers, or inseparable integration and decisions. Report any gaps and preserve required independent review.

For repository changes, requesting the development skill includes default completion through implementation, independent review as required, local verification of the reviewed revision, task-scoped commit and push to the established appropriate task branch/remote, and creation or update of an open task PR that a fresh PR watcher keeps green until mergeable, without another invitation or approval. The orchestrator owns that outcome; worker completion, local changes, a commit, a pushed branch, or a created PR alone is insufficient. Reuse an existing open task PR and return its URL with its actual merge state. Honor explicit local-only/no-push/no-PR instructions, repository policy, exact-approval requirements, and tool/sandbox permissions; establish an unambiguous destination and read the skill's [delivery guidance](skills/end-to-end-development/DELIVERY.md). This does not authorize merge, auto-merge, deployment, migrations, permissions changes, tracker writes, creating a remote repository, or destructive work.

No-change requests require evidence, not empty PRs; explicit opt-outs require actual local results. Missing authentication or remote, ambiguous destinations, denied permissions, or failed required verification/review require a truthful blocked or partial result and next needed action. Continue useful local work where possible without silently downgrading delivery or claiming completion; a PR with pending or failing checks, conflicts, or another unmet merge requirement is not complete, and gates only a human can satisfy are reported as the remaining blockers.

Keep one active source writer per repository across all worktrees, including the orchestrator. Settle and release ownership before taking over integration or repair. Bind checks and independent reviews to stable exact content; related source mutations invalidate that evidence. Workers report consequential unresolved choices, broader scope, missing evidence or ownership conflicts, and do not delegate recursively without explicit parent authorization.

Use compact assignments covering goal/acceptance, repository/worktree/baseline, exact scope and owner, constraints/interfaces/dependencies, evidence/checks, and expected changed files or revisions, actual checks and unresolved issues. Do not add phase routing, workflow profiles, worker packet schemas, model-thought persistence, automatic retries or needless artifacts. Keep task records concise and optional, including active worker targets, scopes, ownership, dependencies and pending results; reconcile existing workers before launching duplicates.

Keep the development skill's Python code standard-library only. Do not add runtime dependencies beyond Git and `gh` for delivery and `ffmpeg` for decoding UI captures. The guard treats likely UI paths as UI even in test fixtures. Deliveries that qualify for the non-UI path must work without FFmpeg.

`EffectGuard` is the only durable development module. Test external effects through `ensure` and `inspect`. Test local verification through the `fingerprint`, `begin-ui` and `seal-ui` CLI commands. Only the latter two write capture records in the task journal. Keep GitHub-specific execution and reconciliation inside the delivery adapter. Use temporary Git repositories and fake forge responses for automated tests; real GitHub smoke tests are opt-in against an authorized disposable repository.

New effect kinds need:

- An externally observable postcondition.
- Durable intent before mutation.
- Reconcile-before-retry behavior.
- A stable target identity and idempotency strategy.
- Fail-closed handling of indeterminate outcomes.
- Focused interface tests covering interruption and conflicting retries.

Substantial prompt changes should be checked with an independent, isolated development scenario. Verify that the agent delegates coherent bounded work through native facilities with the runtime's configured workers, supervises and accepts inspected results, reconciles workers on resume, completes useful local work, preserves pre-existing changes, handles multiple repositories and worktrees without conflicting writers, reports partial outcomes and unavailable review truthfully, and avoids unnecessary questions or artifacts. Also check default PR completion with no reminder, existing open PR reuse, PR watcher handoff, red-check and conflict repair through revised effects ending in a mergeable PR, explicit local-only behavior, and truthful delivery blockers, pending checks and human-only gates. Use isolated Git repositories and fake forge fixtures, or explicitly authorized disposable repositories; never publish to unintended live destinations. Prose substring assertions are not behavioral validation.

## Pull requests

Keep each pull request focused. Describe the behavior changed, list actual validation commands, and call out new runtime dependencies or compatibility breaks.
