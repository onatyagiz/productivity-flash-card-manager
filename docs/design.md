# Design

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## Visual language

Locked 2026-08-04, when the Claude Design project was approved. A change here is a decision, made in conversation, then edited into `design/styles/app.css`.

The whole system is one stylesheet, `design/styles/app.css`: tokens first, then components. Components use semantic tokens only (`--accent`, `--err`, `--s3`), never raw hex or pixel values, so dark mode needs no component changes.

- **Colour.** A warm neutral page (`--bg`, `--surface`, `--surface-2`, `--border`, `--border-str`), dark text with a dimmed variant (`--text`, `--text-dim`), one terracotta accent (`--accent`, `--accent-hov`, `--accent-soft`, `--on-accent`), and three status colours, each with a soft background: `--ok` green, `--warn` amber, `--err` red. Light and dark sets switch on the system setting (`prefers-color-scheme`); nothing in the UI toggles it.
- **Type.** The system UI font at 14px, line height 1.5, for everything; a monospace stack (`--mono`) for file paths, questions in lists, the log pane and inputs that hold paths. Section headings 15px semibold; sub-headings 13px semibold, upper case, dimmed. Small text 11 to 12.5px for hints, counts and list metadata.
- **Spacing and shape.** Spacing scale `--s1` to `--s6`: 4, 8, 12, 16, 24, 32px. Radii `--r-sm` 4px, `--r` 6px, `--r-lg` 10px. One shadow, `--shadow`, for cards.
- **Components.** Run bar; buttons (default, `--primary`, `--ghost`, `--danger`, `--sm`); spinner; status banner (neutral, `--ok`, `--warn`, `--err`; a title and a monospace detail); tabs with a count badge; panel, card, `stack` and `row` layouts; form field with label, hint and error, input (plain, monospace, invalid), select; deck list and deck row; badge (`--warn`, `--err`); segmented control and filter bar; drop-down menu built on `details`; log pane with line kinds (`skip`, `error`, `ok`, `hint`); suggestion list; review list and row (selected state); draft list and draft card; empty state.
- **Icons.** None. Buttons are text. The only glyphs are `…` (an action in progress, or a button that opens something), `·` (a separator in list metadata), `→` and `⚠` (in migrate results).
- **Confirmation.** Irreversible or destructive actions ask with the browser's own confirm dialog (`docs/frontend.md`, Surfacing patterns), except the replaces on the Review tab, which ask none (decided 2026-12-14). The 2026-08-04 previews drew confirms as inline banners; the build uses the native dialog.

Design groups, each preview's first line `<!-- @dsCard group="…" -->`: `Foundations`, `Run`, `Panels`, `Pages`.

## Screen inventory

One page, a run bar and four tabs. Status has two parts: whether a design exists and is approved, and whether the screen is built. Every screen is built and shipped.

| # | Screen | Design | Preview | Built |
|---|---|---|---|---|
| 1 | Run bar, tabs, status banner and More… menu: the frame on every tab | Locked | `02-run-bar.html`, `03-status-banner.html`, `07-full-page.html` | Shipped |
| 2 | Config tab: Source, Behaviour & logging, LLM API keys | Locked for Source and Behaviour & logging; for the Taxonomy file field, Unknown category and the LLM API keys card, the shipped screen is the reference | `04-config-form.html`, which lacks those three parts | Shipped |
| 3 | Decks tab: Approved decks with Suggest, Move cards between decks, Proposed decks, Categories | The shipped screen is the reference | `05-decks-panel.html`, which draws the earlier single deck-allowlist panel the taxonomy replaced | Shipped |
| 4 | Review tab: flagged list, Q/A editor with Save rewrite, Clear flag and the three buttons Propose rewrite, Propose prereqs and Propose split, drafts panel with Q, A and Deck per draft | The shipped screen is the reference, less the filter chips and the classify buttons, which go (decided 2026-12-14: flags carry no class) | none | Shipped with the filter chips and classify buttons; F-008 removes them and adds the two Propose buttons, and removes the drafts' Category input (decided 2026-12-14) |
| 5 | Logs tab | Locked | `06-logs-panel.html` | Shipped |
| – | macOS file dialog, browser confirm, Terminal window of the Desktop app; the Claude Code session of `/flashcard-review-flagged` (F-008), which is a chat, not a screen | Out of scope: system surfaces | – | – |

Where the build and a locked design differ:

- **1.** The More… menu ships `Export CSV` and `Mark imported` disabled and `Reformat old entries` enabled; the preview's `Migrate…` item moved to screen 3. The tabs gained Review.
- **2.** Ships a Browse… button beside the source, taxonomy, log and keys paths (the native macOS dialog, `docs/product.md`, U5); the design's plain text input predates it.
- **4.** The three Propose buttons sit in one `row` with the model picker, plain `btn`s like the one Propose button they replace. The change needs no new class or token, and neither `app.css` changes.
- **5.** Ships `Refresh`, `Copy` and the three filters. The preview's `Open in editor`, `Clear log` and run-output section are not built (`docs/product.md`, Not built, deferred, and later); run output shows in the banner instead.

Screens shipped ahead of a design (2 in part, 3 and 4) take the shipped screen as their design reference, decided 2026-12-06: where a preview and the shipped screen differ, the shipped screen wins, and the preview is redrawn from it rather than the screen designed afresh (F-007). Until a screen's preview is redrawn, a change to it is checked against the running page and the tokens above. Screen 4's styles were added only to the shipped stylesheet, `src/flashcards/webui/static/app.css`, so it does not yet match `design/styles/app.css` as `CLAUDE.md`, Stack, requires (`docs/tasks.md`, Corrections to apply, C7).

## Reading the designs

The source is `design/`, mirrored to the Claude Design project **Flashcards Control Panel** (`08a04370-2d01-4d7b-b937-5ffe4efe2759`). `design/` is what the app builds from: edit there and push to Claude Design; a hand edit made in Claude Design is pulled back into `design/`.

- `design/styles/app.css` ships verbatim as `src/flashcards/webui/static/app.css`.
- `design/previews/07-full-page.html` was the starting point of `index.html`; the other previews are reference only and do not ship.
- Previews are static HTML that link the one stylesheet: no `fetch`, no state. Behaviour lives in `app.js` (`docs/frontend.md`).

To read a design without flooding the context: read a preview's first line and `<title>` to know what it shows, then search it for the class or label in question rather than reading the whole file. Open a preview in a browser, or in the Claude Design project, to see it.

A built screen is checked against its preview and the tokens above, not against memory. A preview that needs scaffolding CSS keeps it under `.dsc*` and never restyles a component inline.
