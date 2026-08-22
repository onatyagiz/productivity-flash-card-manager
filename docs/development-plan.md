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

## At a glance

Difficulty scale — **S**: an hour or two, no new machinery. **M**: a full
session; new module + endpoints + UI surface, tests first. **L**:
multi-day; a format/architecture change with data migration.

| # | Item                                       | Difficulty        | Blocked by |
|---|--------------------------------------------|-------------------|------------|
| 1 | Flagged-card review — stage 2 (LLM)        | M+                | — (planned below) |
| 2 | Chat capture from claude.ai ("Cowork job") | M code + unknowns | tests T1–T7; decision D4 |
| 3 | Subdeck hierarchy                          | L                 | — (do before #4) |
| 4 | Card priority tiers                        | M–L               | #3; decision D8 |

Suggested order: run the T-checks for #2 in parallel — they are app
checks on the phone/Mac, no coding; then pick #1 or #2. #3 and #4 stay
parked until card volume makes them worth it.

## 1. Flagged-card review — stage 2 (LLM) (M+) — planned 2026-08-22

Stage 1 is live on the Review tab (filters, classify buttons, manual
Q/A rewrite). Spec:
`docs/superpowers/specs/2026-08-12-flagged-card-review-design.md`.

Stage 2 adds LLM proposals driven by user guidance; editable drafts;
accept writes Markdown first, then Anki. Adds the pipeline's first
delete path (`deleteNotes` on accepted splits).

### Design (agreed 2026-08-22)

**Provider layer** — a new `llm.py` module speaks to three providers
over plain HTTPS with `urllib` (no SDKs — same zero-dependency style as
`AnkiClient`): Anthropic Messages, OpenAI Chat Completions, and Google
Gemini `generateContent` (useful for mathematics-heavy cards). Models
are named `provider:model` strings. Every call requests JSON output
(OpenAI `response_format`, Gemini `responseMimeType`; Anthropic by
prompt) and parses it defensively. This resolves D1.

**Config** — new `[llm]` section in `config.toml`:

```toml
[llm]
default = "anthropic:claude-haiku-4-5"
models = [
  "anthropic:claude-haiku-4-5",
  "openai:gpt-5-mini",
  "gemini:gemini-2.5-flash",
]
timeout = 60
keys_file = "~/.config/flashcards/llm-keys.env"
```

`models` populates a model picker on the Review tab so a different
provider can be chosen per proposal (e.g. Gemini for math cards). API
keys never appear in config or any repo: at call time the
`ANTHROPIC_API_KEY` / `OPENAI_API_KEY` / `GEMINI_API_KEY` environment
variables win, with `keys_file` (env-style, chmod 600, editable from the
Config tab's "LLM API keys" card, created with a template on first save)
filling anything unset. `flashcards llm-ping` and the UI's Test
connection button verify a key end to end.

**Failure handling** — one typed error (`LLMError`) with a clear,
user-facing message surfaced in the Review tab like existing errors:

- Missing/invalid key (no env var, HTTP 401/403): fail immediately, no
  retry; the message names the env var to set.
- Transient (HTTP 429, 5xx, network error, timeout, malformed JSON in
  the reply): retry once, then fail.
- Proposals are read-only — a failed or half-finished LLM call never
  touches Markdown or Anki. Accept paths keep the stage-1 ordering
  (resolve note id → Markdown write → Anki write → flag) so there are
  no new partial-write states; the Anki delete in M4 happens strictly
  last, after the Markdown write succeeds.

**Prompting** — proposal prompts embed the card-quality contract from
the agent rules: self-contained, acronyms expanded alongside the
abbreviation, optional one-sentence `(Reminder: …)` prefix on the
question, one idea per card, plain text (Anki renders fields verbatim).

### Milestones (tests first; user-tests after each)

- **M1 — LLM provider layer.** `[llm]` config load/render/save;
  `llm.py` with `complete_json(system, user)` for all three providers
  via an injectable transport (mirrors the `AnkiClient` test pattern);
  error taxonomy + single-retry policy. A `flashcards llm-ping
  [--model provider:model]` subcommand sends a trivial prompt so each
  key/provider can be verified from the terminal.
- **M2 — Rewrite proposals.** `review.propose_rewrite(card, guidance,
  llm)` returns a proposed Q/A; `POST /api/review/propose` (kind
  `rewrite`); Review tab gains a guidance box, model picker, and
  "Propose rewrite" button that pre-fills the existing Q/A editor —
  the user edits and saves with the stage-1 Save rewrite.
- **M3 — Prereq drafts.** Kind `prereq` returns N new-card drafts
  (Q/A + Category/Deck); a drafts panel renders them editable; accept
  appends them as pending blocks to the source Markdown (new
  `writeback.append_cards`) and clears the original's flag; the normal
  sync imports them with its usual dedupe and taxonomy gating.
- **M4 — Split drafts + delete.** Same drafts panel for kind `split`;
  accept appends the replacement cards, removes the original Markdown
  block (new `writeback.delete_block`), then `deleteNotes` the original
  — the pipeline's first delete path, behind an explicit confirm step.

Order is by risk: M2 is stage-1 machinery plus a pre-fill; M3 is
append-only; M4 carries the delete.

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

- **D1** *(decided 2026-08-22)* Stage-2 LLM transport: plain-`urllib`
  REST calls to Anthropic / OpenAI / Gemini (no SDK dependency), model
  chosen per call from `[llm].models`, keys from env vars. See item 1.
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
