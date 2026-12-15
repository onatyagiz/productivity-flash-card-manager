# productivity-flash-cards

A CLI (Command-Line Interface) and local web control panel for one person who learns through Anki. Coding agents (Claude Code, Cursor, Gemini) append Q/A flashcards to a Markdown file as questions come up during work; this tool validates them against a shared taxonomy of categories and decks, imports only the not-yet-imported ones into Anki through AnkiConnect (CSV as a fallback), writes the import date back, and offers maintenance: deck migration, metadata repair, and an LLM-assisted review of cards flagged in Anki. It exists so that concepts met while working turn into spaced-repetition cards without manual card entry.

This file covers the build only. It routes to the role documents and does not repeat them.

## Roles and their documents

Each role has one document. It briefs whoever does that role's work, a person or an agent; a task's Role column says which one. Read the one the task needs, not the whole set. Where two documents disagree, the one that owns the topic wins.

| Role | Document | Holds |
|---|---|---|
| Product | `docs/product.md` | What the product is and why, scope, states and transitions, every failure case and its copy |
| Design | `docs/design.md` | Visual language, the screen inventory and each screen's status |
| Frontend | `docs/frontend.md` | Navigation, flows, where each case surfaces, the client stack |
| Backend | `docs/backend.md` | Data model, invariants, auth and deletion, environments and keys |
| Release | `docs/release.md` | Accounts, builds, distribution, store rules, monitoring, operations |
| Testing | `docs/qa.md` | How work is checked, sample data, the cases as a checklist, the gates |

<!-- template:agents -->
Three agents do the work, and they are not the roles above. A role is a document; an agent is who reads it. The main session is the orchestrator: it talks with the person, launches the agents one at a time, edits status in the task tables under `docs/features/` and regenerates the index. It writes nothing else. After the implementer returns, the diff must touch nothing under `docs/`; anything there is reverted before the evaluator runs.

- **Planner.** The spec-writer, `planner`. Turns vague input into something a test can prove, and its output is always a file, so a person can review it and every later step reads it fresh. In scoping it writes the role documents, the Stages table and the feature files under `docs/features/`, one per feature in the shape the `features` skill gives: why, the acceptance criteria, the task table, the dependencies and a proposed gate. It proposes the graph; the index computes the order, the waves and what is ready, and nothing else decides that. In development it takes one row and writes its plan into the Plans section of its feature file: the approach in a few lines, the test that will prove the Done when line, the files it expects to touch. It writes documents and plans, never source or tests.
- **Implementer.** The one writer of source and tests, `implementer`. Takes one row and its plan, reads the document the Role column names, works it red, green, refactor. Nothing else edits source or tests while it runs, and it edits nothing under `docs/`, which a hook of its own refuses.
- **Evaluator.** Read-only, on a different model, `evaluator`, launched with a clean context: the row, its feature file with the acceptance criteria and the plan, the test and the diff, and nothing else. It reasons backward from the diff and never sees the implementer's reasoning. In scoping it checks a document or the task table against the gate in Phases. In development it reports whether the Done when line holds. A row is done only on its report.

Deterministic checks sit outside all three: the test command, lint and the pre-commit hook decide pass or fail, not an agent. One row, one writer, at a time; parallel work only on rows that share no files, each in its own git worktree. A further agent is added only when a failure mode justifies it, and then read-only: it contributes findings, not actions, like the built-in Explore agent.
<!-- /template:agents -->

## Where we are

`docs/tasks.md` is where we are: the phase, the stages, every feature with its derived status, the open decisions. The tasks themselves live in the feature files under `docs/features/` that it indexes. It is loaded with this file, by the line below.

@docs/tasks.md

<!-- template:phases -->
## Phases

Two, in order. The current one is named in `docs/tasks.md`, Where we are, and only the person moves it.

**Scoping.** The scope and how the software works are still being settled, in conversation. The output is the role documents filled in, `docs/product.md` first, and a first stage whose every task has a Done when line a test can prove. The planner drafts, the person decides, the evaluator checks a draft against the gate below. Nothing under source is written and the implementer is not launched. A decision made in conversation is written into the document that owns it in the same session, or it is lost.

