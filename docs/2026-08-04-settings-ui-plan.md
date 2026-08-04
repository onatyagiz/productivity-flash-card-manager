# Development plan: settings / logs / decks UI

**Date:** 2026-08-04  
**Status:** Ready for approval — then implement on `feature/settings-ui`  
**Amended:** 2026-08-04 — GUI toolkit changed from tkinter to a local web UI designed in Claude Design. See Locked decisions.  
**Repo:** https://github.com/onatyagiz/productivity-flash-card-manager  
**Depends on:** existing CLI (`check`, `sync`, `export-csv`, …) and skip-and-continue logging

---

## Goal

A basic interface so day-to-day use does not require the Terminal or hand-editing TOML:

1. **Run** — Check, Sync, Sync dry-run, Start Anki (primary); Export CSV / Mark imported / Migrate (secondary)
2. **Edit config** — source file, AnkiConnect URL, logging, unknown-deck policy
3. **View logs** — especially `SKIP` lines from invalid pending cards
4. **Manage deck allowlist** — add / remove decks (what “new categories” meant in practice)

Typical loop: configure → fix allowlist → run sync → inspect skips → fix → re-run.

---

## Locked decisions

| Question | Decision |
|---|---|
| “New categories” means? | **Deck allowlist** only. Markdown `Category:` tags stay free-form; no tag UI in v1. |
| Surface order | **Settings backend → CLI → local web UI.** Shared `settings` module; UI is a thin shell. |
| Run bar (v1 primary) | **Check / Sync / Sync dry-run / Start Anki.** Export CSV, Mark imported, Migrate live under a secondary “More…” menu (or CLI-only until polish). |
| Config path | Keep `~/.config/flashcards/config.toml`. |
| GUI toolkit | **Local web UI** — stdlib `http.server.ThreadingHTTPServer` + JSON API + vanilla HTML/CSS/JS. Still zero new deps. **Amended 2026-08-04; supersedes the earlier tkinter decision.** |
| Design system | Components authored and reviewed in **Claude Design** (`claude.ai/design`), synced into `src/flashcards/webui/`. |
| Binding | `127.0.0.1` on an ephemeral port, single user, no auth. Never `0.0.0.0`. |
| TOML write | Hand-write serializer in `config.py` (stdlib `tomllib` is read-only). No `tomli-w`. |
| Entry points | `flashcards` gains `config` / `decks` / `logs` / `ui`. Optional console script `flashcards-ui` → same `ui` command. |

---

## Naming

| Term | Meaning today | v1 UI |
|---|---|---|
| **Deck** | Anki deck; must be on `deck_allowlist` | List / add / remove / suggest-from-pending |
| **Category** | Free-form topic → Anki tag | Out of scope |

---

## Non-goals (v1)

- Markdown card editor
- Anki browser / review UI
- Auto-allowlisting unknown decks without user action
- Remote access, multi-user, or auth (server binds `127.0.0.1` only)
- Build step, bundler, or frontend framework (hand-written HTML/CSS/JS only)
- Category/tag dictionary
- Cross-platform Start Anki (script is macOS `open -a Anki` today; GUI calls it and surfaces failures clearly)

---

## Current gaps (codebase)

| Need | Today |
|---|---|
| Config write | `load_config` only; missing file → in-memory defaults, never persisted |
| Logs | stderr + default `~/.local/state/flashcards/flashcards.log`; no viewer |
| New decks | Edit TOML or change `DEFAULT_DECK_ALLOWLIST` in code |
| CLI source requirement | `main()` always calls `resolve_source` — **blocks** pure config/decks/logs commands; refactor so only Run commands need a source file |
| Start Anki | `scripts/start-anki.sh` only; not wired into CLI/Python |

**Prerequisite:** config **write** (`save_config`) + `ensure_user_config` / `config init`.

---

## Approach

