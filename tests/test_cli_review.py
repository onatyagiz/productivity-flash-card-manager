"""The `flashcards review list [--json]` CLI command (V2): lists every flagged
card, Anki-only cards included, and writes nothing."""

from __future__ import annotations

import io
import json
import subprocess
from datetime import date

import pytest

import flashcards.cli as cli
import flashcards.personal_repo as personal_repo
from flashcards.cli import main
from flashcards.anki import AnkiConnectError
from flashcards.config import Config, save_config
from flashcards.parser import parse_file, parse_lines
from flashcards.personal_repo import PersonalRepoError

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
    assert set(out) == {"count", "decks", "cards", "taxonomy"}
    assert out["count"] == 4
    assert [c["card_id"] for c in out["cards"]] == [6, 5, 2, 1]
    keys = {"card_id", "note_id", "flag", "question", "answer", "deck",
            "queue_label", "category", "in_markdown"}
    for c in out["cards"]:
        assert set(c) == keys
    c6, c5, c2, c1 = out["cards"]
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
    # only the note id orders the cards: the older card 1 comes first at note 70
    env.client.cards[0]["note"] = 70
    assert env.run("--json") == 0
    out = json.loads(capsys.readouterr().out)
    assert [c["card_id"] for c in out["cards"]] == [1, 6, 5, 2]


def test_review_list_text_prints_the_v2_copy(env, capsys):
    assert env.run() == 0
    short = LONG_Q[:59] + "…"
    assert capsys.readouterr().out == (
        "4 flagged card(s):\n"
        f"  6  {short}  (Software Engineering · review · Anki-only)\n"
        "  5  What is a data lake?  (Psychology · learning · Anki-only)\n"
        "  2  What is cognitive dissonance?  (Psychology · new)\n"
        "  1  What is a branch?  (Software Engineering · review)\n"
    )


def test_review_list_with_no_flagged_card(env, capsys):
    for c in env.client.cards:
        c["flags"] = 0
    assert env.run("--json") == 0
    assert json.loads(capsys.readouterr().out) == {
        "count": 0, "decks": [], "cards": [],
        "taxonomy": {"categories": CATEGORIES, "approved_decks": DECKS}}
    assert env.run() == 0
    assert capsys.readouterr().out == "No flagged cards.\n"


def _snapshot(root):
    return {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}


DECKS_SEEN = [{"deck": "Psychology", "count": 2},
              {"deck": "Software Engineering", "count": 2}]


def test_review_list_decks_name_each_flagged_deck_once_ordered_ignoring_case(
        env, capsys):
    assert env.run("--json") == 0
    out = json.loads(capsys.readouterr().out)
    assert out["decks"] == DECKS_SEEN
    assert all(set(d) == {"deck", "count"} for d in out["decks"])
    assert sum(d["count"] for d in out["decks"]) == out["count"]
    env.client.cards[4]["deck"] = "algorithms"
    assert env.run("--json") == 0
    out = json.loads(capsys.readouterr().out)
    assert out["decks"] == [{"deck": "algorithms", "count": 1},
                            {"deck": "Psychology", "count": 2},
                            {"deck": "Software Engineering", "count": 1}]


def test_review_list_deck_does_not_take_a_subdeck_of_that_deck(env, capsys):
    env.client.cards[1]["deck"] = "Psychology::Sub"
    assert env.run("--json", "--deck", "Psychology") == 0
    out = json.loads(capsys.readouterr().out)
    assert [c["card_id"] for c in out["cards"]] == [5]
    assert env.run("--json", "--deck", "Psychology::Sub") == 0
    out = json.loads(capsys.readouterr().out)
    assert [c["card_id"] for c in out["cards"]] == [2]


@pytest.mark.parametrize("deck,ids", [("Psychology", [5, 2]),
                                      ("psychology", []),
                                      ("Psych", []),
                                      ("Psychology ", []),
                                      ("ology", []),
                                      ("Nowhere", [])])
