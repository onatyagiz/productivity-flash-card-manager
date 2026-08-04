# Development plan: settings / logs / decks UI

**Date:** 2026-08-04  
**Status:** Draft — do not implement until GitHub repo exists and this plan is approved  
**Depends on:** existing CLI (`check`, `sync`, `export-csv`, …) and skip-and-continue logging

---

## Goal

A basic interface to:

1. **Run the program** — check, sync (incl. dry-run), start Anki if needed, export-csv / mark-imported / migrate as secondary actions
2. **Edit configuration** (source file, AnkiConnect URL, logging, unknown-deck policy)
3. **Access logs** (especially `SKIP` lines from invalid pending cards)
4. **Add / remove allowlisted decks** (the practical “new categories” problem)

without depending on the Terminal for day-to-day use, and without hand-editing TOML.

The settings/logs/decks panels exist to support that run loop: configure → fix allowlist → run sync → inspect skips in the log → fix → re-run.

---

## Naming clarification

| Term in Markdown / Anki | Meaning today | UI treatment in this plan |
|---|---|---|
| **Deck** | Broad Anki deck; must be on `deck_allowlist` | **Primary:** list / add / remove |
| **Category** | Free-form topic → Anki tag | **Out of scope v1** (no allowlist; agents invent freely) |

“Adding new categories” in the user request is interpreted as **managing the deck allowlist** (e.g. adding `English`, `Mathematics`). A Category/tag dictionary can be a later optional milestone if needed.

---

## Non-goals (v1)

- Full Markdown card editor
- Anki browser / review UI
- Auto-allowlisting unknown decks without user action
- Web app / remote access
- Fancy visual design system

---

## Current gaps

| Need | Today |
|---|---|
| Config | `load_config` is read-only; no `save_config`. User may never have `~/.config/flashcards/config.toml`. |
| Logs | Written to stderr + default `~/.local/state/flashcards/flashcards.log`; no viewer. |
| New decks | Edit TOML or change `DEFAULT_DECK_ALLOWLIST` in code. |
| Categories/tags | Already free-form in Markdown; no registry. |

**Prerequisite for any UI:** config **write** (serialize `Config` → TOML) and create a real config file on first save / `config init`.

---

## Approach options

| | Form | Pros | Cons |
|---|---|---|---|
| **A** | CLI subcommands (`config`, `logs`, `decks`) | Fits existing tool; no GUI deps; scriptable | Less visual |
| **B** | Small **tkinter** window (stdlib) | True UI; zero new deps | Plain macOS look; more UI code |
| **C** | Local web page | Nice layout, easy log scrolling | New deps + server lifecycle |

**Recommendation:** **A then B** — build a shared **settings API layer** + CLI first (testable), then a thin tkinter shell that calls the same functions.

If only one surface is shipped: **B** on top of the same `settings` module is enough.

---

## Product surface (v1)

### 0. Run (primary)

Always visible (toolbar / top bar / dedicated **Run** tab — pick one layout in Milestone 3):

| Action | Behaviour |
|---|---|
| **Check** | Validate source file; show counts + errors/warnings in an output pane |
| **Sync** | Import pending via AnkiConnect; show summary (`added` / `skipped_invalid` / `failed`) |
| **Sync (dry-run)** | Same as sync with no Anki writes / no `Imported` write-back |
| **Start Anki** | Invoke `scripts/start-anki.sh` (or equivalent) and wait until AnkiConnect is ready; disable Sync until ready or show status |
| **Export CSV** | Optional secondary; pick output path |
| **Mark imported** | Optional secondary; after manual CSV import |

Run behaviour rules:

- Use the **currently loaded config** (and warn if there are unsaved form edits).
- Stream or append command output into the **Logs / Output** pane so the user sees the same lines as the CLI.
- Disable Run buttons while a command is in flight; run long work off the UI thread (tkinter: background thread + `after()` to refresh the pane).
- Exit / result status shown clearly (e.g. success vs “synced with skips”).

### 1. Configuration

Editable fields (map 1:1 to current config):

- `source_file` (path text / browse)
- `anki_connect_url`
- `unknown_deck` (`error` \| `warn`)
- `logging.level`
- `logging.file` (empty = stderr only)
- Path to config file in use (read-only label)

Actions: **Save**, **Reset to defaults**, **Open config folder**.

### 2. Logs / output

- Show path of active log file
- Tail last N lines (default 200); optional auto-refresh later
- Filter: All / `SKIP` only / `ERROR` only
- Live pane also shows output from the last **Run** action
- **Open in default editor**, **Clear log** (with confirm), **Copy**, **Refresh**

### 3. Decks (allowlist)

- List current `deck_allowlist`
- **Add** deck (reject empty / duplicates)
- **Remove** (confirm)
- Optional: **Suggest from pending cards** — scan source Markdown for `Deck:` values not in the allowlist (the `English` class of problem)
- After adding a suggested deck, user can immediately hit **Sync** again

---

## Architecture

```text
┌──────────────────────────────────────┐
│  CLI  and/or  tkinter                │
│  Run bar: Check / Sync / Start Anki  │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  flashcards.settings                 │
│  load / save config, decks, logs     │
├──────────────────────────────────────┤
│  existing command layer (unchanged)  │
│  check / sync / export-csv / …       │
│  (+ start-anki helper)               │
└──────────────────┬───────────────────┘
                   ▼
   config.toml + source.md + Anki + log file
```

