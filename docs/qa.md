# Testing

<!-- template:doc-rules -->
*Two rules for this document. Facts have one home: cite another document by name and ID rather than restating it. No open lists live here: status and next steps belong in `docs/tasks.md`, and an OPEN marker sits inline where its topic is.*
<!-- /template:doc-rules -->

## How work is checked

The cycle is `CLAUDE.md`, Working conventions; the commands are `CLAUDE.md`, Stack. What is specific to this project:

- **Framework.** pytest, the only dev dependency. Tests live in `tests/`, one file per module; `docs/backend.md`, Tests, maps the files to the case groups and describes the fakes, and `docs/frontend.md`, Tests, covers the page.
- **No live systems.** No test touches the live Anki collection, the live notes file, the live taxonomy, the network or the real config. AnkiConnect is the fake client in `tests/conftest.py`; files and git repositories are temporary; LLM replies are canned.
- **No JavaScript runs.** What the page renders and the banners it builds are checked by hand, in the rows marked "by hand" below.
- **Evidence that a Done when line holds:** the named test, seen failing for the expected reason and then passing; then the whole suite passing with the test command; then the pre-commit hook passing on the commit. A behaviour checked by hand names the steps and what was seen. The evaluator reports this evidence and fixes nothing.
- **Baseline.** At the conversion on 2026-12-06 the suite held 470 tests, all passing.

## Gates

Stages are set in `docs/tasks.md`, Stages, and each feature's gate in its feature file under `docs/features/`. These hold for every commit, whatever the stage:

- The test command passes.
- The pre-commit hook (`.githooks/pre-commit`) passes: it validates the feature files and the generated index, then runs the test command read from `CLAUDE.md`, Stack. It is never bypassed.
- The guard hook (`.claude/hooks/guard-bash.sh`) refuses commits on `main`, `--no-verify` on commit, push and merge, and every `git config` or `git -c` command that names `core.hooksPath`, reads included. The hooks path is therefore checked with `git rev-parse --git-path hooks` (F-001-T3).
- The implementer's own hook refuses edits under `docs/`.

## Sample data

All in `tests/conftest.py`, used only in pytest's temporary directories:

- **`VALID_MD`** (fixture `valid_md`): three cards. A pending card (Git, Software Engineering), an imported card (Git, Software Engineering, imported 2026-07-30), and a pending card with a two-line answer (Cognition, Psychology).
- **`taxonomy`**: categories `Git`, `Cognition`, `Data Engineering`; approved decks `Software Engineering`, `Psychology`; proposed deck `Philosophy`, added 2026-08-07 by `cursor`.
- **`taxonomy_toml(...)`**: renders a taxonomy file for tests that need one on disk.
- **`config`**: the built-in defaults.
- **`FakeAnkiClient(...)`**: decks, fronts to fail, fronts to report as duplicates, an unreachable switch, and a card store (card id, note id, front, back, deck, queue, type, tags, flags).

For a check by hand, a card block in the format of `docs/backend.md`, The data model, appended to a scratch copy of the source file, with a scratch deck in Anki. Hand checks that write never use the live notes file or a real deck the person studies.

## The cases as a checklist

Every case in `docs/product.md`, Cases. Tests are named `file::test`; a file alone means the tests in it named for the case.

