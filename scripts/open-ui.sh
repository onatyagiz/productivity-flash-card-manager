#!/bin/bash
# Launch the Flashcards web UI with no preliminary steps.
# Uses absolute paths so it works when run from a Desktop shortcut.
set -euo pipefail
ROOT="/Users/yagizonat/Documents/Projects/productivity-flash-card-manager"
exec "$ROOT/.venv/bin/flashcards" ui
