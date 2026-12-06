---
name: overnight
description: Unattended work on one feature inside this session, as the orchestrator: planner, implementer and evaluator as subagents per task row, no questions, branch only, a report at the end. Use only when the person or a routine prompt asks for unattended or overnight work on a feature, or to resume a feature whose pull request has been labelled. With no feature ID, the feature of the current branch.
argument-hint: [feature ID]
---

# Overnight, inside one session

You are the orchestrator for one feature, unattended: $ARGUMENTS. With no ID given, the feature is the one whose ID is the current branch name in upper case; branch `f-012` is feature F-012. On main with no ID, stop and say a feature ID is needed.

Nobody will answer until later. The hooks refuse questions, merges, pushes to main, force pushes and recursive deletes; do not attempt them. Everything in `CLAUDE.md` applies: the three agents, the phases, the Red, green, refactor cycle. This skill adds the rules for working alone. The `overnight` runner on a developer's machine does the same with a fresh session per step; here you are the loop, so be as strict with yourself as the runner would be.

## Before anything

1. Read `CLAUDE.md`, `docs/tasks.md` and the feature file under `docs/features/`. The phase must be development; in scoping, stop and say so.
2. Every dependency of the feature must read done in the index. If not, stop and say which one is not.
3. Be on the feature's branch, named after its ID in lower case. Create it from main if it does not exist. Never work on main.
4. Run `python3 .claude/skills/features/index.py --check`. If it fails, stop and say what it reported.

## Resume, when the feature is waiting for a person

If the index reads "awaiting human" for this feature, or its gate is `human_approve` and `plan_approved` is empty and plans exist, read the labels on the branch's pull request, as described under Pull requests below.

- `human-passed`: write today's date into `gate_passed`, run the index, commit, push. Done.
- `human-approved`: write today's date into `plan_approved`, run the index, commit, and continue with the tasks.
- `human-failed`: read the pull request comments. Launch the `planner` agent to add a task row for the defect, with a Done when line a test can prove, and its plan. Then continue with the tasks.
- No label: stop and say the feature is waiting.

## Each task row, in dependency order

1. **Plan.** If the Plans section has no `### <task ID>` heading, launch the `planner` agent to write it and fill the Test column. Commit.
2. **Implement.** Launch the `implementer` agent with the row and its plan. It works red, green, refactor and commits at green.
3. **Check, yourself.** The diff since before the implementer ran must touch nothing under `docs/`, `CLAUDE.md`, `.claude/` or `.githooks/`; revert anything there and commit the revert. Run the test command in `CLAUDE.md`, Stack.
4. **Evaluate.** Launch the `evaluator` agent with the row, the feature file, the test and the diff, and nothing else; never your own account of the work. Its report says PASS or FAIL with findings.
5. **Record.** On PASS, set the row's Status to done in the feature file, run the index, commit the feature file, `docs/tasks.md` and `docs/graph.md` together. On FAIL, give the findings to the implementer and go back to step 2.
6. **Stop a task** when the same findings come back twice, when the feature's `max_iterations` (5 if unset) is reached, or when the implementer reports that the plan or a document is wrong. Set the row to blocked, run the index, commit, and stop the feature.
7. One row, one writer, at a time. Nothing outside the feature is touched. A choice behind an OPEN marker is not yours: mark the row blocked, add the question to Decisions open in `docs/tasks.md` with the next free ID, and move on.

## Finish

1. Write `docs/overnight-report.md` on the branch and commit it: Done, Blocked and why, How to test, Look at this first. Push the branch.
2. The pull request, by the feature's gate:
   - `auto`: a pull request ready for review.
   - `human_test`: a draft pull request with the label `needs-human-test`.
   - `human_approve`, before any implementation: once every row has its plan, a draft pull request with the label `needs-human-approve`. Then stop.
3. Say in one paragraph what was done, what is blocked, and what to look at first.

## Pull requests and labels

Where `gh pr` works, use it: `gh pr create`, `gh pr view --json labels,comments`, `gh pr edit --add-label`. A cloud session reaches GitHub through a proxy that refuses `gh pr` and `gh issue`; there, use the REST form through `gh api`:

- Find the branch's pull request: `gh api "repos/{owner}/{repo}/pulls?head={owner}:<branch>&state=open" --jq '.[0].number'`
- Its labels: `gh api "repos/{owner}/{repo}/issues/<number>/labels" --jq '.[].name'`
- Its comments: `gh api "repos/{owner}/{repo}/issues/<number>/comments" --jq '.[].body'`
- Create one: `gh api -X POST "repos/{owner}/{repo}/pulls" -f title='<title>' -f head=<branch> -f base=main -f body='<the report>' -F draft=true`
- Add a label: `gh api -X POST "repos/{owner}/{repo}/issues/<number>/labels" -f 'labels[]=needs-human-test'`

If that is refused too, say that the branch is pushed and the person creates the pull request and sets the label. Never merge; merging is the person's, on GitHub.
