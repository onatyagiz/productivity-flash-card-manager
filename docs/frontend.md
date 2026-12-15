# Frontend

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## What this document covers

The client is the web control panel: one page served by `flashcards ui`. `docs/design.md` owns what it looks like and numbers its screens; `docs/product.md` owns what it does and every string it shows. This document holds how the page is built, how a person moves through it, and where each case surfaces. The CLI has no client beyond its printed output, which `docs/product.md` specifies case by case, with one exception: the `/flashcard-review-flagged` skill (F-008), a Claude Code session that drives the `flashcards review` commands. Its flow is below; its cases are `docs/product.md`, V1 to V12; where it lives and how it is linked is `docs/release.md`, F8.

## Stack on the client

The stack is closed in `CLAUDE.md`, Stack (stdlib `http.server`, static HTML, CSS and vanilla JavaScript, no framework, no build step). Within it:

- **Files.** `src/flashcards/webui/static/index.html` (all markup, every panel present from the start), `app.js` (one strict-mode IIFE), `app.css` (the design system, verbatim from `design/`).
- **Routing.** None. Tabs show and hide their panel with the `hidden` attribute; the URL never changes.
- **Styling.** Only the classes and tokens of `docs/design.md`, Visual language. No inline styles beyond layout one-offs already in `index.html`.
- **State.** One in-memory `state` object: the saved config, the dirty flag, the busy flag, the active log filter, the loaded review cards, the selected card and its original Front, the open drafts, the approved decks. The server is the source of truth: after every action the affected payload is fetched again rather than patched locally.
- **Server.** `webui/server.py` holds no flashcard logic: it translates HTTP into the same settings and command calls the CLI makes, so the page and the CLI behave alike. A rule from the 2026-08-04 settings UI design.
- **Server calls.** Same-origin JSON through one `api()` helper; a non-2xx reply becomes an error carrying the body's `error` text. Long jobs start with `POST /api/run/<command>` and are followed by polling `GET /api/run/status` every 400 ms until the job is no longer busy.

## The navigation model

The run bar (screen 1) stays at the top of every tab. Below it, four tabs: Config (2), Decks (3), Review (4), Logs (5). The More… menu in the run bar closes itself when an item is chosen, so it does not cover the banner.

Cold open: the page opens on Config. It then loads, in this order, the config, the API-key status, decks, categories, the Move cards deck lists, the flagged cards, and the log. The first failure stops the rest and shows U8. The Review tab fetches its list again on every switch to it.

Nothing is modal except the browser's confirm dialog. The one dismiss pattern is **Cancel hides the inline sub-panel**: the migrate preview and the drafts panel close with their Cancel button, and also when their inputs change. The status banner has no close; the next banner replaces it.

## Surfacing patterns

- **Banner.** The status banner under the tabs: a title and a monospace detail, styled neutral, ok, warn or err. Every action's result and every server error lands here, with the server's message as the detail.
- **Inline hint.** A hint line under the control that caused it, for results that belong to one control: Propose, Test connection, key status, the suggestion box, the migrate summary and warnings.
- **Panel swap.** A panel that needs Anki replaces its form with the error message and a Start Anki button when AnkiConnect does not answer.
- **Confirm.** The browser's confirm dialog before removing or rejecting a deck or category, and before a run with unsaved config. The replaces on the Review tab, though irreversible, ask none (decided 2026-12-14, `docs/product.md`, Review of flagged cards).
- **Disabled control.** A control that cannot act yet is disabled rather than refused afterwards: Save while clean, Preview while the decks are equal or empty, Accept while a draft is incomplete, the run buttons while a job runs.
- **Run output.** What a run job logs, shown as the banner's detail and kept in the log file for the Logs tab. CLI runs print the same lines to stderr.

## Failure case surfacing

Case IDs and copy are in `docs/product.md`, Cases.

