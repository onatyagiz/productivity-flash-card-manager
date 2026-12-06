# Development Plan

Consolidated roadmap for the flashcards tool: every open idea, a difficulty
call for each, the manual tests that de-risk the uncertain ones, and the
decisions still open. Updated 2026-09-05.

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
- **2026-08-22 — Review stage 2, M3+M4: LLM prereq/split drafts + the
  first delete path.** Propose follows the card's classification
  (`kind` on `/api/review/propose`); prereq/split return editable
  new-card drafts (Category/Deck inherited from the original, never
  LLM-chosen) in a drafts panel with add/remove and a
  complete-fields-only Accept. `POST /api/review/accept-prereqs`
  appends canonical pending blocks (`writeback.append_cards`) and
  clears the flag — sync imports them with dedupe + taxonomy gating.
  `POST /api/review/accept-split` resolves the note id first, removes
  the original block + appends replacements in one atomic write
  (`writeback.delete_block`), then `AnkiClient.delete_notes` strictly
  last, behind a UI confirm; orphans skip the Markdown removal.
  `FlaggedCard` gained `category`. That completes the flagged-card
  review feature; only stage-2 LLM authoring *quality* tuning remains
  ad hoc.

## At a glance

Difficulty scale: **S** is an hour or two, no new machinery. **M** is a
full session; new module + endpoints + UI surface, tests first. **L** is
multi-day; a format/architecture change with data migration.

| # | Item                                        | Difficulty        | Blocked by |
|---|---------------------------------------------|-------------------|------------|
| 4 | Second source: cloud `new-concepts.md`      | S–M               | check T9; decision D9 |
| 5 | Cards from Gemini, Perplexity, Comet        | S code + unknowns | checks T10–T12; decisions D10, D11 |
| 1 | Chat capture from claude.ai ("Cowork job")  | M code + unknowns | tests T1–T7; decision D4 |
| 2 | Subdeck hierarchy                           | L                 | none (do before #3) |
| 3 | Card priority tiers                         | M–L               | #2; decision D8 |

Suggested order: #4 first, since it is small and the Drive file is
already receiving cards. Then the paste inbox from #5 (S, no unknowns)
and the per-assistant checks T10–T12. Then run the T-checks for #1 (app
checks on the phone/Mac, no coding) and build #1. #2 and #3 stay parked
until card volume makes them worth it.

## 4. Second source: the cloud `new-concepts.md` (S–M)

**Context (2026-09-05).** `taxonomy.toml` now lives on Google Drive at
`My Drive/16- To process/taxonomy.toml`; the old local path
`~/.claude/personal/taxonomy.toml` is a symlink to it, so the tool's
`taxonomy_file` config needs no change. A second flashcard file exists
at `My Drive/16- To process/New concepts/new-concepts.md` (a 5 August
copy of the local file: 103 cards, 101 imported, 2 pending). Claude web
appends to that file through the Drive connector; Claude Code keeps
appending to the local `~/.claude/personal/new-concepts.md`. The two
files are separate inboxes, not copies, and are not meant to converge.

**Why this is safe with the current design.** Import state is per card,
inside the file (`Imported:` date), so a second file needs no shared
state. Sync already skips a question that exists in Anki (duplicate
Front), which covers a card that appears in both files with identical
wording. Cards missing the `Imported:` line are pending and get the line
on writeback, so the Claude web prompt need not emit it.

**Goal.** Let `sync`, `check`, and the web UI operate on more than one
source file, so one `flashcards sync` imports pending cards from both
files. This lifts the original spec's "multi-file runs" out-of-scope
note.

**Build shape.**

- Config: add `source_files = ["~/.claude/personal/new-concepts.md",
  "<drive path>/New concepts/new-concepts.md"]`. Keep `source_file` as
  a one-element fallback for backward compatibility. `--file` and
  `FLASHCARDS_SOURCE` still narrow a run to one path.
- `config.resolve_sources()` returns a list; `resolve_source()` stays
  for callers that need exactly one (review tab, migrate).
- `sync` and `check` loop over the list. Each file is parsed, validated,
  synced, and written back independently, so a parse failure in one
  file does not block the other. Summary lines are per file plus a
  total.
