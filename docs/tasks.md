# Tasks

<!-- template:tasks-header -->
Where we are and what is next. Features live one file each under `docs/features/`, in the shape the `features` skill gives: why, the acceptance criteria, the task table, the plans. Status lives in those task tables and nowhere else, and is edited in the same commit as the work. The Features block below is generated from them by `python3 .claude/skills/features/index.py`; the pre-commit hook refuses a commit while it is stale or a feature file is malformed. Never edit the block by hand. A finished task stays in its table with status done, so the Depends on column still resolves. A closed decision leaves Decisions open; its reasoning is in the role document named.

**Task status values:** not started, in progress, blocked, done. A feature's status is derived from its tasks and its gate: no tasks yet, not started, in progress, blocked, awaiting human, done. A decision is open until it closes.

**Role** names the document that briefs the task. **Done when** is a statement a test can prove, and that test is the first thing written when the task starts. **Test** names that test once it exists; the PR names it too. **Spec** says where in the role document the task is specified.
<!-- /template:tasks-header -->

## Where we are

**Phase:** development. The phases and the gate between them are in `CLAUDE.md`, Phases.

Scoping closed on 2026-12-14: the evaluator reported that the gate holds at 11b65bf, and the person set the phase to development. The project was converted on 2026-12-06 from an existing codebase at 19b67df; the six role documents are drafted from the code, and the old plans and specs are deleted, what still mattered in them moved into the role documents and the feature files. Decisions D12 to D17 closed on 2026-12-06, and the person accepted all fifteen corrections below the same day. D4 to D11 stay open: D10 and D11 block stage 3, D4 to D6 stage 4, D7 and D8 nothing, and D9 one stage 2 row (F-002-R1). D18, raised by the answer to D17, blocks F-002-B5 in stage 2 and F-004-B1 in stage 4. Decided 2026-12-14: flags carry no class anywhere, and flagged cards are reviewed in a Claude Code session the person starts with `/flashcard-review-flagged`, through new `flashcards review` commands (F-008, `docs/product.md`, Review of flagged cards and V1 to V10). F-008 joins stage 1 as the current development item, after F-001. D19 and D20, raised by it, closed the same day: CLI writes and the web server share no lock, and the Review tab follows the session's replace rule (`docs/backend.md`, The invariants, 9; `docs/product.md`, R4, R9). That rewrites the code paths of C2 and C11, so both moved from F-005 into F-008 (F-008-B6, F-008-B7), and F-005 no longer depends on F-008. Stage 1 is F-001, F-008 and F-005, and no open decision blocks it. Next: F-001, then F-008, the current development item; F-005 becomes ready alongside it once F-001 is done. Decided 2026-12-15, a scope change to F-008 in the Claude Code session only: Delete and a learning session join the choices per card, and the session asks which deck to review first and takes its cards newest first (`docs/product.md`, V1 to V3, V11, V12); the rows F-008-B9, F-008-B10 and F-008-F4 carry it, and F-008 is back in progress.

## Stages

Each stage delivers something a person can see hold. A feature names its stage in its frontmatter.

| Stage | Delivers |
|---|---|
| 1 | Baseline, review in a Claude Code session, and corrections: the converted codebase holds under the template, flagged cards are reviewed one at a time in a session the person starts, and the code agrees with its documents. The test command passes on main, the features index is current, the pre-commit hook runs on every commit (F-001); flags carry no class, and `/flashcard-review-flagged` takes the flagged cards one at a time through `flashcards review`, replacing, adding prerequisites, clearing or skipping each after the person's OK (F-008); and thirteen of the fifteen accepted corrections are applied (F-005); C2 and C11 are applied in F-008, under the replace rule. |
| 2 | A second source file and the paste inbox: one sync imports the pending cards of the local notes file and of the Drive file Claude web appends to, each card's date written back into its own file (F-002, plan item 4); card blocks pasted from any chat are validated and appended as pending, from the web UI or the CLI (F-006). |
| 3 | Cards from other assistants: Gemini, Perplexity and Comet deliver cards with the shared prompt, each card traceable to its assistant (F-003, plan item 5). |
| 4 | Chat capture from claude.ai: cards harvested from past chats, mobile included, land in an inbox that `flashcards inbox-merge` merges into the notes file for the next sync (F-004, plan item 1). |
| 5 | Design reference: the previews in `design/` draw the shipped Config, Decks and Review screens, and the person has compared them with the running page (F-007). |

## Features

