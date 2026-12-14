---
id: F-007
title: Design review of shipped screens
stage: 5
gate: human_test
depends_on: F-001, F-005, F-008
gate_passed:
---

## Why
Three screens shipped ahead of their design: the Config tab in part (the Taxonomy file field, Unknown category and the LLM API keys card), the Decks tab, whose preview still draws the single deck-allowlist panel the taxonomy replaced, and the Review tab, which has no preview at all (`docs/design.md`, Screen inventory). The person decided on 2026-12-06 (D15) that the shipped screens are the design reference: their previews are drawn from them, not designed afresh. This feature reviews the shipped Config, Decks and Review screens and brings `design/` into line with them, so that a later change to those screens has a preview to be checked against. The Review styles reach `design/styles/app.css` earlier, in F-005-D1 (C7); the Review preview row depends on it, and on F-008-F3, since the Review tab it draws is the one F-008 leaves: no filter chips, no classify buttons, three Propose buttons, and no confirm before a replace (decided 2026-12-14). No open decision blocks it. Proposed gate human_test: whether a preview draws its screen faithfully, in light and dark, is judged by eye, so the person compares each preview with the running page before the feature counts as done.

## Acceptance criteria
1. `design/previews/04-config-form.html` draws the shipped Config tab's three cards, Source, Behaviour & logging and LLM API keys, with every label, hint and button of screen 2 in `docs/product.md`, Copy strings; proved by a test that finds each string in the preview.
2. `design/previews/05-decks-panel.html` draws the shipped Decks tab's four cards (Approved decks with Suggest, Move cards between decks, Proposed decks, Categories) with every string of screen 3; proved likewise.
3. A new `design/previews/08-review-panel.html` draws the shipped Review tab as F-008 leaves it (the flagged list, the Q/A editor with guidance and the three Propose buttons, the drafts panel with Q, A and Deck per draft, no Category input, and the no-kept-question hint; no filter chips, no classify buttons) with every string of screen 4; proved likewise.
4. The three previews use only classes defined in `design/styles/app.css`, apart from `.dsc*` scaffolding, and each names its design group on its first line; proved by a test.
5. By hand, for the person's gate: each of the three previews, opened beside the running page in light and dark, shows the same cards, controls and copy.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-007-D1 | Config and Decks previews from the shipped screens | Design | | not started | `04-config-form.html` and `05-decks-panel.html` hold every string of screens 2 and 3 in `docs/product.md`, Copy strings, keep `<!-- @dsCard group="Panels" -->` as their first line, and use only classes defined in `design/styles/app.css` outside `.dsc*`; asserted by a new test over `design/previews/` | | design.md, Screen inventory |
| F-007-D2 | Review preview from the shipped screen | Design | F-005-D1, F-008-F3 | not started | A new `08-review-panel.html`, first line `<!-- @dsCard group="Panels" -->`, holds every string of screen 4 in `docs/product.md`, Copy strings, and uses only classes defined in `design/styles/app.css` outside `.dsc*`; asserted by the same test | | design.md, Screen inventory |
