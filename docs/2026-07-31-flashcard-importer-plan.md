# Plan: Markdown → Anki flashcard importer

**Date:** 2026-07-31  
**Status:** Draft — awaiting approval  
**Example source:** `~/.claude/personal/new-concepts.md` (path is **not** hardcoded)  
**Repo:** `productivity-flash-cards` (greenfield)

---

## Goal

Local CLI that turns Q/A entries in a continuously updated Markdown file into Anki cards, with minimal manual categorisation and a safe re-run story (import only what’s new). Source file path/name and logging are configurable for reuse across decks/files and for troubleshooting.

---

## Decisions (agreed)

| Topic | Decision |
|---|---|
| Source file | Living Markdown; agents append cards over time |
| File path / name | **Parameterized** — config default + `--file` override; no hardcoded filename |
| Import scope | **Only cards without an import date** (option A) |
| Deck model | Few broad decks; topics as **tags** |
| Deck field | **Required** — agent always fills it (no file default) |
| Category field | Becomes an **Anki tag** (not a deck) |
| Delivery | **AnkiConnect primary + CSV fallback** (option C) |
| Write-back | On successful AnkiConnect import, set import date on the card in Markdown |
| Logging | **Basic structured logging** for troubleshooting (levels, optional log file) |

### Intended deck set (allowlist)

- Software Engineering  
- Psychology  
- History  
- Politics  

Unknown deck names → warn or refuse (configurable). Categories/tags may grow freely (Git, Python, Data Engineering, …).

---

## Open decisions (defaults proposed)

| Topic | Proposal | Alternatives |
|---|---|---|
| CSV + `Imported` | **B:** CSV export does **not** mark imported; separate `mark-imported` after manual Anki import | A: mark on export · C: separate `Exported` / `Imported` fields |
| Note type | Anki **Basic** (Front = Q, Back = A) | Basic + reversed · custom model |
| Tags | One tag from `Category` (normalise spaces → `_` or keep as-is per Anki rules) | Multiple tags later |
| Stack | **Python 3 CLI** (`argparse` or `typer`), stdlib-first + `urllib`/`httpx` for AnkiConnect | Node · shell-only |
| Config | Small YAML/TOML (default source path, deck allowlist, AnkiConnect URL, log settings) | Flags only · env vars |
| Log level default | `INFO` on stderr; `--verbose` → `DEBUG` | Always DEBUG · quiet-only |

---

## Parameterized source file

The tool must not assume `new-concepts.md`. Resolution order:

1. **`--file PATH`** (CLI) — wins when set  
2. **Config** `source_file` (absolute or `~`-expanded path)  
3. **Env** e.g. `FLASHCARDS_SOURCE` (optional convenience)  
4. Error with a clear message if none is set  

Examples:

```bash
flashcards sync --file ~/.claude/personal/new-concepts.md
flashcards sync --file ~/notes/psychology-concepts.md
flashcards export-csv --file ./some-deck.md -o /tmp/pending.csv
```

Config sketch:

```yaml
source_file: ~/.claude/personal/new-concepts.md
anki_connect_url: http://127.0.0.1:8765
deck_allowlist:
  - Software Engineering
  - Psychology
  - History
  - Politics
logging:
  level: INFO          # DEBUG | INFO | WARNING | ERROR
  file: null           # e.g. ~/.claude/personal/flashcards.log
```

Same card schema applies to any parameterized Markdown file; agent rules may point at different paths per domain.

---

## Logging (troubleshooting)

Use the stdlib `logging` module. Keep it basic — enough to diagnose parse/sync failures without a heavy observability stack.

| Level | Typical content |
|---|---|
| `ERROR` | Unreadable file, AnkiConnect down, write-back failure, invalid card blocked |
| `WARNING` | Unknown deck (if warn mode), skipped duplicate Front, empty pending set |
| `INFO` | Resolved source path, counts (parsed / pending / added / failed), CSV path written, summary line |
| `DEBUG` | Per-card Q (truncated), deck/tag chosen, AnkiConnect action + response `error` field, which line range was updated for `Imported` |

