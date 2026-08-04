from __future__ import annotations

from flashcards.cli import main


def test_check_valid_file_exit_zero(valid_md):
    assert main(["check", "--file", str(valid_md)]) == 0


def test_check_invalid_file_exit_nonzero(tmp_path):
    bad = tmp_path / "bad.md"
    bad.write_text(
        "**Q:** missing everything\n"
        "**A:** has an answer\n"
        "* **Category:** Git\n",  # no Deck
        encoding="utf-8",
    )
    assert main(["check", "--file", str(bad)]) == 1


def test_check_does_not_modify_file(valid_md):
    before = valid_md.read_text(encoding="utf-8")
    main(["check", "--file", str(valid_md)])
    assert valid_md.read_text(encoding="utf-8") == before


def test_check_reports_counts(valid_md, capsys):
    main(["check", "--file", str(valid_md)])
    err = capsys.readouterr().err
    assert "parsed=3 pending=2" in err


def test_check_missing_source_exit_two(tmp_path):
    assert main(["check", "--file", str(tmp_path / "ghost.md")]) == 2