- Cross-file duplicate question check in the validator, reported as a
  warning (not an error), so near-duplicates surface without blocking.
- Web UI: Config tab gets a second Browse… row (or a list editor);
  Cards/Review tabs get a source picker where they currently assume one
  file.
- Tests: config resolution with list and legacy scalar; sync over two
  fixtures where one has a malformed card; cross-file duplicate warning;
  writeback touches only the file the card came from.

**Risks specific to the Drive file.**

- The Drive connector rewrites the whole file (read, append, write
  back). As the file grows, so does the chance Claude web truncates or
  alters an old card. Mitigation options are in D9.
- Writeback goes through the Drive for Desktop mount. Do not run sync
  while a Claude web session is saving; last writer wins.
- Drive "stream" mode can leave a cloud-only placeholder. The folder is
  marked Available offline; the tool should still fail with a clear
  message if the path reads as empty or is missing.

**Relation to item 1.** Item 1 assumed the connector could only create
files, hence the inbox pattern. On 2026-09-05 the Drive connector's
tool list in Claude Code included `update_file` alongside
`create_file`, which suggests edit-in-place is now possible at least
from Claude Code. Check T9 tests whether the claude.ai chat app can do
the same. If it can, the desktop side of item 1 collapses into this
item: Claude web appends straight to the second source and no
inbox-merge step is needed. The mobile and laptop-closed cases still
need item 1's inbox pattern. The D6 dedupe rule applies here too.

## 5. Cards from other assistants: Gemini, Perplexity, Perplexity Comet (S code + unknowns)

**Goal.** Concept questions asked in Gemini, Perplexity, or the Perplexity
Comet browser should end up as pending cards the Mac sync can import,
using the same card contract and the same shared taxonomy as Claude Code
and Claude web.

**What every assistant needs.** Two things only: read access to
`taxonomy.toml` (for Category and Deck), and a way to land Markdown card
blocks in a file the Mac can read. Item 4 gives the tool multiple source
files; item 1 gives it an inbox merge. This item is about the delivery
step per assistant, which is where the unknowns live.

**Shared prompt.** Keep one session-end prompt file on Drive at
`My Drive/16- To process/flashcard-prompt.md` holding the card contract
(the text used for Claude web on 2026-09-05), so each assistant reads the
same rules instead of carrying its own copy. Each assistant identifies
itself in `[decks.proposed]` entries: `claude-web`, `gemini`,
`perplexity`, `perplexity-comet`.

**Delivery paths, most to least convenient.**

1. **Append in place** to a Drive Markdown file (the item 4 path). Only
   works if the assistant can read and rewrite an existing Drive file.
2. **Create a new file** in a Drive inbox folder (the item 1 path). Works
   wherever the assistant can create files at all.
3. **Paste inbox** (new, S): an "Add cards from text" panel in the web
   UI and a matching `flashcards add --from-clipboard` / `--from-file`
   command. Input is raw card blocks copied from any chat. The tool
   parses and validates them (taxonomy gating, duplicate Front check
   against the master and Anki), reports rejects with line numbers, and
   appends survivors as pending blocks via `writeback.append_cards`.
   This is the guaranteed fallback for any assistant, needs no connector,
   and is the first thing to build under this item.

**Per-assistant expectations (unverified, to be settled by T10–T12).**

- **Gemini.** Has native Google Drive access within the Google account.
  Unknown whether a chat can write a plain `.md` file or only Google
  Docs. If Docs only, a Doc named per session in an inbox folder is
  still usable: the merge step would need a Docs-to-text export, which
  is extra work, so the paste inbox is the likely default.
- **Perplexity.** Drive connector is read-oriented as far as known;
  writing files is not expected. Default to the paste inbox. Its
  "Spaces" feature can hold standing instructions, which is the place
  for the shared prompt.
- **Perplexity Comet.** A browser agent, so it can in principle operate
  any web app: open the Drive inbox folder and upload a file, or drive
  a web text editor. It may also be able to read the Drive file's
  content through the browser and produce the appended version. Most
  capable of the three but the least predictable; test whether it can
  complete the append-in-place path without manual steps.

