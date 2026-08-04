"""Line-based parser for the flashcard Markdown format.

A card block looks like:

    **Q:** What is a Pull Request (PR)?
    **A:** A formal request to merge commits...
    * **Category:** Git
    * **Deck:** Software Engineering
    * **Added:** 2026-07-25
    * **Imported:**

Anything before the first **Q:** line (e.g. the file header) is ignored.
The parser is tolerant: malformed cards are reported as ParseIssues, not
exceptions; callers decide whether to fail.
"""

from __future__ import annotations

import re
from pathlib import Path

from .models import Card, ParseIssue

Q_RE = re.compile(r"^\*\*Q:\*\*\s*(.*)$")
A_RE = re.compile(r"^\*\*A:\*\*\s*(.*)$")
META_RE = re.compile(r"^\*\s+\*\*(Category|Deck|Added|Imported):\*\*\s*(.*)$")


def parse_lines(lines: list[str]) -> tuple[list[Card], list[ParseIssue]]:
    cards: list[Card] = []
    issues: list[ParseIssue] = []

    # Locate the start line of every card block.
    q_lines = [i for i, line in enumerate(lines) if Q_RE.match(line.rstrip("\n"))]

    for idx, start in enumerate(q_lines):
        end = q_lines[idx + 1] if idx + 1 < len(q_lines) else len(lines)
        card, card_issues = _parse_block(lines, start, end)
        if card is not None:
            cards.append(card)
        issues.extend(card_issues)

    return cards, issues


def _parse_block(lines: list[str], start: int, end: int) -> tuple[Card | None, list[ParseIssue]]:
    issues: list[ParseIssue] = []

    question = Q_RE.match(lines[start].rstrip("\n")).group(1).strip()

    answer_parts: list[str] = []
    in_answer = False
    meta: dict[str, str] = {}
    imported: str | None = None
    last_content_line = start

    for i in range(start + 1, end):
        line = lines[i].rstrip("\n")
        a_match = A_RE.match(line)
        meta_match = META_RE.match(line)

        if a_match:
            in_answer = True
            answer_parts.append(a_match.group(1).strip())
            last_content_line = i
        elif meta_match:
            in_answer = False
            key, value = meta_match.group(1), meta_match.group(2).strip()
            if key == "Imported":
                imported = value  # may be ""
            else:
                meta[key] = value
            last_content_line = i
        elif in_answer and line.strip():
            # Continuation of a multi-line answer.
            answer_parts.append(line.strip())
            last_content_line = i
        elif not line.strip():
            in_answer = False
        else:
            issues.append(ParseIssue(i, f"unrecognised line inside card: {line[:50]!r}"))

    answer = " ".join(p for p in answer_parts if p)

    card = Card(
        question=question,
        answer=answer,
        category=meta.get("Category", ""),
        deck=meta.get("Deck", ""),
        added=meta.get("Added", ""),
        imported=imported,
        q_line=start,
        block_start=start,
        block_end=last_content_line + 1,
    )

    if not question:
        issues.append(ParseIssue(start, "card has an empty question"))
    if not answer:
        issues.append(ParseIssue(start, f"card {card.short_q()!r} has no answer"))

    return card, issues


def parse_file(path: Path) -> tuple[list[Card], list[ParseIssue], list[str]]:
    """Parse a Markdown file. Returns (cards, issues, raw lines)."""
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines(keepends=True)
    cards, issues = parse_lines(lines)
    return cards, issues, lines
