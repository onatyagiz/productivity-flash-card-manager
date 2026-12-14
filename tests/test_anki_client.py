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


def test_notes_info_keeps_ids_numeric():
    client = RecordingClient(result=[{"noteId": 101}, {"noteId": 102}])
    client.notes_info(["101", 102])
    assert client.calls == [("notesInfo", {"notes": [101, 102]})]


def test_fake_notes_info_shape_matches_ankiconnect():
    import pytest

    from conftest import FakeAnkiClient

    fake = FakeAnkiClient(cards=[
        {"cardId": 1, "note": 101, "front": "Q", "back": "A", "deck": "D",
         "queue": 2, "type": 2, "tags": ["Git", "leech"]},
        {"cardId": 2, "front": "Q2", "deck": "D", "queue": 2, "type": 2},
    ])
    info = fake.notes_info([101, 2, 999])
    assert info[0] == {
        "noteId": 101,
        "tags": ["Git", "leech"],
        "fields": {"Front": {"value": "Q"}, "Back": {"value": "A"}},
        "modelName": "Basic",
        "cards": [1],
    }
    assert info[1]["noteId"] == 2 and info[1]["tags"] == []
    assert info[2] == {}
    assert fake.notes_info_calls == [[101, 2, 999]]
    fake.unreachable = True
    with pytest.raises(AnkiConnectError):
        fake.notes_info([101])


def test_change_deck_sends_one_batch():
    client = RecordingClient()
    client.change_deck([11, 22], "AI/ML")
    assert client.calls == [
        ("changeDeck", {"cards": [11, 22], "deck": "AI/ML"}),
    ]
    assert all(isinstance(i, int) for i in client.calls[0][1]["cards"])


def test_update_note_fields_keeps_id_numeric():
    client = RecordingClient()
    client.update_note_fields(1514547547030, "new Q", "new A")
    assert client.calls == [
        ("updateNoteFields", {
            "note": {
                "id": 1514547547030,
                "fields": {"Front": "new Q", "Back": "new A"},
            },
        }),
    ]
    assert isinstance(client.calls[0][1]["note"]["id"], int)


def test_delete_notes_sends_numeric_ids():
    client = RecordingClient()
    client.delete_notes([1514547547030, 1514547547031])
    assert client.calls == [
        ("deleteNotes", {"notes": [1514547547030, 1514547547031]}),
    ]
    assert all(isinstance(i, int) for i in client.calls[0][1]["notes"])


def test_set_card_flag_sends_numeric_card_and_value():
    client = RecordingClient()
    client.set_card_flag(1498938915662, 0)
    assert client.calls == [
        ("setSpecificValueOfCard", {
            "card": 1498938915662,
            "keys": ["flags"],
            "newValues": [0],
        }),
    ]
    assert isinstance(client.calls[0][1]["card"], int)
    assert isinstance(client.calls[0][1]["newValues"][0], int)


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
        "note": 1,
        "deckName": "Software Engineering",
        "queue": 2,
        "type": 2,
        "flags": 0,
        "fields": {
            "Front": {"value": "What is a branch?"},
            "Back": {"value": ""},
        },
    }]


def test_fake_find_cards_filters_by_flag():
    client = FakeAnkiClient(cards=[
        {"cardId": 1, "front": "red", "deck": "D", "queue": 2, "type": 2,
         "flags": 1, "note": 10, "back": "a"},
        {"cardId": 2, "front": "clear", "deck": "D", "queue": 2, "type": 2,
         "flags": 0, "note": 20, "back": "b"},
        {"cardId": 3, "front": "green", "deck": "D", "queue": 0, "type": 0,
         "flags": 3, "note": 30, "back": "c"},
    ])
    assert client.find_cards("flag:1") == [1]
    assert client.find_cards("-flag:0") == [1, 3]
    assert client.find_cards("flag:3") == [3]


def test_fake_update_note_fields_and_set_flag():
    client = fake_with_cards()
    client.update_note_fields(1, "rewritten Q", "rewritten A")
    client.set_card_flag(1, 0)
    info = client.cards_info([1])[0]
    assert info["fields"]["Front"]["value"] == "rewritten Q"
    assert info["fields"]["Back"]["value"] == "rewritten A"
    assert info["flags"] == 0
    assert client.field_updates == [(1, "rewritten Q", "rewritten A")]
    assert client.flag_updates == [(1, 0)]


def test_fake_change_deck_moves_and_records():
    client = fake_with_cards()
    client.change_deck([1, 2], "AI/ML")
    assert client.deck_changes == [([1, 2], "AI/ML")]
    assert client.find_cards('deck:"AI/ML"') == [1, 2]
    assert client.find_cards('deck:"Software Engineering"') == []
    # changeDeck creates the target deck if it does not exist yet.
    assert "AI/ML" in client.deck_names()


def test_fake_delete_notes_removes_cards_and_records():
    client = fake_with_cards()
    client.delete_notes([1])
    assert client.note_deletions == [[1]]
    assert client.cards_info([1]) == []
    assert client.find_duplicate("What is a branch?") == []
    # Other notes untouched.
    assert client.cards_info([2])[0]["fields"]["Front"]["value"] == "What is Docker?"


def test_fake_unreachable_raises_everywhere():
    client = FakeAnkiClient(unreachable=True)
    with pytest.raises(AnkiConnectError):
        client.find_cards('deck:"X"')
    with pytest.raises(AnkiConnectError):
        client.cards_info([1])
    with pytest.raises(AnkiConnectError):
        client.change_deck([1], "X")
    with pytest.raises(AnkiConnectError):
        client.update_note_fields(1, "q", "a")
    with pytest.raises(AnkiConnectError):
        client.set_card_flag(1, 0)
    with pytest.raises(AnkiConnectError):
        client.delete_notes([1])
