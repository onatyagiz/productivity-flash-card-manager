"""Flagged-card review: join, rewrite, clear-flag."""

from __future__ import annotations

import pytest

import flashcards.review as review_module
from flashcards.parser import parse_file, parse_lines
from flashcards.review import (
    FLAG_QUERY,
    ReviewError,
    accept_prereqs,
    accept_split,
    clear_flag,
    fetch_flagged,
    list_flagged,
    propose_cards,
    propose_rewrite,
    rewrite_card,
)
from conftest import VALID_MD, FakeAnkiClient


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
    assert "flag_label" not in matched.to_dict()
    assert matched.to_dict()["flag"] == 3
    assert matched.queue_label == "review"
    assert matched.question == "What is a branch?"
    assert matched.answer == "An independent line of work in git."

    orphan = by_id[2]
    assert orphan.in_markdown is False
    assert "flag_label" not in orphan.to_dict()
    assert orphan.to_dict()["flag"] == 1
    assert orphan.answer == "no markdown"

    # Drafts inherit Category from the Markdown block; orphans have none.
    assert matched.category == "Git"
    assert orphan.category == ""
    assert matched.to_dict()["category"] == "Git"

    md_preferred = by_id[3]
    assert md_preferred.in_markdown is True
    assert "flag_label" not in md_preferred.to_dict()
    assert md_preferred.to_dict()["flag"] == 2
    assert "formal request" in md_preferred.answer
    assert md_preferred.answer != "stale anki back"

    reserved = by_id[5]
    assert reserved.flag == 4
    assert "flag_label" not in reserved.to_dict()
    assert reserved.to_dict()["flag"] == 4
    assert reserved.in_markdown is False


def _card(cid, front, deck="Psychology", tags=()):
    return {"cardId": cid, "note": cid + 100, "front": front, "back": "a",
            "deck": deck, "queue": 2, "type": 2, "flags": 1,
            "tags": list(tags)}


def test_fetch_flagged_reads_anki_only_category_from_its_tag(valid_md, taxonomy):
    md_cards, _, _ = parse_file(valid_md)
    client = FakeAnkiClient(cards=[
        _card(1, "What is a branch?", "Software Engineering", ["Cognition"]),
        _card(2, "Orphan one?", tags=["Data_Engineering", "leech"]),
        _card(6, "Orphan two?", tags=["data_engineering"]),
    ])
    rows = {r.card_id: r for r in
            fetch_flagged(client, md_cards, taxonomy.categories)}
    assert rows[2].category == "Data Engineering"
    assert rows[2].to_dict()["category"] == "Data Engineering"
    assert rows[2].deck == "Psychology"
    assert rows[6].category == "Data Engineering"
    assert rows[1].category == "Git"
    assert client.notes_info_calls == [[102, 106]]


def test_fetch_flagged_leaves_anki_only_category_empty_without_a_single_match():
    categories = ["Git", "GIT", "Cognition", "Data Engineering",
                  "Data_Engineering"]
    client = FakeAnkiClient(cards=[
        _card(1, "no tag?"),
        _card(2, "unknown tag?", tags=["Philosophy_Of_Mind"]),
        _card(3, "two categories?", tags=["Git", "Cognition"]),
        _card(4, "two normalise alike?", tags=["Data_Engineering"]),
        _card(5, "two match by case?", tags=["git"]),
    ])
    rows = fetch_flagged(client, [], categories)
    assert len(rows) == 5
    for r in rows:
        assert r.category == ""
        assert r.deck == "Psychology"


def test_fetch_flagged_uses_any_flag_query():
    client = FakeAnkiClient(cards=_flagged_cards())
    rows = fetch_flagged(client, [])
    assert FLAG_QUERY == "-flag:0"
    assert {r.card_id for r in rows} == {1, 2, 3, 5}
    assert all(r.flag != 0 for r in rows)


