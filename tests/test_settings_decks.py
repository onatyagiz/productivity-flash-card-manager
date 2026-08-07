"""Deck management against the shared taxonomy, and source-file deck discovery.

list/add/remove operate on [decks].approved in taxonomy.toml; adding a name
that is currently proposed PROMOTES it. `deck_usage` and the near-match field
on suggestions back the "128 cards" badge and the typo hint.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.settings import (
    SettingsError,
    add_category,
    add_deck,
    deck_usage,
    list_decks,
    reject_deck,
    remove_category,
    remove_deck,
    suggest_unknown_decks,
)
from flashcards.taxonomy import Taxonomy, load_taxonomy

from conftest import taxonomy_toml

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


def tax_file(tmp_path: Path, **kwargs) -> Path:
    path = tmp_path / "taxonomy.toml"
    path.write_text(taxonomy_toml(**kwargs), encoding="utf-8")
    return path


# ----------------------------------------------------------------- list/add/remove

def test_list_decks_returns_the_approved_decks():
    tax = Taxonomy(categories=[], approved_decks=["Mathematics", "English"])
    assert list_decks(tax) == ["Mathematics", "English"]


def test_add_deck_appends_and_persists(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics",))

    updated = add_deck("Statistics", load_taxonomy(path), path)

    assert updated.approved_decks == ["Mathematics", "Statistics"]
    assert load_taxonomy(path).approved_decks == ["Mathematics", "Statistics"]


def test_add_deck_does_not_mutate_the_taxonomy_it_was_given(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics",))
    tax = load_taxonomy(path)
    add_deck("Statistics", tax, path)
    assert tax.approved_decks == ["Mathematics"], "add_deck should return a new Taxonomy"


def test_add_deck_strips_surrounding_whitespace(tmp_path):
    path = tax_file(tmp_path, approved=())
    updated = add_deck("  Statistics  ", load_taxonomy(path), path)
    assert updated.approved_decks == ["Statistics"]


def test_add_duplicate_deck_errors_and_leaves_the_file_alone(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics",))
    before = path.read_text(encoding="utf-8")

    with pytest.raises(SettingsError, match="already"):
        add_deck("Mathematics", load_taxonomy(path), path)

    assert path.read_text(encoding="utf-8") == before


def test_duplicate_check_ignores_whitespace(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics",))
    with pytest.raises(SettingsError, match="already"):
        add_deck("  Mathematics ", load_taxonomy(path), path)


def test_add_empty_deck_errors(tmp_path):
    path = tax_file(tmp_path)
    with pytest.raises(SettingsError, match="empty"):
        add_deck("   ", load_taxonomy(path), path)


def test_add_promotes_a_proposed_deck(tmp_path):
    path = tax_file(
        tmp_path,
        approved=("Mathematics",),
        proposed={"Philosophy": ("2026-08-07", "cursor")},
    )

    updated = add_deck("Philosophy", load_taxonomy(path), path)

    assert updated.approved_decks == ["Mathematics", "Philosophy"]
    assert "Philosophy" not in updated.proposed_decks
    reloaded = load_taxonomy(path)
    assert "Philosophy" in reloaded.approved_decks
    assert "Philosophy" not in reloaded.proposed_decks


def test_remove_deck_persists(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics", "English"))

    updated = remove_deck("Mathematics", load_taxonomy(path), path)

    assert updated.approved_decks == ["English"]
    assert load_taxonomy(path).approved_decks == ["English"]


def test_remove_unknown_deck_errors(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics",))
    with pytest.raises(SettingsError, match="not an approved deck"):
        remove_deck("Nope", load_taxonomy(path), path)


def test_remove_deck_does_not_mutate_the_taxonomy_it_was_given(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics", "English"))
    tax = load_taxonomy(path)
    remove_deck("English", tax, path)
    assert tax.approved_decks == ["Mathematics", "English"]


# ------------------------------------------------------------------ reject/promote

def test_reject_proposed_deck_removes_it(tmp_path):
    path = tax_file(
        tmp_path,
        approved=("Mathematics",),
        proposed={"Philosophy": ("2026-08-07", "cursor")},
    )

    updated = reject_deck("Philosophy", load_taxonomy(path), path)

    assert updated.proposed_decks == {}
    assert updated.approved_decks == ["Mathematics"]
    reloaded = load_taxonomy(path)
    assert reloaded.proposed_decks == {}
    assert reloaded.approved_decks == ["Mathematics"]


def test_reject_unknown_proposed_deck_errors(tmp_path):
    path = tax_file(tmp_path, approved=("Mathematics",))
    with pytest.raises(SettingsError, match="not a proposed deck"):
        reject_deck("Nope", load_taxonomy(path), path)


# ------------------------------------------------------------------- categories

def test_add_category_appends_and_persists(tmp_path):
    path = tax_file(tmp_path, categories=("Git",))

    updated = add_category("AI/ML", load_taxonomy(path), path)

    assert updated.categories == ["Git", "AI/ML"]
    assert load_taxonomy(path).categories == ["Git", "AI/ML"]


def test_add_duplicate_category_errors(tmp_path):
    path = tax_file(tmp_path, categories=("Git",))
    with pytest.raises(SettingsError, match="already"):
        add_category(" Git ", load_taxonomy(path), path)


def test_add_empty_category_errors(tmp_path):
    path = tax_file(tmp_path)
    with pytest.raises(SettingsError, match="empty"):
        add_category("  ", load_taxonomy(path), path)


def test_remove_category_persists(tmp_path):
    path = tax_file(tmp_path, categories=("Git", "AI/ML"))

    updated = remove_category("Git", load_taxonomy(path), path)

    assert updated.categories == ["AI/ML"]
    assert load_taxonomy(path).categories == ["AI/ML"]


def test_remove_unknown_category_errors(tmp_path):
    path = tax_file(tmp_path, categories=("Git",))
    with pytest.raises(SettingsError, match="not a category"):
        remove_category("Nope", load_taxonomy(path), path)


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

def test_suggest_returns_only_decks_absent_from_the_taxonomy(tmp_path):
    src = make_source(tmp_path, [("Mathematics", ""), ("Statistics", "")])
    tax = Taxonomy(categories=[], approved_decks=["Mathematics"])

    assert [s.name for s in suggest_unknown_decks(src, tax)] == ["Statistics"]


def test_suggest_excludes_proposed_decks(tmp_path):
    """A proposed deck is already in the pipeline — not a new suggestion."""
    from flashcards.taxonomy import ProposedDeck

    src = make_source(tmp_path, [("Philosophy", "")])
    tax = Taxonomy(
        categories=[],
        approved_decks=["Mathematics"],
        proposed_decks={"Philosophy": ProposedDeck("2026-08-07", "cursor")},
    )
    assert suggest_unknown_decks(src, tax) == []


def test_suggest_orders_by_card_count_then_name(tmp_path):
    src = make_source(tmp_path, [
        ("Statistics", ""), ("Statistics", ""), ("Psychology", ""), ("Anthropology", ""),
    ])
    tax = Taxonomy(categories=[], approved_decks=[])

    got = [(s.name, s.count) for s in suggest_unknown_decks(src, tax)]
    assert got == [("Statistics", 2), ("Anthropology", 1), ("Psychology", 1)]


def test_suggest_considers_only_pending_cards(tmp_path):
    src = make_source(tmp_path, [("Statistics", "2026-07-30")])
    assert suggest_unknown_decks(src, Taxonomy(categories=[], approved_decks=[])) == []


def test_suggest_flags_a_near_miss_of_an_approved_deck(tmp_path):
    src = make_source(tmp_path, [("Mathmatics", "")])
    tax = Taxonomy(categories=[], approved_decks=["Mathematics"])

    (suggestion,) = suggest_unknown_decks(src, tax)
    assert suggestion.name == "Mathmatics"
    assert suggestion.near_match == "Mathematics"


def test_suggest_does_not_flag_an_unrelated_name(tmp_path):
    src = make_source(tmp_path, [("Psychology", "")])
    tax = Taxonomy(categories=[], approved_decks=["Mathematics"])

    (suggestion,) = suggest_unknown_decks(src, tax)
    assert suggestion.near_match is None


def test_suggest_is_empty_when_every_deck_is_approved(tmp_path):
    src = make_source(tmp_path, [("Mathematics", ""), ("English", "")])
    tax = Taxonomy(categories=[], approved_decks=["Mathematics", "English"])
    assert suggest_unknown_decks(src, tax) == []


def test_suggest_ignores_cards_with_no_deck(tmp_path):
    src = make_source(tmp_path, [("", "")])
    assert suggest_unknown_decks(src, Taxonomy(categories=[], approved_decks=[])) == []


def test_suggest_on_a_missing_source_file_errors_clearly(tmp_path):
    with pytest.raises(SettingsError, match="not found"):
        suggest_unknown_decks(tmp_path / "nope.md", Taxonomy(categories=[], approved_decks=[]))
