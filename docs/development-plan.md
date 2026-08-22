# Development Plan

Consolidated roadmap for the flashcards tool: every open idea, a difficulty
call for each, the manual tests that de-risk the uncertain ones, and the
decisions still open. Updated 2026-08-22.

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
- **2026-08-22 — data repair, taxonomy Browse…, flagged-card Review tab
  (stage 1).** Removed the `test 1 2?` Markdown block (`flashcards check`
  → 210 cards); Anki had no matching note. Config panel `taxonomy_file`
  now has a Browse… button (`kind: "toml"`). Review tab lists Anki flags
  1–7, classifies with Split / Prereq / Rewrite, and saves Q/A via
  `writeback.set_qa` + `updateNoteFields` + flag clear. D2: Q/A editor
  only. D3: `set_qa` lives in `writeback.py`.
- **2026-08-22 — Review stage 2, M1+M2: LLM rewrite proposals + key
  management.** `llm.py` speaks Anthropic / OpenAI / Gemini over plain
  `urllib` (D1 resolved: REST, no SDK dependency; JSON-mode replies;
  transient failures retried once, auth failures name the env var).
  `[llm]` config: default/models/timeout/keys_file; models feed a
  per-call picker (Haiku 4.5 default, Opus 4.8, GPT-5 mini, Gemini 2.5
  Flash, Gemini 3.1 Pro for mathematics). Keys: env vars win, then the
  env-style `keys_file` (chmod 600, outside git) — managed from the
  Config tab's "LLM API keys" card (create-on-save, masked status, Test
  connection) or verified via `flashcards llm-ping`. Review tab: guidance
  box (cleared per card) + Propose rewrite pre-fills the Q/A editor
  (`POST /api/review/propose`, read-only until Save rewrite); the prompt
  embeds the card-quality contract (self-contained, acronyms expanded,
  `(Reminder: …)` prefix, one idea, plain text).

## At a glance

Difficulty scale — **S**: an hour or two, no new machinery. **M**: a full
session; new module + endpoints + UI surface, tests first. **L**:
multi-day; a format/architecture change with data migration.

| # | Item                                        | Difficulty        | Blocked by |
|---|---------------------------------------------|-------------------|------------|
| 1 | Flagged-card review — stage 2 rest (M3+M4)  | M                 | — (planned below) |
| 2 | Chat capture from claude.ai ("Cowork job")  | M code + unknowns | tests T1–T7; decision D4 |
| 3 | Subdeck hierarchy                           | L                 | — (do before #4) |
| 4 | Card priority tiers                         | M–L               | #3; decision D8 |

Suggested order: run the T-checks for #2 in parallel — they are app
checks on the phone/Mac, no coding; then pick #1 or #2. #3 and #4 stay
parked until card volume makes them worth it.

## 1. Flagged-card review — stage 2 remainder: M3 + M4 (M)

Stage 1 (filters, classify, manual rewrite) and stage-2 M1+M2 (LLM
provider layer, rewrite proposals) are live — see "Shipped so far".
Spec: `docs/superpowers/specs/2026-08-12-flagged-card-review-design.md`.
What's left is LLM-drafted *new* cards. Detailed plan (2026-08-22, built
on branch `review-prereq-split`):

**Proposals.** `POST /api/review/propose` gains a `kind` field
(`rewrite` default | `prereq` | `split`), and the Propose button's
label/behaviour follows the selected card's classification. For
prereq/split the LLM returns `{"cards": [{"question", "answer"}, …]}`
— at least 1 card for prereq, at least 2 for split — via kind-specific
system prompts that embed the same card-quality contract as rewrite.
Category and Deck are **not** LLM-chosen: drafts inherit the original
card's values (blank for Anki-only orphans) and stay editable.

**Drafts panel.** Proposing prereq/split fills an editable panel under
the editor: per draft, Q/A textareas, a category input, an
approved-deck select, and a remove button; plus "Add card". Accept
stays disabled until every draft has a non-empty question, answer,
category, and deck. Cancel discards; selecting another card resets.

**Accept paths** — both behind the run busy-lock, with pull-before and
commit-after like the rewrite endpoint:

- **M3 — `POST /api/review/accept-prereqs`** `{card_id, cards}`:
  `writeback.append_cards` appends canonical pending blocks (Q / A /
  Category / Deck / Added = today / empty Imported) in one atomic
  write, then the original card's flag is cleared. The original card
  stays. The normal sync later imports the pending blocks with its
  usual dedupe and taxonomy gating.
- **M4 — `POST /api/review/accept-split`** `{card_id, old_front,
  cards}`: resolve the Anki note id from `old_front` *before* touching
  anything; one atomic Markdown write removes the original block
  (`writeback.delete_block`) and appends the replacements; then — and
  strictly last — `AnkiClient.delete_notes`, the pipeline's first
  delete path, behind an explicit confirm dialog in the UI. Anki-only
  orphans skip the Markdown deletion but still get replacements
  appended and the note deleted.

**New machinery.** `writeback.append_cards` / `delete_block` (blank-line
hygiene: single separators, no double blanks after a deletion);
`AnkiClient.delete_notes` (+ FakeAnkiClient support);
`review.propose_cards` / `accept_prereqs` / `accept_split`;
`FlaggedCard` gains `category` so drafts can inherit it.

Order: M3 ships and is user-tested before M4 — M3 is append-only, M4
carries the delete risk. Tests first throughout.

## 2. Chat capture from claude.ai — the "Cowork job" (M code + unknowns)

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

## 3. Subdeck hierarchy (L)

The card carries a single field (`Deck: Software Engineering::Git`)
subsuming Category; `taxonomy.toml` becomes a tree of allowed paths;
gating moves to tree depth (new top-level deck gated, new leaf open).
One-time migration of every note via `changeDeck` (safe — preserves
scheduling), plus parser, validator, writeback, and docs changes. The L
is the format change rippling through every layer, not any single hard
piece. From the taxonomy spec §7.

## 4. Card priority tiers (M–L, after #3)

`Priority:` field (`core` | `useful` | `nice-to-know`) assigned at
creation; drives FSRS (Free Spaced Repetition Scheduler) retention tiers
per deck preset and banded new-card introduction order. Deliberately
deferred: priority-based suspension and prerequisite (`depends-on`)
gating. Constraints from the 2026-08-08 research: retention is
per-preset (= per deck), so per-card tiers require subdeck-per-tier
(hence after #3); FSRS must first be enabled manually in Anki (D8); the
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

- **D4** Chat-capture transport: Drive inbox (A) vs git-repo inbox (B) —
  decide after T1–T7.
- **D5** Harvest cadence and trigger: manual weekly session vs scheduled
  task — scheduled is doubtful today (approval taps; T5/T6 bugs).
- **D6** Inbox-merge dedupe rule: exact-question match vs fuzzier —
  decide at item-2 design time.
- **D7** Whether Category / Deck / Added / Imported becomes the enforced
  canonical field order, or order stays free (the parser is
  order-tolerant; today the drift is purely cosmetic).
- **D8** When to flip the collection from SM-2 to FSRS — a manual,
  collection-level toggle, not API-reachable; prerequisite for #4.
