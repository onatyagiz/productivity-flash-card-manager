# Tasks

<!-- template:tasks-header -->
Where we are and what is next. Features live one file each under `docs/features/`, in the shape the `features` skill gives: why, the acceptance criteria, the task table, the plans. Status lives in those task tables and nowhere else, and is edited in the same commit as the work. The Features block below is generated from them by `python3 .claude/skills/features/index.py`; the pre-commit hook refuses a commit while it is stale or a feature file is malformed. Never edit the block by hand. A finished task stays in its table with status done, so the Depends on column still resolves. A closed decision leaves Decisions open; its reasoning is in the role document named.

**Task status values:** not started, in progress, blocked, done. A feature's status is derived from its tasks and its gate: no tasks yet, not started, in progress, blocked, awaiting human, done. A decision is open until it closes.

**Role** names the document that briefs the task. **Done when** is a statement a test can prove, and that test is the first thing written when the task starts. **Test** names that test once it exists; the PR names it too. **Spec** says where in the role document the task is specified.
<!-- /template:tasks-header -->

## Where we are

**Phase:** scoping. The phases and the gate between them are in `CLAUDE.md`, Phases.

Converted on 2026-12-06 from an existing codebase at 19b67df. The code is built; the documents are not. Next: the planner writes docs/product.md from the code and the README as they are today, mines docs/converted/, then writes the stages and the first features for what comes next, including a baseline feature whose one task is done when the test command passes.

## Stages

Each stage delivers something a person can see hold. A feature names its stage in its frontmatter.

| Stage | Delivers |
|---|---|

OPEN: the stages and the features are set in scoping, by the planner, before the phase moves to development.

## Features

<!-- generated:index -->
No features yet. The planner writes them in scoping, one file each under `docs/features/`, in the shape the `features` skill gives.
<!-- /generated:index -->

## Decisions open

No decision behind these. Do not assume a default.

| ID | Decision | Role | Blocks | Status |
|---|---|---|---|---|


## Corrections to apply

Live items only. Applied ones are struck from this list, not kept.

| ID | Correction | Role | Status |
|---|---|---|---|