| | Form | Pros | Cons |
|---|---|---|---|
| **A** | CLI (`config`, `logs`, `decks`) | Fits existing tool; testable; scriptable | Less visual |
| **B** | Local web UI (stdlib `http.server`) | Real layout control; design system lives in Claude Design; zero new deps | Server lifecycle; browser tab, not a native window |
| **C** | tkinter | Native window; no browser | Plain look; layout limits — **superseded 2026-08-04** |

**Ship A then B** on one `flashcards.settings` API. If time is short after backend+CLI, the web UI alone on that API still meets the goal.

---

## Product surface (v1)

### Run (primary)

Layout: persistent **top Run bar** + tabbed panes below (`Config | Decks | Logs`). Run stays visible on every tab.

| Action | Behaviour |
|---|---|
| **Check** | Validate source; show counts + errors/warnings in output pane |
| **Sync** | Import pending via AnkiConnect; show `SyncResult.summary()` |
| **Sync (dry-run)** | No Anki writes, no `Imported` write-back |
| **Start Anki** | Run `scripts/start-anki.sh` (resolve path relative to package/repo); show stdout/stderr; disable Sync or show “AnkiConnect not ready” until success/timeout |
| **Export CSV** / **Mark imported** / **Migrate** | Secondary menu; same behaviour as CLI |

Run rules:

- Use the **currently loaded (saved) config**. If the Config form has unsaved edits, warn and require Save or Discard before Run.
- Append command output to the **Logs / Output** pane (same lines as CLI logging).
- Disable Run buttons while a command is in flight. The server runs the command on a worker thread and the page polls `GET /api/run/status` until it reports done.
- Surface exit status clearly (ok vs “synced with skips” vs hard failure).

### Config

Editable (1:1 with `Config`):

- `source_file` (text + browse)
- `anki_connect_url`
- `unknown_deck` (`error` \| `warn`)
- `logging.level` (`DEBUG` \| `INFO` \| `WARNING` \| `ERROR`)
- `logging.file` (empty = stderr only)
- Config path in use (read-only)

Actions: **Save**, **Reset to defaults** (in-memory; Save to persist), **Open config folder**.

### Logs / output

- Active log file path
- Tail last N lines (default **200**)
- Filters: All / `SKIP` only / `ERROR` only
- Same pane shows last **Run** output (clearly labeled or sectioned)
- Actions: **Refresh**, **Open in editor**, **Copy**, **Clear log** (confirm)

Auto-follow / live tail: defer past v1 unless trivial.

### Decks (allowlist)

- List `deck_allowlist`
- **Add** (reject empty / duplicates — clear error, not silent no-op)
- **Remove** (confirm)
- **Suggest from pending** — scan source Markdown for distinct `Deck:` values not in the allowlist; multi-select add
- After add → user can Sync again immediately

---

## Architecture

```text
┌──────────────────────────────────────┐
│  browser @ 127.0.0.1  (`flashcards   │
│  ui` starts it)   +   CLI            │
│  Run: Check / Sync / Start Anki      │
└──────────────────┬───────────────────┘
                   ▼  JSON over HTTP
┌──────────────────────────────────────┐
│  flashcards.webui  (stdlib server)   │
│  static files + /api/* endpoints     │
└──────────────────┬───────────────────┘
                   ▼
┌──────────────────────────────────────┐
│  flashcards.settings                 │
│  save / ensure config, decks, logs   │
│  start_anki() helper                 │
├──────────────────────────────────────┤
│  existing command layer (unchanged)  │
│  check / sync / export-csv / …       │
└──────────────────┬───────────────────┘
                   ▼
   config.toml + source.md + Anki + log file
```

Rules:

- No UI logic in `sync.py` / `validator.py`.
- Web UI / CLI call `settings` for config/decks/logs, and existing `run_sync` / `cmd_check` / etc. for Run.
- `webui` contains **no** flashcard logic — it only translates HTTP to `settings` / command-layer calls.
- Refactor `cli.main` so `config` / `decks` / `logs` / `ui` do **not** require a resolvable source file.

### Modules

