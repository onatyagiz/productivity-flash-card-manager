#!/usr/bin/env python3
"""One-time category migration for the taxonomy rollout.

Dry-run by default; pass --apply to write, --anki to also rename the
corresponding Anki tags via AnkiConnect (asks for confirmation first).

Usage:
    .venv/bin/python scripts/migrate_categories.py [--apply] [--anki] [files...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from flashcards.anki import AnkiClient, AnkiConnectError
from flashcards.category_cleanup import run_cleanup, tag_renames
from flashcards.config import load_config
from flashcards.personal_repo import commit_and_push_if_repo, pull_if_repo
from flashcards.taxonomy import load_taxonomy

PERSONAL = Path("~/.claude/personal").expanduser()
DEFAULT_FILES = [PERSONAL / "new-concepts.md", PERSONAL / "tasks-to-do.md"]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, default=None,
                        help="Markdown files to migrate (default: new-concepts.md "
                             "and tasks-to-do.md in ~/.claude/personal)")
    parser.add_argument("--apply", action="store_true",
                        help="write the changes (default is a dry run)")
    parser.add_argument("--anki", action="store_true",
                        help="also rename Anki tags via AnkiConnect")
    args = parser.parse_args(argv)

    config = load_config()
    taxonomy = load_taxonomy(config.taxonomy_file)
    files = args.files or DEFAULT_FILES

    if args.apply:
        pull_if_repo(PERSONAL)

    report = run_cleanup(files, taxonomy, dry_run=not args.apply)
    for warning in report.warnings:
        print(f"WARNING: {warning}")
    for change in report.changes:
        print(f"{change.path}:{change.line + 1}: {change.old!r} -> {change.new!r}")
    mode = "applied" if args.apply else "planned (dry run — pass --apply to write)"
    print(f"\n{report.total_changes} change(s) {mode}.")

    if args.apply and report.total_changes:
        commit_and_push_if_repo(PERSONAL, "cleanup: migrate categories to taxonomy names")

    if args.anki:
        renames = tag_renames()
        print("\nAnki tag renames:")
        for old, new in renames.items():
            print(f"  {old} -> {new}")
        answer = input("Rename these tags in ALL Anki notes? [y/N] ").strip().lower()
        if answer != "y":
            print("Skipped Anki tag renames.")
            return 0
        client = AnkiClient(config.anki_connect_url)
        try:
            client.ping()
            for old, new in renames.items():
                client.invoke("replaceTagsInAllNotes",
                              tag_to_replace=old, replace_with_tag=new)
                print(f"Renamed tag {old!r} -> {new!r}")
        except AnkiConnectError as e:
            print(f"ERROR: {e}", file=sys.stderr)
            return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
