"""The `flashcards migrate FROM TO [--category] [--apply]` CLI command.

Dry-run by default; --apply moves the Anki cards (one changeDeck batch),
rewrites the Markdown Deck: lines, and commits the personal repo.
"""

from __future__ import annotations

from pathlib import Path

import pytest

import flashcards.cli as cli
from flashcards.cli import main
from flashcards.config import Config, save_config

from conftest import FakeAnkiClient, taxonomy_toml

SOURCE = """# cards

**Q:** What is a branch?
**A:** An independent line of work in git.
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:** 2026-07-30

**Q:** What is Docker?
**A:** A container runtime.
* **Category:** DevOps
* **Deck:** Software Engineering
* **Added:** 2026-08-01
* **Imported:**

**Q:** What is cognitive dissonance?
**A:** Mental discomfort from contradictory beliefs.
* **Category:** Cognition
* **Deck:** Psychology
* **Added:** 2026-07-26
* **Imported:** 2026-07-30
"""

ANKI_CARDS = [
    {"cardId": 1, "front": "What is a branch?", "deck": "Software Engineering",
     "queue": 2, "type": 2, "tags": ["Git"]},
    {"cardId": 3, "front": "What is cognitive dissonance?", "deck": "Psychology",
     "queue": 2, "type": 2, "tags": ["Cognition"]},
]


@pytest.fixture
def env(tmp_path, monkeypatch):
    """Config + source + taxonomy in tmp_path; fake client; repo recorders."""
    source = tmp_path / "cards.md"
    source.write_text(SOURCE, encoding="utf-8")
    taxonomy = tmp_path / "taxonomy.toml"
    taxonomy.write_text(taxonomy_toml(
        categories=("Git", "DevOps", "Cognition"),
        approved=("Software Engineering", "Psychology", "AI/ML"),
        proposed={"Philosophy": ("2026-08-07", "cursor")},
    ), encoding="utf-8")
    config = tmp_path / "config.toml"
    save_config(Config(
        source_file=str(source),
        taxonomy_file=str(taxonomy),
        log_file=str(tmp_path / "test.log"),
    ), config)

    client = FakeAnkiClient(
        decks=["Software Engineering", "Psychology"],
        cards=[dict(c) for c in ANKI_CARDS],
    )
    pulls, commits = [], []
    monkeypatch.setattr(cli, "AnkiClient", lambda url: client)
    monkeypatch.setattr(cli, "pull_if_repo", lambda d: pulls.append(d))
    monkeypatch.setattr(cli, "commit_and_push_if_repo",
                        lambda d, msg: commits.append((d, msg)))

    class Env:
        pass

    e = Env()
    e.config, e.source, e.client, e.pulls, e.commits = \
        config, source, client, pulls, commits
    return e


def run(env, *argv):
    return main(["migrate", *argv, "--config", str(env.config)])


def test_dry_run_is_default_and_changes_nothing(env, capsys):
    before = env.source.read_text(encoding="utf-8")
    assert run(env, "Software Engineering", "AI/ML") == 0
    out = capsys.readouterr().out
    assert "--apply" in out                      # the hint
    assert "1 " in out and "2 " in out           # 1 move, 2 rewrites
    assert env.client.deck_changes == []
    assert env.source.read_text(encoding="utf-8") == before
    assert env.commits == []
    assert env.pulls  # pulled before parsing even on a dry run


def test_apply_moves_rewrites_and_commits(env, capsys):
    assert run(env, "Software Engineering", "AI/ML", "--apply") == 0
    # One changeDeck batch for the matched Anki card.
    assert env.client.deck_changes == [([1], "AI/ML")]
    text = env.source.read_text(encoding="utf-8")
    # Both the imported and the pending card were rewritten...
    assert text.count("* **Deck:** AI/ML") == 2
    assert "* **Deck:** Software Engineering" not in text
    # ...and the unrelated deck was untouched.
    assert "* **Deck:** Psychology" in text
    assert len(env.commits) == 1
    assert "migrate" in env.commits[0][1]
    assert "AI/ML" in env.commits[0][1]


def test_category_filter_narrows_selection(env):
    assert run(env, "Software Engineering", "AI/ML",
               "--category", "DevOps", "--apply") == 0
    text = env.source.read_text(encoding="utf-8")
    # Only the pending DevOps card was rewritten; no Anki card carries the
    # DevOps tag, so no move happened.
    assert text.count("* **Deck:** AI/ML") == 1
    assert env.client.deck_changes == []


def test_unapproved_target_is_user_error(env):
    before = env.source.read_text(encoding="utf-8")
    assert run(env, "Software Engineering", "Nope") == 2
    assert run(env, "Software Engineering", "Philosophy") == 2
    assert env.client.deck_changes == []
    assert env.source.read_text(encoding="utf-8") == before


def test_same_deck_is_user_error(env):
    assert run(env, "Psychology", "Psychology") == 2


def test_unreachable_anki_exits_1(env):
    env.client.unreachable = True
    assert run(env, "Software Engineering", "AI/ML") == 1
