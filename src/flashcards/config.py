"""Configuration loading and source-file path resolution."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from .llm import LLMError, split_spec

ENV_SOURCE = "FLASHCARDS_SOURCE"
DEFAULT_CONFIG_PATH = Path("~/.config/flashcards/config.toml")

VALID_UNKNOWN_DECK = ("error", "warn")
VALID_UNKNOWN_CATEGORY = ("error", "warn")
DEFAULT_TAXONOMY_FILE = "~/.claude/personal/taxonomy.toml"
VALID_LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")

DEFAULT_LLM_DEFAULT = "anthropic:claude-haiku-4-5"
DEFAULT_LLM_MODELS = (
    "anthropic:claude-haiku-4-5",
    "anthropic:claude-opus-4-8",
    "openai:gpt-5-mini",
    "gemini:gemini-2.5-flash",
    "gemini:gemini-3.1-pro-preview",  # strong reasoning — mathematics cards
)


class ConfigError(Exception):
    pass


@dataclass
class Config:
    source_file: str = ""
    anki_connect_url: str = "http://127.0.0.1:8765"
    taxonomy_file: str = DEFAULT_TAXONOMY_FILE
    unknown_deck: str = "error"  # "error" | "warn"
    unknown_category: str = "error"  # "error" | "warn"
    log_level: str = "INFO"
    # Default so SKIP lines always persist somewhere; set logging.file = "" to disable.
    log_file: str = "~/.local/state/flashcards/flashcards.log"
    # LLM proposals (Review tab, stage 2). Keys come from env vars, never here.
    llm_default: str = DEFAULT_LLM_DEFAULT
    llm_models: list[str] = field(
        default_factory=lambda: list(DEFAULT_LLM_MODELS))
    llm_timeout: float = 60.0
    # Env-style file with the API keys; real env vars take precedence.
    llm_keys_file: str = "~/.config/flashcards/llm-keys.env"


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

    if "deck_allowlist" in data:
        raise ConfigError(
            f"deck_allowlist has moved to the taxonomy file "
            f"([decks].approved in ~/.claude/personal/taxonomy.toml) — "
            f"remove the deck_allowlist line from {path}."
        )

    cfg = Config()
    cfg.source_file = data.get("source_file", cfg.source_file)
    cfg.anki_connect_url = data.get("anki_connect_url", cfg.anki_connect_url)
    cfg.taxonomy_file = data.get("taxonomy_file", cfg.taxonomy_file)
    cfg.unknown_deck = data.get("unknown_deck", cfg.unknown_deck)
    cfg.unknown_category = data.get("unknown_category", cfg.unknown_category)
    logging_section = data.get("logging", {})
    cfg.log_level = logging_section.get("level", cfg.log_level)
    if "file" in logging_section:
        cfg.log_file = logging_section["file"] or ""  # empty string disables file logging
    llm_section = data.get("llm", {})
    cfg.llm_default = llm_section.get("default", cfg.llm_default)
    if "models" in llm_section:
        cfg.llm_models = [str(m) for m in llm_section["models"]]
    if "timeout" in llm_section:
        cfg.llm_timeout = llm_section["timeout"]
    cfg.llm_keys_file = llm_section.get("keys_file", cfg.llm_keys_file)
    if cfg.unknown_deck not in ("error", "warn"):
        raise ConfigError(
            f"unknown_deck must be 'error' or 'warn', got {cfg.unknown_deck!r}"
        )
    if cfg.unknown_category not in ("error", "warn"):
        raise ConfigError(
            f"unknown_category must be 'error' or 'warn', got {cfg.unknown_category!r}"
        )
    _validate_llm(cfg)
    return cfg


def _validate_llm(config: Config) -> None:
    """Shared by load and save: every model spec must be 'provider:model'."""
    for spec in [config.llm_default, *config.llm_models]:
        try:
            split_spec(spec)
        except LLMError as e:
            raise ConfigError(str(e)) from e
    try:
        timeout = float(config.llm_timeout)
    except (TypeError, ValueError) as e:
        raise ConfigError(
            f"[llm] timeout must be a number, got {config.llm_timeout!r}"
        ) from e
    if timeout <= 0:
        raise ConfigError("[llm] timeout must be positive")


def _toml_string(value: str) -> str:
    """Render a TOML basic string. stdlib tomllib reads but never writes."""
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def render_config(config: Config) -> str:
    """Serialize a Config to TOML, in the same key order as config.example.toml."""
    return (
        "# flashcards configuration\n"
        "# Written by the flashcards tool. Safe to edit by hand.\n"
        "\n"
        f"source_file = {_toml_string(config.source_file)}\n"
        "\n"
        f"anki_connect_url = {_toml_string(config.anki_connect_url)}\n"
        "\n"
        "# Shared taxonomy (categories + decks) read by all agents.\n"
        f"taxonomy_file = {_toml_string(config.taxonomy_file)}\n"
        "\n"
        '# "error" skips a card whose Deck is not in the taxonomy;\n'
        '# "warn" imports it anyway and logs a warning.\n'
        f"unknown_deck = {_toml_string(config.unknown_deck)}\n"
        "\n"
        '# Same policy for a Category missing from the taxonomy file.\n'
        f"unknown_category = {_toml_string(config.unknown_category)}\n"
        "\n"
        "[logging]\n"
        f"level = {_toml_string(config.log_level)}\n"
        "# An empty string logs to stderr only.\n"
        f"file = {_toml_string(config.log_file)}\n"
        "\n"
        "# LLM proposals on the Review tab. API keys are read from the\n"
        "# ANTHROPIC_API_KEY / OPENAI_API_KEY / GEMINI_API_KEY env vars.\n"
        "[llm]\n"
        f"default = {_toml_string(config.llm_default)}\n"
        "models = [\n"
        + "".join(f"  {_toml_string(m)},\n" for m in config.llm_models)
        + "]\n"
        f"timeout = {config.llm_timeout}\n"
        "# Env-style key file; real environment variables take precedence.\n"
        f"keys_file = {_toml_string(config.llm_keys_file)}\n"
    )


def save_config(config: Config, config_path: str | Path | None = None) -> Path:
    """Validate and write a Config as TOML. Returns the path written.

    Validation happens before any filesystem work, so a rejected Config never
    creates a partial file or damages an existing one.
    """
    if config.unknown_deck not in VALID_UNKNOWN_DECK:
        raise ConfigError(
            f"unknown_deck must be 'error' or 'warn', got {config.unknown_deck!r}"
        )
    if config.unknown_category not in VALID_UNKNOWN_CATEGORY:
        raise ConfigError(
            f"unknown_category must be 'error' or 'warn', got {config.unknown_category!r}"
        )
    if config.log_level not in VALID_LOG_LEVELS:
        raise ConfigError(
            f"logging level must be one of {', '.join(VALID_LOG_LEVELS)}, "
            f"got {config.log_level!r}"
        )
    _validate_llm(config)

    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    path = path.expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_config(config), encoding="utf-8")
    return path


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
