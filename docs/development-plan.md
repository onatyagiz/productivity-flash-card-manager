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
- **Deck-to-deck card migration**: move a selected set of cards from one
  Anki deck to another (AnkiConnect `changeDeck`), with a dry-run listing
  and Markdown `Deck:` lines updated to match. Prerequisite machinery for
  the subdeck-hierarchy migration below.
- **Anki scheduling-data research**: survey what AnkiConnect exposes for
  rearranging cards — new-card queue positions (`due` on `queue == 0`),
  per-preset `desiredRetention`, FSRS stability/retrievability per card —
  and which write paths are safe (`setSpecificValueOfCard` guards,
  `setDueDate`, `forgetCards`). Feeds the priority-tiers design below.

## Roadmap (planned evolutions, spec §7)

- **Hierarchy via Anki subdecks**: the card carries a single field
  (`Deck: Software Engineering::Git`) subsuming Category; taxonomy.toml
  becomes a tree of allowed paths; gating moves to tree depth (new top-level
  deck gated, new leaf open). Heavier one-time note migration via
  `changeDeck`.
- **Card priority**: `Priority:` field (`core` | `useful` | `nice-to-know`)
  assigned at creation; drives FSRS retention tiers per deck preset and
  banded new-card introduction order. Deliberately deferred: priority-based
  suspension and prerequisite (`depends-on`) gating.
- **Cowork job**: a claude.ai cloud job that harvests flashcards from past
  conversations into per-source inbox files in the personal repo
  (`onatyagiz/productivity-personal-notes`) and acts as weekly reconciler
  (review proposed decks, flag category bloat, nag about held cards).
  Needs its own spec.
