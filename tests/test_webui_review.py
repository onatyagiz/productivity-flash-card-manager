"""The web UI review endpoints: /api/review/flags | rewrite | clear-flag.

Same harness as test_webui_migrate.py: real HTTP against 127.0.0.1, AnkiConnect
faked at the module boundary.
"""

from __future__ import annotations

import json
from datetime import date
import threading
import time
import urllib.error
import urllib.request

import pytest

import flashcards.webui.server as webui_server
from flashcards.config import Config, save_config
from flashcards.llm import LLMError

from conftest import FakeAnkiClient, taxonomy_toml

SOURCE = """# cards

**Q:** What is a branch?
**A:** An independent line of work in git.
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:** 2026-07-30

**Q:** What is Docker?
**A:** A container runtime.
* **Category:** DevOps
* **Deck:** Software Engineering
* **Added:** 2026-08-01
* **Imported:**
"""

ANKI_CARDS = [
    {"cardId": 1, "note": 101, "front": "What is a branch?",
     "back": "An independent line of work in git.",
     "deck": "Software Engineering", "queue": 2, "type": 2, "flags": 3,
     "tags": ["Git"]},
    {"cardId": 2, "note": 102, "front": "Anki-only orphan?",
     "back": "no markdown",
     "deck": "Psychology", "queue": 1, "type": 1, "flags": 1,
     "tags": ["Cognition"]},
]