def test_review_list_deck_narrows_count_and_cards_to_that_deck_exactly(
        env, capsys, deck, ids):
    before = _snapshot(env.tmp)
    assert env.run("--json", "--deck", deck) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["count"] == len(ids)
    assert [c["card_id"] for c in out["cards"]] == ids
    assert out["decks"] == DECKS_SEEN
    assert env.run("--deck", deck) == 0
    text = capsys.readouterr().out
    if ids:
        short = "What is a data lake?"
        assert text == (
            "2 flagged card(s):\n"
            f"  5  {short}  (Psychology · learning · Anki-only)\n"
            "  2  What is cognitive dissonance?  (Psychology · new)\n")
    else:
        assert text == "No flagged cards.\n"
    assert _snapshot(env.tmp) == before
    assert env.pulls == [] and env.commits == [] and env.gits == []
    c = env.client
    assert not (c.added or c.field_updates or c.flag_updates
                or c.note_deletions or c.deck_changes or c.created_decks)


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


# ------------------------------------------------------------- review replace

class EventClient(FakeAnkiClient):
    """Records each Anki action in a shared list, and the file at deleteNotes."""

    def __init__(self, *a, events, source, **k):
        super().__init__(*a, **k)
        self.events, self.source = events, source
        self.text_at_delete = None
        self.delete_error = None

    def find_duplicate(self, front):
        self.events.append("findDuplicate")
        return super().find_duplicate(front)

    def notes_info(self, note_ids):
        self.events.append("notesInfo")
        return super().notes_info(note_ids)

    def delete_notes(self, note_ids):
        self.events.append("deleteNotes")
        self.text_at_delete = self.source.read_text(encoding="utf-8")
        if self.delete_error is not None:
            raise self.delete_error
        return super().delete_notes(note_ids)


def _git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], check=True,
                          capture_output=True, text=True).stdout


@pytest.fixture
def repo_env(tmp_path, monkeypatch):
    repo = tmp_path / "personal"
    repo.mkdir()
    source = repo / "cards.md"
    source.write_text(VALID_MD, encoding="utf-8")
    taxonomy = repo / "taxonomy.toml"
    taxonomy.write_text(
        taxonomy_toml(categories=tuple(CATEGORIES), approved=tuple(DECKS)),
        encoding="utf-8")
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "Test")
    _git(repo, "config", "user.email", "t@example.com")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "start")
    config = tmp_path / "config.toml"
    save_config(Config(source_file=str(source), taxonomy_file=str(taxonomy),
                       log_file=""), config)

    events = []
    cards = _cards()
    cards[0]["note"] = 101
    client = EventClient(decks=list(DECKS), cards=cards, events=events,
                         source=source)
    real_pull, real_commit = personal_repo.pull_if_repo, personal_repo.commit_and_push_if_repo

    def pull(d):
        events.append("pull")
        return real_pull(d)

    class Hooks:
        commit_error = None

    def commit(d, msg):
        events.append("commit")
        if Hooks.commit_error is not None:
            raise Hooks.commit_error
        return real_commit(d, msg)

    monkeypatch.setattr(cli, "AnkiClient", lambda url: client)
    monkeypatch.setattr(cli, "pull_if_repo", pull)
    monkeypatch.setattr(cli, "commit_and_push_if_repo", commit)
    monkeypatch.delenv("FLASHCARDS_SOURCE", raising=False)

    class Env:
        pass

    e = Env()
    e.tmp, e.repo, e.source, e.config = tmp_path, repo, source, config
    e.client, e.events, e.hooks = client, events, Hooks

    def run(payload):
        text = payload if isinstance(payload, str) else json.dumps(payload)
        monkeypatch.setattr("sys.stdin", io.StringIO(text))
        return main(["review", "replace", "--config", str(config)])

    e.run = run
    e.head = lambda: _git(repo, "rev-parse", "HEAD").strip()
    return e


def _draft(q, a="An answer.", deck="Software Engineering", **extra):
    return {"question": q, "answer": a, "deck": deck, **extra}


