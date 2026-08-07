"""The expected shape of a card block, loaded from a packaged JSON spec.

Keeping the format as data rather than code lets `reformat` learn new card
layouts by adding a file to `formats/` instead of editing Python.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

FORMATS_DIR = Path(__file__).resolve().parent / "formats"
DEFAULT_FORMAT = "default"


class CardFormatError(Exception):
    pass


@dataclass(frozen=True)
class CardField:
    key: str
    template: str

    @cached_property
    def line_re(self) -> re.Pattern[str]:
        """Matches the field's line whether or not it carries a value."""
        return re.compile(rf"^\*\s+\*\*{re.escape(self.key)}:\*\*")

    def present_in(self, lines: list[str]) -> bool:
        return any(self.line_re.match(line.rstrip("\n")) for line in lines)


@dataclass(frozen=True)
class CardFormat:
    name: str
    version: int
    question_prefix: str
    answer_prefix: str
    fields: tuple[CardField, ...]

    @property
    def field_keys(self) -> tuple[str, ...]:
        return tuple(f.key for f in self.fields)


def available_formats() -> list[str]:
    return sorted(p.stem for p in FORMATS_DIR.glob("*.json"))


def load_format(name: str = DEFAULT_FORMAT) -> CardFormat:
    """Load `formats/<name>.json`. Raises CardFormatError if it is missing
    or malformed."""
    if not name or "/" in name or "\\" in name or name.startswith("."):
        raise CardFormatError(f"Invalid format name: {name!r}")

    path = FORMATS_DIR / f"{name}.json"
    if not path.is_file():
        raise CardFormatError(
            f"Unknown card format {name!r}. Available: "
            f"{', '.join(available_formats()) or '(none)'}"
        )

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CardFormatError(f"Invalid JSON in {path}: {e}") from e
    if not isinstance(data, dict):
        raise CardFormatError(f"{path}: top level must be an object")

    raw_fields = data.get("fields")
    if not isinstance(raw_fields, list) or not raw_fields:
        raise CardFormatError(f"{path}: 'fields' must be a non-empty list")

    fields: list[CardField] = []
    seen: set[str] = set()
    for entry in raw_fields:
        if not isinstance(entry, dict):
            raise CardFormatError(f"{path}: every field must be an object")
        key = entry.get("key")
        template = entry.get("template")
        if not isinstance(key, str) or not key:
            raise CardFormatError(f"{path}: every field needs a non-empty 'key'")
        if not isinstance(template, str) or not template:
            raise CardFormatError(f"{path}: field {key!r} needs a non-empty 'template'")
        if key in seen:
            raise CardFormatError(f"{path}: duplicate field {key!r}")
        seen.add(key)
        fields.append(CardField(key=key, template=template))

    return CardFormat(
        name=str(data.get("name", name)),
        version=int(data.get("version", 1)),
        question_prefix=str(data.get("question_prefix", "**Q:**")),
        answer_prefix=str(data.get("answer_prefix", "**A:**")),
        fields=tuple(fields),
    )
