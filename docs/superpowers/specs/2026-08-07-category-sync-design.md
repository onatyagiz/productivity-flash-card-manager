# Shared Taxonomy (Categories & Decks) — Design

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

- **One source of truth**: `~/.claude/personal/taxonomy.toml`, holding both
  categories and decks.
- **Categories are open**: agents may add new categories to the list
  directly, without approval. Decks are gated: two-tier
  `approved`/`proposed`, promoted by the user.
- **Prevention over repair**: no standing alias map; a one-time cleanup
  migrates existing data.
- **Held-back policy (decks only)**: cards whose deck is only `proposed` are
  NOT synced to Anki; they are listed loudly in the sync report until the
  entry is promoted or rejected.
- **Git-backed personal dir**: `~/.claude/personal/` becomes its own git
  repository with a private GitHub remote — the transport that lets a cloud
  cowork job contribute. The flashcard tool pulls before each sync and
  auto-commits/pushes after.

## 1. The canonical file — `~/.claude/personal/taxonomy.toml`

```toml
[categories]
# Open list: agents may add a new category here directly when nothing fits.
names = [
  "Agile/PM", "AI/ML", "Data Engineering", "English", "Git",
  "Mathematics", "Psychology", "Python", "SAP/ABAP", "Testing/CI", "Tools",
]

[decks]
# Gated list: agents must NOT add here; new decks go to [decks.proposed].
approved = [
  "Software Engineering", "Psychology", "History",
  "Politics", "Mathematics", "English",
]

[decks.proposed]
# Agents append here when no approved deck fits, e.g.:
# "Philosophy" = { added = "2026-08-07", by = "cursor" }
```

Decks are included because agents fill in the `Deck:` field too; this file
replaces `deck_allowlist`. The asymmetry is deliberate: a category is just an
Anki tag (cheap, reversible), while a deck is a structural Anki object the
user manages, so only decks require approval. Proposed deck entries are
inline tables keyed by the deck name, with `added` (date) and `by` (agent
name) fields; on promotion the name moves into `approved`.

## 2. Agent contract

CLAUDE.md (both the flashcard and the tasks rules), Cursor rules, and
GEMINI.md each carry the same short paragraph:

> Categories and decks live in `~/.claude/personal/taxonomy.toml`. Read it
> before assigning. Pick Category from `[categories]`; if nothing fits, add
> the new category to that list and use it. Pick Deck from
> `[decks].approved`; if no deck fits, add an entry to `[decks.proposed]`
> with today's date and your agent name and use that deck name on the card —
> the card will be held from Anki until the deck is approved.

The two divergent lists currently inside CLAUDE.md are deleted in favor of
this pointer, so CLAUDE.md can no longer drift from the file.

## 3. Software changes

- **New module `src/flashcards/taxonomy.py`**: loads `taxonomy.toml` via
  stdlib `tomllib`; exposes the category list plus approved and proposed
  deck sets. Malformed proposed entries produce a warning and are ignored; a
  missing file is an error with a setup hint.
- **`config.toml`**: gains `taxonomy_file =
  "~/.claude/personal/taxonomy.toml"`; `deck_allowlist` and `unknown_deck`
  are removed; `unknown_deck` is re-added alongside a new `unknown_category`
  key (each `"error"` or `"warn"`), now validated against the taxonomy
  file instead of an inline allowlist.
- **`validator.py`**:
  - Category (two-way): **listed** in `[categories]` → syncs; **unknown** →
    `error`/`warn` per config. (Unknown means the agent skipped the
    add-to-list step — likely a typo or a rule violation.)
  - Deck (three-way): **approved** → syncs; **proposed** → card is *held
    back* (not sent to Anki) and listed in a dedicated "held — awaiting deck
    promotion" section of the sync report; **unknown** → `error`/`warn` per
    config.
- **`sync.py`**: runs `git pull` in `~/.claude/personal` before parsing;
  after a successful sync, auto-commits and pushes any local changes. A merge
  conflict or dirty-merge state aborts the sync with a clear message rather
  than proceeding on inconsistent files.
- **Promotion flow (decks)**: moving a name from `[decks.proposed]` to
  `[decks].approved` is a plain file edit; held cards sync on the next run
  with no other action. Rejection means renaming the deck on the affected
  cards — the sync report lists exactly which cards those are.

## 4. Web UI changes

The web UI currently edits `deck_allowlist`/`unknown_deck` in config and its
deck tab manages that config list; removing `deck_allowlist` forces these
changes:

- **Config panel**: exposes `taxonomy_file` (path, validated to exist and
  parse) plus the `unknown_category` / `unknown_deck` settings, which remain
  config values.
- **Deck tab**: list/add/remove operate on `[decks].approved` in
  `taxonomy.toml` instead of config. The tab also shows `[decks.proposed]`
  entries (name, date, proposing agent) with promote/reject actions and the
  held-card count from the last sync report — making the review step two
  clicks instead of a hand edit.
