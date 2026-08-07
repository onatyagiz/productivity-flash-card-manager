from __future__ import annotations

from flashcards.config import Config
from flashcards.models import Card
from flashcards.validator import normalise_tag, partition_pending, validate_cards


def card(**kwargs) -> Card:
    defaults = dict(
        question="q?", answer="a.", category="Git",
        deck="Software Engineering", added="2026-01-01",
        imported="", q_line=0, block_start=0, block_end=6,
    )
    defaults.update(kwargs)
    return Card(**defaults)


def test_valid_card_passes(config, taxonomy):
    errors, warnings = validate_cards([card()], config, taxonomy)
    assert not errors
    assert not warnings


def test_approved_deck_accepted(config, taxonomy):
    errors, _ = validate_cards([card(deck="Psychology")], config, taxonomy)
    assert not errors


def test_unknown_deck_error_mode(config, taxonomy):
    errors, warnings = validate_cards([card(deck="Cooking")], config, taxonomy)
    assert len(errors) == 1
    assert "not an approved deck" in str(errors[0])
    assert not warnings


def test_unknown_deck_warn_mode(taxonomy):
    cfg = Config(unknown_deck="warn")
    errors, warnings = validate_cards([card(deck="Cooking")], cfg, taxonomy)
    assert not errors
    assert len(warnings) == 1


def test_proposed_deck_is_not_an_error(config, taxonomy):
    errors, warnings = validate_cards([card(deck="Philosophy")], config, taxonomy)
    assert not errors
    assert not warnings


def test_unknown_category_error_mode(config, taxonomy):
    errors, warnings = validate_cards([card(category="Cooking")], config, taxonomy)
    assert len(errors) == 1
    assert "not in the taxonomy" in str(errors[0])
    assert not warnings


def test_unknown_category_warn_mode(taxonomy):
    cfg = Config(unknown_category="warn")
    errors, warnings = validate_cards([card(category="Cooking")], cfg, taxonomy)
    assert not errors
    assert len(warnings) == 1


def test_missing_deck_is_error(config, taxonomy):
    errors, _ = validate_cards([card(deck="")], config, taxonomy)
    assert any("missing Deck" in str(e) for e in errors)


def test_missing_category_is_error(config, taxonomy):
    errors, _ = validate_cards([card(category="")], config, taxonomy)
    assert any("missing Category" in str(e) for e in errors)


def test_missing_answer_is_error(config, taxonomy):
    errors, _ = validate_cards([card(answer="")], config, taxonomy)
    assert any("missing answer" in str(e) for e in errors)


def test_duplicate_questions_warn(config, taxonomy):
    c1 = card(question="What is X?", q_line=0)
    c2 = card(question="what is x?", q_line=10)  # case-insensitive match
    _, warnings = validate_cards([c1, c2], config, taxonomy)
    assert len(warnings) == 1
    assert "duplicate question" in str(warnings[0])


# ----------------------------------------------------------- partition_pending

def test_partition_valid_card_importable(config, taxonomy):
    importable, held, blocked = partition_pending([card()], [], config, taxonomy)
    assert len(importable) == 1
    assert held == []
    assert blocked == []


def test_partition_holds_proposed_deck(config, taxonomy):
    c = card(deck="Philosophy")
    importable, held, blocked = partition_pending([c], [], config, taxonomy)
    assert importable == []
    assert held == [c]
    assert blocked == []


def test_partition_hard_errors_win_over_held(config, taxonomy):
    c = card(deck="Philosophy", answer="")
    importable, held, blocked = partition_pending([c], [], config, taxonomy)
    assert importable == []
    assert held == []
    assert len(blocked) == 1


def test_partition_ignores_already_imported(config, taxonomy):
    c = card(deck="Philosophy", imported="2026-01-02")
    importable, held, blocked = partition_pending([c], [], config, taxonomy)
    assert (importable, held, blocked) == ([], [], [])


# ------------------------------------------------------------- normalise_tag

def test_tag_normalisation_spaces():
    assert normalise_tag("Data Engineering") == "Data_Engineering"


def test_tag_normalisation_special_chars():
    assert normalise_tag("  Testing/CI  ") == "Testing/CI"
    assert normalise_tag("A  B\tC") == "A_B_C"
