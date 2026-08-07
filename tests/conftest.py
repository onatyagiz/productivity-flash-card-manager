from __future__ import annotations

from pathlib import Path

import pytest

from flashcards.anki import AnkiClient, AnkiConnectError
from flashcards.config import Config
from flashcards.taxonomy import ProposedDeck, Taxonomy

FIXTURES = Path(__file__).parent / "fixtures"

VALID_MD = """# Concepts — flashcards

**Q:** What is a Pull Request (PR)?
**A:** A formal request to merge commits from one branch into another.
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:**

**Q:** What is a branch?
**A:** An independent line of work in git.
* **Category:** Git
* **Deck:** Software Engineering
* **Added:** 2026-07-25
* **Imported:** 2026-07-30

**Q:** What is cognitive dissonance?
**A:** Mental discomfort from holding contradictory beliefs,
often resolved by changing one of them.
* **Category:** Cognition
* **Deck:** Psychology
* **Added:** 2026-07-26
* **Imported:**
"""


@pytest.fixture
def valid_md(tmp_path: Path) -> Path:
    p = tmp_path / "cards.md"
    p.write_text(VALID_MD, encoding="utf-8")
    return p


@pytest.fixture
def config() -> Config:
    return Config()


@pytest.fixture
def taxonomy() -> Taxonomy:
    """In-memory taxonomy covering the decks/categories used in fixtures."""
    return Taxonomy(
        categories=["Git", "Cognition", "Data Engineering"],
        approved_decks=["Software Engineering", "Psychology"],
        proposed_decks={"Philosophy": ProposedDeck(added="2026-08-07", by="cursor")},
    )


def taxonomy_toml(
    categories: tuple[str, ...] = ("Cat",),
    approved: tuple[str, ...] = ("Mathematics",),
    proposed: dict[str, tuple[str, str]] | None = None,
) -> str:
    """Render a minimal taxonomy file for tests. proposed maps name -> (added, by)."""
    import json

    lines = [
        "[categories]",
        f"names = {json.dumps(list(categories))}",
        "",
        "[decks]",
        f"approved = {json.dumps(list(approved))}",
        "",
        "[decks.proposed]",
    ]
    for name, (added, by) in (proposed or {}).items():
        lines.append(f'"{name}" = {{ added = "{added}", by = "{by}" }}')
    return "\n".join(lines) + "\n"


class FakeAnkiClient(AnkiClient):
    """In-memory stand-in for AnkiConnect. Records calls; no HTTP."""

    def __init__(self, decks: list[str] | None = None,
                 fail_fronts: set[str] | None = None,
                 duplicate_fronts: set[str] | None = None,
                 unreachable: bool = False):
        super().__init__(url="http://fake")
        self.decks = decks if decks is not None else ["Default"]
        self.fail_fronts = fail_fronts or set()
        self.duplicate_fronts = duplicate_fronts or set()
        self.unreachable = unreachable
        self.added: list[dict] = []
        self.created_decks: list[str] = []
        self.next_id = 1000

    def invoke(self, action, **params):
        raise AssertionError(f"unexpected raw invoke({action!r}) in tests")

    def ping(self):
        if self.unreachable:
            raise AnkiConnectError("Cannot reach AnkiConnect at http://fake")
        return 6

    def deck_names(self):
        return list(self.decks)

    def ensure_deck(self, deck):
        if deck not in self.decks:
            self.decks.append(deck)
            self.created_decks.append(deck)

    def add_note(self, card):
        front = card.question
        if front in self.fail_fronts:
            raise AnkiConnectError("AnkiConnect addNote failed: some model error")
        if front in self.duplicate_fronts:
            raise AnkiConnectError(
                "AnkiConnect addNote failed: cannot create note because it is a duplicate"
            )
        self.next_id += 1
        self.added.append({
            "deck": card.deck,
            "front": front,
            "back": card.answer,
            "tags": [card.category],
        })
        return self.next_id