def test_review_replace_markdown_card_takes_the_r10_path(repo_env, capsys):
    e = repo_env
    drafts = [_draft("What is a ref?"),
              _draft("What is HEAD?", deck="Psychology", category="Cognition")]
    code = e.run({"card_id": 1, "old_front": "What is a branch?",
                  "cards": drafts})
    assert code == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == (
        '{"added": 2, "note_id": 101, "in_markdown": true}')
    text = e.source.read_text(encoding="utf-8")
    assert "What is a branch?" not in text
    cards, issues, _ = parse_file(e.source)
    assert issues == []
    originals = [c for c in parse_lines(VALID_MD.splitlines(True))[0]
                 if c.question != "What is a branch?"]
    assert [c.question for c in cards[:-2]] == [c.question for c in originals]
    today = date.today().isoformat()
    for c, q, deck in zip(cards[-2:], ["What is a ref?", "What is HEAD?"],
                          ["Software Engineering", "Psychology"]):
        assert (c.question, c.category, c.deck, c.added, c.imported) == (
            q, "Git", deck, today, "")
    assert e.events == ["pull", "findDuplicate", "deleteNotes", "commit"]
    assert "What is HEAD?" in e.client.text_at_delete
    assert _git(e.repo, "log", "-1", "--format=%s").strip() == (
        "flashcards review: replace 'What is a branch?' with 2 card(s)")
    assert _git(e.repo, "status", "--porcelain") == ""
    assert "Replaced 'What is a branch?' with 2 card(s)" in captured.err


def test_review_replace_anki_only_card_appends_one_draft_and_deletes_the_note(
        repo_env, capsys):
    e = repo_env
    before = e.source.read_bytes()
    code = e.run({"card_id": 5, "old_front": "What is a data lake?",
                  "cards": [_draft("What is a lake house?", category="Git")]})
    assert code == 0
    assert capsys.readouterr().out.strip() == (
        '{"added": 1, "note_id": 50, "in_markdown": false}')
    after = e.source.read_bytes()
    assert after.startswith(before)
    appended = after[len(before):].decode()
    assert "* **Category:** Data Engineering\n" in appended
    assert appended.count("**Q:**") == 1
    assert e.events == ["pull", "findDuplicate", "notesInfo", "deleteNotes",
                        "commit"]
    assert e.client.note_deletions == [[50]]
    assert 5 not in [c["cardId"] for c in e.client.cards]
    assert _git(e.repo, "log", "-1", "--format=%s").strip().endswith(
        "with 1 card(s)")


def test_review_replace_anki_only_card_without_a_single_category_writes_it_empty(
        repo_env):
    e = repo_env
    assert e.run({"card_id": 6, "old_front": LONG_Q,
                  "cards": [_draft("What is quorum?", category="Git")]}) == 0
    lines = e.source.read_text(encoding="utf-8").splitlines()
    assert "* **Category:**" in lines
    cards, issues, _ = parse_file(e.source)
    assert issues == []
    assert cards[-1].question == "What is quorum?"
    assert cards[-1].category == ""


def _snapshot_tree(root):
    return {p: p.read_bytes() for p in root.rglob("*")
            if p.is_file() and ".git" not in p.parts}


OK_CARD = {"question": "Q?", "answer": "A.", "deck": "Psychology"}
BAD_INPUTS = [
    ("not json", "Input is not valid JSON:"),
    ("[1]", "JSON body must be an object"),
    ({"old_front": "What is a branch?", "cards": [OK_CARD]}, "card_id is required."),
    ({"card_id": "x", "old_front": "What is a branch?", "cards": [OK_CARD]},
     "card_id is required."),
    ({"card_id": 1, "cards": [OK_CARD]}, "old_front is required."),
    ({"card_id": 1, "old_front": "", "cards": [OK_CARD]}, "old_front is required."),
    ({"card_id": 1, "old_front": "What is a branch?"},
     "Need at least one card to accept."),
    ({"card_id": 1, "old_front": "What is a branch?", "cards": []},
     "Need at least one card to accept."),
    ({"card_id": 1, "old_front": "What is a branch?", "cards": "x"},
     "Need at least one card to accept."),
    ({"card_id": 1, "old_front": "What is a branch?",
      "cards": [{**OK_CARD, "answer": "  "}]}, "missing its answer."),
    ({"card_id": 1, "old_front": "What is a branch?",
      "cards": [{"question": "Q?", "answer": "A."}]}, "missing its deck."),
    ({"card_id": 1, "old_front": "What is a branch?", "cards": ["x"]},
     "missing its question."),
]


