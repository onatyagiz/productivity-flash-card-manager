from __future__ import annotations

import pytest

from flashcards.parser import parse_file, parse_lines
from flashcards.writeback import (
    append_cards,
    delete_block,
    set_deck,
    set_imported,
    set_qa,
    write_file_atomic,
)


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


# --------------------------------------------------------------- append_cards

NEW_CARDS = [
    {"question": "What is a prerequisite?", "answer": "Background needed first.",
     "category": "Git", "deck": "Software Engineering"},
    {"question": "What is a commit?", "answer": "A snapshot of the repo.",
     "category": "Git", "deck": "Software Engineering"},
]


def test_append_cards_writes_canonical_pending_blocks(valid_md):
    _, _, lines = parse_file(valid_md)
    new_lines = append_cards(lines, NEW_CARDS, added="2026-08-22")
    text = "".join(new_lines)
    assert (
        "**Q:** What is a prerequisite?\n"
        "**A:** Background needed first.\n"
        "* **Category:** Git\n"
        "* **Deck:** Software Engineering\n"
        "* **Added:** 2026-08-22\n"
        "* **Imported:**\n"
    ) in text
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert [c.question for c in cards2[-2:]] == [
        "What is a prerequisite?", "What is a commit?"]
    # New blocks are pending: no Imported date.
    assert all(not c.imported for c in cards2[-2:])


def test_append_cards_keeps_existing_content_intact(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = append_cards(lines, NEW_CARDS, added="2026-08-22")
    assert new_lines[:len(lines)] == lines
    cards2, _ = parse_lines(new_lines)
    assert len(cards2) == len(cards) + 2


def test_append_cards_separates_blocks_with_single_blank_lines(valid_md):
    _, _, lines = parse_file(valid_md)
    new_lines = append_cards(lines, NEW_CARDS, added="2026-08-22")
    assert "\n\n\n" not in "".join(new_lines), "no double blank lines"
    assert "".join(new_lines).endswith("* **Imported:**\n")


def test_append_cards_handles_a_multiline_answer(valid_md):
    _, _, lines = parse_file(valid_md)
    new_lines = append_cards(lines, [{
        "question": "Two liner?",
        "answer": "First sentence.\nSecond sentence.",
        "category": "Git", "deck": "Software Engineering",
    }], added="2026-08-22")
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert cards2[-1].answer == "First sentence. Second sentence."


def test_append_cards_rejects_incomplete_cards(valid_md):
    _, _, lines = parse_file(valid_md)
    for missing in ("question", "answer", "category", "deck"):
        bad = dict(NEW_CARDS[0])
        bad[missing] = "  "
        with pytest.raises(ValueError, match=missing):
            append_cards(lines, [bad], added="2026-08-22")
    with pytest.raises(ValueError, match="at least one"):
        append_cards(lines, [], added="2026-08-22")


def test_append_cards_writes_an_empty_category_only_when_allowed(valid_md):
    _, _, lines = parse_file(valid_md)
    for empty in ("", "  "):
        card = dict(NEW_CARDS[0], category=empty)
        with pytest.raises(ValueError, match="category"):
            append_cards(lines, [card], added="2026-08-22")
        new_lines = append_cards(lines, [card], added="2026-08-22",
                                 allow_empty_category=True)
        assert new_lines[:len(lines)] == lines
        tail = new_lines[len(lines):]
        assert "* **Category:**\n" in tail
        assert "* **Deck:** Software Engineering\n" in tail
        assert "* **Added:** 2026-08-22\n" in tail
        assert "* **Imported:**\n" in tail
        cards2, issues = parse_lines(new_lines)
        assert issues == []
        assert cards2[-1].category == ""


# --------------------------------------------------------------- delete_block

def test_delete_block_removes_a_middle_card(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = delete_block(lines, cards[1])
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert [c.question for c in cards2] == [
        cards[0].question, cards[2].question]
    assert "\n\n\n" not in "".join(new_lines), "no double blank left behind"


def test_delete_block_removes_the_first_card(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = delete_block(lines, cards[0])
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert [c.question for c in cards2] == [
        cards[1].question, cards[2].question]
    assert "".join(new_lines).startswith("# Concepts — flashcards\n")
    assert "\n\n\n" not in "".join(new_lines)


def test_delete_block_removes_the_last_card(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = delete_block(lines, cards[-1])
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert [c.question for c in cards2] == [
        cards[0].question, cards[1].question]
    text = "".join(new_lines)
    assert not text.endswith("\n\n"), "no trailing blank line left behind"


def test_delete_then_append_round_trip_stays_parseable(valid_md):
    cards, _, lines = parse_file(valid_md)
    new_lines = delete_block(lines, cards[1])
    new_lines = append_cards(new_lines, NEW_CARDS, added="2026-08-22")
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert len(cards2) == len(cards) - 1 + 2
