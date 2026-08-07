"""Card validation against the shared taxonomy: required fields, category
membership, deck approval (approved / proposed-held / unknown), duplicates."""

from __future__ import annotations

import re

from .config import Config
from .models import Card, ParseIssue
from .taxonomy import Taxonomy


def normalise_tag(category: str) -> str:
    """Anki tags cannot contain spaces; collapse whitespace to underscores."""
    tag = re.sub(r"\s+", "_", category.strip())
    return tag


def _deck_unknown(card: Card, taxonomy: Taxonomy) -> bool:
    return bool(card.deck) and card.deck not in taxonomy.approved_decks \
        and card.deck not in taxonomy.proposed_decks


def _category_unknown(card: Card, taxonomy: Taxonomy) -> bool:
    return bool(card.category) and card.category not in taxonomy.categories


def is_held(card: Card, taxonomy: Taxonomy) -> bool:
    """A held card uses a deck that is proposed but not yet approved."""
    return card.deck in taxonomy.proposed_decks


def validate_card(card: Card, config: Config, taxonomy: Taxonomy) -> list[ParseIssue]:
    """Return hard errors for a single card (empty list if valid)."""
    errors: list[ParseIssue] = []
    label = card.short_q()

    if not card.question:
        errors.append(ParseIssue(card.q_line, "missing question"))
    if not card.answer:
        errors.append(ParseIssue(card.q_line, f"{label!r}: missing answer"))
    if not card.category:
        errors.append(ParseIssue(card.q_line, f"{label!r}: missing Category"))
    elif _category_unknown(card, taxonomy) and config.unknown_category != "warn":
        errors.append(ParseIssue(
            card.q_line,
            f"{label!r}: category {card.category!r} not in the taxonomy "
            "(add it to [categories] in the taxonomy file)",
        ))
    if not card.deck:
        errors.append(ParseIssue(card.q_line, f"{label!r}: missing Deck"))
    elif _deck_unknown(card, taxonomy) and config.unknown_deck != "warn":
        errors.append(ParseIssue(
            card.q_line,
            f"{label!r}: deck {card.deck!r} not an approved deck "
            f"(approved: {taxonomy.approved_decks})",
        ))
    return errors


def validate_cards(
    cards: list[Card], config: Config, taxonomy: Taxonomy
) -> tuple[list[ParseIssue], list[ParseIssue]]:
    """Return (errors, warnings) across all cards."""
    errors: list[ParseIssue] = []
    warnings: list[ParseIssue] = []
    seen_questions: dict[str, int] = {}

    for card in cards:
        label = card.short_q()
        card_errors = validate_card(card, config, taxonomy)
        if config.unknown_deck == "warn" and _deck_unknown(card, taxonomy):
            warnings.append(ParseIssue(
                card.q_line,
                f"{label!r}: deck {card.deck!r} not an approved deck "
                f"(approved: {taxonomy.approved_decks})",
            ))
        if config.unknown_category == "warn" and _category_unknown(card, taxonomy):
            warnings.append(ParseIssue(
                card.q_line,
                f"{label!r}: category {card.category!r} not in the taxonomy",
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
    taxonomy: Taxonomy,
) -> tuple[list[Card], list[Card], list[tuple[Card, list[str]]]]:
    """Split pending cards into (importable, held, blocked).

    held cards use a proposed-but-unapproved deck: excluded from import,
    left pending, and reported until the deck is promoted or rejected.
    blocked entries are (card, list of human-readable skip reasons).
    Already-imported cards are ignored. Hard errors win over held.
    """
    importable: list[Card] = []
    held: list[Card] = []
    blocked: list[tuple[Card, list[str]]] = []

    for card in cards:
        if not card.is_pending:
            continue
        reasons = [
            i.message
            for i in parse_issues_for_card(card, parse_issues)
            + validate_card(card, config, taxonomy)
        ]
        seen: set[str] = set()
        unique: list[str] = []
        for r in reasons:
            if r not in seen:
                seen.add(r)
                unique.append(r)
        if unique:
            blocked.append((card, unique))
        elif is_held(card, taxonomy):
            held.append(card)
        else:
            importable.append(card)

    return importable, held, blocked


def log_held_cards(held: list[Card], taxonomy: Taxonomy, *,
                   context: str = "sync") -> None:
    """Loudly list cards held back by an unapproved deck, so they cannot
    silently rot. Promotion (editing the taxonomy) releases them."""
    from .logging_setup import logger

    if not held:
        return
    logger.warning(
        "HELD %d card(s) awaiting deck promotion during %s "
        "(move the deck from [decks.proposed] to approved to release them):",
        len(held),
        context,
    )
    for card in held:
        proposal = taxonomy.proposed_decks[card.deck]
        logger.warning(
            "HELD line %d | %s | deck %r proposed by %s on %s",
            card.q_line + 1,
            card.short_q(),
            card.deck,
            proposal.by,
            proposal.added,
        )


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