- **Categories**: shown and editable in the UI as a plain list (categories
  are open; no gating).
- UI writes to `taxonomy.toml` go through the same auto-commit path as sync,
  so the git-backed personal repo never accumulates uncommitted UI edits.

## 5. Git setup

`~/.claude/personal/` becomes its own git repository (scoped to that
directory only, not all of `~/.claude`) with a **private** GitHub remote.
`*.bak` files are gitignored. Consciously accepted trade-off: personal
learning notes are stored on GitHub (private repo).

## 6. One-time cleanup (migration)

Run once at rollout, with a dry-run mode:

- Rewrite category names in `new-concepts.md` and `tasks-to-do.md` per the
  merge map: `calculus` → `Mathematics`; `AI` → `AI/ML`;
  `Machine Learning` → `AI/ML`. Normalize casing to match the approved list.
- Rename the corresponding existing Anki tags via AnkiConnect so history
  matches the new vocabulary (`calculus` → `Mathematics`,
  `AI`/`Machine_Learning` → `AI/ML` in tag-normalized form).
- No standing alias machinery remains afterward.

## 7. Future work (out of scope, designed for)

The claude.ai cowork job will write to its own inbox file (e.g.
`inbox-claude-web.md`) in the repo instead of appending to
`new-concepts.md`, avoiding same-region merge conflicts; the parser only
needs to accept additional input files. The job is also the natural weekly
reconciler: review `[decks.proposed]`, flag category-list bloat or
near-duplicate categories, and nag about held cards. Separate spec later.

**Planned evolution — hierarchy via Anki subdecks.** Categories relate to
decks many-to-one (every current category has exactly one home deck), so a
later revision moves the hierarchy into Anki's native deck paths: the card
carries a single field, `Deck: Software Engineering::Git`, subsuming
Category. `taxonomy.toml` becomes a tree of allowed paths, and the software
does no category→deck mapping at all — it validates a path and passes it
through. The open/gated asymmetry is expressed as tree depth: creating a new
*top-level* deck goes through `proposed` + hold-back; adding a leaf under an
existing parent is open. Studying stays flexible both ways — a parent deck
interleaves its children automatically, while a leaf can be drilled alone
from the deck screen. Consciously accepted costs: a heavier one-time
migration (notes relocated to their new deck paths via AnkiConnect
`changeDeck`, not just tag renames), a deliberate deviation from the
"few decks, tags for topics" Anki doctrine (low risk at this scale under
FSRS presets), and one deck path per card — cross-cutting labels, if ever
needed, would reintroduce tags for that axis.

**Planned evolution — card priority.** Importance is assigned at creation:
the card format gains a `Priority:` field (`core` | `useful` |
`nice-to-know`) and the agent contract instructs writers to set it. Review
*frequency* is deliberately NOT the lever (FSRS already times reviews
optimally); priority instead drives two mechanisms:

- **Retention tiers**: FSRS `desiredRetention` per deck preset (verified
  live: 0.9 today, writable via `saveDeckConfig`) — e.g. 0.95 for core
  material, 0.85 for nice-to-know.
- **Introduction order**: for a new card (`queue == 0`), Anki's `due` field
  is an integer queue position, and new cards are introduced in ascending
  position within the daily `perDay` budget. At sync time, after `addNote`,
  the card's position is set into a band by priority (core 0–9,999; useful
  10,000–19,999; nice-to-know 20,000+; insertion order within a band) via
  AnkiConnect `setSpecificValueOfCard` on `due` — guarded to only ever
  touch cards whose `queue == 0`, since writing `due` on a review card
  would corrupt its schedule. Re-scoring later (e.g. by the cowork job)
  is the same call. Under the subdeck evolution, the preset's
  `newGatherPriority` must be set to "lowest position" so bands order
  introduction globally across the tree rather than per subdeck.

Deliberately deferred for now: priority-based suspension of low-value
cards, and prerequisite (`depends-on`) gating between cards.

## 8. Error handling

- Git conflict on pull → abort sync, tell the user to resolve in
  `~/.claude/personal`.
- Missing `taxonomy.toml` → error with a hint to create it (or run setup).
- Malformed `[decks.proposed]` entry → warn, ignore the entry, continue.
- Held cards → never an error, but always visible in the sync report.

## 9. Testing

Tests are written first (project rule):

- `taxonomy.py`: valid file, malformed proposed entries, missing file.
- Validator: listed/unknown outcomes for category; approved / proposed(held)
  / unknown outcomes for deck, including the sync-report held-card listing.
- Web UI API: config round-trip including `taxonomy_file`; deck
  list/add/remove against a fixture `taxonomy.toml`; promote/reject of
  proposed decks; auto-commit on UI writes.
- Sync git behavior: pull before, commit+push after, abort on conflict
  (against a temp fixture repo).
- Cleanup script: dry-run output and idempotency (running twice changes
  nothing the second time).
