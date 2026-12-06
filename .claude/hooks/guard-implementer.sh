#!/bin/sh
# PreToolUse hook on Edit, Write and NotebookEdit, scoped to the implementer agent by its
# frontmatter. The implementer writes source and tests only. The documents, the feature
# files, CLAUDE.md, the hooks and the Claude settings belong to the planner and the
# orchestrator, so an edit there is refused with exit 2 and the reason on stderr.
# Exits 0 on anything it cannot parse, so a broken input never blocks ordinary work.

INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
t = d.get("tool_input") or {}
print(t.get("file_path") or t.get("notebook_path") or "", end="")
' 2>/dev/null) || exit 0
[ -n "$FILE" ] || exit 0
ROOT="${CLAUDE_PROJECT_DIR:-$(pwd)}"
case "$FILE" in
  "$ROOT"/*) REL="${FILE#"$ROOT"/}" ;;
  /*) exit 0 ;;
  *) REL="$FILE" ;;
esac
case "$REL" in
  docs/*|CLAUDE.md|.claude/*|.githooks/*)
    printf 'guard: the implementer writes source and tests only. %s is not yours to edit. Say what the plan or the document should say, and stop.\n' "$REL" >&2
    exit 2 ;;
esac
exit 0
