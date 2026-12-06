---
id: F-004
title: Chat capture from claude.ai
stage: 4
gate: human_test
depends_on: F-001
gate_passed:
---

## Why
From `docs/development-plan.md`, item 1: "harvest concept flashcards from past claude.ai conversations (mobile included) into the Markdown master file". The Anki import always runs on the Mac, so a cloud or mobile flow "only needs to deliver Markdown card blocks somewhere the Mac can read". Harvest sessions only create inbox files, and a local `flashcards inbox-merge` does the rest. "The merge tooling is ordinary parser/writeback work; all the risk lives in claude.ai platform capabilities", which manual checks T1 to T7 retire (`docs/qa.md`, Manual checks). T8, the personal repo's GitHub remote, is in place (`docs/release.md`, Accounts). The transport D4, the cadence D5 and the dedupe rule D6 block F-004-B2, B3 and R1; the merge itself, F-004-B1, needs none of them. If T9 shows the claude.ai chat app can append in place, the desktop side of this item collapses into F-002, and only the mobile and laptop-closed cases need the inbox. The merge validates and appends exactly as the paste inbox does, so F-004-B1 builds on F-003-B1. That is a task edge only: stage 3 comes first either way. The cases and copy for the merge are not yet in `docs/product.md`, Cases. They are written there before any row starts. Proposed gate human_test: it merges harvested cards into the live notes file.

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
| F-004-B1 | Merge inbox files into the source file | Backend | F-003-B1 | not started | `flashcards inbox-merge` over a directory of inbox files appends each file's valid blocks to the source file as pending blocks, reports each invalid block with its file and line and does not append it, archives each processed file so a second run appends nothing, and leaves the source file's other lines byte-identical | | product.md, Scope: build only this |
| F-004-B2 | Dedupe harvested cards | Backend | F-004-B1 | not started | A harvested card whose question matches one already in the source file, or one merged earlier in the same run, by the rule D6 settles, is reported and not appended | | product.md, Scope: build only this (OPEN D6) |
| F-004-B3 | Read the inbox from its transport | Backend | F-004-B1 | not started | `inbox-merge` reads the inbox at the location D4 settles (a Drive folder, or `inbox/` in the personal repo after a pull, G3) and commits after writing when the source file is in the personal repo (G7) | | product.md, Scope: build only this (OPEN D4) |
| F-004-R1 | Harvest prompt and its cadence | Release | F-004-B3 | not started | A harvest session started with the harvest prompt, at the cadence D5 settles, creates one inbox file at the D4 location, and `flashcards inbox-merge` merges it with no reject; checked by hand | | release.md, Operations (OPEN D4, D5) |
