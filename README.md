# productivity-flash-cards

CLI that turns Q/A entries in a Markdown file into Anki cards, via AnkiConnect (primary) or CSV export (fallback). Designed for a continuously growing file that agents append to; every run imports only the cards that haven't been imported yet.

## Install

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/flashcards --help
```

Requires Python 3.11+. For the `sync` command, Anki must be running with the [AnkiConnect](https://ankiweb.net/shared/info/2055492159) add-on installed.

## Card format

```markdown
**Q:** What is a Pull Request (PR)?
**A:** A formal request to merge commits from one branch into another.
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:**
```

- `Q`/`A` → Anki Front/Back (Basic note type). Answers may span multiple lines.
- `Category` → an Anki tag (spaces become underscores: `Data Engineering` → `Data_Engineering`).
- `Deck` → the Anki deck; must be in the configured allowlist.
- `Imported` empty → card is pending; a date means it's already in Anki and will be skipped.

## Configuration

Copy `config.example.toml` to `~/.config/flashcards/config.toml` (or pass `--config PATH`):

```toml
source_file = "~/.claude/personal/new-concepts.md"
anki_connect_url = "http://127.0.0.1:8765"
taxonomy_file = "~/.claude/personal/taxonomy.toml"
unknown_deck = "error"       # or "warn"
unknown_category = "error"   # or "warn"

[logging]
level = "INFO"
file = ""                # optional log file path

[llm]                    # Review-tab proposals; see "LLM API keys" below
default = "anthropic:claude-haiku-4-5"
models = [
  "anthropic:claude-haiku-4-5",         # fast default
  "anthropic:claude-opus-4-8",          # strongest Claude
  "openai:gpt-5-mini",
  "gemini:gemini-2.5-flash",
  "gemini:gemini-3.1-pro-preview",      # strong reasoning — mathematics cards
]
timeout = 60
keys_file = "~/.config/flashcards/llm-keys.env"
```

The source file is resolved in this order: `--file` flag → `source_file` in config → `FLASHCARDS_SOURCE` env var.

## LLM API keys

The Review tab's "Propose rewrite" button and `flashcards llm-ping` call an
LLM provider (Anthropic, OpenAI, or Gemini — pick per call from
`[llm].models`). Keys are looked up in two places, in this order:

1. Environment variables: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`,
   `GEMINI_API_KEY` (these always win when set).
2. The keys file (`[llm].keys_file`, default
   `~/.config/flashcards/llm-keys.env`) — an env-style file, `chmod 600`,
   deliberately **outside every git repo**:

```bash
# ~/.config/flashcards/llm-keys.env
export ANTHROPIC_API_KEY="sk-ant-..."
export OPENAI_API_KEY=""
export GEMINI_API_KEY=""
```

Easiest setup: open the UI → Config tab → **LLM API keys** card. Paste a key
into the provider field and hit **Save keys** — the file is created with the
template and `chmod 600` if it doesn't exist yet. Saved keys show only their
last four characters. **Test connection** sends a trivial prompt to the
default model. The Browse… button relocates the keys file; the path is part
of the normal config save.

From the terminal, `flashcards llm-ping` (optionally
`--model gemini:gemini-2.5-flash`) verifies a key end to end. Because the
file is sourceable, `source ~/.config/flashcards/llm-keys.env` also works in
an interactive shell.

Never put keys in `config.toml`, the project repo, or `~/.claude/personal`
(that directory auto-commits and pushes).

## The taxonomy

Categories and decks live in one shared file, `~/.claude/personal/taxonomy.toml`,
read by every card-writing agent (Claude Code, Cursor, Gemini, …) and by this
tool:

- **Categories are open** — `[categories].names` is a flat list any agent may
  extend when nothing fits.
- **Decks are gated** — agents pick from `[decks].approved`; a deck that
  doesn't exist yet goes into `[decks.proposed]` (with date and agent name),
  and cards using it are **held** out of Anki until you promote the deck
  (`flashcards decks add <name>`, or the Promote button in the UI). Reject a
  proposal in the UI or by deleting its line.

When `~/.claude/personal` is a git repository, the tool pulls before every
sync and auto-commits + pushes after any write — see
`docs/personal-repo-setup.md`. Without a repo, git integration stays off.

The one-time migration to canonical category names
(calculus→Mathematics, AI/Machine Learning→AI/ML) lives in
`scripts/migrate_categories.py` (dry-run by default; `--apply` to write,
`--anki` to rename existing Anki tags).

## Commands

All commands accept `--file/-f`, `--config`, `-v` (DEBUG logging), `-q` (warnings only).

```bash
# Validate the file without touching anything
flashcards check

# Launch Anki (macOS) and wait until AnkiConnect is ready
scripts/start-anki.sh          # optional timeout in seconds, default 60

# Open the local web control panel (browser on 127.0.0.1)
flashcards ui
# or: scripts/open-ui.sh

# Preview, then import pending cards via AnkiConnect (writes Imported dates back)
flashcards sync --dry-run
flashcards sync

# CSV fallback when Anki isn't running (does NOT mark cards as imported)
flashcards export-csv -o pending.csv
# ... import pending.csv in Anki (File → Import), then:
flashcards mark-imported --from-csv pending.csv

# Add the metadata lines old cards are missing (also in the UI, under "More…")
flashcards reformat --dry-run
flashcards reformat

# Move cards between Anki decks (also in the UI, on the Decks tab)
flashcards migrate "Old Deck" "Software Engineering"            # dry-run listing
flashcards migrate "Old Deck" "Software Engineering" --apply    # execute
flashcards migrate "Software Engineering" "AI/ML" --category "Machine Learning"
```