Scoping closes when the evaluator reports that all of this holds: `docs/product.md` has its states, transitions and cases, each case with an ID and its copy; Stack in this file is closed, with no OPEN in it, and its three command lines are set in backticks; `.claude/settings.json` allows the test and run commands; the Stages table in `docs/tasks.md` has its rows; every feature of stage 1 has its file under `docs/features/` with acceptance criteria and a task table whose rows have Done when lines a test can prove and Specs that resolve to sections that exist, and the index is current; the dependency graph in `docs/graph.md` has been looked at, with no cycle, no feature depending on a later stage, and a human gate on every hub that deserves one; no OPEN decision blocks stage 1; nothing is left under `docs/converted/`, which a conversion fills with the project's old files and the planner empties once the role documents hold what mattered. The person then sets the phase to development.

**Development.** Work goes row by row through the three agents. Scope discipline holds. A change to scope is a return to scoping for that topic: decided in conversation, written into the owning document, checked by the evaluator, before any row that depends on it starts.
<!-- /template:phases -->

<!-- template:markers -->
## Markers used in /docs

Defined once here. The role documents use them without redefining them.

- **[NOW]** Has lead time or blocks something else. Start regardless of build progress.
- **OPEN** No decision behind it. Do not assume or implement a default. Ask. In an overnight run, skip the task and log the question in Decisions open.
<!-- /template:markers -->

## Stack

Decided, not open. Do not propose alternatives to anything listed here.

- Python 3.11+, standard library only at runtime (urllib, http.server, tomllib, argparse); no runtime dependencies
- Packaging with setuptools via pyproject.toml, src/ layout, installed editable into .venv; entry point `flashcards`
- Tests with pytest (the only dev dependency); a fake AnkiConnect client in tests/conftest.py, no live Anki needed
- Anki integration through AnkiConnect's HTTP JSON API on 127.0.0.1:8765; CSV as the fallback
- Web UI: stdlib http.server serving static HTML, CSS and vanilla JavaScript from src/flashcards/webui/static/, no framework, no build step
- Design system kept in design/ (one app.css, HTML previews), mirrored to a Claude Design project; app.css ships verbatim
- LLM providers (Anthropic, OpenAI, Gemini) called over plain REST, no SDKs; keys from env vars or a chmod 600 env file outside git
- Configuration in TOML at ~/.config/flashcards/config.toml; taxonomy in taxonomy.toml on Google Drive, symlinked at ~/.claude/personal/taxonomy.toml
- macOS-specific helpers in shell and AppleScript (scripts/)

Rejected, with the reason, so it is not proposed again:

- tkinter settings UI: dropped for the stdlib web UI plus the Claude Design system, which gives a real design surface and no native-toolkit quirks
- Provider SDKs for the LLM calls: rejected in favour of plain REST over urllib to keep the tool at zero runtime dependencies

Environments: One environment: the local Mac. The tool runs from .venv against the live Anki and the live notes file; there is no separate dev or production. Tests use a fake AnkiConnect client and temporary files.

Secrets live in `~/.config/flashcards/llm-keys.env (chmod 600, outside every git repo); environment variables ANTHROPIC_API_KEY, OPENAI_API_KEY, GEMINI_API_KEY take precedence. Never config.toml, the project repo, or ~/.claude/personal.` and are never committed. `.env.example` lists the variable names only.

Run the app: `.venv/bin/flashcards ui`
Run the tests: `.venv/bin/python -m pytest`
Run one test: `.venv/bin/python -m pytest <path>`

These three lines are the commands' one home. The pre-commit hook reads the test command from here; while a line says OPEN, there is no command yet.

## Scope discipline

Build only this:

