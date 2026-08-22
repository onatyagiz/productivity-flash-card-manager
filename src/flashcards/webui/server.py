"""Localhost JSON API + static file server for the Flashcards control panel.

Binds 127.0.0.1 only. Translates HTTP to `settings` / command-layer calls; no
card logic lives here. One run job at a time.
"""

from __future__ import annotations

import json
import logging
import threading
import webbrowser
from dataclasses import dataclass, field
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

from flashcards.anki import AnkiClient, AnkiConnectError
from flashcards.card_format import DEFAULT_FORMAT, CardFormatError, load_format
from flashcards.cli import cmd_check
from flashcards.config import (
    Config,
    ConfigError,
    load_config,
    resolve_source,
    save_config,
)
from flashcards.reformat import ReformatResult, run_reformat
from flashcards.settings import (
    DEFAULT_LOG_LIMIT,
    PickCancelled,
    SettingsError,
    add_category,
    add_deck,
    list_decks,
    reject_deck,
    remove_category,
    pick_file,
    read_log_lines,
    remove_deck,
    start_anki,
    suggest_unknown_decks,
)
from flashcards.deck_migration import (
    MigrationError,
    MigrationPlan,
    build_query,
    plan_migration,
    run_migration,
)
from flashcards.parser import parse_file
from flashcards.personal_repo import (
    PersonalRepoError,
    commit_and_push_if_repo,
    pull_if_repo,
)
from flashcards.llm import (
    KEY_ENV,
    LLMClient,
    LLMError,
    key_env,
    key_status,
    write_key_file,
)
from flashcards.review import (
    ReviewError,
    FLAG_LABELS,
    accept_prereqs,
    accept_split,
    classify_flag,
    clear_flag,
    fetch_flagged,
    propose_cards,
    propose_rewrite,
    rewrite_card,
)
from flashcards.sync import run_sync
from flashcards.taxonomy import load_taxonomy

STATIC_DIR = Path(__file__).resolve().parent / "static"

# Module-level so tests can monkeypatch without touching the handler class.
def _personal_dir(config: Config) -> Path:
    return Path(config.taxonomy_file).expanduser().parent


def _held_counts(config: Config, taxonomy) -> dict[str, int]:
    """Pending cards per proposed deck, or empty when the source is unreadable."""
    from flashcards.parser import parse_file
    from flashcards.validator import partition_pending

    try:
        source = resolve_source(None, config)
        cards, parse_issues, _ = parse_file(source)
    except (ConfigError, SettingsError, OSError):
        return {}
    _, held, _ = partition_pending(cards, parse_issues, config, taxonomy)
    counts: dict[str, int] = {}
    for card in held:
        counts[card.deck] = counts.get(card.deck, 0) + 1
    return counts


def _decks_payload(config: Config, taxonomy) -> dict[str, Any]:
    held = _held_counts(config, taxonomy)
    return {
        "decks": list_decks(taxonomy),
        "proposed": [
            {"name": name, "added": entry.added, "by": entry.by,
             "held": held.get(name, 0)}
            for name, entry in taxonomy.proposed_decks.items()
        ],
    }


def _plan_payload(plan: MigrationPlan) -> dict[str, Any]:
    return {
        "from": plan.from_deck,
        "to": plan.to_deck,
        "moves": len(plan.moves),
        "queue_counts": plan.queue_counts,
        "rewrites": len(plan.md_rewrites),
        "pending": plan.pending_rewrites,
        "md_only": len(plan.md_only),
        "anki_only": len(plan.anki_only),
        "excluded_filtered": len(plan.excluded_filtered),
    }


def _build_migration_plan(config: Config, from_deck: str, to_deck: str,
                          category: str | None = None):
    """(plan, client, source path, source lines) for the migrate endpoints."""
    taxonomy = load_taxonomy(config.taxonomy_file)
    source = resolve_source(None, config)
    cards, _, lines = parse_file(source)
    client = AnkiClient(config.anki_connect_url)
    infos = client.cards_info(client.find_cards(build_query(from_deck, category)))
    plan = plan_migration(cards, infos, from_deck, to_deck, taxonomy,
                          category=category)
    return plan, client, source, lines


