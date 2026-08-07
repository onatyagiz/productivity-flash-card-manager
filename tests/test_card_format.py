from __future__ import annotations

import json

import pytest

from flashcards import card_format
from flashcards.card_format import (
    CardFormatError,
    available_formats,
    load_format,
)
from flashcards.parser import META_RE


def test_default_format_loads():
    fmt = load_format()
    assert fmt.name == "default"
    assert fmt.field_keys == ("Category", "Deck", "Added", "Imported")


def test_default_format_is_discoverable():
    assert "default" in available_formats()


def test_unknown_format_names_the_alternatives():
    with pytest.raises(CardFormatError) as exc:
        load_format("nope")
    assert "default" in str(exc.value)


@pytest.mark.parametrize("name", ["", "../secrets", "a/b", ".hidden"])
def test_rejects_names_that_escape_the_formats_directory(name):
    with pytest.raises(CardFormatError):
        load_format(name)


def test_templates_are_lines_the_parser_can_read():
    """The spec and the parser must agree on both syntax and field names, or
    reformat would insert lines the parser then flags as unrecognised."""
    for field in load_format().fields:
        match = META_RE.match(field.template)
        assert match is not None, f"parser cannot read {field.template!r}"
        assert match.group(1) == field.key


def test_field_presence_ignores_the_value():
    deck = next(f for f in load_format().fields if f.key == "Deck")
    assert deck.present_in(["* **Deck:**"])
    assert deck.present_in(["* **Deck:** Software Engineering"])
    assert not deck.present_in(["* **Category:** Git"])


def write_format(tmp_path, monkeypatch, payload) -> None:
    (tmp_path / "custom.json").write_text(
        payload if isinstance(payload, str) else json.dumps(payload),
        encoding="utf-8",
    )
    monkeypatch.setattr(card_format, "FORMATS_DIR", tmp_path)


@pytest.mark.parametrize("payload", [
    "{ not json",
    [],
    {"fields": []},
    {"fields": [{"template": "* **X:**"}]},
    {"fields": [{"key": "X"}]},
    {"fields": [{"key": "X", "template": "* **X:**"},
                {"key": "X", "template": "* **X:**"}]},
])
def test_malformed_specs_are_rejected(tmp_path, monkeypatch, payload):
    write_format(tmp_path, monkeypatch, payload)
    with pytest.raises(CardFormatError):
        load_format("custom")


def test_a_second_format_can_be_added_as_a_file(tmp_path, monkeypatch):
    write_format(tmp_path, monkeypatch, {
        "name": "minimal",
        "version": 2,
        "fields": [{"key": "Imported", "template": "* **Imported:**"}],
    })
    fmt = load_format("custom")
    assert fmt.name == "minimal"
    assert fmt.version == 2
    assert fmt.field_keys == ("Imported",)
