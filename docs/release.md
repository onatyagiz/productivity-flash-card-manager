# Release and operations

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## How to read this

Facts about accounts and outside services carry the date they were checked. Recheck any older than three months before acting on them. There is no store and no second user, so most of what this template expects of a shipped app does not apply; each such section says so in one line.

## App identity

- **Name.** productivity-flash-cards. The Python package and the command are both `flashcards`, version 0.1.0 (`pyproject.toml`).
- **Code repository.** `github.com/onatyagiz/productivity-flash-card-manager`.
- **Desktop app.** `~/Desktop/Flashcards UI.app`, an AppleScript applet compiled from `scripts/open-ui.applescript`. No bundle identifier is registered anywhere; nothing is signed.
- **Design project.** Claude Design, **Flashcards Control Panel** (`docs/design.md`, Reading the designs).
- **Addresses the tool depends on.** AnkiConnect at `http://127.0.0.1:8765`; `https://api.anthropic.com/v1/messages`; `https://api.openai.com/v1/chat/completions`; `https://generativelanguage.googleapis.com/v1beta/models/<model>:generateContent`; the personal repo's GitHub remote.
- **Machine-specific paths.** `scripts/open-ui.sh` and `scripts/open-ui.applescript` hold the repository's absolute path on this Mac; moving the repository means editing both and rebuilding the app (F5).

## Accounts

Checked 2026-12-06.

| Account | Used for | Status |
|---|---|---|
| GitHub, `onatyagiz` | The code repository; the private personal notes repository `onatyagiz/productivity-personal-notes` | Both exist; the personal repo is the `origin` remote of `~/.claude/personal` |
| Google | Google Drive, through Drive for Desktop: the taxonomy file and its version history, and the second source file (F-002) | In use |
| Anthropic, OpenAI, Google AI Studio (Gemini) | LLM proposals on the Review tab, billed per call | Which keys are set is shown on the Config tab (`docs/product.md`, L8), not recorded here |
| Anki desktop, with the AnkiConnect add-on (code 2055492159 on ankiweb.net) | Import, migrate, review | Installed |
| claude.ai | The Claude Design project; Claude web writes cards (F-002, F-004) | In use |

## Builds and distribution

There is no build artefact. The tool runs from an editable install in the repository's `.venv` (F1), so a change on disk is live at the next command. There are no testers and no other users; distribution is the person's own Mac. The Desktop app is the one packaged thing, rebuilt by hand when its script changes (F5).

## Store rules that are build requirements

Not applicable: the tool is not distributed through any store.

## Privacy policy and terms

Not applicable: nothing is published and there is one user. What leaves the machine, and to whom, is in `docs/backend.md`, Auth, and account deletion.

## Monitoring

No crash reporting or telemetry, and none is to be set up: there is one user, at the machine. What is watched:

- **Exit codes** of every CLI command (`docs/product.md`, How to read the cases).
- **The log file**, `~/.local/state/flashcards/flashcards.log` by default, readable on the Logs tab or with `flashcards logs --skip` / `--error`.
- **The status banner** of each web UI run (`docs/product.md`, U1).
- **The personal repo's history**: every sync, migrate and review write leaves a commit whose message carries its summary (`docs/backend.md`, Write paths). A taxonomy edit runs the same commit, but git holds only the taxonomy's symlink, so the taxonomy's own history is Google Drive's version history (`docs/backend.md`, The data model).

## Operations

There is one environment, so "rehearse first" means: run the dry run where the command has one.

### F1. Install or reinstall
- **When:** a new machine, a fresh clone, or a broken `.venv`.
- **Steps:** `python3 -m venv .venv`; `.venv/bin/pip install -e ".[dev]"`; `.venv/bin/flashcards --help`. Python 3.11 or later. Copy `config.example.toml` to `~/.config/flashcards/config.toml` and edit it, or let `flashcards config init` or the first `flashcards ui` create the defaults. Run the test command (`CLAUDE.md`, Stack).
- **Trace:** `.venv/`, the config file.