@pytest.mark.parametrize("payload, copy", BAD_INPUTS)
def test_review_replace_bad_input_exits_2_before_any_pull_or_anki_call(
        repo_env, capsys, payload, copy):
    e = repo_env
    before, head = _snapshot_tree(e.repo), e.head()
    assert e.run(payload) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert copy in captured.err
    assert e.events == []
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert e.client.note_deletions == []


@pytest.mark.parametrize("case, copy", [
    ("unknown", "No Anki note with Front 'What is a ghost?'"),
    ("two", "matches 2 Anki notes; refusing to guess."),
    ("again", "No Anki note with Front 'What is a branch?'"),
])
def test_review_replace_unresolved_front_exits_2_with_nothing_written(
        repo_env, capsys, case, copy):
    e = repo_env
    front = "What is a ghost?" if case == "unknown" else "What is a branch?"
    payload = {"card_id": 1, "old_front": front, "cards": [_draft("New?")]}
    if case == "two":
        e.client.cards.append({"cardId": 9, "note": 109, "front": front,
                               "deck": "Psychology", "queue": 0, "type": 0,
                               "tags": [], "flags": 0})
    if case == "again":
        assert e.run(payload) == 0
        capsys.readouterr()
    before, head = _snapshot_tree(e.repo), e.head()
    deletions = list(e.client.note_deletions)
    assert e.run(payload) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert copy in captured.err
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert e.client.note_deletions == deletions


def test_review_replace_anki_unreachable_exits_1_with_nothing_written(
        repo_env, capsys):
    e = repo_env
    e.client.unreachable = True
    before, head = _snapshot_tree(e.repo), e.head()
    assert e.run({"card_id": 1, "old_front": "What is a branch?",
                  "cards": [_draft("New?")]}) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "Cannot reach AnkiConnect at http://fake" in captured.err
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert "commit" not in e.events


def test_review_replace_failed_pull_exits_2_before_anything_is_read(
        repo_env, capsys):
    e = repo_env
    _git(e.repo, "remote", "add", "origin", str(e.tmp / "no-such-remote"))
    before, head = _snapshot_tree(e.repo), e.head()
    assert e.run({"card_id": 1, "old_front": "What is a branch?",
                  "cards": [_draft("New?")]}) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "git pull failed in" in captured.err
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert e.events == ["pull"]


def test_review_replace_failed_delete_leaves_drafts_pending_and_original_flagged(
        repo_env, capsys):
    e = repo_env
    head = e.head()
    e.client.delete_error = AnkiConnectError("AnkiConnect deleteNotes failed: boom")
    assert e.run({"card_id": 1, "old_front": "What is a branch?",
                  "cards": [_draft("New?")]}) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "AnkiConnect deleteNotes failed: boom" in captured.err
    cards, issues, _ = parse_file(e.source)
    assert issues == []
    assert "What is a branch?" not in [c.question for c in cards]
    assert cards[-1].question == "New?" and cards[-1].imported == ""
    flags = {c["cardId"]: c["flags"] for c in e.client.cards}
    assert flags[1] == 3
    assert "commit" not in e.events and e.head() == head


