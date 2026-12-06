---
id: F-003
title: Cards from other assistants
stage: 3
gate: human_test
depends_on: F-001
gate_passed:
---

## Why
From `docs/development-plan.md`, item 5: "concept questions asked in Gemini, Perplexity, or the Perplexity Comet browser should end up as pending cards the Mac sync can import, using the same card contract and the same shared taxonomy as Claude Code and Claude web". Each assistant needs only read access to `taxonomy.toml` and a way to land card blocks where the Mac can read them. The plan names three delivery paths and builds the paste inbox first, "the guaranteed fallback for any assistant", which "needs no connector". The paste inbox rows (F-003-B1, B2, D1 and F1) need no open decision. They could stand on their own, as a feature or a stage of their own ahead of the rest; the person decides whether to split them out. Provenance (D10) and how each assistant gets the shared prompt (D11) block F-003-B3 and F-003-R1. Both are decided after manual checks T10 to T12 (`docs/qa.md`, Manual checks). If D10 chooses one file per assistant, this feature gains a dependency on F-002 then. An assistant that can only create files (delivery path 2) rides on F-004's inbox merge, a later stage. The cases and copy for the paste inbox are not yet in `docs/product.md`, Cases. They are written there before any row starts. Proposed gate human_test: it appends pasted cards to the live notes file.

## Acceptance criteria
1. Pasted text holding valid card blocks is appended to the source file as pending blocks, and the file's other lines stay byte-identical; proved by a test.
2. A block with an unknown deck is rejected with its line number, and when no block is valid nothing is written; proved by a test.
3. A block whose question is already in the source file, or is already a Front in Anki, is rejected; proved by tests against the fake AnkiConnect client.
4. Mixed input appends only the valid blocks and reports each reject with its line number; proved by a test.
5. `flashcards add --from-file`, `flashcards add --from-clipboard` and the web UI panel give the same result on the same input; proved by tests.
6. Every card from Gemini, Perplexity or Comet can be traced to its assistant, in the way D10 settles; proved by a test once D10 closes.
7. By hand, for the person's gate: two test cards from each of Gemini, Perplexity and Comet, written with the shared prompt and delivered by the path manual checks T10 to T12 found, end up as pending cards and pass `flashcards check` with no error.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-003-B1 | Validate and append pasted cards | Backend | | not started | Given text holding card blocks, the valid blocks are appended to the source file as pending blocks; a block with a parse or validation error, a question already in the source file, or a question already a Front in Anki is rejected with its line number and not appended; when no block is valid nothing is written; the source file's other lines stay byte-identical | | product.md, Scope: build only this |
| F-003-B2 | Add cards from a file or the clipboard | Backend | F-003-B1 | not started | `flashcards add --from-file <path>` and `flashcards add --from-clipboard` run F-003-B1 on that text, pull before reading and commit after writing (G3, G7), print each reject with its line number, and exit 1 when any block was rejected, else 0 | | product.md, Scope: build only this |
| F-003-D1 | Paste inbox panel | Design | | not started | A preview in `design/previews/` draws the "Add cards from text" panel: the text area, its Add button, the rejects with their line numbers and the result, using only classes and tokens defined in `design/styles/app.css` | | design.md, Screen inventory |
| F-003-F1 | Paste inbox in the web UI | Frontend | F-003-B1, F-003-D1 | not started | An API endpoint runs F-003-B1 on the posted text and returns the appended count and the rejects with line numbers; it is refused while a run job is busy, as R7 is, and pulls before and commits after (G3, G7); the panel's elements exist as the F-003-D1 preview draws them and `app.js` calls the endpoint; asserted in `test_webui_api.py` and `test_webui_static.py` | | frontend.md, The flows |
| F-003-B3 | Provenance of assistant cards | Backend | F-003-B1 | not started | Every card from Gemini, Perplexity or Comet records its assistant, by the source file it sits in or by a `Source:` line as D10 settles, and `check` and `sync` accept it | | product.md, Scope: build only this (OPEN D10) |
| F-003-R1 | Shared prompt and per-assistant setup | Release | F-003-B1 | not started | The shared prompt file on Drive holds the card contract; Gemini, Perplexity and Comet are each set up as D11 settles; two test cards from each, delivered by the path T10 to T12 found, pass `flashcards check` with no error; checked by hand | | release.md, Operations (OPEN D10, D11) |
