"""Load the shared taxonomy file (~/.claude/personal/taxonomy.toml).

The taxonomy is the single source of truth for card categories (open list)
and decks (gated: approved + proposed). See
docs/superpowers/specs/2026-08-07-category-sync-design.md.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


class TaxonomyError(Exception):
    pass


@dataclass
class ProposedDeck:
    added: str
    by: str


@dataclass
class Taxonomy:
    categories: list[str]
    approved_decks: list[str]
    proposed_decks: dict[str, ProposedDeck] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def _string_list(data: dict, section: str, key: str, path: Path) -> list[str]:
    values = data.get(section, {}).get(key)
    if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
        raise TaxonomyError(
            f"{path}: [{section}] must contain a '{key}' list of strings"
        )
    return values


def load_taxonomy(path: str | Path) -> Taxonomy:
    path = Path(path).expanduser()
    if not path.is_file():
        raise TaxonomyError(
            f"Taxonomy file not found: {path} — create it with [categories] "
            "names and [decks] approved lists (see config docs)."
        )
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise TaxonomyError(f"Invalid TOML in {path}: {e}") from e

    taxonomy = Taxonomy(
        categories=_string_list(data, "categories", "names", path),
        approved_decks=_string_list(data, "decks", "approved", path),
    )

    proposed = data.get("decks", {}).get("proposed", {})
    if not isinstance(proposed, dict):
        taxonomy.warnings.append(f"{path}: [decks.proposed] is not a table; ignored")
        proposed = {}
    for name, entry in proposed.items():
        if (
            isinstance(entry, dict)
            and isinstance(entry.get("added"), str)
            and isinstance(entry.get("by"), str)
        ):
            taxonomy.proposed_decks[name] = ProposedDeck(entry["added"], entry["by"])
        else:
            taxonomy.warnings.append(
                f"{path}: malformed [decks.proposed] entry {name!r} "
                "(needs added and by strings); ignored"
            )
    return taxonomy
