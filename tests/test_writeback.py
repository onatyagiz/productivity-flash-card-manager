from __future__ import annotations

import pytest

from flashcards.parser import parse_file, parse_lines
from flashcards.writeback import set_deck, set_imported, set_qa, write_file_atomic


def test_sets_date_on_empty_imported(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_imported(lines, cards[0], "2026-07-31")
    block = "".join(new_lines[cards[0].block_start:cards[0].block_end])
    assert "* **Imported:** 2026-07-31" in block


def test_neighbouring_cards_untouched(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_imported(lines, cards[0], "2026-07-31")
    # Everything outside the first card's block is byte-identical.
    assert new_lines[:cards[0].block_start] == lines[:cards[0].block_start]
    assert new_lines[cards[0].block_end:] == lines[cards[0].block_end:]


def test_does_not_duplicate_imported_key(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_imported(lines, cards[0], "2026-07-31")
    block = "".join(new_lines[cards[0].block_start:cards[0].block_end + 1])
    assert block.count("**Imported:**") == 1


def test_replaces_existing_date(valid_md):
    cards, _, lines = parse_file(valid_md)
    already = cards[1]  # Imported: 2026-07-30
    new_lines = set_imported(lines, already, "2026-08-01")
    block = "".join(new_lines[already.block_start:already.block_end])
    assert "* **Imported:** 2026-08-01" in block
    assert "2026-07-30" not in block


def test_inserts_line_when_missing():
    text = (
        "**Q:** q1\n"
        "**A:** a1\n"
        "* **Category:** C\n"
        "* **Deck:** History\n"
        "* **Added:** 2026-01-01\n"
        "\n"
        "**Q:** q2\n"
        "**A:** a2\n"
        "* **Category:** C\n"
        "* **Deck:** History\n"
        "* **Added:** 2026-01-01\n"
    )
    lines = text.splitlines(keepends=True)
    cards, _ = parse_lines(lines)
    new_lines = set_imported(lines, cards[0], "2026-07-31")
    joined = "".join(new_lines)
    q1_part = joined.split("**Q:** q2")[0]
    assert "* **Imported:** 2026-07-31" in q1_part
    # Second card untouched.
    assert joined.count("**Imported:**") == 1


def test_set_deck_replaces_value_in_block(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_deck(lines, cards[0], "AI/ML")
    block = "".join(new_lines[cards[0].block_start:cards[0].block_end])
    assert "* **Deck:** AI/ML" in block
    assert "Software Engineering" not in block


def test_set_deck_leaves_other_cards_identical_deck_lines(valid_md):
    # Cards 0 and 1 both use "Software Engineering"; only card 0 changes.
    cards, _, lines = parse_file(valid_md)
    new_lines = set_deck(lines, cards[0], "AI/ML")
    other = "".join(new_lines[cards[1].block_start:cards[1].block_end])
    assert "* **Deck:** Software Engineering" in other
    assert new_lines[cards[0].block_end:] == lines[cards[0].block_end:]


def test_set_deck_preserves_line_ending(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_deck(lines, cards[0], "AI/ML")
    changed = [i for i, (a, b) in enumerate(zip(lines, new_lines)) if a != b]
    assert len(changed) == 1
    assert new_lines[changed[0]].endswith("\n")


def test_set_deck_is_idempotent(valid_md):
    cards, _, lines = parse_file(valid_md)
    once = set_deck(lines, cards[0], "AI/ML")
    cards2, _ = parse_lines(once)
    twice = set_deck(once, cards2[0], "AI/ML")
    assert once == twice


def test_set_deck_inserts_line_when_missing():
    lines = [
        "**Q:** q1\n",
        "**A:** a1\n",
        "* **Category:** C\n",
        "* **Added:** 2026-01-01\n",
    ]
    cards, _ = parse_lines(lines)
    new_lines = set_deck(lines, cards[0], "AI/ML")
    assert "* **Deck:** AI/ML\n" in new_lines


def test_atomic_write_roundtrip(tmp_path):
    path = tmp_path / "file.md"
    path.write_text("original\n", encoding="utf-8")
    write_file_atomic(path, ["new line 1\n", "new line 2\n"])
    assert path.read_text(encoding="utf-8") == "new line 1\nnew line 2\n"
    # No temp files left behind.
    leftovers = [p for p in tmp_path.iterdir() if p.name != "file.md"]
    assert leftovers == []


def test_set_qa_replaces_question_and_answer(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_qa(lines, cards[1], "What is a git branch?",
                       "A pointer to a commit.")
    cards2, _ = parse_lines(new_lines)
    assert cards2[1].question == "What is a git branch?"
    assert cards2[1].answer == "A pointer to a commit."
    assert cards2[1].deck == cards[1].deck
    assert cards2[1].category == cards[1].category


def test_set_qa_leaves_neighbours_byte_identical(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_qa(lines, cards[1], "What is a git branch?",
                       "A pointer to a commit.")
    assert new_lines[:cards[1].block_start] == lines[:cards[1].block_start]
    # Same number of Q/A lines (single-line answer), so the tail stays put.
    assert new_lines[cards[1].block_end:] == lines[cards[1].block_end:]


def test_set_qa_longer_answer_preserves_later_cards(valid_md):
    cards, _, lines = parse_file(valid_md)
    later_q = cards[2].question
    later_a = cards[2].answer
    new_lines = set_qa(
        lines, cards[0], cards[0].question,
        "Line one of a longer answer.\nLine two continues it.",
    )
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert cards2[0].answer == (
        "Line one of a longer answer. Line two continues it."
    )
    assert cards2[-1].question == later_q
    assert cards2[-1].answer == later_a
    assert "".join(new_lines).count("**Q:**") == len(cards)


def test_set_qa_shorter_answer_drops_continuation_lines():
    text = (
        "**Q:** multi?\n"
        "**A:** first line\n"
        "second line still in the answer\n"
        "* **Category:** C\n"
        "* **Deck:** History\n"
        "* **Added:** 2026-01-01\n"
        "\n"
        "**Q:** next?\n"
        "**A:** kept\n"
        "* **Category:** C\n"
        "* **Deck:** History\n"
        "* **Added:** 2026-01-01\n"
    )
    lines = text.splitlines(keepends=True)
    cards, _ = parse_lines(lines)
    new_lines = set_qa(lines, cards[0], "multi?", "short")
    cards2, _ = parse_lines(new_lines)
    assert cards2[0].answer == "short"
    assert "second line still in the answer" not in "".join(new_lines)
    assert cards2[1].question == "next?"
    assert cards2[1].answer == "kept"


def test_set_qa_writes_multiline_answer_as_continuations(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = set_qa(
        lines, cards[0], "Q with two lines of answer?",
        "First sentence.\nSecond sentence.",
    )
    block = "".join(
        new_lines[cards[0].block_start:cards[0].block_start + 4]
    )
    assert block.startswith("**Q:** Q with two lines of answer?\n")
    assert "**A:** First sentence.\n" in block
    assert "Second sentence.\n" in block


def test_set_qa_rejects_empty_fields(valid_md):
    cards, _, lines = parse_file(valid_md)
    with pytest.raises(ValueError, match="question"):
        set_qa(lines, cards[0], "   ", "an answer")
    with pytest.raises(ValueError, match="answer"):
        set_qa(lines, cards[0], "a question", "\n")


def test_set_qa_errors_when_answer_line_missing():
    lines = [
        "**Q:** no answer line\n",
        "* **Category:** C\n",
        "* **Deck:** History\n",
        "* **Added:** 2026-01-01\n",
    ]
    cards, issues = parse_lines(lines)
    assert cards  # parser still yields a card
    with pytest.raises(ValueError, match=r"\*\*A:\*\*"):
        set_qa(lines, cards[0], "no answer line", "now there is one")
