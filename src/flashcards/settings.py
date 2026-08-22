"""Settings backend shared by the CLI and the web UI.

Everything the UI needs that is not card syncing: writing config, managing the
deck allowlist, discovering decks used in the source file, reading the log, and
starting Anki. No UI logic lives here, and nothing here imports the UI.
"""

from __future__ import annotations

import subprocess
import sys
import time
from collections import Counter
from dataclasses import dataclass, field, replace
from difflib import SequenceMatcher
from pathlib import Path
from typing import Callable

from .anki import AnkiClient, AnkiConnectError
from .config import DEFAULT_CONFIG_PATH, Config, save_config
from .models import Card
from .parser import parse_file
from .taxonomy import Taxonomy, save_taxonomy

# Module-level so tests can monkeypatch it without touching sys.
PLATFORM = sys.platform

ANKI_APP = "Anki"
DEFAULT_LOG_LIMIT = 200

# SequenceMatcher ratio above which an unknown deck is reported as a likely
# typo of an allowlisted one. 0.85 accepts "Mathmatics"/"Mathematics" (~0.95)
# while rejecting genuinely different names.
NEAR_MATCH_RATIO = 0.85


class SettingsError(Exception):
    """A settings operation the user can fix — shown verbatim in the UI."""


class PickCancelled(SettingsError):
    """The user dismissed the native file picker without choosing a file."""


# --------------------------------------------------------------------- config

def ensure_user_config(config_path: str | Path | None = None, *,
                       force: bool = False) -> tuple[Path, bool]:
    """Create a default config file if missing. Returns (path, created).

    An existing file is never overwritten unless `force` is set.
    """
    path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH
    path = path.expanduser()

    if path.is_file() and not force:
        return path, False

    save_config(Config(), path)
    return path, True


# ---------------------------------------------------------------------- decks

def list_decks(taxonomy: Taxonomy) -> list[str]:
    """The approved decks, as a copy the caller may freely mutate."""
    return list(taxonomy.approved_decks)


def add_deck(name: str, taxonomy: Taxonomy,
             taxonomy_path: str | Path) -> Taxonomy:
    """Approve a deck in the taxonomy and persist. Returns the updated Taxonomy.

    Adding a name that is currently in [decks.proposed] PROMOTES it: the entry
    moves to approved. The Taxonomy passed in is never mutated.
    """
    deck = name.strip()
    if not deck:
        raise SettingsError("Deck name cannot be empty.")
    if deck in (existing.strip() for existing in taxonomy.approved_decks):
        raise SettingsError(f"Deck {deck!r} is already an approved deck.")

    updated = replace(
        taxonomy,
        approved_decks=[*taxonomy.approved_decks, deck],
        proposed_decks={n: e for n, e in taxonomy.proposed_decks.items() if n != deck},
    )
    save_taxonomy(updated, taxonomy_path)
    return updated


def remove_deck(name: str, taxonomy: Taxonomy,
                taxonomy_path: str | Path) -> Taxonomy:
    """Un-approve a deck in the taxonomy and persist. Returns the updated Taxonomy."""
    deck = name.strip()
    remaining = [d for d in taxonomy.approved_decks if d.strip() != deck]
    if len(remaining) == len(taxonomy.approved_decks):
        raise SettingsError(f"Deck {deck!r} is not an approved deck.")

    updated = replace(taxonomy, approved_decks=remaining)
    save_taxonomy(updated, taxonomy_path)
    return updated


def reject_deck(name: str, taxonomy: Taxonomy,
                taxonomy_path: str | Path) -> Taxonomy:
    """Drop a proposed deck without approving it. Returns the updated Taxonomy.

    Cards using the deck stay held; renaming their Deck line is up to the user
    (the sync report lists them).
    """
    deck = name.strip()
    if deck not in taxonomy.proposed_decks:
        raise SettingsError(f"Deck {deck!r} is not a proposed deck.")

    updated = replace(
        taxonomy,
        proposed_decks={n: e for n, e in taxonomy.proposed_decks.items() if n != deck},
    )
    save_taxonomy(updated, taxonomy_path)
    return updated


# ---------------------------------------------------------------- categories

def add_category(name: str, taxonomy: Taxonomy,
                 taxonomy_path: str | Path) -> Taxonomy:
    """Add a category to the open list and persist. Returns the updated Taxonomy."""
    category = name.strip()
    if not category:
        raise SettingsError("Category name cannot be empty.")
    if category in (existing.strip() for existing in taxonomy.categories):
        raise SettingsError(f"Category {category!r} is already in the taxonomy.")

    updated = replace(taxonomy, categories=[*taxonomy.categories, category])
    save_taxonomy(updated, taxonomy_path)
    return updated