def _request(base, method, path, body=None, timeout=2.0):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(f"{base}{path}", data=data, headers=headers,
                                 method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        return e.code, json.loads(raw) if raw else {}


@pytest.fixture
def rev(tmp_path, monkeypatch):
    source = tmp_path / "cards.md"
    source.write_text(SOURCE, encoding="utf-8")
    tax = tmp_path / "taxonomy.toml"
    tax.write_text(taxonomy_toml(
        categories=("Git", "DevOps"),
        approved=("Software Engineering", "Psychology"),
    ), encoding="utf-8")
    cfg = tmp_path / "config.toml"
    save_config(Config(
        source_file=str(source),
        taxonomy_file=str(tax),
        log_file=str(tmp_path / "test.log"),
        llm_keys_file=str(tmp_path / "llm-keys.env"),
    ), cfg)

    client = FakeAnkiClient(
        decks=["Software Engineering", "Psychology"],
        cards=[dict(c) for c in ANKI_CARDS],
    )
    commits = []
    monkeypatch.setattr(webui_server, "AnkiClient", lambda url: client)
    monkeypatch.setattr(webui_server, "commit_and_push_if_repo",
                        lambda d, msg: commits.append((d, msg)))
    monkeypatch.setattr(webui_server, "pull_if_repo", lambda d: None)

    server = webui_server.create_server(config_path=cfg, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]

    class Env:
        pass

    e = Env()
    e.base = f"http://{host}:{port}"
    e.source, e.client, e.commits = source, client, commits
    yield e

    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


def test_get_flags_joins_markdown_and_orphans(rev):
    status, payload = _request(rev.base, "GET", "/api/review/flags")
    assert status == 200
    assert payload["count"] == 2
    by_id = {c["card_id"]: c for c in payload["cards"]}
    matched = by_id[1]
    assert matched["in_markdown"] is True
    assert matched["flag"] == 3
    assert "flag_label" not in matched
    assert matched["queue_label"] == "review"
    assert matched["question"] == "What is a branch?"
    assert matched["category"] == "Git"
    orphan = by_id[2]
    assert orphan["in_markdown"] is False
    assert "flag_label" not in orphan
    assert orphan["flag"] == 1
    assert orphan["answer"] == "no markdown"
    assert orphan["category"] == ""


def test_get_flags_reads_anki_only_category_from_the_configured_taxonomy(rev):
    tax = rev.source.parent / "taxonomy.toml"
    tax.write_text(taxonomy_toml(
        categories=("Git", "Container Runtimes"),
        approved=("Software Engineering", "Psychology"),
    ), encoding="utf-8")
    for c in rev.client.cards[:2]:
        c["tags"] = ["Container_Runtimes"]
    rev.client.cards.append({
        "cardId": 3, "note": 103, "front": "Two tags?", "back": "x",
        "deck": "Psychology", "queue": 2, "type": 2, "flags": 2,
        "tags": ["Git", "Container_Runtimes"],
    })
    status, payload = _request(rev.base, "GET", "/api/review/flags")
    assert status == 200
    by_id = {c["card_id"]: c for c in payload["cards"]}
    assert by_id[2]["category"] == "Container Runtimes"
    assert by_id[2]["deck"] == "Psychology"
    assert by_id[1]["category"] == "Git"
    assert by_id[3]["category"] == ""


def test_get_flags_unreachable_anki_is_502(rev):
    rev.client.unreachable = True
    status, payload = _request(rev.base, "GET", "/api/review/flags")
    assert status == 502
    assert "Anki" in payload["error"]
    assert "Start Anki" in payload["error"]


def test_rewrite_replaces_the_card_and_commits(rev, monkeypatch):
    pulls = []
    monkeypatch.setattr(webui_server, "pull_if_repo", lambda d: pulls.append(d))
    status, payload = _request(rev.base, "POST", "/api/review/rewrite", {
        "card_id": 1,
        "old_front": "What is a branch?",
        "question": "What is a git branch?",
        "answer": "A pointer to a commit.",
        "category": "DevOps",
    })
    assert status == 200
    assert payload == {"note_id": 101, "in_markdown": True,
                       "question": "What is a git branch?"}
    assert len(pulls) == 1
    text = rev.source.read_text(encoding="utf-8")
    assert "**Q:** What is Docker?" in text
    assert "What is a branch?" not in text
    assert text.count("**Q:**") == 2
    new_block = text[text.index("**Q:** What is a git branch?"):]
    assert "* **Category:** Git\n" in new_block
    assert "* **Deck:** Software Engineering\n" in new_block
    assert f"* **Added:** {date.today().isoformat()}\n" in new_block
    assert new_block.rstrip("\n").endswith("* **Imported:**")
    assert rev.client.find_duplicate("What is a branch?") == []
    assert rev.client.field_updates == []
    assert rev.client.flag_updates == []
    assert rev.client.note_deletions == [[101]]
    assert [m for _, m in rev.commits] == [
        "flashcards review: rewrite 'What is a git branch?'"]


@pytest.mark.parametrize("tag,expected", [
    ("Cognition", "* **Category:**\n"),
    ("DevOps", "* **Category:** DevOps\n"),
])
def test_rewrite_anki_only_card_appends_and_deletes_the_note(
        rev, tag, expected):
    rev.client.cards[1]["tags"] = [tag]
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/rewrite", {
        "card_id": 2,
        "old_front": "Anki-only orphan?",
        "question": "Still an orphan?",
        "answer": "still no markdown",
    })
    assert status == 200
    assert payload["in_markdown"] is False
    text = rev.source.read_text(encoding="utf-8")
    assert text.startswith(before)
    appended = text[len(before):]
    assert appended.count("**Q:**") == 1
    assert expected in appended
    assert "* **Deck:** Psychology\n" in appended
    assert rev.client.note_deletions == [[102]]
    assert [m for _, m in rev.commits] == [
        "flashcards review: rewrite 'Still an orphan?'"]


@pytest.mark.parametrize("card_id,old_front", [
    (1, "What is a branch?"), (2, "Anki-only orphan?")])
@pytest.mark.parametrize("field,message", [
    ("question", "A draft card is missing its question."),
    ("answer", "A draft card is missing its answer."),
])
def test_rewrite_refuses_an_empty_field_with_nothing_written(
        rev, card_id, old_front, field, message):
    before = rev.source.read_bytes()
    rev.client.unreachable = True
    body = {"card_id": card_id, "old_front": old_front,
            "question": "a question", "answer": "an answer"}
    body[field] = ""
    status, payload = _request(rev.base, "POST", "/api/review/rewrite", body)
    assert status == 400
    assert payload == {"error": message}
    assert rev.source.read_bytes() == before
    assert rev.commits == []


def test_second_rewrite_is_refused_by_r5_with_nothing_written(rev):
    body = {"card_id": 1, "old_front": "What is a branch?",
            "question": "What is a git branch?", "answer": "A pointer."}
    status, _ = _request(rev.base, "POST", "/api/review/rewrite", body)
    assert status == 200
    after_first = rev.source.read_bytes()
    status, payload = _request(rev.base, "POST", "/api/review/rewrite", body)
    assert status == 400
    assert payload == {"error": (
        "No Anki note with Front 'What is a branch?' "
        "— resolve before rewriting.")}
    assert rev.source.read_bytes() == after_first
    assert len(rev.commits) == 1
    assert rev.client.note_deletions == [[101]]