- Parse Q/A blocks from a Markdown file and validate them against taxonomy.toml (open categories, gated decks with a proposed-deck holding area)
- Import pending cards into Anki via AnkiConnect, skipping duplicates, writing the Imported: date back; CSV export plus mark-imported as the offline fallback
- Repair old cards' missing metadata lines (reformat), move cards between decks with scheduling preserved (migrate), rename categories (one-off script)
- Local web control panel (stdlib HTTP server): run sync, edit config, manage decks and categories, browse the log, review Anki-flagged cards with LLM-proposed rewrites, prerequisite cards, and splits (Anthropic, OpenAI, Gemini)
- Review flagged cards in a Claude Code session the person starts, with /flashcard-review-flagged or by asking for it in their own words, never on Claude's initiative: deck by deck, the person choosing which deck first, newest cards first; one card at a time, an OK before each write, every read and write of a flagged card through the flashcards review subcommands; a changed card replaced by new cards and the original deleted from Anki, or deleted outright with nothing in its place; a learning session that teaches the card's concept and never changes the flagged card, while concept questions asked in it add cards as in any session; any Anki flag means only "review this card"
- Git integration for the personal notes repo: pull before sync, commit and push after writes
- macOS helpers: start Anki and wait for AnkiConnect, Desktop app that opens the UI
- Open work the product covers (feature files under docs/features/): chat capture from claude.ai (F-004, plan item 1), a second cloud source file on Google Drive (F-002, plan item 4), cards from Gemini, Perplexity, Comet and the paste inbox (F-003 and F-006, plan item 5)

Not built, deliberately:

- Subdeck hierarchy and per-card priority tiers (plan items 2 and 3), parked until card volume makes them worth it
- Any note type beyond Anki Basic; media on cards
- Reading FSRS (Free Spaced Repetition Scheduler) per-card state, which AnkiConnect does not expose
- Multi-user or hosted deployment; it is a single-user local tool

If a task seems to need one of these, stop and flag it rather than building it. A scope change is a decision, and decisions are made in conversation, not in a branch.

<!-- template:conventions -->
## Working conventions

Every agent follows these. They are not repeated in the agent files.

**Working**
- Plan mode first for any new feature. One change at a time.
- Tests first, in the Red, green, refactor cycle below. No production code without a failing test that demanded it.
- Status lives in the task tables under `docs/features/` and nowhere else; `docs/tasks.md` shows it. A change of status is edited into it in the same commit as the work, and the index regenerated.
- Facts have one home. Cite another document by name and ID, do not restate it. Role documents carry no open lists or next steps; an OPEN marker sits inline where its topic is.
- A task is done when the evaluator reports that its Done when line holds. The implementer does not mark its own task done; the orchestrator does, on that report.
- Anything outside Scope discipline is flagged, not built.
- Unattended work runs through the `overnight` runner on a machine, or the `overnight` skill in a session the person has stepped away from, local or cloud. Outside those, OPEN means ask.

**Red, green, refactor**
- Red: write one test for the next piece of the Done when line and run it with the one-test command in Stack. Watch it fail, and for the reason expected. A test that passes at once proves nothing; fix the test before touching production code.
- Green: write the least production code that makes it pass. Nothing the failing test did not demand.
- Refactor: with everything green, clean up. A refactor changes no behaviour and no test. If a test has to change, that is a new red.
- Repeat until the Done when line holds, then run the whole suite.
- A bug fix starts with a test that reproduces the bug. A test is never weakened, deleted or skipped to reach green. A test that cannot pass stays failing, with the reason, and the task stays in progress.
- The PR (Pull Request) names the test that proves each Done when line.

**Git**
- Never commit on main. One branch per task, named after its ID, for example `s2-b1-collect-action`.
- Never force-push, amend a pushed commit, or rewrite shared history. Never skip hooks.
- Stage named files after reading `git status` and the diff. Never `git add -A` or `git add .`.
- Secrets never enter the repo.
- One change per commit. Plain-sentence messages that read as a log and say why, not what the diff already shows. Commit at green, when a Done when holds or at a green step that stands on its own, never at red. The pre-commit hook runs the suite and refuses a red commit; it is never bypassed.

**PRs**
- One PR per task, or per stage for small tasks. The body lists the task IDs, what changed, and how it was tested.
- Tests, lint and type check pass before the PR opens. Merge commits, not squash, so the per-task history survives. Delete the branch after merge. Pull main before the next branch.
- PRs and issues go through `gh`.
- Tasks live in the feature files under `docs/features/`. GitHub issues are for things that arrive from outside the repo; a task with an issue cites its number in the Spec column.

**This file**
- Decisions are written as decisions. It never describes code structure an agent can read for itself. Update it when a real decision changes, and the matching document in `/docs` when the change is about scope or workflow rather than code.
<!-- /template:conventions -->