def run_check(path: Path, config: Config) -> int:
    return cmd_check(path, config, load_taxonomy(config.taxonomy_file))


def run_sync_job(path: Path, config: Config, *, dry_run: bool = False) -> int:
    pull_if_repo(_personal_dir(config))
    taxonomy = load_taxonomy(config.taxonomy_file)
    client = AnkiClient(config.anki_connect_url)
    result = run_sync(path, config, client, taxonomy, dry_run=dry_run)
    if not dry_run:
        commit_and_push_if_repo(
            _personal_dir(config), f"flashcards sync: {result.summary()}")
    return 1 if (result.failed or result.skipped_invalid) else 0


def run_reformat_job(path: Path, format_name: str = DEFAULT_FORMAT) -> ReformatResult:
    return run_reformat(path, load_format(format_name))


RUN_COMMANDS = frozenset({"check", "sync", "dry-run", "start-anki", "reformat"})


@dataclass
class RunState:
    lock: threading.Lock = field(default_factory=threading.Lock)
    busy: bool = False
    command: str | None = None
    output: list[str] = field(default_factory=list)
    exit_code: int | None = None
    status: str = "idle"  # idle | running | ok | synced_with_skips | failed


@dataclass
class AppContext:
    config_path: Path
    run: RunState = field(default_factory=RunState)

    def load(self) -> Config:
        return load_config(self.config_path)


def config_to_dict(config: Config) -> dict[str, Any]:
    return {
        "source_file": config.source_file,
        "anki_connect_url": config.anki_connect_url,
        "taxonomy_file": config.taxonomy_file,
        "unknown_deck": config.unknown_deck,
        "unknown_category": config.unknown_category,
        "logging": {
            "level": config.log_level,
            "file": config.log_file,
        },
        "llm": {
            "default": config.llm_default,
            "models": list(config.llm_models),
            "timeout": config.llm_timeout,
            "keys_file": config.llm_keys_file,
        },
    }


def config_from_body(body: dict[str, Any], current: Config | None = None) -> Config:
    """Build a Config from a request body. Keys absent from the body fall back
    to the `current` on-disk config, so a partial form cannot silently reset
    fields like taxonomy_file to their built-in defaults."""
    defaults = current if current is not None else Config()
    logging_section = body.get("logging") or {}
    return Config(
        source_file=str(body.get("source_file", "")),
        anki_connect_url=str(
            body.get("anki_connect_url", defaults.anki_connect_url)
        ),
        taxonomy_file=str(body.get("taxonomy_file", defaults.taxonomy_file)),
        unknown_deck=str(body.get("unknown_deck", "error")),
        unknown_category=str(body.get("unknown_category", defaults.unknown_category)),
        log_level=str(logging_section.get("level", "INFO")),
        log_file=str(logging_section.get("file", defaults.log_file)),
        # Only keys_file is form-editable in [llm]; the rest carries through.
        llm_default=defaults.llm_default,
        llm_models=list(defaults.llm_models),
        llm_timeout=defaults.llm_timeout,
        llm_keys_file=str(
            (body.get("llm") or {}).get("keys_file", defaults.llm_keys_file)
        ),
    )


class _ListLogHandler(logging.Handler):
    """Capture log records into a shared list for the run-status pane."""

    def __init__(self, sink: list[str]):
        super().__init__()
        self.sink = sink
        self.setFormatter(logging.Formatter("%(levelname)s %(message)s"))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.sink.append(self.format(record))
        except Exception:
            self.handleError(record)


def _classify_status(command: str, exit_code: int, *, hard_failure: bool = False) -> str:
    if hard_failure:
        return "failed"
    if exit_code == 0:
        return "ok"
    # Sync exit 1 means the job ran but some cards were skipped/failed — not
    # a transport error. Connection / config problems set hard_failure.
    if command in ("sync", "dry-run") and exit_code == 1:
        return "synced_with_skips"
    return "failed"


