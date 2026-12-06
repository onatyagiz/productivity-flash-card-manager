---
name: features
description: The feature files under docs/features/ and the generated Features block of docs/tasks.md. Use when writing or changing a feature, a task row, a plan or a status, when the pre-commit hook says the index is invalid or stale, or to see which features are ready to start. Run the index script after every change.
---

# Features

One file per feature under `docs/features/`, named after its ID, is the only home for the feature's tasks and their status. `docs/tasks.md` shows them in a generated block. After any change here, run:

    python3 ${CLAUDE_SKILL_DIR}/index.py

`--check` validates without writing. The pre-commit hook runs it and refuses a commit while a file is malformed or the block or the graph is stale. The planner proposes the edges and the gates; this script computes the order, the readiness, the waves and the hubs, and nothing else decides them.

## The file

```markdown
---
id: F-012
title: Invoice export
stage: 2
gate: human_test
depends_on: F-010, F-011
max_iterations: 6
budget_usd: 8
gate_passed:
---

## Why
One paragraph, in the person's words: who needs this and what it closes.

## Acceptance criteria
1. Numbered. Each one a statement a test or a hand check can prove, with the check named.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-012-B1 | Export query | Backend | | not started | The export holds every invoice of the month | | backend.md, Write paths |

## Plans
### F-012-B1
Written by the planner when the task starts: the approach in a few lines, the test that will prove the Done when line and what it asserts, the files it expects to touch, what is out of scope for this row.
```

Frontmatter is one `key: value` per line. `id`, `title`, `stage` and `gate` are required. `depends_on` lists the feature IDs this one needs finished first; these are hard edges, and nothing starts until they are done. `max_iterations` and `budget_usd` are read by the runner, `overnight`. `gate_passed` carries the date the person passed a `human_test` gate, and `plan_approved` the date they approved a `human_approve` plan; the person writes them, or the runner does when it finds the matching label on the pull request.

The file name starts with the ID: `F-012.md` or `F-012-invoice-export.md`.

Gates: `auto` is done when its tasks are done. `human_test` waits for the person to try it before it counts as done. `human_approve` waits for the person to approve the plans before any task starts, and is done when its tasks are done after that.

Task rows: the ID starts with the feature ID. Role is one of Product, Design, Frontend, Backend, Release, Testing and names the document that briefs the task. Depends on lists task IDs, from any feature, or feature IDs. Status is one of not started, in progress, blocked, done; a finished task stays in the table as done. Test names the test that proves the Done when line, filled in once it exists.

## What the index derives

Never written, always computed from the task tables:

- A feature's status: no tasks yet; not started; in progress, when any task is in progress or some are done; blocked, when any task is blocked; awaiting human, when all tasks are done behind a human gate not yet passed; done.
- Ready to start: features not started whose `depends_on` are all done.
- Waves, by dependency: wave 1 has no dependencies, each later wave is one past its latest dependency. Features in one wave share no edge, which is what later parallel work will rely on.
- The longest chain: the critical path by feature count.
- Hubs: features with two or more dependants. A hub gated `auto` is flagged, because a mistake there spreads downstream and that is where a `human_approve` gate pays off.
- The graph itself, as Mermaid in `docs/graph.md`, which GitHub and VS Code draw inline. Look at it during scoping; approving the graph is cheaper than approving five features built on a bad decomposition.
- Every stage a feature names must have a row in the Stages table of `docs/tasks.md`. A feature may not depend on a feature in a later stage. A feature whose tasks have started must have all its dependencies done.

## Rules

- Status is edited in the same commit as the work, by the orchestrator, then the index is regenerated and `docs/tasks.md` staged with it.
- A done feature is not reopened. A change to what it does is a new feature that depends on it.
- The implementer never edits these files; its own hook refuses it. It reports, and the orchestrator edits.
- New features may be added at any time. A new dependency may point only at features whose tasks have not started.
