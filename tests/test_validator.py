from __future__ import annotations

from flashcards.config import Config
from flashcards.models import Card
from flashcards.validator import normalise_tag, validate_cards


def card(**kwargs) -> Card:
    defaults = dict(
        question="q?", answer="a.", category="Git",
        deck="Software Engineering", added="2026-01-01",
        imported="", q_line=0, block_start=0, block_end=6,
    )
    defaults.update(kwargs)
    return Card(**defaults)


def test_valid_card_passes(config):
    errors, warnings = validate_cards([card()], config)
    assert not errors
    assert not warnings


def test_allowlisted_deck_accepted(config):
    errors, _ = validate_cards([card(deck="Psychology")], config)
    assert not errors


def test_unknown_deck_error_mode(config):
    errors, warnings = validate_cards([card(deck="Cooking")], config)
    assert len(errors) == 1
    assert "not in allowlist" in str(errors[0])
    assert not warnings


def test_unknown_deck_warn_mode():
    cfg = Config(unknown_deck="warn")
    errors, warnings = validate_cards([card(deck="Cooking")], cfg)
    assert not errors
    assert len(warnings) == 1


def test_missing_deck_is_error(config):
    errors, _ = validate_cards([card(deck="")], config)
    assert any("missing Deck" in str(e) for e in errors)


def test_missing_category_is_error(config):
    errors, _ = validate_cards([card(category="")], config)
    assert any("missing Category" in str(e) for e in errors)


def test_missing_answer_is_error(config):
    errors, _ = validate_cards([card(answer="")], config)
    assert any("missing answer" in str(e) for e in errors)


def test_duplicate_questions_warn(config):
    c1 = card(question="What is X?", q_line=0)
    c2 = card(question="what is x?", q_line=10)  # case-insensitive match
    _, warnings = validate_cards([c1, c2], config)
    assert len(warnings) == 1
    assert "duplicate question" in str(warnings[0])


def test_tag_normalisation_spaces():
    assert normalise_tag("Data Engineering") == "Data_Engineering"


def test_tag_normalisation_special_chars():
    assert normalise_tag("  Testing/CI  ") == "Testing/CI"
    assert normalise_tag("A  B\tC") == "A_B_C"
