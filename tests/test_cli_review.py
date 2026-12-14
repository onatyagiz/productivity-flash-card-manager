"""The `flashcards review list [--json]` CLI command (V2): lists every flagged
card, Anki-only cards included, and writes nothing."""

from __future__ import annotations

import json

import pytest

import flashcards.cli as cli
import flashcards.personal_repo as personal_repo
from flashcards.cli import main
from flashcards.config import Config, save_config

from conftest import VALID_MD, FakeAnkiClient, taxonomy_toml

LONG_Q = "Which of the many properties of an eventually consistent store matters most here?"

CATEGORIES = ["Git", "Cognition", "Data Engineering"]
DECKS = ["Software Engineering", "Psychology"]


def _cards():
    return [
        {"cardId": 1, "front": "What is a branch?", "deck": "Software Engineering",
         "queue": 2, "type": 2, "tags": ["Git"], "flags": 3},
        {"cardId": 2, "front": "What is cognitive dissonance?", "deck": "Psychology",
         "queue": 0, "type": 0, "tags": ["Cognition"], "flags": 7},
        {"cardId": 3, "front": "What is a Pull Request (PR)?",
         "deck": "Software Engineering", "queue": 2, "type": 2,
         "tags": ["Git"], "flags": 0},
        {"cardId": 5, "note": 50, "front": "What is a data lake?",
         "back": "A store of raw data.", "deck": "Psychology", "queue": 1,
         "type": 1, "tags": ["Data_Engineering", "leech"], "flags": 1},
        {"cardId": 6, "note": 60, "front": LONG_Q, "back": "Consistency.",
         "deck": "Software Engineering", "queue": 2, "type": 2, "tags": [],
         "flags": 4},
    ]


@pytest.fixture
def env(tmp_path, monkeypatch):
    source = tmp_path / "cards.md"
    source.write_text(VALID_MD, encoding="utf-8")
    taxonomy = tmp_path / "taxonomy.toml"
    taxonomy.write_text(
        taxonomy_toml(categories=tuple(CATEGORIES), approved=tuple(DECKS)),
        encoding="utf-8")
    config = tmp_path / "config.toml"
    save_config(Config(source_file=str(source), taxonomy_file=str(taxonomy),
                       log_file=""), config)

    client = FakeAnkiClient(decks=list(DECKS), cards=_cards())
    pulls, commits, gits = [], [], []
    monkeypatch.setattr(cli, "AnkiClient", lambda url: client)
    monkeypatch.setattr(cli, "pull_if_repo", lambda d: pulls.append(d))
    monkeypatch.setattr(cli, "commit_and_push_if_repo",
                        lambda d, msg: commits.append((d, msg)))
    monkeypatch.setattr(personal_repo, "_git",
                        lambda *a, **k: gits.append(a))
    monkeypatch.delenv("FLASHCARDS_SOURCE", raising=False)

    class Env:
        pass

    e = Env()
    e.tmp, e.source, e.taxonomy, e.config = tmp_path, source, taxonomy, config
    e.client, e.pulls, e.commits, e.gits = client, pulls, commits, gits
    e.run = lambda *args: main(["review", "list", "--config", str(config), *args])
    return e


def test_review_list_json_lists_every_flagged_card_with_the_v2_keys(env, capsys):
    assert env.run("--json") == 0
    out = json.loads(capsys.readouterr().out)
    assert set(out) == {"count", "cards", "taxonomy"}
    assert out["count"] == 4
    assert [c["card_id"] for c in out["cards"]] == [1, 2, 5, 6]
    keys = {"card_id", "note_id", "flag", "question", "answer", "deck",
            "queue_label", "category", "in_markdown"}
    for c in out["cards"]:
        assert set(c) == keys
    c1, c2, c5, c6 = out["cards"]
    assert (c1["flag"], c1["category"], c1["deck"], c1["queue_label"],
            c1["in_markdown"]) == (3, "Git", "Software Engineering", "review", True)
    assert c1["answer"] == "An independent line of work in git."
    assert (c2["flag"], c2["category"], c2["deck"], c2["queue_label"]) == (
        7, "Cognition", "Psychology", "new")
    assert (c5["note_id"], c5["question"], c5["answer"], c5["category"],
            c5["deck"], c5["queue_label"], c5["in_markdown"]) == (
        50, "What is a data lake?", "A store of raw data.", "Data Engineering",
        "Psychology", "learning", False)
    assert c6["category"] == ""
    assert out["taxonomy"] == {"categories": CATEGORIES, "approved_decks": DECKS}


def test_review_list_text_prints_the_v2_copy(env, capsys):
    assert env.run() == 0
    short = LONG_Q[:59] + "…"
    assert capsys.readouterr().out == (
        "4 flagged card(s):\n"
        "  1  What is a branch?  (Software Engineering · review)\n"
        "  2  What is cognitive dissonance?  (Psychology · new)\n"
        "  5  What is a data lake?  (Psychology · learning · Anki-only)\n"
        f"  6  {short}  (Software Engineering · review · Anki-only)\n"
    )


def test_review_list_with_no_flagged_card(env, capsys):
    for c in env.client.cards:
        c["flags"] = 0
    assert env.run("--json") == 0
    assert json.loads(capsys.readouterr().out) == {
        "count": 0, "cards": [],
        "taxonomy": {"categories": CATEGORIES, "approved_decks": DECKS}}
    assert env.run() == 0
    assert capsys.readouterr().out == "No flagged cards.\n"


def _snapshot(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


def test_review_list_writes_nothing_and_does_not_pull(env):
    before = _snapshot(env.tmp)
    assert env.run("--json") == 0
    assert env.run() == 0
    assert _snapshot(env.tmp) == before
    assert env.pulls == [] and env.commits == [] and env.gits == []
    c = env.client
    assert not (c.added or c.field_updates or c.flag_updates
                or c.note_deletions or c.deck_changes or c.created_decks)


@pytest.mark.parametrize("extra", [(), ("--json",)])
def test_review_list_anki_unreachable_exits_1_with_s9(env, capsys, extra):
    env.client.unreachable = True
    before = _snapshot(env.tmp)
    assert env.run(*extra) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ERROR" in captured.err
    assert "Cannot reach AnkiConnect at http://fake" in captured.err
    assert _snapshot(env.tmp) == before


@pytest.mark.parametrize("case, expected", [
    ("C1", "No source file specified."),
    ("C2", "Source file not found:"),
    ("X8", "Taxonomy file not found:"),
])
def test_review_list_source_or_taxonomy_error_exits_2_before_anki(
        env, capsys, case, expected):
    env.client.unreachable = True
    if case == "C1":
        save_config(Config(taxonomy_file=str(env.taxonomy), log_file=""),
                    env.config)
    elif case == "C2":
        env.source.unlink()
    else:
        env.taxonomy.unlink()
    assert env.run("--json") == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert expected in captured.err
