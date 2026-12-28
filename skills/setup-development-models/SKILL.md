---
name: setup-development-models
description: Configures optional model preferences for end-to-end-development. Use when the user asks to view, save, change, or reset the orchestrator, implementer, or reviewer model across tasks.
---

# Set up development models

Manage `~/.agents/end-to-end-development-models.json` for the current user. Setup does not start development, launch workers, or change the host's default model.

1. Read the file as a JSON object if present. Show each role's saved model or `runtime default`. For a request to view settings, return these values without writing. If the file is malformed, show the problem and ask before replacing it.
2. Check the host's available chat models for `orchestrator` and its worker launcher for `implementer` and `reviewer`. The orchestrator runs in the active chat. The implementer writes code and tests and handles PR fixes. The reviewer checks changes independently. Explain when the user must select the chat model manually.
3. Offer the available models and `runtime default` for each role the user wants to configure. Accept any subset and keep unmentioned roles unchanged. If the host cannot list models, ask for the exact IDs the user can select for those roles. Flag unverified IDs and ask for confirmation. If a choice is known to be unavailable, ask for a replacement or the default.
4. Show the proposed choices for all three roles and get confirmation before saving. Store only overrides as model ID strings under `orchestrator`, `implementer`, and `reviewer`. Remove a role's key to reset it. An empty object restores all defaults. Skip unchanged writes, including a first run with all defaults.
5. Create the parent directory if needed, save the JSON, and read it back. Report the path and verified choices. If saving is unavailable, give the user the JSON and path instead of claiming the settings persisted.
