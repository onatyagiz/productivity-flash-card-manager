"""One-time category migration for the taxonomy rollout.

Rewrites `**Category:**` lines in the personal Markdown files per the agreed
merge map (calculus→Mathematics, AI→AI/ML, Machine Learning→AI/ML) and
normalizes casing against the taxonomy. Dry-run by default when driven from
the script entry point; idempotent by construction. Anki tag renames are done
separately via AnkiConnect (see scripts/migrate_categories.py).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .taxonomy import Taxonomy
from .writeback import write_file_atomic

MERGE_MAP = {
    "calculus": "Mathematics",
    "AI": "AI/ML",
    "Machine Learning": "AI/ML",
}

# `* **Category:** X` with any leading indentation (tasks nest it deeper).
CATEGORY_LINE = re.compile(r"^(?P<prefix>\s*\*\s+\*\*Category:\*\*\s*)(?P<value>.*?)(?P<suffix>\s*)$")


@dataclass
class Change:
    path: Path
    line: int  # 0-based
    old: str
    new: str


@dataclass
class CleanupReport:
    changes: list[Change] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def total_changes(self) -> int:
        return len(self.changes)


def canonicalize(category: str, taxonomy: Taxonomy) -> str | None:
    """The canonical name for a category, or None if no rewrite applies."""
    value = category.strip()
    if not value:
        return None
    if value in MERGE_MAP:
        return MERGE_MAP[value]
    if value in taxonomy.categories:
        return None  # already canonical
    for name in taxonomy.categories:
        if name.lower() == value.lower():
            return name  # casing fix
    return None  # unknown category: left for the validator to flag


def plan_file_changes(path: Path, taxonomy: Taxonomy) -> list[Change]:
    changes: list[Change] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        match = CATEGORY_LINE.match(line)
        if not match:
            continue
        new = canonicalize(match.group("value"), taxonomy)
        if new is not None and new != match.group("value").strip():
            changes.append(Change(path, i, match.group("value").strip(), new))
    return changes


def apply_changes(path: Path, changes: list[Change]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    for change in changes:
        match = CATEGORY_LINE.match(lines[change.line].rstrip("\n"))
        assert match is not None
        newline = "\n" if lines[change.line].endswith("\n") else ""
        lines[change.line] = f"{match.group('prefix')}{change.new}{newline}"
    write_file_atomic(path, lines)


def run_cleanup(paths: list[Path], taxonomy: Taxonomy, *,
                dry_run: bool = True) -> CleanupReport:
    report = CleanupReport()
    for path in paths:
        path = Path(path).expanduser()
        if not path.is_file():
            report.warnings.append(f"File not found, skipped: {path}")
            continue
        changes = plan_file_changes(path, taxonomy)
        report.changes.extend(changes)
        if changes and not dry_run:
            apply_changes(path, changes)
    return report


def tag_renames() -> dict[str, str]:
    """Anki tag renames implied by the merge map, in tag-normalized form."""
    from .validator import normalise_tag

    return {
        normalise_tag(old): normalise_tag(new)
        for old, new in MERGE_MAP.items()
        if normalise_tag(old) != normalise_tag(new)
    }