| Case | Exercised by | Expected |
|---|---|---|
| P1 | `test_parser.py::test_header_is_ignored` | No card from the header |
| P2 | Not covered by a test | `check` exits 1 with the copy; sync and export skip the card wherever the stray line sits, after the last field included (C8) |
| P3 | `test_parser.py::test_empty_question_reported` | Parse issue with the copy |
| P4 | `test_parser.py::test_missing_answer_reported`, `test_validator.py::test_missing_answer_is_error` | Both messages |
| P5 | `test_validator.py::test_missing_category_is_error` | Error with the copy |
| P6 | `test_validator.py::test_missing_deck_is_error`, `test_reformat.py::test_never_invents_a_deck` | Error; reformat leaves the deck blank |
| P7 | `test_validator.py::test_duplicate_questions_warn` | Warning, not an error |
| P8 | `test_parser.py::test_multiline_answer_joined` | Lines joined with spaces |
| P9 | `test_parser.py::test_card_without_imported_line_is_pending`, `test_writeback.py::test_inserts_line_when_missing` | Pending; line inserted at the block end |
| P10 | `test_check.py` | Counts line; exit 1 on errors; file unchanged |
| X1 | `test_validator.py::test_approved_deck_accepted` | Importable |
| X2 | `test_validator.py::test_partition_holds_proposed_deck`, `test_sync.py::test_proposed_deck_card_held_back`, `test_sync.py::test_held_summary_and_loud_report`, `test_webui_api.py::test_get_decks_counts_held_cards` | Not imported; HELD lines; count on the deck |
| X3 | `test_validator.py::test_partition_hard_errors_win_over_held` | Skipped, not held |
| X4 | `test_validator.py::test_unknown_deck_error_mode`, `test_sync.py::test_unknown_deck_is_skipped_others_still_sync` | Skipped; others import |
| X5 | `test_validator.py::test_unknown_deck_warn_mode` | Warning; importable |
| X6 | `test_validator.py::test_unknown_category_error_mode` | Error with the copy |
| X7 | `test_validator.py::test_unknown_category_warn_mode` | Warning; importable |
| X8 | `test_taxonomy.py` (missing file, invalid TOML, missing lists) | Each message |
| X9 | `test_taxonomy.py::test_malformed_proposed_entry_warned_and_ignored` | Entry ignored; warning collected; `check` and `sync` log it as a WARNING, exit code unaffected (C14) |
| X10 | `test_settings_decks.py::test_add_promotes_a_proposed_deck`, `test_cli_settings.py::test_decks_add_promotes_a_proposed_deck`, `test_webui_api.py::test_post_decks_promotes_a_proposed_deck`, `test_cli_settings.py::test_adding_a_deck_unblocks_a_previously_skipped_card` | Moved to approved; the card imports next run |
| X11 | `test_settings_decks.py` (add), `test_cli_settings.py::test_decks_add_*`, `test_webui_api.py::test_post_decks_*` | Added; duplicate refused (409); empty refused |
| X12 | `test_settings_decks.py` (remove), `test_cli_settings.py::test_decks_remove_*`, `test_webui_api.py::test_delete_*deck*` | Removed; unknown refused (404); a failed remove shows `Could not remove deck` (C3) |
| X13 | `test_settings_decks.py::test_reject_*`, `test_webui_api.py::test_delete_proposed_deck_rejects_it`, `test_webui_api.py::test_delete_unknown_proposed_deck_returns_404` | Entry removed; unknown refused; the confirm carries the X13 copy (C12) |
| X14 | `test_settings_decks.py` (categories), `test_webui_api.py` (categories) | Added, removed; duplicate 409; unknown 404 |
| X15 | `test_settings_decks.py::test_suggest_*`, `test_cli_settings.py::test_decks_suggest_*`, `test_webui_api.py::test_get_decks_suggest_returns_unknown_pending` | Unknown decks only, most-used first, typo hint |
| X16 | `test_cli_settings.py::test_decks_list_reports_an_empty_approved_list`; UI by hand | The copy |
| S1 | `test_sync.py::test_no_pending_cards_is_noop`, `test_sync.py::test_second_sync_is_idempotent` | Nothing added or written |
| S2 | `test_sync.py::test_all_invalid_pending_imports_nothing`, `test_sync.py::test_only_held_cards_imports_nothing` | No Anki call |
| S3 | `test_sync.py::test_unknown_deck_is_skipped_others_still_sync`, `test_sync.py::test_skip_reasons_written_to_log_file` | SKIP lines in the log file |
| S4 | `test_sync.py::test_dry_run_no_adds_no_writes` | No add, no write |
| S5 | `test_sync.py::test_creates_missing_allowlisted_deck` | Deck created |
| S6 | `test_sync.py::test_duplicate_in_anki_skipped_and_marked` | Skipped and marked imported |
| S7 | `test_sync.py::test_partial_failure_marks_only_successes` | Failed card stays pending |
| S8 | `test_sync.py::test_pending_cards_added_with_fields` | Fields, deck and tag as specified; dates written |
| S9 | `test_sync.py::test_anki_unreachable_no_file_write`, `test_anki_client.py::test_fake_unreachable_raises_everywhere` | File untouched |
| S10 | `test_settings_anki.py`, `test_webui_api.py::test_sync_starts_anki_before_importing` | Each message; never hangs past the timeout |
| S11 | By hand: quit Anki, run the script, then run it again | Starts and reports ready; then reports already running |
| S12 | Not covered by a test; follows from S6 | – |
| E1 | `test_csv_export.py` | Header and rows; source unchanged |
| E2 | `test_csv_export.py::test_empty_pending_set`, `test_csv_export.py::test_only_invalid_pending_writes_header_only` | Header only |
| E3 | `test_mark_imported.py` (from CSV, absent, unknown, idempotent, default date) | Only matched pending cards marked |
| E4 | `test_mark_imported.py`, F-005-B5's tests (a new three-card test, and the former `test_without_csv_marks_all_pending` reworked into the corrected E4) | Importable pending cards marked; invalid and held cards left pending (C9) |
| N1 | `test_reformat.py`, `test_webui_api.py::test_reformat_*` | Missing lines added, nothing else changed; diff in the run output |
| N2 | `test_card_format.py::test_unknown_format_names_the_alternatives`, `test_card_format.py::test_rejects_names_that_escape_the_formats_directory` | Each message |
| N3 | `test_category_cleanup.py` | Dry run writes nothing; second run changes nothing |
| M1 | `test_deck_migration.py::test_plan_selects_moves_and_rewrites`, `::test_plan_category_filter_narrows_md_side`, `::test_plan_counts_queue_states`, `test_cli_migrate.py::test_dry_run_is_default_and_changes_nothing`, `test_webui_migrate.py::test_plan_returns_counts_and_changes_nothing` | Counts; nothing changed |
| M2 | `test_cli_migrate.py::test_apply_moves_rewrites_and_commits`, `test_webui_migrate.py::test_apply_moves_rewrites_commits_and_refreshes`, `test_writeback.py::test_set_deck_*` | One batch; Deck lines rewritten; committed |
| M3 | `test_deck_migration.py::test_plan_rejects_same_deck`, `test_cli_migrate.py::test_same_deck_is_user_error` | Refused, exit 2 |
| M4 | `test_deck_migration.py::test_plan_rejects_proposed_target_with_promotion_hint`, `::test_plan_rejects_unknown_target`, `test_cli_migrate.py::test_unapproved_target_is_user_error`, `test_webui_migrate.py::test_plan_rejects_bad_targets` | Refused with the hint |
| M5 | `test_deck_migration.py::test_plan_rejects_empty_selection` | Refused |
| M6 | `test_deck_migration.py::test_plan_excludes_cards_parked_in_filtered_decks` | Left out |
| M7 | `test_deck_migration.py::test_plan_reports_discrepancies_without_blocking` | Counted, not blocking; the UI line has no "details in Logs" (C13) |
| M8 | `test_webui_migrate.py::test_get_migrate_decks_unreachable_anki_is_502`, `test_webui_static.py::test_anki_down_state_offers_start_anki`, `test_cli_migrate.py::test_unreachable_anki_exits_1` | 502 with the hint; panel swap; CLI exit 1 |
| M9 | `test_webui_migrate.py::test_apply_while_run_job_busy_is_409`, `test_webui_migrate.py::test_plan_requires_both_decks` | 409; 400 |
| R1 | `test_review.py::test_list_joins_markdown_and_marks_orphans`, `test_review.py::test_fetch_flagged_uses_any_flag_query`, `test_webui_review.py::test_get_flags_joins_markdown_and_orphans`, `test_webui_static.py` (F-008-F1) | Joined rows; orphans marked; no class in the payload and no filter on the page |
| R2 | `test_webui_review.py::test_get_flags_unreachable_anki_is_502`, `test_webui_static.py::test_review_anki_down_offers_start_anki` | 502; panel swap |
| R3 | Removed 2026-12-14. F-008-B1's tests, which replace the three classify tests | The former classify path is an unknown API path (U9); nothing in `review.py` or the page sets a class |
| R4 | F-008-B6's tests in `test_review.py` and `test_webui_review.py`, which replace the former in-place tests; `test_webui_static.py` (F-008-F3) | One atomic write: block removed, new card appended; delete last; commit; an empty field refused with nothing written, Anki-only included (C2); no confirm; an Anki-only card's Category from its tag, or empty |
| R5 | `test_review.py::test_rewrite_resolves_note_by_old_front_before_mutating`, `::test_rewrite_errors_when_old_front_missing`, `::test_rewrite_errors_when_old_front_is_ambiguous`, `::test_accept_split_resolves_the_note_before_writing`, `test_webui_review.py::test_accept_split_missing_front_is_400_and_touches_nothing` | Refused, nothing written |
| R6 | `test_review.py::test_clear_flag_only_touches_the_flag`, `test_webui_review.py::test_clear_flag_does_not_rewrite` | Flag 0 only |
| R7 | `test_webui_review.py::test_rewrite_while_run_job_busy_is_409`, `test_webui_review.py::test_accept_endpoints_respect_the_busy_lock` | 409 |
| R8 | `test_webui_review.py::test_rewrite_requires_fields` | 400 |
| R9 | F-008-B7's tests in `test_review.py` and `test_webui_review.py`, `test_writeback.py::test_append_cards_*`, `test_webui_static.py` (F-008-F3) | Original block removed, drafts appended, note deleted last; incomplete refused; a second Accept refused by R5, nothing written (C11); no confirm; the no-kept-question hint present; every draft keeps the original's Category, with no input for it |
| R10 | `test_review.py::test_accept_split_*`, `test_webui_review.py::test_accept_split_*`, `test_webui_static.py` (F-008-F3, which reworks `test_split_accept_asks_for_confirmation`), `test_writeback.py::test_delete_block_*` | One write; delete last; no confirm |
| V1 | `test_review_skill.py` (F-008-F2, F-008-F4); the session by hand, in F-008's gate | The description lists the trigger phrases and the skill states it runs only on the person's own request; it states the deck-first and end rule lines and gives `review list --json --deck`; every command it gives is a `flashcards review` command; it names no AnkiConnect address or action; by hand, it asks which deck first in a numbered menu with counts, takes a number or a name, and asks again when the deck is done |
| V2 | `test_cli_review.py` (list, F-008-B2, F-008-B10) | The JSON object as V2 gives it, `decks` with each deck's count; newest first by note id, Anki-only cards included; `--deck` lists one deck's cards; the text copy; nothing written, no pull; S9 exits 1 |
| V3 | `test_review_skill.py` (the six numbered choices, F-008-F4); by hand, in F-008's gate | One card at a time, in the chosen deck, newest first; the six numbered choices, answered by number or name; Skip writes nothing |
| V4 | `test_review_skill.py` (the L1 rules, the OK and the Category rule); by hand, in F-008's gate | Drafts shown in full; nothing applied without the person's OK |
| V5 | `test_cli_review.py` (replace, F-008-B3) | One atomic write; delete last; commit; one draft accepted; an Anki-only card's drafts appended and its note deleted |
| V6 | `test_cli_review.py` (replace, F-008-B3), `test_review_skill.py` (the V6 rule line); by hand, in F-008's gate | As V5: drafts appended, the original block removed, the note deleted last; the deletion said before the OK |
| V7 | `test_cli_review.py` (clear-flag, F-008-B4) | Flag 0 only; no pull, no commit |
| V8 | `test_cli_review.py` (input, F-008-B3, F-008-B9) | Exit 2 with the copy; nothing read or written; delete refuses a `cards` key |
| V9 | `test_cli_review.py` (failures, F-008-B3, F-008-B9) | S9 before the write exit 1, R5 exit 2, G4 exit 2, each with nothing written; a failed `deleteNotes` after the write exit 1, the write standing; G6 exit 2, the write standing |
| V10 | Not covered by a test; decided 2026-12-14 (D19): no shared lock | – |
| V11 | `test_cli_review.py` (delete, F-008-B9), `test_review_skill.py` (the V11 rule line and the delete command, F-008-F4); by hand, in F-008's gate | Block removed, nothing appended, note deleted last, commit; an Anki-only card's file not written; a second Delete refused by R5; after a failed `deleteNotes`, a second Delete removes the note as an Anki-only card with the file not written; the deletion said before the OK |
| V12 | `test_review_skill.py` (the V12 rule line, F-008-F4); by hand, in F-008's gate | The flagged card unchanged and no review command run; the other five choices offered afterwards, with their numbers, for the same card |
| L1 | `test_review.py::test_propose_rewrite_*`, `test_webui_review.py::test_propose_uses_the_config_default_model`, `::test_propose_accepts_a_model_override` | Prompt carries the card, guidance and rules; nothing written |
| L2 | `test_review.py::test_propose_cards_*`, `test_webui_review.py::test_propose_prereq_kind_returns_card_drafts`, `::test_propose_split_kind_uses_the_split_prompt` | Drafts returned; nothing written |
| L3 | `test_review.py::test_propose_rewrite_rejects_a_reply_missing_fields`, `::test_propose_cards_rejects_empty_or_malformed_replies`, `::test_propose_cards_split_requires_at_least_two`, `test_webui_review.py::test_propose_bad_llm_reply_is_502` | Each message |
| L4 | `test_llm.py::test_missing_key_fails_fast_without_posting` | No request sent |
| L5 | `test_llm.py::test_permanent_error_is_not_retried`, `test_llm.py::test_http_status_classification` | One attempt |
| L6 | `test_llm.py::test_transient_error_is_retried_once`, `::test_second_transient_failure_surfaces`, `::test_invalid_json_reply_is_retried_then_fails`, `::test_non_object_json_reply_is_rejected` | Two attempts, then the message |
| L7 | `test_llm.py::test_load_rejects_*`, `::test_save_rejects_*`, `::test_split_spec_*`, `test_webui_review.py::test_propose_rejects_a_bad_model_spec`, `::test_propose_rejects_an_unknown_kind`, `::test_propose_requires_a_question` | Refused; config not written |
| L8 | `test_llm.py::test_write_key_file_*`, `::test_key_status_masks_values`, `::test_key_env_*`, `test_webui_api.py::test_post_llm_keys_*`, `::test_get_llm_keys_reports_a_missing_file`, `test_webui_static.py::test_key_inputs_are_password_fields` | Mode 600; last four only; environment wins |
| L9 | `test_llm.py::test_llm_ping_*`, `test_webui_review.py::test_llm_ping_endpoint_*` | Reply shown; failure 502 or exit 2 |
| G1 | `test_personal_repo.py::test_non_repo_dir_is_left_alone` | No git calls fail |
| G2 | `test_personal_repo.py::test_repo_without_remote_commits_locally` | Local commit |
| G3 | `test_personal_repo.py::test_pull_brings_in_remote_changes`, `::test_diverged_but_mergeable_histories_merge`, `test_webui_api.py::test_sync_job_pulls_before_and_commits_after` | Pulled before reading, web UI taxonomy edits included (C10) |
| G4 | `test_personal_repo.py::test_conflict_aborts_with_clear_message` | Aborted with the copy |
| G5 | `test_personal_repo.py::test_unfinished_merge_blocks_further_operations` | Refused |
| G6 | Not covered by a test | – |
| G7 | `test_personal_repo.py::test_commit_and_push_reaches_the_remote`, `::test_clean_tree_commits_nothing`, `test_cli_settings.py::test_decks_add_commits_when_taxonomy_is_git_backed` | Commit and push; no empty commit |
| C1 | `test_config.py::test_error_when_nothing_set`, `test_cli_settings.py::test_settings_commands_do_not_require_a_source_file` | Message; settings commands still run |
| C2 | `test_config.py::test_missing_source_file_errors`, `test_check.py::test_check_missing_source_exit_two` | Exit 2 |
| C3 | `test_config.py::test_explicit_missing_config_errors`, `::test_default_missing_config_gives_defaults` | Named file errors; default falls back |
| C4 | `test_config.py::test_leftover_deck_allowlist_errors_with_migration_hint`, `::test_invalid_unknown_*_value`, `test_config_write.py::test_save_rejects_*`, `::test_save_does_not_corrupt_an_existing_file_when_validation_fails`, `test_webui_api.py::test_put_config_rejects_bad_unknown_deck_without_writing` | Refused; file unchanged |
| C5 | `test_cli_settings.py::test_config_*` | Each command and message |
| C6 | `test_webui_api.py::test_put_config_persists`, `::test_put_config_without_taxonomy_key_preserves_it`, `::test_put_config_without_llm_keys_preserves_them`; Reset to defaults by hand | Saved; unsent keys kept; reset fills every field with its default |
| U1 | `test_webui_api.py::test_run_check_completes_and_leaves_output`, `::test_run_status_reports_idle_initially`, `test_webui_static.py::test_run_output_keeps_its_line_breaks`, `::test_run_completion_refreshes_*`; banners by hand | Output kept; each final banner as U1 |
| U2 | `test_webui_api.py::test_second_run_while_busy_returns_409` | 409 |
| U3 | Not covered by a test | – |
| U4 | By hand: edit a field, press Sync, try both answers | Cancel runs nothing; OK saves then runs |
| U5 | `test_settings_pick_file.py`, `test_webui_api.py::test_post_pick_file_*` | Path returned; cancel is 409 and silent |
| U6 | `test_settings_logs.py`, `test_cli_settings.py::test_logs_*`, `test_webui_api.py::test_get_logs_*` | Filter before limit; missing file is a message |
| U7 | `test_webui_api.py::test_server_binds_localhost_only`, `::test_cli_ui_subcommand_is_registered` | Loopback only |
| U8 | By hand: point `taxonomy_file` at a missing file and reload | `Failed to load config` with the message |
| U9 | Not covered by a test | – |

