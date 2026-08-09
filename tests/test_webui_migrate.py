"""The web UI migrate endpoints: /api/migrate/decks | plan | apply.

Same harness as test_webui_api.py: real HTTP against 127.0.0.1, AnkiConnect
faked at the module boundary.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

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
    {"cardId": 1, "front": "What is a branch?", "deck": "Software Engineering",
     "queue": 2, "type": 2, "tags": ["Git"]},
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
def mig(tmp_path, monkeypatch):
    source = tmp_path / "cards.md"
    source.write_text(SOURCE, encoding="utf-8")
    tax = tmp_path / "taxonomy.toml"
    tax.write_text(taxonomy_toml(
        categories=("Git", "DevOps"),
        approved=("Software Engineering", "AI/ML"),
        proposed={"Philosophy": ("2026-08-07", "cursor")},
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


def test_get_migrate_decks_lists_both_sides(mig):
    status, payload = _request(mig.base, "GET", "/api/migrate/decks")
    assert status == 200
    assert payload["from"] == ["Software Engineering", "Psychology"]
    assert payload["to"] == ["Software Engineering", "AI/ML"]


def test_get_migrate_decks_unreachable_anki_is_502(mig):
    mig.client.unreachable = True
    status, payload = _request(mig.base, "GET", "/api/migrate/decks")
    assert status == 502
    assert "Anki" in payload["error"]


def test_plan_returns_counts_and_changes_nothing(mig):
    before = mig.source.read_text(encoding="utf-8")
    status, payload = _request(mig.base, "POST", "/api/migrate/plan",
                               {"from": "Software Engineering", "to": "AI/ML"})
    assert status == 200
    assert payload["moves"] == 1
    assert payload["queue_counts"] == {"review": 1}
    assert payload["rewrites"] == 2
    assert payload["pending"] == 1
    assert mig.client.deck_changes == []
    assert mig.source.read_text(encoding="utf-8") == before
    assert mig.commits == []


def test_plan_rejects_bad_targets(mig):
    for to in ("Software Engineering", "Philosophy", "Nope"):
        status, payload = _request(mig.base, "POST", "/api/migrate/plan",
                                   {"from": "Software Engineering", "to": to})
        assert status == 400, to
        assert payload["error"]


def test_plan_requires_both_decks(mig):
    status, _ = _request(mig.base, "POST", "/api/migrate/plan",
                         {"from": "Software Engineering"})
    assert status == 400


def test_apply_moves_rewrites_commits_and_refreshes(mig):
    status, payload = _request(mig.base, "POST", "/api/migrate/apply",
                               {"from": "Software Engineering", "to": "AI/ML"})
    assert status == 200
    assert payload["moved"] == 1
    assert payload["rewritten"] == 2
    assert "decks" in payload  # refreshed decks payload for the tab
    assert mig.client.deck_changes == [([1], "AI/ML")]
    text = mig.source.read_text(encoding="utf-8")
    assert text.count("* **Deck:** AI/ML") == 2
    assert len(mig.commits) == 1
    assert "migrate" in mig.commits[0][1]


def test_apply_while_run_job_busy_is_409(mig, monkeypatch):
    release = threading.Event()

    def slow_check(path, config):
        release.wait(timeout=5)
        return 0

    monkeypatch.setattr(webui_server, "run_check", slow_check)
    try:
        status, _ = _request(mig.base, "POST", "/api/run/check")
        assert status == 200
        deadline = time.time() + 2
        while time.time() < deadline:  # wait for the worker to mark itself busy
            s, payload = _request(mig.base, "GET", "/api/run/status")
            if payload.get("busy"):
                break
            time.sleep(0.01)
        status, payload = _request(mig.base, "POST", "/api/migrate/apply",
                                   {"from": "Software Engineering", "to": "AI/ML"})
        assert status == 409
        assert mig.client.deck_changes == []
    finally:
        release.set()
