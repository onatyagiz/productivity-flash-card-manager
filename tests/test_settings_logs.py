"""Milestone 1: settings.read_log_lines.

Written before the implementation. Backs the Logs tab's All / SKIP / ERROR
filters and its three empty states.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.settings import SettingsError, read_log_lines

LOG = """2026-08-04 16:24:03 INFO Source file: /tmp/cards.md
2026-08-04 16:24:04 WARNING SKIP line 142 | What is a monad? | deck 'English' not in allowlist
2026-08-04 16:24:04 WARNING SKIP line 168 | Define heteroscedasticity | missing Category
2026-08-04 16:24:07 INFO Sync complete: parsed=312 pending=14 added=11
2026-08-03 22:41:10 ERROR AnkiConnect request failed: connection refused
"""


def write_log(tmp_path: Path, text: str = LOG, name: str = "flashcards.log") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_reads_every_line_by_default(tmp_path):
    result = read_log_lines(write_log(tmp_path))
    assert len(result.lines) == 5
    assert result.message == ""


def test_limit_keeps_the_last_n_lines(tmp_path):
    result = read_log_lines(write_log(tmp_path), limit=2)
    assert len(result.lines) == 2
    assert result.lines[-1].startswith("2026-08-03 22:41:10 ERROR")


def test_default_limit_is_200(tmp_path):
    many = "".join(f"line {i}\n" for i in range(500))
    result = read_log_lines(write_log(tmp_path, many))
    assert len(result.lines) == 200
    assert result.lines[0] == "line 300"


def test_skip_filter_keeps_only_skip_lines(tmp_path):
    result = read_log_lines(write_log(tmp_path), skip_only=True)
    assert len(result.lines) == 2
    assert all("SKIP" in line for line in result.lines)


def test_error_filter_keeps_only_error_lines(tmp_path):
    result = read_log_lines(write_log(tmp_path), error_only=True)
    assert len(result.lines) == 1
    assert "connection refused" in result.lines[0]


def test_filter_applies_before_the_limit(tmp_path):
    """limit means 'the last N matching lines', not 'filter the last N lines'."""
    result = read_log_lines(write_log(tmp_path), skip_only=True, limit=1)
    assert len(result.lines) == 1
    assert "line 168" in result.lines[0]


def test_skip_and_error_filters_together_are_rejected(tmp_path):
    with pytest.raises(SettingsError, match="both"):
        read_log_lines(write_log(tmp_path), skip_only=True, error_only=True)


def test_lines_keep_their_original_order(tmp_path):
    result = read_log_lines(write_log(tmp_path))
    assert result.lines[0].endswith("/tmp/cards.md")
    assert result.lines[-1].endswith("connection refused")


def test_trailing_newline_does_not_produce_a_blank_line(tmp_path):
    result = read_log_lines(write_log(tmp_path, "one\ntwo\n"))
    assert result.lines == ["one", "two"]


def test_missing_file_returns_empty_lines_and_a_message(tmp_path):
    result = read_log_lines(tmp_path / "nope.log")
    assert result.lines == []
    assert "no log file" in result.message.lower()


def test_empty_path_reports_that_file_logging_is_disabled():
    result = read_log_lines("")
    assert result.lines == []
    assert "disabled" in result.message.lower()


def test_empty_file_returns_no_lines_without_a_message(tmp_path):
    result = read_log_lines(write_log(tmp_path, ""))
    assert result.lines == []
    assert result.message == ""


def test_tilde_in_the_path_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    write_log(tmp_path)
    assert len(read_log_lines("~/flashcards.log").lines) == 5


def test_undecodable_bytes_do_not_crash(tmp_path):
    path = tmp_path / "flashcards.log"
    path.write_bytes(b"good line\n\xff\xfe bad bytes\n")
    result = read_log_lines(path)
    assert len(result.lines) == 2
