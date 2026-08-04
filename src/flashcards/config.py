"""Configuration loading and source-file path resolution."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

ENV_SOURCE = "FLASHCARDS_SOURCE"
DEFAULT_CONFIG_PATH = Path("~/.config/flashcards/config.toml")

DEFAULT_DECK_ALLOWLIST = [
    "Software Engineering",
    "Psychology",
    "History",
    "Politics",
    "Mathematics",
    "English",
]


class ConfigError(Exception):
    pass


@dataclass
class Config:
    source_file: str = ""
    anki_connect_url: str = "http://127.0.0.1:8765"
    deck_allowlist: list[str] = field(default_factory=lambda: list(DEFAULT_DECK_ALLOWLIST))
    unknown_deck: str = "error"  # "error" | "warn"
    log_level: str = "INFO"
    # Default so SKIP lines always persist somewhere; set logging.file = "" to disable.
    log_file: str = "~/.local/state/flashcards/flashcards.log"


def load_config(config_path: str | Path | None = None) -> Config:
    """Load TOML config. A missing default config file yields defaults;
    an explicitly given path that doesn't exist is an error."""
    explicit = config_path is not None
    path = Path(config_path) if explicit else DEFAULT_CONFIG_PATH
    path = path.expanduser()

    if not path.is_file():
        if explicit:
            raise ConfigError(f"Config file not found: {path}")
        return Config()

    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"Invalid TOML in {path}: {e}") from e

    cfg = Config()
    cfg.source_file = data.get("source_file", cfg.source_file)
    cfg.anki_connect_url = data.get("anki_connect_url", cfg.anki_connect_url)
    cfg.deck_allowlist = data.get("deck_allowlist", cfg.deck_allowlist)
    cfg.unknown_deck = data.get("unknown_deck", cfg.unknown_deck)
    logging_section = data.get("logging", {})
    cfg.log_level = logging_section.get("level", cfg.log_level)
    if "file" in logging_section:
        cfg.log_file = logging_section["file"] or ""  # empty string disables file logging
    if cfg.unknown_deck not in ("error", "warn"):
        raise ConfigError(
            f"unknown_deck must be 'error' or 'warn', got {cfg.unknown_deck!r}"
        )
    return cfg


def resolve_source(cli_file: str | None, config: Config,
                   env: dict[str, str] | None = None) -> Path:
    """Resolve the source Markdown path: --file > config > env. Error if none."""
    env = os.environ if env is None else env

    candidate = cli_file or config.source_file or env.get(ENV_SOURCE, "")
    if not candidate:
        raise ConfigError(
            "No source file specified. Use --file, set source_file in the "
            f"config, or set the {ENV_SOURCE} environment variable."
        )
    path = Path(candidate).expanduser().resolve()
    if not path.is_file():
        raise ConfigError(f"Source file not found: {path}")
    return path
