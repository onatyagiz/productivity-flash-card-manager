"""Bring old cards up to the current layout by adding the metadata lines they
are missing. Values are never invented: a card with no deck gets an empty
`Deck:` line to fill in, not a guess."""

from __future__ import annotations

import difflib
from dataclasses import dataclass
from pathlib import Path

from .card_format import CardFormat
from .logging_setup import logger
from .parser import parse_file
from .writeback import write_file_atomic


@dataclass
class ReformatResult:
    changed: int = 0
    diff: str = ""


def run_reformat(path: Path, fmt: CardFormat, dry_run: bool = False) -> ReformatResult:
    """Insert every field the format declares but a card lacks. Existing lines
    are left untouched — nothing is reordered, rewritten or removed."""
    logger.info("Source file: %s", path)
    logger.info("Card format: %s (v%d)", fmt.name, fmt.version)
    cards, _, lines = parse_file(path)
    original = list(lines)
    changed = 0

    # Process bottom-up so inserted lines don't shift earlier spans.
    for card in sorted(cards, key=lambda c: c.block_start, reverse=True):
        block = lines[card.block_start:card.block_end]
        missing = [f for f in fmt.fields if not f.present_in(block)]
        if not missing:
            continue
        # Reversed: successive inserts at one index stack upwards, so this
        # leaves the new lines in the order the format declares them.
        for field in reversed(missing):
            lines.insert(card.block_end, f"{field.template}\n")
        changed += 1

    if changed == 0:
        logger.info("All %d card(s) already match the format.", len(cards))
        return ReformatResult()

    diff = "".join(difflib.unified_diff(
        original, lines,
        fromfile=str(path), tofile=f"{path} (reformatted)",
    ))

    if dry_run:
        logger.info("[dry-run] would change %d card(s)", changed)
        return ReformatResult(changed=changed, diff=diff)

    write_file_atomic(path, lines)
    logger.info("Reformatted %d card(s)", changed)
    return ReformatResult(changed=changed, diff=diff)
