"""Milestone 1: deck allowlist CRUD and source-file deck discovery.

Written before the implementation. `deck_usage` and the near-match field on
suggestions back the "128 cards" badge and the typo hint in the approved design.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.config import Config, load_config, save_config
from flashcards.settings import (
    SettingsError,
    add_deck,
    deck_usage,
    list_decks,
    remove_deck,
    suggest_unknown_decks,
)

CARD = """**Q:** {q}
**A:** answer for {q}
* **Category:** Cat
* **Deck:** {deck}
* **Added:** 2026-07-25
* **Imported:**{imported}
"""


def make_source(tmp_path: Path, entries: list[tuple[str, str]], name: str = "cards.md") -> Path:
    """entries: (deck, imported) pairs. An empty `imported` means the card is pending."""
    blocks = [
        CARD.format(q=f"question {i}", deck=deck, imported=f" {imported}" if imported else "")
        for i, (deck, imported) in enumerate(entries)
    ]
    path = tmp_path / name
    path.write_text("# cards\n\n" + "\n".join(blocks), encoding="utf-8")
    return path


# ----------------------------------------------------------------- list/add/remove

def test_list_decks_returns_the_allowlist():
    assert list_decks(Config(deck_allowlist=["Mathematics", "English"])) == ["Mathematics", "English"]


def test_add_deck_appends_and_persists(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(deck_allowlist=["Mathematics"])
    save_config(cfg, target)

    updated = add_deck("Statistics", cfg, target)

    assert updated.deck_allowlist == ["Mathematics", "Statistics"]
    assert load_config(target).deck_allowlist == ["Mathematics", "Statistics"]


def test_add_deck_does_not_mutate_the_config_it_was_given(tmp_path):
    cfg = Config(deck_allowlist=["Mathematics"])
    add_deck("Statistics", cfg, tmp_path / "config.toml")
    assert cfg.deck_allowlist == ["Mathematics"], "add_deck should return a new Config"


def test_add_deck_strips_surrounding_whitespace(tmp_path):
    updated = add_deck("  Statistics  ", Config(deck_allowlist=[]), tmp_path / "config.toml")
    assert updated.deck_allowlist == ["Statistics"]


def test_add_duplicate_deck_errors_and_leaves_the_file_alone(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(deck_allowlist=["Mathematics"])
    save_config(cfg, target)

    with pytest.raises(SettingsError, match="already"):
        add_deck("Mathematics", cfg, target)

    assert load_config(target).deck_allowlist == ["Mathematics"]


def test_duplicate_check_ignores_whitespace(tmp_path):
    with pytest.raises(SettingsError, match="already"):
        add_deck("  Mathematics ", Config(deck_allowlist=["Mathematics"]), tmp_path / "c.toml")


def test_add_empty_deck_errors(tmp_path):
    with pytest.raises(SettingsError, match="empty"):
        add_deck("   ", Config(), tmp_path / "config.toml")


def test_remove_deck_persists(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(deck_allowlist=["Mathematics", "English"])
    save_config(cfg, target)

    updated = remove_deck("Mathematics", cfg, target)

    assert updated.deck_allowlist == ["English"]
    assert load_config(target).deck_allowlist == ["English"]


def test_remove_unknown_deck_errors(tmp_path):
    with pytest.raises(SettingsError, match="not on the allowlist"):
        remove_deck("Nope", Config(deck_allowlist=["Mathematics"]), tmp_path / "config.toml")


def test_remove_deck_does_not_mutate_the_config_it_was_given(tmp_path):
    cfg = Config(deck_allowlist=["Mathematics", "English"])
    remove_deck("English", cfg, tmp_path / "config.toml")
    assert cfg.deck_allowlist == ["Mathematics", "English"]


# ------------------------------------------------------------------- deck_usage

def test_deck_usage_counts_every_card_by_default(tmp_path):
    src = make_source(tmp_path, [
        ("Mathematics", ""),
        ("Mathematics", "2026-07-30"),
        ("English", ""),
    ])
    assert deck_usage(src) == {"Mathematics": 2, "English": 1}


def test_deck_usage_can_count_pending_cards_only(tmp_path):
    src = make_source(tmp_path, [
        ("Mathematics", ""),
        ("Mathematics", "2026-07-30"),
        ("English", ""),
    ])
    assert deck_usage(src, pending_only=True) == {"Mathematics": 1, "English": 1}


def test_deck_usage_ignores_cards_with_no_deck(tmp_path):
    src = make_source(tmp_path, [("", ""), ("English", "")])
    assert deck_usage(src) == {"English": 1}


def test_deck_usage_of_a_file_with_no_cards_is_empty(tmp_path):
    empty = tmp_path / "empty.md"
    empty.write_text("# nothing here\n", encoding="utf-8")
    assert deck_usage(empty) == {}


# ------------------------------------------------------- suggest_unknown_decks

def test_suggest_returns_only_decks_absent_from_the_allowlist(tmp_path):
    src = make_source(tmp_path, [("Mathematics", ""), ("Statistics", "")])
    cfg = Config(deck_allowlist=["Mathematics"])

    assert [s.name for s in suggest_unknown_decks(src, cfg)] == ["Statistics"]


def test_suggest_orders_by_card_count_then_name(tmp_path):
    src = make_source(tmp_path, [
        ("Statistics", ""), ("Statistics", ""), ("Psychology", ""), ("Anthropology", ""),
    ])
    cfg = Config(deck_allowlist=[])

    got = [(s.name, s.count) for s in suggest_unknown_decks(src, cfg)]
    assert got == [("Statistics", 2), ("Anthropology", 1), ("Psychology", 1)]


def test_suggest_considers_only_pending_cards(tmp_path):
    src = make_source(tmp_path, [("Statistics", "2026-07-30")])
    assert suggest_unknown_decks(src, Config(deck_allowlist=[])) == []


def test_suggest_flags_a_near_miss_of_an_allowlisted_deck(tmp_path):
    src = make_source(tmp_path, [("Mathmatics", "")])
    cfg = Config(deck_allowlist=["Mathematics"])

    (suggestion,) = suggest_unknown_decks(src, cfg)
    assert suggestion.name == "Mathmatics"
    assert suggestion.near_match == "Mathematics"


def test_suggest_does_not_flag_an_unrelated_name(tmp_path):
    src = make_source(tmp_path, [("Psychology", "")])
    cfg = Config(deck_allowlist=["Mathematics"])

    (suggestion,) = suggest_unknown_decks(src, cfg)
    assert suggestion.near_match is None


def test_suggest_is_empty_when_every_deck_is_allowlisted(tmp_path):
    src = make_source(tmp_path, [("Mathematics", ""), ("English", "")])
    cfg = Config(deck_allowlist=["Mathematics", "English"])
    assert suggest_unknown_decks(src, cfg) == []


def test_suggest_ignores_cards_with_no_deck(tmp_path):
    src = make_source(tmp_path, [("", "")])
    assert suggest_unknown_decks(src, Config(deck_allowlist=[])) == []


def test_suggest_on_a_missing_source_file_errors_clearly(tmp_path):
    with pytest.raises(SettingsError, match="not found"):
        suggest_unknown_decks(tmp_path / "nope.md", Config())
