# Backend

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## The data model

There is no database. The records are files the person owns, plus the Anki collection reached through AnkiConnect.

**The card block**, in the source Markdown file (default `~/.claude/personal/new-concepts.md`). The resolution order is the code's: `docs/product.md`, C1, states it. With several source files (F-002), every command that works on the source file runs over all of them at once, with no picker, and a write goes to the file that holds the block it changes (`docs/product.md`, Scope: build only this). One block is one card:

```markdown
**Q:** What is a Pull Request (PR)?
**A:** A formal request to merge commits from one branch into another.
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:**
```

| Field | Meaning | Anki side |
|---|---|---|
| `**Q:**` | Starts the block; the question | Front of a Basic note. The key, see Invariants |
| `**A:**` | The answer; continuation lines join with spaces | Back |
| `Category` | Topic from the taxonomy's open list | One tag: whitespace becomes `_` (`Data Engineering` → `Data_Engineering`) |
| `Deck` | Deck from the taxonomy | The note's deck |
| `Added` | Date the agent wrote the card | – |
| `Imported` | Empty or absent: pending. A date: in Anki | – |

The four metadata lines are declared in `src/flashcards/formats/default.json`; another JSON file there defines another format for `reformat --format`. The parser accepts the metadata lines in any order; whether to enforce one is decision D7 (`docs/product.md`, Not built, deferred, and later). Line positions are derived on every parse and never stored.

**The taxonomy** (`taxonomy_file`, default `~/.claude/personal/taxonomy.toml`, which is a symlink to `My Drive/16- To process/taxonomy.toml` on Google Drive):

| Key | Shape | Rule |
|---|---|---|
| `[categories].names` | list of strings | Open: any agent may add |
| `[decks].approved` | list of strings | Gated: only the person adds, by promoting or adding |
| `[decks.proposed]` | table: deck name → `{ added = "<date>", by = "<agent>" }` | Agents add here when no approved deck fits |

The tool rewrites the whole file on every taxonomy edit, with a fixed header that restates the agent contract; comments and layout added by hand are not kept.

**The config** (`~/.config/flashcards/config.toml`, or `--config`):

| Key | Default |
|---|---|
| `source_file` | `""` (falls back to `FLASHCARDS_SOURCE`) |
| `anki_connect_url` | `http://127.0.0.1:8765` |
| `taxonomy_file` | `~/.claude/personal/taxonomy.toml` |
| `unknown_deck`, `unknown_category` | `"error"` (or `"warn"`) |
| `[logging] level`, `file` | `INFO`; `~/.local/state/flashcards/flashcards.log` (empty: stderr only) |
| `[llm] default`, `models`, `timeout`, `keys_file` | `anthropic:claude-haiku-4-5`; Haiku 4.5, Opus 4.8, GPT-5 mini, Gemini 2.5 Flash, Gemini 3.1 Pro preview; `60`; `~/.config/flashcards/llm-keys.env` |

Written by the tool in the key order of `config.example.toml`. A leftover `deck_allowlist` key is refused (`docs/product.md`, C4).

**The keys file**: env-style `export NAME="value"` lines for `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` (Keys and secrets below).

**The log file**: appended, never rotated, one line per record, `<date> <time> <LEVEL> <message>`.

**The personal repo**: the directory holding the taxonomy path (`~/.claude/personal`), a git repository with a private GitHub remote (`docs/release.md`, Accounts). `taxonomy.toml` there is a symlink to the file on Google Drive, so git holds only the link and never the taxonomy's contents. The taxonomy's history is Google Drive's version history, not git's. The local notes file is a plain file in the repository, so git does hold its history.

**Anki** (external, reached only through AnkiConnect): Basic notes (Front, Back), one card per note, a deck, tags, a flag (0 to 7) and a queue per card. Any flag other than 0 means only "review this card"; its colour carries no class (decided 2026-12-14, `docs/product.md`, States). Actions used: `version`, `deckNames`, `createDeck`, `addNote`, `findNotes`, `findCards`, `cardsInfo`, `changeDeck`, `notesInfo` (the tags of an Anki-only flagged card), `setSpecificValueOfCard` (the `flags` key only), `deleteNotes`, and `replaceTagsInAllNotes` (the one-off script, `docs/product.md`, N3).

**The CSV** (`export-csv`): header `Front,Back,Deck,Tags`, one row per importable pending card.

Relationships: a card's Deck names a taxonomy deck (approved, proposed or unknown); its Category names a taxonomy category; its question equals the Front of at most one Anki note; its tag is its Category normalised.

## The invariants

