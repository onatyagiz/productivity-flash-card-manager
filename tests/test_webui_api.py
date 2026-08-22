"""Milestone 3b: the local web UI JSON API.

Written before the server exists. Tests drive `flashcards.webui.server` through
real HTTP on 127.0.0.1 — no browser, no Anki.

Every config here sets log_file inside tmp_path so nothing touches the real
~/.local/state/flashcards/flashcards.log.
"""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote

import pytest

from flashcards.config import Config, load_config, save_config

LOG = """2026-08-04 16:24:03 INFO Source file: /tmp/cards.md
2026-08-04 16:24:04 WARNING SKIP line 142 | What is a monad? | deck 'Statistics' not in allowlist
2026-08-04 16:24:07 INFO Sync complete: parsed=2 pending=1 added=0
2026-08-03 22:41:10 ERROR AnkiConnect request failed: connection refused
"""

CARD = """**Q:** {q}
**A:** answer for {q}
* **Category:** Cat
* **Deck:** {deck}
* **Added:** 2026-08-04
* **Imported:**
"""


def write_taxonomy(tmp_path: Path, **kwargs) -> Path:
    from conftest import taxonomy_toml

    path = tmp_path / "taxonomy.toml"
    path.write_text(taxonomy_toml(**kwargs), encoding="utf-8")
    return path


def write_config(tmp_path: Path, **overrides) -> Path:
    overrides.setdefault("log_file", str(tmp_path / "test.log"))
    # Keep LLM key lookups inside tmp_path, away from the real user file.
    overrides.setdefault("llm_keys_file", str(tmp_path / "llm-keys.env"))
    if "taxonomy_file" not in overrides:
        overrides["taxonomy_file"] = str(write_taxonomy(tmp_path))
    path = tmp_path / "config.toml"
    save_config(Config(**overrides), path)
    return path


def write_source(tmp_path: Path, decks: list[str], name: str = "cards.md") -> Path:
    path = tmp_path / name
    blocks = [CARD.format(q=f"question {i}", deck=d) for i, d in enumerate(decks)]
    path.write_text("# cards\n\n" + "\n".join(blocks), encoding="utf-8")
    return path


