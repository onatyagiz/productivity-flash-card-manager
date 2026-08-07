"""Data structures shared across the flashcards tool."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Card:
    question: str
    answer: str
    category: str = ""
    deck: str = ""
    added: str = ""
    # None = no Imported line present; "" = line present but empty; else a date string.
    imported: str | None = None
    # Line numbers are 0-based indices into the source file's line list.
    q_line: int = -1
    block_start: int = -1
    block_end: int = -1  # exclusive

    @property
    def is_pending(self) -> bool:
        return not self.imported

    def short_q(self, limit: int = 60) -> str:
        q = self.question.replace("\n", " ")
        return q if len(q) <= limit else q[: limit - 1] + "\u2026"


@dataclass
class ParseIssue:
    line: int  # 0-based line index where the card block starts
    message: str

    def __str__(self) -> str:
        return f"line {self.line + 1}: {self.message}"


@dataclass
class SyncResult:
    parsed: int = 0
    pending: int = 0
    added: int = 0
    failed: int = 0
    skipped: int = 0           # Anki-side duplicates, still marked imported
    skipped_invalid: int = 0   # schema/taxonomy failures, left pending
    held: int = 0              # proposed-deck cards awaiting promotion
    errors: list[str] = field(default_factory=list)

    def summary(self) -> str:
        return (
            f"parsed={self.parsed} pending={self.pending} added={self.added} "
            f"failed={self.failed} skipped={self.skipped} "
            f"skipped_invalid={self.skipped_invalid} held={self.held}"
        )