With no database, these are enforced in the code paths named, and the product depends on each. The words match `docs/product.md`.

1. **One card per block.** A block starts at a `**Q:**` line and runs to the next one. Text before the first is ignored (P1); anything unrecognised inside a block is a parse error (P2).
2. **Front is the dedupe and join key.** Notes are added with duplicates refused, so Anki's duplicate check is the dedupe (S6). Migrate and review match Markdown to Anki on the exact question. A rewrite, split or replace resolves the Anki note by the old Front before writing anything, and refuses when it finds none or several (R5). For the same reason a Claude Code review session writes a flagged card only through the `flashcards review` commands, never to AnkiConnect or to its block in the notes file directly; a concept card the person's standing instruction appends during a learning session is a new pending block (`docs/product.md`, V1, V12).
3. **A date in `Imported:` means the card is in Anki.** It is written only after `addNote` succeeded or reported a duplicate, or by `mark-imported` after a manual CSV import.
4. **An approved deck is required to import.** A proposed deck holds the card; an unknown deck skips it unless `unknown_deck = "warn"` (X2, X4, X5). Errors win over held (X3).
5. **Writes to the source file are atomic and local.** Every write goes to a temporary file in the same directory and replaces the original in one step. Only the target block's lines change; neighbouring blocks stay byte-identical.
6. **Values are never invented.** Reformat inserts empty lines (N1). A new card's Category is always the original's, and nobody changes it; its Deck is the original's unless the person picks another approved deck; neither ever comes from the LLM (L2, V4). An Anki-only card's Category is the taxonomy category its note's tag maps to, ignoring case, or empty when no single one does (`docs/product.md`, Review of flagged cards).
7. **Scheduling is never written.** Only `changeDeck` and the flag write change existing Anki cards, and both keep scheduling; a rewrite never edits a note in place, it replaces it (invariant 8). No due, interval or ease value is ever set.
8. **The only delete is the replace or the Delete of a flagged card, and the Anki delete is last.** Save rewrite, Accept prereqs and Accept split on the Review tab (R4, R9, R10; decided 2026-12-14, D20), `flashcards review replace`, which a session runs for Replace and for Add prerequisites (V5, V6), and `flashcards review delete`, which a session runs for Delete (V11; decided 2026-12-15), reach it through one function (Auth, and account deletion, below). A Delete is that function with no drafts; `review replace` keeps refusing an empty `cards` list (V8), so only the command named for it deletes a card with nothing in its place.
9. **One run job at a time.** A second run, and any migrate apply or review write from the web UI, is refused while a run-bar job is busy (U2, M9, R7). The lock lives in the web server's process, so no CLI command sees it: a `sync`, `migrate --apply` or `flashcards review` write from a terminal or a Claude Code session is not refused (`docs/product.md`, V10). Decided 2026-12-14 (D19): CLI writes and the web server share no lock. A web Sync that read the source file before a CLI write and writes its dates after it puts back the lines it read; the person accepts that risk rather than add a lock file both processes would have to honour.
10. **The server listens on the loopback address only.** It refuses to bind anywhere else.

## Write paths

Every action that writes, what it checks first, what it writes, its commit message in the personal repo (`docs/product.md`, G7), and why sending it twice is safe.