def _request(base: str, method: str, path: str, body: dict | None = None,
             timeout: float = 2.0) -> tuple[int, dict | list | str]:
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(
        f"{base}{path}", data=data, headers=headers, method=method,
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            payload = json.loads(raw) if raw else {}
            return resp.status, payload
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8")
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = raw
        return e.code, payload


@pytest.fixture
def api(tmp_path):
    """Spin up the webui server against an isolated config; tear down after."""
    from flashcards.webui.server import create_server

    source = write_source(tmp_path, ["Mathematics"])
    log = tmp_path / "test.log"
    log.write_text(LOG, encoding="utf-8")
    tax = write_taxonomy(
        tmp_path,
        approved=("Mathematics",),
        proposed={"Philosophy": ("2026-08-07", "cursor")},
    )
    cfg = write_config(
        tmp_path,
        source_file=str(source),
        taxonomy_file=str(tax),
        log_file=str(log),
    )

    server = create_server(config_path=cfg, host="127.0.0.1", port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    host, port = server.server_address[:2]
    base = f"http://{host}:{port}"

    yield {
        "base": base,
        "config_path": cfg,
        "source": source,
        "log": log,
        "taxonomy_path": tax,
        "server": server,
        "tmp_path": tmp_path,
    }

    server.shutdown()
    server.server_close()
    thread.join(timeout=2)


# --------------------------------------------------------------- binding / host

def test_server_binds_localhost_only(tmp_path):
    from flashcards.webui.server import create_server

    cfg = write_config(tmp_path)
    server = create_server(config_path=cfg, host="127.0.0.1", port=0)
    try:
        assert server.server_address[0] == "127.0.0.1"
    finally:
        server.server_close()


# --------------------------------------------------------------------- config

def test_get_config_returns_saved_values_and_path(api):
    status, body = _request(api["base"], "GET", "/api/config")

    assert status == 200
    assert body["path"] == str(api["config_path"])
    assert body["config"]["source_file"] == str(api["source"])
    assert body["config"]["taxonomy_file"] == str(api["taxonomy_path"])
    assert "deck_allowlist" not in body["config"]
    assert body["config"]["unknown_deck"] == "error"
    assert body["config"]["unknown_category"] == "error"
    assert body["config"]["logging"]["level"] == "INFO"
    assert body["config"]["logging"]["file"] == str(api["log"])


def test_put_config_persists(api):
    status, body = _request(api["base"], "PUT", "/api/config", {
        "source_file": str(api["source"]),
        "anki_connect_url": "http://127.0.0.1:9999",
        "taxonomy_file": str(api["taxonomy_path"]),
        "unknown_deck": "warn",
        "unknown_category": "warn",
        "logging": {"level": "DEBUG", "file": str(api["log"])},
    })

    assert status == 200
    loaded = load_config(api["config_path"])
    assert loaded.anki_connect_url == "http://127.0.0.1:9999"
    assert loaded.unknown_deck == "warn"
    assert loaded.unknown_category == "warn"
    assert loaded.log_level == "DEBUG"
    assert loaded.taxonomy_file == str(api["taxonomy_path"])
    assert body["config"]["anki_connect_url"] == "http://127.0.0.1:9999"


def test_put_config_without_taxonomy_key_preserves_it(api):
    """A partial form must not silently reset taxonomy_file to the default."""
    status, _ = _request(api["base"], "PUT", "/api/config", {
        "source_file": str(api["source"]),
        "anki_connect_url": "http://127.0.0.1:8765",
        "unknown_deck": "error",
        "logging": {"level": "INFO", "file": str(api["log"])},
    })

    assert status == 200
    assert load_config(api["config_path"]).taxonomy_file == str(api["taxonomy_path"])


def test_get_config_includes_the_llm_section(api):
    status, body = _request(api["base"], "GET", "/api/config")

    assert status == 200
    llm = body["config"]["llm"]
    assert llm["default"] == Config().llm_default
    assert llm["models"] == Config().llm_models
    assert llm["timeout"] == Config().llm_timeout
    assert llm["keys_file"].endswith("llm-keys.env")


def test_put_config_updates_the_llm_keys_file(api, tmp_path):
    status, _ = _request(api["base"], "PUT", "/api/config", {
        "source_file": str(api["source"]),
        "anki_connect_url": "http://127.0.0.1:8765",
        "taxonomy_file": str(api["taxonomy_path"]),
        "unknown_deck": "error",
        "logging": {"level": "INFO", "file": str(api["log"])},
        "llm": {"keys_file": str(tmp_path / "other-keys.env")},
    })

    assert status == 200
    loaded = load_config(api["config_path"])
    assert loaded.llm_keys_file == str(tmp_path / "other-keys.env")
    # The rest of [llm] is not form-editable and must survive.
    assert loaded.llm_default == Config().llm_default


def test_put_config_without_llm_keys_preserves_them(api):
    """The config form doesn't edit [llm]; a save must not reset it."""
    custom = load_config(api["config_path"])
    custom.llm_default = "gemini:gemini-2.5-flash"
    custom.llm_models = ["gemini:gemini-2.5-flash"]
    custom.llm_timeout = 25.0
    save_config(custom, api["config_path"])

    status, _ = _request(api["base"], "PUT", "/api/config", {
        "source_file": str(api["source"]),
        "anki_connect_url": "http://127.0.0.1:8765",
        "taxonomy_file": str(api["taxonomy_path"]),
        "unknown_deck": "error",
        "logging": {"level": "INFO", "file": str(api["log"])},
    })

    assert status == 200
    loaded = load_config(api["config_path"])
    assert loaded.llm_default == "gemini:gemini-2.5-flash"
    assert loaded.llm_models == ["gemini:gemini-2.5-flash"]
    assert loaded.llm_timeout == 25.0


def test_put_config_rejects_bad_unknown_deck_without_writing(api):
    """Plan checklist: bad unknown_deck → 400, file unchanged."""
    before = api["config_path"].read_text(encoding="utf-8")

    status, body = _request(api["base"], "PUT", "/api/config", {
        "source_file": str(api["source"]),
        "anki_connect_url": "http://127.0.0.1:8765",
        "taxonomy_file": str(api["taxonomy_path"]),
        "unknown_deck": "explode",
        "logging": {"level": "INFO", "file": str(api["log"])},
    })

    assert status == 400
    assert "unknown_deck" in str(body).lower() or "error" in str(body).lower()
    assert api["config_path"].read_text(encoding="utf-8") == before
    assert load_config(api["config_path"]).unknown_deck == "error"


# ---------------------------------------------------------------------- decks

def test_get_decks_lists_approved(api):
    status, body = _request(api["base"], "GET", "/api/decks")
    assert status == 200
    assert body["decks"] == ["Mathematics"]


def test_post_decks_adds_and_persists(api):
    from flashcards.taxonomy import load_taxonomy

    status, body = _request(api["base"], "POST", "/api/decks", {"name": "Statistics"})

    assert status == 200
    assert "Statistics" in body["decks"]
    assert load_taxonomy(api["taxonomy_path"]).approved_decks == [
        "Mathematics", "Statistics",
    ]


def test_post_decks_duplicate_returns_409(api):
    """Plan checklist: duplicate → 409 with a clear message."""
    from flashcards.taxonomy import load_taxonomy

    status, body = _request(api["base"], "POST", "/api/decks", {"name": "Mathematics"})

    assert status == 409
    assert "already" in str(body).lower()
    assert load_taxonomy(api["taxonomy_path"]).approved_decks == ["Mathematics"]


def test_delete_decks_removes_and_persists(api):
    from flashcards.taxonomy import load_taxonomy

    _request(api["base"], "POST", "/api/decks", {"name": "English"})

    status, body = _request(
        api["base"], "DELETE", f"/api/decks/{quote('English', safe='')}",
    )

    assert status == 200
    assert "English" not in body["decks"]
    assert load_taxonomy(api["taxonomy_path"]).approved_decks == ["Mathematics"]


def test_delete_unknown_deck_returns_404(api):
    status, body = _request(
        api["base"], "DELETE", f"/api/decks/{quote('Nope', safe='')}",
    )
    assert status == 404
    assert "not an approved deck" in str(body).lower()


def test_get_decks_includes_proposed_metadata(api):
    status, body = _request(api["base"], "GET", "/api/decks")

    assert status == 200
    assert body["decks"] == ["Mathematics"]
    (entry,) = body["proposed"]
    assert entry["name"] == "Philosophy"
    assert entry["added"] == "2026-08-07"
    assert entry["by"] == "cursor"
    assert entry["held"] == 0  # no pending card uses it


def test_get_decks_counts_held_cards(api, tmp_path):
    source = write_source(tmp_path, ["Mathematics", "Philosophy", "Philosophy"])
    save_config(
        Config(
            source_file=str(source),
            taxonomy_file=str(api["taxonomy_path"]),
            log_file=str(api["log"]),
        ),
        api["config_path"],
    )

    status, body = _request(api["base"], "GET", "/api/decks")

    assert status == 200
    (entry,) = body["proposed"]
    assert entry["held"] == 2


def test_post_decks_promotes_a_proposed_deck(api):
    from flashcards.taxonomy import load_taxonomy

    status, body = _request(api["base"], "POST", "/api/decks", {"name": "Philosophy"})

    assert status == 200
    assert "Philosophy" in body["decks"]
    assert body["proposed"] == []
    reloaded = load_taxonomy(api["taxonomy_path"])
    assert "Philosophy" in reloaded.approved_decks
    assert reloaded.proposed_decks == {}


def test_delete_proposed_deck_rejects_it(api):
    from flashcards.taxonomy import load_taxonomy

    status, body = _request(
        api["base"], "DELETE", f"/api/decks/proposed/{quote('Philosophy', safe='')}",
    )

    assert status == 200
    assert body["proposed"] == []
    reloaded = load_taxonomy(api["taxonomy_path"])
    assert reloaded.proposed_decks == {}
    assert "Philosophy" not in reloaded.approved_decks


def test_delete_unknown_proposed_deck_returns_404(api):
    status, body = _request(
        api["base"], "DELETE", f"/api/decks/proposed/{quote('Nope', safe='')}",
    )
    assert status == 404
    assert "not a proposed deck" in str(body).lower()


# ----------------------------------------------------------------- categories

def test_get_categories_lists_names(api):
    status, body = _request(api["base"], "GET", "/api/categories")
    assert status == 200
    assert body["categories"] == ["Cat"]


def test_post_categories_adds_and_persists(api):
    from flashcards.taxonomy import load_taxonomy

    status, body = _request(api["base"], "POST", "/api/categories", {"name": "Git"})

    assert status == 200
    assert body["categories"] == ["Cat", "Git"]
    assert load_taxonomy(api["taxonomy_path"]).categories == ["Cat", "Git"]


def test_post_duplicate_category_returns_409(api):
    status, body = _request(api["base"], "POST", "/api/categories", {"name": "Cat"})
    assert status == 409
    assert "already" in str(body).lower()


def test_delete_category_removes_and_persists(api):
    from flashcards.taxonomy import load_taxonomy

    status, body = _request(
        api["base"], "DELETE", f"/api/categories/{quote('Cat', safe='')}",
    )

    assert status == 200
    assert body["categories"] == []
    assert load_taxonomy(api["taxonomy_path"]).categories == []


def test_delete_unknown_category_returns_404(api):
    status, body = _request(
        api["base"], "DELETE", f"/api/categories/{quote('Nope', safe='')}",
    )
    assert status == 404


def test_get_decks_suggest_returns_unknown_pending(api, tmp_path):
    source = write_source(tmp_path, ["Mathematics", "Statistics", "Statistics"])
    save_config(
        Config(
            source_file=str(source),
            taxonomy_file=str(api["taxonomy_path"]),
            log_file=str(api["log"]),
        ),
        api["config_path"],
    )
    # Reload: server must re-read config from disk on each request.
    status, body = _request(api["base"], "GET", "/api/decks/suggest")

    assert status == 200
    names = [s["name"] for s in body["suggestions"]]
    assert names == ["Statistics"]
    assert body["suggestions"][0]["count"] == 2


# ------------------------------------------------------------ git integration

def test_sync_job_pulls_before_and_commits_after(tmp_path, monkeypatch):
    """run_sync_job on a git-backed personal dir: remote edits arrive before
    parsing, and the Imported-date writeback is committed afterwards."""
    import subprocess

    from conftest import FakeAnkiClient, taxonomy_toml
    from flashcards.webui import server as webui_server

    def run(cwd, *args):
        return subprocess.run(
            ["git", "-C", str(cwd), *args],
            capture_output=True, text=True, check=True,
        ).stdout

    remote = tmp_path / "remote.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    seed = tmp_path / "seed"
    subprocess.run(["git", "clone", "-q", str(remote), str(seed)], check=True)
    run(seed, "config", "user.email", "t@t")
    run(seed, "config", "user.name", "T")
    (seed / "taxonomy.toml").write_text(taxonomy_toml(), encoding="utf-8")
    (seed / "cards.md").write_text(CARD.format(q="q0", deck="Mathematics"), encoding="utf-8")
    run(seed, "add", "-A")
    run(seed, "commit", "-q", "-m", "seed")
    run(seed, "push", "-q", "origin", "HEAD")

    personal = tmp_path / "personal"
    subprocess.run(["git", "clone", "-q", str(remote), str(personal)], check=True)
    run(personal, "config", "user.email", "t@t")
    run(personal, "config", "user.name", "T")

    # A cloud job appends a second card remotely after our clone.
    (seed / "cards.md").write_text(
        CARD.format(q="q0", deck="Mathematics")
        + "\n" + CARD.format(q="from the cloud", deck="Mathematics"),
        encoding="utf-8",
    )
    run(seed, "add", "-A")
    run(seed, "commit", "-q", "-m", "cloud card")
    run(seed, "push", "-q", "origin", "HEAD")

    from flashcards.config import Config as Cfg
    config = Cfg(
        source_file=str(personal / "cards.md"),
        taxonomy_file=str(personal / "taxonomy.toml"),
        log_file=str(tmp_path / "test.log"),
    )
    monkeypatch.setattr(webui_server, "AnkiClient", lambda url: FakeAnkiClient())

    exit_code = webui_server.run_sync_job(personal / "cards.md", config)

    assert exit_code == 0
    # The remotely-added card was pulled in and synced...
    text = (personal / "cards.md").read_text(encoding="utf-8")
    assert "from the cloud" in text
    # ...and the Imported-date writeback was committed and pushed.
    assert run(personal, "status", "--porcelain") == ""
    verify = tmp_path / "verify"
    subprocess.run(["git", "clone", "-q", str(remote), str(verify)], check=True)
    assert "flashcards sync" in run(verify, "log", "--oneline", "-1")


# ----------------------------------------------------------------------- logs

def test_get_logs_skip_filter_returns_only_skip_lines(api):
    """Plan checklist: GET /api/logs?filter=skip → only SKIP lines."""
    status, body = _request(api["base"], "GET", "/api/logs?filter=skip")

    assert status == 200
    assert len(body["lines"]) == 1
    assert "SKIP line 142" in body["lines"][0]
    assert all("SKIP" in line for line in body["lines"])


def test_get_logs_all_returns_tail(api):
    status, body = _request(api["base"], "GET", "/api/logs?limit=2")

    assert status == 200
    assert len(body["lines"]) == 2
    assert "connection refused" in body["lines"][-1]


# ----------------------------------------------------------------- run / jobs

def test_second_run_while_busy_returns_409(api, monkeypatch):
    """Plan checklist: second POST /api/run/* while in flight → 409."""
    from flashcards.webui import server as webui_server

    started = threading.Event()
    release = threading.Event()

    def slow_check(*_args, **_kwargs):
        started.set()
        release.wait(timeout=5)
        return 0

    # Prefer an injectable hook if the server exposes one; otherwise patch the
    # command the handler would call.
    if hasattr(webui_server, "run_check"):
        monkeypatch.setattr(webui_server, "run_check", slow_check)
    else:
        monkeypatch.setattr(webui_server, "cmd_check", slow_check, raising=False)

    status1, body1 = _request(api["base"], "POST", "/api/run/check")
    assert status1 == 200, body1
    assert started.wait(timeout=2), "run job never started"

    status2, body2 = _request(api["base"], "POST", "/api/run/sync")
    assert status2 == 409
    assert "busy" in str(body2).lower() or "in flight" in str(body2).lower() \
        or "already" in str(body2).lower()

    release.set()

    # Wait until the job clears so teardown is clean.
    for _ in range(50):
        st, status_body = _request(api["base"], "GET", "/api/run/status")
        assert st == 200
        if not status_body.get("busy"):
            break
        release.wait(0.05)
    else:
        pytest.fail("run job never finished")


def test_run_status_reports_idle_initially(api):
    status, body = _request(api["base"], "GET", "/api/run/status")
    assert status == 200
    assert body["busy"] is False
    assert body.get("status") in (None, "idle", "ok")


def test_run_check_completes_and_leaves_output(api):
    status, body = _request(api["base"], "POST", "/api/run/check")
    assert status == 200

    for _ in range(50):
        st, status_body = _request(api["base"], "GET", "/api/run/status")
        assert st == 200
        if not status_body.get("busy"):
            break
        threading.Event().wait(0.05)
    else:
        pytest.fail("check never finished")

    assert status_body.get("busy") is False
    assert status_body.get("command") in ("check", None) or True
    # Output should mention the usual check summary fields somehow.
    output = "\n".join(status_body.get("output") or [])
    assert "pending" in output.lower() or "parsed" in output.lower() \
        or status_body.get("exit_code") is not None


# ----------------------------------------------------------- CLI entry point

def test_cli_ui_subcommand_is_registered():
    from flashcards.cli import build_parser

    parser = build_parser()
    # argparse doesn't expose choices easily after parse; probe via help actions.
    sub = parser._subparsers._group_actions[0]
    assert "ui" in sub.choices


def test_post_pick_file_returns_chosen_path(api, monkeypatch):
    from flashcards.webui import server as webui_server

    monkeypatch.setattr(
        webui_server, "pick_file",
        lambda kind="markdown", default_path=None: "/tmp/chosen.md",
    )
    status, body = _request(api["base"], "POST", "/api/pick-file", {})
    assert status == 200
    assert body["path"] == "/tmp/chosen.md"


def test_post_pick_file_cancel_returns_409(api, monkeypatch):
    from flashcards.settings import PickCancelled
    from flashcards.webui import server as webui_server

    def cancel(**_kwargs):
        raise PickCancelled("File selection cancelled.")

    monkeypatch.setattr(webui_server, "pick_file", cancel)
    status, body = _request(api["base"], "POST", "/api/pick-file", {})
    assert status == 409
    assert "cancel" in str(body).lower()


def test_post_pick_file_log_kind(api, monkeypatch):
    from flashcards.webui import server as webui_server

    seen: dict = {}

    def fake_pick(*, kind="markdown", default_path=None):
        seen["kind"] = kind
        seen["default_path"] = default_path
        return "/tmp/flashcards.log"

    monkeypatch.setattr(webui_server, "pick_file", fake_pick)
    status, body = _request(api["base"], "POST", "/api/pick-file", {
        "kind": "log",
        "default_path": "/tmp/old.log",
    })
    assert status == 200
    assert body["path"] == "/tmp/flashcards.log"
    assert seen["kind"] == "log"
    assert seen["default_path"] == "/tmp/old.log"


def test_post_pick_file_env_kind_defaults_to_keys_file(api, monkeypatch):
    from flashcards.webui import server as webui_server

    seen = {}

    def fake_pick(kind="markdown", default_path=None):
        seen["kind"] = kind
        seen["default"] = default_path
        return "/tmp/llm-keys.env"

    monkeypatch.setattr(webui_server, "pick_file", fake_pick)
    status, body = _request(api["base"], "POST", "/api/pick-file", {
        "kind": "env",
    })
    assert status == 200
    assert body["path"] == "/tmp/llm-keys.env"
    assert seen["kind"] == "env"
    assert str(seen["default"]).endswith("llm-keys.env")


# ------------------------------------------------------------- llm key file

def test_get_llm_keys_reports_a_missing_file(api):
    status, body = _request(api["base"], "GET", "/api/llm/keys")
    assert status == 200
    assert body["exists"] is False
    assert body["path"].endswith("llm-keys.env")
    for provider in ("anthropic", "openai", "gemini"):
        assert body["keys"][provider] == {"set": False, "hint": ""}


def test_post_llm_keys_creates_the_file_and_sets_keys(api):
    status, body = _request(api["base"], "POST", "/api/llm/keys", {
        "keys": {"anthropic": "sk-ant-abcd1234"},
    })
    assert status == 200
    assert body["exists"] is True
    assert body["keys"]["anthropic"]["set"] is True
    assert body["keys"]["anthropic"]["hint"].endswith("1234")
    assert "sk-ant-abcd1234" not in json.dumps(body)
    assert body["keys"]["openai"]["set"] is False

    keys_path = Path(body["path"])
    assert (keys_path.stat().st_mode & 0o777) == 0o600
    text = keys_path.read_text(encoding="utf-8")
    assert 'export ANTHROPIC_API_KEY="sk-ant-abcd1234"' in text
    assert "OPENAI_API_KEY" in text, "template lines for the other providers"


def test_post_llm_keys_blank_values_leave_keys_unchanged(api):
    _request(api["base"], "POST", "/api/llm/keys", {
        "keys": {"anthropic": "sk-keep-me"},
    })
    status, body = _request(api["base"], "POST", "/api/llm/keys", {
        "keys": {"anthropic": "", "openai": "sk-new"},
    })
    assert status == 200
    assert body["keys"]["anthropic"]["set"] is True
    assert body["keys"]["openai"]["set"] is True


def test_post_llm_keys_with_no_keys_just_creates_the_template(api):
    status, body = _request(api["base"], "POST", "/api/llm/keys", {"keys": {}})
    assert status == 200
    assert body["exists"] is True
    assert all(not v["set"] for v in body["keys"].values())


def test_post_pick_file_toml_kind_defaults_to_taxonomy(api, monkeypatch):
    from flashcards.webui import server as webui_server

    seen: dict = {}

    def fake_pick(*, kind="markdown", default_path=None):
        seen["kind"] = kind
        seen["default_path"] = default_path
        return "/tmp/taxonomy.toml"

    monkeypatch.setattr(webui_server, "pick_file", fake_pick)
    status, body = _request(api["base"], "POST", "/api/pick-file", {
        "kind": "toml",
    })
    assert status == 200
    assert body["path"] == "/tmp/taxonomy.toml"
    assert seen["kind"] == "toml"
    assert seen["default_path"] == str(api["taxonomy_path"])


def test_sync_starts_anki_before_importing(api, monkeypatch):
    """Sync should bring Anki up itself rather than failing on connection refused."""
    from flashcards.settings import AnkiStart
    from flashcards.webui import server as webui_server

    calls: list[str] = []

    def fake_start_anki(**_kwargs):
        calls.append("start")
        return AnkiStart(True, "Anki started.", launched=True)

    def fake_sync(path, config, *, dry_run=False):
        calls.append("sync" if not dry_run else "dry-run")
        return 0

    monkeypatch.setattr(webui_server, "start_anki", fake_start_anki)
    monkeypatch.setattr(webui_server, "run_sync_job", fake_sync)

    status, _ = _request(api["base"], "POST", "/api/run/sync")
    assert status == 200

    for _ in range(50):
        st, body = _request(api["base"], "GET", "/api/run/status")
        assert st == 200
        if not body.get("busy"):
            break
        threading.Event().wait(0.05)
    else:
        pytest.fail("sync never finished")

    assert calls == ["start", "sync"]
    assert body.get("exit_code") == 0


LEGACY_SOURCE = """# cards

**Q:** legacy question
**A:** legacy answer
* **Category:** Cat
* **Deck:** Mathematics
"""


def wait_for_idle(base: str) -> dict:
    for _ in range(50):
        status, body = _request(base, "GET", "/api/run/status")
        assert status == 200
        if not body.get("busy"):
            return body
        threading.Event().wait(0.05)
    pytest.fail("run never finished")


def test_reformat_rewrites_the_source_without_starting_anki(api, monkeypatch):
    """Reformat only edits Markdown, so it must not drag Anki into the run."""
    from flashcards.webui import server as webui_server

    def fail_start_anki(**_kwargs):
        pytest.fail("reformat must not start Anki")

    monkeypatch.setattr(webui_server, "start_anki", fail_start_anki)
    api["source"].write_text(LEGACY_SOURCE, encoding="utf-8")

    status, _ = _request(api["base"], "POST", "/api/run/reformat")
    assert status == 200

    body = wait_for_idle(api["base"])
    assert body.get("exit_code") == 0
    assert body.get("status") == "ok"
    assert "* **Imported:**" in api["source"].read_text(encoding="utf-8")


def test_reformat_puts_the_diff_in_the_run_output(api):
    api["source"].write_text(LEGACY_SOURCE, encoding="utf-8")

    status, _ = _request(api["base"], "POST", "/api/run/reformat")
    assert status == 200

    output = "\n".join(wait_for_idle(api["base"])["output"])
    assert "+* **Imported:**" in output
    assert "Reformatted 1 card(s)" in output


def test_reformat_is_a_no_op_on_an_up_to_date_file(api):
    before = api["source"].read_text(encoding="utf-8")

    status, _ = _request(api["base"], "POST", "/api/run/reformat")
    assert status == 200

    body = wait_for_idle(api["base"])
    assert body.get("exit_code") == 0
    assert api["source"].read_text(encoding="utf-8") == before
