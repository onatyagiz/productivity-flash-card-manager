# Shared Taxonomy — Implementation Plan

**Spec:** `docs/superpowers/specs/2026-08-07-category-sync-design.md`
**Scope:** spec sections 1–6 only. Future work (subdeck hierarchy, card
priority) is explicitly excluded.
**Method:** tests first (project rule) — each milestone starts with red
tests, then the implementation that turns them green.

## Milestone 1 — Taxonomy file + loader

1. Create `~/.claude/personal/taxonomy.toml` with the approved lists from
   the spec (`[categories].names`, `[decks].approved`, empty
   `[decks.proposed]`).
2. Tests for `src/flashcards/taxonomy.py`: valid file; missing file (error
   with setup hint); malformed `[decks.proposed]` entry (warned, ignored);
   accessors for category list, approved decks, proposed decks.
3. Implement `taxonomy.py` with stdlib `tomllib`.

## Milestone 2 — Config changes

1. Tests: `taxonomy_file` key (default `~/.claude/personal/taxonomy.toml`,
   `~` expanded); new `unknown_category` key; `unknown_deck` retained;
   `deck_allowlist` removed — loading a config that still contains it fails
   with a clear migration message.
2. Implement in `config.py`; update `config.example.toml`.

## Milestone 3 — Validator + sync report

1. Tests: category listed → passes; category unknown → error/warn per
   `unknown_category`. Deck approved → passes; deck proposed → card held
   (excluded from sync, present in report's "held — awaiting deck
   promotion" section with card identifiers); deck unknown → error/warn.
2. Implement in `validator.py` and the sync-report rendering in `sync.py`.

## Milestone 4 — Git integration

1. Tests (against a temp fixture repo): `git pull` runs before parsing;
   local changes auto-committed and pushed after a successful sync; merge
   conflict or dirty-merge state aborts with a clear message; personal dir
   not being a git repo → actionable error.
2. Implement a small `personal_repo.py` helper (pull / commit-push /
   status) used by `sync.py`; UI writes reuse it (Milestone 5).
3. Setup documentation: initializing `~/.claude/personal` as a repo,
   `.gitignore` for `*.bak`, adding the private GitHub remote (manual user
   step).

## Milestone 5 — CLI + Web UI

1. Tests: deck CLI commands (`list/add/remove`) operate on
   `taxonomy.toml`; new promote/reject commands for proposed decks; config
   round-trip through the UI API includes `taxonomy_file` and
   `unknown_category` and no `deck_allowlist`; deck tab API returns
   approved + proposed (with `added`/`by`) + held-card count; UI writes to
   taxonomy.toml auto-commit via `personal_repo.py`.
2. Implement: repoint `decks` module from config to taxonomy; extend
   `webui/server.py` endpoints; update `webui/static` (config panel field,
   deck tab proposed section with promote/reject, categories list).

## Milestone 6 — One-time cleanup (migration)

1. Tests: dry-run prints planned changes without writing; idempotent
   (second run is a no-op); category rewrites in `new-concepts.md` and
   `tasks-to-do.md` (`calculus`→`Mathematics`, `AI`→`AI/ML`,
   `Machine Learning`→`AI/ML`, casing normalization).
2. Implement as a script with `--dry-run`; Anki tag renames via
   AnkiConnect run only with user confirmation.

## Milestone 7 — Agent contract rollout

1. Update `~/.claude/CLAUDE.md`: replace both embedded category lists with
   the contract paragraph from spec §2.
2. Provide the same paragraph for Cursor rules and GEMINI.md (files created
   where the user directs).
3. Update project `README.md` to document the taxonomy file and workflow.

## Order & dependencies

M1 → M2 → M3 → M4 → M5 → M6 → M7. M6 and M7 are independent of each other
but both require M1–M5 deployed; M7 goes last so agents only get the new
contract once the software enforces it.

## Follow-up work (unscheduled)

Noted 2026-08-07, after rollout. Both feed the future-work items in the spec
(§7: subdeck hierarchy, card priority):

- **Deck-to-deck card migration**: move a selected set of cards from one
  Anki deck to another (AnkiConnect `changeDeck`), with a dry-run listing
  and Markdown `Deck:` lines updated to match. Prerequisite machinery for
  the subdeck-hierarchy migration.
- **Anki scheduling-data research**: survey what AnkiConnect exposes for
  rearranging cards — new-card queue positions (`due` on `queue == 0`),
  per-preset `desiredRetention`, FSRS stability/retrievability per card —
  and which write paths are safe (`setSpecificValueOfCard` guards,
  `setDueDate`, `forgetCards`). Feeds the priority tiers design.
