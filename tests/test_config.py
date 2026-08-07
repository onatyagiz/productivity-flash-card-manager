from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.config import (
    Config,
    ConfigError,
    ENV_SOURCE,
    load_config,
    resolve_source,
)


def make_source(tmp_path: Path, name: str = "src.md") -> Path:
    p = tmp_path / name
    p.write_text("**Q:** x\n**A:** y\n", encoding="utf-8")
    return p


def test_cli_file_overrides_config(tmp_path):
    cli_target = make_source(tmp_path, "cli.md")
    config_target = make_source(tmp_path, "config.md")
    cfg = Config(source_file=str(config_target))
    assert resolve_source(str(cli_target), cfg, env={}) == cli_target.resolve()


def test_config_used_when_no_cli(tmp_path):
    config_target = make_source(tmp_path)
    cfg = Config(source_file=str(config_target))
    assert resolve_source(None, cfg, env={}) == config_target.resolve()


def test_env_used_when_cli_and_config_absent(tmp_path):
    env_target = make_source(tmp_path)
    cfg = Config()
    resolved = resolve_source(None, cfg, env={ENV_SOURCE: str(env_target)})
    assert resolved == env_target.resolve()


def test_error_when_nothing_set():
    with pytest.raises(ConfigError, match="No source file specified"):
        resolve_source(None, Config(), env={})


def test_tilde_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    target = make_source(tmp_path)
    cfg = Config(source_file=f"~/{target.name}")
    assert resolve_source(None, cfg, env={}) == target.resolve()


def test_missing_source_file_errors(tmp_path):
    cfg = Config(source_file=str(tmp_path / "nope.md"))
    with pytest.raises(ConfigError, match="not found"):
        resolve_source(None, cfg, env={})


def test_alternate_config_file_loaded(tmp_path):
    config_file = tmp_path / "alt.toml"
    config_file.write_text(
        'source_file = "/tmp/x.md"\n'
        'anki_connect_url = "http://127.0.0.1:9999"\n'
        'unknown_deck = "warn"\n'
        "[logging]\n"
        'level = "DEBUG"\n'
        'file = "/tmp/fc.log"\n',
        encoding="utf-8",
    )
    cfg = load_config(config_file)
    assert cfg.source_file == "/tmp/x.md"
    assert cfg.anki_connect_url == "http://127.0.0.1:9999"
    assert cfg.unknown_deck == "warn"
    assert cfg.log_level == "DEBUG"
    assert cfg.log_file == "/tmp/fc.log"


def test_leftover_deck_allowlist_errors_with_migration_hint(tmp_path):
    config_file = tmp_path / "old.toml"
    config_file.write_text('deck_allowlist = ["A"]\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="deck_allowlist has moved"):
        load_config(config_file)


def test_explicit_missing_config_errors(tmp_path):
    with pytest.raises(ConfigError, match="Config file not found"):
        load_config(tmp_path / "missing.toml")


def test_default_missing_config_gives_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = load_config(None)
    assert cfg.anki_connect_url == "http://127.0.0.1:8765"
    assert cfg.taxonomy_file == "~/.claude/personal/taxonomy.toml"


def test_invalid_unknown_deck_value(tmp_path):
    config_file = tmp_path / "bad.toml"
    config_file.write_text('unknown_deck = "explode"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="unknown_deck"):
        load_config(config_file)


# ------------------------------------------------------------------ taxonomy

def test_taxonomy_defaults():
    cfg = Config()
    assert cfg.taxonomy_file == "~/.claude/personal/taxonomy.toml"
    assert cfg.unknown_category == "error"


def test_taxonomy_keys_loaded(tmp_path):
    config_file = tmp_path / "tax.toml"
    config_file.write_text(
        'taxonomy_file = "/tmp/taxonomy.toml"\n'
        'unknown_category = "warn"\n',
        encoding="utf-8",
    )
    cfg = load_config(config_file)
    assert cfg.taxonomy_file == "/tmp/taxonomy.toml"
    assert cfg.unknown_category == "warn"


def test_invalid_unknown_category_value(tmp_path):
    config_file = tmp_path / "bad.toml"
    config_file.write_text('unknown_category = "explode"\n', encoding="utf-8")
    with pytest.raises(ConfigError, match="unknown_category"):
        load_config(config_file)
