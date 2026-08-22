"""Flagged-card review: join, rewrite, clear-flag."""

from __future__ import annotations

import pytest

from flashcards.parser import parse_file
from flashcards.review import (
    FLAG_QUERY,
    ReviewError,
    classify_flag,
    clear_flag,
    fetch_flagged,
    list_flagged,
    propose_rewrite,
    rewrite_card,
)
from conftest import FakeAnkiClient


def _flagged_cards():
    return [
        {"cardId": 1, "note": 101, "front": "What is a branch?",
         "back": "An independent line of work in git.",
         "deck": "Software Engineering", "queue": 2, "type": 2, "flags": 3},
        {"cardId": 2, "note": 102, "front": "Anki-only orphan?",
         "back": "no markdown",
         "deck": "Psychology", "queue": 1, "type": 1, "flags": 1},
        {"cardId": 3, "note": 103, "front": "What is a Pull Request (PR)?",
         "back": "stale anki back",
         "deck": "Software Engineering", "queue": 0, "type": 0, "flags": 2},
        {"cardId": 4, "note": 104, "front": "unflagged",
         "back": "x", "deck": "Psychology", "queue": 2, "type": 2, "flags": 0},
        {"cardId": 5, "note": 105, "front": "reserved colour",
         "back": "x", "deck": "Psychology", "queue": 2, "type": 2, "flags": 4},
    ]


def test_list_joins_markdown_and_marks_orphans(valid_md):
    cards, _, _ = parse_file(valid_md)
    infos = FakeAnkiClient(cards=_flagged_cards()).cards_info([1, 2, 3, 5])
    rows = list_flagged(cards, infos)
    by_id = {r.card_id: r for r in rows}

    matched = by_id[1]
    assert matched.in_markdown is True
    assert matched.flag == 3
    assert matched.flag_label == "rewrite"
    assert matched.queue_label == "review"
    assert matched.question == "What is a branch?"
    assert matched.answer == "An independent line of work in git."

    orphan = by_id[2]
    assert orphan.in_markdown is False
    assert orphan.flag_label == "split"
    assert orphan.answer == "no markdown"

    md_preferred = by_id[3]
    assert md_preferred.in_markdown is True
    assert md_preferred.flag_label == "prereq"
    assert "formal request" in md_preferred.answer
    assert md_preferred.answer != "stale anki back"

    reserved = by_id[5]
    assert reserved.flag == 4
    assert reserved.flag_label == "reserved"
    assert reserved.in_markdown is False


def test_fetch_flagged_uses_any_flag_query():
    client = FakeAnkiClient(cards=_flagged_cards())
    rows = fetch_flagged(client, [])
    assert FLAG_QUERY == "-flag:0"
    assert {r.card_id for r in rows} == {1, 2, 3, 5}
    assert all(r.flag != 0 for r in rows)


def test_rewrite_updates_markdown_anki_and_clears_flag(valid_md):
    cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    result, new_lines = rewrite_card(
        cards, lines, client, valid_md,
        card_id=1, old_front="What is a branch?",
        question="What is a git branch?",
        answer="A pointer to a commit.",
    )
    assert result.in_markdown is True
    assert result.note_id == 101
    cards2, _, _ = parse_file(valid_md)
    by_q = {c.question: c for c in cards2}
    assert "What is a git branch?" in by_q
    assert "What is a branch?" not in by_q
    assert by_q["What is a git branch?"].answer == "A pointer to a commit."
    info = client.cards_info([1])[0]
    assert info["fields"]["Front"]["value"] == "What is a git branch?"
    assert info["fields"]["Back"]["value"] == "A pointer to a commit."
    assert info["flags"] == 0
    assert client.field_updates == [
        (101, "What is a git branch?", "A pointer to a commit."),
    ]
    assert client.flag_updates == [(1, 0)]


def test_rewrite_orphan_updates_anki_only(valid_md):
    cards, _, lines = parse_file(valid_md)
    original = valid_md.read_text(encoding="utf-8")
    client = FakeAnkiClient(cards=_flagged_cards())
    result, _ = rewrite_card(
        cards, lines, client, valid_md,
        card_id=2, old_front="Anki-only orphan?",
        question="Still an orphan?",
        answer="still no markdown",
    )
    assert result.in_markdown is False
    assert valid_md.read_text(encoding="utf-8") == original
    info = client.cards_info([2])[0]
    assert info["fields"]["Front"]["value"] == "Still an orphan?"
    assert info["flags"] == 0


