"""Minimal AnkiConnect client (API version 6)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

from .logging_setup import logger
from .models import Card
from .validator import normalise_tag

NOTE_MODEL = "Basic"


class AnkiConnectError(Exception):
    pass


class AnkiClient:
    def __init__(self, url: str = "http://127.0.0.1:8765", timeout: float = 10.0):
        self.url = url
        self.timeout = timeout

    def invoke(self, action: str, **params: Any) -> Any:
        payload = {"action": action, "version": 6}
        if params:
            payload["params"] = params
        body = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(
            self.url, data=body, headers={"Content-Type": "application/json"}
        )
        logger.debug("AnkiConnect request: %s", action)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError) as e:
            raise AnkiConnectError(
                f"Cannot reach AnkiConnect at {self.url} — is Anki running "
                f"with the AnkiConnect add-on? ({e})"
            ) from e

        error = data.get("error")
        logger.debug("AnkiConnect response for %s: error=%r", action, error)
        if error is not None:
            raise AnkiConnectError(f"AnkiConnect {action} failed: {error}")
        return data.get("result")

    def ping(self) -> int:
        return self.invoke("version")

    def deck_names(self) -> list[str]:
        return self.invoke("deckNames")

    def ensure_deck(self, deck: str) -> None:
        if deck not in self.deck_names():
            logger.info("Creating deck %r", deck)
            self.invoke("createDeck", deck=deck)

    def add_note(self, card: Card) -> int:
        note = {
            "deckName": card.deck,
            "modelName": NOTE_MODEL,
            "fields": {"Front": card.question, "Back": card.answer},
            "tags": [normalise_tag(card.category)] if card.category else [],
            "options": {"allowDuplicate": False},
        }
        return self.invoke("addNote", note=note)

    def find_duplicate(self, front: str) -> list[int]:
        # Escape double quotes for the Anki search syntax.
        escaped = front.replace('"', '\\"')
        return self.invoke("findNotes", query=f'"Front:{escaped}"')

    def find_cards(self, query: str) -> list[int]:
        return self.invoke("findCards", query=query)

    def cards_info(self, card_ids: list[int]) -> list[dict]:
        # IDs must stay numeric: AnkiConnect returns empty entries for strings.
        return self.invoke("cardsInfo", cards=[int(i) for i in card_ids])

    def notes_info(self, note_ids: list[int]) -> list[dict]:
        # cardsInfo carries no tags; notesInfo does. IDs must stay numeric.
        return self.invoke("notesInfo", notes=[int(i) for i in note_ids])

    def change_deck(self, card_ids: list[int], deck: str) -> None:
        # changeDeck preserves all scheduling state and creates `deck` if
        # missing; one batch per migration.
        self.invoke("changeDeck", cards=[int(i) for i in card_ids], deck=deck)

    def delete_notes(self, note_ids: list[int]) -> None:
        """Delete notes (and their cards + history). Irreversible."""
        self.invoke("deleteNotes", notes=[int(i) for i in note_ids])

    def update_note_fields(self, note_id: int, front: str, back: str) -> None:
        # Rewrites Front/Back on an existing note; scheduling is preserved.
        self.invoke(
            "updateNoteFields",
            note={
                "id": int(note_id),
                "fields": {"Front": front, "Back": back},
            },
        )

    def set_card_flag(self, card_id: int, flag: int) -> None:
        # Documented safe use of setSpecificValueOfCard: flags 0–7.
        self.invoke(
            "setSpecificValueOfCard",
            card=int(card_id),
            keys=["flags"],
            newValues=[int(flag)],
        )
