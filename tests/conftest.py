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
                 unreachable: bool = False,
                 cards: list[dict] | None = None):
        super().__init__(url="http://fake")
        self.decks = decks if decks is not None else ["Default"]
        self.fail_fronts = fail_fronts or set()
        self.duplicate_fronts = duplicate_fronts or set()
        self.unreachable = unreachable
        self.added: list[dict] = []
        self.created_decks: list[str] = []
        self.next_id = 1000
        # Card store for the migration surface. Each entry:
        # {"cardId", "front", "deck", "queue", "type", "tags"}.
        self.cards = cards if cards is not None else []
        self.deck_changes: list[tuple[list[int], str]] = []
        self.field_updates: list[tuple[int, str, str]] = []
        self.flag_updates: list[tuple[int, int]] = []
        self.note_deletions: list[list[int]] = []
        self.notes_info_calls: list[list[int]] = []

    def invoke(self, action, **params):
        raise AssertionError(f"unexpected raw invoke({action!r}) in tests")

    def ping(self):
        if self.unreachable:
            raise AnkiConnectError("Cannot reach AnkiConnect at http://fake")
        return 6

    def deck_names(self):
        self._check_reachable()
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

    def _check_reachable(self):
        if self.unreachable:
            raise AnkiConnectError("Cannot reach AnkiConnect at http://fake")

    def find_cards(self, query):
        """Supports deck:"X" [tag:"t"], flag:N, and -flag:0."""
        import re

        self._check_reachable()
        if query == "-flag:0":
            return [
                c["cardId"] for c in self.cards if c.get("flags", 0) != 0
            ]
        flag_match = re.fullmatch(r"flag:(\d)", query)
        if flag_match:
            flag = int(flag_match.group(1))
            return [
                c["cardId"] for c in self.cards if c.get("flags", 0) == flag
            ]
        match = re.fullmatch(r'deck:"([^"]+)"(?:\s+tag:"([^"]+)")?', query)
        if match is None:
            raise AssertionError(f"FakeAnkiClient cannot parse query {query!r}")
        deck, tag = match.group(1), match.group(2)
        return [
            c["cardId"] for c in self.cards
            if c["deck"] == deck and (tag is None or tag in c.get("tags", []))
        ]

    def cards_info(self, card_ids):
        self._check_reachable()
        by_id = {c["cardId"]: c for c in self.cards}
        return [
            {
                "cardId": c["cardId"],
                "note": int(c.get("note", c["cardId"])),
                "deckName": c["deck"],
                "queue": c["queue"],
                "type": c["type"],
                "flags": int(c.get("flags", 0)),
                "fields": {
                    "Front": {"value": c["front"]},
                    "Back": {"value": c.get("back", "")},
                },
            }
            for i in card_ids
            if (c := by_id.get(int(i))) is not None
        ]

    def notes_info(self, note_ids):
        self._check_reachable()
        ids = [int(i) for i in note_ids]
        self.notes_info_calls.append(ids)
        out = []
        for nid in ids:
            cards = [c for c in self.cards
                     if int(c.get("note", c["cardId"])) == nid]
            if not cards:
                out.append({})
                continue
            first = cards[0]
            out.append({
                "noteId": nid,
                "tags": list(first.get("tags", [])),
                "fields": {
                    "Front": {"value": first["front"]},
                    "Back": {"value": first.get("back", "")},
                },
                "modelName": "Basic",
                "cards": [c["cardId"] for c in cards],
            })
        return out

    def find_duplicate(self, front):
        self._check_reachable()
        return [
            int(c.get("note", c["cardId"]))
            for c in self.cards
            if c["front"] == front
        ]

    def update_note_fields(self, note_id, front, back):
        self._check_reachable()
        nid = int(note_id)
        self.field_updates.append((nid, front, back))
        for c in self.cards:
            if int(c.get("note", c["cardId"])) == nid:
                c["front"] = front
                c["back"] = back

    def delete_notes(self, note_ids):
        self._check_reachable()
        ids = [int(i) for i in note_ids]
        self.note_deletions.append(ids)
        id_set = set(ids)
        self.cards = [
            c for c in self.cards
            if int(c.get("note", c["cardId"])) not in id_set
        ]

    def set_card_flag(self, card_id, flag):
        self._check_reachable()
        cid = int(card_id)
        value = int(flag)
        self.flag_updates.append((cid, value))
        for c in self.cards:
            if c["cardId"] == cid:
                c["flags"] = value

    def change_deck(self, card_ids, deck):
        self._check_reachable()
        self.deck_changes.append(([int(i) for i in card_ids], deck))
        ids = {int(i) for i in card_ids}
        for c in self.cards:
            if c["cardId"] in ids:
                c["deck"] = deck
        self.ensure_deck(deck)