class RecordingClient(FakeAnkiClient):
    """Records each Anki action name; keeps the file's text at deleteNotes."""

    def __init__(self, *args, path=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.events: list[str] = []
        self.path = path
        self.text_at_delete = None

    def find_duplicate(self, front):
        self.events.append("findDuplicate")
        return super().find_duplicate(front)

    def cards_info(self, card_ids):
        self.events.append("cardsInfo")
        return super().cards_info(card_ids)

    def notes_info(self, note_ids):
        self.events.append("notesInfo")
        return super().notes_info(note_ids)

    def delete_notes(self, note_ids):
        self.events.append("deleteNotes")
        if self.path is not None:
            self.text_at_delete = self.path.read_text(encoding="utf-8")
        return super().delete_notes(note_ids)


def test_rewrite_replaces_the_block_and_deletes_the_note_last(valid_md):
    cards, _, lines = parse_file(valid_md)
    client = RecordingClient(cards=_flagged_cards(), path=valid_md)
    result, _ = rewrite_card(
        cards, lines, client, valid_md,
        card_id=1, old_front="What is a branch?",
        question="What is a git branch?",
        answer="A pointer to a commit.\nIt moves as you commit.",
        added="2026-12-14", categories=["Git"],
    )
    assert result.in_markdown is True
    assert result.note_id == 101
    text = valid_md.read_text(encoding="utf-8")
    assert "What is a branch?" not in text
    for block in VALID_MD.split("\n\n"):
        if "What is a branch?" not in block:
            assert block.strip() in text
    assert text.rstrip("\n").endswith(
        "**Q:** What is a git branch?\n"
        "**A:** A pointer to a commit.\n"
        "It moves as you commit.\n"
        "* **Category:** Git\n"
        "* **Deck:** Software Engineering\n"
        "* **Added:** 2026-12-14\n"
        "* **Imported:**"
    )
    assert client.events == ["findDuplicate", "deleteNotes"]
    assert client.text_at_delete == text
    assert client.field_updates == []
    assert client.flag_updates == []
    assert client.note_deletions == [[101]]


@pytest.mark.parametrize("tags,category", [
    (["Data_Engineering", "leech"], "Data Engineering"),
    ([], ""),
])
def test_rewrite_anki_only_card_appends_with_its_category_and_anki_deck(
        valid_md, tags, category):
    cards, _, lines = parse_file(valid_md)
    original = valid_md.read_text(encoding="utf-8")
    anki = _flagged_cards()
    anki[1]["tags"] = tags
    client = RecordingClient(cards=anki, path=valid_md)
    result, _ = rewrite_card(
        cards, lines, client, valid_md,
        card_id=2, old_front="Anki-only orphan?",
        question="Still an orphan?", answer="still no markdown",
        added="2026-12-14",
        categories=["Git", "Cognition", "Data Engineering"],
    )
    assert result.in_markdown is False
    text = valid_md.read_text(encoding="utf-8")
    assert text.startswith(original)
    appended = text[len(original):]
    assert appended.count("**Q:**") == 1
    assert "**Q:** Still an orphan?" in appended
    assert f"* **Category:** {category}".rstrip() + "\n" in appended
    assert "* **Deck:** Psychology" in appended
    assert client.events == [
        "findDuplicate", "cardsInfo", "notesInfo", "deleteNotes"]
    assert client.note_deletions == [[102]]


@pytest.mark.parametrize("card_id,old_front", [
    (1, "What is a branch?"), (2, "Anki-only orphan?")])
@pytest.mark.parametrize("question,answer,message", [
    ("", "an answer", "A draft card is missing its question."),
    ("  ", "an answer", "A draft card is missing its question."),
    ("a question", "", "A draft card is missing its answer."),
    ("a question", "\n", "A draft card is missing its answer."),
])
def test_rewrite_refuses_an_empty_question_or_answer_before_any_anki_call(
        valid_md, card_id, old_front, question, answer, message):
    cards, _, lines = parse_file(valid_md)
    before = valid_md.read_bytes()
    client = FakeAnkiClient(cards=_flagged_cards(), unreachable=True)
    with pytest.raises(ReviewError) as exc:
        rewrite_card(
            cards, lines, client, valid_md,
            card_id=card_id, old_front=old_front,
            question=question, answer=answer, added="2026-12-14",
        )
    assert str(exc.value) == message
    assert valid_md.read_bytes() == before


def test_rewrite_refuses_a_markdown_card_with_an_empty_deck(tmp_path):
    path = tmp_path / "cards.md"
    path.write_text(
        "**Q:** What is a branch?\n**A:** A line of work.\n"
        "* **Category:** Git\n* **Deck:**\n"
        "* **Added:** 2026-07-25\n* **Imported:**\n", encoding="utf-8")
    cards, _, lines = parse_file(path)
    before = path.read_bytes()
    client = FakeAnkiClient(cards=_flagged_cards())
    with pytest.raises(ReviewError) as exc:
        rewrite_card(
            cards, lines, client, path,
            card_id=1, old_front="What is a branch?",
            question="What is a git branch?", answer="A pointer.",
            added="2026-12-14",
        )
    assert str(exc.value) == "A draft card is missing its deck."
    assert path.read_bytes() == before
    assert client.note_deletions == []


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
    assert client.find_duplicate("What is a branch?") == []
    assert client.note_deletions == [[101]]


@pytest.mark.parametrize("first_question", [
    "What is a git branch?", "What is a branch?"])
def test_second_rewrite_is_refused_by_r5(valid_md, first_question):
    cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    rewrite_card(
        cards, lines, client, valid_md,
        card_id=1, old_front="What is a branch?",
        question=first_question, answer="first answer", added="2026-12-14",
    )
    after_first = valid_md.read_bytes()
    cards2, _, lines2 = parse_file(valid_md)
    with pytest.raises(ReviewError) as exc:
        rewrite_card(
            cards2, lines2, client, valid_md,
            card_id=1, old_front="What is a branch?",
            question="second", answer="second answer", added="2026-12-14",
        )
    assert str(exc.value) == (
        "No Anki note with Front 'What is a branch?' "
        "— resolve before rewriting.")
    assert valid_md.read_bytes() == after_first
    assert client.note_deletions == [[101]]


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


def test_review_module_defines_no_flag_class():
    for name in ("classify_flag", "FLAG_LABELS", "CLASSIFY_FLAGS"):
        assert not hasattr(review_module, name)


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


# ----------------------------------------------- propose_cards (prereq/split)

TWO_CARDS = {"cards": [
    {"question": "New Q1?", "answer": "A1."},
    {"question": "New Q2?", "answer": "A2."},
]}


def test_propose_cards_prereq_prompt_and_result():
    llm = FakeLLM(reply=TWO_CARDS)
    cards = propose_cards(llm, kind="prereq", question="What is FSRS?",
                          answer="A scheduler.", guidance="two basics")
    assert cards == TWO_CARDS["cards"]

    system, user = llm.calls[0]
    assert "prerequisite" in system.lower()
    assert '"cards"' in system
    assert "acronym" in system.lower()
    assert "What is FSRS?" in user
    assert "A scheduler." in user
    assert "two basics" in user


def test_propose_cards_split_prompt_mentions_splitting():
    llm = FakeLLM(reply=TWO_CARDS)
    propose_cards(llm, kind="split", question="q", answer="a")
    system, _ = llm.calls[0]
    assert "split" in system.lower()
    assert '"cards"' in system


def test_propose_cards_split_requires_at_least_two():
    llm = FakeLLM(reply={"cards": [{"question": "only", "answer": "one"}]})
    with pytest.raises(ReviewError, match="at least 2"):
        propose_cards(llm, kind="split", question="q", answer="a")


def test_propose_cards_prereq_allows_a_single_card():
    llm = FakeLLM(reply={"cards": [{"question": " one ", "answer": " a "}]})
    assert propose_cards(llm, kind="prereq", question="q", answer="a") == [
        {"question": "one", "answer": "a"}]


def test_propose_cards_rejects_empty_or_malformed_replies():
    with pytest.raises(ReviewError, match="cards"):
        propose_cards(FakeLLM(reply={}), kind="prereq",
                      question="q", answer="a")
    with pytest.raises(ReviewError, match="cards"):
        propose_cards(FakeLLM(reply={"cards": []}), kind="prereq",
                      question="q", answer="a")
    with pytest.raises(ReviewError, match="question"):
        propose_cards(FakeLLM(reply={"cards": [{"answer": "a"}]}),
                      kind="prereq", question="q", answer="a")


def test_propose_cards_rejects_an_unknown_kind():
    with pytest.raises(ReviewError, match="kind"):
        propose_cards(FakeLLM(), kind="rewrite", question="q", answer="a")


# ------------------------------------------------------------ accept_prereqs

DRAFTS = [
    {"question": "What is a scheduler?", "answer": "It decides review times.",
     "category": "Git", "deck": "Software Engineering"},
    {"question": "What is retention?", "answer": "How much you remember.",
     "category": "Git", "deck": "Software Engineering"},
]


PREREQ_DRAFTS = [
    {"question": "What is a scheduler?", "answer": "It decides review times.",
     "category": "DevOps", "deck": "Software Engineering"},
    {"question": "What is retention?", "answer": "How much you remember.",
     "category": "", "deck": "Psychology"},
]


def test_accept_prereqs_replaces_the_block_and_deletes_the_note_last(valid_md):
    md_cards, _, lines = parse_file(valid_md)
    client = RecordingClient(cards=_flagged_cards(), path=valid_md)

    result, new_lines = accept_prereqs(
        md_cards, lines, client, valid_md,
        card_id=1, old_front="What is a branch?",
        cards=PREREQ_DRAFTS, added="2026-08-22", categories=["Git"],
    )

    assert (result.count, result.note_id, result.in_markdown) == (2, 101, True)
    text = valid_md.read_text(encoding="utf-8")
    assert "What is a branch?" not in text
    for block in VALID_MD.split("\n\n"):
        if "What is a branch?" not in block:
            assert block.strip() in text
    assert text.rstrip("\n").endswith(
        "**Q:** What is a scheduler?\n"
        "**A:** It decides review times.\n"
        "* **Category:** Git\n"
        "* **Deck:** Software Engineering\n"
        "* **Added:** 2026-08-22\n"
        "* **Imported:**\n"
        "\n"
        "**Q:** What is retention?\n"
        "**A:** How much you remember.\n"
        "* **Category:** Git\n"
        "* **Deck:** Psychology\n"
        "* **Added:** 2026-08-22\n"
        "* **Imported:**"
    )
    _, issues = parse_lines(new_lines)
    assert issues == []
    assert client.events == ["findDuplicate", "deleteNotes"]
    assert "What is a scheduler?" in client.text_at_delete
    assert "What is retention?" in client.text_at_delete
    assert client.flag_updates == []
    assert client.field_updates == []
    assert client.note_deletions == [[101]]


@pytest.mark.parametrize("cards,message", [
    ([], "Need at least one card to accept."),
    ([{"question": "  ", "answer": "a", "deck": "D"}],
     "A draft card is missing its question."),
    ([{"question": "q", "answer": "", "deck": "D"}],
     "A draft card is missing its answer."),
    ([{"question": "q", "answer": "a"}],
     "A draft card is missing its deck."),
])
def test_accept_prereqs_checks_only_question_answer_and_deck(
        valid_md, cards, message):
    md_cards, _, lines = parse_file(valid_md)
    before = valid_md.read_bytes()
    client = FakeAnkiClient(cards=_flagged_cards(), unreachable=True)
    with pytest.raises(ReviewError) as exc:
        accept_prereqs(
            md_cards, lines, client, valid_md,
            card_id=1, old_front="What is a branch?",
            cards=cards, added="2026-08-22",
        )
    assert str(exc.value) == message
    assert valid_md.read_bytes() == before


@pytest.mark.parametrize("keeps_question", [True, False])
def test_second_accept_prereqs_is_refused_by_r5(valid_md, keeps_question):
    md_cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    drafts = [dict(d) for d in PREREQ_DRAFTS]
    if keeps_question:
        drafts[0]["question"] = "What is a branch?"
    accept_prereqs(
        md_cards, lines, client, valid_md, card_id=1,
        old_front="What is a branch?", cards=drafts, added="2026-08-22",
        categories=["Git"],
    )
    after_first = valid_md.read_bytes()
    md_cards, _, lines = parse_file(valid_md)
    with pytest.raises(ReviewError) as exc:
        accept_prereqs(
            md_cards, lines, client, valid_md, card_id=1,
            old_front="What is a branch?", cards=drafts, added="2026-08-22",
            categories=["Git"],
        )
    assert str(exc.value) == (
        "No Anki note with Front 'What is a branch?' "
        "— resolve before rewriting.")
    assert valid_md.read_bytes() == after_first
    assert client.note_deletions == [[101]]


# -------------------------------------------------------------- accept_split

def test_accept_split_replaces_markdown_block_and_deletes_the_note(valid_md):
    md_cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())

    result, new_lines = accept_split(
        md_cards, lines, client, valid_md,
        card_id=1, old_front="What is a branch?",
        cards=DRAFTS, added="2026-08-22",
    )

    assert result.note_id == 101
    assert result.in_markdown is True
    assert result.count == 2
    on_disk = valid_md.read_text(encoding="utf-8")
    assert "What is a branch?" not in on_disk
    assert "What is a scheduler?" in on_disk
    cards2, issues = parse_lines(new_lines)
    assert issues == []
    assert client.note_deletions == [[101]]
    # The note is gone — no flag write needed.
    assert client.flag_updates == []


