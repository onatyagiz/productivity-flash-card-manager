from __future__ import annotations

import pytest

from flashcards.parser import parse_file
from flashcards.sync import run_sync

from conftest import FakeAnkiClient


def test_no_pending_cards_is_noop(tmp_path, config, taxonomy):
    p = tmp_path / "done.md"
    p.write_text(
        "**Q:** q1\n**A:** a1\n"
        "* **Category:** Git\n* **Deck:** Software Engineering\n"
        "* **Added:** 2026-01-01\n* **Imported:** 2026-01-02\n",
        encoding="utf-8",
    )
    client = FakeAnkiClient()
    result = run_sync(p, config, client, taxonomy)
    assert result.pending == 0
    assert result.added == 0
    assert client.added == []


def test_pending_cards_added_with_fields(valid_md, config, taxonomy):
    client = FakeAnkiClient()
    result = run_sync(valid_md, config, client, taxonomy)
    assert result.pending == 2
    assert result.added == 2
    fronts = [n["front"] for n in client.added]
    assert "What is a Pull Request (PR)?" in fronts
    assert "What is cognitive dissonance?" in fronts
    pr = next(n for n in client.added if "Pull Request" in n["front"])
    assert pr["deck"] == "Software Engineering"
    assert pr["tags"] == ["Git"]
    assert pr["back"].startswith("A formal request")


def test_creates_missing_allowlisted_deck(valid_md, config, taxonomy):
    client = FakeAnkiClient(decks=["Default"])
    run_sync(valid_md, config, client, taxonomy)
    assert "Software Engineering" in client.created_decks
    assert "Psychology" in client.created_decks


def test_unknown_deck_is_skipped_others_still_sync(tmp_path, config, taxonomy):
    p = tmp_path / "mixed.md"
    p.write_text(
        "**Q:** good card?\n**A:** yes\n"
        "* **Category:** Git\n* **Deck:** Software Engineering\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n"
        "\n"
        "**Q:** bad card?\n**A:** no\n"
        "* **Category:** Git\n* **Deck:** Cooking\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n",
        encoding="utf-8",
    )
    client = FakeAnkiClient()
    result = run_sync(p, config, client, taxonomy, today="2026-08-04")
    assert result.added == 1
    assert result.skipped_invalid == 1
    assert result.failed == 0
    fronts = [n["front"] for n in client.added]
    assert fronts == ["good card?"]
    cards, _, _ = parse_file(p)
    good = next(c for c in cards if c.question == "good card?")
    bad = next(c for c in cards if c.question == "bad card?")
    assert good.imported == "2026-08-04"
    assert bad.is_pending  # left for a later fix


def test_all_invalid_pending_imports_nothing(tmp_path, config, taxonomy):
    p = tmp_path / "bad-deck.md"
    p.write_text(
        "**Q:** q1\n**A:** a1\n"
        "* **Category:** Git\n* **Deck:** Cooking\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n",
        encoding="utf-8",
    )
    client = FakeAnkiClient()
    result = run_sync(p, config, client, taxonomy)
    assert result.added == 0
    assert result.skipped_invalid == 1
    assert client.added == []
    assert "* **Imported:**\n" in p.read_text(encoding="utf-8")


def test_skip_reasons_written_to_log_file(tmp_path, config, taxonomy):
    from flashcards.logging_setup import setup_logging

    log_path = tmp_path / "fc.log"
    setup_logging(log_file=str(log_path))
    p = tmp_path / "bad.md"
    p.write_text(
        "**Q:** missing deck?\n**A:** a\n"
        "* **Category:** Git\n* **Deck:**\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n",
        encoding="utf-8",
    )
    result = run_sync(p, config, FakeAnkiClient(), taxonomy)
    assert result.skipped_invalid == 1
    for handler in __import__("flashcards.logging_setup", fromlist=["logger"]).logger.handlers:
        handler.flush()
    text = log_path.read_text(encoding="utf-8")
    assert "SKIP line" in text
    assert "missing Deck" in text
    assert "missing deck?" in text
    setup_logging()  # reset handlers


def test_dry_run_no_adds_no_writes(valid_md, config, taxonomy):
    before = valid_md.read_text(encoding="utf-8")
    client = FakeAnkiClient()
    result = run_sync(valid_md, config, client, taxonomy, dry_run=True)
    assert result.pending == 2
    assert result.added == 0
    assert client.added == []
    assert valid_md.read_text(encoding="utf-8") == before