| Action | Checks first | Writes | Commit message | Twice |
|---|---|---|---|---|
| `sync` | Pull (G3); parse; validate; AnkiConnect answers | `addNote` per importable card; one atomic write of their `Imported:` dates | `flashcards sync: <summary>` | The second run finds nothing pending (S1); a run cut short is finished by S6 (S12) |
| `sync --dry-run` | Parse; validate | Nothing | – | – |
| `export-csv` | Parse; validate | The CSV file only | – | Overwrites the same CSV |
| `mark-imported` | Parse; with a CSV, the CSV match; without one, validate against the taxonomy (E4) | One atomic write of dates | – | Imported cards are left alone |
| `reformat` | Parse; format file | One atomic write | – | Nothing is missing the second time |
| `migrate --apply` (CLI, UI) | Pull; re-plan; target approved; not busy (UI) | One `changeDeck` batch; one atomic write of `Deck:` lines | `flashcards migrate: <from> -> <to> (moved=<n> rewritten=<n>)` | The second run finds nothing in FROM and is refused (M5) |
| Deck add, promote, remove, reject; category add, remove | Pull (G3), from the CLI and the web UI alike; the name exists or not | The whole taxonomy file | `taxonomy: approve deck '<deck>'`, `taxonomy: remove deck '<deck>'`, `taxonomy: reject deck '<deck>'`, `taxonomy: add category '<category>'`, `taxonomy: remove category '<category>'` | Refused as already present or not found (X11 to X14) |
| Config save, `config set`, `config init` | Every value validated before the file is opened (C4); init refuses an existing file without `--force` | The whole config file | – | Same content |
| Clear flag (R6) | Not busy | The card's flag, 0 | – | Same flag |
| Save rewrite (R4) | Pull; not busy; both fields non-empty; note resolved by old Front | As Accept split, with one card | `flashcards review: rewrite '<question>'` | The note is gone, so the second is refused (R5) before writing |
| Accept prereqs (R9) | Pull; not busy; every draft complete; note resolved | As Accept split | `flashcards review: <n> prereq card(s)` | The note is gone, so the second is refused (R5) before writing |
| Accept split (R10) | Pull; not busy; drafts complete; note resolved | One atomic write: block removed, drafts appended; then `deleteNotes` | `flashcards review: split '<question>' into <n> card(s)` | The note is gone, so the second is refused (R5) before writing |
| `flashcards review replace` (V5, V6) | Input complete (V8); pull; note resolved. No busy check (V10) | As Accept split | `flashcards review: replace '<question>' with <n> card(s)` | As Accept split |
| `flashcards review delete` (V11) | Input complete, with no `cards` key (V8); pull; note resolved. No busy check (V10) | One atomic write: the block removed, nothing appended; for an Anki-only card no write; then `deleteNotes` | `flashcards review: delete '<question>'` | The note is gone, so the second is refused (R5) before writing |
| `flashcards review clear-flag` (V7) | Input complete (V8). No busy check (V10) | The card's flag, 0 | – | Same flag |
| Save keys (L8) | Key names known | The keys file, mode 600 | – | Same content |
| Category cleanup (N3) | Pull with `--apply` | Category lines; with `--anki`, tag renames in every note | `cleanup: migrate categories to taxonomy names` | The second run changes nothing |

A taxonomy edit's commit holds no taxonomy change, since git holds only the taxonomy's symlink (The data model); it carries whatever else is uncommitted in the directory, or nothing (`docs/product.md`, G7).

## Auth, and account deletion

There are no accounts and no sign-in: one person, one machine (`CLAUDE.md`, Scope discipline). The web API has no authentication. Its protection is that it listens on 127.0.0.1 only (invariant 10), so anything that can reach it already runs as the person on their Mac.

What is stored about the person: their cards, taxonomy, config and log, all in their own files, and their Anki collection. The log holds questions cut to 60 characters (SKIP, HELD, dry-run and failure lines) and never an answer. An LLM proposal sends the card's question, answer and the person's guidance to the chosen provider (Anthropic, OpenAI or Google). A `/flashcard-review-flagged` session (`docs/product.md`, V1) runs inside the person's own Claude Code session, so the flagged cards it lists and the drafts it writes go to Anthropic as part of that session. Nothing else leaves the machine except the personal repo push to GitHub.

Deletion has one path, reached from Save rewrite, Accept prereqs and Accept split on the Review tab (`docs/product.md`, R4, R9, R10), from `flashcards review replace` (V5, V6) and, decided 2026-12-15, from `flashcards review delete` (V11), in this order:

1. Pull the personal repo (G3); a failure aborts before anything is read.
2. Resolve the original's Anki note by its Front; refuse on none or several.
3. One atomic write of the source file: the original block removed, the drafts appended as pending. A Delete appends nothing, and for an Anki-only card, which has no block, it writes nothing.
4. `deleteNotes` on the original: the note, its card and its review history. Irreversible. The Review tab asks no confirm first (decided 2026-12-14); a session deletes only after the person's OK (V4, V11).
5. Commit and push the personal repo, only when step 3 wrote the notes file (`docs/product.md`, G7). An Anki-only replace still appends its drafts and commits; an Anki-only Delete writes nothing, so it makes no commit.

If step 4 fails, step 3's write stands and the original note stays flagged in Anki; decided 2026-12-14, the person accepts that outcome, which `docs/product.md`, R10, states in full. After a failed Delete the note is listed as Anki-only, and a second Delete removes it with no write (V11).

Nothing else deletes. Removing a deck or category from the taxonomy deletes no card and no Anki deck; emptied Anki decks are deleted by hand in Anki. Rejecting a proposed deck deletes only its taxonomy entry.

## Environments

One environment, as `CLAUDE.md`, Stack, Environments, records: the person's Mac, with the live Anki collection, the live notes file and the live taxonomy. Tests never touch any of them: they use the fake AnkiConnect client and temporary files and repositories.

