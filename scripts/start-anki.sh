#!/usr/bin/env bash
# Launch Anki (macOS) and wait until AnkiConnect answers.
# Usage: scripts/start-anki.sh [timeout_seconds]
# Exits 0 as soon as AnkiConnect responds; non-zero on timeout.

set -euo pipefail

URL="${ANKI_CONNECT_URL:-http://127.0.0.1:8765}"
TIMEOUT="${1:-60}"

# Older AnkiConnect versions answer a GET with "Anki-Connect"; newer ones
# return JSON like {"apiVersion": "AnkiConnect v.6"}. Match both.
is_up() {
    curl -sS --max-time 2 "$URL" 2>/dev/null | grep -qE "Anki-?Connect"
}

if is_up; then
    echo "AnkiConnect already running at $URL"
    exit 0
fi

echo "Starting Anki..."
open -a Anki

start=$(date +%s)
while true; do
    if is_up; then
        echo "AnkiConnect is ready at $URL"
        exit 0
    fi
    now=$(date +%s)
    if (( now - start >= TIMEOUT )); then
        echo "error: AnkiConnect did not respond within ${TIMEOUT}s at $URL" >&2
        echo "       Is the AnkiConnect add-on installed? (Anki may also be waiting on a profile dialog.)" >&2
        exit 1
    fi
    sleep 1
done