**Provenance.** Per-agent files (`new-concepts-gemini.md` and so on,
each a `source_files` entry from item 4) give provenance for free and
keep each connector's whole-file rewrite small. Adding a `Source:`
metadata line instead would change the card format and the parser's
metadata regex. See D10.

**Tests.**

- Paste inbox: valid blocks append; a block with an unknown deck is
  rejected with its line number and nothing is written; a duplicate
  Front against the master is rejected; a duplicate against Anki is
  rejected; mixed input appends only the valid blocks; the master's
  untouched regions compare byte for byte.
- Manual checks T10–T12 below, one per assistant, using the same two
  test cards so results are comparable.

## 1. Chat capture from claude.ai — the "Cowork job" (M code + unknowns)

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

## 2. Subdeck hierarchy (L)

The card carries a single field (`Deck: Software Engineering::Git`)
subsuming Category; `taxonomy.toml` becomes a tree of allowed paths;
gating moves to tree depth (new top-level deck gated, new leaf open).
One-time migration of every note via `changeDeck` (safe — preserves
scheduling), plus parser, validator, writeback, and docs changes. The L
is the format change rippling through every layer, not any single hard
piece. From the taxonomy spec §7.

## 3. Card priority tiers (M–L, after #2)

`Priority:` field (`core` | `useful` | `nice-to-know`) assigned at
creation; drives FSRS (Free Spaced Repetition Scheduler) retention tiers
per deck preset and banded new-card introduction order. Deliberately
deferred: priority-based suspension and prerequisite (`depends-on`)
gating. Constraints from the 2026-08-08 research: retention is
per-preset (= per deck), so per-card tiers require subdeck-per-tier
(hence after #2); FSRS must first be enabled manually in Anki (D8); the
only new-card reposition path is a guarded `setSpecificValueOfCard`
raw-column write.

## Manual test checklist (no coding, run in the assistant apps)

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
  `~/.claude/personal` and push; pending since the taxonomy rollout.
- [ ] **T9** From the claude.ai chat app (web, then phone), append two
  cards to the existing Drive `new-concepts.md` using the session-end
  prompt. Then diff the file against its previous version: only the new
  blocks should differ. Run `flashcards check --file <drive path>` and
  confirm two new pending cards. Feeds item 4 and D9.
- [ ] **T10** Gemini: give it the shared prompt and two test concept
  questions. Record which delivery path it manages: append to the Drive
  `.md`, create a `.md` in the inbox folder, create a Google Doc, or
  text in chat only. Check it read `taxonomy.toml` (correct Category
  and Deck on both cards).
- [ ] **T11** Perplexity: same two questions, prompt stored in a Space.
  Record the delivery path reached. Expected: chat text only, so
  confirm the paste inbox accepts the output unedited.
- [ ] **T12** Perplexity Comet: same two questions. First ask it to
  append to the existing Drive file through the browser; if that fails,
  ask it to upload a new file to the inbox folder. Record manual steps
  needed (logins, confirmations) and whether the existing cards
  survived untouched (diff as in T9).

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
  decide at item-1 design time.
- **D7** Whether Category / Deck / Added / Imported becomes the enforced
  canonical field order, or order stays free (the parser is
  order-tolerant; today the drift is purely cosmetic).
- **D8** When to flip the collection from SM-2 to FSRS — a manual,
  collection-level toggle, not API-reachable; prerequisite for #3.
- **D9** Shape of the Drive-side source: keep the current file (103
  cards, mostly already imported, growing) or start a fresh
  `new-concepts-web.md` holding only cards written by Claude web. A
  small file keeps the connector's whole-file rewrite cheap and makes
  T9's diff check trivial. Decide after T9.
- **D10** Provenance for multi-assistant cards: one file per assistant
  (no format change, several `source_files` entries) or a `Source:`
  metadata line in the card (format change, parser and reformat work).
  Leaning per-assistant files; decide with D9.
- **D11** Whether each assistant gets standing instructions (Gemini
  Gems, Perplexity Spaces, Comet's memory) pointing at the shared prompt
  file, or the prompt is pasted per session. Standing instructions are
  preferred once T10–T12 show the file is readable from each app.
