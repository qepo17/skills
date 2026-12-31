# End-to-End Development

One request from your workspace root. Coordinated changes across your UI, backend, and contract repositories. Three open PRs, watched until green and mergeable.

![End-to-end development demo: one request, three repositories, three PRs](assets/end-to-end-development-preview.gif)

A 34-second animated overview of one request becoming three open PRs.

## Try the workflow

Start your AI session in the directory containing your repositories:

```text
workspace/
├── ui/
├── backend/
└── contract/
```

Then request a feature:

```text
$end-to-end-development
Add order number and pickup date filters.
```

The agent inspects the workspace and generates a plan assigning each task to its owning repository. You describe the feature; the request does not need to name the repositories. In this example, the plan assigns filter parameters to the API contract, filtered queries to the backend, and filter controls to the UI.

The orchestrator assigns one implementer per repository. Once the workers agree on the filter names and date format, the backend and UI can proceed in parallel. If the UI needs a generated client, only the code that uses that client waits for it. If the date format changes, the orchestrator updates all three workers and repeats the combined check after review.

Each worker gets a task brief without the parent chat or private reasoning. Separate workers review the code and verify the filter behavior in fresh contexts. The animation uses simulated checks and PRs. The orchestrator watches each real PR until it is mergeable or reports what blocks it.

Read the [skill instructions](SKILL.md), [development workflow](DEVELOPMENT.md), and [delivery guidance](DELIVERY.md). The [animation source and reproduction instructions](assets/intro/README.md) are included.