def test_rewrite_resolves_note_by_old_front_before_mutating(valid_md):
    cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    seen: list[str] = []
    original = client.find_duplicate

    def wrapped(front):
        seen.append(front)
        assert any(c["front"] == "What is a branch?" for c in client.cards), (
            "Anki Front must still be the old value when resolving the note id"
        )
        return original(front)

    client.find_duplicate = wrapped  # type: ignore[method-assign]
    rewrite_card(
        cards, lines, client, valid_md,
        card_id=1, old_front="What is a branch?",
        question="What is a git branch?",
        answer="A pointer to a commit.",
    )
    assert seen == ["What is a branch?"]
    client.find_duplicate = original  # type: ignore[method-assign]
    assert client.find_duplicate("What is a git branch?") == [101]


def test_rewrite_errors_when_old_front_missing(tmp_path):
    client = FakeAnkiClient(cards=_flagged_cards())
    with pytest.raises(ReviewError, match="No Anki note"):
        rewrite_card(
            [], ["**Q:** x\n"], client, tmp_path / "x.md",
            card_id=1, old_front="does not exist",
            question="n", answer="n",
        )


def test_rewrite_errors_when_old_front_is_ambiguous(tmp_path):
    client = FakeAnkiClient(cards=[
        {"cardId": 1, "note": 10, "front": "dup", "back": "a",
         "deck": "D", "queue": 2, "type": 2, "flags": 3},
        {"cardId": 2, "note": 20, "front": "dup", "back": "b",
         "deck": "D", "queue": 2, "type": 2, "flags": 3},
    ])
    with pytest.raises(ReviewError, match="2 Anki notes"):
        rewrite_card(
            [], [], client, tmp_path / "x.md",
            card_id=1, old_front="dup",
            question="n", answer="n",
        )


def test_clear_flag_only_touches_the_flag():
    client = FakeAnkiClient(cards=_flagged_cards())
    clear_flag(client, 1)
    info = client.cards_info([1])[0]
    assert info["flags"] == 0
    assert info["fields"]["Front"]["value"] == "What is a branch?"
    assert client.field_updates == []
    assert client.flag_updates == [(1, 0)]


def test_classify_flag_sets_triage_color():
    client = FakeAnkiClient(cards=_flagged_cards())
    classify_flag(client, 2, 3)
    assert client.cards_info([2])[0]["flags"] == 3
    assert client.field_updates == []
    with pytest.raises(ReviewError, match="flag must be"):
        classify_flag(client, 2, 4)


# ---------------------------------------------------- propose_rewrite (LLM)

class FakeLLM:
    """Stands in for llm.LLMClient; records prompts, returns a canned reply."""

    def __init__(self, reply: dict | None = None):
        self.reply = reply if reply is not None else {
            "question": "New Q?", "answer": "New A."}
        self.calls: list[tuple[str, str]] = []

    def complete_json(self, system: str, user: str) -> dict:
        self.calls.append((system, user))
        return dict(self.reply)


def test_propose_rewrite_prompts_with_card_guidance_and_rules():
    llm = FakeLLM()
    out = propose_rewrite(llm, question="What is a PR?",
                          answer="A merge request.",
                          guidance="expand the acronym")
    assert out == {"question": "New Q?", "answer": "New A."}

    system, user = llm.calls[0]
    # The card-quality contract must ride along in the system prompt.
    assert "JSON" in system
    assert "acronym" in system.lower()
    assert "on its own" in system.lower()
    assert "plain text" in system.lower()
    assert "What is a PR?" in user
    assert "A merge request." in user
    assert "expand the acronym" in user


def test_propose_rewrite_defaults_guidance_to_none():
    llm = FakeLLM()
    propose_rewrite(llm, question="q", answer="a")
    _, user = llm.calls[0]
    assert "none" in user


def test_propose_rewrite_strips_whitespace():
    llm = FakeLLM(reply={"question": "  Q?  ", "answer": "\nA.\n"})
    assert propose_rewrite(llm, question="q", answer="a") == {
        "question": "Q?", "answer": "A."}


def test_propose_rewrite_rejects_a_reply_missing_fields():
    with pytest.raises(ReviewError, match="question"):
        propose_rewrite(FakeLLM(reply={"answer": "only"}),
                        question="q", answer="a")
    with pytest.raises(ReviewError, match="question"):
        propose_rewrite(FakeLLM(reply={"question": "", "answer": "x"}),
                        question="q", answer="a")
