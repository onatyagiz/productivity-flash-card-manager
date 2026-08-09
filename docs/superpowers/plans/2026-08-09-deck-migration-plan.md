# Deck-to-Deck Card Migration — Implementation Plan

**Scope:** move a selected set of cards from one Anki deck to another with a
dry-run listing, keeping the Markdown `Deck:` lines in step. Prerequisite
machinery for the subdeck-hierarchy migration (spec §7 of
`docs/superpowers/specs/2026-08-07-category-sync-design.md`).
**Method:** tests first (project rule) — each milestone starts with red
tests, then the implementation that turns them green.

## Design

### Command shape

```
flashcards migrate FROM_DECK TO_DECK [--category NAME] [--apply]
```

- Dry-run **by default**; `--apply` executes (mirrors
  `scripts/migrate_categories.py`, not `sync --dry-run` — a bulk move that
  touches Anki and the personal repo warrants opt-in writes).
- Positional `FROM_DECK` / `TO_DECK` avoid the argparse `--from` keyword
  problem and read naturally.
- `--category` narrows the selection to cards whose Category (Anki side:
  tag, via `normalise_tag`) matches — this is exactly the slice the future
  subdeck migration needs ("move tag `git` cards from `Software
  Engineering` to `Software Engineering::Git`").

### Selection & matching

Two sides, one selection rule (source deck + optional category):

- **Anki side:** `findCards` with `deck:"FROM" [tag:...]` → `cardsInfo`
  for each card's Front field, deck, queue, and type. Front is the join
  key back to Markdown (`Card.question`), same convention as
  `AnkiClient.find_duplicate`.
- **Markdown side:** parse the source file; select cards with
  `Deck: FROM_DECK` (and the category filter). **Pending cards are
  rewritten too** — they are not in Anki yet, but rewriting their `Deck:`
  line makes them import into the target deck later, which is what a
  rename-style migration means.

Discrepancies never block the move; the dry run reports them:

- imported Markdown card whose Front has no Anki match in `FROM_DECK`;
- Anki card in `FROM_DECK` with no Markdown block (predates the tool or
  lives in another file).

### What the move preserves (research, 2026-08-08)

Verified against live AnkiConnect (API v6, 121 actions) and the upstream
README — full findings in project memory (`anki-scheduling-api-findings`):

- `changeDeck` rewrites only the card's deck pointer. Interval, ease,
  due, reps/lapses, the review log, suspension, and FSRS (Free Spaced
  Repetition Scheduler) memory state all travel with the card untouched.
  It creates the target deck in Anki if missing.
- The card adopts the **target deck's preset** afterwards. Currently moot:
  every deck shares preset id=1 "Default" (desiredRetention 0.9), and the
  collection still runs SM-2, not FSRS.
- Per-card FSRS state is not readable/writable via AnkiConnect (no such
  actions, even upstream) — irrelevant here since `changeDeck` preserves
  it implicitly. No `setSpecificValueOfCard` raw-column writes anywhere in
  this feature.
- `changeDeck` takes **card IDs** (numeric). The Basic model is one card
  per note, so card-level selection is note-level in practice.

### Taxonomy gating

- `TO_DECK` must be in `[decks].approved`. Proposed → error naming the
  promotion path (`flashcards decks add`); unknown → error with the same
  hint. No auto-proposing from a bulk operation.
- `FROM_DECK` needs no taxonomy standing (it may be a legacy name being
  migrated away from). Removing an emptied source deck from the taxonomy
  or from Anki stays manual (`flashcards decks remove`; deck deletion in
  Anki proper).

### Git integration

Same envelope as `sync`: `pull_if_repo` on the personal dir before
parsing; after a successful `--apply` that rewrote Markdown,
`commit_and_push_if_repo` with message
`flashcards migrate: FROM → TO (<summary>)`.

### Web UI

A **"Move cards between decks" card on the Decks tab**, placed after
"Approved decks". Rationale: it is a deck-level operation, the tab already
owns the deck vocabulary, and the runbar's parameterless run-command
pattern cannot carry From/To. Two parameters only (per product decision);
`--category` stays CLI-only.

- **From deck**: dropdown of Anki's live deck list (`deckNames`) — the
  source is wherever cards physically are, including legacy decks absent
  from the taxonomy. Anki unreachable → the card shows the existing
  "Start Anki" affordance instead of the form.
- **To deck**: dropdown of the taxonomy's **approved** decks only — the
  gating is enforced by construction; no free text, no unknown/proposed
  error path in the UI.
- **Preview** (disabled while From == To): synchronous
  `POST /api/migrate/plan {from, to}` returning move count, queue-state
  counts, Markdown-rewrite count (pending split out), and discrepancies.
  Runs `plan_migration()`; changes nothing.
- **Apply**: button labelled with the count ("Move 12 cards") — the
  explicit-count label is the confirmation step. Synchronous
  `POST /api/migrate/apply {from, to}`; the server **re-plans** and
  applies (never trusts a stale preview), then refreshes the decks
  payload. Rejected 409 while a run job is busy (shares `ctx.run`'s
  lock check), like the taxonomy write endpoints it commits/pushes the
  personal repo synchronously.

### Edge cases

- **Suspended cards** move and stay suspended; the dry run's queue
  summary (new/learning/review/suspended counts) makes that visible.
- **Cards parked in a filtered deck**: excluded from the move with a
  warning (their `cardsInfo.deckName` is the filtered deck); the user
  empties the filtered deck first. Keeps the first iteration unambiguous.
- **FROM == TO**, unknown source deck, empty selection: user-fixable
  errors (exit 2, house style).
- **AnkiConnect duplicate Fronts across decks**: matching is
  Front-within-`FROM_DECK` only, so cross-deck duplicates are untouched.

## Milestone 1 — AnkiClient migration surface

1. Tests (`tests/test_anki_client.py` or extend existing): new methods
   build the right action/params — `find_cards(query)`,
   `cards_info(ids)` (numeric IDs preserved, returns Front/deck/queue/
   type), `change_deck(card_ids, deck)`; AnkiConnect errors propagate as
   `AnkiConnectError`.
2. Extend `tests/conftest.py::FakeAnkiClient` with an in-memory card
   store (`cardId`, `front`, `deck`, `queue`, `type`, `tags`) plus
   recording `change_deck`; `find_cards`/`cards_info` filter it.
3. Implement the three methods in `src/flashcards/anki.py`.

## Milestone 2 — Migration planner (pure logic)

1. New module `src/flashcards/deck_migration.py`; tests in
   `tests/test_deck_migration.py` against in-memory cards + FakeAnkiClient
   data, no filesystem:
   - selection by source deck; `--category` filter (tag-normalised);
   - pending Markdown cards selected for rewrite but not expected in Anki;
   - discrepancy detection both directions;
   - queue-state counts in the plan;
   - taxonomy gating: approved passes, proposed/unknown target raises
     with the promotion hint; FROM == TO raises; empty selection raises.
2. Implement `plan_migration(cards, anki_cards, from_deck, to_deck,
   taxonomy, category=None) -> MigrationPlan` — dataclass holding
   `anki_moves` (id + short question), `md_rewrites` (Cards),
   `discrepancies`, `queue_counts`. Pure function; no I/O.

## Milestone 3 — Markdown `Deck:` write-back

1. Tests (`tests/test_writeback.py`): `set_deck(lines, card, new_deck)`
   replaces the value inside the card's block only (mirror of
   `set_imported` with a `DECK_RE`); preserves line endings; leaves other
   cards' identical `Deck:` lines alone; idempotent on re-run.
2. Implement in `src/flashcards/writeback.py`; reuse
   `write_file_atomic`.

## Milestone 4 — CLI command

1. Tests (`tests/test_cli_migrate.py`), driving `cli.main` with
   FakeAnkiClient + tmp personal dir (existing test_sync/test_cli_settings
   patterns):
   - dry-run default: prints the listing (moves with queue summary,
     rewrites, discrepancies, "pass --apply" hint), **no** `change_deck`
     calls, file untouched, no git commit;
   - `--apply`: one `change_deck` batch, `Deck:` lines rewritten,
     `commit_and_push_if_repo` called with the migrate message;
   - `pull_if_repo` runs before parsing in both modes;
   - taxonomy-gating errors exit 2; unreachable AnkiConnect exits 1.
2. Implement: `migrate` subparser in `cli.py` (parents=[common]) +
   `run_migration(plan, client, path, lines)` apply-side in
   `deck_migration.py`; a `MigrationResult.summary()` in the
   `SyncResult` style for logs and the commit message.

## Milestone 5 — Web UI: move-cards panel

1. API tests (`tests/test_webui_api.py` patterns, FakeAnkiClient wired
   into the server context):
   - `GET /api/migrate/decks` → `{from: [Anki deck names],
     to: [approved decks]}`; Anki unreachable → 502 with the
     start-Anki hint message;
   - `POST /api/migrate/plan` → counts, queue summary, discrepancies;
     no `change_deck` calls, file untouched;
   - `POST /api/migrate/apply` → moves + rewrites + commit/push, decks
     payload refreshed in the response; re-plans server-side;
   - `from == to` or unapproved `to` → 400; run job busy → 409.
2. Static/UI tests (`tests/test_webui_static.py` style): the Decks tab
   contains the move card's elements (two selects, preview button,
   apply button hidden until a preview exists).
3. Implement: endpoints in `webui/server.py` (reusing
   `plan_migration`/`run_migration`); the card in `index.html`; populate/
   preview/apply logic in `app.js` (decks payload already loaded by the
   tab; result surfaced via the existing status banner).

## Milestone 6 — Docs & plan bookkeeping

1. README: document the `migrate` command (dry-run default, `--apply`,
   `--category`, what is preserved, taxonomy gating) and the UI panel.
2. `docs/development-plan.md`: drop the two completed "Next up" bullets
   (this feature; the scheduling research — findings recorded above) and
   note the priority-tiers constraint discovered by the research:
   retention is per-preset, so per-card tiers imply subdeck-per-tier.

## Order & dependencies

M1 → M2 → M3 → M4 → M5 → M6. M2 and M3 are independent of each other
(both need only M1's fake-client shape); M4 needs all three; M5 reuses
M2's planner and M4's apply path.

## Open decisions (recommendation in parentheses)

- Subcommand name: `migrate` vs `decks move` (`migrate` — it operates on
  cards and files, not on the taxonomy the `decks` group manages).
- Also rewrite pending cards' `Deck:` lines (yes — rename semantics; a
  `--imported-only` escape hatch can wait for a real need).
- Raw Anki `--query` passthrough for arbitrary selections (defer — the
  deck + category slice covers the hierarchy-migration use case).
- UI discrepancy detail: first iteration shows counts with a "details in
  Logs" hint rather than per-card listings (keep the panel small; the
  dry-run log already lists every card).
