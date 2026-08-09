"""Deck-to-deck card migration: pure planning plus the AnkiConnect apply.

The plan joins the Anki side (cards physically in the source deck) to the
Markdown side (card blocks with a matching ``Deck:`` line) on the Front
field — the same convention ``AnkiClient.find_duplicate`` uses. See
docs/superpowers/plans/2026-08-09-deck-migration-plan.md.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .anki import AnkiClient
from .models import Card
from .taxonomy import Taxonomy
from .validator import normalise_tag
from .writeback import set_deck, write_file_atomic


class MigrationError(Exception):
    """User-fixable problem with a migration request."""


QUEUE_LABELS = {
    0: "new",
    1: "learning",
    2: "review",
    3: "learning",  # day-learning
    -1: "suspended",
    -2: "buried",
    -3: "buried",
}


@dataclass
class AnkiCardInfo:
    card_id: int
    front: str
    deck: str
    queue: int
    type: int

    @classmethod
    def from_info(cls, info: dict) -> AnkiCardInfo:
        return cls(
            card_id=int(info["cardId"]),
            front=info["fields"]["Front"]["value"],
            deck=info["deckName"],
            queue=int(info["queue"]),
            type=int(info["type"]),
        )

    @property
    def queue_label(self) -> str:
        return QUEUE_LABELS.get(self.queue, "other")


@dataclass
class MigrationPlan:
    from_deck: str
    to_deck: str
    category: str | None
    moves: list[AnkiCardInfo] = field(default_factory=list)
    md_rewrites: list[Card] = field(default_factory=list)
    # Cards whose home deck matched the query but which currently sit in a
    # filtered deck — moving them there is ambiguous, so they are skipped.
    excluded_filtered: list[AnkiCardInfo] = field(default_factory=list)
    # Imported Markdown cards with no Anki match in the source deck.
    md_only: list[Card] = field(default_factory=list)
    # Anki cards with no Markdown block (predate the tool / other file).
    anki_only: list[AnkiCardInfo] = field(default_factory=list)
    queue_counts: dict[str, int] = field(default_factory=dict)

    @property
    def pending_rewrites(self) -> int:
        return sum(1 for c in self.md_rewrites if c.is_pending)


def build_query(from_deck: str, category: str | None = None) -> str:
    """The Anki search query selecting the migration's Anki side."""
    escaped = from_deck.replace('"', '\\"')
    query = f'deck:"{escaped}"'
    if category:
        query += f' tag:"{normalise_tag(category)}"'
    return query


def _check_target(from_deck: str, to_deck: str, taxonomy: Taxonomy) -> None:
    if from_deck == to_deck:
        raise MigrationError("From and to are the same deck — nothing to migrate.")
    if to_deck in taxonomy.approved_decks:
        return
    if to_deck in taxonomy.proposed_decks:
        proposal = taxonomy.proposed_decks[to_deck]
        raise MigrationError(
            f"Target deck {to_deck!r} is proposed (by {proposal.by} on "
            f"{proposal.added}) but not approved — promote it first with: "
            f"flashcards decks add {to_deck!r}"
        )
    raise MigrationError(
        f"Target deck {to_deck!r} is not an approved deck — approve it first "
        f"with: flashcards decks add {to_deck!r}"
    )


def _category_matches(card: Card, category: str | None) -> bool:
    if category is None:
        return True
    return normalise_tag(card.category) == normalise_tag(category)


def plan_migration(
    md_cards: list[Card],
    anki_infos: list[dict],
    from_deck: str,
    to_deck: str,
    taxonomy: Taxonomy,
    category: str | None = None,
) -> MigrationPlan:
    """Build the migration plan. Pure function: no I/O, nothing is changed.

    ``anki_infos`` are raw ``cardsInfo`` payloads for the cards the search
    query matched; the Markdown side is filtered here.
    """
    _check_target(from_deck, to_deck, taxonomy)

    plan = MigrationPlan(from_deck=from_deck, to_deck=to_deck, category=category)

    for info in anki_infos:
        card = AnkiCardInfo.from_info(info)
        # A deckName differing from the queried deck means the card is
        # temporarily in a filtered deck (search matches the home deck).
        if card.deck != from_deck:
            plan.excluded_filtered.append(card)
        else:
            plan.moves.append(card)

    plan.md_rewrites = [
        c for c in md_cards
        if c.deck == from_deck and _category_matches(c, category)
    ]

    if not plan.moves and not plan.md_rewrites:
        raise MigrationError(
            f"No cards found in deck {from_deck!r}"
            + (f" with category {category!r}" if category else "")
            + " — nothing to migrate."
        )

    fronts_moving = {m.front for m in plan.moves}
    questions = {c.question for c in plan.md_rewrites}
    plan.md_only = [
        c for c in plan.md_rewrites
        if not c.is_pending and c.question not in fronts_moving
    ]
    plan.anki_only = [m for m in plan.moves if m.front not in questions]

    for move in plan.moves:
        label = move.queue_label
        plan.queue_counts[label] = plan.queue_counts.get(label, 0) + 1

    return plan


@dataclass
class MigrationResult:
    moved: int = 0
    rewritten: int = 0

    def summary(self) -> str:
        return f"moved={self.moved} rewritten={self.rewritten}"


def run_migration(plan: MigrationPlan, client: AnkiClient, path: Path,
                  lines: list[str]) -> MigrationResult:
    """Apply a plan: one changeDeck batch, then the Markdown rewrites."""
    result = MigrationResult()

    if plan.moves:
        client.change_deck([m.card_id for m in plan.moves], plan.to_deck)
        result.moved = len(plan.moves)

    if plan.md_rewrites:
        # Reverse block order so an inserted Deck: line cannot shift the
        # blocks of cards still to be rewritten.
        for card in sorted(plan.md_rewrites, key=lambda c: c.block_start,
                           reverse=True):
            lines = set_deck(lines, card, plan.to_deck)
        write_file_atomic(path, lines)
        result.rewritten = len(plan.md_rewrites)

    return result
