# Development Plan

Consolidated roadmap for the flashcards tool: every open idea, a difficulty
call for each, the manual tests that de-risk the uncertain ones, and the
decisions still open. Updated 2026-08-12.

Shipped so far:

- **2026-08-07 — shared taxonomy + category sync**
  (`docs/superpowers/specs/2026-08-07-category-sync-design.md`). The M6
  category migration also collapsed the old AI / Machine Learning
  categories into the single `AI/ML`.
- **2026-08-09 — deck-to-deck migration** (`flashcards migrate` CLI + the
  Decks tab "Move cards between decks" panel), per
  `docs/superpowers/plans/2026-08-09-deck-migration-plan.md`. That plan's
  design section records the Anki scheduling research: `changeDeck`
  preserves all scheduling state; per-card FSRS data is not API-reachable;
  retention is per-preset; the collection still runs SM-2.

## At a glance

Difficulty scale — **S**: an hour or two, no new machinery. **M**: a full
session; new module + endpoints + UI surface, tests first. **L**:
multi-day; a format/architecture change with data migration.

| # | Item                                       | Difficulty        | Blocked by |
|---|--------------------------------------------|-------------------|------------|
| 1 | `new-concepts.md` data repair              | S                 | — |
| 2 | Browse… button for `taxonomy_file`         | S                 | — |
| 3 | Flagged-card review — stage 1 (manual)     | M                 | — (spec ready) |
| 4 | Flagged-card review — stage 2 (LLM)        | M+                | #3; decision D1 |
| 5 | Chat capture from claude.ai ("Cowork job") | M code + unknowns | tests T1–T7; decision D4 |
| 6 | Subdeck hierarchy                          | L                 | — (do before #7) |
| 7 | Card priority tiers                        | M–L               | #6; decision D8 |

Suggested order: 1 and 2 as warm-ups; 3 next (its spec is done); run the
T-checks for 5 in parallel — they are app checks on the phone/Mac, no
coding; then pick 4 or 5. 6 and 7 stay parked until card volume makes
them worth it.

## 1. `new-concepts.md` data repair (S)

State re-verified 2026-08-12 — two findings from the earlier review have
since resolved themselves: the two 2026-08-05 distillation cards now carry
`Deck: AI/ML` and Imported dates, and the AI / Machine Learning category
merge shipped with M6. Still open:

- **Delete the test card** (`test 1 2?` / `3-4`). It was imported on
  2026-08-04, so it also exists as an Anki note in the English deck:
  remove the Markdown block *and* `deleteNotes` the Anki note (one-off
  manual action; resolve and confirm the note id before deleting).
- **Cosmetic tidy** — no parse impact: the parser splits blocks at
  `**Q:**` lines, not blank lines, and reads metadata keys in any order.
  Add the missing blank line before "What is a quadratic function?"
  (~line 639); collapse the double blank line left around the test card;
  optionally normalise metadata order to Category / Deck / Added /
  Imported (early cards use Category / Added / Deck — see D7).

## 2. Browse… button for `taxonomy_file` (S)

The config panel's `taxonomy_file` field is a bare text input, unlike
Source file and Log file which get a native file picker. Reuse the
`/api/pick-file` endpoint (new `kind: "toml"` filter) and the existing
`browsePath` helper in `app.js`.

## 3–4. Flagged-card review & repair (M, then M+)

Triage bad cards during Anki review with flag colors (red = split,
orange = needs prereqs, green = rewrite in place), then repair them from
a new web-UI Review tab. Spec:
`docs/superpowers/specs/2026-08-12-flagged-card-review-design.md`.

- **Stage 1 (M)** — Review tab with per-color filters and a manual Q/A
  editor; `updateNoteFields` keeps scheduling intact. The only genuinely
  new machinery is block-level Q/A rewriting in `writeback` (multi-line
  answers); the tab, endpoints, and busy-lock discipline mirror the
  migrate patterns. Milestone plan to be written when scheduled.
- **Stage 2 (M+)** — LLM (Large Language Model) proposals for
  splits/rewrites driven by user guidance; editable drafts; accept writes
  Markdown first, then Anki. Adds the pipeline's first delete path
  (`deleteNotes` on accepted splits) and its first LLM dependency — see
  decisions D1–D3.

## 5. Chat capture from claude.ai — the "Cowork job" (M code + unknowns)

**Goal**: harvest concept flashcards from past claude.ai conversations
(mobile included) into the Markdown master file. One architectural
constant keeps this tractable: AnkiConnect is a localhost API, so the
Anki import *always* runs on the Mac. A cloud or mobile flow only needs
to deliver Markdown card blocks somewhere the Mac can read — the
existing sync pipeline does the rest. The merge tooling is ordinary
parser/writeback work (M); all the risk lives in claude.ai platform
capabilities, which the manual tests below retire.

**Settled in the 2026-08 research conversation:**

- **Retrospective capture over in-the-moment**: a periodic session
  searches past chats and drafts cards. No per-chat setup, works from
  mobile, and a week's distance filters out what was already absorbed.
  Caveat: chats inside a claude.ai Project are only searchable from a
  session in that Project.
- **Format unchanged**: Markdown `**Q:**` / `**A:**` plus Category /
  Deck / Added / Imported. TSV's only advantage (native Anki import) is
  moot — Markdown stays the source of truth.
- **No mobile CLAUDE.md**: it is a Claude Code file on disk. Nearest
  equivalents: Remote Control (phone drives a Mac session), Claude Code
  on the web (reads a repo-committed CLAUDE.md), or plain project
  instructions in the chat app.

**Transport A — Google Drive** (researched; connector confirmed):

- The Drive connector exposes eight tools and `create_file` is the ONLY
  write — no update, append, delete, move, or rename. Duplicate
  filenames create duplicates. Same connector account-wide on web and
  mobile.
- Every Drive write needs a manual approval tap (a test write hung
  without one) — a problem for anything unattended.
- Cowork can edit existing files only when they are synced locally via
  Drive for Desktop (Mac awake); cloud-only files are create-only. No
  configuration gives both edit-in-place and laptop-closed.
- Hence the **inbox pattern**: harvest sessions only *create*
  `Flashcards/inbox/<timestamp>.md`; the local merge step does
  everything else. This removes the append requirement entirely.
- Two reported bugs, 3–4 months old and possibly fixed (recheck in
  T5–T6): scheduled-task sandboxes can't mount/write the Drive folder,
  and "Always allow" doesn't persist across scheduled runs. Also
  unresolved whether scheduled tasks run locally or in the cloud.

**Transport B — the personal git repo**
(`onatyagiz/productivity-personal-notes`, the original roadmap idea): an
`inbox/` directory in the repo; the local merge runs after the
pipeline's usual pull-before. Claude Code on the web can commit to
GitHub repos; whether a plain claude.ai / Cowork session can is untested
(T7). Prerequisite either way: the repo still needs its GitHub remote
wired up (T8) — also pending for the Cursor-rules paste.

**Build shape once transport is settled (M):** a local
`flashcards inbox-merge` step — glob the inbox, parse and validate each
batch, dedupe against the master (rule open, D6), append survivors as
pending blocks, archive the processed batch — after which the normal
sync imports them. Plus a harvest prompt / project instruction on the
claude.ai side.

## 6. Subdeck hierarchy (L)

The card carries a single field (`Deck: Software Engineering::Git`)
subsuming Category; `taxonomy.toml` becomes a tree of allowed paths;
gating moves to tree depth (new top-level deck gated, new leaf open).
One-time migration of every note via `changeDeck` (safe — preserves
scheduling), plus parser, validator, writeback, and docs changes. The L
is the format change rippling through every layer, not any single hard
piece. From the taxonomy spec §7.

## 7. Card priority tiers (M–L, after #6)

`Priority:` field (`core` | `useful` | `nice-to-know`) assigned at
creation; drives FSRS (Free Spaced Repetition Scheduler) retention tiers
per deck preset and banded new-card introduction order. Deliberately
deferred: priority-based suspension and prerequisite (`depends-on`)
gating. Constraints from the 2026-08-08 research: retention is
per-preset (= per deck), so per-card tiers require subdeck-per-tier
(hence after #6); FSRS must first be enabled manually in Anki (D8); the
only new-card reposition path is a guarded `setSpecificValueOfCard`
raw-column write.

## Manual test checklist (no coding — run in the claude.ai apps)

Results feed decisions D4 (transport) and D5 (cadence).

- [ ] **T1** Cowork on the Mac: read AND write an *existing* file in
  Drive (laptop open, Drive for Desktop syncing).
- [ ] **T2** Cowork from the phone: read and/or write the same existing
  `.md` file in Drive.
- [ ] **T3** Write to an existing Drive file with the laptop CLOSED —
  expected to fail (cloud-only files are create-only); confirms the
  ceiling.
- [ ] **T4** Repeat T1–T3 with a NEW file (the create path) — expected
  to work everywhere, one approval tap each.
- [ ] **T5** Does "Always allow" stick for Drive writes — within an
  interactive session, and across scheduled runs? (bug recheck)
- [ ] **T6** Create a scheduled task that writes a Drive file: does its
  sandbox see Drive at all, and does the app say it ran locally or in
  the cloud? (bug recheck + the local-vs-remote question)
- [ ] **T7** After T8: can a claude.ai session (chat and/or Cowork)
  commit an inbox file to the personal GitHub repo? A pass makes
  Transport B the likely winner (versioned, no duplicate-filename
  problem, and the local pipeline already pulls before every run).
- [ ] **T8** *(setup, not a test)* Add the GitHub remote to
  `~/.claude/personal` and push — pending since the taxonomy rollout.

Reading the results: T1/T2 pass with T3 failing ⇒ Drive edits are
Mac-awake only, but inbox-create still works from anywhere, so Transport
A stays viable via the inbox pattern. T5/T6 failing ⇒ scheduled harvests
are out for now — run the harvest as a manual weekly session either way.

## Open decisions

- **D1** Stage-2 LLM transport: official `anthropic` SDK + API key
  (recommended; the project's first runtime dependency, billed per call,
  separate from the Claude subscription) vs `claude -p` subprocess
  (subscription auth, no dependency, slower, schema enforced only by
  prompt). Spec §7.
- **D2** Stage-1 editor fields: Q/A only (recommended) or Category/Deck
  too. Spec §7.
- **D3** Where block-level `set_qa` rewriting lives (`writeback.py` vs a
  new module) — decide at stage-1 planning time.
- **D4** Chat-capture transport: Drive inbox (A) vs git-repo inbox (B) —
  decide after T1–T7.
- **D5** Harvest cadence and trigger: manual weekly session vs scheduled
  task — scheduled is doubtful today (approval taps; T5/T6 bugs).
- **D6** Inbox-merge dedupe rule: exact-question match vs fuzzier —
  decide at item-5 design time.
- **D7** Whether Category / Deck / Added / Imported becomes the enforced
  canonical field order, or order stays free (the parser is
  order-tolerant; today the drift is purely cosmetic).
- **D8** When to flip the collection from SM-2 to FSRS — a manual,
  collection-level toggle, not API-reachable; prerequisite for #7.
