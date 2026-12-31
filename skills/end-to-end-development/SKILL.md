---
name: end-to-end-development
description: Orchestrate bounded workers to implement and verify repository changes across one or more repositories through open pull requests watched until green and mergeable.
---

# End-to-End Development

**Default completion for repository changes: implement → review and resolve findings → verify the reviewed revision locally → commit task-scoped changes → push to the established appropriate task branch and remote → create or update an open task PR → have a fresh PR watcher keep it green until mergeable → return its URL and actual merge state.** The orchestrator owns this final external outcome; worker completion, local changes, a commit, a pushed branch, or a created PR alone is not normal completion.

Requesting this skill for a repository change requests that full PR workflow without a separate reminder or “want me to create a PR?” question. Honor explicit local-only/no-push/no-PR instructions, repository policy and exact-approval requirements, and tool/sandbox permissions. Establish an unambiguous destination and keep publication task-scoped. This does not authorize merge, auto-merge, deployment, migrations, permissions changes, tracker writes, creating a remote repository, or destructive work.

Follow [DEVELOPMENT.md](DEVELOPMENT.md#select-models), starting with model selection. The current agent owns understanding, decomposition, consequential decisions, coordination, integration, final acceptance, and authorized delivery. Assign **one dedicated implementer subagent per repository that needs changes** to own its edits and tests. For multiple repositories, [identify dependencies before dispatch](DEVELOPMENT.md#coordinate-multiple-repositories) and run all ready work in parallel.

[Isolate every handoff](DEVELOPMENT.md#isolate-every-handoff). Launch workers with fresh context and a task brief only. Never inherit or forward the parent conversation or private reasoning. Use separate contexts for implementation, code review, and verification. If the host cannot guarantee isolation, treat the worker as unavailable.

Direct execution is sensible for tiny reversible single-repository tasks, unavailable workers, or genuinely inseparable integration and decisions. Report unavailable independent review honestly and respect repository-required review.

Keep one active source writer per repository across all worktrees, including the orchestrator. Settle and release writer ownership before taking over integration or repair. When persistence helps, reuse one concise optional task record with repository baselines, settled decisions, worker targets, scopes, ownership, dependencies, pending results, checks, delivery receipts, and the next useful action. Reconcile existing workers before launching duplicates.

Complete [code review](DEVELOPMENT.md#review-the-integrated-change), then [verify the reviewed revision](DEVELOPMENT.md#verify-before-every-push). If the code changes afterward, review the changes and verify again. This applies to local-only work and every push, including PR watcher fixes. **UI changes require both screenshots and a video of the running app.** [Run `begin-ui` before capture and `seal-ui` after inspecting the media](DEVELOPMENT.md#ui-evidence). A failed or inconclusive required check blocks publication. Include the steps, observed results and required media in the handoff.

Read [DELIVERY.md](DELIVERY.md) whenever using normal GitHub PR completion, without waiting for a second request. Reuse an existing open task PR rather than duplicate it. Its `EffectGuard` persists external-effect intent and reconciles interrupted publication; it does not orchestrate development, supervise model workers, or grant authorization.

Creating or updating the PR starts the watch; it does not end the task. Launch one fresh bounded PR watcher per PR and hand it writer ownership of the task branch. It waits for every check on the current head; fixes red checks, conflicts and an out-of-date base within task scope; publishes each verified fix as a revised effect; and repeats until the PR is mergeable or genuinely blocked. Do not end the session while a watcher can still make progress, and confirm the PR's actual state before finishing. Mergeable is not merged: the watcher never merges, enables auto-merge, approves, or dismisses reviews.

No-change requests end with evidenced no-change results, without empty PRs. Explicit opt-outs end with the actual local result. Missing authentication or remote, ambiguous destination, denied permission, or failed required verification/review yields an explicit blocked or partial result and the next needed action. Continue useful local work when remote access is missing; never silently downgrade delivery or call blocked work complete. A PR with pending or failing checks, conflicts, or another unmet merge requirement is not complete. Report gates only a human can satisfy, such as a required approval, as the remaining blockers rather than as mergeable.

There is no durable workflow mode, phase engine, packet protocol, or automatic migration of historical orchestration state. Treat any old LangGraph run as read-only evidence and recover useful context from its repositories and artifacts without modifying or replaying its engine state.