- No UI code in `sync.py` / `validator.py`.
- GUI/CLI call `settings` for config/decks/logs, and call existing `run_sync` / `cmd_check` / etc. for Run actions (do not reimplement import logic in the UI).

### New / changed modules

| Piece | Role |
|---|---|
| `settings.py` | `save_config`, `ensure_user_config`, deck CRUD, `read_log_lines(...)` |
| `config.py` | Keep `load_config`; add TOML dump (`tomllib` is read-only → hand-write TOML or optional `tomli-w`; prefer hand-write for zero runtime deps) |
| `cli.py` | Subcommands: `config`, `decks`, `logs`, plus existing `check`/`sync`/…; optional `ui` |
| `ui.py` | tkinter: Run controls + tabs Config / Decks / Logs |
| `pyproject.toml` | Entry point `flashcards-ui` and/or `flashcards ui` |

Default paths (unchanged unless UI exposes them):

- Config: `~/.config/flashcards/config.toml`
- Log: `~/.local/state/flashcards/flashcards.log`

---

## Task breakdown

### Milestone 0 — Spec lock (before coding)

- [ ] Confirm “categories” = **deck allowlist** (not Markdown `Category:` tags)
- [ ] Confirm UI form: CLI-only / tkinter / both
- [ ] Confirm config path stays `~/.config/flashcards/config.toml`
- [ ] GitHub repo created; this plan reviewed

### Milestone 1 — Settings backend (no UI yet)

1. `ensure_user_config()` — if missing, write from defaults  
2. `save_config(Config, path)` — round-trip TOML  
3. `add_deck` / `remove_deck` / `list_decks` — mutate allowlist + save  
4. `read_log(path, *, limit, level_filter, skip_only)` → `list[str]`  
5. Unit tests: round-trip config; add/remove deck; filter SKIP lines from a fixture log  

**Done when:** pytest covers save/load and deck mutations; `flashcards config init` creates a real file.

### Milestone 2 — CLI interface

```bash
flashcards config show
flashcards config init
flashcards config set source_file ~/.claude/personal/new-concepts.md

flashcards decks list
flashcards decks add English
flashcards decks remove Politics

flashcards logs              # last 200 lines
flashcards logs --skip       # SKIP lines only
flashcards logs --path       # print log file path
# flashcards logs --follow   # optional; can defer
```

**Done when:** Adding a deck via CLI unblocks a card that previously logged `deck 'X' not in allowlist` on the next sync.

### Milestone 3 — GUI (required if a visual interface is chosen)

The GUI is a **control panel for running the tool**, not settings-only.

- Persistent **Run** controls: Check, Sync, Sync (dry-run), Start Anki  
- Tabs: **Config | Decks | Logs** (or equivalent panes)  
- Config: form fields + Save  
- Decks: listbox + entry + Add/Remove  
- Logs: scrolled text + Refresh + “SKIP only” + Open file; also shows last Run output  
- Entry point: `flashcards ui` or `flashcards-ui`  
- Background thread for Sync/Check so the window does not freeze  

**Done when:** a user can open the UI, hit Sync, see the summary, fix a skipped deck via Decks, and Sync again — without using the Terminal.

### Milestone 4 — Polish

- README: day-to-day flow via UI (and CLI fallback)  
- On sync `SKIP` for unknown deck, suggest: `flashcards decks add '<name>'` (and mirror that hint in the UI output pane)  
- CLI tests via `main([...])`  
- Manual smoke: Start Anki → Sync → Logs show SKIP/summary

---

## Test list

### Backend

- [ ] Save then load config preserves allowlist and logging paths  
- [ ] `config init` is idempotent (does not clobber existing without `--force`)  
- [ ] Add deck appends and persists; duplicate add is no-op or clear error  
- [ ] Remove unknown deck errors clearly  
- [ ] Log reader returns last N lines; skip filter keeps only `SKIP` lines  
- [ ] Missing log file → empty result + clear message (not crash)

### CLI

- [ ] `decks add` then `check` no longer flags that deck as unknown  
- [ ] `logs --skip` exit 0 when file exists  

### GUI (manual / light)

- [ ] Save config, restart UI, values persist  
- [ ] Add deck in UI, confirm TOML updated  
- [ ] Logs tab shows a known SKIP line from a fixture  
- [ ] **Check** from UI reports the same counts as CLI `check`  
- [ ] **Sync (dry-run)** from UI adds nothing to Anki and does not write `Imported`  
- [ ] **Sync** from UI imports pending cards and refreshes log/output pane  
- [ ] **Start Anki** enables a successful Sync when Anki was closed  
- [ ] Run buttons disabled while a command is running  

---

## Suggested delivery order

1. Backend write + deck CRUD + log read  
2. CLI wrappers for config/decks/logs (Terminal still works)  
3. GUI with **Run controls first-class**, plus Config / Decks / Logs panes  

---

## Open questions

1. Confirm: “new categories” = **deck allowlist**, not Markdown `Category:` tags?  
2. Ship **CLI first**, then GUI, or GUI as soon as the settings backend exists?  
3. Should **Export CSV / Mark imported / Migrate** appear in the Run bar in v1, or only Check / Sync / Start Anki?

---

## Explicit hold

**Do not start Milestone 1 until** the GitHub repository exists and the owner unblocks implementation. This document is planning only.
