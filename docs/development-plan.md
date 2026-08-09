# Development Plan

Open development work for the flashcards tool. The shared-taxonomy system
(spec: `docs/superpowers/specs/2026-08-07-category-sync-design.md`) shipped in
full on 2026-08-07 — its milestone-by-milestone implementation plan lives in
git history (`docs/superpowers/plans/2026-08-07-category-sync-plan.md`,
removed after completion).

## Next up (unscheduled)

- **Browse… button for the taxonomy file**: the config panel's
  `taxonomy_file` field is a bare text input, unlike Source file and Log
  file which have a native file picker. Reuse the `/api/pick-file` endpoint
  (new `kind: "toml"` filter) and the existing `browsePath` helper in
  `app.js`.
Shipped 2026-08-09: **deck-to-deck card migration** (`flashcards migrate`
CLI + the Decks tab's "Move cards between decks" panel), per
`docs/superpowers/plans/2026-08-09-deck-migration-plan.md`. That plan's
design section also records the Anki scheduling-data research findings
(changeDeck preserves all scheduling state; per-card FSRS data is not
API-reachable; retention is per-preset; the collection still runs SM-2).

## Roadmap (planned evolutions, spec §7)

- **Hierarchy via Anki subdecks**: the card carries a single field
  (`Deck: Software Engineering::Git`) subsuming Category; taxonomy.toml
  becomes a tree of allowed paths; gating moves to tree depth (new top-level
  deck gated, new leaf open). Heavier one-time note migration via
  `changeDeck`.
- **Card priority**: `Priority:` field (`core` | `useful` | `nice-to-know`)
  assigned at creation; drives FSRS retention tiers per deck preset and
  banded new-card introduction order. Deliberately deferred: priority-based
  suspension and prerequisite (`depends-on`) gating. Design constraints
  from the 2026-08-08 research: retention is per-preset (= per deck), so
  per-card tiers require subdeck-per-tier (aligns with the subdeck
  hierarchy above); FSRS must first be enabled manually in Anki (the
  collection is still on SM-2, and the toggle is not API-reachable); the
  only new-card reposition path is a guarded `setSpecificValueOfCard`
  raw-column write.
- **Cowork job**: a claude.ai cloud job that harvests flashcards from past
  conversations into per-source inbox files in the personal repo
  (`onatyagiz/productivity-personal-notes`) and acts as weekly reconciler
  (review proposed decks, flag category bloat, nag about held cards).
  Needs its own spec.
