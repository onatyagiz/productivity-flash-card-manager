"""CSV fallback: export pending cards for manual Anki import, and
mark-imported to update the Markdown afterwards.

Invalid pending cards are skipped (logged); valid ones still export.
"""

from __future__ import annotations

import csv
import datetime as _dt
from pathlib import Path

from .config import Config
from .logging_setup import logger
from .parser import parse_file
from .taxonomy import Taxonomy
from .validator import (
    log_held_cards,
    log_skipped_cards,
    normalise_tag,
    partition_pending,
    validate_cards,
)
from .writeback import set_imported, write_file_atomic

CSV_FIELDS = ["Front", "Back", "Deck", "Tags"]


def run_export_csv(path: Path, config: Config, out_path: Path,
                   taxonomy: Taxonomy) -> int:
    """Export valid pending cards to CSV. Returns number of cards exported.
    Does NOT modify the source file."""
    logger.info("Source file: %s", path)
    cards, parse_issues, _ = parse_file(path)

    _, warnings = validate_cards(cards, config, taxonomy)
    for w in warnings:
        logger.warning("%s", w)

    importable, held, blocked = partition_pending(cards, parse_issues, config, taxonomy)
    log_skipped_cards(blocked, context="export-csv")
    log_held_cards(held, taxonomy, context="export-csv")

    if not importable:
        logger.warning("No valid pending cards to export.")

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(CSV_FIELDS)
        for card in importable:
            writer.writerow([
                card.question,
                card.answer,
                card.deck,
                normalise_tag(card.category),
            ])

    logger.info(
        "Wrote %d pending card(s) to %s (skipped_invalid=%d)",
        len(importable),
        out_path,
        len(blocked),
    )
    return len(importable)


def run_mark_imported(path: Path, from_csv: Path | None,
                      date: str | None = None) -> int:
    """Set Imported dates on cards. If from_csv is given, only cards whose
    question matches a Front value in the CSV are marked; otherwise all
    pending cards are marked. Returns the number of cards marked."""
    date = date or _dt.date.today().isoformat()
    logger.info("Source file: %s", path)
    cards, _, lines = parse_file(path)

    if from_csv is not None:
        with open(from_csv, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            fronts = {row["Front"].strip().lower() for row in reader if row.get("Front")}
        by_question = {c.question.strip().lower(): c for c in cards}
        targets = []
        for front in fronts:
            card = by_question.get(front)
            if card is None:
                logger.warning("CSV question not found in source file: %r", front[:60])
            elif card.is_pending:
                targets.append(card)
            else:
                logger.debug("Already imported, leaving as-is: %r", card.short_q())
    else:
        targets = [c for c in cards if c.is_pending]

    if not targets:
        logger.info("Nothing to mark.")
        return 0

    for card in sorted(targets, key=lambda c: c.block_start, reverse=True):
        lines = set_imported(lines, card, date)
    write_file_atomic(path, lines)
    logger.info("Marked %d card(s) as imported on %s", len(targets), date)
    return len(targets)