def remove_category(name: str, taxonomy: Taxonomy,
                    taxonomy_path: str | Path) -> Taxonomy:
    """Remove a category from the list and persist. Returns the updated Taxonomy."""
    category = name.strip()
    remaining = [c for c in taxonomy.categories if c.strip() != category]
    if len(remaining) == len(taxonomy.categories):
        raise SettingsError(f"{category!r} is not a category in the taxonomy.")

    updated = replace(taxonomy, categories=remaining)
    save_taxonomy(updated, taxonomy_path)
    return updated


# ------------------------------------------------------- source-file scanning

def _parse_source(source_path: str | Path) -> list[Card]:
    path = Path(source_path).expanduser()
    if not path.is_file():
        raise SettingsError(f"Source file not found: {path}")
    cards, _issues, _lines = parse_file(path)
    return cards


def deck_usage(source_path: str | Path, *, pending_only: bool = False) -> dict[str, int]:
    """Map each deck named in the source file to how many cards use it.

    Cards with no Deck field are ignored — they are a validation problem, not a
    deck. Backs the per-deck card counts in the Decks panel.
    """
    counts = Counter(
        card.deck
        for card in _parse_source(source_path)
        if card.deck and (card.is_pending or not pending_only)
    )
    return dict(counts)


@dataclass(frozen=True)
class DeckSuggestion:
    name: str
    count: int
    near_match: str | None = None


def _near_match(name: str, allowlist: list[str]) -> str | None:
    """The allowlisted deck `name` most likely misspells, if any."""
    best: str | None = None
    best_ratio = 0.0
    for candidate in allowlist:
        ratio = SequenceMatcher(None, name.lower(), candidate.lower()).ratio()
        if ratio > best_ratio:
            best, best_ratio = candidate, ratio
    return best if best_ratio >= NEAR_MATCH_RATIO else None


def suggest_unknown_decks(source_path: str | Path, taxonomy: Taxonomy, *,
                          pending_only: bool = True) -> list[DeckSuggestion]:
    """Decks used by pending cards but absent from the taxonomy.

    Proposed decks are excluded — they are already in the pipeline. Ordered by
    card count descending, then name, so the deck blocking the most cards is
    offered first. Nothing is added automatically.
    """
    usage = deck_usage(source_path, pending_only=pending_only)
    known = set(taxonomy.approved_decks) | set(taxonomy.proposed_decks)
    unknown = {deck: n for deck, n in usage.items() if deck not in known}

    return [
        DeckSuggestion(deck, unknown[deck], _near_match(deck, taxonomy.approved_decks))
        for deck in sorted(unknown, key=lambda d: (-unknown[d], d))
    ]


# ----------------------------------------------------------------------- logs

@dataclass
class LogRead:
    lines: list[str] = field(default_factory=list)
    # Empty when the read succeeded; otherwise why there is nothing to show.
    message: str = ""


def read_log_lines(log_path: str | Path | None, *,
                   limit: int = DEFAULT_LOG_LIMIT,
                   skip_only: bool = False,
                   error_only: bool = False) -> LogRead:
    """Tail the log file, optionally keeping only SKIP or ERROR lines.

    `limit` is the last N *matching* lines: filtering happens first, so asking
    for one SKIP line returns a SKIP line rather than possibly nothing.
    A missing file or disabled logging is reported, never raised.
    """
    if skip_only and error_only:
        raise SettingsError("Cannot filter on both SKIP and ERROR — choose one.")

    if log_path is None or not str(log_path).strip():
        return LogRead([], "File logging is disabled (logging.file is empty).")

    path = Path(log_path).expanduser()
    if not path.is_file():
        return LogRead([], f"No log file at {path} yet.")

    # Malformed bytes become replacement characters rather than an exception —
    # a corrupt log should still be readable in the UI.
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()

    if skip_only:
        lines = [line for line in lines if "SKIP" in line]
    elif error_only:
        lines = [line for line in lines if "ERROR" in line]

    if limit is not None:
        lines = lines[-limit:] if limit > 0 else []

    return LogRead(lines, "")


# ------------------------------------------------------------------ start Anki

@dataclass
class AnkiStart:
    ok: bool
    message: str
    launched: bool = False


def default_launcher() -> None:
    """Launch the Anki desktop app. macOS only."""
    if PLATFORM != "darwin":
        raise SettingsError(
            f"Starting Anki automatically is only supported on macOS "
            f"(this is {PLATFORM!r}). Start Anki yourself, then run Sync."
        )
    subprocess.run(["open", "-a", ANKI_APP], check=True, capture_output=True)


def _anki_answers(ping: Callable[[], object]) -> bool:
    try:
        ping()
        return True
    except (AnkiConnectError, OSError):
        return False


