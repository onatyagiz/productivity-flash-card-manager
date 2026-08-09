"""Surgical write-back of Imported dates into the source Markdown file."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from .models import Card

IMPORTED_RE = re.compile(r"^(\*\s+\*\*Imported:\*\*)\s*.*$")
DECK_RE = re.compile(r"^(\*\s+\*\*Deck:\*\*)\s*.*$")


def set_imported(lines: list[str], card: Card, date: str) -> list[str]:
    """Return a new line list with the card's Imported line set to `date`.

    If the card block has an Imported line, its value is replaced; otherwise a
    new line is inserted at the end of the block. Only the target card's block
    is touched.
    """
    new_lines = list(lines)

    for i in range(card.block_start, card.block_end):
        stripped = new_lines[i].rstrip("\n")
        match = IMPORTED_RE.match(stripped)
        if match:
            eol = "\n" if new_lines[i].endswith("\n") else ""
            new_lines[i] = f"{match.group(1)} {date}{eol}"
            return new_lines

    insert_at = card.block_end
    eol = "\n"
    new_lines.insert(insert_at, f"* **Imported:** {date}{eol}")
    return new_lines


def set_deck(lines: list[str], card: Card, deck: str) -> list[str]:
    """Return a new line list with the card's Deck line set to `deck`.

    Mirror of set_imported: replace within the card's block only, insert at
    the block end if the line is missing.
    """
    new_lines = list(lines)

    for i in range(card.block_start, card.block_end):
        stripped = new_lines[i].rstrip("\n")
        match = DECK_RE.match(stripped)
        if match:
            eol = "\n" if new_lines[i].endswith("\n") else ""
            new_lines[i] = f"{match.group(1)} {deck}{eol}"
            return new_lines

    new_lines.insert(card.block_end, f"* **Deck:** {deck}\n")
    return new_lines


def write_file_atomic(path: Path, lines: list[str]) -> None:
    """Write lines to path atomically (temp file in same dir + os.replace)."""
    fd, tmp_path = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.writelines(lines)
        os.replace(tmp_path, path)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise
