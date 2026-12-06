#!/bin/sh
# PreToolUse hook on AskUserQuestion. Registered once in ~/.claude/settings.json.
#
# With OVERNIGHT=1 there is nobody to answer, so the question is refused and the
# model is told what to do instead. Without it the hook exits at once.
#
# Headless runs (claude -p with bypassPermissions) already deny AskUserQuestion
# themselves; this hook covers an /overnight run inside an interactive session.

cat >/dev/null
[ "${OVERNIGHT:-}" = "1" ] || exit 0
printf 'guard: unattended run, nobody can answer. Take the safe default and note it in the report, or if the choice sits behind an OPEN marker, skip the task and add the question to Decisions open in docs/tasks.md.\n' >&2
exit 2