| Case | Where | Pattern |
|---|---|---|
| P1–P10, S1–S9, S12 | Check, Sync, Sync (dry-run) in the run bar | Run output; banner kind per U1 |
| X2 | Run output; the proposed deck's row on screen 3 shows `<n> card(s) held` | Run output, badge |
| X8 | Page load (Decks data); inside a run, its own copy, exit 2 (U3) | Banner (U8); run output |
| X9 | Check and Sync in the run bar | Run output |
| X10, X11, X14 | Screen 3, after the action | Banner |
| X12, X13 | Screen 3: confirm first, then the result | Confirm, banner. A failed Remove of an approved deck, and a failed Add from the suggestion box (X11), show their failure banner with the server's message as the detail |
| X15 | Screen 3, suggestion box | Inline hint |
| X16 | Screen 3, the empty list | Empty-state row |
| S10 | Start Anki in the run bar; first line of every UI sync | Run output |
| S11, E1–E4, N2, N3, M3–M7 on the CLI, C3, C5, L9 on the CLI, U7 | Terminal only | – |
| N1 | Reformat old entries in More… | Run output (the diff) |
| M1, M6, M7 | Screen 3, under Preview | Inline hint |
| M2, M4, M5, M9 | Screen 3 | Banner (`Cards moved`, `Preview failed`, `Migration failed`) |
| M3 | Screen 3, Preview | Disabled control |
| M8 | Screen 3, Move cards panel | Panel swap |
| R1 | Screen 4 list, tab badge | – |
| R2 | Screen 4 | Panel swap |
| R3 | Removed 2026-12-14; nothing on the page reaches it | – |
| R4–R7, R9, R10 | Screen 4, after the action | Banner, with no confirm before the delete; R9 and R10 Accept is a disabled control until every draft has Q, A and Deck |
| R9, no draft keeps the question | Screen 4, drafts panel | Inline hint |
| R4 orphan | Screen 4, under the editor | Inline hint |
| R8 | Not reachable from the page | – |
| L1–L7 from Propose | Screen 4, under Propose | Inline hint |
| L4–L7 from Test connection, L9 | Screen 2, under Test connection | Inline hint |
| L8 | Screen 2, key status and hint; result | Inline hint, banner |
| G3–G7 inside a run | Run output; G4, G5 and G6 show their own copy and the run exits 2, as on the CLI (U3) | Run output |
| G4–G6 from a taxonomy, migrate or review action | The action's failure banner | Banner |
| C1, C2 | Inside a run; the suggestion box; the Review panel (shown with Start Anki, though Anki is not the problem) | Run output, inline hint, panel swap |
| C4, C6 | Screen 2, Save | Banner (`Save failed`, `Config saved`); Save is a disabled control while clean |
| U1–U3 | Run bar | Banner, run output |
| U4 | Any run with unsaved config | Confirm |
| U5 | Screen 2, Browse… | Banner on failure; cancel is silent |
| U6 | Screen 5 log pane | Inline message in the pane |
| U8, U9 | Any | Banner |
| V1, V3, V4, V9, V12 | The Claude Code session of `/flashcard-review-flagged`, in its chat; never on the page | Chat |
| V2, V5–V8, V11 | The `flashcards review` commands: the result as JSON on stdout, failures and INFO lines on stderr and in the log; the session reads them | Terminal |
| V10 | Nowhere: not refused | – |

## The flows

Screens are named by their number in `docs/design.md`, Screen inventory.

### Run a command
1. On any screen, press Check, Sync, Sync (dry-run), Start Anki, or Reformat old entries under More… (screen 1).
2. With unsaved config, confirm (U4): OK saves then runs, Cancel stays.
3. The run buttons disable; the banner shows `Running…`, then the last three output lines while polling.
4. The final banner follows U1. The log (5), decks (3), Move cards lists (3) and flagged list (4) are fetched again.

### Edit and save the config
1. Screen 2. Any edit marks the form unsaved and turns `Saved` into `Save`.
2. Browse… opens the macOS file dialog for that path (U5).
3. Save validates on the server (C4) and shows `Config saved`, or `Save failed` with the reason.
4. Reset to defaults fills the form with the defaults, unsaved.

### Set and test the LLM API keys
1. Screen 2, LLM API keys card. Paste a key into a provider field.
2. Save keys: the fields clear, the status shows `set (…<last 4>)` (L8).
3. Test connection: the default model replies under the button (L9).

### Manage decks and categories
1. Screen 3. Add or Remove an approved deck (X11, X12), or Suggest from source and Add a suggestion (X15).
2. Promote or Reject a proposed deck (X10, X13).
3. Add or Remove a category (X14).
4. After each, the lists and the Decks tab count (approved plus proposed) are fetched again.

### Move cards between decks
1. Screen 3, Move cards between decks. From lists Anki's decks; To lists approved decks only.
2. Preview (M1) shows the counts and any warnings; the apply button is labelled `Move <n> card(s)`.
3. Changing either deck, or Cancel, hides the preview.
4. Move applies (M2) and shows `Cards moved`; decks, the deck lists and the log are fetched again.

### Review a flagged card
1. Screen 4. Select a row; the list has no filter. The editor loads its Q and A, clears the guidance, closes any drafts.
2. Propose rewrite, Propose prereqs and Propose split are offered on every flagged card, whatever its flag (decided 2026-12-14, `docs/product.md`, Review of flagged cards). While a proposal is pending the three are disabled, and the one pressed reads `Proposing…` (L1).
3. Rewrite path: Propose rewrite fills the editor (L1); edit; Save rewrite, which replaces the card with no confirm (R4).
4. Prereq and split paths: Propose prereqs or Propose split opens the drafts panel of that kind (L2), replacing any drafts already open; edit a draft's Q, A and Deck, add or remove drafts, with no Category input since every draft keeps the original's; Accept, with no confirm (R9, R10). The prerequisite panel says when no draft keeps the original's question (R9).
5. Clear flag (R6) at any point.
6. After a save, accept or clear, the editor closes and the list is fetched again.