By hand, once per change to `app.js` or `app.css`: the page renders correctly in both light and dark system settings; run buttons stay disabled while a job runs.

## Command checks

Rows proved by a command rather than a test, with the command the evaluator runs.

| Row | Command | Holds when |
|---|---|---|
| F-001-T1 | `.venv/bin/python -m pytest`, the test command of `CLAUDE.md`, Stack, on main | It exits 0 |
| F-001-T2 | `python3 .claude/skills/features/index.py --check` on main | It exits 0 |
| F-001-T3 | `git rev-parse --git-path hooks`, then `test -x .githooks/pre-commit` | The first prints `.githooks`; the second exits 0 |
| F-005-T1 | `.venv/bin/python -m pytest --collect-only -q`, then a search of `README.md` for a test count | `README.md` states no count that differs from the collected count |
| F-005-R1 | `git grep -n -e <name>` for the name of each file the 2026-12-06 deleting commit removed from `docs/`, outside `CLAUDE.md` and `.claude/` | Nothing is found |
| F-008-R1 | `test -L ~/.claude/skills/flashcard-review-flagged && realpath ~/.claude/skills/flashcard-review-flagged` | It exits 0 and prints the repository's `skills/flashcard-review-flagged` |

## Manual checks

Checks run in the assistant apps, not in this tool, that feed the open decisions named in `docs/product.md`, Scope: build only this. They prove nothing about the code. Each uses the same two test concept questions so results compare. The decisions are in `docs/tasks.md`, Decisions open; the reasoning behind each check is in the Why of the feature it feeds (T1 to T8, F-004; T9, F-002; T10 to T12, F-003).

