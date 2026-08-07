# Shared Category Vocabulary — Design

**Date:** 2026-08-07
**Status:** Approved by user (brainstorming session)

## Problem

The "category" concept lives in four places that have drifted apart:

1. Global `~/.claude/CLAUDE.md` contains two different example lists (an
   open-ended one for flashcards, a closed one for tasks).
2. `~/.claude/personal/new-concepts.md` uses 12 distinct categories in
   practice, including near-duplicates (`calculus` vs `Mathematics`, `AI` vs
   `Machine Learning`).
3. The software treats `Card.category` as free text: `validator.py` only
   checks non-emptiness, then `anki.py` turns it into an Anki tag. A typo
   silently becomes a permanent tag.
4. `config.toml` has a `deck_allowlist` for decks but nothing for categories.

Multiple agents write these files (Claude Code, Cursor, Gemini, and a planned
claude.ai cowork job that harvests flashcards from past conversations), so the
vocabulary is a shared multi-writer resource with no owner.

## Decision summary

- **One source of truth**: `~/.claude/personal/categories.toml`, holding both
  categories and decks, each split into `approved` and `proposed`.
- **Prevention over repair**: strict two-tier vocabulary (no standing alias
  map); a one-time cleanup migrates existing data.
- **Held-back policy**: cards whose category or deck is only `proposed` are
  NOT synced to Anki; they are listed loudly in the sync report until the
  entry is promoted or rejected.
- **Git-backed personal dir**: `~/.claude/personal/` becomes its own git
  repository with a private GitHub remote — the transport that lets a cloud
  cowork job contribute. The flashcard tool pulls before each sync and
  auto-commits/pushes after.

## 1. The canonical file — `~/.claude/personal/categories.toml`

```toml
[approved]
categories = [
  "Agile/PM", "AI/ML", "Data Engineering", "English", "Git",
  "Mathematics", "Psychology", "Python", "SAP/ABAP", "Testing/CI", "Tools",
]
decks = [
  "Software Engineering", "Psychology", "History",
  "Politics", "Mathematics", "English",
]

[proposed]
# Agents append here when nothing in approved fits, e.g.:
# "Rust" = { kind = "category", added = "2026-08-07", by = "cursor" }
```

Decks are included because agents fill in the `Deck:` field too and it has the
same multi-writer drift risk; this file replaces `deck_allowlist`.

Proposed entries are inline tables keyed by the proposed name, with `kind`
(`"category"` or `"deck"`), `added` (date), and `by` (agent name) fields.
On promotion the name moves into the `approved` list matching its `kind`.

## 2. Agent contract

CLAUDE.md (both the flashcard and the tasks rules), Cursor rules, and
GEMINI.md each carry the same short paragraph:

> Categories and decks live in `~/.claude/personal/categories.toml`. Read it
> before assigning. Pick Category and Deck from `[approved]`. If nothing
> fits, add an entry to `[proposed]` with today's date and your agent name,
> and use that proposed name on the card — it will be held from Anki until
> approved.

The two divergent lists currently inside CLAUDE.md are deleted in favor of
this pointer, so CLAUDE.md can no longer drift from the file.

## 3. Software changes

- **New module `src/flashcards/vocabulary.py`**: loads `categories.toml` via
  stdlib `tomllib`; exposes approved and proposed sets for categories and
  decks. Malformed proposed entries produce a warning and are ignored; a
  missing file is an error with a setup hint.
- **`config.toml`**: gains `vocabulary_file =
  "~/.claude/personal/categories.toml"`; `deck_allowlist` and `unknown_deck`
  are removed; `unknown_deck` is re-added alongside a new `unknown_category`
  key (each `"error"` or `"warn"`), now validated against the vocabulary
  file instead of an inline allowlist.
- **`validator.py`**: three-way check for both category and deck:
  - **approved** → card syncs normally;
  - **proposed** → card is *held back* (not sent to Anki) and listed in a
    dedicated "held — awaiting promotion" section of the sync report;
  - **unknown** (in neither list) → `error`/`warn` per config, matching the
    existing pattern.
- **`sync.py`**: runs `git pull` in `~/.claude/personal` before parsing;
  after a successful sync, auto-commits and pushes any local changes. A merge
  conflict or dirty-merge state aborts the sync with a clear message rather
  than proceeding on inconsistent files.
- **Promotion flow**: moving a name from `[proposed]` to `[approved]` is a
  plain file edit; held cards sync on the next run with no other action.
  Rejection means renaming the category on the affected cards — the sync
  report lists exactly which cards those are.

## 4. Git setup

`~/.claude/personal/` becomes its own git repository (scoped to that
directory only, not all of `~/.claude`) with a **private** GitHub remote.
`*.bak` files are gitignored. Consciously accepted trade-off: personal
learning notes are stored on GitHub (private repo).

## 5. One-time cleanup (migration)

Run once at rollout, with a dry-run mode:

- Rewrite category names in `new-concepts.md` and `tasks-to-do.md` per the
  merge map: `calculus` → `Mathematics`; `AI` → `AI/ML`;
  `Machine Learning` → `AI/ML`. Normalize casing to match the approved list.
- Rename the corresponding existing Anki tags via AnkiConnect so history
  matches the new vocabulary (`calculus` → `Mathematics`,
  `AI`/`Machine_Learning` → `AI/ML` in tag-normalized form).
- No standing alias machinery remains afterward.

## 6. Future work (out of scope, designed for)

The claude.ai cowork job will write to its own inbox file (e.g.
`inbox-claude-web.md`) in the repo instead of appending to
`new-concepts.md`, avoiding same-region merge conflicts; the parser only
needs to accept additional input files. The job is also the natural weekly
reconciler: review `[proposed]`, promote/reject, and nag about held cards.
Separate spec later.

## 7. Error handling

- Git conflict on pull → abort sync, tell the user to resolve in
  `~/.claude/personal`.
- Missing `categories.toml` → error with a hint to create it (or run setup).
- Malformed `[proposed]` entry → warn, ignore the entry, continue.
- Held cards → never an error, but always visible in the sync report.

## 8. Testing

Tests are written first (project rule):

- `vocabulary.py`: valid file, malformed proposed entries, missing file.
- Validator: approved / proposed(held) / unknown outcomes for category and
  deck independently, including the sync-report held-card listing.
- Sync git behavior: pull before, commit+push after, abort on conflict
  (against a temp fixture repo).
- Cleanup script: dry-run output and idempotency (running twice changes
  nothing the second time).
