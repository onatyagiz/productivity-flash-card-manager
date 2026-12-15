# Product

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## What the product is

A CLI (Command-Line Interface) and local web control panel for one person who learns through Anki. Coding agents (Claude Code, Cursor, Gemini) append Q/A flashcards to a Markdown file as questions come up during work; this tool validates them against a shared taxonomy of categories and decks, imports only the not-yet-imported ones into Anki through AnkiConnect (CSV as a fallback), writes the import date back, and offers maintenance: deck migration, metadata repair, and an LLM-assisted review of cards flagged in Anki, on the web Review tab or in a Claude Code session. It exists so that concepts met while working turn into spaced-repetition cards without manual card entry.

## Scope: build only this

The loop, step by step. Each step names the case groups below that cover it.

1. **Capture.** An agent appends a card block to the source file (the format is in `docs/backend.md`, The data model). It picks Category from the taxonomy's open list, adding one if nothing fits, and Deck from the approved decks, proposing a new deck if none fits. The tool does not write this step; it reads what the agents wrote. (P)
2. **Validate.** `flashcards check`, and every run that reads cards, parses the file and validates each card against the taxonomy. (P, X, C)
3. **Gate.** A card on a proposed deck is held out of Anki until the person promotes the deck, from the Decks tab or `flashcards decks add`. Categories are not gated. (X)
4. **Import.** `flashcards sync` imports every importable pending card through AnkiConnect, skips duplicates, and writes the `Imported:` date back. When Anki cannot be reached, `export-csv` then `mark-imported` do the same by hand. (S, E)
5. **Study and flag.** The person reviews in Anki and flags a bad card with one keystroke. Anki does this; the tool does not.
6. **Repair.** Any flag means only "review this card"; its colour carries no class (decided 2026-12-14). The Review tab lists flagged cards and repairs them, by hand or from an LLM (Large Language Model) proposal. A Claude Code session the person starts with `/flashcard-review-flagged` goes through them one at a time instead (F-008). Both keep Markdown and Anki in step. (R, L, V)
7. **Maintain.** Move cards between decks with scheduling kept (migrate), add the metadata lines old cards lack (reformat), edit the taxonomy, read the log, rename categories once (script). (M, N, X, U)
8. **Version.** When the personal notes directory is a git repository, pull before reading and commit and push after writing. (G)

macOS helpers start Anki and wait for AnkiConnect, and a Desktop app opens the control panel (`docs/release.md`, Builds and distribution).

Five items are in scope and not yet built. The build sketches of the last four, carried over from the former development plan, are in the Why of their feature files under `docs/features/`, and the plan's item numbers are kept as names, because `CLAUDE.md`, Scope discipline, uses them.

- **Review flagged cards in a Claude Code session** (F-008). Decided 2026-12-14. The person starts it with `/flashcard-review-flagged`, or asks for it in their own words, in a Claude Code session, in VS Code or the Terminal, and goes through every flagged card one at a time, deciding what happens to each. A change to a card is applied as new cards, and the existing card is deleted from Anki, never edited in place. Decided 2026-12-15: the session also offers Delete, which removes a card with nothing in its place, and a learning session, in which Claude teaches the card's concept and changes nothing about the card; the web Review tab offers neither. Every read and write of a flagged card goes through the `flashcards review` commands. Cases V1 to V12.
- **Second source file on Google Drive** (plan item 4; F-002). `sync`, `check` and the web UI work over more than one source file, so one sync imports from the local file and from the Drive file that Claude web appends to. Every command that works on the source file runs over every configured source file at once, and none offers a picker: `check`, `sync`, `export-csv`, `mark-imported`, `reformat`, `migrate`, and the Review tab, whose writes go to the file that holds the card's block. Decided 2026-12-06: a picker would let a migrate move a deck's Anki cards while leaving the other file's `Deck:` lines unrewritten, and would show the other file's blocks as Anki-only on the Review tab. `--file` still narrows a run to the one path given (C1). OPEN: decision D9, whether the Drive side keeps the existing file or starts a fresh one holding only Claude web cards; manual check T9 (`docs/qa.md`, Manual checks) feeds it. OPEN: decision D18, which file receives an append that has no original block (the paste inbox, inbox-merge, the drafts of an Anki-only card) when there are several; each still reads every file for its duplicate check.
- **Paste inbox** (the first part of plan item 5; F-006). A web UI panel and `flashcards add --from-clipboard` / `--from-file` that validate pasted card blocks and append the valid ones as pending. No open decision.
- **Cards from Gemini, Perplexity and Perplexity Comet** (plan item 5; F-003). Each assistant writes cards with one shared prompt and delivers them by the path its manual check finds, the paste inbox at worst. OPEN: decisions D10 (provenance: one file per assistant, or a `Source:` field) and D11 (standing instructions per assistant, or a pasted prompt); checks T10 to T12 feed them.
- **Chat capture from claude.ai** (plan item 1; F-004). A periodic harvest of past chats into an inbox, merged locally into the source file by a `flashcards inbox-merge` step. OPEN: decisions D4 (transport: Drive inbox or git-repo inbox), D5 (cadence: manual weekly or scheduled) and D6 (inbox-merge dedupe rule); checks T1 to T7 feed them.

## Why it is shaped this way

- **The Markdown block is the record, and import state lives inside it.** A card is pending until its own `Imported:` line holds a date. No database and no state shared between files or writers, so any number of agents can append, a re-run is a no-op, and a second source file needs nothing new. Anki is downstream of the file, never the other way round.
- **Front is the join key.** Markdown and Anki are matched on the question text alone: Anki's duplicate check is the dedupe, and migrate and review find a card's Anki note by its Front. That is why a rewrite resolves the Anki note by the old Front before changing either side (R5), and why a Claude Code session never writes a flagged card in Anki or its block in the notes file itself, only through `flashcards review` (V1).
- **Categories are open, decks are gated.** A category is only an Anki tag, cheap and reversible, so agents add to the list freely. A deck is a structural Anki object the person manages, so a new deck is proposed and its cards are held, never sent to Anki, until the person promotes it.
- **One card's failure never blocks another, and destructive steps come last.** Invalid cards are skipped and logged while valid ones import; the exit code says whether anything was skipped. Bulk moves are dry runs unless applied. In the one delete path, the Markdown write happens first and the irreversible Anki delete strictly last (R4, R9, R10, V5, V6, V11).

## How to read the cases

Each case has an ID made of a group letter and a number, under a heading `### X1. Short name`. The groups:

| Letter | Group |
|---|---|
| P | Parsing and validation |
| X | Taxonomy: decks and categories (X, because T names the manual checks in `docs/qa.md`) |
| S | Sync and AnkiConnect |
| E | CSV export and mark-imported |
| N | Normalising old cards: reformat and the category cleanup |
| M | Moving cards between decks |
| R | Review of flagged cards on the web Review tab |
| V | Review of flagged cards in a Claude Code session, and the `flashcards review` commands (V, because R is the web Review tab) |
| L | LLM proposals and API keys |
| G | Git integration for the personal repo |
| C | Configuration and the source file |
| U | The web control panel: runs, banners, pickers, logs |

A case records **When** (the trigger), **Does** (what the system does, and what the person sees), and **Copy** (the strings, as emitted). Where a case surfaces in the web UI is owned by `docs/frontend.md`, Failure case surfacing.

Copy is used as written. A change to a string is made here first, then in code.

Placeholders in copy: `<q>` is the card's question with line breaks turned to spaces, cut to 59 characters plus `…` when longer than 60; `<path>`, `<url>`, `<deck>`, `<category>`, `<n>`, `<date>` are what they say; `<e>` is the underlying error text; `<summary>` is `parsed=<n> pending=<n> added=<n> failed=<n> skipped=<n> skipped_invalid=<n> held=<n>`. Quoted values use Python's quoting, so `'<q>'` is single-quoted unless the text holds a single quote.

Log lines go to stderr and to the log file as `<date> <time> <LEVEL> <message>`; the web UI's run output shows `<LEVEL> <message>`. CLI exit codes: 0 done; 1 a card was skipped or failed, or AnkiConnect could not be reached; 2 something the person must fix (a path, key, value, deck name or git state).

## States

**A card** is one Markdown block (`docs/backend.md`, The data model). Its state is derived on every run, never stored, except the `Imported:` date.

| State | Derived from | Shown as |
|---|---|---|
| Pending | `Imported:` line absent, or present and empty | Counted in `pending=<n>` |
| Pending, importable | Pending, no parse or validation error, deck approved (or unknown under `unknown_deck = "warn"`) | Imported by the next sync |
| Pending, held | Pending, no error, deck in `[decks.proposed]` | `HELD` log lines (X2); `<n> card(s) held` on its deck in the Decks tab |
| Pending, invalid | Pending with any P error, or an X4 or X6 error | `SKIP` log lines (S3); counted in `skipped_invalid=<n>` |
| Imported | `Imported:` holds any non-empty text, by convention a `YYYY-MM-DD` date | Ignored by sync, export and mark-imported |

