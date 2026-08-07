from __future__ import annotations

from flashcards.card_format import load_format
from flashcards.parser import parse_file
from flashcards.reformat import run_reformat

FMT = load_format()

# Old cards: no Imported line at all, and a Deck line that is present but blank.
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


def field_lines(text: str, key: str) -> int:
    return sum(1 for line in text.splitlines() if line.startswith(f"* **{key}:**"))


def test_adds_the_missing_imported_line(tmp_path):
    p = make_legacy(tmp_path)
    result = run_reformat(p, FMT)
    assert result.changed == 2
    cards, issues, _ = parse_file(p)
    assert not issues
    assert all(c.imported == "" for c in cards)
    assert all(c.is_pending for c in cards)


def test_never_invents_a_deck(tmp_path):
    """The whole point of dropping --deck: a blank Deck stays blank so the
    user decides, and sync keeps naming the card in its SKIP warnings."""
    p = make_legacy(tmp_path)
    run_reformat(p, FMT)
    cards, _, _ = parse_file(p)
    assert all(c.deck == "" for c in cards)
    assert field_lines(p.read_text(encoding="utf-8"), "Deck") == 2


def test_reformatted_file_has_every_declared_field(tmp_path):
    p = make_legacy(tmp_path)
    run_reformat(p, FMT)
    text = p.read_text(encoding="utf-8")
    cards, parse_issues, _ = parse_file(p)
    assert not parse_issues
    for key in FMT.field_keys:
        assert field_lines(text, key) == len(cards), f"{key} missing on some card"


def test_adds_fields_that_are_absent_entirely(tmp_path):
    p = tmp_path / "bare.md"
    p.write_text("**Q:** q?\n**A:** a.\n", encoding="utf-8")
    assert run_reformat(p, FMT).changed == 1
    text = p.read_text(encoding="utf-8")
    assert text == (
        "**Q:** q?\n"
        "**A:** a.\n"
        "* **Category:**\n"
        "* **Deck:**\n"
        "* **Added:**\n"
        "* **Imported:**\n"
    )


def test_leaves_existing_values_alone(tmp_path):
    p = tmp_path / "full.md"
    original = (
        "**Q:** q?\n"
        "**A:** a.\n"
        "* **Category:** Git\n"
        "* **Deck:** Software Engineering\n"
        "* **Added:** 2026-07-25\n"
        "* **Imported:** 2026-07-31\n"
    )
    p.write_text(original, encoding="utf-8")
    assert run_reformat(p, FMT).changed == 0
    assert p.read_text(encoding="utf-8") == original


def test_skips_already_reformatted(tmp_path, valid_md):
    assert run_reformat(valid_md, FMT).changed == 0


def test_dry_run_returns_diff_without_writing(tmp_path):
    p = make_legacy(tmp_path)
    before = p.read_text(encoding="utf-8")
    result = run_reformat(p, FMT, dry_run=True)
    assert result.changed == 2
    assert p.read_text(encoding="utf-8") == before
    assert "+* **Imported:**" in result.diff


def test_header_preserved(tmp_path):
    p = make_legacy(tmp_path)
    run_reformat(p, FMT)
    text = p.read_text(encoding="utf-8")
    assert text.startswith("# Software Engineering concepts — flashcards\n")
