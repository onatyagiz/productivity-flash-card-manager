# Tasks

<!-- template:tasks-header -->
Where we are and what is next. Features live one file each under `docs/features/`, in the shape the `features` skill gives: why, the acceptance criteria, the task table, the plans. Status lives in those task tables and nowhere else, and is edited in the same commit as the work. The Features block below is generated from them by `python3 .claude/skills/features/index.py`; the pre-commit hook refuses a commit while it is stale or a feature file is malformed. Never edit the block by hand. A finished task stays in its table with status done, so the Depends on column still resolves. A closed decision leaves Decisions open; its reasoning is in the role document named.

**Task status values:** not started, in progress, blocked, done. A feature's status is derived from its tasks and its gate: no tasks yet, not started, in progress, blocked, awaiting human, done. A decision is open until it closes.

**Role** names the document that briefs the task. **Done when** is a statement a test can prove, and that test is the first thing written when the task starts. **Test** names that test once it exists; the PR names it too. **Spec** says where in the role document the task is specified.
<!-- /template:tasks-header -->

## Where we are

**Phase:** scoping. The phases and the gate between them are in `CLAUDE.md`, Phases.

Converted on 2026-12-06 from an existing codebase at 19b67df. The six role documents are drafted from the code and await the person's review. Four stages are proposed, with one feature each. Stage 1, the baseline (F-001), is blocked by no decision. Stage 2 (F-002) waits on D9 and D17. Stage 3 (F-003) waits on D10 and D11, which manual checks T10 to T12 feed. Stage 4 (F-004) waits on D4, D5 and D6, which T1 to T7 feed. Seven corrections are proposed below, for the person to keep or strike.

## Stages

Each stage delivers something a person can see hold. A feature names its stage in its frontmatter.

| Stage | Delivers |
|---|---|
| 1 | Baseline: the converted codebase holds under the template. The test command passes on main, the features index is current, and the pre-commit hook runs on every commit. |
| 2 | A second source file: one sync imports the pending cards of the local notes file and of the Drive file Claude web appends to, each card's date written back into its own file (plan item 4). |
| 3 | Cards from other assistants: cards pasted from any chat are validated and appended as pending, from the web UI or the CLI, and Gemini, Perplexity and Comet deliver cards with the shared prompt (plan item 5). |
| 4 | Chat capture from claude.ai: cards harvested from past chats, mobile included, land in an inbox that `flashcards inbox-merge` merges into the notes file for the next sync (plan item 1). |

## Features

<!-- generated:index -->
| Stage | Feature | Gate | Tasks | Status |
|---|---|---|---|---|
| 1 | F-001 Baseline under the template | auto | 0/1 done | not started |
| 2 | F-002 Second source file on Google Drive | human_test | 0/7 done | not started |
| 3 | F-003 Cards from other assistants | human_test | 0/6 done | not started |
| 4 | F-004 Chat capture from claude.ai | human_test | 0/4 done | not started |

Ready to start: F-001 Baseline under the template.

Waves, by dependency: 1: F-001; 2: F-002, F-003, F-004.

Longest chain: F-001, F-002 (2 features).

Hubs: F-001 (3 dependants, gated auto; consider human_approve).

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
| D12 | A malformed `[decks.proposed]` entry (`docs/product.md`, X9): whether `check` and `sync` emit the warning the 2026-08-07 taxonomy design called for, whose text is built but never shown, or the entry stays silently ignored. | Product | none | open |
| D13 | Rejecting a proposed deck (`docs/product.md`, X13): whether its cards stay held, as the confirm copy says, or become unknown-deck cards, as the code does. | Product | none | open |
| D14 | The web preview of a move (`docs/product.md`, M7) says "details in Logs" but writes no log lines: log the details, or change the copy. | Product | none | open |
| D15 | Screens shipped ahead of a design (`docs/design.md`, Screen inventory: 2 in part, 3 and 4): the shipped screen becomes the reference and its previews are drawn from it, or the screens are designed afresh first. | Design | none | open |
| D16 | Whether an agent may run a command that writes the live Anki collection or the live notes file, for example to see a change working, or only the person does (`docs/backend.md`, Environments). While it is open, every live write is the person's. | Backend | none | open |
| D17 | With several source files (plan item 4), which file a command that works on one file reads and writes: migrate, the Review tab's writes, reformat, export-csv and mark-imported today, and the appends of F-003 and F-004 later. The plan gives migrate and the Review tab a source picker. A picker means a migrate leaves the other file's `Deck:` lines unrewritten while their Anki cards move, and the Review tab shows that file's blocks as Anki-only. | Product | F-002-B4 | open |


## Corrections to apply

Live items only. Applied ones are struck from this list, not kept.

| ID | Correction | Role | Status |
|---|---|---|---|
| C1 | Reset to defaults on the Config tab empties the Keys file field instead of filling the default `~/.config/flashcards/llm-keys.env`, so a Save after it writes `keys_file = ""`. `docs/product.md`, C6, says Reset fills the form with the built-in defaults. | Frontend | proposed |
| C2 | Save rewrite on an Anki-only card does not refuse an empty question or answer. The empty-field check sits in the Markdown write, which an orphan skips, so the empty field is sent to Anki. `docs/product.md`, R4, says both fields must be non-empty. | Backend | proposed |
| C3 | In the web page, a failed Remove of an approved deck, and a failed Add from the suggestion box, show nothing, because neither call is caught. Every server error belongs in a banner (`docs/frontend.md`, Surfacing patterns). `docs/product.md`, X12, has no failure copy yet; X11's is `Could not add deck`. The copy for a failed remove is written into X12 before the fix. | Frontend | proposed |
| C4 | Inside a web run (Check, Sync, Sync (dry-run), Reformat), git errors (G4 to G6) and taxonomy errors (X8) show as `Unexpected error: <e>` and exit 1. Their cases give their own copy and exit 2, which the CLI already does. `docs/product.md`, U3, and `docs/frontend.md`, Failure case surfacing, describe the present behaviour and change with the fix. | Backend | proposed |
| C5 | `README.md` says the suite has 221 tests; it has 470 (`docs/qa.md`, How work is checked). | Testing | proposed |
| C6 | `.env.example` lists no variable. It holds two comment lines, the first a sentence pasted from the Secrets line of `CLAUDE.md`, and no `ANTHROPIC_API_KEY=`, `OPENAI_API_KEY=` or `GEMINI_API_KEY=` line. `CLAUDE.md`, Stack, and `docs/backend.md`, Keys and secrets, say it lists the three names. | Backend | proposed |
| C7 | `design/styles/app.css` lacks the Review section (`.review-list`, `.review-item*`, `.draft-list`, `.draft-item`, `textarea.input`) that the shipped `src/flashcards/webui/static/app.css` has, though `CLAUDE.md`, Stack, says app.css ships verbatim from `design/`. Apply it before any row that changes `design/styles/app.css` (F-002-D1, F-003-D1), or copying the design file over the shipped one would drop the Review styles. Related to D15. | Design | proposed |

