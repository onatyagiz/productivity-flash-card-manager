"""Surgical write-back of Imported dates into the source Markdown file."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path

from .models import Card

IMPORTED_RE = re.compile(r"^(\*\s+\*\*Imported:\*\*)\s*.*$")
DECK_RE = re.compile(r"^(\*\s+\*\*Deck:\*\*)\s*.*$")
A_LINE_RE = re.compile(r"^\*\*A:\*\*")
META_LINE_RE = re.compile(r"^\*\s+\*\*")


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


def set_qa(lines: list[str], card: Card, question: str, answer: str) -> list[str]:
    """Return a new line list with the card's Q/A rewritten in place.

    Replaces the ``**Q:**`` line and the answer region (the ``**A:**`` line
    plus continuations up to the first metadata line). Neighbour blocks are
    left byte-identical. Multi-line answers are written as continuation
    lines the parser already joins.
    """
    question = question.strip()
    answer_parts = [p.strip() for p in answer.splitlines() if p.strip()]
    if not question:
        raise ValueError("question must be non-empty")
    if not answer_parts:
        raise ValueError("answer must be non-empty")

    start, end = card.block_start, card.block_end
    a_idx = None
    meta_idx = None
    for i in range(start, end):
        stripped = lines[i].rstrip("\n")
        if a_idx is None and A_LINE_RE.match(stripped):
            a_idx = i
        elif a_idx is not None and META_LINE_RE.match(stripped):
            meta_idx = i
            break

    if a_idx is None:
        raise ValueError("card block has no **A:** line")

    eol = "\n" if lines[start].endswith("\n") else ""
    q_line = f"**Q:** {question}{eol}"
    a_lines = [f"**A:** {answer_parts[0]}{eol}"]
    a_lines.extend(f"{part}{eol}" for part in answer_parts[1:])

    tail_start = meta_idx if meta_idx is not None else end
    return lines[:start] + [q_line] + a_lines + lines[tail_start:]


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
