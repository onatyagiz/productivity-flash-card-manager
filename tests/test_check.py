from __future__ import annotations

from pathlib import Path

from flashcards.cli import main
from flashcards.config import Config, save_config

from conftest import taxonomy_toml


def cfg_for(tmp_path: Path) -> Path:
    """An isolated config whose taxonomy covers the conftest fixture cards."""
    tax = tmp_path / "taxonomy.toml"
    tax.write_text(
        taxonomy_toml(
            categories=("Git", "Cognition"),
            approved=("Software Engineering", "Psychology"),
        ),
        encoding="utf-8",
    )
    cfg = tmp_path / "config.toml"
    save_config(
        Config(taxonomy_file=str(tax), log_file=str(tmp_path / "test.log")), cfg
    )
    return cfg


def test_check_valid_file_exit_zero(valid_md, tmp_path):
    assert main(["check", "--file", str(valid_md), "--config", str(cfg_for(tmp_path))]) == 0


def test_check_invalid_file_exit_nonzero(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text(
        "**Q:** missing everything\n"
        "**A:** has an answer\n"
        "* **Category:** Git\n",  # no Deck
        encoding="utf-8",
    )
    assert main(["check", "--file", str(bad), "--config", str(cfg_for(tmp_path))]) == 1


def test_check_does_not_modify_file(valid_md, tmp_path):
    before = valid_md.read_text(encoding="utf-8")
    main(["check", "--file", str(valid_md), "--config", str(cfg_for(tmp_path))])
    assert valid_md.read_text(encoding="utf-8") == before


def test_check_reports_counts(valid_md, tmp_path, capsys):
    main(["check", "--file", str(valid_md), "--config", str(cfg_for(tmp_path))])
    err = capsys.readouterr().err
    assert "parsed=3 pending=2" in err


def test_check_missing_source_exit_two(tmp_path):
    assert main(["check", "--file", str(tmp_path / "ghost.md"),
                 "--config", str(cfg_for(tmp_path))]) == 2