Behaviour:

- Default: **INFO** → stderr  
- `--verbose` / `-v`: **DEBUG**  
- `--quiet` / `-q`: **WARNING** and above only  
- Optional `logging.file` in config: also append to that path (same format)  
- Never log full answer text at INFO (privacy / noise); DEBUG may log truncated Q/A  
- Exit non-zero on hard failures; still print the summary counts  

---

## Target Markdown card schema

Agents must append complete cards. Proposed shape (example file):

```markdown
**Q:** What is a Pull Request (PR)?
**A:** A formal request to merge commits from one branch into another…
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:**
```

| Field | Required | Meaning |
|---|---|---|
| `Q` / `A` | yes | Anki Front / Back |
| `Category` | yes | → Anki tag |
| `Deck` | yes | → Anki deck (allowlisted) |
| `Added` | yes | When the agent logged the card |
| `Imported` | yes key, value optional | Empty = pending; `YYYY-MM-DD` = already in Anki |

**Migration:** Existing ~64 cards have empty `Deck:` and no `Imported` line. One-time backfill: set `Deck: Software Engineering` for current SE topics; add `* **Imported:**` (empty) to each card. Prefer a small `migrate` subcommand or a documented one-shot script.

---

## System shape

```text
┌─────────────────────────────┐
│  Agent (Cursor rule)        │
│  appends Q/A + metadata     │
└──────────────┬──────────────┘
               ▼
┌─────────────────────────────┐
│  parameterized .md path     │
│  (--file | config | env)    │
│  Imported: empty | date     │
└──────────────┬──────────────┘
               ▼
┌─────────────────────────────┐
│  flashcards CLI + logging   │
│  parse → pending cards      │
└───────┬─────────────┬───────┘
        │             │
        ▼             ▼
 AnkiConnect      CSV export
 (mark Imported)  (no mark; then
                   mark-imported)
```

### CLI surface (proposed)

```bash
# Global options (all subcommands)
#   --file PATH | -f PATH   source Markdown (overrides config)
#   --verbose | -v          DEBUG logging
#   --quiet | -q            WARNING+ only
#   --config PATH           config file location

# Import pending cards via AnkiConnect; write Imported dates
flashcards sync [--file PATH] [--dry-run]

# Export pending cards to CSV for Anki File → Import (does not mark)
flashcards export-csv [--file PATH] [-o out.csv]

# After manual CSV import: set Imported on cards matching Q text / export batch
flashcards mark-imported [--file PATH] [--from-csv out.csv] [--date YYYY-MM-DD]

# Validate parse + allowlist without side effects
flashcards check [--file PATH]
```

### AnkiConnect behaviour

- Endpoint: `http://127.0.0.1:8765` (configurable)  
- Ensure deck exists (`createDeck` if missing, only if allowlisted)  
- `addNote` with model Basic, fields Front/Back, tags `[Category]`  
- On success only: write `Imported: YYYY-MM-DD` for that card  
- Batch with clear summary: added / skipped / failed  
- Idempotency: primary guard is empty `Imported`; optional secondary check `findNotes` by Front text to avoid duplicates if write-back failed  

### CSV behaviour

- Anki-compatible CSV: columns e.g. `Front`, `Back`, `Deck`, `Tags`  
- Only pending cards (`Imported` empty)  
- Does **not** set `Imported` (per proposed open decision B)  
- `mark-imported` sets dates for those Qs (or all currently pending, with confirmation)

---

## Agent rule update (companion work)

Update the Cursor/Claude rule that logs concepts so new entries always include:

- `Category` (topic tag)  
- `Deck` (one of the allowlisted general decks)  
- `Added`  
- `Imported:` (empty)

