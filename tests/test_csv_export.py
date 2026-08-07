from __future__ import annotations

import csv

from flashcards.csv_io import run_export_csv


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_exports_only_pending(valid_md, config, taxonomy, tmp_path):
    out = tmp_path / "out.csv"
    count = run_export_csv(valid_md, config, out, taxonomy)
    assert count == 2
    rows = read_rows(out)
    fronts = [r["Front"] for r in rows]
    assert "What is a Pull Request (PR)?" in fronts
    assert "What is a branch?" not in fronts  # already imported


def test_columns_anki_importable(valid_md, config, taxonomy, tmp_path):
    out = tmp_path / "out.csv"
    run_export_csv(valid_md, config, out, taxonomy)
    rows = read_rows(out)
    assert set(rows[0].keys()) == {"Front", "Back", "Deck", "Tags"}
    psych = next(r for r in rows if "dissonance" in r["Front"])
    assert psych["Deck"] == "Psychology"
    assert psych["Tags"] == "Cognition"


def test_does_not_modify_source(valid_md, config, taxonomy, tmp_path):
    before = valid_md.read_text(encoding="utf-8")
    run_export_csv(valid_md, config, tmp_path / "out.csv", taxonomy)
    assert valid_md.read_text(encoding="utf-8") == before


def test_empty_pending_set(tmp_path, config, taxonomy):
    p = tmp_path / "done.md"
    p.write_text(
        "**Q:** q1\n**A:** a1\n"
        "* **Category:** Git\n* **Deck:** Software Engineering\n"
        "* **Added:** 2026-01-01\n* **Imported:** 2026-01-02\n",
        encoding="utf-8",
    )
    out = tmp_path / "out.csv"
    count = run_export_csv(p, config, out, taxonomy)
    assert count == 0
    assert read_rows(out) == []  # header only


def test_output_path_respected(valid_md, config, taxonomy, tmp_path):
    out = tmp_path / "nested-name.csv"
    run_export_csv(valid_md, config, out, taxonomy)
    assert out.is_file()


def test_invalid_cards_skipped_valid_still_exported(tmp_path, config, taxonomy):
    p = tmp_path / "mixed.md"
    p.write_text(
        "**Q:** good?\n**A:** yes\n"
        "* **Category:** Git\n* **Deck:** Software Engineering\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n"
        "\n"
        "**Q:** bad?\n**A:** no\n"
        "* **Category:** Git\n* **Deck:**\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n",
        encoding="utf-8",
    )
    out = tmp_path / "out.csv"
    count = run_export_csv(p, config, out, taxonomy)
    assert count == 1
    assert read_rows(out)[0]["Front"] == "good?"


def test_only_invalid_pending_writes_header_only(tmp_path, config, taxonomy):
    p = tmp_path / "bad.md"
    p.write_text("**Q:** q\n**A:** a\n* **Category:** C\n* **Imported:**\n",
                 encoding="utf-8")  # missing Deck
    out = tmp_path / "out.csv"
    count = run_export_csv(p, config, out, taxonomy)
    assert count == 0
    assert out.exists()
    assert read_rows(out) == []


def test_tag_normalised_in_csv(tmp_path, config, taxonomy):
    p = tmp_path / "de.md"
    p.write_text(
        "**Q:** q1\n**A:** a1\n"
        "* **Category:** Data Engineering\n* **Deck:** Software Engineering\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n",
        encoding="utf-8",
    )
    out = tmp_path / "out.csv"
    run_export_csv(p, config, out, taxonomy)
    assert read_rows(out)[0]["Tags"] == "Data_Engineering"