<!-- generated:index -->
| Stage | Feature | Gate | Tasks | Status |
|---|---|---|---|---|
| 1 | F-001 Baseline under the template | auto | 3/3 done | done |
| 1 | F-005 Corrections | auto | 0/13 done | not started |
| 1 | F-008 Review flagged cards in a Claude Code session | human_test | 14/14 done | awaiting human |
| 2 | F-002 Second source file on Google Drive | human_test | 0/8 done | not started |
| 2 | F-006 Paste inbox | human_test | 0/4 done | not started |
| 3 | F-003 Cards from other assistants | human_test | 0/2 done | not started |
| 4 | F-004 Chat capture from claude.ai | human_test | 0/4 done | not started |
| 5 | F-007 Design review of shipped screens | human_test | 0/2 done | not started |

Ready to start: F-005 Corrections.

Waves, by dependency: 1: F-001; 2: F-005, F-008; 3: F-006, F-007; 4: F-002, F-003, F-004.

Longest chain: F-001, F-005, F-006, F-002 (4 features).

Hubs: F-001 (7 dependants, gated auto; consider human_approve), F-005 (3 dependants, gated auto; consider human_approve), F-006 (3 dependants), F-008 (2 dependants).

Graph: `docs/graph.md`.
<!-- /generated:index -->

## Decisions open

No decision behind these. Do not assume a default.

