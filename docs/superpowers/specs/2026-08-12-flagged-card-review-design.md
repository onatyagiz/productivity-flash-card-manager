# Flagged-Card Review & Repair — Design Spec

Status: agreed 2026-08-12. Stage 1 shipped 2026-08-22 (classify-in-UI
2026-08-22). Stage 2 not yet built.
Feeds on the AnkiConnect flag research (verified 2026-08-12, §3).

## 1. Problem

Some cards turn out to be bad during review: too dense (several ideas in
one card), missing prerequisite knowledge, or unclearly worded. Reviewing
them is wasted effort, but fixing them mid-review breaks the review flow.
The fix workflow must let the user flag a card in one keystroke while
reviewing, then classify and repair later, keeping Markdown and Anki in
step.

## 2. Flag taxonomy (the contract)

Any Anki flag means "look at this later." Classification happens on the
Review tab, not during Anki review: the three buttons write flag colors
1–3. Tooling then treats those colors as:

| Flag | Color  | Button   | Repair action |
|------|--------|----------|---------------|
| 1    | red    | Split    | split into multiple cards, delete original |
| 2    | orange | Prereq   | keep card, add preliminary cards |
| 3    | green  | Rewrite  | rewrite in place |

Colors 4–7 are listed with everything else until the user classifies
them. Flags are per-card; with the Basic model that is per-note in
practice.

## 3. API facts (verified live, 2026-08-12)

- Search: `flag:1`..`flag:7`; `-flag:0` = any flag. Works through the
  existing `AnkiClient.find_cards`.
- `cardsInfo` returns `flags` (int, color code) and `note` (note id) per
  card — the read side needs no new AnkiConnect actions.
- Clearing/setting: `setSpecificValueOfCard(card, keys=["flags"],
  newValues=[0])` — the documented safe use of that action.
- `updateNoteFields` rewrites Front/Back on an existing note, preserving
  all scheduling state. `deleteNotes` removes note + card + history.

## 4. Stage 1 — Review tab, manual rewriting

A fourth web-UI tab: **Review**, with a flagged-card count badge.

```
[ Config | Decks | Review (5) | Logs ]

┌─ Flagged cards ──────────────────────────────────────┐
│ [All 5] [Split 3] [Prereq 1] [Rewrite 0] [Unclass. 1]│
│  What is JSONL persistence?           SE  · review   │
│  What is an open table format?        SE  · learning │
│  How is this project laid out?        SE  · Anki-only│
├─ Classify ───────────────────────────────────────────┤
│ [Split] [Prereq] [Rewrite]                           │
├─ Edit card ──────────────────────────────────────────┤
│ Q: [textarea]                                        │
│ A: [textarea]                                        │
│ [Save rewrite]  [Clear flag]                         │
└──────────────────────────────────────────────────────┘
```

- **List**: `GET /api/review/flags` joins every Anki flagged card (`-flag:0`)
  to Markdown blocks by Front. Filter chips above the list: All, Split,
  Prereq, Rewrite, and Unclass. (flag is not 1/2/3 yet). The list itself
  stays undifferentiated — no per-row color badges. Shows question, deck,
  queue state, and an "Anki-only" marker for orphans with no Markdown
  block.
- **Classify**: selecting a card enables Split / Prereq / Rewrite under
  the list (`POST /api/review/classify` with flag 1 / 2 / 3). That writes
  the Anki flag; Unclass. then excludes the card. Stage 2 repair actions
  will read this classification.
- **Editor**: selecting a card loads Q/A (from the Markdown block when
  matched, else from the Anki note). Save rewrite:
  1. resolve the Anki note id by the **old** Front first (Front is the
     join key — resolve before mutating);
  2. rewrite the Markdown block (new `writeback` machinery: block-level
     Q/A replacement, multi-line answers supported);
  3. `updateNoteFields` on the Anki note (scheduling preserved);
  4. clear the flag; personal repo pull-before / commit-after.
  Orphans save to Anki only (adopting them into Markdown is a non-goal
  for now).
- **Stage 1 repair** is still Q/A rewrite + clear flag for every class.
  Splitting/prereq authoring stays manual (Markdown edits / agent
  sessions) until stage 2.
- Same busy-lock discipline as migrate (409 while a run job is active).

## 5. Stage 2 — LLM-assisted proposals

On a selected flagged card, a guidance input plus **Propose**:

```
│ Guidance: [ split by the three concepts; assume     ]│
│           [ I know what columnar storage is         ]│
│ [Propose with AI]                                    │
├─ Proposal (editable drafts) ─────────────────────────┤
│ Action: replace with 3 cards                         │
│  1) Q: … A: …  [Category ▾] [Deck ▾]                 │
│  2) Q: … A: …                                        │
│  3) Q: … A: …                                        │
│ [Accept]  [Discard]                                  │
```

- The LLM (Large Language Model) receives: the card (Q/A/category/deck),
  the flag meaning, the user's guidance, and the taxonomy lists — so
  proposals conform to approved vocabulary; the sync validator still
  gates at import time.
- Proposal shape is schema-constrained: `{action: rewrite | split |
  prereq, cards: [{question, answer, category, deck}], rationale}`.
  Drafts are editable before accepting.
- **Accept semantics** (Markdown first, then Anki, so a failed Anki call
  leaves the card visibly flagged rather than silently lost):
  - *rewrite* → exactly the stage-1 manual path;
  - *split* → one atomic Markdown write appends the N new pending blocks
    and removes the original block; then `deleteNotes` the original.
    Replacements import via the normal sync pipeline as new cards (fresh
    scheduling — correct, the old memory never formed). No `Replaces:`
    link field is needed because add+delete happen in one accept.
  - *prereq* → append pending blocks; clear the original's flag,
    scheduling untouched (no `setDueDate` postponement — let FSRS/SM-2
    handle it).
- `deleteNotes` is the pipeline's first delete path: the accept dialog
  shows exactly what will be deleted, and only stage-2 accepts can reach
  it.

### LLM integration choice

- **Recommended: official `anthropic` Python SDK** — the project's first
  runtime dependency. Model `claude-opus-5`; structured outputs via
  `output_config.format` with a raw JSON schema (stdlib `json`, no
  Pydantic). Auth via `ANTHROPIC_API_KEY` or an `ant auth login` profile
  (SDK resolves either automatically); requires an Anthropic API account
  (billed per call, separate from the Claude subscription).
- **Alternative (fallback)**: subprocess to Claude Code headless
  (`claude -p`) — reuses the existing subscription auth, zero new
  dependencies, but slower per call and the JSON contract is
  prompt-enforced rather than schema-enforced.
- Decision deferred to build time (depends on whether an API key is
  acceptable); the design isolates the call behind one
  `propose_repair(card, flag, guidance, taxonomy) -> Proposal` function
  so the transport is swappable.

## 6. Non-goals

- Unprompted/automatic LLM repair (the user always initiates and edits).
- Bulk operations across many cards at once.
- Flag colors 4–7.
- Adopting Anki-only orphans into Markdown.
- Postponing orange originals with `setDueDate`.

## 7. Open decisions

- SDK + API key vs `claude -p` subprocess (recommendation: SDK; needs
  the user's call on API billing).
- Whether stage 1 ships with a plain-text answer editor only, or
  Category/Deck fields too (recommendation: Q/A only — taxonomy edits
  belong to the Decks tab and validator).
- Where `set_qa` block rewriting lives (`writeback.py` vs a new module)
  — decide at planning time.