| Piece | Role |
|---|---|
| `settings.py` | `ensure_user_config`, deck CRUD, `read_log_lines`, `suggest_unknown_decks`, `start_anki` |
| `config.py` | Keep `load_config`; add `save_config` (hand-written TOML) |
| `cli.py` | Subcommands `config`, `decks`, `logs`, `ui`; skip `resolve_source` for those |
| `webui/server.py` | `ThreadingHTTPServer` on `127.0.0.1`, ephemeral port, opens browser; `/api/*` JSON handlers; run-job worker thread |
| `webui/static/` | `app.css`, `app.js`, `index.html` — **synced from the Claude Design project** |
| `pyproject.toml` | Ship `webui/static/*` as package data; optional `flashcards-ui` console script |

Default paths (unchanged):

- Config: `~/.config/flashcards/config.toml`
- Log: `~/.local/state/flashcards/flashcards.log`

---

## Task breakdown

### Milestone 0 — Spec lock

- [x] GitHub repo connected
- [x] Branch `feature/settings-ui` created
- [x] Categories = deck allowlist
- [x] CLI then GUI; Run bar primary actions decided
- [x] Owner approves this plan (amended web-UI version) → start Milestone 1, 2026-08-04

### Milestone 1 — Settings backend (no UI)

1. `save_config(Config, path)` — round-trip TOML; preserve key order roughly matching `config.example.toml`
2. `ensure_user_config(path)` — create from defaults if missing; **never overwrite** existing without `--force`
3. `add_deck` / `remove_deck` / `list_decks` — mutate allowlist + save
4. `suggest_unknown_decks(source_path, config)` — pending (or all) cards’ decks not in allowlist
5. `read_log_lines(path, *, limit=200, skip_only=False, error_only=False)` → `list[str]`
6. `start_anki(timeout=60, url=...)` — invoke script or inline equivalent; return success/failure + messages
7. Unit tests: round-trip; init idempotent; deck add/remove/duplicate; log filters; missing log → empty + message

**Done when:** pytest covers the above; `flashcards config init` creates a real file.

### Milestone 2 — CLI

```bash
flashcards config show
flashcards config init [--force]
flashcards config set <key> <value>
  # keys: source_file, anki_connect_url, unknown_deck, logging.level, logging.file

flashcards decks list
flashcards decks add <name>
flashcards decks remove <name>
flashcards decks suggest          # print unknown decks from source file

flashcards logs [--skip|--error] [--limit N] [--path]
flashcards ui                     # Milestone 3
```

CLI notes:

- `config` / `decks list|add|remove` / `logs` work without `--file` when only config/log paths are needed.
- `decks suggest` and Run commands still need a resolvable source file.

**Done when:** `decks add English` (or similar) unblocks a card that previously logged `deck 'X' not in allowlist` on the next sync.

### Milestone 3 — Web UI

Control panel for running the tool, not settings-only.

**3a — Design (Claude Design project)** — ✅ **done 2026-08-04, approved**

Project `Flashcards Control Panel` (`08a04370-2d01-4d7b-b937-5ffe4efe2759`), mirrored in `design/`.
Components authored and reviewed at `claude.ai/design`, then synced into `webui/static/`:

- `tokens` — color, spacing, type scale; light + dark
- `run-bar` — Check / Sync / Sync dry-run / Start Anki + More… ; idle, running, disabled states
- `config-form` — the six fields, with validation and dirty-state styling
- `decks-panel` — allowlist rows, Add, Remove-confirm, Suggest multi-select
- `logs-panel` — tail area, All / SKIP / ERROR filter, Run-output section
- `status-banner` — ok / synced-with-skips / hard failure