| ID | Decision | Role | Blocks | Status |
|---|---|---|---|---|
| D4 | Chat-capture transport: Drive inbox (A) vs git-repo inbox (B). Decide after T1 to T7. | Product | F-004-B3, F-004-R1 | open |
| D5 | Harvest cadence and trigger: manual weekly session vs scheduled task. Scheduled is doubtful today (approval taps; the T5 and T6 bugs). | Product | F-004-R1 | open |
| D6 | Inbox-merge dedupe rule: exact-question match vs fuzzier. Decide at item-1 design time. | Product | F-004-B2 | open |
| D7 | Whether Category / Deck / Added / Imported becomes the enforced canonical field order, or order stays free (the parser is order-tolerant; today the drift is purely cosmetic). | Product | none | open |
| D8 | When to flip the collection from SM-2 to FSRS: a manual, collection-level toggle, not reachable through the API; a prerequisite for plan item 3, which is out of scope. | Product | none | open |
| D9 | Shape of the Drive-side source: keep the current file (103 cards, mostly already imported, growing) or start a fresh `new-concepts-web.md` holding only cards written by Claude web. A small file keeps the connector's whole-file rewrite cheap and makes T9's diff check trivial. Decide after T9. | Product | F-002-R1 | open |
| D10 | Provenance for multi-assistant cards: one file per assistant (no format change, several `source_files` entries) or a `Source:` metadata line in the card (format change, parser and reformat work). Leaning per-assistant files; decide with D9. | Product | F-003-B3, F-003-R1 | open |
| D11 | Whether each assistant gets standing instructions (Gemini Gems, Perplexity Spaces, Comet's memory) pointing at the shared prompt file, or the prompt is pasted per session. Standing instructions are preferred once T10 to T12 show the file is readable from each app. | Product | F-003-R1 | open |
| D18 | With several source files, which file receives an append that has no original block: the paste inbox (F-006), `inbox-merge` (F-004), and Save rewrite and Accept on the drafts of an Anki-only card (R4, R9, R10), and `flashcards review replace` on an Anki-only card (V5, V6). D17 settled that every command runs over all the files at once, so each of these reads every file for its duplicate check, and a write to an existing block goes to the file that holds it; it did not settle where a new block goes. (`docs/product.md`, Scope: build only this.) | Product | F-002-B5, F-004-B1 | open |

## Corrections to apply

Live items only. Applied ones are struck from this list, not kept. Every correction below was accepted by the person on 2026-12-06; the Task column names the row that applies it, in F-005 (`docs/features/F-005-corrections.md`), or in F-008 for C2 and C11, moved there on 2026-12-14.

| ID | Correction | Role | Task | Status |
|---|---|---|---|---|
| C1 | Reset to defaults on the Config tab empties the Keys file field instead of filling the default `~/.config/flashcards/llm-keys.env`, so a Save after it writes `keys_file = ""`. `docs/product.md`, C6, says Reset fills the form with the built-in defaults. | Frontend | F-005-F1 | accepted |
| C2 | Save rewrite on an Anki-only card does not refuse an empty question or answer. The empty-field check sits in the Markdown write, which an orphan skips, so the empty field is sent to Anki. `docs/product.md`, R4, says both fields must be non-empty. Moved 2026-12-14: under D20, Save rewrite takes the R10 path, whose draft check refuses an empty field before anything is written (R4). | Backend | F-008-B6 | accepted |
| C3 | In the web page, a failed Remove of an approved deck, and a failed Add from the suggestion box, show nothing, because neither call is caught. Every server error belongs in a banner (`docs/frontend.md`, Surfacing patterns). The failure copy is `Could not remove deck` (`docs/product.md`, X12, written 2026-12-06) and `Could not add deck` (X11). | Frontend | F-005-F2 | accepted |
| C4 | Inside a web run (Check, Sync, Sync (dry-run), Reformat), git errors (G4 to G6) and taxonomy errors (X8) show as `Unexpected error: <e>` and exit 1. Their cases give their own copy and exit 2, which the CLI already does. `docs/product.md`, U3, and `docs/frontend.md`, Failure case surfacing, state the intended behaviour (rewritten 2026-12-07). | Backend | F-005-B2 | accepted |
| C5 | `README.md` says the suite has 221 tests; it has 470 (`docs/qa.md`, How work is checked). | Testing | F-005-T1 | accepted |
| C6 | `.env.example` lists no variable. It holds two comment lines, the first a sentence pasted from the Secrets line of `CLAUDE.md`, and no `ANTHROPIC_API_KEY=`, `OPENAI_API_KEY=` or `GEMINI_API_KEY=` line. `CLAUDE.md`, Stack, and `docs/backend.md`, Keys and secrets, say it lists the three names. | Backend | F-005-B3 | accepted |
| C7 | `design/styles/app.css` lacks the Review section (`.review-list`, `.review-item*`, `.draft-list`, `.draft-item`, `textarea.input`) that the shipped `src/flashcards/webui/static/app.css` has, though `CLAUDE.md`, Stack, says app.css ships verbatim from `design/`. Apply it before any row that changes `design/styles/app.css` (F-002-D1, F-006-D1, F-007-D2 depend on it), or copying the design file over the shipped one would drop the Review styles. Related to `docs/design.md`, Screen inventory. | Design | F-005-D1 | accepted |
| C8 | `check` and `sync` disagree on a card with a stray line after its last field: `check` fails it, while `sync` and `export-csv` import it, because a parse issue past the card's last recognised line is not attributed to the card. `sync` must skip such a card as `check` fails it. `docs/product.md`, P2, states the intended behaviour. | Backend | F-005-B4 | accepted |
| C9 | `mark-imported` without `--from-csv` marks every pending card, invalid and held ones included, so a broken or held card is dated as if it were in Anki. It must mark only the cards that would actually sync; invalid and held cards stay pending. `docs/product.md`, E4. | Backend | F-005-B5 | accepted |
| C10 | Deck and category edits from the web UI do not pull the personal repo first, while the CLI's `decks add` and `decks remove` do. They must pull first, like the CLI. `docs/product.md`, G3. | Backend | F-005-B6 | accepted |
| C11 | Accept prereqs is not safe twice: a second Accept for the same card appends the drafts again. A second Accept must be refused or a no-op, and the drafts panel clears after a successful Accept. Raised as Frontend; the page already clears and hides the drafts panel on success (`acceptReviewDrafts` in `app.js`), so what remains is a server refusal, a Backend row. Moved 2026-12-14: under D20, Accept prereqs takes the R10 path, so the first Accept deletes the note and a second finds none and is refused by R5 before anything is written. `docs/product.md`, R9. | Backend | F-008-B7 | accepted |
| C12 | The reject-deck confirm says the cards stay held, but rejecting makes them unknown-deck cards. The confirm must say so: skipped under `"error"`, imported into a new Anki deck under `"warn"`. `docs/product.md`, X13, holds the new copy. | Frontend | F-005-F3 | accepted |
| C13 | The web preview of a move ends "— details in Logs", but the preview writes no log lines. The sentence is dropped. `docs/product.md`, M7, holds the new copy. | Frontend | F-005-F4 | accepted |
| C14 | The malformed proposed-deck warning is built (`src/flashcards/taxonomy.py`) but no command shows it. `check` and `sync` must print it. `docs/product.md`, X9. | Backend | F-005-B8 | accepted |
| C15 | Files outside `docs/` cite documents deleted from `docs/` on 2026-12-06: `README.md` cites the old personal repo setup note (its content is `docs/release.md`, F6); `design/README.md` cites the old settings UI plan; and the docstrings of `src/flashcards/deck_migration.py` and `src/flashcards/taxonomy.py` cite the old specs. `.claude/template-answers.json` cites the old plan too; that is the person's to edit, not a task row's. | Release | F-005-R1 | accepted |
