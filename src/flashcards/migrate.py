"""One-shot migration helper: backfill Deck values and Imported lines on
legacy cards that predate the full schema."""

from __future__ import annotations

import difflib
import re
from pathlib import Path

from .logging_setup import logger
from .parser import parse_file
from .writeback import write_file_atomic

DECK_EMPTY_RE = re.compile(r"^(\*\s+\*\*Deck:\*\*)\s*$")


def run_migrate(path: Path, default_deck: str, dry_run: bool = False) -> int:
    """Fill empty Deck lines with default_deck and add missing empty
    Imported lines. Returns the number of cards changed."""
    logger.info("Source file: %s", path)
    cards, _, lines = parse_file(path)
    original = list(lines)
    changed = 0

    # Process bottom-up so inserted lines don't shift earlier spans.
    for card in sorted(cards, key=lambda c: c.block_start, reverse=True):
        card_changed = False

        # Insert Imported first: a later insert at the same index lands above
        # it, giving the conventional Deck-then-Imported order.
        if card.imported is None:
            lines.insert(card.block_end, "* **Imported:**\n")
            card_changed = True

        if not card.deck:
            filled = False
            for i in range(card.block_start, card.block_end):
                stripped = lines[i].rstrip("\n")
                match = DECK_EMPTY_RE.match(stripped)
                if match:
                    eol = "\n" if lines[i].endswith("\n") else ""
                    lines[i] = f"{match.group(1)} {default_deck}{eol}"
                    filled = True
                    card_changed = True
                    break
            if not filled:
                lines.insert(card.block_end, f"* **Deck:** {default_deck}\n")
                card_changed = True

        if card_changed:
            changed += 1

    if changed == 0:
        logger.info("All %d card(s) already migrated.", len(cards))
        return 0

    if dry_run:
        diff = difflib.unified_diff(original, lines,
                                    fromfile=str(path), tofile=f"{path} (migrated)")
        print("".join(diff))
        logger.info("[dry-run] would change %d card(s)", changed)
        return changed

    write_file_atomic(path, lines)
    logger.info("Migrated %d card(s)", changed)
    return changed