def test_accept_split_orphan_appends_and_deletes_anki_only(valid_md):
    md_cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    before_questions = [c.question for c in md_cards]

    result, new_lines = accept_split(
        md_cards, lines, client, valid_md,
        card_id=2, old_front="Anki-only orphan?",
        cards=DRAFTS, added="2026-08-22",
    )

    assert result.in_markdown is False
    assert client.note_deletions == [[102]]
    cards2, _ = parse_lines(new_lines)
    assert [c.question for c in cards2[:len(before_questions)]] == \
        before_questions, "existing blocks untouched"
    assert len(cards2) == len(before_questions) + 2


def test_accept_split_resolves_the_note_before_writing(valid_md):
    md_cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    before = valid_md.read_text(encoding="utf-8")

    with pytest.raises(ReviewError, match="No Anki note"):
        accept_split(
            md_cards, lines, client, valid_md,
            card_id=9, old_front="does not exist",
            cards=DRAFTS, added="2026-08-22",
        )
    assert valid_md.read_text(encoding="utf-8") == before
    assert client.note_deletions == []


def test_accept_split_requires_at_least_one_card(valid_md):
    md_cards, _, lines = parse_file(valid_md)
    client = FakeAnkiClient(cards=_flagged_cards())
    with pytest.raises(ReviewError, match="at least one"):
        accept_split(md_cards, lines, client, valid_md,
                     card_id=1, old_front="What is a branch?",
                     cards=[], added="2026-08-22")
    assert client.note_deletions == []
