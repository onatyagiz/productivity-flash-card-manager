---
id: F-004
title: Chat capture from claude.ai
stage: 4
gate: human_test
depends_on: F-001, F-006
gate_passed:
---

## Why
Harvest concept flashcards from past claude.ai conversations, mobile included, into the notes file. AnkiConnect is a local API, so the Anki import always runs on the Mac: a cloud or mobile flow only needs to deliver card blocks somewhere the Mac can read, and the existing sync does the rest. The merge is ordinary parser and write-back work; all the risk lives in the claude.ai platform's capabilities, which manual checks T1 to T7 retire (`docs/qa.md`, Manual checks). T8, the personal repo's GitHub remote, is in place (`docs/release.md`, Accounts). This sketch comes from the former development plan, item 1.

Settled in the 2026-08 research: capture is retrospective, a periodic session that searches past chats and drafts cards (no per-chat setup, it works from the phone, and a week's distance filters out what was already absorbed; chats inside a claude.ai Project are searchable only from a session in that Project). The card format does not change. There is no CLAUDE.md on mobile; the nearest equivalents are Remote Control (the phone drives a Mac session), Claude Code on the web (which reads a committed CLAUDE.md), and project instructions in the chat app.

Two transports, D4. (A) A Google Drive inbox. When researched, the claude.ai Drive connector's only write was `create_file` (no update, append, delete, move or rename, and a duplicate name creates a duplicate file), every Drive write needed an approval tap, and Cowork could edit an existing file only while Drive for Desktop synced it locally, with the Mac awake. Hence the inbox pattern: a harvest session only creates `Flashcards/inbox/<timestamp>.md`, and the local merge does the rest. Two reported bugs are rechecked in T5 and T6: scheduled-task sandboxes could not see the Drive folder, and "Always allow" did not persist across scheduled runs; whether scheduled tasks run locally or in the cloud was also unknown. (B) An `inbox/` directory in the personal repo (`onatyagiz/productivity-personal-notes`), read after the usual pull (G3). Claude Code on the web can commit to GitHub; whether a plain claude.ai or Cowork session can is T7, and a pass favours B: versioned, no duplicate-name problem, and the tool already pulls before every run. On 2026-09-05 the Drive connector in Claude Code listed `update_file` beside `create_file`, so editing in place may now work; T9 tests it from the chat app (F-002). If it does, the desktop side of this feature collapses into F-002, and only the mobile and laptop-closed cases need the inbox.

Build sketch: a local `flashcards inbox-merge` globs the inbox, parses and validates each file, dedupes against the notes file by the rule D6 settles, appends the survivors as pending blocks, and archives each processed file; the next sync imports them. A harvest prompt, or a project instruction, on the claude.ai side starts each session at the cadence D5 settles.

The transport D4, the cadence D5 and the dedupe rule D6 block F-004-B2, B3 and R1. The merge itself, F-004-B1, needs none of them; with several source files (F-002) its append target is D18. The merge validates and appends exactly as the paste inbox does, so F-004-B1 builds on F-006-B1; that is a task edge only, since stage 2 comes first either way. The cases and copy for the merge are not yet in `docs/product.md`, Cases; they are written there before any row starts. Proposed gate human_test: it merges harvested cards into the live notes file.

## Acceptance criteria
1. Each inbox file's valid card blocks are appended to the source file as pending blocks; its invalid blocks are reported with the file name and line number and not appended; proved by a test.
2. A processed inbox file is archived, so a second `inbox-merge` appends nothing; proved by a test.
3. A harvested card whose question is already in the source file is not appended again, by the rule D6 settles; proved by a test once D6 closes.
4. The merge reads the inbox where D4 puts it, after a pull when that is the personal repo (G3); proved by a test once D4 closes.
5. After a merge, the next `sync` imports the merged cards as it imports any pending card; proved by a test.
6. By hand, for the person's gate: a harvest session started with the harvest prompt, at the cadence D5 settles, creates an inbox file from the phone or the web, and one `inbox-merge` then `sync` on the Mac brings its cards into Anki.

## Tasks
| ID | Task | Role | Depends on | Status | Done when | Test | Spec |
|---|---|---|---|---|---|---|---|
| F-004-B1 | Merge inbox files into the source file | Backend | F-006-B1 | not started | `flashcards inbox-merge` over a directory of inbox files appends each file's valid blocks to the source file as pending blocks (with several source files, to the file D18 names), reports each invalid block with its file and line and does not append it, archives each processed file so a second run appends nothing, and leaves the source file's other lines byte-identical | | product.md, Scope: build only this |
| F-004-B2 | Dedupe harvested cards | Backend | F-004-B1 | not started | A harvested card whose question matches one already in the source file, or one merged earlier in the same run, by the rule D6 settles, is reported and not appended | | product.md, Scope: build only this (OPEN D6) |
| F-004-B3 | Read the inbox from its transport | Backend | F-004-B1 | not started | `inbox-merge` reads the inbox at the location D4 settles (a Drive folder, or `inbox/` in the personal repo after a pull, G3) and commits after writing when the source file is in the personal repo (G7) | | product.md, Scope: build only this (OPEN D4) |
| F-004-R1 | Harvest prompt and its cadence | Release | F-004-B3 | not started | A harvest session started with the harvest prompt, at the cadence D5 settles, creates one inbox file at the D4 location, and `flashcards inbox-merge` merges it with no reject; checked by hand | | release.md, Operations (OPEN D4, D5) |