def test_clear_flag_does_not_rewrite(rev):
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/clear-flag", {
        "card_id": 1,
    })
    assert status == 200
    assert payload["cleared"] is True
    assert rev.source.read_text(encoding="utf-8") == before
    assert rev.commits == []
    assert rev.client.cards_info([1])[0]["flags"] == 0
    assert rev.client.field_updates == []


def test_classify_path_is_unknown_api_path(rev):
    before = rev.source.read_bytes()
    for body in ({"card_id": 2, "flag": 3}, {"card_id": 1, "flag": 4}):
        status, payload = _request(rev.base, "POST", "/api/review/classify", body)
        assert status == 404
        assert payload == {"error": "Unknown API path: /api/review/classify"}
    assert rev.client.flag_updates == []
    assert rev.source.read_bytes() == before
    assert rev.commits == []


def test_rewrite_requires_fields(rev):
    status, _ = _request(rev.base, "POST", "/api/review/rewrite", {
        "card_id": 1, "question": "q", "answer": "a",
    })
    assert status == 400


class FakeWebLLM:
    """Stands in for LLMClient inside the server; class-level knobs per test."""

    instances: list = []
    reply: dict = {}
    error: Exception | None = None

    def __init__(self, spec, *, timeout=60.0, env=None):
        from flashcards.llm import split_spec

        self.provider, self.model = split_spec(spec)
        self.spec = spec
        self.timeout = timeout
        self.env = env
        self.calls: list[tuple[str, str]] = []
        FakeWebLLM.instances.append(self)

    def complete_json(self, system, user):
        self.calls.append((system, user))
        if FakeWebLLM.error is not None:
            raise FakeWebLLM.error
        return dict(FakeWebLLM.reply)


@pytest.fixture
def fake_llm(monkeypatch):
    FakeWebLLM.instances = []
    FakeWebLLM.reply = {"question": "Better Q?", "answer": "Better A."}
    FakeWebLLM.error = None
    monkeypatch.setattr(webui_server, "LLMClient", FakeWebLLM)
    return FakeWebLLM


def test_propose_uses_the_config_default_model(rev, fake_llm):
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "question": "What is a branch?",
        "answer": "An independent line of work in git.",
        "guidance": "mention commits",
    })
    assert status == 200
    assert payload["question"] == "Better Q?"
    assert payload["answer"] == "Better A."
    assert payload["model"] == Config().llm_default

    client = fake_llm.instances[0]
    assert client.spec == Config().llm_default
    system, user = client.calls[0]
    assert "What is a branch?" in user
    assert "mention commits" in user
    # Proposals are read-only: nothing written, nothing committed.
    assert rev.source.read_text(encoding="utf-8") == before
    assert rev.commits == []
    assert rev.client.field_updates == []
    assert rev.client.flag_updates == []


def test_propose_accepts_a_model_override(rev, fake_llm):
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "question": "q", "answer": "a",
        "model": "gemini:gemini-2.5-flash",
    })
    assert status == 200
    assert payload["model"] == "gemini:gemini-2.5-flash"
    assert fake_llm.instances[0].spec == "gemini:gemini-2.5-flash"


def test_propose_rejects_a_bad_model_spec(rev, fake_llm):
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "question": "q", "answer": "a", "model": "not-a-spec",
    })
    assert status == 400
    assert "provider:model" in payload["error"]


def test_propose_requires_a_question(rev, fake_llm):
    status, _ = _request(rev.base, "POST", "/api/review/propose", {
        "answer": "a",
    })
    assert status == 400
    assert fake_llm.instances == []


def test_propose_llm_failure_is_502(rev, fake_llm):
    fake_llm.error = LLMError("anthropic rejected the API key (HTTP 401)")
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "question": "q", "answer": "a",
    })
    assert status == 502
    assert "API key" in payload["error"]


def test_propose_bad_llm_reply_is_502(rev, fake_llm):
    fake_llm.reply = {"question": "only a question"}
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "question": "q", "answer": "a",
    })
    assert status == 502
    assert "question" in payload["error"]


