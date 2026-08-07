"""The sync command: import pending cards into Anki via AnkiConnect and
write Imported dates back to the source file.

Invalid pending cards are skipped (left unmarked); valid ones still sync.
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path

from .anki import AnkiClient, AnkiConnectError
from .config import Config
from .logging_setup import logger
from .models import Card, SyncResult
from .parser import parse_file
from .taxonomy import Taxonomy
from .validator import (
    log_held_cards,
    log_skipped_cards,
    partition_pending,
    validate_cards,
)
from .writeback import set_imported, write_file_atomic


def run_sync(path: Path, config: Config, client: AnkiClient, taxonomy: Taxonomy,
             dry_run: bool = False, today: str | None = None) -> SyncResult:
    today = today or _dt.date.today().isoformat()
    result = SyncResult()

    logger.info("Source file: %s", path)
    cards, parse_issues, lines = parse_file(path)
    result.parsed = len(cards)

    _, warnings = validate_cards(cards, config, taxonomy)
    for w in warnings:
        logger.warning("%s", w)

    pending = [c for c in cards if c.is_pending]
    result.pending = len(pending)
    importable, held, blocked = partition_pending(cards, parse_issues, config, taxonomy)
    result.skipped_invalid = len(blocked)
    result.held = len(held)
    log_skipped_cards(blocked, context="sync")
    log_held_cards(held, taxonomy, context="sync")

    if not pending:
        logger.info("No pending cards — nothing to do. %s", result.summary())
        return result

    if not importable:
        logger.warning(
            "None of the %d pending card(s) can be imported "
            "(invalid=%d held=%d). %s",
            len(pending),
            len(blocked),
            len(held),
            result.summary(),
        )
        result.errors = [r for _, reasons in blocked for r in reasons]
        return result

    if dry_run:
        for card in importable:
            logger.info("[dry-run] would add %r to deck %r", card.short_q(), card.deck)
        logger.info("[dry-run] %s", result.summary())
        return result

    version = client.ping()
    logger.debug("AnkiConnect API version: %s", version)

    synced: list[Card] = []
    for card in importable:
        logger.debug("Adding card %r (deck=%r, tag=%r)",
                     card.short_q(), card.deck, card.category)
        try:
            client.ensure_deck(card.deck)
            client.add_note(card)
        except AnkiConnectError as e:
            if "duplicate" in str(e).lower():
                logger.warning("Skipping duplicate card %r: %s", card.short_q(), e)
                result.skipped += 1
                synced.append(card)
            else:
                logger.error("Failed to add %r: %s", card.short_q(), e)
                result.failed += 1
                result.errors.append(str(e))
            continue
        result.added += 1
        synced.append(card)

    if synced:
        for card in sorted(synced, key=lambda c: c.block_start, reverse=True):
            lines = set_imported(lines, card, today)
        write_file_atomic(path, lines)
        logger.info("Wrote Imported dates for %d card(s)", len(synced))

    logger.info("Sync complete: %s", result.summary())
    return result