### Deck-to-deck migration

`flashcards migrate FROM TO` moves every Anki card in deck FROM to deck TO
and rewrites the matching Markdown `Deck:` lines (pending cards included, so
they import into the new deck later). It is a dry run unless `--apply` is
passed. The move uses AnkiConnect's `changeDeck`, which preserves all
scheduling state — intervals, ease, due dates, review history, suspension,
and FSRS memory state travel with the card. The target deck must be an
approved deck in the taxonomy; `--category` narrows the selection to one
category (matched as an Anki tag). Discrepancies between the Markdown file
and Anki are reported as warnings, never blocking. The same operation is
available on the web UI's Decks tab ("Move cards between decks": pick the
two decks, Preview, then the count-labelled Move button applies it).

### CSV import settings in Anki

When importing the exported CSV: field 1 → Front, field 2 → Back, field 3 → Deck, field 4 → Tags. The first row is a header — enable "Field of first row is..." accordingly, and pick the Basic note type.

## Typical workflow

1. An agent appends new cards to the Markdown file over time.
2. Run `scripts/start-anki.sh && flashcards sync` (or open Anki yourself first).
3. Only pending cards are imported; their `Imported:` dates are written back.
4. Re-running is a no-op until new cards appear.

Failures are per-card: a card that Anki rejects stays pending and is retried next run. A card that already exists in Anki (duplicate Front) is skipped and marked imported.

## First-time setup for an existing file

```bash
cp ~/.claude/personal/new-concepts.md ~/.claude/personal/new-concepts.md.bak
flashcards reformat                                 # add the missing metadata lines
# ... fill in the blank Deck: lines by hand ...
flashcards check                                    # should report 0 errors
flashcards sync --dry-run                           # preview
flashcards sync                                     # import for real
```

### Reformat

`flashcards reformat` gives every card the metadata lines the format declares, inserting whatever is absent and leaving everything that already exists untouched — nothing is reordered, rewritten or removed. `--dry-run` prints the diff without writing.

It never fills in a value, so a card with no deck gets an empty `* **Deck:**` line rather than a guess. Those cards keep getting skipped by `sync` until you name a deck; the log says which ones.

The expected layout lives in [src/flashcards/formats/default.json](src/flashcards/formats/default.json). Adding a JSON file to that directory defines another format, selectable with `--format <name>`.

## Desktop shortcut (macOS)

`scripts/open-ui.sh` starts the UI with absolute paths (no `activate` / `cd` needed). A Desktop app can wrap it so one double-click opens Terminal and the control panel.

The applet must not `do script` the path alone. A new Terminal window runs a login zsh; oh-my-zsh’s “Would you like to update? [Y/n]” reads one character from the TTY and can swallow the leading `/`, so zsh then tries `Users/.../open-ui.sh` and fails. `scripts/open-ui.applescript` prefixes `:;` (harmless if the `/` survives, still valid if one character is eaten) and `exec`s bash without rc files.

### Rebuild `Flashcards UI.app`

If you move the project or need to recreate the Desktop app:

```bash
# 1. Ensure the paths in scripts/open-ui.sh and scripts/open-ui.applescript
#    match this machine
# 2. Rebuild the app on the Desktop:
rm -rf ~/Desktop/Flashcards\ UI.app
osacompile -o ~/Desktop/Flashcards\ UI.app \
  /Users/yagizonat/Documents/Projects/productivity-flash-card-manager/scripts/open-ui.applescript
```

Replace both paths if the repo lives somewhere else. Changing only `open-ui.sh` does **not** require rebuilding the app — the applet just runs that script. Changing how Terminal is invoked does (edit `open-ui.applescript`, then rebuild).

First launch may show a Gatekeeper prompt: right-click the app → **Open** once. Ctrl-C in the Terminal window stops the server.

## Troubleshooting

- **Invalid cards no longer block the whole sync.** Bad pending cards are skipped and left unmarked; good ones still import. Each skip is logged as `SKIP line N | question | reason` on stderr and in the log file (default `~/.local/state/flashcards/flashcards.log`). Exit code is `1` if any were skipped or failed.
- `Cannot reach AnkiConnect` — Anki isn't running or the add-on isn't installed. Use `export-csv` as a fallback, or `scripts/start-anki.sh` first. From the UI, Sync tries to start Anki automatically.
- `flashcards check` still lists every schema/allowlist problem without importing anything.
- Set `logging.file = ""` in config to disable the log file (stderr only).
- Blank `Deck:` on a card skips with `missing Deck` even if that topic is on the allowlist — `Category` is the Anki tag; `Deck` must name the deck. `reformat` adds the line but deliberately leaves the value to you.

## Development

```bash
.venv/bin/python -m pytest    # 221 tests, no live Anki needed
```

Layout: `src/flashcards/` — `parser` (Markdown → cards), `validator` (schema + allowlist), `card_format` + `formats/*.json` (the expected card layout), `writeback` (surgical `Imported:` edits), `anki` (AnkiConnect client), `sync` / `csv_io` / `reformat` (commands), `cli` (argparse wiring).