def test_propose_passes_keys_file_env_to_the_client(rev, fake_llm, tmp_path):
    from flashcards.llm import write_key_file

    write_key_file(tmp_path / "llm-keys.env",
                   {"ANTHROPIC_API_KEY": "sk-from-file"})
    status, _ = _request(rev.base, "POST", "/api/review/propose", {
        "question": "q", "answer": "a",
    })
    assert status == 200
    env = fake_llm.instances[0].env
    assert env is not None
    assert env["ANTHROPIC_API_KEY"] == "sk-from-file"


def test_llm_ping_endpoint_replies_with_the_model(rev, fake_llm):
    fake_llm.reply = {"ok": True}
    status, payload = _request(rev.base, "POST", "/api/llm/ping", {})
    assert status == 200
    assert payload["model"] == Config().llm_default
    assert payload["reply"] == {"ok": True}


def test_llm_ping_endpoint_accepts_a_model_override(rev, fake_llm):
    fake_llm.reply = {"ok": True}
    status, payload = _request(rev.base, "POST", "/api/llm/ping", {
        "model": "openai:gpt-5-mini",
    })
    assert status == 200
    assert payload["model"] == "openai:gpt-5-mini"
    assert fake_llm.instances[0].spec == "openai:gpt-5-mini"


def test_llm_ping_endpoint_reports_failures_as_502(rev, fake_llm):
    fake_llm.error = LLMError("No anthropic API key — set ANTHROPIC_API_KEY.")
    status, payload = _request(rev.base, "POST", "/api/llm/ping", {})
    assert status == 502
    assert "API key" in payload["error"]


DRAFTS = [
    {"question": "What is a scheduler?", "answer": "It decides review times.",
     "category": "Git", "deck": "Software Engineering"},
    {"question": "What is retention?", "answer": "How much you remember.",
     "category": "Git", "deck": "Software Engineering"},
]


def test_propose_prereq_kind_returns_card_drafts(rev, fake_llm):
    fake_llm.reply = {"cards": [{"question": "P1?", "answer": "A1."}]}
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "kind": "prereq",
        "question": "What is a branch?",
        "answer": "An independent line of work in git.",
        "guidance": "one basic card",
    })
    assert status == 200
    assert payload["kind"] == "prereq"
    assert payload["cards"] == [{"question": "P1?", "answer": "A1."}]
    system, user = fake_llm.instances[0].calls[0]
    assert "prerequisite" in system.lower()
    assert "one basic card" in user
    # Proposals stay read-only.
    assert rev.source.read_text(encoding="utf-8") == before
    assert rev.commits == []


def test_propose_split_kind_uses_the_split_prompt(rev, fake_llm):
    fake_llm.reply = {"cards": [
        {"question": "S1?", "answer": "A1."},
        {"question": "S2?", "answer": "A2."},
    ]}
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "kind": "split", "question": "q", "answer": "a",
    })
    assert status == 200
    assert len(payload["cards"]) == 2
    system, _ = fake_llm.instances[0].calls[0]
    assert "split" in system.lower()


def test_propose_rejects_an_unknown_kind(rev, fake_llm):
    status, payload = _request(rev.base, "POST", "/api/review/propose", {
        "kind": "explode", "question": "q", "answer": "a",
    })
    assert status == 400
    assert "kind" in payload["error"]
    assert fake_llm.instances == []


PREREQ_BODY_DRAFTS = [
    {"question": "What is a scheduler?", "answer": "It decides review times.",
     "category": "DevOps", "deck": "Software Engineering"},
    {"question": "What is retention?", "answer": "How much you remember.",
     "category": "", "deck": "Psychology"},
]


