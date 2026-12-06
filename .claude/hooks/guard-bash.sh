#!/bin/sh
# PreToolUse hook on Bash. Registered once in ~/.claude/settings.json.
#
# Always:        refuses `git commit` while the current branch is main or master, unless
#                the project opts out with a .claude/allow-main-commits file at its root;
#                refuses --no-verify on commit, push and merge, and any change to
#                core.hooksPath, so the pre-commit hook that runs the tests cannot be skipped.
# OVERNIGHT=1, or CLAUDE_CODE_REMOTE=true (a cloud session):
#                also refuses pushes to main, force pushes, merges, `gh pr merge`,
#                recursive deletes, and any command matching a pattern in the
#                project's optional .claude/overnight-deny.txt (one regex per line,
#                # comments allowed). Without either, those checks are skipped.
#
# Lives in each project as .claude/hooks/guard-bash.sh, registered in the project's
# .claude/settings.json, so it travels into fresh clones and cloud sessions. The copy
# linked into ~/.claude covers everything else on the machine.
#
# Blocks with exit 2 and the reason on stderr, which Claude Code shows to the model.
# Exits 0 on anything it cannot parse, so a broken input never blocks ordinary work.

INPUT=$(cat)
PARSED=$(printf '%s' "$INPUT" | python3 -c '
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
print(d.get("cwd") or "")
print(d.get("tool_input", {}).get("command") or "", end="")
' 2>/dev/null) || exit 0
CWD=$(printf '%s\n' "$PARSED" | head -n 1)
CMD=$(printf '%s\n' "$PARSED" | tail -n +2)
[ -n "$CMD" ] || exit 0
[ -n "$CWD" ] || CWD="${CLAUDE_PROJECT_DIR:-.}"

deny() { printf 'guard: %s\n' "$1" >&2; exit 2; }
has() { printf '%s' "$CMD" | grep -Eq -- "$1"; }
# The git subcommand's own segment: from "git <sub>" to the next ; & or |, so a flag
# elsewhere in a compound command (sed -n, grep -n) is not mistaken for a git flag.
segment() { printf '%s' "$CMD" | grep -Eo -- "${GIT}$1[^;&|]*"; }

GIT='(^|[^A-Za-z])git( -C [^ ]+)? '
BRANCH=$(git -C "$CWD" branch --show-current 2>/dev/null)

# Always: no commits on main, unless the project opts out. A project that works on main
# alone, with no branches, says so with a .claude/allow-main-commits file at its root.
if has "${GIT}commit( |$)"; then
  case "$BRANCH" in
    main|master)
      TOP=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null)
      [ -n "$TOP" ] && [ -f "$TOP/.claude/allow-main-commits" ] ||
        deny "commits on $BRANCH are refused. Create a branch named after the task ID first." ;;
  esac
fi

# Always: hooks are never skipped. The pre-commit hook is what keeps a red commit out.
segment 'commit' | grep -Eq -- '(^| )(--no-verify|-n)( |$)' && deny "hooks are never skipped. Make the tests pass, then commit without --no-verify."
segment '(push|merge)' | grep -Eq -- '(^| )--no-verify( |$)' && deny "hooks are never skipped. Drop --no-verify."
has "${GIT}(-c [^ ]*core\.hooksPath|config .*core\.hooksPath)" && deny "hooks are never skipped. core.hooksPath stays .githooks."

# Unattended or cloud: nothing reaches main, nothing is merged, nothing is force-pushed, nothing is deleted recursively.
if [ "${OVERNIGHT:-}" = "1" ]; then WHY="overnight run"
elif [ "${CLAUDE_CODE_REMOTE:-}" = "true" ]; then WHY="cloud session"
else exit 0
fi

if has "${GIT}push( |$)"; then
  has '(^| )(--force|-f|--force-with-lease)( |$)' && deny "$WHY: force pushes are refused."
  has '(^| )(main|master)( |$|:)' && deny "$WHY: pushing to main is refused. Push the task branch and open a draft PR."
  case "$BRANCH" in main|master) deny "$WHY: pushing while on $BRANCH is refused." ;; esac
fi
has "${GIT}merge( |$)" && deny "$WHY: merges are refused. Leave the branch for the morning review."
has '(^|[^A-Za-z])gh pr merge( |$)' && deny "$WHY: merging a PR is refused. Leave it as a draft."
has '(^|[^A-Za-z])rm( -[A-Za-z]+)* -[A-Za-z]*[rR]' && deny "$WHY: recursive deletes are refused."

DENY_FILE="${CLAUDE_PROJECT_DIR:-$CWD}/.claude/overnight-deny.txt"
if [ -f "$DENY_FILE" ]; then
  while IFS= read -r pat || [ -n "$pat" ]; do
    case "$pat" in ''|'#'*) continue ;; esac
    has "$pat" && deny "$WHY: the command matches '$pat' in .claude/overnight-deny.txt."
  done < "$DENY_FILE"
fi

exit 0