Errors win over held: a card on a proposed deck that also has an error is invalid (X3).

**A card's Anki side**, seen by migrate and review through the Front join:

| State | Derived from | Shown as |
|---|---|---|
| In Anki | An Anki note whose Front equals the question | Queue label: `new`, `learning`, `review`, `suspended`, `buried`, or `other` |
| Anki-only | An Anki card with no Markdown block of the same question | `Anki-only` in the Review list (R1); counted by migrate (M7) |
| Markdown-only | An imported block with no Anki card in the deck being migrated | Counted by migrate (M7) |
| Flagged | Anki card flag 1 to 7. Decided 2026-12-14: any flag means only "review this card", and its colour carries no class | Listed on the Review tab (R1) and by `flashcards review list` (V2) |
| Deleted | The original of a rewrite, prerequisites or split accepted on the Review tab (R4, R9, R10), or of a replace or prerequisites in a session (V5, V6); or a card deleted in a session with nothing in its place (V11) | Gone from Markdown and from Anki |

**A deck** in the taxonomy is approved, proposed (with the date and the agent that proposed it), or unknown (named on a card, in neither list). **A category** is listed or unknown.

**A run job** in the web UI is `idle`, `running`, `ok`, `synced_with_skips` or `failed`; U1 gives the display rule.

## Transitions

| From | To | Trigger | Commits when |
|---|---|---|---|
| (none) | Pending | An agent appends a block; or R4, R9, R10, V5 and V6 append new cards | The file write. For R4, R9, R10, V5 and V6, one atomic write of the whole file that also removes the original block |
| Pending, importable | Imported | `sync` adds the note, or Anki reports it a duplicate (S6) | One atomic write of every such card's `Imported:` date, after the run's last `addNote`. A run that dies before that write leaves the cards pending; the next sync meets S6 and marks them (S12) |
| Pending | Imported | `mark-imported` (E3, E4) | One atomic write after the CSV is read |
| Pending, held | Pending, importable | The deck is promoted (X10) | The taxonomy file write |
| Pending, held | Pending, invalid or importable | The proposed deck is rejected (X13) | The taxonomy file write; the card's state changes at the next run |
| Pending, invalid | Pending, importable | The person fixes the block, or adds the deck or category to the taxonomy | The edit |
| Any, deck A | Same state, deck B | `migrate --apply` (M2) | Anki first: one `changeDeck` batch; then one atomic write of the `Deck:` lines |
| In Anki | Flagged | The person flags the card in Anki | Anki |
| Flagged | In Anki, unflagged | Clear flag (R6, V7) | The flag write |
| Flagged | Deleted, its new cards Pending | Save rewrite (R4), Accept prereqs (R9), Accept split (R10); Replace or Add prerequisites in a session (V5, V6) | Note resolved first; one atomic Markdown write that removes the block and appends the drafts; then `deleteNotes`, strictly last |
| Flagged | Deleted, nothing in its place | Delete in a session (V11) | Note resolved first; one atomic Markdown write that removes the block, none for an Anki-only card; then `deleteNotes`, strictly last |

## Cases

### Parsing and validation

### P1. Text outside card blocks
- **When:** lines before the first `**Q:**` line, such as the file's header.
- **Does:** ignored.
- **Copy:** none.

### P2. Stray line inside a card
- **When:** a line in a block that is not Q, A, a metadata field, an answer continuation, or blank.
- **Does:** the card is invalid wherever the line sits in its block, after its last field included: `check` reports it and exits 1, and sync and export skip the card (S3). A card `check` fails is never imported.
- **Copy:** check `line <n>: unrecognised line inside card: '<first 50 characters>'`; skip reason `unrecognised line inside card: '<first 50 characters>'`.

### P3. Empty question
- **When:** `**Q:**` with nothing after it.
- **Does:** invalid.
- **Copy:** `card has an empty question` and `missing question`.

### P4. Missing answer
- **When:** no `**A:**` line, or an empty one.
- **Does:** invalid.
- **Copy:** `card '<q>' has no answer` and `'<q>': missing answer`.

### P5. Missing Category
- **When:** no `Category:` line, or an empty one.
- **Does:** invalid.
- **Copy:** `'<q>': missing Category`.

### P6. Missing Deck
- **When:** no `Deck:` line, or an empty one, as `reformat` leaves it (N1).
- **Does:** invalid, even when the category names a real topic: Category is the tag, Deck must name the deck.
- **Copy:** `'<q>': missing Deck`.

### P7. Same question twice in the file
- **When:** two blocks whose questions match after trimming, ignoring case.
- **Does:** a warning, never blocking. Both import attempts run; the second meets S6 and is marked imported.
- **Copy:** `line <n>: duplicate question (first at line <m>): '<q>'`.

### P8. Multi-line answer
- **When:** non-blank lines after `**A:**` and before the first metadata line.
- **Does:** joined with single spaces into the Anki Back. A blank line ends the answer.
- **Copy:** none.

### P9. No `Imported:` line
- **When:** a block without the line.
- **Does:** the card is pending; on import the line is inserted at the end of its block.
- **Copy:** none.

### P10. Check
- **When:** `flashcards check`, or Check in the run bar.
- **Does:** parses and validates every card, imported ones included, lists held cards, writes nothing. Exit 1 when any error, else 0.
- **Copy:** each warning and error as its case, then INFO `parsed=<n> pending=<n> errors=<n> warnings=<n> held=<n>`.

### Taxonomy: decks and categories

### X1. Deck approved
- **When:** the card's Deck is in `[decks].approved`.
- **Does:** importable.
- **Copy:** none.

### X2. Deck proposed
- **When:** the card's Deck is in `[decks.proposed]`.
- **Does:** held: not sent to Anki, left pending, listed on every run. Never an error; the exit code is unaffected.
- **Copy:** WARNING `HELD <n> card(s) awaiting deck promotion during <command> (move the deck from [decks.proposed] to approved to release them):`, then per card `HELD line <n> | <q> | deck '<deck>' proposed by <agent> on <date>`. `<command>` is `sync`, `check`, `export-csv` or `mark-imported`. Decks tab: `<n> card(s) held` on the deck's row.

### X3. Errors win over held
- **When:** a card on a proposed deck also has a P error or an X6 error.
- **Does:** invalid, logged as SKIP, not HELD.
- **Copy:** the error's own copy.

### X4. Unknown deck, policy error
- **When:** the Deck is in neither list and `unknown_deck = "error"` (the default).
- **Does:** invalid.
- **Copy:** `'<q>': deck '<deck>' not an approved deck (approved: ['<deck>', '<deck>'])`.

### X5. Unknown deck, policy warn
- **When:** the Deck is in neither list and `unknown_deck = "warn"`.
- **Does:** imported anyway; the deck is created in Anki (S5); a warning per card.
- **Copy:** as X4, logged as a warning.

### X6. Unknown category, policy error
- **When:** the Category is not in `[categories].names` and `unknown_category = "error"` (the default).
- **Does:** invalid.
- **Copy:** `'<q>': category '<category>' not in the taxonomy (add it to [categories] in the taxonomy file)`.

### X7. Unknown category, policy warn
- **When:** as X6, with `unknown_category = "warn"`.
- **Does:** imported anyway, with a warning.
- **Copy:** `'<q>': category '<category>' not in the taxonomy`.

### X8. Taxonomy file missing or broken
- **When:** the configured `taxonomy_file` does not exist, is not valid TOML, or lacks a list.
- **Does:** the command stops before reading cards; exit 2. In the web UI the Decks data cannot load (U8).
- **Copy:** `Taxonomy file not found: <path> — create it with [categories] names and [decks] approved lists (see config docs).`; `Invalid TOML in <path>: <e>`; `<path>: [categories] must contain a 'names' list of strings`; `<path>: [decks] must contain a 'approved' list of strings`.

### X9. Malformed proposed entry
- **When:** an entry in `[decks.proposed]` lacks string `added` and `by` fields, or the section is not a table.
- **Does:** the entry is ignored, so its cards count as unknown-deck cards (X4, X5), and `check` and `sync` log the warning before they report on the cards. The exit code is unaffected. Decided 2026-12-06, as the 2026-08-07 taxonomy design set out: a malformed entry warns, is ignored, and the run goes on.
- **Copy:** WARNING `<path>: malformed [decks.proposed] entry '<deck>' (needs added and by strings); ignored`; WARNING `<path>: [decks.proposed] is not a table; ignored`.

### X10. Promote a proposed deck
- **When:** `flashcards decks add <name>` for a proposed name, or Promote on the Decks tab.
- **Does:** moves the name from proposed to approved; held cards import on the next sync.
- **Copy:** CLI `Promoted '<deck>'. Approved decks now: <deck>, <deck>`. UI `Deck promoted`, detail `<deck> — held cards sync on the next run`; failure `Could not promote deck`.

### X11. Add an approved deck
- **When:** `flashcards decks add <name>`, or Add on the Decks tab.
- **Does:** appends to approved, surrounding spaces trimmed. A name already approved is refused.
- **Copy:** CLI `Added '<deck>'. Approved decks now: <deck>, <deck>`. UI `Deck added`, detail `<deck>`; failure `Could not add deck`. Refusals `Deck '<deck>' is already an approved deck.` and `Deck name cannot be empty.`