def start_anki(*, ping: Callable[[], object] | None = None,
               launcher: Callable[[], None] | None = None,
               url: str | None = None,
               timeout: float = 60.0,
               interval: float = 0.5,
               sleep: Callable[[float], None] = time.sleep,
               monotonic: Callable[[], float] = time.monotonic) -> AnkiStart:
    """Start Anki if needed and wait for AnkiConnect to answer.

    Never raises and never hangs past `timeout`: failures come back as
    `ok=False` with a message the UI shows verbatim. The clock and the launcher
    are injectable so tests neither launch Anki nor wait in real time.
    """
    if ping is None:
        ping = AnkiClient(url=url or Config().anki_connect_url).ping
    if launcher is None:
        launcher = default_launcher

    if _anki_answers(ping):
        return AnkiStart(True, "Anki is already running.", launched=False)

    try:
        launcher()
    except SettingsError as e:
        return AnkiStart(False, str(e), launched=False)
    except Exception as e:  # a launch failure is a message, not a traceback
        return AnkiStart(False, f"Could not start Anki: {e}", launched=False)

    deadline = monotonic() + timeout
    while monotonic() < deadline:
        sleep(interval)
        if _anki_answers(ping):
            return AnkiStart(True, "Anki started and AnkiConnect is responding.",
                             launched=True)

    return AnkiStart(
        False,
        f"Started Anki but timed out after {timeout:.0f}s waiting for "
        f"AnkiConnect. Check that the AnkiConnect add-on is installed.",
        launched=True,
    )


# --------------------------------------------------------------- file picker

def _escape_as(s: str) -> str:
    return s.replace("\\", "\\\\").replace('"', '\\"')


def _default_folder(default_path: str | Path | None) -> Path | None:
    if not default_path or not str(default_path).strip():
        return None
    folder = Path(default_path).expanduser()
    if folder.is_file():
        folder = folder.parent
    return folder if folder.is_dir() else None


def _run_osascript(script: str) -> str:
    if PLATFORM != "darwin":
        raise SettingsError(
            f"Native file picking is only supported on macOS "
            f"(this is {PLATFORM!r}). Paste the path into the text field instead."
        )
    try:
        completed = subprocess.run(
            ["osascript", "-e", script],
            check=False,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as e:
        raise SettingsError(f"Could not run osascript: {e}") from e

    if completed.returncode != 0:
        err = (completed.stderr or completed.stdout or "").strip()
        if "User canceled" in err or completed.returncode == 1:
            raise PickCancelled("File selection cancelled.")
        raise SettingsError(err or "File picker failed.")

    path = completed.stdout.strip()
    if not path:
        raise PickCancelled("File selection cancelled.")
    return path


def pick_file(*, kind: str = "markdown",
              default_path: str | Path | None = None) -> str:
    """Open a native file picker and return the chosen absolute path.

    kind:
      - ``markdown`` — open an existing Markdown/text file
      - ``toml`` — open an existing taxonomy TOML file
      - ``env`` — open an existing LLM keys env file
      - ``log`` — save-style dialog (path may not exist yet)

    macOS only. Raises `PickCancelled` on dismiss, `SettingsError` otherwise.
    """
    folder = _default_folder(default_path)
    default_clause = ""
    if folder is not None:
        default_clause = (
            f'    set _default to POSIX file "{_escape_as(str(folder))}" as alias\n'
        )

    if kind == "markdown":
        loc = " default location _default ¬\n" if folder else ""
        script = f"""\
tell application "SystemUIServer"
    activate
{default_clause}    set theFile to choose file with prompt "Select flashcards Markdown file" ¬
{loc}        of type {{"public.plain-text", "net.daringfireball.markdown", "public.text"}} ¬
        without multiple selections allowed
    return POSIX path of theFile
end tell
"""
    elif kind == "toml":
        # No `of type` filter: macOS has no standard TOML UTI, so .toml files
        # get a dynamic type and are greyed out under public.plain-text.
        loc = " default location _default ¬\n" if folder else ""
        script = f"""\
tell application "SystemUIServer"
    activate
{default_clause}    set theFile to choose file with prompt "Select taxonomy TOML file" ¬
{loc}        without multiple selections allowed
    return POSIX path of theFile
end tell
"""
    elif kind == "env":
        # No `of type` filter: .env files have no standard UTI either.
        loc = " default location _default ¬\n" if folder else ""
        script = f"""\
tell application "SystemUIServer"
    activate
{default_clause}    set theFile to choose file with prompt "Select LLM keys file" ¬
{loc}        without multiple selections allowed
    return POSIX path of theFile
end tell
"""
    elif kind == "log":
        loc = " default location _default ¬\n" if folder else ""
        default_name = "flashcards.log"
        if default_path and str(default_path).strip():
            default_name = Path(default_path).expanduser().name or default_name
        script = f"""\
tell application "SystemUIServer"
    activate
{default_clause}    set theFile to choose file name with prompt "Choose log file location" ¬
{loc}        default name "{_escape_as(default_name)}"
    return POSIX path of theFile
end tell
"""
    else:
        raise SettingsError(
            f"Unknown pick kind {kind!r}. Use 'markdown', 'log', 'toml', "
            f"or 'env'."
        )

    return _run_osascript(script)


def pick_markdown_file(*, default_path: str | Path | None = None) -> str:
    """Open a native picker for an existing Markdown source file."""
    return pick_file(kind="markdown", default_path=default_path)
