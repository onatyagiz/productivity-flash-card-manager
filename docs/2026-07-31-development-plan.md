# Development plan: Markdown → Anki flashcard importer

**Date:** 2026-07-31
**Based on:** `docs/2026-07-31-flashcard-importer-plan.md` (spec)
**Status:** Ready to execute once spec open decisions are confirmed

This document turns the spec into an ordered, executable task list. Each task has concrete deliverables, the tests it must satisfy (from the spec's Test list), and a definition of done.

---

## Technical choices (locking spec proposals)

| Area | Choice | Rationale |
|---|---|---|
| Language | Python 3.11+ | Already on macOS; stdlib covers most needs |
| CLI framework | `argparse` (stdlib) | 4 subcommands, few flags — `typer` not worth a dependency |
| HTTP | `urllib.request` (stdlib) | AnkiConnect is one local POST endpoint; no need for `httpx` |
| Config format | **TOML** via stdlib `tomllib` | Zero dependencies (PyYAML avoided); read-only parsing is all we need |
| Note type | Anki **Basic** (Front/Back) | Spec proposal |
| Tag normalisation | Spaces → `_`, `/` → `::` is avoided; keep simple: `Data Engineering` → `Data_Engineering` | Anki tags cannot contain spaces |
| Tests | `pytest` + fixtures + mocked HTTP | Only dev dependency |
| Packaging | Plain package + `pyproject.toml`, `pipx`/`pip install -e .` gives `flashcards` entry point | Standard, simple |

Config file default location: `~/.config/flashcards/config.toml`, overridable with `--config`.

```toml
source_file = "~/.claude/personal/new-concepts.md"
anki_connect_url = "http://127.0.0.1:8765"
deck_allowlist = ["Software Engineering", "Psychology", "History", "Politics"]
unknown_deck = "error"   # "error" | "warn"

[logging]
level = "INFO"
file = ""                # optional path
```

---

## Repository layout (target)

```text
productivity-flash-cards/
├── pyproject.toml              # project metadata, pytest config, entry point
├── README.md
├── config.example.toml
├── docs/
│   ├── 2026-07-31-flashcard-importer-plan.md
│   └── 2026-07-31-development-plan.md
├── src/
│   └── flashcards/
│       ├── __init__.py
│       ├── cli.py              # argparse wiring, subcommand dispatch, logging flags
│       ├── config.py           # load config, resolve source path (--file > config > env)
│       ├── logging_setup.py    # level handling, stderr + optional file handler
│       ├── models.py           # Card dataclass, ParseIssue, SyncResult
│       ├── parser.py           # Markdown → list[Card] (+ line spans for write-back)
│       ├── validator.py        # required fields, allowlist, duplicate Q detection
│       ├── writeback.py        # surgical Imported-line edits
│       ├── anki.py             # AnkiConnect client (invoke, addNote, createDeck, findNotes)
│       ├── sync.py             # sync command logic (incl. --dry-run)
│       ├── csv_io.py           # export-csv + mark-imported logic
│       └── migrate.py          # one-shot backfill helper
└── tests/
    ├── conftest.py             # tmp file fixtures, fake AnkiConnect server/mock
    ├── fixtures/               # sample .md files (valid, invalid, mixed, edge cases)
    ├── test_config.py
    ├── test_logging.py
    ├── test_parser.py
    ├── test_validator.py
    ├── test_writeback.py
    ├── test_check.py
    ├── test_sync.py
    ├── test_csv_export.py
    ├── test_mark_imported.py
    └── test_migrate.py
```

---

## Core design notes

### Card model

```python
@dataclass
class Card:
    question: str
    answer: str
    category: str
    deck: str
    added: str              # YYYY-MM-DD as written
    imported: str | None    # None = no line; "" = empty value; date string otherwise
    q_line: int             # line index of **Q:** (anchor for write-back)
    block_span: tuple[int, int]  # start/end line of the card block

    @property
    def is_pending(self) -> bool:
        return not self.imported  # None or ""
```

The parser records line positions so `writeback.py` can edit exactly one line without reformatting anything else.

### Parser strategy

Line-based state machine, not a Markdown AST:

1. A card starts at a line matching `^\*\*Q:\*\*` .
2. `**A:**` may span multiple lines (accumulate until next `* **Key:**` metadata line or next `**Q:**`).
3. Metadata lines match `^\* \*\*(Category|Deck|Added|Imported):\*\*\s*(.*)$`.
4. Card ends at the next `**Q:**` or EOF.
5. Anything before the first `**Q:**` (file header) is ignored but preserved.

Parser never raises on a malformed card; it returns `(cards, issues)` and lets callers decide (check/sync fail closed; log each issue with line numbers).

### Write-back strategy

- Read file as `list[str]` lines once.
- For each successfully synced card: if an `Imported` line exists in its block span, replace its value; otherwise insert `* **Imported:** YYYY-MM-DD` after the last metadata line of the block.
- Write the whole file back **once** at the end of the batch (single atomic write via temp file + `os.replace`).
- If sync fails mid-batch, only cards that succeeded before the failure are marked; file is still written for those.

### AnkiConnect client

Single `invoke(action, **params)` wrapper: POST JSON `{action, version: 6, params}`, raise `AnkiConnectError` if `error` is non-null or connection fails. Used actions: `version` (connectivity), `deckNames`, `createDeck`, `addNote`, optional `findNotes` (duplicate guard). Testing: mock at the `invoke` boundary (no real HTTP in unit tests); one fake-server integration test optional.

---

## Task breakdown

### Milestone 1 — Skeleton & plumbing (spec Phase 1, part 1)

**T1. Project scaffold**
- `pyproject.toml` with `flashcards` console entry point, pytest config, Python ≥3.11
- Package skeleton, empty modules, `README.md` stub, `config.example.toml`
- `pip install -e ".[dev]"` works; `flashcards --help` prints subcommands
- Done when: entry point runs; `pytest` collects (0 tests ok)

**T2. Config & path resolution (`config.py`)**
- Load TOML from `--config` path or default location; missing file → all-defaults config
- `resolve_source(cli_file, config, env)` implementing `--file` → config → `FLASHCARDS_SOURCE` → error
- `~` expansion; absolute-path normalisation
- Tests: “Path & config” group (7 tests)
- Done when: all 7 pass

**T3. Logging setup (`logging_setup.py`)**
- `setup_logging(verbose, quiet, log_file)` → INFO default, `-v` DEBUG, `-q` WARNING; stderr handler + optional file handler, same format (`%(asctime)s %(levelname)s %(message)s`)
- Tests: “Logging” group (5 tests, via `caplog`/capsys and tmp log file)
- Done when: all 5 pass

### Milestone 2 — Parse & validate (spec Phase 1, part 2)

**T4. Parser (`parser.py`, `models.py`)**
- State machine per design above; returns `(list[Card], list[ParseIssue])`
- Fixtures: valid file (3 cards), header-only, multi-line answers, missing fields, whitespace variants, duplicate questions, imported/pending mix
- Tests: “Parser” group (11 tests)
- Done when: all 11 pass; parsing the real `new-concepts.md` (copied as a fixture snapshot) yields 64 cards with correct pending counts

**T5. Validator (`validator.py`)**
- Required-field checks, deck allowlist (error/warn per config), duplicate-Q detection, tag normalisation function
- Tests: “Allowlist & tags” group (4 tests) + validator-specific cases
- Done when: all pass

**T6. `check` command (`cli.py`)**
- Wire parser + validator; exit 0/non-zero; summary counts at INFO; never writes, never touches network
- Tests: “check” group (4 tests, via CLI runner invoking `main([...])`)
- Done when: all 4 pass; `flashcards check --file <fixture>` behaves correctly from the shell

### Milestone 3 — Write-back & sync (spec Phase 2)

**T7. Write-back (`writeback.py`)**
- Line-surgical edit per design; atomic temp-file replace
- Tests: “Write-back” group (6 tests) — byte-for-byte comparison of untouched regions
- Done when: all 6 pass

**T8. AnkiConnect client (`anki.py`)**
- `invoke()` wrapper, `AnkiConnectError`, `ping()`, `ensure_deck()`, `add_note(card)`, optional `find_duplicate(front)`
- Unit tests with mocked `urllib` (happy path, `error` response, connection refused)
- Done when: client tests pass

**T9. `sync` command (`sync.py`)**
- Flow: resolve path → parse → validate (fail closed) → ping Anki → for each pending card: ensure deck, add note, collect result → write-back successes → INFO summary (parsed/pending/added/failed/skipped)
- `--dry-run`: full report, no HTTP adds, no writes
- Tests: “sync” group (9 tests) with mocked client
- Done when: all 9 pass; manual smoke: sync 1 real card into live Anki, re-run is a no-op

### Milestone 4 — CSV path (spec Phase 3)

**T10. `export-csv` (`csv_io.py`)**
- Pending cards → CSV columns `Front,Back,Deck,Tags`; header row; UTF-8; note in README on Anki import settings (field mapping, allow HTML off)
- Tests: “export-csv” group (6 tests)
- Done when: all 6 pass; manual check: Anki File→Import accepts the file

**T11. `mark-imported` (`csv_io.py`)**
- Match by exact Q/Front text from `--from-csv`; `--date` default today; WARNING on unmatched rows; reuse `writeback.py`
- Tests: “mark-imported” group (5 tests)
- Done when: all 5 pass

### Milestone 5 — Migration & rollout (spec Phase 4)

**T12. `migrate` helper (`migrate.py`)**
- Adds `* **Deck:** <value>` where empty (value from `--deck` flag) and inserts empty `* **Imported:**` where missing; `--dry-run` prints unified diff
- Tests: “Migrate” group (4 tests)
- Done when: all 4 pass

**T13. Run migration on the real file**
- Backup `new-concepts.md`, run `migrate --deck "Software Engineering" --dry-run`, review, apply
- Done when: `flashcards check` on the real file reports 64 valid pending cards

**T14. First real sync**
- Anki open with AnkiConnect; `sync --dry-run` review; then real `sync`
- Done when: 64 cards in Anki decks/tags; re-run adds 0; `Imported` dates written

**T15. Agent rule update**
- Edit `~/.cursor/rules/log-concepts.mdc` (and Claude equivalent if used) so appended cards always include Category, Deck (allowlisted), Added, empty Imported — matching the schema exactly
- Done when: a test concept question logged by the agent passes `flashcards check` untouched

**T16. README & wrap-up**
- README: install, config, all commands with examples, logging flags, AnkiConnect prerequisite, CSV import walkthrough, troubleshooting section
- Final pass: `pytest` green, lints clean
- Done when: someone else could run this from the README alone

---

## Execution order & dependencies

```text
T1 ─→ T2 ─→ T6
  └─→ T3    │
  └─→ T4 ─→ T5 ─→ T6
             T4 ─→ T7 ─→ T9 ─→ T13 → T14
             T8 ────────→ T9
             T7 ─→ T11
             T4 ─→ T10, T12
T14, T15 independent after T9/T13 · T16 last
```

Milestones are sequential; tasks inside a milestone can interleave. Suggested commits: one per task (T1–T16), tests included in the same commit as the code they cover.

---

## Out of scope (unchanged from spec)

Note updates on answer edits, GUI, multi-file runs, cloze/media, AnkiWeb sync, JSON logs.

---

## Pre-flight checklist (before T1)

- [ ] Spec approval checklist confirmed (CSV policy B, Basic note type, Python, deck names, path order, logging defaults)
- [ ] Confirm exact deck names as they exist in your Anki collection today
- [ ] Confirm Python ≥3.11 available (`python3 --version`)
- [ ] Anki + AnkiConnect add-on installed (needed from T9 smoke test onward)