Today’s rule only mandates `Q` / `A`; the file already has extra metadata inconsistently enforced. Align rule ↔ schema so the importer never sees empty decks.

---

## Implementation phases

### Phase 0 — Spec lock

- Confirm open decisions (CSV marking, note type, stack)  
- Freeze card schema + allowlist  

### Phase 1 — Parse + migrate + plumbing

- Config + `--file` / env path resolution  
- Logging setup (`INFO` / `-v` / `-q` / optional log file)  
- Markdown parser for the card block format  
- `check` command  
- Migration helper for existing cards (Deck + Imported line)

### Phase 2 — AnkiConnect sync

- Connectivity check (log clear error if Anki down)  
- `sync` with dry-run  
- Write-back of `Imported` (surgical edit: only the matching card’s field)  
- Per-card DEBUG traces; INFO summary counts  

### Phase 3 — CSV path

- `export-csv`  
- `mark-imported`  

### Phase 4 — Agent rule + docs

- Update log-concepts rule (path still agent-specific; schema shared)  
- Short README: parameterized `--file`, config, logging flags, AnkiConnect prerequisites  

---

## Non-goals (v1)

- Editing/updating Anki notes when Markdown answers change  
- GUI  
- Watching/merging multiple files in one run (one resolved path per invocation is enough)  
- Cloze / image / media cards  
- AnkiWeb sync (Anki handles that)  
- Advanced log shipping / structured JSON logs (plain text is enough)

---

## Success criteria

1. Running `sync` with Anki open imports only pending cards into the correct decks with Category as tags.  
2. Re-running `sync` is a no-op when nothing is pending.  
3. `export-csv` produces a file Anki can import; `mark-imported` then matches Markdown state.  
4. Agents produce cards that always pass `check` without manual Deck filling.  
5. Write-back leaves the rest of the Markdown file untouched (formatting/order preserved as far as practical).  
6. Any Markdown path can be passed via `--file` or config; the tool never requires a fixed filename.  
7. With `-v`, a failed sync shows enough DEBUG detail (path, card identity, AnkiConnect error) to troubleshoot without a debugger.

---

## Risks & mitigations

| Risk | Mitigation |
|---|---|
| Write-back corrupts Markdown | Replace only the `Imported` line within a matched card block; tests with fixtures |
| Duplicate Anki notes if write-back fails | Dry-run + post-add verification; optional Front-text duplicate search before add |
| Agent forgets Deck | `check` / `sync` fail closed on missing Deck; rule update |
| Category names as tags with spaces/special chars | Document Anki tag rules; normalise in one place |
| Wrong file synced by mistake | Log resolved absolute path at INFO before any writes; `--dry-run` |

---

## Test list

Prefer unit/integration tests with Markdown fixtures and a mocked AnkiConnect HTTP layer. No live Anki required in CI. Manual smoke tests optional at the end.

### Path & config

- [ ] `--file` overrides config `source_file`
- [ ] Config path used when `--file` omitted
- [ ] Env `FLASHCARDS_SOURCE` used when CLI and config omit path
- [ ] Resolution fails with clear error when no path is set
- [ ] `~` in config/env paths expands to home
- [ ] Missing source file → non-zero exit + ERROR log
- [ ] `--config` loads alternate config file

### Logging

- [ ] Default level is INFO (no per-card DEBUG noise)
- [ ] `-v` enables DEBUG (includes truncated card identity / Anki error detail)
- [ ] `-q` suppresses INFO (WARNING+ only)
- [ ] Optional log file receives the same messages as configured
- [ ] Resolved absolute source path appears in INFO before mutations

### Parser