@pytest.mark.parametrize("card_id,old_front,note_id,in_markdown", [
    (1, "What is a branch?", 101, True),
    (2, "Anki-only orphan?", 102, False),
])
def test_accept_prereqs_replaces_the_card_and_commits(
        rev, monkeypatch, card_id, old_front, note_id, in_markdown):
    pulls = []
    monkeypatch.setattr(webui_server, "pull_if_repo", lambda d: pulls.append(d))
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/accept-prereqs", {
        "card_id": card_id, "old_front": old_front,
        "cards": PREREQ_BODY_DRAFTS,
    })
    assert status == 200
    assert payload == {"added": 2, "note_id": note_id,
                       "in_markdown": in_markdown}
    assert len(pulls) == 1
    text = rev.source.read_text(encoding="utf-8")
    if in_markdown:
        assert "What is a branch?" not in text
        assert "**Q:** What is Docker?" in text
        new_part = text[text.index("**Q:** What is a scheduler?"):]
        assert new_part.count("* **Category:** Git\n") == 2
    else:
        assert text.startswith(before)
        new_part = text[len(before):]
        assert new_part.count("* **Category:**\n") == 2
    assert new_part.count("**Q:**") == 2
    assert rev.client.note_deletions == [[note_id]]
    assert rev.client.flag_updates == []
    assert [m for _, m in rev.commits] == [
        "flashcards review: 2 prereq card(s)"]


def test_accept_prereqs_anki_only_card_takes_its_category_from_the_tag(rev):
    rev.client.cards[1]["tags"] = ["DevOps"]
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/accept-prereqs", {
        "card_id": 2, "old_front": "Anki-only orphan?",
        "cards": PREREQ_BODY_DRAFTS,
    })
    assert status == 200
    assert payload["in_markdown"] is False
    text = rev.source.read_text(encoding="utf-8")
    assert text.startswith(before)
    assert text[len(before):].count("* **Category:** DevOps\n") == 2


@pytest.mark.parametrize("missing", ["missing", "empty"])
def test_accept_prereqs_without_old_front_is_refused_by_r8(
        rev, monkeypatch, missing):
    pulls = []
    monkeypatch.setattr(webui_server, "pull_if_repo", lambda d: pulls.append(d))
    before = rev.source.read_bytes()
    body = {"card_id": 1, "cards": PREREQ_BODY_DRAFTS}
    if missing == "empty":
        body["old_front"] = ""
    status, payload = _request(rev.base, "POST",
                               "/api/review/accept-prereqs", body)
    assert status == 400
    assert payload == {"error": "old_front is required."}
    assert pulls == []
    assert rev.source.read_bytes() == before
    assert rev.client.note_deletions == []
    assert rev.commits == []


def test_second_accept_prereqs_is_refused_by_r5_with_nothing_written(rev):
    body = {"card_id": 1, "old_front": "What is a branch?",
            "cards": PREREQ_BODY_DRAFTS}
    status, _ = _request(rev.base, "POST", "/api/review/accept-prereqs", body)
    assert status == 200
    after_first = rev.source.read_bytes()
    status, payload = _request(rev.base, "POST",
                               "/api/review/accept-prereqs", body)
    assert status == 400
    assert payload == {"error": (
        "No Anki note with Front 'What is a branch?' "
        "— resolve before rewriting.")}
    assert rev.source.read_bytes() == after_first
    assert len(rev.commits) == 1
    assert rev.client.note_deletions == [[101]]


def test_accept_prereqs_refuses_a_draft_without_deck_with_nothing_written(rev):
    before = rev.source.read_bytes()
    status, payload = _request(rev.base, "POST", "/api/review/accept-prereqs", {
        "card_id": 1, "old_front": "What is a branch?",
        "cards": [{"question": "q", "answer": "a", "category": "Git"}],
    })
    assert status == 400
    assert payload == {"error": "A draft card is missing its deck."}
    assert rev.source.read_bytes() == before
    assert rev.client.note_deletions == []
    assert rev.commits == []


def test_accept_split_rewrites_markdown_and_deletes_the_note(rev):
    status, payload = _request(rev.base, "POST", "/api/review/accept-split", {
        "card_id": 1,
        "old_front": "What is a branch?",
        "cards": DRAFTS,
    })
    assert status == 200
    assert payload["added"] == 2
    assert payload["note_id"] == 101
    assert payload["in_markdown"] is True
    text = rev.source.read_text(encoding="utf-8")
    assert "What is a branch?" not in text
    assert "What is a scheduler?" in text
    assert rev.client.note_deletions == [[101]]
    assert len(rev.commits) == 1
    assert "split" in rev.commits[0][1]


