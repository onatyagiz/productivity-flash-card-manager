"""Pure planning logic for deck-to-deck card migration."""

from __future__ import annotations

import pytest

from flashcards.deck_migration import (
    MigrationError,
    build_query,
    plan_migration,
)
from flashcards.models import Card


def mk_card(question: str, deck: str, category: str = "Git",
            imported: str | None = "2026-08-01", line: int = 0) -> Card:
    return Card(
        question=question,
        answer="an answer",
        category=category,
        deck=deck,
        added="2026-07-01",
        imported=imported,
        q_line=line,
        block_start=line,
        block_end=line + 6,
    )


def mk_info(card_id: int, front: str, deck: str = "Software Engineering",
            queue: int = 2, ctype: int = 2) -> dict:
    return {
        "cardId": card_id,
        "deckName": deck,
        "queue": queue,
        "type": ctype,
        "fields": {"Front": {"value": front}},
    }


def test_build_query_deck_only():
    assert build_query("Software Engineering") == 'deck:"Software Engineering"'


def test_build_query_with_category_normalises_tag():
    assert build_query("AI/ML", "Data Engineering") == \
        'deck:"AI/ML" tag:"Data_Engineering"'


def test_plan_selects_moves_and_rewrites(taxonomy):
    md = [
        mk_card("q1", "Software Engineering", line=0),
        mk_card("q2", "Software Engineering", line=10),
        mk_card("q3", "Software Engineering", imported=None, line=20),  # pending
        mk_card("q4", "Psychology", category="Cognition", line=30),
    ]
    anki = [mk_info(1, "q1"), mk_info(2, "q2")]

    plan = plan_migration(md, anki, "Software Engineering", "Psychology", taxonomy)

    assert [m.card_id for m in plan.moves] == [1, 2]
    assert [c.question for c in plan.md_rewrites] == ["q1", "q2", "q3"]
    assert plan.pending_rewrites == 1
    assert plan.md_only == []
    assert plan.anki_only == []


def test_plan_category_filter_narrows_md_side(taxonomy):
    md = [
        mk_card("q1", "Software Engineering", category="Git", line=0),
        mk_card("q2", "Software Engineering", category="Data Engineering", line=10),
    ]
    anki = [mk_info(1, "q1")]  # the Anki side is already query-filtered

    plan = plan_migration(md, anki, "Software Engineering", "Psychology",
                          taxonomy, category="Git")

    assert [c.question for c in plan.md_rewrites] == ["q1"]


def test_plan_reports_discrepancies_without_blocking(taxonomy):
    md = [
        mk_card("imported but missing in Anki", "Software Engineering", line=0),
        mk_card("q2", "Software Engineering", line=10),
    ]
    anki = [mk_info(2, "q2"), mk_info(9, "only in Anki")]

    plan = plan_migration(md, anki, "Software Engineering", "Psychology", taxonomy)

    assert [c.question for c in plan.md_only] == ["imported but missing in Anki"]
    assert [m.front for m in plan.anki_only] == ["only in Anki"]
    # Neither discrepancy removes anything from the work lists.
    assert [m.card_id for m in plan.moves] == [2, 9]
    assert len(plan.md_rewrites) == 2


def test_plan_counts_queue_states(taxonomy):
    md = [mk_card("q1", "Software Engineering")]
    anki = [
        mk_info(1, "q1", queue=0),
        mk_info(2, "n1", queue=1),
        mk_info(3, "n2", queue=2),
        mk_info(4, "n3", queue=-1),
    ]
    plan = plan_migration(md, anki, "Software Engineering", "Psychology", taxonomy)
    assert plan.queue_counts == {"new": 1, "learning": 1, "review": 1,
                                 "suspended": 1}


def test_plan_excludes_cards_parked_in_filtered_decks(taxonomy):
    md = [mk_card("q1", "Software Engineering")]
    anki = [
        mk_info(1, "q1"),
        mk_info(2, "parked", deck="Cram session"),  # home deck matched the query
    ]
    plan = plan_migration(md, anki, "Software Engineering", "Psychology", taxonomy)
    assert [m.card_id for m in plan.moves] == [1]
    assert [m.card_id for m in plan.excluded_filtered] == [2]
    assert "suspended" not in plan.queue_counts  # only moved cards are counted


def test_plan_rejects_same_deck(taxonomy):
    with pytest.raises(MigrationError, match="same deck"):
        plan_migration([], [], "Psychology", "Psychology", taxonomy)


def test_plan_rejects_proposed_target_with_promotion_hint(taxonomy):
    with pytest.raises(MigrationError, match="decks add"):
        plan_migration([], [], "Software Engineering", "Philosophy", taxonomy)


def test_plan_rejects_unknown_target(taxonomy):
    with pytest.raises(MigrationError, match="not an approved deck"):
        plan_migration([], [], "Software Engineering", "Nope", taxonomy)


def test_plan_rejects_empty_selection(taxonomy):
    with pytest.raises(MigrationError, match="[Nn]o cards"):
        plan_migration([], [], "Software Engineering", "Psychology", taxonomy)