### Review flagged cards in a Claude Code session
1. In a Claude Code session, in VS Code or the Terminal, the person types `/flashcard-review-flagged`, or asks for it in their own words (V1). The session runs `flashcards review list --json` (V2) and says how many cards are flagged.
2. Deck first (V1, decided 2026-12-15): the session shows the decks that hold flagged cards, each with its count, in a numbered menu, one line per deck in the order of `decks`, and asks which to review first; the person answers with the number or the name. It runs `flashcards review list --json --deck '<deck>'`, the name quoted as V2 says, which gives that deck's cards newest first (V2).
3. For each card of that deck in turn, the session shows it and the six numbered choices, `1. Replace` to `6. Skip`, and the person answers with a number or a name (V3).
4. Learning session (V12, decided 2026-12-15): Claude teaches the card's concept in the chat, a step at a time, checking after each that the person follows. It never changes the flagged card and runs no `flashcards review` command; a concept question asked in it adds a concept card as the person's standing instruction says. When the person follows or stops it, the session offers the other five choices for the same card, with their numbers, 4 left out, and goes on from step 5, 6 or 7.
5. Replace and Add prerequisites: the session shows the drafts in full; the person asks for changes or gives the OK (V4). For Add prerequisites it first says that the original will be deleted, and whether a draft keeps its question (V6). On the OK it runs `flashcards review replace` (V5, V6), passing one JSON object through a quoted heredoc (V8), and reports the result.
6. Delete (V11, decided 2026-12-15): the session says that the card and its review history will be deleted and that nothing replaces it, then asks for the OK. On the OK it runs `flashcards review delete`, passing `card_id` and `old_front` through a quoted heredoc (V8), and reports the result.
7. Clear flag runs `flashcards review clear-flag` (V7). Skip runs nothing.
8. A failure is shown as printed, and the session waits for the person before the next card (V9).
9. When the deck's cards are done, or the person moves on, the session runs `flashcards review list --json` again and asks which deck next, among the decks still holding flagged cards, skipped ones included (V1); it ends when the person stops or no card is left flagged. The Review tab shows the changes on its next fetch; it offers neither Delete nor a learning session.

### Read the log
1. Screen 5. Pick All, SKIP or ERROR; Refresh fetches again; Copy puts the pane on the clipboard (U6).

## Permissions and platform requirements

No camera, notifications, sign-in or store purpose strings: the tool is not distributed through a store (`docs/release.md`, Store rules that are build requirements).

- The page runs in any current browser on the same Mac, at `http://127.0.0.1:<port>/`. Copy uses the clipboard API, which the browser allows on the loopback address.
- Browse… and Start Anki need macOS: the server runs `osascript` and `open -a Anki` (U5, S10). Elsewhere they fail with their copy.
- The Desktop app drives Terminal through AppleScript; first launch may need the Gatekeeper approval in `docs/release.md`, F5.

## Tests

- `tests/test_webui_static.py` reads `index.html`, `app.js` and `app.css` as text and asserts structure and wiring: every tab targets a panel and only the selected one starts visible; `hidden` outranks the layout classes; every run button names a command the server accepts; the Move cards, Review, drafts and key elements exist and start in the right state; `app.js` calls each endpoint; no Review action asks for confirmation; the drafts panel has no Category input; key inputs are password fields.
- The server behind each screen is asserted over HTTP in `tests/test_webui_api.py`, `tests/test_webui_migrate.py` and `tests/test_webui_review.py` (`docs/backend.md`, Tests).
- No JavaScript runs in the suite: there is no browser and no JS test runner. What `app.js` renders, the banners and the copy it builds are checked by hand (the rows marked "by hand" in `docs/qa.md`, The cases as a checklist).
- A screen change starts with its static assertions, written from its design and its cases before the markup or script changes. Copy is asserted as written in `docs/product.md` wherever a test touches it.
- `tests/test_review_skill.py` reads the `/flashcard-review-flagged` skill file as text and asserts its frontmatter, its six choices and its rule lines, and that every command it gives is a `flashcards review` command (F-008). No Claude Code session runs in the suite: how a session goes, one card at a time with an OK before each write and a learning session that leaves the flagged card unchanged, is checked by hand, in F-008's gate (`docs/qa.md`, The cases as a checklist).

## Stage notes

Frontend rows live in the feature files: stage 1, F-008 and F-005; stage 2, F-002 and F-006.
