"""flashcards CLI: check | sync | export-csv | mark-imported | reformat,
plus the settings surface: config | decks | logs | ui."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

from . import __version__
from .anki import AnkiClient, AnkiConnectError
from .card_format import DEFAULT_FORMAT, CardFormatError, available_formats, load_format
from .config import (
    DEFAULT_CONFIG_PATH,
    Config,
    ConfigError,
    load_config,
    render_config,
    resolve_source,
    save_config,
)
from .csv_io import run_export_csv, run_mark_imported
from .deck_migration import (
    MigrationError,
    MigrationPlan,
    build_query,
    plan_migration,
    run_migration,
)
from .llm import LLMClient, LLMError, key_env
from .logging_setup import logger, setup_logging
from .models import Card
from .parser import parse_file
from .reformat import run_reformat
from .review import (ReviewError, clear_flag, delete_card, fetch_flagged,
                     replace_card, validate_replace_drafts)
from .settings import (
    DEFAULT_LOG_LIMIT,
    SettingsError,
    add_deck,
    ensure_user_config,
    list_decks,
    read_log_lines,
    remove_deck,
    suggest_unknown_decks,
)
from .personal_repo import PersonalRepoError, commit_and_push_if_repo, pull_if_repo
from .sync import run_sync
from .taxonomy import TaxonomyError, load_taxonomy
from .validator import log_held_cards, partition_pending, validate_cards

# CLI key -> Config attribute. Dotted keys mirror the TOML layout.
CONFIG_KEYS = {
    "source_file": "source_file",
    "anki_connect_url": "anki_connect_url",
    "taxonomy_file": "taxonomy_file",
    "unknown_deck": "unknown_deck",
    "unknown_category": "unknown_category",
    "logging.level": "log_level",
    "logging.file": "log_file",
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="flashcards",
        description="Turn Markdown Q/A files into Anki cards.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("-f", "--file", help="source Markdown file (overrides config)")
    common.add_argument("--config", help="config file path (default: ~/.config/flashcards/config.toml)")
    verbosity = common.add_mutually_exclusive_group()
    verbosity.add_argument("-v", "--verbose", action="store_true", help="DEBUG logging")
    verbosity.add_argument("-q", "--quiet", action="store_true", help="WARNING+ logging only")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("check", parents=[common],
                   help="validate the source file without side effects")

    p_sync = sub.add_parser("sync", parents=[common],
                            help="import pending cards via AnkiConnect")
    p_sync.add_argument("--dry-run", action="store_true",
                        help="report what would happen without changing anything")

    p_export = sub.add_parser("export-csv", parents=[common],
                              help="export pending cards to CSV for manual Anki import")
    p_export.add_argument("-o", "--output", default="pending-cards.csv",
                          help="output CSV path (default: pending-cards.csv)")

    p_mark = sub.add_parser("mark-imported", parents=[common],
                            help="set Imported dates after a manual CSV import")
    p_mark.add_argument("--from-csv", help="only mark cards present in this exported CSV")
    p_mark.add_argument("--date", help="import date to record (default: today)")

    p_migrate = sub.add_parser("migrate", parents=[common],
                               help="move cards from one Anki deck to another")
    p_migrate.add_argument("from_deck", metavar="FROM_DECK",
                           help="deck the cards are in now")
    p_migrate.add_argument("to_deck", metavar="TO_DECK",
                           help="approved deck to move them to")
    p_migrate.add_argument("--category",
                           help="only cards with this category (Anki tag)")
    p_migrate.add_argument("--apply", action="store_true",
                           help="execute the migration (default: dry-run listing)")

    p_reformat = sub.add_parser("reformat", parents=[common],
                                help="add the metadata lines old cards are missing")
    p_reformat.add_argument("--format", default=DEFAULT_FORMAT,
                            help=f"card format to conform to (default: {DEFAULT_FORMAT}; "
                                 f"available: {', '.join(available_formats())})")
    p_reformat.add_argument("--dry-run", action="store_true",
                            help="print a diff without writing")

    # Settings commands. `common` goes on the leaf parsers only: putting it on
    # both a group and its leaves makes the leaf's default clobber the value
    # parsed by the group.
    p_config = sub.add_parser("config", help="show or edit the config file")
    config_sub = p_config.add_subparsers(dest="config_command", required=True)
    config_sub.add_parser("show", parents=[common],
                          help="print the config currently in use")
    p_init = config_sub.add_parser("init", parents=[common],
                                   help="create a config file from the defaults")
    p_init.add_argument("--force", action="store_true",
                        help="overwrite an existing config file")
    p_set = config_sub.add_parser("set", parents=[common],
                                  help="set a single config key")
    p_set.add_argument("key", help="one of: " + ", ".join(CONFIG_KEYS))
    p_set.add_argument("value")

    p_decks = sub.add_parser("decks", help="manage the deck allowlist")
    decks_sub = p_decks.add_subparsers(dest="decks_command", required=True)
    decks_sub.add_parser("list", parents=[common], help="print the allowlist")
    p_deck_add = decks_sub.add_parser("add", parents=[common],
                                      help="add a deck to the allowlist")
    p_deck_add.add_argument("name")
    p_deck_rm = decks_sub.add_parser("remove", parents=[common],
                                     help="remove a deck from the allowlist")
    p_deck_rm.add_argument("name")
    decks_sub.add_parser("suggest", parents=[common],
                         help="decks used by pending cards but not allowlisted")

    p_review = sub.add_parser("review", help="work on cards flagged in Anki")
    review_sub = p_review.add_subparsers(dest="review_command", required=True)
    p_review_list = review_sub.add_parser(
        "list", parents=[common], help="list every flagged card")
    p_review_list.add_argument("--json", action="store_true",
                               help="print one JSON object instead of text")
    p_review_list.add_argument("--deck", default=None,
                               help="only the cards in this deck, exact name")

    review_sub.add_parser(
        "replace", parents=[common],
        help="replace a flagged card with new cards (JSON on standard input)")
    review_sub.add_parser(
        "delete", parents=[common],
        help="delete a flagged card and its note (JSON on standard input)")
    review_sub.add_parser(
        "clear-flag", parents=[common],
        help="clear a card's flag (JSON on standard input)")

    p_logs = sub.add_parser("logs", parents=[common], help="show the log file")
    p_logs.add_argument("--limit", type=int, default=DEFAULT_LOG_LIMIT,
                        help=f"how many lines to show (default: {DEFAULT_LOG_LIMIT})")
    p_logs.add_argument("--path", action="store_true",
                        help="print the active log file path and exit")
    log_filter = p_logs.add_mutually_exclusive_group()
    log_filter.add_argument("--skip", action="store_true", help="only SKIP lines")
    log_filter.add_argument("--error", action="store_true", help="only ERROR lines")

    p_ui = sub.add_parser("ui", parents=[common],
                          help="open the local web control panel")
    p_ui.add_argument("--port", type=int, default=0,
                      help="port to bind (default: ephemeral)")
    p_ui.add_argument("--no-browser", action="store_true",
                      help="print the URL but do not open a browser")

    p_ping = sub.add_parser("llm-ping", parents=[common],
                            help="send a trivial prompt to an LLM provider "
                                 "to verify the API key")
    p_ping.add_argument("--model",
                        help="provider:model (default: [llm].default "
                             "from config)")

    return parser


def cmd_check(path: Path, config, taxonomy) -> int:
    logger.info("Source file: %s", path)
    cards, parse_issues, _ = parse_file(path)
    errors, warnings = validate_cards(cards, config, taxonomy)
    all_errors = parse_issues + errors

    for w in warnings:
        logger.warning("%s", w)
    for e in all_errors:
        logger.error("%s", e)

    _, held, _ = partition_pending(cards, parse_issues, config, taxonomy)
    log_held_cards(held, taxonomy, context="check")

    pending = sum(1 for c in cards if c.is_pending)
    logger.info("parsed=%d pending=%d errors=%d warnings=%d held=%d",
                len(cards), pending, len(all_errors), len(warnings), len(held))
    return 1 if all_errors else 0


def _print_migration_plan(plan: MigrationPlan, path: Path) -> None:
    scope = f" (category {plan.category!r})" if plan.category else ""
    print(f"Migrate {plan.from_deck!r} -> {plan.to_deck!r}{scope}")

    queues = ", ".join(f"{n} {label}" for label, n in sorted(plan.queue_counts.items()))
    print(f"  {len(plan.moves)} Anki card(s) will move"
          + (f" ({queues})" if queues else ""))
    print(f"  {len(plan.md_rewrites)} Deck: line(s) will be rewritten in {path}"
          + (f" ({plan.pending_rewrites} pending)" if plan.pending_rewrites else ""))

    for move in plan.excluded_filtered:
        logger.warning("Skipping %r — parked in filtered deck %r; empty that "
                       "deck first", move.front, move.deck)
    for card in plan.md_only:
        logger.warning("Markdown card %r is imported but has no Anki card in "
                       "%r — its Deck: line is rewritten anyway",
                       card.short_q(), plan.from_deck)
    for move in plan.anki_only:
        logger.warning("Anki card %r has no Markdown block — it moves anyway",
                       move.front)


def cmd_migrate(path: Path, args, config: Config) -> int:
    personal_dir = Path(config.taxonomy_file).expanduser().parent
    pull_if_repo(personal_dir)
    taxonomy = load_taxonomy(config.taxonomy_file)
    client = AnkiClient(config.anki_connect_url)

    cards, _, lines = parse_file(path)
    infos = client.cards_info(client.find_cards(build_query(args.from_deck,
                                                            args.category)))
    plan = plan_migration(cards, infos, args.from_deck, args.to_deck,
                          taxonomy, category=args.category)
    _print_migration_plan(plan, path)

    if not args.apply:
        print("Dry run — pass --apply to migrate.")
        return 0

    result = run_migration(plan, client, path, lines)
    commit_and_push_if_repo(
        personal_dir,
        f"flashcards migrate: {plan.from_deck} -> {plan.to_deck} "
        f"({result.summary()})")
    print(f"Moved {result.moved} card(s); rewrote {result.rewritten} "
          f"Deck: line(s). {result.summary()}")
    return 0


def cmd_config(args, config: Config) -> int:
    if args.config_command == "init":
        path, created = ensure_user_config(args.config, force=args.force)
        if created:
            print(f"Created {path}")
        else:
            print(f"Config already exists at {path} — use --force to overwrite it.")
        return 0

    if args.config_command == "show":
        path = Path(args.config).expanduser() if args.config else DEFAULT_CONFIG_PATH.expanduser()
        note = "" if path.is_file() else "  (not created yet — run: flashcards config init)"
        print(f"# config file: {path}{note}")
        print(render_config(config), end="")
        return 0

    if args.config_command == "set":
        attribute = CONFIG_KEYS.get(args.key)
        if attribute is None:
            logger.error("Unknown config key %r. Valid keys: %s",
                         args.key, ", ".join(CONFIG_KEYS))
            return 2
        save_config(replace(config, **{attribute: args.value}), args.config)
        print(f"{args.key} = {args.value!r}")
        return 0

    return 2


def cmd_decks(args, config: Config) -> int:
    taxonomy_path = Path(config.taxonomy_file).expanduser()
    if args.decks_command in ("add", "remove"):
        pull_if_repo(taxonomy_path.parent)
    taxonomy = load_taxonomy(config.taxonomy_file)

    if args.decks_command == "list":
        decks = list_decks(taxonomy)
        if not decks:
            print("The approved deck list is empty.")
            return 0
        for deck in decks:
            print(deck)
        return 0

    if args.decks_command == "add":
        promoted = args.name.strip() in taxonomy.proposed_decks
        updated = add_deck(args.name, taxonomy, taxonomy_path)
        commit_and_push_if_repo(
            taxonomy_path.parent, f"taxonomy: approve deck {args.name.strip()!r}")
        verb = "Promoted" if promoted else "Added"
        print(f"{verb} {args.name.strip()!r}. "
              f"Approved decks now: {', '.join(updated.approved_decks)}")
        return 0

    if args.decks_command == "remove":
        updated = remove_deck(args.name, taxonomy, taxonomy_path)
        commit_and_push_if_repo(
            taxonomy_path.parent, f"taxonomy: remove deck {args.name.strip()!r}")
        print(f"Removed {args.name.strip()!r}. "
              f"Approved decks now: {', '.join(updated.approved_decks) or '(empty)'}")
        return 0

    if args.decks_command == "suggest":
        # The only settings command that needs the Markdown file.
        suggestions = suggest_unknown_decks(resolve_source(args.file, config), taxonomy)
        if not suggestions:
            print("No unknown decks — every deck used by pending cards is "
                  "approved or proposed.")
            return 0
        print(f"{len(suggestions)} deck(s) used by pending cards but not in "
              "the taxonomy:\n")
        for suggestion in suggestions:
            hint = f"  (looks like {suggestion.near_match!r})" if suggestion.near_match else ""
            print(f"  {suggestion.name!r}  {suggestion.count} card(s){hint}")
        print("\nApprove one with: flashcards decks add '<name>'")
        return 0

    return 2


REVIEW_CARD_KEYS = ("card_id", "note_id", "flag", "question", "answer", "deck",
                    "queue_label", "category", "in_markdown")


def _read_review_body() -> tuple[dict, int]:
    """The standard-input checks `review replace` and `review clear-flag` share:
    valid JSON, one object, and a `card_id` that `int()` takes."""
    try:
        body = json.loads(sys.stdin.read())
    except ValueError as e:
        raise ReviewError(f"Input is not valid JSON: {e}") from e
    if not isinstance(body, dict):
        raise ReviewError("JSON body must be an object")
    try:
        card_id = int(body.get("card_id"))
    except (TypeError, ValueError):
        raise ReviewError("card_id is required.") from None
    return body, card_id


def _old_front(body: dict) -> str:
    old_front = str(body.get("old_front") or "")
    if not old_front:
        raise ReviewError("old_front is required.")
    return old_front


def _cmd_review_replace(args, config: Config) -> int:
    body, _ = _read_review_body()
    old_front = _old_front(body)
    drafts = body.get("cards")
    validate_replace_drafts(drafts)
    path = resolve_source(args.file, config)
    personal_dir = Path(config.taxonomy_file).expanduser().parent
    pull_if_repo(personal_dir)
    taxonomy = load_taxonomy(config.taxonomy_file)
    md_cards, _, lines = parse_file(path)
    client = AnkiClient(config.anki_connect_url)
    result, _ = replace_card(
        md_cards, lines, client, path, old_front=old_front, cards=drafts,
        added=date.today().isoformat(), categories=taxonomy.categories)
    logger.info("Replaced '%s' with %d card(s)",
                Card(question=old_front, answer="").short_q(), result.count)
    commit_and_push_if_repo(
        personal_dir,
        f"flashcards review: replace {old_front!r} with {result.count} card(s)")
    print(json.dumps({"added": result.count, "note_id": result.note_id,
                      "in_markdown": result.in_markdown}))
    return 0


def _cmd_review_delete(args, config: Config) -> int:
    body, _ = _read_review_body()
    old_front = _old_front(body)
    if "cards" in body:
        raise ReviewError(
            "Delete takes no cards — use flashcards review replace to replace the card.")
    path = resolve_source(args.file, config)
    personal_dir = Path(config.taxonomy_file).expanduser().parent
    pull_if_repo(personal_dir)
    md_cards, _, lines = parse_file(path)
    client = AnkiClient(config.anki_connect_url)
    result, _ = delete_card(md_cards, lines, client, path, old_front=old_front)
    logger.info("Deleted '%s'", Card(question=old_front, answer="").short_q())
    if result.in_markdown:
        commit_and_push_if_repo(
            personal_dir, f"flashcards review: delete {old_front!r}")
    print(json.dumps({"deleted": True, "note_id": result.note_id,
                      "in_markdown": result.in_markdown}))
    return 0


def _cmd_review_clear_flag(args, config: Config) -> int:
    _, card_id = _read_review_body()
    clear_flag(AnkiClient(config.anki_connect_url), card_id)
    logger.info("Flag cleared on card %d", card_id)
    print(json.dumps({"cleared": True, "card_id": card_id}))
    return 0


def cmd_review(args, config: Config) -> int:
    if args.review_command == "clear-flag":
        return _cmd_review_clear_flag(args, config)
    if args.review_command == "replace":
        return _cmd_review_replace(args, config)
    if args.review_command == "delete":
        return _cmd_review_delete(args, config)
    if args.review_command == "list":
        path = resolve_source(args.file, config)
        taxonomy = load_taxonomy(config.taxonomy_file)
        md_cards, _, _ = parse_file(path)
        rows = fetch_flagged(AnkiClient(config.anki_connect_url), md_cards,
                             categories=taxonomy.categories)
        rows = sorted(rows, key=lambda r: r.note_id, reverse=True)
        deck_counts: dict[str, int] = {}
        for r in rows:
            deck_counts[r.deck] = deck_counts.get(r.deck, 0) + 1
        decks = [{"deck": d, "count": n}
                 for d, n in sorted(deck_counts.items(),
                                    key=lambda kv: kv[0].casefold())]
        if args.deck is not None:
            rows = [r for r in rows if r.deck == args.deck]
        if args.json:
            cards = [{k: v for k, v in r.to_dict().items() if k in REVIEW_CARD_KEYS}
                     for r in rows]
            print(json.dumps({
                "count": len(cards),
                "decks": decks,
                "cards": cards,
                "taxonomy": {"categories": list(taxonomy.categories),
                             "approved_decks": list(taxonomy.approved_decks)},
            }, ensure_ascii=False))
        elif not rows:
            print("No flagged cards.")
        else:
            print(f"{len(rows)} flagged card(s):")
            for r in rows:
                q = Card(question=r.question, answer="").short_q()
                where = f"{r.deck} \u00b7 {r.queue_label}"
                if not r.in_markdown:
                    where += " \u00b7 Anki-only"
                print(f"  {r.card_id}  {q}  ({where})")
    return 0


def cmd_logs(args, config: Config) -> int:
    if args.path:
        if not config.log_file:
            print("File logging is disabled (logging.file is empty).")
            return 0
        print(Path(config.log_file).expanduser())
        return 0

    result = read_log_lines(config.log_file, limit=args.limit,
                            skip_only=args.skip, error_only=args.error)
    if result.message:
        logger.warning("%s", result.message)
    for line in result.lines:
        print(line)
    return 0


def cmd_llm_ping(args, config: Config) -> int:
    spec = args.model or config.llm_default
    client = LLMClient(spec, timeout=config.llm_timeout,
                       env=key_env(config.llm_keys_file))
    reply = client.complete_json(
        "You are a connectivity check. Reply with exactly the JSON object "
        '{"ok": true} and nothing else.',
        "ping",
    )
    print(f"{spec} replied: {reply}")
    return 0


def _is_config_init(args) -> bool:
    """`config init` must run when the config file does not exist yet."""
    return (getattr(args, "command", None) == "config"
            and getattr(args, "config_command", None) == "init")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as e:
        if not _is_config_init(args):
            print(f"error: {e}", file=sys.stderr)
            return 2
        config = Config()

    setup_logging(verbose=args.verbose, quiet=args.quiet,
                  level=config.log_level, log_file=config.log_file)

    try:
        # Settings commands run before any source-file resolution, so they work
        # with no Markdown file configured. Only `decks suggest` needs one, and
        # it resolves the source itself.
        if args.command == "config":
            return cmd_config(args, config)
        if args.command == "decks":
            return cmd_decks(args, config)
        if args.command == "review":
            return cmd_review(args, config)
        if args.command == "logs":
            return cmd_logs(args, config)
        if args.command == "llm-ping":
            return cmd_llm_ping(args, config)
        if args.command == "ui":
            from .webui.server import serve
            return serve(
                args.config,
                port=args.port,
                open_browser=not args.no_browser,
            )

        path = resolve_source(args.file, config)

        if args.command == "check":
            return cmd_check(path, config, load_taxonomy(config.taxonomy_file))

        if args.command == "migrate":
            return cmd_migrate(path, args, config)

        if args.command == "sync":
            personal_dir = Path(config.taxonomy_file).expanduser().parent
            pull_if_repo(personal_dir)
            taxonomy = load_taxonomy(config.taxonomy_file)
            client = AnkiClient(config.anki_connect_url)
            result = run_sync(path, config, client, taxonomy, dry_run=args.dry_run)
            if not args.dry_run:
                commit_and_push_if_repo(
                    personal_dir, f"flashcards sync: {result.summary()}")
            return 1 if (result.failed or result.skipped_invalid) else 0

        if args.command == "export-csv":
            run_export_csv(path, config, Path(args.output),
                           load_taxonomy(config.taxonomy_file))
            return 0

        if args.command == "mark-imported":
            from_csv = Path(args.from_csv) if args.from_csv else None
            run_mark_imported(path, from_csv, date=args.date)
            return 0

        if args.command == "reformat":
            result = run_reformat(path, load_format(args.format), dry_run=args.dry_run)
            if result.diff:
                print(result.diff, end="")
            return 0

    except (ConfigError, SettingsError, CardFormatError, TaxonomyError,
            PersonalRepoError, MigrationError, LLMError, ReviewError) as e:
        # Something the user can fix: a bad path, key, value, or deck name.
        logger.error("%s", e)
        return 2
    except AnkiConnectError as e:
        logger.error("%s", e)
        return 1
    except SystemExit as e:
        if e.code and not isinstance(e.code, int):
            logger.error("%s", e.code)
            return 1
        raise

    return 0


if __name__ == "__main__":
    sys.exit(main())