### F2. Import new cards
- **When:** whenever agents have added cards; routinely.
- **Steps:** `scripts/start-anki.sh && .venv/bin/flashcards sync`, or Sync in the web UI, which starts Anki itself. On exit 1 or the `Synced with skips` banner, read the SKIP lines (Logs tab, SKIP filter), fix those cards, sync again. Promote or reject proposed decks on the Decks tab to release held cards.
- **Trace:** `Imported:` dates in the source file; a `flashcards sync: <summary>` commit in the personal repo; the log.

### F3. Import by CSV when AnkiConnect is unavailable
- **When:** Anki runs without the AnkiConnect add-on, or AnkiConnect cannot be reached.
- **Steps:** `flashcards export-csv -o pending.csv`. In Anki, File → Import the CSV: field 1 to Front, 2 to Back, 3 to Deck, 4 to Tags; the first row is a header; note type Basic. Then `flashcards mark-imported --from-csv pending.csv`.
- **Trace:** the CSV (CSV files are ignored by the code repository's git); `Imported:` dates. Neither command commits the personal repo; the next sync's commit carries the change.

### F4. First-time setup for an existing card file
- **When:** adopting a card file written before the current format.
- **Steps:** copy the file to `<file>.bak` (`*.bak` is ignored by the personal repo). `flashcards reformat --dry-run`, then `flashcards reformat`. Fill every blank `Deck:` line by hand. `flashcards check` until it reports 0 errors. `flashcards sync --dry-run`, then `flashcards sync`.
- **Trace:** the `.bak` copy; the reformatted file; a sync commit.

### F5. Rebuild the Desktop app
- **When:** the repository moves, or `scripts/open-ui.applescript` changes. A change to `scripts/open-ui.sh` alone needs no rebuild; the app only runs that script.
- **Steps:** make the paths in both scripts match this machine. Delete `~/Desktop/Flashcards UI.app`. Run `osacompile -o ~/Desktop/Flashcards\ UI.app <repo>/scripts/open-ui.applescript`. On first launch, if Gatekeeper refuses, right-click the app and choose Open once. Ctrl-C in its Terminal window stops the server.
- **Why the script looks odd:** a new Terminal window runs a login zsh whose update prompt can swallow the first typed character, so the applet prefixes `:;` and `exec`s bash without rc files. Keep that when editing it.
- **Trace:** the app on the Desktop.

### F6. Set up, or repair, the personal repo
- **When:** `~/.claude/personal` is not yet a repository; or a sync, migrate, taxonomy edit or review write stops with a merge or push message (`docs/product.md`, G4 to G6).
- **Steps, setup:** in `~/.claude/personal`, `git init`, write `*.bak` into `.gitignore`, add and commit everything, then add a private GitHub remote and push.
- **Steps, repair:** resolve the conflict or failed push in `~/.claude/personal` with git, commit, push, then run the operation again.
- **Trace:** the repository's history.

### F7. Set or rotate the LLM API keys
- **When:** first use of Propose on the Review tab, or a key is replaced or revoked.
- **Steps:** Config tab → LLM API keys: paste the key, Save keys, Test connection. Or edit the keys file by hand and keep it at mode 600; or export the environment variable, which wins over the file (`CLAUDE.md`, Stack). From a shell, `flashcards llm-ping --model <provider:model>` checks one end to end.
- **Trace:** the keys file, outside every repository. Never a commit.

## Lead times and costs

- **Lead time.** An LLM provider account and API key must exist before Propose works; the rest of the product runs without one. The AnkiConnect add-on must be installed in Anki before `sync`, `migrate` or the Review tab work; `export-csv` does not need it.
- **Costs.** Anki desktop, the AnkiConnect add-on, the private GitHub repository and the existing Google Drive cost nothing extra. LLM calls are billed per use by each provider; the per-call figures have not been checked.
