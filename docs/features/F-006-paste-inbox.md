---
id: F-006
title: Paste inbox
stage: 2
gate: human_test
depends_on: F-001, F-005
gate_passed:
---

## Why
Concept questions asked in Gemini, Perplexity or the Perplexity Comet browser should end up as pending cards the Mac sync can import, with the same card contract and the same shared taxonomy as Claude Code and Claude web (F-003). Of the three ways an assistant can deliver cards, the paste inbox is the guaranteed fallback for any assistant and needs no connector, so it is built first, and on its own: an "Add cards from text" panel in the web UI and a matching `flashcards add --from-clipboard` / `--from-file` command. The input is raw card blocks copied from any chat. The tool parses and validates them (taxonomy gating, and a duplicate check of each question against the source file and against the Fronts in Anki), reports each reject with its line number, and appends the survivors as pending blocks through the same append path as Accept prereqs (`docs/product.md`, R9). This build sketch comes from the former development plan, item 5. No open decision blocks it, which is why it was split out of F-003 on 2026-12-06. With several source files (F-002), which file receives the append is D18, carried by F-002-B5, not by this feature. The cases and copy for the paste inbox are not yet in `docs/product.md`, Cases; they are written there, in scoping for this stage, before any row starts. Proposed gate human_test: it appends pasted cards to the live notes file.

## Acceptance criteria
1. Pasted text holding valid card blocks is appended to the source file as pending blocks, and the file's other lines stay byte-identical; proved by a test.
2. A block with an unknown deck is rejected with its line number, and when no block is valid nothing is written; proved by a test.
3. A block whose question is already in the source file, or is already a Front in Anki, is rejected; proved by tests against the fake AnkiConnect client.
4. Mixed input appends only the valid blocks and reports each reject with its line number; proved by a test.
5. `flashcards add --from-file`, `flashcards add --from-clipboard` and the web UI panel give the same result on the same input; proved by tests.
6. By hand, for the person's gate: two card blocks copied from a chat and pasted into the panel, and two more given to `flashcards add --from-file`, end up as pending blocks in the notes file and pass `flashcards check` with no error.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-006-B1 | Validate and append pasted cards | Backend | | not started | Given text holding card blocks, the valid blocks are appended to the source file as pending blocks; a block with a parse or validation error, a question already in the source file, or a question already a Front in Anki is rejected with its line number and not appended; when no block is valid nothing is written; the source file's other lines stay byte-identical | | product.md, Scope: build only this |
| F-006-B2 | Add cards from a file or the clipboard | Backend | F-006-B1 | not started | `flashcards add --from-file <path>` and `flashcards add --from-clipboard` run F-006-B1 on that text, pull before reading and commit after writing (G3, G7), print each reject with its line number, and exit 1 when any block was rejected, else 0 | | product.md, Scope: build only this |
| F-006-D1 | Paste inbox panel | Design | F-005-D1 | not started | A preview in `design/previews/` draws the "Add cards from text" panel: the text area, its Add button, the rejects with their line numbers and the result, using only classes and tokens defined in `design/styles/app.css` | | design.md, Screen inventory |
| F-006-F1 | Paste inbox in the web UI | Frontend | F-006-B1, F-006-D1 | not started | An API endpoint runs F-006-B1 on the posted text and returns the appended count and the rejects with line numbers; it is refused while a run job is busy, as R7 is, and pulls before and commits after (G3, G7); the panel's elements exist as the F-006-D1 preview draws them and `app.js` calls the endpoint; asserted in `test_webui_api.py` and `test_webui_static.py` | | frontend.md, The flows |
