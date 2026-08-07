from __future__ import annotations

import csv

from flashcards.csv_io import run_export_csv, run_mark_imported
from flashcards.parser import parse_file


def test_marks_cards_from_csv(valid_md, config, taxonomy, tmp_path):
    out = tmp_path / "out.csv"
    run_export_csv(valid_md, config, out, taxonomy)
    count = run_mark_imported(valid_md, out, date="2026-07-31")
    assert count == 2
    cards, _, _ = parse_file(valid_md)
    assert all(not c.is_pending for c in cards)
    pr = next(c for c in cards if "Pull Request" in c.question)
    assert pr.imported == "2026-07-31"


def test_does_not_mark_cards_absent_from_csv(valid_md, config, taxonomy, tmp_path):
    out = tmp_path / "partial.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Front", "Back", "Deck", "Tags"])
        writer.writerow(["What is a Pull Request (PR)?", "x", "Software Engineering", "Git"])
    count = run_mark_imported(valid_md, out, date="2026-07-31")
    assert count == 1
    cards, _, _ = parse_file(valid_md)
    dissonance = next(c for c in cards if "dissonance" in c.question)
    assert dissonance.is_pending


def test_default_date_is_today(valid_md, config, taxonomy, tmp_path):
    import datetime
    out = tmp_path / "out.csv"
    run_export_csv(valid_md, config, out, taxonomy)
    run_mark_imported(valid_md, out)
    cards, _, _ = parse_file(valid_md)
    pr = next(c for c in cards if "Pull Request" in c.question)
    assert pr.imported == datetime.date.today().isoformat()


def test_unknown_question_in_csv_warns_and_continues(valid_md, tmp_path, caplog):
    import logging
    out = tmp_path / "stale.csv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["Front", "Back", "Deck", "Tags"])
        writer.writerow(["A question that no longer exists?", "x", "History", "T"])
        writer.writerow(["What is a Pull Request (PR)?", "x", "Software Engineering", "Git"])
    with caplog.at_level(logging.WARNING, logger="flashcards"):
        count = run_mark_imported(valid_md, out, date="2026-07-31")
    assert count == 1
    assert any("not found" in r.getMessage() for r in caplog.records)


def test_idempotent_when_already_imported(valid_md, config, taxonomy, tmp_path):
    out = tmp_path / "out.csv"
    run_export_csv(valid_md, config, out, taxonomy)
    run_mark_imported(valid_md, out, date="2026-07-31")
    # Second run: same CSV, cards already imported → nothing marked.
    count = run_mark_imported(valid_md, out, date="2026-08-15")
    assert count == 0
    text = valid_md.read_text(encoding="utf-8")
    assert "2026-08-15" not in text


def test_without_csv_marks_all_pending(valid_md):
    count = run_mark_imported(valid_md, None, date="2026-07-31")
    assert count == 2
    cards, _, _ = parse_file(valid_md)
    assert all(not c.is_pending for c in cards)
