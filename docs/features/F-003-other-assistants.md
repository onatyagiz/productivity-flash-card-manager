---
id: F-003
title: Cards from other assistants
stage: 3
gate: human_test
depends_on: F-001, F-006
gate_passed:
---

## Why
Concept questions asked in Gemini, Perplexity or the Perplexity Comet browser should end up as pending cards the Mac sync can import, with the same card contract and the same shared taxonomy as Claude Code and Claude web. Each assistant needs two things only: read access to `taxonomy.toml`, for Category and Deck, and a way to land card blocks in a file the Mac can read. This sketch comes from the former development plan, item 5.

One shared session-end prompt, kept on Drive at `My Drive/16- To process/flashcard-prompt.md`, holds the card contract (the text used for Claude web on 2026-09-05), so every assistant reads the same rules instead of carrying its own copy. Each assistant names itself in the `by` field of the `[decks.proposed]` entries it writes: `claude-web`, `gemini`, `perplexity`, `perplexity-comet`.

Three delivery paths, most to least convenient: (1) append in place to a Drive Markdown file, the path of F-002, which works only if the assistant can read and rewrite an existing Drive file; (2) create a new file in a Drive inbox folder, the path of F-004, wherever the assistant can create files at all; (3) the paste inbox, F-006, the guaranteed fallback, split out on 2026-12-06 and built first. What each assistant can reach is unverified until manual checks T10 to T12 (`docs/qa.md`, Manual checks). Expected: Gemini has native Drive access, but may write only Google Docs, not plain `.md` files; reading a Doc would need a Docs-to-text step, so the paste inbox is its likely default. Perplexity's Drive connector is read-oriented as far as known, so the paste inbox is its default, and its Spaces can hold standing instructions. Comet is a browser agent that could in principle upload a file to the inbox or append through the Drive web page: the most capable of the three and the least predictable.

Provenance (D10): one file per assistant (`new-concepts-gemini.md` and so on, each a `source_files` entry of F-002) gives provenance for free and keeps each connector's whole-file rewrite small; a `Source:` metadata line instead changes the card format, the parser and reformat. D10 and D11 (standing instructions per assistant, or a pasted prompt) block F-003-B3 and F-003-R1, and are decided after T10 to T12. If D10 chooses one file per assistant, this feature gains a dependency on F-002 then. The rows keep their IDs from before the split; F-003-B1, B2, D1 and F1 are now F-006-B1, B2, D1 and F1. Proposed gate human_test: assistant cards reach the live notes file and, through sync, the live Anki collection.

## Acceptance criteria
1. Every card from Gemini, Perplexity or Comet can be traced to its assistant, in the way D10 settles; proved by a test once D10 closes.
2. By hand, for the person's gate: two test cards from each of Gemini, Perplexity and Comet, written with the shared prompt and delivered by the path manual checks T10 to T12 found, end up as pending cards and pass `flashcards check` with no error, and a deck any of them proposed names that assistant in its `by` field.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-003-B3 | Provenance of assistant cards | Backend | F-006-B1 | not started | Every card from Gemini, Perplexity or Comet records its assistant, by the source file it sits in or by a `Source:` line as D10 settles, and `check` and `sync` accept it | | product.md, Scope: build only this (OPEN D10) |
| F-003-R1 | Shared prompt and per-assistant setup | Release | F-006-B1 | not started | The shared prompt file on Drive holds the card contract; Gemini, Perplexity and Comet are each set up as D11 settles; two test cards from each, delivered by the path T10 to T12 found, pass `flashcards check` with no error; checked by hand | | release.md, Operations (OPEN D10, D11) |
