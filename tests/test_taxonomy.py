from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.taxonomy import (
    ProposedDeck,
    Taxonomy,
    TaxonomyError,
    load_taxonomy,
    render_taxonomy,
    save_taxonomy,
)

VALID = """\
[categories]
names = ["Git", "Python", "AI/ML"]

[decks]
approved = ["Software Engineering", "Mathematics"]

[decks.proposed]
"Philosophy" = { added = "2026-08-07", by = "cursor" }
"""


def write_taxonomy(tmp_path: Path, text: str, name: str = "taxonomy.toml") -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_load_valid_file(tmp_path):
    tax = load_taxonomy(write_taxonomy(tmp_path, VALID))
    assert tax.categories == ["Git", "Python", "AI/ML"]
    assert tax.approved_decks == ["Software Engineering", "Mathematics"]
    assert list(tax.proposed_decks) == ["Philosophy"]
    assert tax.proposed_decks["Philosophy"].added == "2026-08-07"
    assert tax.proposed_decks["Philosophy"].by == "cursor"
    assert tax.warnings == []


def test_empty_proposed_section_is_fine(tmp_path):
    text = VALID.split("[decks.proposed]")[0]
    tax = load_taxonomy(write_taxonomy(tmp_path, text))
    assert tax.proposed_decks == {}
    assert tax.warnings == []


def test_missing_file_errors_with_setup_hint(tmp_path):
    with pytest.raises(TaxonomyError, match="not found.*create"):
        load_taxonomy(tmp_path / "nope.toml")


def test_invalid_toml_errors(tmp_path):
    path = write_taxonomy(tmp_path, "[categories\nnames = [")
    with pytest.raises(TaxonomyError, match="Invalid TOML"):
        load_taxonomy(path)


def test_missing_categories_names_errors(tmp_path):
    path = write_taxonomy(tmp_path, '[decks]\napproved = ["A"]\n')
    with pytest.raises(TaxonomyError, match=r"\[categories\].*names"):
        load_taxonomy(path)


def test_missing_decks_approved_errors(tmp_path):
    path = write_taxonomy(tmp_path, '[categories]\nnames = ["Git"]\n')
    with pytest.raises(TaxonomyError, match=r"\[decks\].*approved"):
        load_taxonomy(path)


def test_non_string_category_errors(tmp_path):
    path = write_taxonomy(
        tmp_path, '[categories]\nnames = ["Git", 3]\n[decks]\napproved = ["A"]\n'
    )
    with pytest.raises(TaxonomyError, match=r"\[categories\].*names"):
        load_taxonomy(path)


def test_malformed_proposed_entry_warned_and_ignored(tmp_path):
    text = (
        '[categories]\nnames = ["Git"]\n'
        '[decks]\napproved = ["A"]\n'
        "[decks.proposed]\n"
        '"Bad" = "just a string"\n'
        '"AlsoBad" = { added = "2026-08-07" }\n'  # missing "by"
        '"Good" = { added = "2026-08-07", by = "gemini" }\n'
    )
    tax = load_taxonomy(write_taxonomy(tmp_path, text))
    assert list(tax.proposed_decks) == ["Good"]
    assert len(tax.warnings) == 2
    assert any("Bad" in w for w in tax.warnings)
    assert any("AlsoBad" in w for w in tax.warnings)


def test_tilde_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    write_taxonomy(tmp_path, VALID)
    tax = load_taxonomy("~/taxonomy.toml")
    assert tax.categories == ["Git", "Python", "AI/ML"]


# --------------------------------------------------------------- render/save

def test_save_then_load_round_trips(tmp_path):
    tax = Taxonomy(
        categories=["Git", "AI/ML"],
        approved_decks=["Software Engineering"],
        proposed_decks={"Philosophy": ProposedDeck("2026-08-07", "cursor")},
    )
    path = save_taxonomy(tax, tmp_path / "t.toml")
    loaded = load_taxonomy(path)
    assert loaded.categories == tax.categories
    assert loaded.approved_decks == tax.approved_decks
    assert loaded.proposed_decks == tax.proposed_decks
    assert loaded.warnings == []


def test_render_quotes_special_characters(tmp_path):
    tax = Taxonomy(
        categories=['He said "hi"', "Testing/CI"],
        approved_decks=["A/B"],
    )
    path = save_taxonomy(tax, tmp_path / "t.toml")
    assert load_taxonomy(path).categories == tax.categories


def test_render_keeps_agent_contract_header():
    text = render_taxonomy(Taxonomy(categories=["Git"], approved_decks=["A"]))
    assert text.startswith("#")
    assert "[decks.proposed]" in text  # section present even when empty