- [ ] Parses a well-formed card (Q, A, Category, Deck, Added, empty Imported)
- [ ] Parses multiple cards in one file; preserves order
- [ ] Ignores file header / non-card Markdown
- [ ] Multi-line answers stay on a single card (if allowed by schema)
- [ ] Pending = `Imported` missing or empty value
- [ ] Already imported = `Imported` has `YYYY-MM-DD` → excluded from pending
- [ ] Rejects / reports card missing `Q` or `A`
- [ ] Rejects / reports card missing `Deck`
- [ ] Rejects / reports card missing `Category`
- [ ] Duplicate question text in same file → warning or error (define in impl)
- [ ] Weird whitespace / blank lines between fields still parse

### Allowlist & tags

- [ ] Allowlisted deck accepted
- [ ] Unknown deck → fail closed (or warn-only if configured)
- [ ] Category becomes Anki tag with documented normalisation
- [ ] Category with spaces/special characters normalised safely

### `check`

- [ ] Valid pending file → exit 0 + summary counts
- [ ] Invalid cards → exit non-zero + lists problems
- [ ] Does not write to the Markdown file
- [ ] Does not call AnkiConnect

### Write-back (`Imported`)

- [ ] Sets `Imported: YYYY-MM-DD` only on the target card
- [ ] Leaves neighbouring cards unchanged
- [ ] Preserves other fields and surrounding Markdown
- [ ] Empty `* **Imported:**` becomes dated line without duplicating the key
- [ ] Card without an `Imported` line gets one inserted in the metadata block
- [ ] Failed mid-batch: only successfully synced cards get write-back

### `sync` (AnkiConnect mocked)

- [ ] No pending cards → no `addNote`; exit 0; INFO says nothing to do
- [ ] Pending cards → `addNote` with Front/Back/deck/tags
- [ ] Creates allowlisted deck if missing (`createDeck`)
- [ ] Does not create unknown decks
- [ ] `--dry-run` reports what would happen; no HTTP add; no file write
- [ ] AnkiConnect unreachable → ERROR, non-zero, no file write
- [ ] AnkiConnect `error` on one note → that card not marked Imported; others can succeed
- [ ] Second `sync` after write-back adds nothing (idempotent)
- [ ] Optional: existing Front in Anki → skip add, log WARNING (if de-dupe enabled)

### `export-csv`

- [ ] Writes only pending cards
- [ ] Columns include Front, Back, Deck, Tags (Anki-importable)
- [ ] Does **not** modify Markdown `Imported` fields
- [ ] Empty pending set → empty data file or clear message (define in impl)
- [ ] `-o` path controls output location
- [ ] Works with an arbitrary `--file` path (not only the example concepts file)

### `mark-imported`

- [ ] Marks cards listed in `--from-csv` by matching Front/Q
- [ ] Does not mark cards absent from the CSV
- [ ] `--date` uses provided date; default is today
- [ ] Unknown Q in CSV → WARNING, continue
- [ ] Idempotent if already imported (leave existing date or refresh — define in impl)

### Migrate (if shipped)

- [ ] Fills empty `Deck` with chosen default for backfill (one-shot helper)
- [ ] Adds empty `Imported` line where missing
- [ ] Skips cards that already have Deck + Imported
- [ ] Dry-run shows diffs without writing

### End-to-end / smoke (manual or optional integration)

- [ ] Live AnkiConnect: sync 1–2 real pending cards, verify deck/tag/Front/Back
- [ ] Re-run sync → no duplicates
- [ ] CSV export → Anki File→Import → `mark-imported` → file dates match
- [ ] Same CLI against a second Markdown path with a different deck

---

## Approval checklist


Before implementation:

- [ ] Confirm CSV `Imported` policy (proposed **B**)  
- [ ] Confirm Basic note type  
- [ ] Confirm Python CLI  
- [ ] Confirm deck allowlist spelling/names as used in Anki already  
- [ ] Confirm path resolution order (`--file` → config → env)  
- [ ] Confirm logging defaults (INFO stderr, `-v` DEBUG, optional log file)  
- [ ] Approve this plan (or request edits)

Once approved → implementation plan / build Phase 1.
