"""Milestone 1: config.save_config and settings.ensure_user_config.

Written before the implementation. These pin the round-trip contract the
web UI depends on — it saves whatever the form holds and reloads it.
"""

from __future__ import annotations

import pytest

from flashcards.config import Config, ConfigError, load_config, save_config
from flashcards.settings import ensure_user_config


# --------------------------------------------------------------- save_config

def test_save_then_load_round_trips_every_field(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(
        source_file="~/notes/cards.md",
        anki_connect_url="http://127.0.0.1:9999",
        taxonomy_file="~/elsewhere/taxonomy.toml",
        deck_allowlist=["Mathematics", "English"],
        unknown_deck="warn",
        unknown_category="warn",
        log_level="DEBUG",
        log_file="~/.local/state/flashcards/flashcards.log",
    )
    save_config(cfg, target)
    assert load_config(target) == cfg


def test_save_returns_the_path_written(tmp_path):
    target = tmp_path / "config.toml"
    assert save_config(Config(), target) == target


def test_save_creates_missing_parent_directories(tmp_path):
    target = tmp_path / "nested" / "deep" / "config.toml"
    save_config(Config(), target)
    assert target.is_file()


def test_saved_keys_follow_the_example_file_order(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(), target)
    text = target.read_text(encoding="utf-8")

    positions = [
        text.index("source_file"),
        text.index("anki_connect_url"),
        text.index("taxonomy_file"),
        text.index("deck_allowlist"),
        text.index("unknown_deck"),
        text.index("unknown_category"),
        text.index("[logging]"),
        text.index("level"),
    ]
    assert positions == sorted(positions), "key order should match config.example.toml"


def test_empty_deck_allowlist_round_trips(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(deck_allowlist=[]), target)
    assert load_config(target).deck_allowlist == []


def test_empty_log_file_round_trips_as_disabled(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(log_file=""), target)
    assert load_config(target).log_file == ""


def test_quotes_and_backslashes_survive_the_round_trip(tmp_path):
    target = tmp_path / "config.toml"
    cfg = Config(
        source_file=r'/tmp/we"ird\path.md',
        deck_allowlist=['He said "hi"', r"back\slash"],
    )
    save_config(cfg, target)
    loaded = load_config(target)
    assert loaded.source_file == cfg.source_file
    assert loaded.deck_allowlist == cfg.deck_allowlist


def test_save_rejects_invalid_unknown_deck_without_writing(tmp_path):
    target = tmp_path / "config.toml"
    with pytest.raises(ConfigError, match="unknown_deck"):
        save_config(Config(unknown_deck="explode"), target)
    assert not target.exists(), "a rejected config must not be partially written"


def test_save_rejects_invalid_unknown_category_without_writing(tmp_path):
    target = tmp_path / "config.toml"
    with pytest.raises(ConfigError, match="unknown_category"):
        save_config(Config(unknown_category="explode"), target)
    assert not target.exists()


def test_save_rejects_invalid_log_level_without_writing(tmp_path):
    target = tmp_path / "config.toml"
    with pytest.raises(ConfigError, match="level"):
        save_config(Config(log_level="LOUD"), target)
    assert not target.exists()


def test_save_does_not_corrupt_an_existing_file_when_validation_fails(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(anki_connect_url="http://127.0.0.1:7777"), target)
    with pytest.raises(ConfigError):
        save_config(Config(unknown_deck="explode"), target)
    assert load_config(target).anki_connect_url == "http://127.0.0.1:7777"


def test_save_defaults_to_the_user_config_path(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    written = save_config(Config(anki_connect_url="http://127.0.0.1:4444"))
    assert written == tmp_path / ".config" / "flashcards" / "config.toml"
    assert load_config(written).anki_connect_url == "http://127.0.0.1:4444"


# -------------------------------------------------------- ensure_user_config

def test_ensure_creates_a_default_config_when_missing(tmp_path):
    target = tmp_path / "config.toml"
    path, created = ensure_user_config(target)
    assert (path, created) == (target, True)
    assert load_config(target) == Config()


def test_ensure_never_clobbers_an_existing_config(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(anki_connect_url="http://127.0.0.1:7777"), target)

    path, created = ensure_user_config(target)

    assert created is False
    assert load_config(target).anki_connect_url == "http://127.0.0.1:7777"


def test_ensure_is_idempotent(tmp_path):
    target = tmp_path / "config.toml"
    ensure_user_config(target)
    first = target.read_text(encoding="utf-8")
    _, created = ensure_user_config(target)
    assert created is False
    assert target.read_text(encoding="utf-8") == first


def test_ensure_force_overwrites_with_defaults(tmp_path):
    target = tmp_path / "config.toml"
    save_config(Config(anki_connect_url="http://127.0.0.1:7777"), target)

    _, created = ensure_user_config(target, force=True)

    assert created is True
    assert load_config(target) == Config()


def test_ensure_defaults_to_the_user_config_path(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    path, created = ensure_user_config()
    assert path == tmp_path / ".config" / "flashcards" / "config.toml"
    assert created is True
    assert path.is_file()