def test_accept_split_takes_the_originals_category_and_checks_only_question_answer_and_deck(rev):
    drafts = [
        {"question": "Q one?", "answer": "A one.",
         "deck": "Software Engineering", "category": "DevOps"},
        {"question": "Q two?", "answer": "A two.",
         "deck": "Software Engineering", "category": ""},
        {"question": "Q three?", "answer": "A three.",
         "deck": "Software Engineering"},
    ]
    status, payload = _request(rev.base, "POST", "/api/review/accept-split", {
        "card_id": 1, "old_front": "What is a branch?", "cards": drafts,
    })
    assert status == 200
    assert payload["added"] == 3
    text = rev.source.read_text(encoding="utf-8")
    appended = text[text.index("**Q:** Q one?"):]
    assert appended.count("* **Category:** Git\n") == 3
    assert rev.client.note_deletions == [[101]]


def test_accept_split_anki_only_card_takes_its_category_from_the_tag(rev):
    rev.client.cards[1]["tags"] = ["DevOps"]
    before = rev.source.read_text(encoding="utf-8")
    drafts = [
        {"question": "Q one?", "answer": "A one.", "deck": "Psychology"},
        {"question": "Q two?", "answer": "A two.", "deck": "Psychology"},
    ]
    status, payload = _request(rev.base, "POST", "/api/review/accept-split", {
        "card_id": 2, "old_front": "Anki-only orphan?", "cards": drafts,
    })
    assert status == 200
    assert payload["in_markdown"] is False
    text = rev.source.read_text(encoding="utf-8")
    assert text.startswith(before)
    assert text[len(before):].count("* **Category:** DevOps\n") == 2


def test_accept_split_refuses_a_draft_without_a_deck(rev):
    before = rev.source.read_bytes()
    status, payload = _request(rev.base, "POST", "/api/review/accept-split", {
        "card_id": 1, "old_front": "What is a branch?",
        "cards": [{"question": "q", "answer": "a"}],
    })
    assert status == 400
    assert payload == {"error": "A draft card is missing its deck."}
    assert rev.source.read_bytes() == before
    assert rev.client.note_deletions == []


def test_accept_split_missing_front_is_400_and_touches_nothing(rev):
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/accept-split", {
        "card_id": 1,
        "old_front": "does not exist",
        "cards": DRAFTS,
    })
    assert status == 400
    assert "No Anki note" in payload["error"]
    assert rev.source.read_text(encoding="utf-8") == before
    assert rev.client.note_deletions == []
    assert rev.commits == []


def test_accept_endpoints_respect_the_busy_lock(rev, monkeypatch):
    release = threading.Event()

    def slow_check(path, config):
        release.wait(timeout=5)
        return 0

    monkeypatch.setattr(webui_server, "run_check", slow_check)
    try:
        status, _ = _request(rev.base, "POST", "/api/run/check")
        assert status == 200
        deadline = time.time() + 2
        while time.time() < deadline:
            _, payload = _request(rev.base, "GET", "/api/run/status")
            if payload.get("busy"):
                break
            time.sleep(0.01)
        status, _ = _request(rev.base, "POST", "/api/review/accept-prereqs", {
            "card_id": 1, "old_front": "What is a branch?", "cards": DRAFTS,
        })
        assert status == 409
        status, _ = _request(rev.base, "POST", "/api/review/accept-split", {
            "card_id": 1, "old_front": "What is a branch?", "cards": DRAFTS,
        })
        assert status == 409
        assert rev.client.note_deletions == []
    finally:
        release.set()


def test_rewrite_while_run_job_busy_is_409(rev, monkeypatch):
    release = threading.Event()

    def slow_check(path, config):
        release.wait(timeout=5)
        return 0

    monkeypatch.setattr(webui_server, "run_check", slow_check)
    try:
        status, _ = _request(rev.base, "POST", "/api/run/check")
        assert status == 200
        deadline = time.time() + 2
        while time.time() < deadline:
            _, payload = _request(rev.base, "GET", "/api/run/status")
            if payload.get("busy"):
                break
            time.sleep(0.01)
        status, payload = _request(rev.base, "POST", "/api/review/rewrite", {
            "card_id": 1,
            "old_front": "What is a branch?",
            "question": "x",
            "answer": "y",
        })
        assert status == 409
        assert rev.client.field_updates == []
        status, payload = _request(rev.base, "POST", "/api/review/clear-flag", {
            "card_id": 1,
        })
        assert status == 409
        assert rev.client.flag_updates == []
    finally:
        release.set()
