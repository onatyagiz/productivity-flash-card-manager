---
id: F-002
title: Second source file on Google Drive
stage: 2
gate: human_test
depends_on: F-001
gate_passed:
---

## Why
From `docs/development-plan.md`, item 4: Claude web appends cards to a second `new-concepts.md` on Google Drive through the Drive connector while Claude Code keeps appending to the local file, and "the two files are separate inboxes, not copies, and are not meant to converge". The goal is to "let `sync`, `check`, and the web UI operate on more than one source file, so one `flashcards sync` imports pending cards from both files". The card format does not change, because import state lives inside each block (`docs/product.md`, Why it is shaped this way). The code rows need no open decision. D9 (keep the existing Drive file, or start a fresh `new-concepts-web.md`) decides only which Drive file the live config names, so it blocks F-002-R1 and the hand check, not the code. D17 blocks only F-002-B4: which file a command that works on one file uses when there are several. The cases and copy for several source files are not yet in `docs/product.md`, Cases. They are written there, in scoping for this stage, before any row starts. Proposed gate human_test: it imports into the live Anki collection and writes `Imported:` dates into the live notes files, one of them on Drive.

## Acceptance criteria
1. With two source files configured, one `flashcards sync` imports the importable pending cards of both, and each card's `Imported:` date is written into the file the card came from; proved by a test over two fixture files.
2. A malformed card in one source file does not stop the other file's cards from importing. A source path that is missing, or that reads as empty (a Drive placeholder not yet downloaded), is reported by its path, and nothing is written to it; proved by tests.
3. A source file with no card imported in the run stays byte-identical (`docs/backend.md`, The invariants, 5); proved by a test.
4. The same question in two source files is a warning naming both files, never an error; proved by a test.
5. A config holding only `source_file` behaves as it does today; proved by the existing suite passing unchanged and a test of the one-element fallback.
6. The Config tab shows and saves the list of source files; proved by the static and API tests, and by hand in light and dark (`docs/qa.md`, The cases as a checklist, the by-hand line).
7. By hand, for the person's gate: with the live config naming the local file and the Drive file D9 settles, `flashcards check` reports both files, and one web UI Sync imports a card Claude web appended through the Drive connector and writes its date into the Drive file. Manual check T9 (`docs/qa.md`, Manual checks) runs first.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-002-B1 | Several source files in the config | Backend | | not started | `source_files` in the config resolves to its paths in order; a config holding only `source_file` resolves to that one path; `--file` narrows a run to the one path given; a config saved by the tool or the web UI keeps the list | | backend.md, The data model |
| F-002-B2 | Sync and check over every source file | Backend | F-002-B1 | not started | One `sync` over two source files imports the importable pending cards of both and writes each card's `Imported:` date into the file it came from; a malformed card in one file does not stop the other file's cards; a missing or empty source path is reported by its path and not written; a file with no card imported stays byte-identical; `check` and `sync` report each file's counts and a total; the web UI's Check, Sync and Sync (dry-run) cover the same list | | backend.md, Write paths |
| F-002-B3 | Same question in two source files | Backend | F-002-B1 | not started | `check` and `sync` over two files that hold the same question, matched as P7 matches, warn once with both files and line numbers; both cards stay importable and the exit code is unaffected | | product.md, P7. Same question twice in the file |
| F-002-B4 | Single-file commands with several source files | Backend | F-002-B2 | not started | With two source files configured, migrate, the Review tab's writes, reformat, export-csv and mark-imported act on the file or files D17 names, and every other file stays byte-identical | | product.md, Scope: build only this (OPEN D17) |
| F-002-D1 | Source card for several files | Design | | not started | A preview in `design/previews/` draws the Config tab's Source card holding two or more source files, each with its Browse…, and the run bar's source line for several files, using only classes and tokens defined in `design/styles/app.css` | | design.md, Screen inventory |
| F-002-F1 | Config tab edits the source list | Frontend | F-002-B1, F-002-D1 | not started | `GET /api/config` returns `source_files` and `PUT /api/config` saves it; the Source card renders one row per file with Browse… as the F-002-D1 preview draws it, and the run bar names the files; asserted in `test_webui_api.py` and `test_webui_static.py` | | frontend.md, Edit and save the config |
| F-002-R1 | Live config names the Drive source | Release | F-002-B2 | not started | The live config lists the local notes file and the Drive file D9 names, and `flashcards check` reports both files with no parse error; checked by hand | | release.md, Operations (OPEN D9) |