### X12. Remove an approved deck
- **When:** `flashcards decks remove <name>`, or Remove on the Decks tab after a confirm.
- **Does:** removes it from approved. Cards still using it become X4 or X5 on the next run.
- **Copy:** confirm `Remove deck "<deck>" from the approved decks?`. CLI `Removed '<deck>'. Approved decks now: <deck>, <deck>` (or `(empty)`). UI `Deck removed`, detail `<deck>`; failure `Could not remove deck`. Refusal `Deck '<deck>' is not an approved deck.`

### X13. Reject a proposed deck
- **When:** Reject on the Decks tab after a confirm. There is no CLI command.
- **Does:** removes the entry from `[decks.proposed]`. Its cards are then unknown-deck cards: skipped under `"error"` (X4), imported into a newly created Anki deck under `"warn"` (X5). Rejecting does not hold them. Decided 2026-12-06: the behaviour stands, and the confirm copy says what it does.
- **Copy:** confirm `Reject proposed deck "<deck>"? Its cards become unknown-deck cards: skipped while unknown_deck is "error", imported into a new Anki deck while it is "warn".`. UI `Deck rejected`, detail `<deck>`; failure `Could not reject deck`. Refusal `Deck '<deck>' is not a proposed deck.`

### X14. Add or remove a category
- **When:** the Categories card on the Decks tab. There is no CLI command.
- **Does:** edits `[categories].names`. Cards using a removed category become X6 or X7.
- **Copy:** UI `Category added` / `Category removed`, detail the name; confirm `Remove category "<category>"?`; failures `Could not add category` / `Could not remove category`. Refusals `Category '<category>' is already in the taxonomy.`, `Category name cannot be empty.`, `'<category>' is not a category in the taxonomy.`

### X15. Suggest decks from the source
- **When:** `flashcards decks suggest`, or Suggest from source on the Decks tab.
- **Does:** lists decks used by pending cards that are neither approved nor proposed, most-used first, with a likely-typo hint when a name is at least 85% similar to an approved deck. Adds nothing by itself.
- **Copy:** CLI `<n> deck(s) used by pending cards but not in the taxonomy:`, rows `  '<deck>'  <n> card(s)  (looks like '<deck>')`, then `Approve one with: flashcards decks add '<name>'`; none `No unknown decks — every deck used by pending cards is approved or proposed.` UI `Used by pending cards but not in the taxonomy:`, rows `<deck> (looks like <deck>)` with badge `<n> card(s)` and an Add button; none `No unknown decks in pending cards.`

### X16. Empty lists
- **When:** no approved decks, or no categories.
- **Does:** nothing breaks; every card then fails X4 or X6.
- **Copy:** CLI `The approved deck list is empty.` UI `No approved decks yet.` and `No categories yet.`

### Sync and AnkiConnect

### S1. Nothing pending
- **When:** sync finds no pending card, including a re-run right after a sync.
- **Does:** nothing; Anki is not contacted (the web UI starts Anki first, S10). Exit 0.
- **Copy:** `No pending cards — nothing to do. <summary>`.

### S2. Pending, but none importable
- **When:** every pending card is invalid or held.
- **Does:** no Anki call, no write. Exit 1 when any card is invalid, 0 when all are held.
- **Copy:** WARNING `None of the <n> pending card(s) can be imported (invalid=<n> held=<n>). <summary>`.

### S3. Invalid pending cards skipped
- **When:** a sync or export meets invalid pending cards.
- **Does:** skips them, leaves them pending, imports the rest. Exit 1.
- **Copy:** WARNING `Skipping <n> invalid pending card(s) during <command> (left unmarked for a later fix):`, then one WARNING per reason `SKIP line <n> | <q> | <reason>`.

### S4. Dry run
- **When:** `flashcards sync --dry-run`, or Sync (dry-run) in the run bar.
- **Does:** reports what would be added. No Anki call, no write, no commit.
- **Copy:** per card `[dry-run] would add '<q>' to deck '<deck>'`, then `[dry-run] <summary>`.

### S5. Deck missing in Anki
- **When:** an importable card's deck does not exist in Anki.
- **Does:** creates it, then adds the note.
- **Copy:** INFO `Creating deck '<deck>'`.