def create_server(
    config_path: str | Path,
    host: str = "127.0.0.1",
    port: int = 0,
) -> ThreadingHTTPServer:
    """Build a ThreadingHTTPServer bound to `host`:`port` (0 = ephemeral)."""
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError(
            f"Refusing to bind to {host!r}; the UI must stay on localhost."
        )

    ctx = AppContext(config_path=Path(config_path).expanduser())

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args) -> None:
            # Keep test / CLI output quiet unless debugging.
            logging.getLogger("flashcards.webui").debug(
                "%s - " + fmt, self.address_string(), *args,
            )

        def _send(self, code: int, payload: Any, *, content_type: str = "application/json") -> None:
            if content_type == "application/json":
                raw = json.dumps(payload).encode("utf-8")
            elif isinstance(payload, bytes):
                raw = payload
            else:
                raw = str(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _json_error(self, code: int, message: str) -> None:
            self._send(code, {"error": message})

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length <= 0:
                return {}
            raw = self.rfile.read(length)
            if not raw:
                return {}
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("JSON body must be an object")
            return data

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            if path.startswith("/api/"):
                self._dispatch_api("GET", path, qs, None)
                return
            self._serve_static(path)

        def do_PUT(self) -> None:
            parsed = urlparse(self.path)
            try:
                body = self._read_json()
            except (json.JSONDecodeError, ValueError) as e:
                self._json_error(400, str(e))
                return
            self._dispatch_api("PUT", parsed.path, {}, body)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            try:
                body = self._read_json()
            except (json.JSONDecodeError, ValueError) as e:
                self._json_error(400, str(e))
                return
            self._dispatch_api("POST", parsed.path, {}, body)

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            self._dispatch_api("DELETE", parsed.path, {}, None)

        def _dispatch_api(
            self,
            method: str,
            path: str,
            qs: dict[str, list[str]],
            body: dict[str, Any] | None,
        ) -> None:
            try:
                if method == "GET" and path == "/api/config":
                    config = ctx.load()
                    self._send(200, {
                        "path": str(ctx.config_path),
                        "config": config_to_dict(config),
                    })
                    return

                if method == "PUT" and path == "/api/config":
                    assert body is not None
                    try:
                        config = config_from_body(body, ctx.load())
                        save_config(config, ctx.config_path)
                    except ConfigError as e:
                        self._json_error(400, str(e))
                        return
                    self._send(200, {
                        "path": str(ctx.config_path),
                        "config": config_to_dict(config),
                    })
                    return

                if method == "POST" and path == "/api/pick-file":
                    config = ctx.load()
                    kind = "markdown"
                    default = None
                    if body:
                        kind = str(body.get("kind") or "markdown")
                        if body.get("default_path"):
                            default = str(body["default_path"])
                    if default is None:
                        if kind == "log":
                            default = config.log_file or None
                        elif kind == "toml":
                            default = config.taxonomy_file or None
                        elif kind == "env":
                            default = config.llm_keys_file or None
                        elif config.source_file:
                            default = config.source_file
                    try:
                        chosen = pick_file(kind=kind, default_path=default)
                    except PickCancelled as e:
                        self._json_error(409, str(e))
                        return
                    except SettingsError as e:
                        self._json_error(400, str(e))
                        return
                    self._send(200, {"path": chosen})
                    return

                if method == "GET" and path == "/api/decks":
                    config = ctx.load()
                    taxonomy = load_taxonomy(config.taxonomy_file)
                    self._send(200, _decks_payload(config, taxonomy))
                    return

                if method == "POST" and path == "/api/decks":
                    assert body is not None
                    name = str(body.get("name", ""))
                    config = ctx.load()
                    try:
                        updated = add_deck(
                            name,
                            load_taxonomy(config.taxonomy_file),
                            config.taxonomy_file,
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"taxonomy: approve deck {name.strip()!r}")
                    except SettingsError as e:
                        msg = str(e)
                        code = 409 if "already" in msg.lower() else 400
                        self._json_error(code, msg)
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, _decks_payload(config, updated))
                    return

                if method == "DELETE" and path.startswith("/api/decks/proposed/"):
                    name = unquote(path[len("/api/decks/proposed/"):])
                    config = ctx.load()
                    try:
                        updated = reject_deck(
                            name,
                            load_taxonomy(config.taxonomy_file),
                            config.taxonomy_file,
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"taxonomy: reject deck {name.strip()!r}")
                    except SettingsError as e:
                        msg = str(e)
                        code = 404 if "not a proposed deck" in msg.lower() else 400
                        self._json_error(code, msg)
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, _decks_payload(config, updated))
                    return

                if method == "DELETE" and path.startswith("/api/decks/"):
                    name = unquote(path[len("/api/decks/"):])
                    if not name or name == "suggest":
                        self._json_error(404, "Not found")
                        return
                    config = ctx.load()
                    try:
                        updated = remove_deck(
                            name,
                            load_taxonomy(config.taxonomy_file),
                            config.taxonomy_file,
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"taxonomy: remove deck {name.strip()!r}")
                    except SettingsError as e:
                        msg = str(e)
                        code = 404 if "not an approved deck" in msg.lower() else 400
                        self._json_error(code, msg)
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, _decks_payload(config, updated))
                    return

                if method == "GET" and path == "/api/categories":
                    config = ctx.load()
                    taxonomy = load_taxonomy(config.taxonomy_file)
                    self._send(200, {"categories": list(taxonomy.categories)})
                    return

                if method == "POST" and path == "/api/categories":
                    assert body is not None
                    name = str(body.get("name", ""))
                    config = ctx.load()
                    try:
                        updated = add_category(
                            name,
                            load_taxonomy(config.taxonomy_file),
                            config.taxonomy_file,
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"taxonomy: add category {name.strip()!r}")
                    except SettingsError as e:
                        msg = str(e)
                        code = 409 if "already" in msg.lower() else 400
                        self._json_error(code, msg)
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, {"categories": list(updated.categories)})
                    return

                if method == "DELETE" and path.startswith("/api/categories/"):
                    name = unquote(path[len("/api/categories/"):])
                    config = ctx.load()
                    try:
                        updated = remove_category(
                            name,
                            load_taxonomy(config.taxonomy_file),
                            config.taxonomy_file,
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"taxonomy: remove category {name.strip()!r}")
                    except SettingsError as e:
                        msg = str(e)
                        code = 404 if "not a category" in msg.lower() else 400
                        self._json_error(code, msg)
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, {"categories": list(updated.categories)})
                    return

                if method == "GET" and path == "/api/decks/suggest":
                    config = ctx.load()
                    try:
                        source = resolve_source(None, config)
                        suggestions = suggest_unknown_decks(
                            source, load_taxonomy(config.taxonomy_file))
                    except (ConfigError, SettingsError) as e:
                        self._json_error(400, str(e))
                        return
                    self._send(200, {
                        "suggestions": [
                            {
                                "name": s.name,
                                "count": s.count,
                                "near_match": s.near_match,
                            }
                            for s in suggestions
                        ],
                    })
                    return

                if method == "GET" and path == "/api/migrate/decks":
                    config = ctx.load()
                    taxonomy = load_taxonomy(config.taxonomy_file)
                    try:
                        from_decks = AnkiClient(config.anki_connect_url).deck_names()
                    except AnkiConnectError as e:
                        self._json_error(502, f"{e} Use Start Anki, then retry.")
                        return
                    self._send(200, {
                        "from": from_decks,
                        "to": list(taxonomy.approved_decks),
                    })
                    return

                if method == "POST" and path in ("/api/migrate/plan",
                                                 "/api/migrate/apply"):
                    assert body is not None
                    from_deck = str(body.get("from") or "")
                    to_deck = str(body.get("to") or "")
                    category = str(body["category"]) if body.get("category") else None
                    if not from_deck or not to_deck:
                        self._json_error(400, "Both 'from' and 'to' decks are required.")
                        return
                    config = ctx.load()
                    apply = path.endswith("/apply")
                    if apply:
                        with ctx.run.lock:
                            if ctx.run.busy:
                                self._json_error(
                                    409, "A run job is busy — retry when it finishes.")
                                return
                    try:
                        if apply:
                            pull_if_repo(_personal_dir(config))
                        plan, client, source, lines = _build_migration_plan(
                            config, from_deck, to_deck, category)
                        if not apply:
                            self._send(200, _plan_payload(plan))
                            return
                        result = run_migration(plan, client, source, lines)
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"flashcards migrate: {plan.from_deck} -> "
                            f"{plan.to_deck} ({result.summary()})")
                    except (MigrationError, ConfigError, SettingsError) as e:
                        self._json_error(400, str(e))
                        return
                    except AnkiConnectError as e:
                        self._json_error(502, str(e))
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    taxonomy = load_taxonomy(config.taxonomy_file)
                    self._send(200, {
                        "moved": result.moved,
                        "rewritten": result.rewritten,
                        "plan": _plan_payload(plan),
                        "decks": _decks_payload(config, taxonomy),
                    })
                    return

                if method == "GET" and path == "/api/review/flags":
                    config = ctx.load()
                    try:
                        source = resolve_source(None, config)
                        cards, _, _ = parse_file(source)
                        client = AnkiClient(config.anki_connect_url)
                        rows = fetch_flagged(client, cards)
                    except (ConfigError, SettingsError) as e:
                        self._json_error(400, str(e))
                        return
                    except AnkiConnectError as e:
                        self._json_error(
                            502, f"{e} Use Start Anki, then retry.")
                        return
                    self._send(200, {
                        "count": len(rows),
                        "cards": [r.to_dict() for r in rows],
                    })
                    return

                if method == "POST" and path == "/api/review/rewrite":
                    assert body is not None
                    try:
                        card_id = int(body.get("card_id"))
                    except (TypeError, ValueError):
                        self._json_error(400, "card_id is required.")
                        return
                    old_front = str(body.get("old_front") or "")
                    question = str(body.get("question") or "")
                    answer = str(body.get("answer") or "")
                    if not old_front:
                        self._json_error(400, "old_front is required.")
                        return
                    config = ctx.load()
                    with ctx.run.lock:
                        if ctx.run.busy:
                            self._json_error(
                                409, "A run job is busy — retry when it finishes.")
                            return
                    try:
                        pull_if_repo(_personal_dir(config))
                        source = resolve_source(None, config)
                        cards, _, lines = parse_file(source)
                        client = AnkiClient(config.anki_connect_url)
                        result, _ = rewrite_card(
                            cards, lines, client, source,
                            card_id=card_id, old_front=old_front,
                            question=question, answer=answer,
                        )
                        if result.in_markdown:
                            commit_and_push_if_repo(
                                _personal_dir(config),
                                f"flashcards review: rewrite {result.question!r}",
                            )
                    except (ReviewError, ValueError, ConfigError, SettingsError) as e:
                        self._json_error(400, str(e))
                        return
                    except AnkiConnectError as e:
                        self._json_error(502, str(e))
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, {
                        "note_id": result.note_id,
                        "in_markdown": result.in_markdown,
                        "question": result.question,
                    })
                    return

                if method == "POST" and path == "/api/review/clear-flag":
                    assert body is not None
                    try:
                        card_id = int(body.get("card_id"))
                    except (TypeError, ValueError):
                        self._json_error(400, "card_id is required.")
                        return
                    config = ctx.load()
                    with ctx.run.lock:
                        if ctx.run.busy:
                            self._json_error(
                                409, "A run job is busy — retry when it finishes.")
                            return
                    try:
                        client = AnkiClient(config.anki_connect_url)
                        clear_flag(client, card_id)
                    except AnkiConnectError as e:
                        self._json_error(502, str(e))
                        return
                    self._send(200, {"cleared": True, "card_id": card_id})
                    return

                if method == "POST" and path == "/api/review/propose":
                    assert body is not None
                    kind = str(body.get("kind") or "rewrite")
                    question = str(body.get("question") or "")
                    answer = str(body.get("answer") or "")
                    guidance = str(body.get("guidance") or "")
                    if kind not in ("rewrite", "prereq", "split"):
                        self._json_error(
                            400,
                            f"kind must be 'rewrite', 'prereq', or 'split'; "
                            f"got {kind!r}.")
                        return
                    if not question.strip():
                        self._json_error(400, "question is required")
                        return
                    config = ctx.load()
                    spec = str(body.get("model") or config.llm_default)
                    try:
                        llm = LLMClient(spec, timeout=config.llm_timeout,
                                        env=key_env(config.llm_keys_file))
                    except LLMError as e:
                        self._json_error(400, str(e))
                        return
                    try:
                        # Read-only: nothing is written until accept/save.
                        if kind == "rewrite":
                            proposal = propose_rewrite(
                                llm, question=question, answer=answer,
                                guidance=guidance,
                            )
                        else:
                            proposal = {"cards": propose_cards(
                                llm, kind=kind, question=question,
                                answer=answer, guidance=guidance,
                            )}
                    except (LLMError, ReviewError) as e:
                        self._json_error(502, str(e))
                        return
                    self._send(200, {**proposal, "model": spec,
                                     "kind": kind})
                    return

                if method == "POST" and path == "/api/review/accept-prereqs":
                    assert body is not None
                    try:
                        card_id = int(body.get("card_id"))
                    except (TypeError, ValueError):
                        self._json_error(400, "card_id is required.")
                        return
                    drafts = body.get("cards") or []
                    config = ctx.load()
                    with ctx.run.lock:
                        if ctx.run.busy:
                            self._json_error(
                                409, "A run job is busy — retry when it finishes.")
                            return
                    try:
                        pull_if_repo(_personal_dir(config))
                        source = resolve_source(None, config)
                        _, _, lines = parse_file(source)
                        client = AnkiClient(config.anki_connect_url)
                        count, _ = accept_prereqs(
                            lines, client, source,
                            card_id=card_id, cards=drafts,
                            added=date.today().isoformat(),
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"flashcards review: {count} prereq card(s)",
                        )
                    except (ReviewError, ValueError, ConfigError,
                            SettingsError) as e:
                        self._json_error(400, str(e))
                        return
                    except AnkiConnectError as e:
                        self._json_error(502, str(e))
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, {"added": count, "cleared": True,
                                     "card_id": card_id})
                    return

                if method == "POST" and path == "/api/review/accept-split":
                    assert body is not None
                    try:
                        card_id = int(body.get("card_id"))
                    except (TypeError, ValueError):
                        self._json_error(400, "card_id is required.")
                        return
                    old_front = str(body.get("old_front") or "")
                    drafts = body.get("cards") or []
                    if not old_front:
                        self._json_error(400, "old_front is required.")
                        return
                    config = ctx.load()
                    with ctx.run.lock:
                        if ctx.run.busy:
                            self._json_error(
                                409, "A run job is busy — retry when it finishes.")
                            return
                    try:
                        pull_if_repo(_personal_dir(config))
                        source = resolve_source(None, config)
                        cards, _, lines = parse_file(source)
                        client = AnkiClient(config.anki_connect_url)
                        result, _ = accept_split(
                            cards, lines, client, source,
                            card_id=card_id, old_front=old_front,
                            cards=drafts, added=date.today().isoformat(),
                        )
                        commit_and_push_if_repo(
                            _personal_dir(config),
                            f"flashcards review: split {old_front!r} "
                            f"into {result.count} card(s)",
                        )
                    except (ReviewError, ValueError, ConfigError,
                            SettingsError) as e:
                        self._json_error(400, str(e))
                        return
                    except AnkiConnectError as e:
                        self._json_error(502, str(e))
                        return
                    except PersonalRepoError as e:
                        self._json_error(409, str(e))
                        return
                    self._send(200, {
                        "added": result.count,
                        "note_id": result.note_id,
                        "in_markdown": result.in_markdown,
                    })
                    return

                if method == "GET" and path == "/api/llm/keys":
                    config = ctx.load()
                    keys_path = Path(config.llm_keys_file).expanduser()
                    self._send(200, {
                        "path": str(keys_path),
                        "exists": keys_path.is_file(),
                        "keys": key_status(keys_path),
                    })
                    return

                if method == "POST" and path == "/api/llm/keys":
                    assert body is not None
                    config = ctx.load()
                    provided = body.get("keys") or {}
                    updates = {}
                    for provider, env_name in KEY_ENV.items():
                        value = str(provided.get(provider) or "").strip()
                        if value:
                            updates[env_name] = value
                    try:
                        keys_path = write_key_file(
                            config.llm_keys_file, updates)
                    except (LLMError, OSError) as e:
                        self._json_error(400, str(e))
                        return
                    self._send(200, {
                        "path": str(keys_path),
                        "exists": keys_path.is_file(),
                        "keys": key_status(keys_path),
                    })
                    return

                if method == "POST" and path == "/api/llm/ping":
                    assert body is not None
                    config = ctx.load()
                    spec = str(body.get("model") or config.llm_default)
                    try:
                        llm = LLMClient(spec, timeout=config.llm_timeout,
                                        env=key_env(config.llm_keys_file))
                    except LLMError as e:
                        self._json_error(400, str(e))
                        return
                    try:
                        reply = llm.complete_json(
                            "You are a connectivity check. Reply with "
                            'exactly the JSON object {"ok": true} and '
                            "nothing else.",
                            "ping",
                        )
                    except LLMError as e:
                        self._json_error(502, str(e))
                        return
                    self._send(200, {"model": spec, "reply": reply})
                    return

                if method == "POST" and path == "/api/review/classify":
                    assert body is not None
                    try:
                        card_id = int(body.get("card_id"))
                        flag = int(body.get("flag"))
                    except (TypeError, ValueError):
                        self._json_error(400, "card_id and flag are required.")
                        return
                    config = ctx.load()
                    with ctx.run.lock:
                        if ctx.run.busy:
                            self._json_error(
                                409, "A run job is busy — retry when it finishes.")
                            return
                    try:
                        client = AnkiClient(config.anki_connect_url)
                        classify_flag(client, card_id, flag)
                    except ReviewError as e:
                        self._json_error(400, str(e))
                        return
                    except AnkiConnectError as e:
                        self._json_error(502, str(e))
                        return
                    self._send(200, {
                        "card_id": card_id,
                        "flag": flag,
                        "flag_label": FLAG_LABELS[flag],
                    })
                    return

                if method == "GET" and path == "/api/logs":
                    config = ctx.load()
                    filt = (qs.get("filter") or [""])[0].lower()
                    limit_raw = (qs.get("limit") or [str(DEFAULT_LOG_LIMIT)])[0]
                    try:
                        limit = int(limit_raw)
                    except ValueError:
                        self._json_error(400, f"Invalid limit: {limit_raw!r}")
                        return
                    result = read_log_lines(
                        config.log_file,
                        limit=limit,
                        skip_only=filt == "skip",
                        error_only=filt == "error",
                    )
                    self._send(200, {
                        "path": config.log_file,
                        "lines": result.lines,
                        "message": result.message,
                    })
                    return

                if method == "GET" and path == "/api/run/status":
                    with ctx.run.lock:
                        self._send(200, {
                            "busy": ctx.run.busy,
                            "command": ctx.run.command,
                            "output": list(ctx.run.output),
                            "exit_code": ctx.run.exit_code,
                            "status": ctx.run.status,
                        })
                    return

                if method == "POST" and path.startswith("/api/run/"):
                    command = path[len("/api/run/"):]
                    if command not in RUN_COMMANDS:
                        self._json_error(404, f"Unknown run command: {command!r}")
                        return
                    started = self._start_run(command)
                    if not started:
                        self._json_error(409, "A run job is already busy / in flight.")
                        return
                    self._send(200, {"started": True, "command": command})
                    return

                self._json_error(404, f"Unknown API path: {path}")
            except Exception as e:
                logging.getLogger("flashcards.webui").exception("API error")
                self._json_error(500, str(e))

        def _start_run(self, command: str) -> bool:
            with ctx.run.lock:
                if ctx.run.busy:
                    return False
                ctx.run.busy = True
                ctx.run.command = command
                ctx.run.output = []
                ctx.run.exit_code = None
                ctx.run.status = "running"

            thread = threading.Thread(
                target=self._execute_run,
                args=(command,),
                daemon=True,
            )
            thread.start()
            return True

        def _execute_run(self, command: str) -> None:
            from flashcards.logging_setup import setup_logging

            handler = _ListLogHandler(ctx.run.output)
            root = logging.getLogger()
            fc_logger = logging.getLogger("flashcards")
            root.addHandler(handler)
            fc_logger.addHandler(handler)
            exit_code = 1
            hard_failure = False
            try:
                config = ctx.load()
                setup_logging(level=config.log_level, log_file=config.log_file)
                # Re-attach after setup_logging cleared flashcards handlers.
                fc_logger.addHandler(handler)
                if command == "start-anki":
                    result = start_anki(url=config.anki_connect_url)
                    ctx.run.output.append(result.message)
                    exit_code = 0 if result.ok else 1
                    hard_failure = not result.ok
                else:
                    path = resolve_source(None, config)
                    if command == "check":
                        exit_code = run_check(path, config)
                    elif command == "reformat":
                        # Markdown-only: no Anki involved.
                        result = run_reformat_job(path)
                        if result.diff:
                            # Straight to the run output, not the logger: the
                            # diff belongs in the status pane, not the log file.
                            ctx.run.output.extend(result.diff.splitlines())
                        exit_code = 0
                    elif command in ("sync", "dry-run"):
                        # Sync owns starting Anki: if AnkiConnect is down,
                        # launch it and wait rather than failing immediately.
                        anki = start_anki(url=config.anki_connect_url)
                        ctx.run.output.append(anki.message)
                        if not anki.ok:
                            exit_code = 1
                            hard_failure = True
                        else:
                            exit_code = run_sync_job(
                                path, config, dry_run=(command == "dry-run"),
                            )
                    else:
                        ctx.run.output.append(f"Unknown command: {command}")
                        exit_code = 2
                        hard_failure = True
            except AnkiConnectError as e:
                ctx.run.output.append(str(e))
                exit_code = 1
                hard_failure = True
            except (ConfigError, SettingsError, CardFormatError) as e:
                ctx.run.output.append(str(e))
                exit_code = 2
                hard_failure = True
            except Exception as e:
                ctx.run.output.append(f"Unexpected error: {e}")
                exit_code = 1
                hard_failure = True
            finally:
                root.removeHandler(handler)
                fc_logger.removeHandler(handler)
                with ctx.run.lock:
                    ctx.run.exit_code = exit_code
                    ctx.run.status = _classify_status(
                        command, exit_code, hard_failure=hard_failure,
                    )
                    ctx.run.busy = False
        def _serve_static(self, path: str) -> None:
            rel = "index.html" if path in ("", "/") else path.lstrip("/")
            # No path traversal.
            target = (STATIC_DIR / rel).resolve()
            if not str(target).startswith(str(STATIC_DIR.resolve())):
                self._json_error(403, "Forbidden")
                return
            if not target.is_file():
                self.send_error(404, "Not found")
                return
            data = target.read_bytes()
            ctype = _content_type(target.suffix)
            self._send(200, data, content_type=ctype)

    server = ThreadingHTTPServer((host, port), Handler)
    server.ctx = ctx  # type: ignore[attr-defined]
    return server


