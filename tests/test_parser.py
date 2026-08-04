from __future__ import annotations

from flashcards.parser import parse_file, parse_lines


def lines_of(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def test_parses_well_formed_card(valid_md):
    cards, issues, _ = parse_file(valid_md)
    assert not issues
    pr = cards[0]
    assert pr.question == "What is a Pull Request (PR)?"
    assert pr.answer.startswith("A formal request")
    assert pr.category == "Git"
    assert pr.deck == "Software Engineering"
    assert pr.added == "2026-07-25"
    assert pr.imported == ""
    assert pr.is_pending


def test_parses_multiple_cards_in_order(valid_md):
    cards, _, _ = parse_file(valid_md)
    assert [c.question for c in cards] == [
        "What is a Pull Request (PR)?",
        "What is a branch?",
        "What is cognitive dissonance?",
    ]


def test_header_is_ignored(valid_md):
    cards, issues, _ = parse_file(valid_md)
    assert len(cards) == 3
    assert not issues


def test_multiline_answer_joined(valid_md):
    cards, _, _ = parse_file(valid_md)
    dissonance = cards[2]
    assert "contradictory beliefs" in dissonance.answer
    assert "changing one of them" in dissonance.answer
    assert "\n" not in dissonance.answer


def test_pending_vs_imported(valid_md):
    cards, _, _ = parse_file(valid_md)
    assert cards[0].is_pending          # Imported: (empty)
    assert not cards[1].is_pending      # Imported: 2026-07-30
    assert cards[1].imported == "2026-07-30"
    assert cards[2].is_pending


def test_card_without_imported_line_is_pending():
    text = (
        "**Q:** q1\n"
        "**A:** a1\n"
        "* **Category:** C\n"
        "* **Deck:** History\n"
        "* **Added:** 2026-01-01\n"
    )
    cards, issues, = parse_lines(lines_of(text))[0], []
    assert cards[0].imported is None
    assert cards[0].is_pending


def test_missing_answer_reported():
    text = "**Q:** only a question\n* **Category:** C\n"
    cards, issues = parse_lines(lines_of(text))
    assert len(cards) == 1
    assert any("no answer" in str(i) for i in issues)


def test_empty_question_reported():
    text = "**Q:**\n**A:** an answer\n"
    cards, issues = parse_lines(lines_of(text))
    assert any("empty question" in str(i) for i in issues)


def test_whitespace_variants_parse():
    text = (
        "**Q:**   spaced question  \n"
        "\n"
        "**A:**   spaced answer  \n"
        "\n"
        "* **Category:**   Git  \n"
        "* **Deck:**   Software Engineering  \n"
        "* **Added:** 2026-07-25\n"
        "* **Imported:**  \n"
    )
    cards, issues = parse_lines(lines_of(text))
    assert cards[0].question == "spaced question"
    assert cards[0].answer == "spaced answer"
    assert cards[0].category == "Git"
    assert cards[0].imported == ""


def test_block_spans_cover_metadata(valid_md):
    cards, _, lines = parse_file(valid_md)
    first = cards[0]
    block = "".join(lines[first.block_start:first.block_end])
    assert "**Q:** What is a Pull Request" in block
    assert "* **Imported:**" in block
    # Block must not bleed into the next card.
    assert "What is a branch?" not in block


def test_real_concepts_file_shape():
    """The real file (pre-migration shape: empty Deck, no Imported) parses."""
    text = (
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
    cards, issues = parse_lines(lines_of(text))
    assert len(cards) == 2
    assert not issues
    assert all(c.deck == "" for c in cards)
    assert all(c.imported is None for c in cards)
    assert all(c.is_pending for c in cards)