**3b — Server (`webui/server.py`)**

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/config` | current saved `Config` + config path |
| PUT | `/api/config` | validate + `save_config` |
| GET | `/api/decks` | `deck_allowlist` |
| POST | `/api/decks` | `add_deck` |
| DELETE | `/api/decks/<name>` | `remove_deck` |
| GET | `/api/decks/suggest` | `suggest_unknown_decks` |
| GET | `/api/logs?filter=&limit=` | `read_log_lines` |
| POST | `/api/run/<command>` | start Check / Sync / dry-run / Start Anki on a worker thread |
| GET | `/api/run/status` | in-flight flag, output lines, exit status |

- `127.0.0.1` only, ephemeral port, `webbrowser.open` on start, Ctrl-C to stop.
- One run job at a time; a second `POST /api/run/*` while busy returns 409.
- Entry: `flashcards ui`.

**Done when:** open UI → Sync → see summary → add skipped deck in Decks → Sync again — no Terminal required.

### Milestone 4 — Polish

- README: UI day-to-day flow + CLI fallback
- On unknown-deck `SKIP`, log/UI hint: `flashcards decks add '<name>'`
- CLI tests via `main([...])`
- Manual smoke: Start Anki → Sync → Logs show SKIP/summary
- Wire `flashcards-ui` console script if useful

---

## Test list

### Backend

- [x] Save then load preserves allowlist and logging paths
- [x] `config init` does not clobber without `--force`
- [x] Add deck appends and persists; duplicate → clear error
- [x] Remove unknown deck → clear error
- [x] Suggest returns only decks absent from allowlist
- [x] Log reader: last N; `--skip` keeps only `SKIP` lines
- [x] Missing log file → empty + message (no crash)
- [x] `start_anki` times out instead of hanging; non-macOS fails fast

### CLI

- [x] `config` / `decks` / `logs` succeed without source file when appropriate
- [x] `decks add` then `check` no longer flags that deck as unknown
- [x] `logs --skip` exit 0 when file exists
- [x] `config set` rejects unknown keys and invalid values without writing

### Web API (automated)

- [ ] `PUT /api/config` with a bad `unknown_deck` → 400, file unchanged
- [ ] `POST /api/decks` duplicate → 409 with a clear message
- [ ] `GET /api/logs?filter=skip` returns only `SKIP` lines
- [ ] Second `POST /api/run/sync` while a job is in flight → 409
- [ ] Server binds `127.0.0.1`, not `0.0.0.0`

### Web UI (manual / light)

- [ ] Save config, reload page, values persist
- [ ] Add deck in UI → TOML updated
- [ ] Logs tab shows a known SKIP from a fixture
- [ ] Check / Sync dry-run / Sync match CLI behaviour
- [ ] Start Anki enables Sync when Anki was closed (macOS)
- [ ] Run buttons disabled while a command runs
- [ ] Unsaved config edits block Run with a clear prompt
- [ ] Renders correctly in light and dark

---

## Delivery order

1. Backend write + deck CRUD + log read + start_anki helper  
2. CLI `config` / `decks` / `logs`  
3. Web UI — design in Claude Design, then server + Run bar first-class + Config / Decks / Logs  
4. Polish (README, SKIP hints, optional `flashcards-ui`)

---

## Risks / notes

- **CLI source gate:** today’s `main()` always resolves a source file — must change first or early in Milestone 2.
- **Start Anki is macOS-only** for now; non-macOS should get a clear error, not a hang.
- **Unsaved form state:** never silently run with stale disk config while the form shows different values.
- **Localhost binding:** bind `127.0.0.1`, never `0.0.0.0` — the API writes config and runs commands with no auth.
- **Design drift:** `webui/static/` is generated from the Claude Design project. Edit there and re-sync; hand-edits to `static/` will be overwritten.
- **No browser available:** `webbrowser.open` can silently fail — always print the URL to stderr as well.
- **Script path:** when installed via pip, `scripts/start-anki.sh` may not be next to the package; resolve via repo-relative path in dev, document limitation, or vendor a small Python wait-loop in `settings.start_anki`.

---

## Explicit hold — released

~~Do not start Milestone 1 until this plan is approved.~~
**Released 2026-08-04:** owner approved the amended plan. Implementation proceeds on
`feature/settings-ui`, tests written before implementation.
