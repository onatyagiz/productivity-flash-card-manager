# Design system — Flashcards Control Panel

Source of truth for the web UI's look and markup. Mirrored to the Claude Design
project **Flashcards Control Panel** (`08a04370-2d01-4d7b-b937-5ffe4efe2759`).

```
design/
  styles/app.css        the whole design system — tokens + components
  previews/*.html       component cards rendered in the Design System pane
```

## Rules

- `styles/app.css` is the only stylesheet. Previews link it; they never restyle a
  component inline. A preview that needs its own CSS is scaffolding only (`.dsc*`).
- Components use semantic tokens (`--accent`, `--err`, `--s3`), never raw hex or px.
  Dark mode then needs no component changes.
- Each preview's **first line** must be `<!-- @dsCard group="…" -->`. That comment is
  what builds the card index in the Design System pane.
- Groups in use: `Foundations`, `Run`, `Panels`, `Pages`.

## Sync

Edit here, then re-push with `DesignSync` (`finalize_plan` → `write_files`).
Hand-edits made inside Claude Design should be pulled back into this directory —
`design/` is what the app builds from.

## Relationship to the app

`src/flashcards/webui/static/` consumes this directory:

| design/ | ships as |
|---|---|
| `styles/app.css` | `webui/static/app.css` (verbatim) |
| `previews/07-full-page.html` | starting point for `webui/static/index.html` |
| other previews | reference only — not shipped |

The previews are static: they contain no `fetch` calls and no real state. Behaviour
lives in `webui/static/app.js`, written against the API table in
`docs/2026-08-04-settings-ui-plan.md` (Milestone 3b).

## Known gap

Plan line 110 asked for a **Browse** button next to `source_file`. A browser cannot
read a real filesystem path from `<input type="file">`, so the design uses a plain
text input with server-side "no such file" validation. A native picker would need a
platform-specific server call (`osascript` on macOS), tracked as optional polish.