| Check | What to do | What it settles |
|---|---|---|
| T1 | Cowork on the Mac, laptop open, Drive for Desktop syncing: read and write an existing Drive file | D4 |
| T2 | Cowork from the phone: read and write the same existing `.md` file in Drive | D4 |
| T3 | Write to an existing Drive file with the laptop closed. Expected to fail, since cloud-only files are create-only | D4: confirms the ceiling |
| T4 | T1 to T3 with a new file, the create path. Expected to work everywhere, one approval tap each | D4 |
| T5 | Does "Always allow" stick for Drive writes, within an interactive session and across scheduled runs (a reported bug, rechecked) | D5 |
| T6 | A scheduled task that writes a Drive file: does its sandbox see Drive at all, and does the app say it ran locally or in the cloud (a reported bug, rechecked) | D5 |
| T7 | After T8: can a claude.ai session (chat or Cowork) commit an inbox file to the personal GitHub repo | D4: a pass makes the git-repo inbox the likely choice (versioned, no duplicate-name problem, and the tool already pulls before every run) |
| T8 | Setup, not a test: the personal repo's GitHub remote, in place (`docs/release.md`, Accounts) | Prerequisite of T7 |
| T9 | From the claude.ai chat app (web, then phone), append two cards to the existing Drive `new-concepts.md` with the session-end prompt. Diff the file against its previous version: only the two new blocks may differ. `flashcards check --file <drive path>` shows two new pending cards | D9; F-002 |
| T10 | Gemini, given the shared prompt and the two test questions: record which delivery path it manages (append to the Drive `.md`, create a `.md` in the inbox folder, create a Google Doc, or text in the chat only), and check that Category and Deck on both cards came from the taxonomy | D10, D11 |
| T11 | Perplexity, the same two questions, the prompt kept in a Space: record the delivery path reached. Expected: chat text only, so confirm the paste inbox accepts its output unedited | D10, D11 |
| T12 | Perplexity Comet, the same two questions: first ask it to append to the existing Drive file through the browser; if that fails, to upload a new file to the inbox folder. Record the manual steps needed (sign-ins, confirmations) and whether the existing cards survived untouched, by a diff as in T9 | D10, D11 |

Reading T1 to T6: T1 and T2 passing with T3 failing means Drive edits work only while the Mac is awake, but creating inbox files works from anywhere, so the Drive inbox stays viable. T5 or T6 failing rules out scheduled harvests for now; the harvest then runs as a manual weekly session.

## Stage checklists

Each feature's acceptance criteria are its checklist (`docs/features/`); a human_test gate's hand check is its last criterion. Stages are in `docs/tasks.md`, Stages.