def test_review_replace_failed_commit_exits_2_and_the_write_stands(
        repo_env, capsys):
    e = repo_env
    e.hooks.commit_error = PersonalRepoError("git commit failed in /x: boom")
    assert e.run({"card_id": 1, "old_front": "What is a branch?",
                  "cards": [_draft("New?")]}) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "git commit failed in /x: boom" in captured.err
    cards, _, _ = parse_file(e.source)
    assert cards[-1].question == "New?"
    assert e.client.note_deletions == [[101]]


# ---------------------------------------------------------- review clear-flag

@pytest.fixture
def clear(env, monkeypatch):
    def run(payload, config=None):
        text = payload if isinstance(payload, str) else json.dumps(payload)
        monkeypatch.setattr("sys.stdin", io.StringIO(text))
        return main(["review", "clear-flag", "--config", str(config or env.config)])

    env.clear = run
    return env


def test_review_clear_flag_anki_unreachable_exits_1_with_s9(clear, capsys):
    e = clear
    e.client.unreachable = True
    before = _snapshot_tree(e.tmp)
    assert e.clear({"card_id": 2}) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "ERROR" in captured.err
    assert "Cannot reach AnkiConnect at http://fake" in captured.err
    assert "Flag cleared" not in captured.err
    assert e.client.flag_updates == []
    assert _snapshot_tree(e.tmp) == before


@pytest.mark.parametrize("bare", [False, True])
def test_review_clear_flag_sets_only_the_flag_and_prints_v7(
        clear, capsys, monkeypatch, bare):
    e = clear
    config = e.config
    if bare:
        config = e.tmp / "bare.toml"
        save_config(Config(source_file="",
                           taxonomy_file=str(e.tmp / "missing" / "taxonomy.toml"),
                           log_file=""), config)
    before = _snapshot_tree(e.tmp)
    assert e.clear({"card_id": 2}, config) == 0
    captured = capsys.readouterr()
    assert captured.out == '{"cleared": true, "card_id": 2}\n'
    assert captured.err.rstrip().endswith("Flag cleared on card 2")
    flags = {c["cardId"]: c["flags"] for c in e.client.cards}
    assert (flags[2], flags[1], flags[5], flags[6]) == (0, 3, 1, 4)
    c = e.client
    assert c.flag_updates == [(2, 0)]
    assert not (c.added or c.field_updates or c.note_deletions
                or c.deck_changes or c.created_decks)
    assert _snapshot_tree(e.tmp) == before
    assert e.pulls == [] and e.commits == [] and e.gits == []


@pytest.mark.parametrize("payload, copy", [
    ("", "Input is not valid JSON:"),
    ("not json", "Input is not valid JSON:"),
    ("[2]", "JSON body must be an object"),
    ({}, "card_id is required."),
    ({"card_id": None}, "card_id is required."),
    ({"card_id": "x"}, "card_id is required."),
])
def test_review_clear_flag_bad_input_exits_2_before_any_anki_call(
        clear, capsys, payload, copy):
    e = clear
    e.client.unreachable = True
    before = _snapshot_tree(e.tmp)
    assert e.clear(payload) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert copy in captured.err
    assert e.client.flag_updates == []
    assert _snapshot_tree(e.tmp) == before


# ------------------------------------------------------------- review delete

BRANCH_BLOCK = ("**Q:** What is a branch?\n"
                "**A:** An independent line of work in git.\n"
                "* **Category:** Git\n"
                "* **Deck:** Software Engineering\n"
                "* **Added:** 2026-07-25\n"
                "* **Imported:** 2026-07-30\n\n")
BRANCH_GONE = VALID_MD.replace(BRANCH_BLOCK, "")


@pytest.fixture
def delete_env(repo_env, monkeypatch):
    e = repo_env

    def run(payload):
        text = payload if isinstance(payload, str) else json.dumps(payload)
        monkeypatch.setattr("sys.stdin", io.StringIO(text))
        return main(["review", "delete", "--config", str(e.config)])

    e.run = run
    return e