def _content_type(suffix: str) -> str:
    return {
        ".html": "text/html; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".js": "application/javascript; charset=utf-8",
        ".svg": "image/svg+xml",
        ".json": "application/json",
        ".ico": "image/x-icon",
    }.get(suffix.lower(), "application/octet-stream")


def serve(
    config_path: str | Path | None = None,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
    open_browser: bool = True,
) -> int:
    """Start the UI server, print the URL, optionally open a browser. Blocks.

    `serve_forever` runs on a daemon thread so Ctrl-C can interrupt the main
    thread and call `shutdown()` from *another* thread (required by
    `socketserver.BaseServer.shutdown`, which otherwise deadlocks).
    """
    from flashcards.config import DEFAULT_CONFIG_PATH

    path = Path(config_path) if config_path else DEFAULT_CONFIG_PATH.expanduser()
    if not path.is_file():
        # Create defaults so the UI has something to edit on first launch.
        from flashcards.settings import ensure_user_config
        ensure_user_config(path)

    server = create_server(path, host=host, port=port)
    bound_host, bound_port = server.server_address[:2]
    url = f"http://{bound_host}:{bound_port}/"
    print(f"Flashcards UI: {url}", flush=True)
    print("Press Ctrl-C to stop.", flush=True)
    if open_browser:
        try:
            webbrowser.open(url)
        except Exception:
            pass

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        while thread.is_alive():
            thread.join(timeout=0.5)
    except KeyboardInterrupt:
        print("\nStopping.", flush=True)
    finally:
        server.shutdown()
        thread.join(timeout=2)
        server.server_close()
    return 0
