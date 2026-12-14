"""The flashcard-review-flagged skill file (F-008-F2): read as text, no YAML library."""

import json
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "flashcard-review-flagged" / "SKILL.md"
PROGRAM = "/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards"

TRIGGER_PHRASES = [
    "review my flagged cards",
    "review flagged flashcards",
    "go through my flagged Anki cards",
    "fix the flagged cards",
    "flashcard review session",
]


def _text() -> str:
    return SKILL.read_text(encoding="utf-8")


def _split() -> tuple[dict[str, str], str]:
    lines = _text().split("\n")
    assert lines[0] == "---"
    end = lines.index("---", 1)
    meta = {}
    for line in lines[1:end]:
        key, _, value = line.partition(": ")
        meta[key] = value
    return meta, "\n".join(lines[end + 1 :])


def _fenced_lines() -> list[tuple[str, str | None]]:
    """Every line inside a fenced block, with the command a heredoc body belongs to (or None)."""
    out: list[tuple[str, str | None]] = []
    in_fence = False
    command = None
    for line in _text().split("\n"):
        if line.startswith("```"):
            in_fence = not in_fence
            command = None
            continue
        if not in_fence:
            continue
        if command is not None:
            out.append((line, command))
            if line == "EOF":
                command = None
        else:
            out.append((line, None))
            if line.endswith("<<'EOF'"):
                command = line
    return out


def test_frontmatter_names_the_skill_and_lists_the_v1_trigger_phrases():
    meta, _ = _split()
    assert list(meta) == ["name", "description", "allowed-tools"]
    assert meta["name"] == "flashcard-review-flagged"
    for phrase in TRIGGER_PHRASES:
        assert phrase in meta["description"]


def test_allowed_tools_pre_approve_only_flashcards_review():
    meta, _ = _split()
    entries = re.findall(r"Bash\([^)]*\)", meta["allowed-tools"])
    assert entries
    assert " ".join(entries) == meta["allowed-tools"]
    pattern = re.compile(
        re.escape(f"Bash({PROGRAM} review")
        + r"(?: (?:list|replace|clear-flag))?(?::\*| \*)\)"
    )
    for entry in entries:
        assert pattern.fullmatch(entry), entry


def test_every_command_is_a_flashcards_review_command_by_absolute_path():
    allowed = {
        f"{PROGRAM} review list --json",
        f"{PROGRAM} review replace <<'EOF'",
        f"{PROGRAM} review clear-flag <<'EOF'",
    }
    lines = [line for line, command in _fenced_lines() if command is None and line.strip()]
    for line in lines:
        assert line in allowed or line == "EOF", line
    for command in allowed:
        assert command in lines
    for following in re.findall(r"flashcards\s+(\w+)", _text()):
        assert following == "review", following


def test_review_writes_pass_one_json_object_without_category():
    bodies: dict[str, list[str]] = {}
    for line, command in _fenced_lines():
        if command is not None and line != "EOF":
            bodies.setdefault(command, []).append(line)
    replace = f"{PROGRAM} review replace <<'EOF'"
    clear = f"{PROGRAM} review clear-flag <<'EOF'"
    assert set(bodies) == {replace, clear}
    payload = json.loads("\n".join(bodies[replace]))
    assert isinstance(payload, dict)
    assert set(payload) == {"card_id", "old_front", "cards"}
    assert isinstance(payload["cards"], list) and payload["cards"]
    for draft in payload["cards"]:
        assert set(draft) == {"question", "answer", "deck"}
    cleared = json.loads("\n".join(bodies[clear]))
    assert set(cleared) == {"card_id"}
    assert '"category"' not in _text().lower()


def test_names_no_ankiconnect_address_or_action():
    text = _text()
    for banned in (
        "8765",
        "127.0.0.1",
        "addNote",
        "updateNoteFields",
        "deleteNotes",
        "setSpecificValueOfCard",
        "changeDeck",
    ):
        assert banned not in text, banned


def test_states_the_rule_lines_of_v1_v4_and_v6_as_written():
    lines = _text().split("\n")
    for rule in (
        "Run only when the person asks for it in their own message, never on your own initiative.",
        "Every read and every write goes through flashcards review. Never call AnkiConnect, and never edit the notes file directly.",
        "Apply nothing before the person's OK for this card.",
        "A new card always keeps the original card's Category; never change it.",
        "Adding prerequisites deletes the original card: say so before asking for the OK, and say when no draft keeps the original's question.",
        "No flagged cards.",
    ):
        assert any(rule in line for line in lines), rule


def test_names_the_four_choices_and_the_l1_rules():
    text = _text()
    for choice in ("Replace", "Add prerequisites", "Clear flag", "Skip", "(Reminder:"):
        assert choice in text, choice
    lowered = text.lower()
    for rule in ("self-contained", "acronym", "one idea", "plain text"):
        assert rule in lowered, rule


def test_a_split_is_a_replace_with_several_drafts():
    meta, body = _split()
    assert "A split is a Replace with several drafts; a Replace with one draft is a rewrite." in body
    description = meta["description"]
    for choice in ("Replace", "Add prerequisites", "Clear flag", "Skip"):
        assert choice in description, choice
    phrase = "Replace (one new card, or several to split it)"
    assert description.lower().count("split") == description.count(phrase)


def test_replace_says_the_original_and_its_review_history_will_be_deleted():
    sentence = "Before asking for the OK on a Replace, say that the original card will be deleted, with its review history."
    lines = _text().split("\n")
    assert sentence in _text()
    at = next(i for i, line in enumerate(lines) if sentence in line)
    heading = lines.index("## Replace and Add prerequisites")
    command = next(i for i, line in enumerate(lines) if line.endswith("review replace <<'EOF'"))
    assert heading < at < command
