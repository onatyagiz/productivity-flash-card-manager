"""Card validation: required fields, deck allowlist, duplicate questions."""

from __future__ import annotations

import re

from .config import Config
from .models import Card, ParseIssue


def normalise_tag(category: str) -> str:
    """Anki tags cannot contain spaces; collapse whitespace to underscores."""
    tag = re.sub(r"\s+", "_", category.strip())
    return tag


def validate_card(card: Card, config: Config) -> list[ParseIssue]:
    """Return hard errors for a single card (empty list if valid)."""
    errors: list[ParseIssue] = []
    label = card.short_q()

    if not card.question:
        errors.append(ParseIssue(card.q_line, "missing question"))
    if not card.answer:
        errors.append(ParseIssue(card.q_line, f"{label!r}: missing answer"))
    if not card.category:
        errors.append(ParseIssue(card.q_line, f"{label!r}: missing Category"))
    if not card.deck:
        errors.append(ParseIssue(card.q_line, f"{label!r}: missing Deck"))
    elif config.deck_allowlist and card.deck not in config.deck_allowlist:
        if config.unknown_deck != "warn":
            errors.append(ParseIssue(
                card.q_line,
                f"{label!r}: deck {card.deck!r} not in allowlist "
                f"{config.deck_allowlist}",
            ))
    return errors


def validate_cards(cards: list[Card], config: Config) -> tuple[list[ParseIssue], list[ParseIssue]]:
    """Return (errors, warnings) across all cards."""
    errors: list[ParseIssue] = []
    warnings: list[ParseIssue] = []
    seen_questions: dict[str, int] = {}

    for card in cards:
        label = card.short_q()
        card_errors = validate_card(card, config)
        if config.unknown_deck == "warn" and card.deck and config.deck_allowlist \
                and card.deck not in config.deck_allowlist:
            warnings.append(ParseIssue(
                card.q_line,
                f"{label!r}: deck {card.deck!r} not in allowlist "
                f"{config.deck_allowlist}",
            ))
        errors.extend(card_errors)

        key = card.question.strip().lower()
        if key and key in seen_questions:
            warnings.append(ParseIssue(
                card.q_line,
                f"duplicate question (first at line {seen_questions[key] + 1}): {label!r}",
            ))
        elif key:
            seen_questions[key] = card.q_line

    return errors, warnings


def parse_issues_for_card(card: Card, parse_issues: list[ParseIssue]) -> list[ParseIssue]:
    return [
        i for i in parse_issues
        if i.line == card.q_line or card.block_start <= i.line < card.block_end
    ]


def partition_pending(
    cards: list[Card],
    parse_issues: list[ParseIssue],
    config: Config,
) -> tuple[list[Card], list[tuple[Card, list[str]]]]:
    """Split pending cards into (importable, blocked).

    blocked entries are (card, list of human-readable skip reasons).
    Already-imported cards are ignored.
    """
    importable: list[Card] = []
    blocked: list[tuple[Card, list[str]]] = []

    for card in cards:
        if not card.is_pending:
            continue
        reasons = [
            i.message
            for i in parse_issues_for_card(card, parse_issues) + validate_card(card, config)
        ]
        seen: set[str] = set()
        unique: list[str] = []
        for r in reasons:
            if r not in seen:
                seen.add(r)
                unique.append(r)
        if unique:
            blocked.append((card, unique))
        else:
            importable.append(card)

    return importable, blocked


def log_skipped_cards(blocked: list[tuple[Card, list[str]]], *, context: str = "sync") -> None:
    """Log each skipped card with its reason(s) — goes to stderr and log file."""
    from .logging_setup import logger

    if not blocked:
        return
    logger.warning(
        "Skipping %d invalid pending card(s) during %s (left unmarked for a later fix):",
        len(blocked),
        context,
    )
    for card, reasons in blocked:
        for reason in reasons:
            logger.warning(
                "SKIP line %d | %s | %s",
                card.q_line + 1,
                card.short_q(),
                reason,
            )