DELETE_BAD_COPY = "Delete takes no cards — use flashcards review replace to replace the card."
DELETE_BAD_INPUTS = [
    ("", "Input is not valid JSON:"),
    ("not json", "Input is not valid JSON:"),
    ("[1]", "JSON body must be an object"),
    ({"old_front": "What is a branch?"}, "card_id is required."),
    ({"card_id": "x", "old_front": "What is a branch?"}, "card_id is required."),
    ({"card_id": 1}, "old_front is required."),
    ({"card_id": 1, "old_front": ""}, "old_front is required."),
    ({"card_id": 1, "old_front": "What is a branch?", "cards": []}, DELETE_BAD_COPY),
    ({"card_id": 1, "old_front": "What is a branch?", "cards": [OK_CARD]},
     DELETE_BAD_COPY),
    ({"card_id": 1, "old_front": "What is a branch?", "cards": None}, DELETE_BAD_COPY),
]


@pytest.mark.parametrize("payload, copy", DELETE_BAD_INPUTS)
def test_review_delete_bad_input_exits_2_before_any_pull_or_anki_call(
        delete_env, capsys, payload, copy):
    e = delete_env
    before, head = _snapshot_tree(e.repo), e.head()
    assert e.run(payload) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert copy in captured.err
    assert e.events == []
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert e.client.note_deletions == []


def test_review_delete_failed_pull_exits_2_before_anything_is_read(
        delete_env, capsys):
    e = delete_env
    _git(e.repo, "remote", "add", "origin", str(e.tmp / "no-such-remote"))
    before, head = _snapshot_tree(e.repo), e.head()
    assert e.run({"card_id": 1, "old_front": "What is a branch?"}) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "git pull failed in" in captured.err
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert e.events == ["pull"]


@pytest.mark.parametrize("case, copy", [
    ("unknown", "No Anki note with Front 'What is a ghost?'"),
    ("two", "matches 2 Anki notes; refusing to guess."),
    ("unreachable", "Cannot reach AnkiConnect at http://fake"),
])
def test_review_delete_unresolved_front_or_anki_unreachable_writes_nothing(
        delete_env, capsys, case, copy):
    e = delete_env
    front = "What is a ghost?" if case == "unknown" else "What is a branch?"
    if case == "two":
        e.client.cards.append({"cardId": 9, "note": 109, "front": front,
                               "deck": "Psychology", "queue": 0, "type": 0,
                               "tags": [], "flags": 0})
    if case == "unreachable":
        e.client.unreachable = True
    before, head = _snapshot_tree(e.repo), e.head()
    assert e.run({"card_id": 1, "old_front": front}) == (
        1 if case == "unreachable" else 2)
    captured = capsys.readouterr()
    assert captured.out == ""
    assert copy in captured.err
    assert _snapshot_tree(e.repo) == before and e.head() == head
    assert "deleteNotes" not in e.events and "commit" not in e.events
    assert e.client.note_deletions == []


def test_review_delete_failed_delete_after_the_write_leaves_the_note_flagged(
        delete_env, capsys):
    e = delete_env
    head = e.head()
    e.client.delete_error = AnkiConnectError("AnkiConnect deleteNotes failed: boom")
    assert e.run({"card_id": 1, "old_front": "What is a branch?"}) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "AnkiConnect deleteNotes failed: boom" in captured.err
    assert e.source.read_text(encoding="utf-8") == BRANCH_GONE
    flags = {c["cardId"]: c["flags"] for c in e.client.cards}
    assert flags[1] == 3
    assert "commit" not in e.events and e.head() == head


def test_review_delete_failed_commit_exits_2_and_the_write_stands(
        delete_env, capsys):
    e = delete_env
    e.hooks.commit_error = PersonalRepoError("git commit failed in /x: boom")
    assert e.run({"card_id": 1, "old_front": "What is a branch?"}) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "git commit failed in /x: boom" in captured.err
    assert e.source.read_text(encoding="utf-8") == BRANCH_GONE
    assert e.client.note_deletions == [[101]]


