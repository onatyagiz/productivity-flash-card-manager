---
id: F-001
title: Baseline under the template
stage: 1
gate: auto
depends_on:
---

## Why
The project was converted to the template on 2026-12-06 from a codebase that was already built (19b67df): the code works, the role documents were written from it, and nothing has yet shown that the template's machinery holds over it. This feature is that proof, and the ground every later stage stands on: the test command in `CLAUDE.md`, Stack, passes on main, the features index is current, and the pre-commit hook runs on every commit. Proposed gate auto: it changes no behaviour and no live data, so there is nothing for the person to try. It is a hub by construction, since every later feature depends on it; a human_approve gate would add nothing, because its three tasks are checks that write no plan worth approving and change no code. The index flags it as a hub gated auto, and the person accepted that flag on 2026-12-06, because its tasks change no code or data.

## Acceptance criteria
1. The test command in `CLAUDE.md`, Stack (`.venv/bin/python -m pytest`), exits 0 on main, every collected test passing; checked by running it. The baseline count is in `docs/qa.md`, How work is checked.
2. `python3 .claude/skills/features/index.py --check` exits 0: every feature file is well formed, and the Features block of `docs/tasks.md` and `docs/graph.md` are current; checked by running it.
3. The pre-commit hook is active: git resolves the repository's hooks directory to `.githooks`, so every commit runs `.githooks/pre-commit` (`docs/qa.md`, Gates); checked by `git rev-parse --git-path hooks`, since the guard hook refuses any `git config` command naming `core.hooksPath` (`docs/qa.md`, Command checks).

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-001-T1 | Run the whole suite on main | Testing | | not started | `.venv/bin/python -m pytest` exits 0 on main | the whole suite | qa.md, Gates |
| F-001-T2 | Features index current | Testing | | not started | `python3 .claude/skills/features/index.py --check` exits 0 on main: every feature file is well formed, and the Features block of `docs/tasks.md` and `docs/graph.md` are current | `python3 .claude/skills/features/index.py --check` | qa.md, Gates |
| F-001-T3 | Pre-commit hook active | Testing | | not started | `git rev-parse --git-path hooks` prints `.githooks` in the repository, and `test -x .githooks/pre-commit` exits 0 | `git rev-parse --git-path hooks`, then `test -x .githooks/pre-commit` | qa.md, Gates |
