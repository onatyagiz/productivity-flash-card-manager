"""One-time category migration: calculus→Mathematics, AI/Machine Learning→AI/ML,
plus casing normalization against the taxonomy. Dry-run by default, idempotent.
"""

from __future__ import annotations

from flashcards.category_cleanup import MERGE_MAP, plan_file_changes, run_cleanup
from flashcards.taxonomy import Taxonomy

TAX = Taxonomy(
    categories=["AI/ML", "Git", "Mathematics", "Data Engineering"],
    approved_decks=["Software Engineering", "Mathematics"],
)

SOURCE = """# cards

**Q:** derivative?
**A:** rate of change
* **Category:** calculus
* **Deck:** Mathematics
* **Added:** 2026-01-01
* **Imported:** 2026-01-02

**Q:** distillation?
**A:** teacher/student
* **Category:** Machine Learning
* **Deck:** Software Engineering
* **Added:** 2026-01-01
* **Imported:**

**Q:** rebase?
**A:** replay commits
* **Category:** git
* **Deck:** Software Engineering
* **Added:** 2026-01-01
* **Imported:**
"""

TASKS = """- try uv workspaces
  * **Category:** AI
  * **Added:** 2026-01-01
"""


def write(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def test_merge_map_covers_the_agreed_renames():
    assert MERGE_MAP["calculus"] == "Mathematics"
    assert MERGE_MAP["AI"] == "AI/ML"
    assert MERGE_MAP["Machine Learning"] == "AI/ML"


def test_plan_lists_each_rewrite_with_line_numbers(tmp_path):
    src = write(tmp_path, "cards.md", SOURCE)
    changes = plan_file_changes(src, TAX)
    got = {(c.old, c.new) for c in changes}
    assert got == {
        ("calculus", "Mathematics"),
        ("Machine Learning", "AI/ML"),
        ("git", "Git"),  # casing normalized against the taxonomy
    }


def test_unknown_categories_are_left_alone(tmp_path):
    src = write(tmp_path, "cards.md", "* **Category:** Cooking\n")
    assert plan_file_changes(src, TAX) == []


def test_dry_run_reports_but_does_not_write(tmp_path):
    src = write(tmp_path, "cards.md", SOURCE)
    tasks = write(tmp_path, "tasks.md", TASKS)

    report = run_cleanup([src, tasks], TAX, dry_run=True)

    assert report.total_changes == 4  # 3 in cards + 1 in tasks
    assert src.read_text(encoding="utf-8") == SOURCE
    assert tasks.read_text(encoding="utf-8") == TASKS


def test_apply_rewrites_category_lines_only(tmp_path):
    src = write(tmp_path, "cards.md", SOURCE)

    run_cleanup([src], TAX, dry_run=False)

    text = src.read_text(encoding="utf-8")
    assert "* **Category:** Mathematics" in text
    assert "* **Category:** AI/ML" in text
    assert "* **Category:** Git" in text
    assert "calculus" not in text
    assert "Machine Learning" not in text
    # everything else untouched:
    assert "**Q:** derivative?" in text
    assert "* **Deck:** Mathematics" in text
    assert "* **Imported:** 2026-01-02" in text


def test_apply_handles_task_file_indentation(tmp_path):
    tasks = write(tmp_path, "tasks.md", TASKS)

    run_cleanup([tasks], TAX, dry_run=False)

    text = tasks.read_text(encoding="utf-8")
    assert "  * **Category:** AI/ML" in text
    assert "- try uv workspaces" in text


def test_second_run_is_a_noop(tmp_path):
    src = write(tmp_path, "cards.md", SOURCE)
    run_cleanup([src], TAX, dry_run=False)
    after_first = src.read_text(encoding="utf-8")

    report = run_cleanup([src], TAX, dry_run=False)

    assert report.total_changes == 0
    assert src.read_text(encoding="utf-8") == after_first


def test_missing_file_is_reported_not_fatal(tmp_path):
    report = run_cleanup([tmp_path / "ghost.md"], TAX, dry_run=True)
    assert report.total_changes == 0
    assert any("ghost.md" in w for w in report.warnings)