Read-only commands (`check`, `sync --dry-run`, `migrate` without `--apply`, `decks list`, `decks suggest`, `logs`, `config show`, `review list`) change nothing. Every other command writes to live data.

Who runs what, decided 2026-12-06: the build agents, the implementer and the evaluator, run only the test suite and dry runs (the read-only commands above), and write only temporary files. A command that writes the live Anki collection or the live notes file is run by the person. An agent that writes cards, such as Claude Code appending a card block to the notes file as it works, is the normal input path (`docs/product.md`, Scope: build only this, step 1), not a build agent, and is unaffected. So is a `/flashcard-review-flagged` session: the person starts it and gives the OK before each write (`docs/product.md`, V1, V4).

## Keys and secrets

Where the keys live and which source wins is `CLAUDE.md`, Stack. On top of that:

- No key reaches the browser. `GET /api/llm/keys` returns, per provider, only whether a key is set and its last four characters; the key inputs are password fields and clear after saving.
- The tool writes the keys file only from the Save keys action, creating it from its template and setting mode 600 every time.
- A key is read at call time and sent only to its own provider: in the `x-api-key` header (Anthropic), `Authorization: Bearer` (OpenAI), or `x-goog-api-key` (Gemini).
- AnkiConnect has no key. Pushing the personal repo uses the person's own git credentials.
- `.env.example` lists the three variable names, with no values.

## Local stack

Install and run as in `docs/release.md`, F1. Anki desktop with the AnkiConnect add-on listens on 127.0.0.1:8765; `scripts/start-anki.sh` or Start Anki brings it up.

Everything is proved by the test command before it meets the live collection, and the first live run of a writing path uses its dry run where it has one (`sync --dry-run`, `migrate` without `--apply`, `reformat --dry-run`, the cleanup script without `--apply`).

## Tests

The test command and the one-test command are in `CLAUDE.md`, Stack. Tests live in `tests/`, one file per module, and need no live Anki, no network and no real config:

- **The fake AnkiConnect client**, `FakeAnkiClient` in `tests/conftest.py`: an in-memory card store with decks, fronts, queues, tags, flags and note ids, recording every call. It can fail chosen fronts, report chosen fronts as duplicates, or act unreachable.
- **Files** go in pytest's temporary directories; the shared fixtures are in `docs/qa.md`, Sample data.
- **Git** behaviour runs against temporary repositories with a bare repository as the remote (`tests/test_personal_repo.py`).
- **The web API** runs a real server on 127.0.0.1 with an ephemeral port, with the Anki client, git helpers, Start Anki and the LLM client replaced by fakes.
- **LLM calls** never leave the process: the HTTP post is replaced by a fake that records requests and returns canned replies.

| File | Covers |
|---|---|
| `test_parser.py`, `test_card_format.py`, `test_validator.py`, `test_check.py` | Blocks, formats, validation, `check` (P, X1–X7) |
| `test_taxonomy.py`, `test_settings_decks.py` | Taxonomy load and save; deck and category edits; suggest (X8–X16) |
| `test_sync.py`, `test_anki_client.py` | Sync and the AnkiConnect client (S) |
| `test_csv_export.py`, `test_mark_imported.py` | E |
| `test_reformat.py`, `test_category_cleanup.py` | N |
| `test_writeback.py` | Atomic, block-local writes (invariant 5) |
| `test_deck_migration.py`, `test_cli_migrate.py`, `test_webui_migrate.py` | M |
| `test_review.py`, `test_webui_review.py` | R, and the review side of L |
| `test_cli_review.py` | The `flashcards review` commands (V2, V5, V7 to V9, V11) |
| `test_review_skill.py` | The `/flashcard-review-flagged` skill, read as text (V1, V3, V4, V6, V11, V12; `docs/frontend.md`, Tests) |
| `test_llm.py` | Providers, retries, keys (L) |
| `test_personal_repo.py` | G |
| `test_config.py`, `test_config_write.py`, `test_cli_settings.py` | C, and the `decks` and `logs` commands |
| `test_settings_anki.py`, `test_settings_pick_file.py`, `test_settings_logs.py`, `test_logging.py` | Start Anki, the file dialog, log reading, log setup (S10, U5, U6) |
| `test_webui_api.py`, `test_webui_static.py` | The web API and the page (`docs/frontend.md`, Tests) |

## Stage notes

Backend rows live in the feature files: stage 1, F-008 and F-005; stage 2, F-002 and F-006; stage 3, F-003; stage 4, F-004.
