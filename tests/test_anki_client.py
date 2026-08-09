"""AnkiClient migration surface: find_cards / cards_info / change_deck."""

from __future__ import annotations

import pytest

from flashcards.anki import AnkiClient, AnkiConnectError

from conftest import FakeAnkiClient


class RecordingClient(AnkiClient):
    """Captures invoke() calls instead of talking HTTP."""

    def __init__(self, result=None):
        super().__init__(url="http://fake")
        self.calls: list[tuple[str, dict]] = []
        self.result = result

    def invoke(self, action, **params):
        self.calls.append((action, params))
        return self.result


def test_find_cards_sends_query():
    client = RecordingClient(result=[1785536624187])
    assert client.find_cards('deck:"Software Engineering"') == [1785536624187]
    assert client.calls == [
        ("findCards", {"query": 'deck:"Software Engineering"'}),
    ]


def test_cards_info_keeps_ids_numeric():
    # AnkiConnect silently returns empty data for string IDs — the request
    # must carry the IDs as integers.
    client = RecordingClient(result=[{"cardId": 11}, {"cardId": 22}])
    client.cards_info([11, 22])
    action, params = client.calls[0]
    assert action == "cardsInfo"
    assert params == {"cards": [11, 22]}
    assert all(isinstance(i, int) for i in params["cards"])


def test_change_deck_sends_one_batch():
    client = RecordingClient()
    client.change_deck([11, 22], "AI/ML")
    assert client.calls == [
        ("changeDeck", {"cards": [11, 22], "deck": "AI/ML"}),
    ]
    assert all(isinstance(i, int) for i in client.calls[0][1]["cards"])


SE_CARDS = [
    {"cardId": 1, "front": "What is a branch?", "deck": "Software Engineering",
     "queue": 2, "type": 2, "tags": ["Git"]},
    {"cardId": 2, "front": "What is Docker?", "deck": "Software Engineering",
     "queue": 0, "type": 0, "tags": ["DevOps"]},
    {"cardId": 3, "front": "What is cognitive dissonance?", "deck": "Psychology",
     "queue": 1, "type": 1, "tags": ["Cognition"]},
]


def fake_with_cards():
    return FakeAnkiClient(
        decks=["Software Engineering", "Psychology"],
        cards=[dict(c) for c in SE_CARDS],
    )


def test_fake_find_cards_filters_by_deck():
    client = fake_with_cards()
    assert client.find_cards('deck:"Software Engineering"') == [1, 2]
    assert client.find_cards('deck:"Psychology"') == [3]
    assert client.find_cards('deck:"Empty Deck"') == []


def test_fake_find_cards_filters_by_deck_and_tag():
    client = fake_with_cards()
    assert client.find_cards('deck:"Software Engineering" tag:"Git"') == [1]


def test_fake_cards_info_shape_matches_ankiconnect():
    client = fake_with_cards()
    infos = client.cards_info([1])
    assert infos == [{
        "cardId": 1,
        "deckName": "Software Engineering",
        "queue": 2,
        "type": 2,
        "fields": {"Front": {"value": "What is a branch?"}},
    }]


def test_fake_change_deck_moves_and_records():
    client = fake_with_cards()
    client.change_deck([1, 2], "AI/ML")
    assert client.deck_changes == [([1, 2], "AI/ML")]
    assert client.find_cards('deck:"AI/ML"') == [1, 2]
    assert client.find_cards('deck:"Software Engineering"') == []
    # changeDeck creates the target deck if it does not exist yet.
    assert "AI/ML" in client.deck_names()


def test_fake_unreachable_raises_everywhere():
    client = FakeAnkiClient(unreachable=True)
    with pytest.raises(AnkiConnectError):
        client.find_cards('deck:"X"')
    with pytest.raises(AnkiConnectError):
        client.cards_info([1])
    with pytest.raises(AnkiConnectError):
        client.change_deck([1], "X")
