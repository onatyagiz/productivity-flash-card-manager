---
id: F-005
title: Corrections
stage: 1
gate: auto
depends_on: F-001
---

## Why
Writing the role documents from the code on 2026-12-06 found fifteen places where the code, or a file beside it, disagrees with what the documents say the product does. The person accepted every one of them on 2026-12-06 (`docs/tasks.md`, Corrections to apply, C1 to C15). This feature applies them, so stage 2 starts from code that matches its documents. Each correction's intended behaviour is written in the case its row's Spec names, and the row's test proves the code now does that. It depends on F-001 so it starts from a green, indexed baseline. Proposed gate auto: every row is proved by a test or a command, run against the fake AnkiConnect client and temporary files; no row needs the live collection or the live notes file to show it holds.

## Acceptance criteria
1. C1: Reset to defaults on the Config tab fills every field with its built-in default, the keys file included; proved by F-005-F1's test.
2. C2: Save rewrite on an Anki-only card refuses an empty question or answer before anything reaches Anki; proved by F-005-B1's tests.
3. C3: a failed Remove of an approved deck, and a failed Add from the suggestion box, each show an error banner; proved by F-005-F2's test.
4. C4: inside a web run, git errors (G4 to G6) and taxonomy errors (X8) show their own copy and exit 2; proved by F-005-B2's tests.
5. C5: `README.md` states no stale test count; checked by F-005-T1's command.
6. C6: `.env.example` lists the three key names with no values; proved by F-005-B3's test.
7. C7: the design stylesheet and the shipped stylesheet are the same file, the Review section included; proved by F-005-D1's test.
8. C8: `sync` and `export-csv` skip a card with a stray line after its last field, as `check` fails it; proved by F-005-B4's tests.
9. C9: `mark-imported` without a CSV marks only the cards that would sync; invalid and held cards stay pending; proved by F-005-B5's test.
10. C10: deck and category edits from the web UI pull the personal repo first, as the CLI's do; proved by F-005-B6's tests.
11. C11: a second Accept on prerequisite drafts is refused and appends nothing; proved by F-005-B7's tests.
12. C12: the reject-deck confirm says the cards become unknown-deck cards; proved by F-005-F3's test.
13. C13: the web move preview no longer says "details in Logs"; proved by F-005-F4's test.
14. C14: `check` and `sync` show the malformed proposed-deck warning; proved by F-005-B8's tests.
15. C15: no file outside `docs/`, apart from `CLAUDE.md` and `.claude/`, cites a document deleted from `docs/` on 2026-12-06; checked by F-005-R1's search.
16. The test command in `CLAUDE.md`, Stack, exits 0 after every row.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-005-F1 | Reset fills the default keys file (C1) | Frontend | | not started | Every value the Reset to defaults handler in `app.js` fills equals the built-in default of its key in `Config()`, the keys file included (`~/.config/flashcards/llm-keys.env`); asserted in `test_webui_static.py` | | product.md, C6. Save config from the web UI |
| F-005-B1 | Refuse an empty field on an Anki-only rewrite (C2) | Backend | | not started | Save rewrite on an Anki-only card with an empty question or an empty answer is refused with `question must be non-empty` or `answer must be non-empty`, and neither `updateNoteFields` nor a flag write reaches the fake AnkiConnect client; asserted in `test_review.py` and `test_webui_review.py` | | product.md, R4. Save a rewrite |
| F-005-F2 | Catch a failed Remove and a failed suggestion Add (C3) | Frontend | | not started | In `app.js`, the Remove of an approved deck and the Add from the suggestion box each catch a failed call and show an err banner titled `Could not remove deck` and `Could not add deck` respectively, with the server's message as the detail; asserted in `test_webui_static.py` | | product.md, X12. Remove an approved deck |
| F-005-B2 | Own copy and exit 2 for git and taxonomy errors in a web run (C4) | Backend | | not started | A web run (Check, Sync, Sync (dry-run), Reformat old entries) whose pull fails as G4 or G5, whose commit or push fails as G6, or whose taxonomy file is missing or broken (X8) ends failed with exit 2 and the case's own copy in its output, never `Unexpected error:`; asserted in `test_webui_api.py` | | product.md, U3. Run fails inside the job |
| F-005-T1 | README test count (C5) | Testing | | not started | `README.md` states no test count that differs from the count `.venv/bin/python -m pytest --collect-only -q` reports on the same commit; checked by running both | | qa.md, How work is checked |
| F-005-B3 | `.env.example` lists the three key names (C6) | Backend | | not started | `.env.example` holds the lines `ANTHROPIC_API_KEY=`, `OPENAI_API_KEY=` and `GEMINI_API_KEY=`, each with no value, and no other line that is not a comment; asserted by a test that reads the file | | backend.md, Keys and secrets |
| F-005-D1 | Review styles in the design stylesheet (C7) | Design | | not started | `design/styles/app.css` and `src/flashcards/webui/static/app.css` are byte-identical, the Review section included; asserted by a test in `test_webui_static.py` that compares the two files | | design.md, Reading the designs |
| F-005-B4 | Sync skips a card with a stray line after its last field (C8) | Backend | | not started | `sync` and `export-csv` skip a pending card that holds a stray line after its last field, with the P2 skip reason in its SKIP line, and still import or export the file's other cards; `check` still exits 1 on that card; asserted in `test_sync.py` and `test_csv_export.py` | | product.md, P2. Stray line inside a card |
| F-005-B5 | Mark-imported without a CSV marks only importable cards (C9) | Backend | | not started | `mark-imported` with no `--from-csv`, over a file holding an importable, an invalid and a held pending card, dates the importable card only; the other two stay pending and are reported as S3 and X2 with `mark-imported` as the command; asserted in `test_mark_imported.py`, where a test of the corrected E4 replaces `test_without_csv_marks_all_pending` | | product.md, E4. Mark imported without a CSV |
| F-005-B6 | Web taxonomy edits pull first (C10) | Backend | | not started | Every taxonomy write of the web API (deck add, remove, promote and reject; category add and remove) pulls the personal repo before reading the taxonomy, as the CLI's `decks add` and `decks remove` do; a pull that fails as G4 or G5 refuses the edit with the case's copy and leaves the taxonomy file unchanged; asserted in `test_webui_api.py` against a temporary repository | | product.md, G3. Pull before reading |
| F-005-B7 | A second Accept on prerequisite drafts is refused (C11) | Backend | | not started | `POST /api/review/accept-prereqs` for a card no longer flagged Prereq, as after a first successful Accept, is refused with the R9 refusal copy before anything is written: the source file stays byte-identical and no flag write reaches the fake AnkiConnect client; asserted in `test_review.py` and `test_webui_review.py` | | product.md, R9. Accept prerequisite cards |
| F-005-F3 | Reject confirm copy (C12) | Frontend | | not started | The confirm `app.js` shows before rejecting a proposed deck is the X13 confirm copy, and the sentence `Cards using it stay held until you rename their Deck line.` appears nowhere in `app.js`; asserted in `test_webui_static.py` | | product.md, X13. Reject a proposed deck |
| F-005-F4 | Drop "details in Logs" from the move preview (C13) | Frontend | | not started | The warnings line `app.js` builds under Preview is the M7 UI copy, ending `(parked in a filtered deck).`, and `details in Logs` appears nowhere in `app.js`; asserted in `test_webui_static.py` | | product.md, M7. Markdown and Anki disagree |
| F-005-B8 | Check and sync show the malformed proposed-deck warning (C14) | Backend | | not started | With a taxonomy holding a malformed `[decks.proposed]` entry, or a `[decks.proposed]` that is not a table, `check` and `sync` log the X9 copy as a WARNING, and each exits as the same run would without it; asserted in `test_check.py` and `test_sync.py` | | product.md, X9. Malformed proposed entry |
| F-005-R1 | Stale citations of deleted documents (C15) | Release | F-005-T1 | not started | `README.md` cites `docs/release.md`, F6, for the personal repo; `design/README.md` and the docstrings of `src/flashcards/deck_migration.py` and `src/flashcards/taxonomy.py` cite role documents instead of deleted ones; the Cursor rule that keeps the old development plan up to date is removed from `.cursor/rules/`; a search of the repository outside `.git`, `.venv`, `CLAUDE.md` and `.claude/` for the name of each file the deleting commit of 2026-12-06 removed from `docs/` finds nothing; checked by running the search | | release.md, F6. Set up, or repair, the personal repo |
