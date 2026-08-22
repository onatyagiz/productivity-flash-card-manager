"""Native file picker (macOS Finder via osascript)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from flashcards import settings
from flashcards.settings import PickCancelled, SettingsError, pick_file, pick_markdown_file


def test_pick_markdown_file_returns_path(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")

    def fake_run(args, **kwargs):
        assert args[0] == "osascript"
        return MagicMock(returncode=0, stdout="/Users/me/notes/cards.md\n", stderr="")

    monkeypatch.setattr(settings.subprocess, "run", fake_run)
    assert pick_markdown_file() == "/Users/me/notes/cards.md"


def test_pick_markdown_file_cancel_is_soft(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")

    def fake_run(args, **kwargs):
        return MagicMock(returncode=1, stdout="", stderr="User canceled.\n")

    monkeypatch.setattr(settings.subprocess, "run", fake_run)
    with pytest.raises(PickCancelled):
        pick_markdown_file()


def test_pick_markdown_file_non_macos(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM", "linux")
    with pytest.raises(SettingsError, match="macOS"):
        pick_markdown_file()


def test_pick_markdown_file_uses_default_folder(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")
    existing = tmp_path / "cards.md"
    existing.write_text("x", encoding="utf-8")
    seen: list[str] = []

    def fake_run(args, **kwargs):
        seen.append(args[-1])
        return MagicMock(returncode=0, stdout=f"{existing}\n", stderr="")

    monkeypatch.setattr(settings.subprocess, "run", fake_run)
    pick_markdown_file(default_path=existing)
    assert str(tmp_path) in seen[0]


def test_pick_log_uses_save_dialog(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")
    seen: list[str] = []

    def fake_run(args, **kwargs):
        seen.append(args[-1])
        return MagicMock(returncode=0, stdout="/tmp/flashcards.log\n", stderr="")

    monkeypatch.setattr(settings.subprocess, "run", fake_run)
    assert pick_file(kind="log", default_path=tmp_path / "old.log") == "/tmp/flashcards.log"
    assert "choose file name" in seen[0]


def test_pick_toml_uses_open_dialog(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")
    existing = tmp_path / "taxonomy.toml"
    existing.write_text("[categories]\nnames = []\n", encoding="utf-8")
    seen: list[str] = []

    def fake_run(args, **kwargs):
        seen.append(args[-1])
        return MagicMock(returncode=0, stdout=f"{existing}\n", stderr="")

    monkeypatch.setattr(settings.subprocess, "run", fake_run)
    assert pick_file(kind="toml", default_path=existing) == str(existing)
    script = seen[0]
    assert "choose file" in script
    assert "choose file name" not in script
    assert "taxonomy TOML" in script
    assert "of type" not in script
    assert str(tmp_path) in script


def test_pick_env_uses_open_dialog_without_type_filter(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")
    existing = tmp_path / "llm-keys.env"
    existing.write_text('export ANTHROPIC_API_KEY=""\n', encoding="utf-8")
    seen: list[str] = []

    def fake_run(args, **kwargs):
        seen.append(args[-1])
        return MagicMock(returncode=0, stdout=f"{existing}\n", stderr="")

    monkeypatch.setattr(settings.subprocess, "run", fake_run)
    assert pick_file(kind="env", default_path=existing) == str(existing)
    script = seen[0]
    assert "choose file" in script
    assert "choose file name" not in script
    assert "keys" in script
    assert "of type" not in script
    assert str(tmp_path) in script


def test_pick_file_unknown_kind_errors(monkeypatch):
    monkeypatch.setattr(settings, "PLATFORM", "darwin")
    with pytest.raises(SettingsError, match="markdown.*log.*toml"):
        pick_file(kind="csv")
