"""flashcards CLI: check | sync | export-csv | mark-imported | migrate."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .anki import AnkiClient, AnkiConnectError
from .config import ConfigError, load_config, resolve_source
from .csv_io import run_export_csv, run_mark_imported
from .logging_setup import logger, setup_logging
from .migrate import run_migrate
from .parser import parse_file
from .sync import run_sync
from .validator import validate_cards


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
                               help="backfill Deck and Imported fields on legacy cards")
    p_migrate.add_argument("--deck", required=True,
                           help="deck name to fill into cards with an empty Deck")
    p_migrate.add_argument("--dry-run", action="store_true",
                           help="print a diff without writing")

    return parser


def cmd_check(path: Path, config) -> int:
    logger.info("Source file: %s", path)
    cards, parse_issues, _ = parse_file(path)
    errors, warnings = validate_cards(cards, config)
    all_errors = parse_issues + errors

    for w in warnings:
        logger.warning("%s", w)
    for e in all_errors:
        logger.error("%s", e)

    pending = sum(1 for c in cards if c.is_pending)
    logger.info("parsed=%d pending=%d errors=%d warnings=%d",
                len(cards), pending, len(all_errors), len(warnings))
    return 1 if all_errors else 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    setup_logging(verbose=args.verbose, quiet=args.quiet,
                  level=config.log_level, log_file=config.log_file)

    try:
        path = resolve_source(args.file, config)
    except ConfigError as e:
        logger.error("%s", e)
        return 2

    try:
        if args.command == "check":
            return cmd_check(path, config)

        if args.command == "sync":
            client = AnkiClient(config.anki_connect_url)
            result = run_sync(path, config, client, dry_run=args.dry_run)
            return 1 if (result.failed or result.skipped_invalid) else 0

        if args.command == "export-csv":
            run_export_csv(path, config, Path(args.output))
            return 0

        if args.command == "mark-imported":
            from_csv = Path(args.from_csv) if args.from_csv else None
            run_mark_imported(path, from_csv, date=args.date)
            return 0

        if args.command == "migrate":
            run_migrate(path, args.deck, dry_run=args.dry_run)
            return 0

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
