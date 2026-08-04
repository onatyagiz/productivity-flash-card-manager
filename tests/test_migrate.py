from __future__ import annotations

from flashcards.migrate import run_migrate
from flashcards.parser import parse_file

LEGACY = (
    "# Software Engineering concepts — flashcards\n"
    "\n"
    "**Q:** What is a Pull Request (PR)?\n"
    "**A:** A formal request to merge.\n"
    "* **Category:** Git\n"
    "* **Added:** 2026-07-25\n"
    "* **Deck:**\n"
    "\n"
    "**Q:** What is YAML?\n"
    "**A:** A config format.\n"
    "* **Category:** Testing/CI\n"
    "* **Added:** 2026-07-25\n"
    "* **Deck:**\n"
)


def make_legacy(tmp_path):
    p = tmp_path / "legacy.md"
    p.write_text(LEGACY, encoding="utf-8")
    return p


def test_fills_empty_deck_and_adds_imported(tmp_path):
    p = make_legacy(tmp_path)
    changed = run_migrate(p, "Software Engineering")
    assert changed == 2
    cards, issues, _ = parse_file(p)
    assert not issues
    assert all(c.deck == "Software Engineering" for c in cards)
    assert all(c.imported == "" for c in cards)
    assert all(c.is_pending for c in cards)


def test_migrated_file_passes_check(tmp_path, config):
    from flashcards.validator import validate_cards
    p = make_legacy(tmp_path)
    run_migrate(p, "Software Engineering")
    cards, parse_issues, _ = parse_file(p)
    errors, _ = validate_cards(cards, config)
    assert not parse_issues
    assert not errors


def test_skips_already_migrated(tmp_path, valid_md):
    changed = run_migrate(valid_md, "Software Engineering")
    assert changed == 0


def test_dry_run_shows_diff_without_writing(tmp_path, capsys):
    p = make_legacy(tmp_path)
    before = p.read_text(encoding="utf-8")
    changed = run_migrate(p, "Software Engineering", dry_run=True)
    assert changed == 2
    assert p.read_text(encoding="utf-8") == before
    out = capsys.readouterr().out
    assert "+* **Imported:**" in out
    assert "Software Engineering" in out


def test_header_preserved(tmp_path):
    p = make_legacy(tmp_path)
    run_migrate(p, "Software Engineering")
    text = p.read_text(encoding="utf-8")
    assert text.startswith("# Software Engineering concepts — flashcards\n")