def test_review_delete_markdown_card_removes_the_block_and_deletes_the_note_last(
        delete_env, capsys):
    e = delete_env
    assert e.run({"card_id": 1, "old_front": "What is a branch?"}) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == (
        '{"deleted": true, "note_id": 101, "in_markdown": true}')
    assert e.source.read_text(encoding="utf-8") == BRANCH_GONE
    assert e.events == ["pull", "findDuplicate", "deleteNotes", "commit"]
    assert e.client.text_at_delete == BRANCH_GONE
    assert _git(e.repo, "log", "-1", "--format=%s").strip() == (
        "flashcards review: delete 'What is a branch?'")
    assert _git(e.repo, "status", "--porcelain") == ""
    assert "Deleted 'What is a branch?'" in captured.err
    head, deletions = e.head(), list(e.client.note_deletions)
    assert e.run({"card_id": 1, "old_front": "What is a branch?"}) == 2
    captured = capsys.readouterr()
    assert "No Anki note with Front 'What is a branch?'" in captured.err
    assert e.source.read_text(encoding="utf-8") == BRANCH_GONE
    assert e.head() == head and e.client.note_deletions == deletions == [[101]]


@pytest.mark.parametrize("case", ["anki_only", "after_failed_delete"])
def test_review_delete_anki_only_note_is_deleted_with_nothing_written(
        delete_env, capsys, case):
    e = delete_env
    if case == "anki_only":
        card_id, front, note_id = 6, LONG_Q, 60
    else:
        card_id, front, note_id = 1, "What is a branch?", 101
        e.client.delete_error = AnkiConnectError("AnkiConnect deleteNotes failed: boom")
        assert e.run({"card_id": card_id, "old_front": front}) == 1
        capsys.readouterr()
        e.client.delete_error = None
        del e.events[:]
    before_bytes = e.source.read_bytes()
    before_ino = e.source.stat().st_ino
    head = e.head()
    assert e.run({"card_id": card_id, "old_front": front}) == 0
    captured = capsys.readouterr()
    assert captured.out.strip() == (
        f'{{"deleted": true, "note_id": {note_id}, "in_markdown": false}}')
    if case == "anki_only":
        assert f"Deleted '{LONG_Q[:59]}…'" in captured.err
    assert e.source.read_bytes() == before_bytes
    assert e.source.stat().st_ino == before_ino
    assert e.head() == head
    assert e.events == ["pull", "findDuplicate", "deleteNotes"]
    assert note_id in e.client.note_deletions[-1]
    assert card_id not in [c["cardId"] for c in e.client.cards]


# ------------------------------------------- a pull that changes the notes file

PULLED_BLOCK = ("\n**Q:** What was pulled in?\n"
                "**A:** A block that arrived from the remote.\n"
                "* **Category:** Git\n"
                "* **Deck:** Software Engineering\n"
                "* **Added:** 2026-07-27\n"
                "* **Imported:**\n")


def _pull_appends_a_block(e, monkeypatch):
    pull = cli.pull_if_repo

    def pulling(d):
        with open(e.source, "a", encoding="utf-8") as f:
            f.write(PULLED_BLOCK)
        return pull(d)

    monkeypatch.setattr(cli, "pull_if_repo", pulling)


def test_review_delete_reads_the_file_after_the_pull(delete_env, monkeypatch):
    e = delete_env
    _pull_appends_a_block(e, monkeypatch)
    assert e.run({"card_id": 1, "old_front": "What is a branch?"}) == 0
    text = e.source.read_text(encoding="utf-8")
    assert "What was pulled in?" in text
    assert "What is a branch?" not in text


def test_review_replace_reads_the_file_after_the_pull(repo_env, monkeypatch):
    e = repo_env
    _pull_appends_a_block(e, monkeypatch)
    assert e.run({"card_id": 1, "old_front": "What is a branch?",
                  "cards": [_draft("New?")]}) == 0
    text = e.source.read_text(encoding="utf-8")
    assert "What was pulled in?" in text
    assert "What is a branch?" not in text
    assert "New?" in text
