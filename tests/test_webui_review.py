"""The web UI review endpoints: /api/review/flags | rewrite | clear-flag.

Same harness as test_webui_migrate.py: real HTTP against 127.0.0.1, AnkiConnect
faked at the module boundary.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request

import pytest

import flashcards.webui.server as webui_server
from flashcards.config import Config, save_config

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
    assert matched["flag_label"] == "rewrite"
    assert matched["queue_label"] == "review"
    assert matched["question"] == "What is a branch?"
    orphan = by_id[2]
    assert orphan["in_markdown"] is False
    assert orphan["flag_label"] == "split"
    assert orphan["answer"] == "no markdown"


def test_get_flags_unreachable_anki_is_502(rev):
    rev.client.unreachable = True
    status, payload = _request(rev.base, "GET", "/api/review/flags")
    assert status == 502
    assert "Anki" in payload["error"]
    assert "Start Anki" in payload["error"]


def test_rewrite_updates_markdown_anki_flag_and_commits(rev):
    status, payload = _request(rev.base, "POST", "/api/review/rewrite", {
        "card_id": 1,
        "old_front": "What is a branch?",
        "question": "What is a git branch?",
        "answer": "A pointer to a commit.",
    })
    assert status == 200
    assert payload["in_markdown"] is True
    assert payload["note_id"] == 101
    text = rev.source.read_text(encoding="utf-8")
    assert "What is a git branch?" in text
    assert "What is a branch?" not in text
    info = rev.client.cards_info([1])[0]
    assert info["fields"]["Front"]["value"] == "What is a git branch?"
    assert info["flags"] == 0
    assert len(rev.commits) == 1
    assert "review" in rev.commits[0][1]


def test_rewrite_orphan_skips_markdown_and_git(rev):
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/rewrite", {
        "card_id": 2,
        "old_front": "Anki-only orphan?",
        "question": "Still an orphan?",
        "answer": "still no markdown",
    })
    assert status == 200
    assert payload["in_markdown"] is False
    assert rev.source.read_text(encoding="utf-8") == before
    assert rev.commits == []
    info = rev.client.cards_info([2])[0]
    assert info["fields"]["Front"]["value"] == "Still an orphan?"
    assert info["flags"] == 0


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


def test_classify_sets_anki_flag_only(rev):
    before = rev.source.read_text(encoding="utf-8")
    status, payload = _request(rev.base, "POST", "/api/review/classify", {
        "card_id": 2,
        "flag": 3,
    })
    assert status == 200
    assert payload["flag"] == 3
    assert payload["flag_label"] == "rewrite"
    assert rev.client.cards_info([2])[0]["flags"] == 3
    assert rev.source.read_text(encoding="utf-8") == before
    assert rev.commits == []
    assert rev.client.field_updates == []


def test_classify_rejects_reserved_flag(rev):
    status, payload = _request(rev.base, "POST", "/api/review/classify", {
        "card_id": 1,
        "flag": 4,
    })
    assert status == 400
    assert "flag must be" in payload["error"]
    assert rev.client.cards_info([1])[0]["flags"] == 3


def test_rewrite_requires_fields(rev):
    status, _ = _request(rev.base, "POST", "/api/review/rewrite", {
        "card_id": 1, "question": "q", "answer": "a",
    })
    assert status == 400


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