def test_anki_unreachable_no_file_write(valid_md, config, taxonomy):
    before = valid_md.read_text(encoding="utf-8")
    client = FakeAnkiClient(unreachable=True)
    from flashcards.anki import AnkiConnectError
    with pytest.raises(AnkiConnectError):
        run_sync(valid_md, config, client, taxonomy)
    assert valid_md.read_text(encoding="utf-8") == before


def test_partial_failure_marks_only_successes(valid_md, config, taxonomy):
    client = FakeAnkiClient(fail_fronts={"What is cognitive dissonance?"})
    result = run_sync(valid_md, config, client, taxonomy, today="2026-07-31")
    assert result.added == 1
    assert result.failed == 1
    text = valid_md.read_text(encoding="utf-8")
    # PR card marked; dissonance card still pending.
    cards, _, _ = parse_file(valid_md)
    pr = next(c for c in cards if "Pull Request" in c.question)
    dissonance = next(c for c in cards if "dissonance" in c.question)
    assert pr.imported == "2026-07-31"
    assert dissonance.is_pending
    assert text.count("2026-07-31") == 1


def test_second_sync_is_idempotent(valid_md, config, taxonomy):
    client = FakeAnkiClient()
    first = run_sync(valid_md, config, client, taxonomy, today="2026-07-31")
    assert first.added == 2
    client2 = FakeAnkiClient()
    second = run_sync(valid_md, config, client2, taxonomy, today="2026-08-01")
    assert second.pending == 0
    assert client2.added == []


# ------------------------------------------------------------- held cards

HELD_MD = (
    "**Q:** good card?\n**A:** yes\n"
    "* **Category:** Git\n* **Deck:** Software Engineering\n"
    "* **Added:** 2026-01-01\n* **Imported:**\n"
    "\n"
    "**Q:** held card?\n**A:** waiting\n"
    "* **Category:** Git\n* **Deck:** Philosophy\n"
    "* **Added:** 2026-01-01\n* **Imported:**\n"
)


def test_proposed_deck_card_held_back(tmp_path, config, taxonomy):
    p = tmp_path / "held.md"
    p.write_text(HELD_MD, encoding="utf-8")
    client = FakeAnkiClient()
    result = run_sync(p, config, client, taxonomy, today="2026-08-07")
    assert result.added == 1
    assert result.held == 1
    assert result.skipped_invalid == 0
    fronts = [n["front"] for n in client.added]
    assert fronts == ["good card?"]
    assert "Philosophy" not in client.decks  # held deck never created
    cards, _, _ = parse_file(p)
    held = next(c for c in cards if c.question == "held card?")
    assert held.is_pending  # left unmarked until the deck is promoted


def test_held_summary_and_loud_report(tmp_path, config, taxonomy, caplog):
    import logging

    p = tmp_path / "held.md"
    p.write_text(HELD_MD, encoding="utf-8")
    with caplog.at_level(logging.WARNING, logger="flashcards"):
        result = run_sync(p, config, FakeAnkiClient(), taxonomy, today="2026-08-07")
    assert "held=1" in result.summary()
    text = caplog.text
    assert "HELD" in text
    assert "held card?" in text
    assert "Philosophy" in text
    assert "cursor" in text  # proposing agent named in the report


def test_only_held_cards_imports_nothing(tmp_path, config, taxonomy):
    p = tmp_path / "only-held.md"
    p.write_text(
        "**Q:** held card?\n**A:** waiting\n"
        "* **Category:** Git\n* **Deck:** Philosophy\n"
        "* **Added:** 2026-01-01\n* **Imported:**\n",
        encoding="utf-8",
    )
    client = FakeAnkiClient()
    result = run_sync(p, config, client, taxonomy)
    assert result.held == 1
    assert result.added == 0
    assert client.added == []
    assert "* **Imported:**\n" in p.read_text(encoding="utf-8")


def test_duplicate_in_anki_skipped_and_marked(valid_md, config, taxonomy):
    client = FakeAnkiClient(duplicate_fronts={"What is a Pull Request (PR)?"})
    result = run_sync(valid_md, config, client, taxonomy, today="2026-07-31")
    assert result.added == 1      # dissonance card
    assert result.skipped == 1    # PR card already in Anki
    assert result.failed == 0
    cards, _, _ = parse_file(valid_md)
    pr = next(c for c in cards if "Pull Request" in c.question)
    assert pr.imported == "2026-07-31"