### S6. Card already in Anki
- **When:** `addNote` reports a duplicate Front.
- **Does:** counted as skipped and marked imported, as if added.
- **Copy:** WARNING `Skipping duplicate card '<q>': AnkiConnect addNote failed: cannot create note because it is a duplicate` (the text after the second colon is AnkiConnect's own).

### S7. Anki rejects a card
- **When:** `addNote` fails for any other reason.
- **Does:** the card stays pending and is retried on the next run; the others continue. Exit 1.
- **Copy:** ERROR `Failed to add '<q>': AnkiConnect addNote failed: <e>`.

### S8. Import done
- **When:** at least one card was added or matched as a duplicate.
- **Does:** writes the dates (Transitions), then commits and pushes (G7). Exit 0 unless S3 or S7 also happened.
- **Copy:** INFO `Wrote Imported dates for <n> card(s)`, then `Sync complete: <summary>`.

### S9. AnkiConnect unreachable or failing
- **When:** nothing answers at `anki_connect_url`, or AnkiConnect returns an error outside S6 and S7.
- **Does:** the command stops; the source file is untouched. Exit 1. The web UI offers Start Anki where a panel needs Anki (M8, R2).
- **Copy:** `Cannot reach AnkiConnect at <url> — is Anki running with the AnkiConnect add-on? (<e>)`; `AnkiConnect <action> failed: <e>`.

### S10. Start Anki from the web UI
- **When:** Start Anki in the run bar, and first in every web UI Sync or Sync (dry-run).
- **Does:** if AnkiConnect answers, nothing; else launches Anki and waits up to 60 seconds. A failed start ends the run as failed, without syncing. macOS only.
- **Copy:** `Anki is already running.`; `Anki started and AnkiConnect is responding.`; `Started Anki but timed out after 60s waiting for AnkiConnect. Check that the AnkiConnect add-on is installed.`; `Starting Anki automatically is only supported on macOS (this is '<platform>'). Start Anki yourself, then run Sync.`; `Could not start Anki: <e>`.

### S11. Start Anki from the shell
- **When:** `scripts/start-anki.sh [timeout_seconds]` (default 60).
- **Does:** as S10; exit 0 when AnkiConnect answers, 1 on timeout.
- **Copy:** `AnkiConnect already running at <url>`; `Starting Anki...`; `AnkiConnect is ready at <url>`; on timeout, on stderr, `error: AnkiConnect did not respond within <n>s at <url>` and `       Is the AnkiConnect add-on installed? (Anki may also be waiting on a profile dialog.)`.

### S12. Run stopped between import and write-back
- **When:** a sync dies after `addNote` and before the date write.
- **Does:** the notes are in Anki and the cards still pending; the next sync meets S6 for each and marks them. Nothing is lost or doubled.
- **Copy:** S6.

### CSV export and mark-imported

### E1. Export pending cards to CSV
- **When:** `flashcards export-csv [-o <path>]` (default `pending-cards.csv`).
- **Does:** writes a header row `Front,Back,Deck,Tags` and one row per importable pending card, the tag normalised as on import. Skips invalid cards (S3, with `export-csv`) and lists held ones (X2). Changes nothing in the source; marks nothing imported.
- **Copy:** INFO `Wrote <n> pending card(s) to <path> (skipped_invalid=<n>)`.

### E2. Nothing to export
- **When:** no importable pending card.
- **Does:** writes the header row only.
- **Copy:** WARNING `No valid pending cards to export.`

### E3. Mark imported from the CSV
- **When:** `flashcards mark-imported --from-csv <path> [--date <date>]`, after importing the CSV in Anki by hand (`docs/release.md`, F3).
- **Does:** sets the date (default today) on each pending card whose question matches a CSV Front, trimmed and ignoring case. Imported cards are left alone.
- **Copy:** WARNING per unmatched row `CSV question not found in source file: '<first 60 characters>'`; INFO `Marked <n> card(s) as imported on <date>`; nothing matched `Nothing to mark.`

### E4. Mark imported without a CSV
- **When:** `flashcards mark-imported` with no `--from-csv`.
- **Does:** marks every importable pending card, the set `sync` would import. Invalid cards are skipped (S3) and held ones listed (X2), both with `mark-imported` as the command, and stay pending. It reads the taxonomy to tell them apart, so X8 applies.
- **Copy:** INFO `Marked <n> card(s) as imported on <date>`; nothing to mark `Nothing to mark.`; S3 and X2 for the cards left pending.

### Normalising old cards

### N1. Reformat
- **When:** `flashcards reformat [--dry-run] [--format <name>]`, or Reformat old entries in the More… menu.
- **Does:** inserts every metadata line the format declares and a card lacks, empty, at the end of the block. Never fills a value, reorders, rewrites or removes. A dry run prints a unified diff and writes nothing. In the web UI the diff goes to the run output, not the log.
- **Copy:** INFO `Card format: <name> (v<n>)`; `Reformatted <n> card(s)`; `[dry-run] would change <n> card(s)`; nothing to do `All <n> card(s) already match the format.`

### N2. Unknown card format
- **When:** `--format` names no file in the formats directory, or an unsafe name.
- **Does:** stops; exit 2.
- **Copy:** `Unknown card format '<name>'. Available: <name>, <name>`; `Invalid format name: '<name>'`.

### N3. Category cleanup script
- **When:** `scripts/migrate_categories.py [--apply] [--anki] [files…]`, a one-off from the taxonomy rollout (merge map `calculus` to `Mathematics`, `AI` and `Machine Learning` to `AI/ML`, casing fixed against the taxonomy).
- **Does:** dry run unless `--apply`; a second run changes nothing. `--apply` pulls first and commits after (G). `--anki` asks before renaming the tags in every Anki note.
- **Copy:** per change `<path>:<line>: '<old>' -> '<new>'`; `<n> change(s) planned (dry run — pass --apply to write).` or `<n> change(s) applied.`; `WARNING: File not found, skipped: <path>`; `Anki tag renames:` with rows `  <old> -> <new>`; prompt `Rename these tags in ALL Anki notes? [y/N] `; `Skipped Anki tag renames.`; `Renamed tag '<old>' -> '<new>'`; `ERROR: <e>`.

### Moving cards between decks

### M1. Preview a move
- **When:** `flashcards migrate FROM TO [--category <name>]`, or Preview on the Decks tab's Move cards panel. `--category` is CLI only.
- **Does:** plans the move and changes nothing: the Anki cards in FROM (narrowed by tag when a category is given) and every Markdown block whose `Deck:` is FROM, pending ones included.
- **Copy:** CLI `Migrate '<from>' -> '<to>'` (plus ` (category '<category>')`), `  <n> Anki card(s) will move (<n> new, <n> review, …)`, `  <n> Deck: line(s) will be rewritten in <path> (<n> pending)`, then `Dry run — pass --apply to migrate.` UI `<n> Anki card(s) will move (<counts>); <n> Deck: line(s) will be rewritten (<n> pending).`

### M2. Apply a move
- **When:** `migrate … --apply`, or the `Move <n> card(s)` button, whose count is the confirmation.
- **Does:** re-plans (never trusts an old preview), moves the Anki cards in one batch with scheduling, history, suspension and FSRS (Free Spaced Repetition Scheduler) state kept, rewrites the `Deck:` lines, then commits (G7). Suspended cards move and stay suspended. A moved card then follows the target deck's options preset.
- **Copy:** CLI `Moved <n> card(s); rewrote <n> Deck: line(s). moved=<n> rewritten=<n>`. UI `Cards moved`, detail `<n> card(s) → <to>; <n> Deck: line(s) rewritten.`

### M3. Same deck
- **When:** FROM equals TO.
- **Does:** refused, exit 2. In the UI, Preview is disabled.
- **Copy:** `From and to are the same deck — nothing to migrate.`

### M4. Target deck not approved
- **When:** TO is proposed, or unknown. The UI offers approved decks only.
- **Does:** refused, exit 2.
- **Copy:** `Target deck '<to>' is proposed (by <agent> on <date>) but not approved — promote it first with: flashcards decks add '<to>'`; `Target deck '<to>' is not an approved deck — approve it first with: flashcards decks add '<to>'`.

### M5. Nothing to move
- **When:** no Anki card and no Markdown block match.
- **Does:** refused, exit 2.
- **Copy:** `No cards found in deck '<from>' — nothing to migrate.` (with ` with category '<category>'` before the dash when given).

### M6. Card parked in a filtered deck
- **When:** a matching card currently sits in a filtered deck.
- **Does:** left out of the move.
- **Copy:** CLI WARNING `Skipping '<front>' — parked in filtered deck '<deck>'; empty that deck first`. UI: part of M7's line, `<n> card(s) skipped (parked in a filtered deck)`.

### M7. Markdown and Anki disagree
- **When:** an imported block has no Anki card in FROM, or an Anki card in FROM has no block.
- **Does:** never blocks; both still move.
- **Copy:** CLI WARNING `Markdown card '<q>' is imported but has no Anki card in '<from>' — its Deck: line is rewritten anyway`; `Anki card '<front>' has no Markdown block — it moves anyway`. UI `⚠ <n> imported card(s) have no Anki match; <n> Anki card(s) have no Markdown block; <n> card(s) skipped (parked in a filtered deck).` The web preview writes no log lines; the per-card lines are the CLI's. Decided 2026-12-06: the UI copy points nowhere else.

### M8. Anki unreachable on the Decks tab
- **When:** the Move cards panel loads and AnkiConnect does not answer.
- **Does:** the form is replaced by the message and a Start Anki button. CLI: S9.
- **Copy:** `<S9 message> Use Start Anki, then retry.`

### M9. Move refused by the web UI
- **When:** Move is pressed while a run-bar job runs, or a request lacks a deck.
- **Does:** refused.
- **Copy:** `A run job is busy — retry when it finishes.`; `Both 'from' and 'to' decks are required.`; banner titles `Migration failed` (apply) and `Preview failed` (preview).

### Review of flagged cards

Decided 2026-12-14: any Anki flag, 1 to 7, means only "review this card". The colour carries no class, so the tab has no filter and nothing to classify, and Propose rewrite, Propose prereqs and Propose split, with their Accepts, are offered on every flagged card. Decided the same day (D20): the tab follows the session's replace rule (V5). Save rewrite, Accept prereqs and Accept split each append the new cards as pending and delete the original, never editing a note in place, so the original's review history is lost and its content comes back as new cards at the next sync. None of them asks for a confirmation before it deletes (decided 2026-12-14).

Decided 2026-12-14: a replaced card always keeps the original's Category, and nobody changes it, on the tab or in a session. Its Deck is the original's too, unless the person picks another in the drafts panel (R9, R10) or names one in a session (V4). For an Anki-only card both are read from Anki: the Deck is the card's deck, and the Category is the taxonomy category whose normalised tag (`docs/backend.md`, The data model) is among the note's tags, ignoring case. When no tag maps to a category, or tags map to more than one, the Category is left empty, since values are never invented (`docs/backend.md`, The invariants, 6), and check and sync report the new block (P5) until the person fills it in.

### R1. List flagged cards
- **When:** the Review tab opens, and after every run and every review action.
- **Does:** lists every Anki card with any flag, joined to its Markdown block by Front, with no filter. A row shows the question, deck and queue label, plus `Anki-only` for an orphan. The tab badge shows the count.
- **Copy:** row meta `<deck> · <queue label>` and ` · Anki-only`; empty `No flagged cards.`

### R2. Anki unreachable on the Review tab
- **When:** the list cannot be fetched.
- **Does:** the panel shows the message and a Start Anki button; the badge shows 0.
- **Copy:** `<S9 message> Use Start Anki, then retry.`

### R3. Classify a card (removed)
- **When:** never. Decided 2026-12-14: flags carry no class, so there is nothing to classify. The Split, Prereq and Rewrite buttons, the classify endpoint and their copy are gone, and the ID is not reused.
- **Does:** a request to the former classify path is an unknown API path (U9).
- **Copy:** U9's `Unknown API path: <path>`.

### R4. Save a rewrite
- **When:** Save rewrite in the Q/A editor. No confirm is asked.
- **Does:** decided 2026-12-14 (D20): Save rewrite takes the R10 path with one card, the edited Q and A with the original's Category and Deck (Review of flagged cards). It resolves the Anki note by the old Front (R5); in one atomic write removes the original block and appends the new card as a pending block (`Added:` today, empty `Imported:`, multi-line answers kept); deletes the Anki note, with its scheduling history, strictly last; commits (G7). The card comes back as a new card at the next sync. Both fields must be non-empty, on an Anki-only card too, and an empty one is refused before anything is written. For an Anki-only card the Markdown removal is skipped and the new card is still appended. If the delete fails after the write, the outcome is R10's.
- **Copy:** `Card rewritten`, detail the new question; failure `Rewrite failed`; Anki-only hint `Anki-only — Save rewrite adds the rewritten card to the notes file and deletes this note.`; empty field R9's `A draft card is missing its <field>.`

### R5. Old Front does not resolve
- **When:** no Anki note, or more than one, has the old Front.
- **Does:** refused before anything is written. Applies to R4, R9, R10, V5 and V11, so a second Save, Accept or Delete for a card already replaced or deleted finds no note and writes nothing.
- **Copy:** `No Anki note with Front '<front>' — resolve before rewriting.`; `Front '<front>' matches <n> Anki notes; refusing to guess.`

### R6. Clear a flag
- **When:** Clear flag in the editor.
- **Does:** sets the flag to 0; nothing else changes.
- **Copy:** `Flag cleared`, detail the question; failure `Could not clear flag`.

### R7. Review action while a run job is busy
- **When:** save, clear or accept on the Review tab while a run-bar job runs. A `flashcards review` write from a terminal or a session is not refused (V10).
- **Does:** refused.
- **Copy:** `A run job is busy — retry when it finishes.`

### R8. Review request missing a field
- **When:** an API call lacks a required value. The UI always sends them; this guards the API.
- **Does:** refused.
- **Copy:** `card_id is required.`; `old_front is required.`

### R9. Accept prerequisite cards
- **When:** Accept on the prerequisite drafts panel (Propose prereqs, L2) of any flagged card. No confirm is asked.
- **Does:** decided 2026-12-14 (D20): adding prerequisites is a replace, as in a session (V6), so Accept takes the R10 path. It resolves the note (R5); in one atomic write removes the original block and appends each draft as a pending block (`Added:` today, empty `Imported:`); deletes the Anki note, with its scheduling history, strictly last; commits (G7). The next sync imports the drafts under the usual gating. Each draft takes the original's Category, which the panel offers no way to change, and its Deck (L2). Accept stays disabled until every draft has Q, A and Deck. When the original's Category is empty, as for an Anki-only card whose tags name no single category, each block is written with an empty Category line, which check and sync report (P5) until the person fills it in. When no draft's question matches the original's, after trimming and ignoring case, the panel says so, since the original's content is then lost unless a draft carries it. The drafts panel closes on success. A second Accept for the same card finds no note and is refused by R5 before anything is written, so it appends nothing. For an Anki-only card the Markdown removal is skipped. If the delete fails after the write, the outcome is R10's.
- **Copy:** hint `No draft keeps the original question — its content is lost unless a draft carries it.`; button R10's `Replace original with <n> card(s)`; `Added <n> prereq cards`, detail the original question; failure `Could not accept drafts`; refusals `A draft card is missing its <field>.` and `Need at least one card to accept.`

### R10. Accept a split
- **When:** Accept on the split drafts panel (Propose split, L2) of any flagged card. No confirm is asked (decided 2026-12-14), as for R4 and R9.
- **Does:** resolves the note first (R5); in one atomic write removes the original block and appends the drafts as pending; then deletes the Anki note, with its scheduling history, strictly last; commits (G7). Drafts take the original's Category and Deck as R9 says. For an orphan, the Markdown removal is skipped and the drafts are still appended. If the delete fails after the write, the new blocks stay pending and the original note stays flagged in Anki. Decided 2026-12-14: this behaviour stands, and the person accepts its risk. When no new block keeps the original's question, the note shows as Anki-only on the next list. When one does, the note joins that block by Front, so it is not Anki-only, and the next sync meets S6 and marks the block imported, though its new content never reached Anki.
- **Copy:** button `Replace original with <n> card(s)`; `Split into <n> cards`, detail the original question; failure `Could not accept drafts`.

### Review in a Claude Code session

Decided 2026-12-14 (F-008): the person reviews flagged cards in a Claude Code session they start, one card at a time, and decides what happens to each. Claude drafts, the person gives the OK, and the `flashcards review` commands write, through the same functions as the Review tab. Decided 2026-12-15: the session also offers Delete (V11) and a learning session (V12), and the web Review tab offers neither. Where the skill lives and how it is linked is `docs/release.md`, F8.

### V1. Start a review session
- **When:** the person asks for it in their own message, in a Claude Code session, in VS Code or the Terminal, from any working directory: by typing `/flashcard-review-flagged`, or in words like the trigger phrases its description lists (Copy). Decided 2026-12-14: it starts only on the person's own request, never on Claude's initiative, and no hook, schedule or other skill starts it, which keeps it clear of LLM repair the person did not start (Not built, deferred, and later).
- **Does:** runs `flashcards review list --json` (V2) and says how many cards are flagged. Decided 2026-12-15, deck first: it lists the decks that hold flagged cards, each with its count, and asks which deck to review first, in a numbered menu, one line per deck in the order `review list` gives `decks`, and the person answers with the number or the deck's name (decided 2026-12-15); then it runs `flashcards review list --json --deck <deck>` and takes only that deck's cards, one at a time, in the order listed, newest first (V2, V3). When that deck is done, or the person moves on, it runs `flashcards review list --json` again and asks which deck next, among the decks that list shows, which still hold flagged cards, skipped ones included; the person may stop instead. Every read and every write of a flagged card goes through the `flashcards review` commands (V2, V5, V7, V11). The session never calls AnkiConnect, the anki-connect skill or any other Anki tool, and never writes a flagged card's block in the notes file itself: Markdown and Anki are joined on Front, so a direct edit on one side would leave the other out of step. A concept card appended during a learning session, as the person's standing instruction says, is a new pending block, not a review write (V12). It runs on the person's own Claude Code session, with no API key and no per-call billing, so L4 to L9 do not apply. Decided 2026-12-14: the skill pre-approves the `flashcards review` commands and no other tool, so the person's OK in the chat is the one confirmation per card (V4). It ends when the person stops it, or when no card is left flagged; a card not yet reached stays flagged.
- **Copy:** the skill's description lists, as written, the trigger phrases `review my flagged cards`, `review flagged flashcards`, `go through my flagged Anki cards`, `fix the flagged cards` and `flashcard review session`. The skill states its rules as written: `Run only when the person asks for it in their own message, never on your own initiative.`, `Every read and every write of a flagged card goes through flashcards review. Never call AnkiConnect, and never write a flagged card or its block directly.` (reworded 2026-12-15 so that it does not forbid the concept cards of V12), and, decided 2026-12-15, `Ask which deck to review first, showing each deck's count; take only that deck's cards, newest first, then ask again among the decks still holding flagged cards.` and `End when the person stops, or when no card is left flagged; a card not reached stays flagged.` The deck menu is one line per deck, `<i>. <deck> (<n> card(s))`, numbered from 1. The session otherwise words its own messages. With no flagged card it shows R1's `No flagged cards.` and ends.

### V2. List flagged cards from the CLI
- **When:** `flashcards review list [--json] [--deck <deck>]`.
- **Does:** reads the source file and the taxonomy, and lists every Anki card with any flag, joined to its Markdown block by Front, Anki-only cards included, as R1 does. Decided 2026-12-15, newest first: the cards are ordered from the newest added to the oldest added, by the creation time of the card's note in Anki, which is its note id (the creation time in milliseconds), so that Anki-only cards, which have no Markdown `Added:` date, are ordered with the rest; the `Added:` date is not used. `--deck <deck>` lists only the cards whose Anki deck is exactly that name, in the same order; a deck holding no flagged card lists none. The Review tab's list (R1) keeps its own order. Writes nothing and does not pull. `--json` prints one JSON object on stdout for the session: `count`, the number of cards listed; `decks`, every deck that holds a flagged card, whatever `--deck` says, each `{"deck": <deck>, "count": <n>}`, ordered by deck name, ignoring case; `cards`, each with `card_id`, `note_id`, `flag`, `question`, `answer`, `category` (for an Anki-only card, read from its tags as Review of flagged cards says, or empty), `deck`, `queue_label` and `in_markdown`; and `taxonomy`, with `categories` and `approved_decks`. Exit 0. The deck choice and the order are made here, not by the session, so the suite proves them, and each new list after a write reflects it. AnkiConnect unreachable is S9, exit 1; C1, C2 and X8 exit 2.
- **Copy:** without `--json`, `<n> flagged card(s):`, then per card, in the order above, `  <card_id>  <q>  (<deck> · <queue label>)`, with ` · Anki-only` before the closing bracket for an Anki-only card; none, R1's `No flagged cards.` The session passes the deck name to `--deck` in single quotes, each `'` in the name written as `'\''`, so a name with an apostrophe reaches the command whole (2026-12-15, F-008-B10's plan); the skill states its rule as written: `Pass the deck name to --deck in single quotes, writing each ' in it as '\''.` Since `--deck` matches the name exactly, case included, the session passes the name as `decks` gives it, whatever the person typed, and the skill states it as written (2026-12-15, F-008-F4's follow-up): `Pass the deck name to --deck exactly as the decks list gives it, whatever the person typed: a number, or the name in any case, stands for that listed name.`

### V3. One flagged card
- **When:** the session reaches a card, in the deck the person chose, newest first (V1, V2).
- **Does:** shows its question, answer, Category, Deck and queue label, and `Anki-only` for an Anki-only card, then asks what happens to it. Six choices, Delete and Learning session decided 2026-12-15, numbered in a fixed order so the person can answer with the number or the name (decided 2026-12-15): Replace (V5), Add prerequisites (V6), Delete (V11), Learning session (V12), Clear flag (V7), Skip. Claude may suggest one; the person decides. Skip writes nothing: the card stays flagged, and comes back if the person picks its deck again in this session, or in the next session. The session moves to the next card only when this one is applied, deleted, cleared or skipped; a learning session leaves it the current card (V12).
- **Copy:** the choices, one per line, in this order: `1. Replace`, `2. Add prerequisites`, `3. Delete`, `4. Learning session`, `5. Clear flag`, `6. Skip`. The skill states with them, as written (wording fixed 2026-12-15, F-008-F4's plan): `The person may answer with the number or the name.` and `After a learning session the other five are offered with the same numbers, 4 left out.`

### V4. Drafts and the OK
- **When:** the person chooses Replace or Add prerequisites.
- **Does:** Claude drafts the new card or cards under the card-quality rules of L1 (self-contained, acronyms expanded, an optional `(Reminder: …)` prefix, one idea, plain text), following the person's guidance, or takes the text the person gives. Each draft takes the original's Category, always, and nobody changes it (Review of flagged cards); for an Anki-only card it is read from Anki, and an empty one stays empty. Each draft takes the original's Deck too, unless the person names another approved deck from the lists V2 returns. The drafts are shown in full, Q, A, Category and Deck for each, and are applied only after the person's OK in the chat for this card. A change the person asks for is redrafted and shown again before any OK. One OK applies one card's drafts, never several cards' at once, so the session is not a bulk review action (Not built, deferred, and later).
- **Copy:** the skill states its rules as written: `Apply nothing before the person's OK for this card.` and `A new card always keeps the original card's Category; never change it.` The drafts' wording is Claude's.

### V5. Replace
- **When:** the person OKs the drafts of a Replace: one card, which is a rewrite, or several, which is a split. Add prerequisites takes the same path (V6).
- **Does:** `flashcards review replace` takes the R10 path: pull (G3); resolve the note by the old Front (R5); one atomic write that removes the original block and appends the drafts as pending blocks (`Added:` today, empty `Imported:`); then `deleteNotes` on the original, strictly last; commit (G7). Decided 2026-12-14: in a session, and on the Review tab (R4, R9, R10), a change is applied as new cards and the existing card is deleted from Anki, never edited in place. So the original's review history is lost with its note, and the new cards start as new cards at the next sync. For an Anki-only card the Markdown removal is skipped and the drafts are still appended. A draft may keep the original's question, since the note is gone before the next sync adds the new one. If the delete fails after the write, the outcome is R10's.
- **Copy:** stdout one JSON object `{"added": <n>, "note_id": <id>, "in_markdown": <true or false>}`; INFO `Replaced '<q>' with <n> card(s)`; the commit message is in `docs/backend.md`, Write paths; failures V8, V9.

### V6. Add prerequisite cards
- **When:** the person OKs the drafts of Add prerequisites.
- **Does:** Decided 2026-12-14: in a session, adding prerequisites is a replace. The session runs `flashcards review replace` (V5) with the prerequisite drafts, so the original's Markdown block is removed in the same atomic write that appends them, and its Anki note is deleted strictly last, with its review history. The person decides whether one of the drafts carries the original card's content. Before asking for the OK, the session says that the original will be deleted, and points it out when no draft keeps the original's question. The Review tab's Accept prereqs takes the same path (R9).
- **Copy:** the skill states its rule as written: `Adding prerequisites deletes the original card: say so before asking for the OK, and say when no draft keeps the original's question.` Output, INFO line and commit message as V5.

### V7. Clear the flag
- **When:** the person chooses Clear flag. It writes no card text, so there is no draft, and the choice is the OK.
- **Does:** `flashcards review clear-flag` takes the R6 path: sets the flag to 0 and changes nothing else. No pull and no commit, as on the Review tab.
- **Copy:** stdout one JSON object `{"cleared": true, "card_id": <id>}`; INFO `Flag cleared on card <card_id>`; failures V8, V9.

### V8. Input to a review write
- **When:** `flashcards review replace`, `delete` or `clear-flag` reads its input: one JSON object on standard input, the same body the matching web endpoint takes (`card_id`, `old_front` and `cards` for replace, as Accept split; `card_id` for clear-flag). Delete has no web endpoint; it takes `card_id` and `old_front`, replace's body without `cards`, and refuses a `cards` key, whatever its value, so drafts meant for a Replace are never dropped by a Delete (V11). Each draft in `cards` has `question`, `answer` and `deck`; a `category` in a draft is ignored, since every new block takes the original's (Review of flagged cards). The session passes the object through a quoted heredoc, so no card text goes through shell quoting.
- **Does:** input that is not valid JSON, is not one object, lacks a required value, or holds an incomplete draft is refused with exit 2 before anything is read or written.
- **Copy:** `Input is not valid JSON: <e>`; U9's `JSON body must be an object`; R8's `card_id is required.` and `old_front is required.`; R9's `A draft card is missing its <field>.` and `Need at least one card to accept.`; for delete, `Delete takes no cards — use flashcards review replace to replace the card.`

### V9. A review command fails
- **When:** a `flashcards review` command meets AnkiConnect unreachable, an old Front that does not resolve, or a personal-repo failure.
- **Does:** exits as How to read the cases says, with the case's copy on stderr and nothing on stdout. S9 before the write exits 1 with nothing written, since replace and delete resolve the note (R5) before they write; a `deleteNotes` that fails after the write exits 1 with the write standing, R10's outcome (V5, V11). R5 exits 2 with nothing written. G4 and G5 exit 2 before anything is read. G6 exits 2 after the write, which stands. The session shows the message as printed, says whether anything changed, and goes on only when the person says so.
- **Copy:** the case's own: S9, R5, G4 to G6.

### V10. A review write while the web UI runs a job
- **When:** a `flashcards review` write runs while a run-bar job (U1) runs in the web UI.
- **Does:** not refused. The run-job lock (R7; `docs/backend.md`, The invariants, 9) lives in the web server's process, and no CLI command sees it, as with `sync` or `migrate --apply` from a terminal today. Each write is atomic, but a web Sync that read the source file before the review write, and writes its dates after it, writes back the lines it read: the review's Markdown change is lost while its Anki change stands. Decided 2026-12-14 (D19): CLI writes and the web server share no lock, and the person accepts that risk.
- **Copy:** none.

### V11. Delete
- **When:** the person chooses Delete for a card, then gives the OK for it. Choosing Delete is not the OK: before asking for it, the session says that the card and its review history will be deleted and that nothing replaces it.
- **Does:** decided 2026-12-15. `flashcards review delete` removes the flagged card for good, with no new card: pull (G3); resolve the note by the old Front (R5); one atomic write that removes the card's block from the notes file and appends nothing; then `deleteNotes` on the note, with its review history, strictly last; commit (G7). For an Anki-only card there is no block, and the notes file is not written. It is the replace path with no drafts, through the same function (`docs/backend.md`, The invariants, 8), but a command of its own: `review replace` still refuses an empty `cards` list (V8), so a deletion with nothing in its place is only ever asked for by name, never the by-product of a Replace whose drafts went missing. If the delete fails after the write, the outcome is R10's: the block is gone and the note stays flagged in Anki, so the next list shows it as Anki-only, and a second Delete removes it with nothing written. A second Delete after one that succeeded finds no note and is refused by R5 before anything is written. The Review tab offers no Delete.
- **Copy:** the skill states its rule as written: `Delete removes the card and its review history, and nothing replaces it: say so before asking for the OK.` Stdout one JSON object `{"deleted": true, "note_id": <id>, "in_markdown": <true or false>}`; INFO `Deleted '<q>'`; the commit message is in `docs/backend.md`, Write paths; failures V8, V9.

### V12. Learning session
- **When:** the person chooses Learning session for a card.
- **Does:** decided 2026-12-15. Claude teaches the concept the card asks about, in the chat, step by step: one small piece at a time, checking after each that the person follows before going on, and answering their questions as they come. It never changes the flagged card, in Anki or in the notes file, and runs no `flashcards review` command: only the other choices change the card. A concept question the person asks during it adds a concept card to the notes file as the person's standing instruction says, as in any Claude Code session, outside the review commands (decided 2026-12-15); that card is a new pending block, never the flagged card's. When the person follows, or asks to stop, the session offers the other choices for that card, with their V3 numbers: Replace, Add prerequisites, Delete, Clear flag and Skip. The card stays flagged, and stays the current card, until one of them is applied. What the person learnt may shape the drafts of a Replace or Add prerequisites that follows. The Review tab offers no learning session.
- **Copy:** the skill states its rule as written: `A learning session never changes the flagged card and runs no flashcards review command: teach the card's concept step by step, check that the person follows before going on, then offer the other choices for this card.` The teaching is in Claude's own words.

### LLM proposals and API keys

### L1. Propose a rewrite
- **When:** Propose rewrite on any flagged card, with the model picked from `[llm].models` and optional guidance.
- **Does:** asks the model for a better Q/A under the card-quality rules (self-contained, acronyms expanded, an optional `(Reminder: …)` prefix, one idea, plain text) and fills the editor. Writes nothing; Save rewrite (R4) applies it.
- **Copy:** button `Propose rewrite`, while waiting `Proposing…`; hint `Proposal from <model> — edit freely, then Save rewrite.`

### L2. Propose prerequisite or split drafts
- **When:** Propose prereqs or Propose split, on any flagged card. The three Propose buttons stand side by side; the card's flag does not choose among them.
- **Does:** asks for 1 to 4 prerequisite cards, or 2 to 4 cards that together replace the original. Drafts inherit the original's Category and Deck, for an Anki-only card as Review of flagged cards says; the model never picks them. A draft's Q, A and Deck are editable, drafts are removable, and more can be added; the Category is the original's and has no input. Writes nothing.
- **Copy:** hint `Drafts from <model> — edit, then accept.`; panel titles `Proposed split — replaces the original card` and `Proposed prerequisite cards — replace the original card`; hint, on both, `Accepting deletes the original note from Anki.`

### L3. Bad reply from the model
- **When:** the reply lacks the fields asked for.
- **Does:** nothing is filled; the hint shows the message.
- **Copy:** `The LLM proposal was missing the question or answer — try again.`; `The LLM reply had no cards — try again.`; `An LLM draft was missing its question or answer — try again.`; `A split needs at least 2 cards — try again.`

### L4. No API key
- **When:** the chosen provider has no key in the environment or in the keys file.
- **Does:** fails before any request.
- **Copy:** `No <provider> API key — set the <ENV_NAME> environment variable.`

### L5. Provider refuses
- **When:** HTTP 401 or 403, or any other 4xx.
- **Does:** fails at once, no retry.
- **Copy:** `<provider> rejected the API key (HTTP <n>) — check the <ENV_NAME> environment variable.`; `<provider> rejected the request (HTTP <n>): <detail>`.

### L6. Transient provider failure
- **When:** HTTP 429 or 5xx, a network error, a body or reply that is not JSON, a JSON reply that is not an object, or an unexpected response shape.
- **Does:** retried once; the second failure is shown.
- **Copy:** `<provider> returned HTTP <n> — try again. <detail>`; `Cannot reach the <provider> API: <e>`; `<provider> returned a non-JSON body: <e>`; `<provider> reply was not valid JSON: <e>`; `<provider> reply was JSON but not an object.`; `Unexpected <provider> response shape (<e>).`

### L7. Bad model or LLM settings
- **When:** a model spec is not `provider:model` with provider `anthropic`, `openai` or `gemini`, or the timeout is not a positive number, in config or in a request.
- **Does:** refused; a config holding it does not load or save.
- **Copy:** `LLM model must be 'provider:model' with provider one of anthropic, openai, gemini; got '<spec>'.`; `[llm] timeout must be a number, got '<value>'`; `[llm] timeout must be positive`; `kind must be 'rewrite', 'prereq', or 'split'; got '<kind>'.`; `question is required`.

### L8. Save API keys
- **When:** Save keys on the Config tab's LLM API keys card.
- **Does:** writes each non-blank field into the keys file, creating it from its template with mode 600 when missing; blank fields leave a key as it is. Fields are cleared after saving. Only the last four characters of a saved key are ever shown.
- **Copy:** status `set (…<last 4>)` or `not set`; hints `Keys file: <path> (chmod 600). Real environment variables take precedence.` and `No file at <path> yet — Save keys creates it (chmod 600).`; `LLM keys saved`, detail the path; failure `Could not save keys`; `Unknown key name '<name>' — expected one of ANTHROPIC_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY.`

### L9. Test the connection
- **When:** Test connection on the Config tab (the default model), or `flashcards llm-ping [--model <spec>]`.
- **Does:** sends a trivial prompt and shows the reply; failures show L4 to L7 copy. CLI exit 2 on failure.
- **Copy:** UI `<model> replied: {"ok":true}`; CLI `<model> replied: {'ok': True}`; while waiting `Testing…`.

### Git integration for the personal repo

### G1. Personal directory is not a git repository
- **When:** the taxonomy file's directory is not inside a git work tree.
- **Does:** pull and commit are skipped silently; everything else works.
- **Copy:** none.

### G2. Repository without a remote
- **When:** the repository has no remote.
- **Does:** no pull; commits stay local.
- **Copy:** none.

### G3. Pull before reading
- **When:** before `sync`, `migrate --apply` (CLI and UI), every taxonomy edit (`decks add` and `decks remove` on the CLI; on the Decks tab, deck add, remove, promote and reject, and category add and remove), every review write (R4, R9, R10, `flashcards review replace`, V5, V6, and `flashcards review delete`, V11), and N3 with `--apply`.
- **Does:** a merge pull. Any failure aborts the operation before a file is read.
- **Copy:** G4, G5.

### G4. Merge conflict or failed pull
- **When:** the pull conflicts or fails.
- **Does:** aborts; exit 2; the web UI returns the message.
- **Copy:** `Merge conflict pulling <path> — resolve the conflicts in that directory, commit, and run again.` followed by git's output; `git pull failed in <path> — resolve manually.` followed by git's output.

### G5. Unfinished merge
- **When:** a merge is in progress in the repository, at pull or commit time.
- **Does:** refuses until it is resolved.
- **Copy:** `<path> has an unfinished merge — resolve the conflicts, commit, and run again.`

### G6. Commit or push fails
- **When:** the commit or the push fails after a write.
- **Does:** the write itself stands (cards imported, files written); the command exits 2.
- **Copy:** `git commit failed in <path>:` followed by git's output; `Committed locally, but git push failed in <path> — push manually.` followed by git's output.

### G7. Commit after writing
- **When:** after a sync that was not a dry run, an applied migrate, any taxonomy edit, and every review write that touched Markdown.
- **Does:** stages everything in the directory and commits with the operation's message (`docs/backend.md`, Write paths), then pushes; nothing to commit is a no-op. A taxonomy edit changes no file git tracks, since git holds only the taxonomy's symlink (`docs/backend.md`, The data model), so its commit carries whatever else is uncommitted in the directory, or nothing.
- **Copy:** INFO `Committed personal repo change: <message>`.

### Configuration and the source file

### C1. No source file named
- **When:** a command needs the source file and none of `--file`, `source_file` in config, or `FLASHCARDS_SOURCE` is set. The source file resolves in this order: `--file`; else the config's `source_file`; else `FLASHCARDS_SOURCE`, read only when the config names no source file.
- **Does:** stops; exit 2. Settings commands (`config`, `decks` except `suggest`, `logs`, `ui`, `llm-ping`) work without one.
- **Copy:** `No source file specified. Use --file, set source_file in the config, or set the FLASHCARDS_SOURCE environment variable.`

### C2. Source file not found
- **When:** the resolved path is not a file.
- **Does:** stops; exit 2.
- **Copy:** `Source file not found: <path>`.

### C3. Config file missing
- **When:** `--config <path>` names a missing file, or the default file is missing.
- **Does:** a named file is an error (exit 2); a missing default file gives the built-in defaults, and `flashcards ui` creates it on first launch.
- **Copy:** `error: Config file not found: <path>`.

### C4. Config file invalid
- **When:** the config is not valid TOML, still holds `deck_allowlist`, or holds a bad value.
- **Does:** refused; on the CLI the message is printed after `error: ` and the command exits 2. A save is refused before anything is written, so the file on disk is never damaged.
- **Copy:** `Invalid TOML in <path>: <e>`; `deck_allowlist has moved to the taxonomy file ([decks].approved in ~/.claude/personal/taxonomy.toml) — remove the deck_allowlist line from <path>.`; `unknown_deck must be 'error' or 'warn', got '<value>'`; `unknown_category must be 'error' or 'warn', got '<value>'`; `logging level must be one of DEBUG, INFO, WARNING, ERROR, got '<value>'`. UI failure title `Save failed`.

### C5. Config commands
- **When:** `flashcards config init [--force]`, `config show`, `config set <key> <value>`.
- **Does:** init never overwrites without `--force`; show prints the file in use; set accepts the seven keys only.
- **Copy:** `Created <path>`; `Config already exists at <path> — use --force to overwrite it.`; `# config file: <path>` plus `  (not created yet — run: flashcards config init)`; `<key> = '<value>'`; `Unknown config key '<key>'. Valid keys: source_file, anki_connect_url, taxonomy_file, unknown_deck, unknown_category, logging.level, logging.file`.

### C6. Save config from the web UI
- **When:** Save on the Config tab.
- **Does:** validates (C4) and writes. The LLM default model, model list and timeout are not on the form and keep their on-disk values. Reset to defaults fills the form with the built-in defaults (`docs/backend.md`, The data model) without saving.
- **Copy:** button `Save` when there are unsaved edits, `Saved` otherwise; `Config saved`, detail the path.

### The web control panel

### U1. Run outcome
- **When:** a run-bar job (Check, Sync, Sync (dry-run), Start Anki, Reformat old entries) starts and ends.
- **Does:** run buttons are disabled while it runs; the banner follows the job. Sync exit 1 shows as synced with skips; any other non-zero exit, or a failure to start Anki, as failed. When it ends, the Logs, Decks, Move cards and Review panels refresh.
- **Copy:** `Running…`, detail the command; while polling `Running <command>…`, detail the last three output lines; at the end `Done` (ok), `Synced with skips` (warn), `Finished with errors` (err), detail the whole output or `exit <n>`.

### U2. Run already in flight
- **When:** a run is started while one is running.
- **Does:** refused.
- **Copy:** `Could not start run`, detail `A run job is already busy / in flight.`

### U3. Run fails inside the job
- **When:** the job raises.
- **Does:** the job ends failed, with the exit code the same command gives on the CLI. AnkiConnect errors exit 1. Config, settings and format errors exit 2, and so do a taxonomy file that is missing or broken (X8) and a personal-repo failure at pull or commit time (G4, G5, G6). Only an exception none of these cases names is unexpected, and it exits 1.
- **Copy:** the error's own copy, the same the CLI prints for it: for a taxonomy or personal-repo error, the X8, G4, G5 or G6 copy. `Unexpected error: <e>` is shown only for an unexpected exception, never for one of the cases above.

### U4. Unsaved config before a run
- **When:** a run is started with unsaved Config edits.
- **Does:** asks; OK saves then runs, Cancel stays.
- **Copy:** `You have unsaved config changes. Save before running?`, a blank line, `OK = save then run. Cancel = stay here.`; a failed save `Could not save config`.

### U5. Browse for a file
- **When:** a Browse… button on the Config tab (source, taxonomy, log, keys file).
- **Does:** opens the macOS file dialog; the chosen path fills the field and marks the form unsaved. Cancelling is silent.
- **Copy:** dialog prompts `Select flashcards Markdown file`, `Select taxonomy TOML file`, `Choose log file location`, `Select LLM keys file`; failure `Could not open file picker`; off macOS `Native file picking is only supported on macOS (this is '<platform>'). Paste the path into the text field instead.`

### U6. Read the log
- **When:** the Logs tab, or `flashcards logs [--skip | --error] [--limit <n>] [--path]`.
- **Does:** shows the last N lines (default 200) after filtering. A missing or disabled log is a message, never an error.
- **Copy:** `File logging is disabled (logging.file is empty).`; `No log file at <path> yet.`; path label `(file logging disabled)`; `Cannot filter on both SKIP and ERROR — choose one.`; `Invalid limit: '<value>'`; Copy button `Copied`, detail `<n> lines`, failure `Copy failed`; load failure `Could not load logs`.

### U7. Server start and stop
- **When:** `flashcards ui [--port <n>] [--no-browser]`.
- **Does:** binds 127.0.0.1 on a free port, prints the address, opens the browser unless told not to; Ctrl-C stops it.
- **Copy:** `Flashcards UI: http://127.0.0.1:<port>/`, `Press Ctrl-C to stop.`, on stop `Stopping.`

### U8. The page cannot load
- **When:** the first load of config, decks, categories, migrate, review or logs fails, or a status poll fails.
- **Does:** shows a failure banner.
- **Copy:** `Failed to load config`; `Status poll failed`; each with the server's message as detail.

### U9. API errors outside a case
- **When:** an unknown path, a body that is not a JSON object, or an unexpected server error.
- **Does:** HTTP 404, 400 or 500 with `{"error": <message>}`.
- **Copy:** `Unknown API path: <path>`; `Unknown run command: '<command>'`; `JSON body must be an object`; `Forbidden`; otherwise the exception's text.

## Copy strings

Rules for every string in this product:

- Case copy lives with its case, above. This section holds the strings that belong to a screen rather than to a case. A string appears in one place only.
- A message that reports a fixable problem names the fix after an em dash: `— promote it first with: flashcards decks add '<to>'`.
- Log lines a person scans for start with a fixed word: `SKIP`, `HELD`, `[dry-run]`. Line numbers are 1-based.
- The web UI never rewords a server error. A banner has a short title saying what happened and, as detail, the server's message or the run's output.
- An action in progress ends in `…` (`Proposing…`, `Testing…`), and so does a button that opens something (`Browse…`, `More…`).
- Counts are written `<n> card(s)`.

Strings by screen (screen numbers from `docs/design.md`, Screen inventory):

| Screen | Strings |
|---|---|
| 1. Run bar | Title `Flashcards`; the source path, or `(no source file)`; buttons `Check`, `Sync`, `Sync (dry-run)`, `Start Anki`, `More…`; menu items `Export CSV` and `Mark imported` (disabled, tooltip `Use the CLI for now`), `Reformat old entries` (tooltip `Add the metadata lines old cards are missing`) |
| 1. Tabs | `Config`, `Decks <n>` (approved plus proposed), `Review <n>` (flagged), `Logs` |
| 2. Config | Cards `Source`, `Behaviour & logging`, `LLM API keys`. Labels `Source file`, `AnkiConnect URL`, `Taxonomy file` (hint `Shared categories & decks, read by all agents.`), `Unknown deck`, `Unknown category` (options `error — skip the card and report it`, `warn — import anyway, log a warning`), `Log level`, `Log file` (hint `Empty = stderr only.`), `Keys file`, `Anthropic`, `OpenAI`, `Gemini` (placeholder `paste a key to set or replace`); footer `Config: <path>`; buttons `Browse…`, `Save keys`, `Test connection`, `Reset to defaults`, `Save` / `Saved` |
| 3. Decks | Card `Approved decks <n>`: button `Suggest from source`, placeholder `New deck name, e.g. Statistics`, `Add`, row `Remove`. Card `Move cards between decks`: hint `Moves the Anki cards (scheduling stays intact) and rewrites the matching Markdown Deck: lines — pending cards included.`, labels `From deck`, `To deck` (hint `Approved decks only.`), buttons `Preview`, `Move <n> card(s)`, `Cancel`. Card `Proposed decks <n>`: hint `Suggested by agents; cards using them are held from Anki until you promote the deck.`, row `<deck> — proposed by <agent> on <date>`, `Promote`, `Reject`. Card `Categories <n>`: hint `Open list — agents may add to it directly.`, placeholder `New category, e.g. AI/ML` |
| 4. Review | Card `Flagged cards <n>`; editor labels `Q`, `A`, `Guidance for the LLM (optional)` (placeholder `e.g. expand the acronyms, keep one idea`); buttons `Save rewrite`, `Clear flag`, and the three buttons `Propose rewrite`, `Propose prereqs`, `Propose split`, all offered on every flagged card; drafts `Q (card <n>)`, `A`, `Deck`, `Remove`, `Add card`, `Cancel` |
| 5. Logs | Title `Logs`; buttons `Refresh`, `Copy`; filters `All`, `SKIP`, `ERROR` |

## Not built, deferred, and later

**Explicitly not needed.** Multi-user or hosted use, and with it sign-in. Note types other than Anki Basic, and media on cards. Reading or writing per-card FSRS state, which AnkiConnect does not expose. LLM repair the person did not start. Bulk review actions across many cards. Adopting Anki-only orphans into Markdown as they stand; only their replacements, written by R4, R9, R10 and V5, enter the notes file. Postponing a prereq card's original (`setDueDate`). Starting Anki on anything but macOS.

**Deliberately not built.**
- Subdeck hierarchy (plan item 2) and per-card priority tiers (plan item 3): parked until card volume makes them worth it.
- Export CSV and Mark imported in the web UI: the CLI covers them (E1 to E4).
- The `--category` filter in the web UI's Move cards panel: CLI only, by product decision.
- A raw Anki query for migrate, and an `--imported-only` migrate switch: the deck-plus-category slice covers the need.
- Opening the log in an editor, clearing the log, and a live log tail on the Logs tab, drawn in the 2026-08-04 design.
- Delete and a learning session on the web Review tab: decided 2026-12-15, both are offered in a Claude Code session only (V11, V12).
- Editing a flagged card's own Category or Deck on the Review tab: the editor holds Q and A only, because taxonomy edits belong to the Decks tab and the validator. The new cards of a replace are another matter: the drafts panel lets the person pick their Deck (R9, R10), and they keep the original's Category.

**Deferred, with the trigger that brings it back.**
- Subdeck hierarchy (item 2): when the cards per deck make topic decks worth it. It comes before item 3.
- Priority tiers (item 3): after item 2, and after the collection moves from SM-2 to FSRS. OPEN: decision D8, when to make that switch; it is a manual, collection-wide toggle in Anki.
- An enforced order for the metadata fields: if the drift in order ever stops being cosmetic. OPEN: decision D7; the parser accepts any order today.

**Sketched for later.**
- Item 2: one `Deck: Parent::Child` field replaces Category; the taxonomy becomes a tree of allowed paths; a new top-level deck is gated, a new leaf under an existing parent is open; every note is moved once with `changeDeck`, which keeps scheduling. Accepted costs: a heavier one-time migration, a departure from the few-decks-and-tags-for-topics practice, and one deck path per card.
- Item 3: a `Priority:` field (`core`, `useful`, `nice-to-know`) set at creation, driving the retention target per deck preset and the order in which new cards are introduced. Retention is set per deck preset, so per-card tiers need a subdeck per tier, which is why item 3 follows item 2. The only way to reorder new cards is to write a queue position into `due` with `setSpecificValueOfCard`, and only ever on new cards (`queue` 0), since writing `due` on a review card corrupts its schedule. Priority-based suspension and prerequisite links between cards stay out even then.
