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
        f"{PROGRAM} review list --json --deck '<deck>'",
        f"{PROGRAM} review replace <<'EOF'",
        f"{PROGRAM} review delete <<'EOF'",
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
    delete = f"{PROGRAM} review delete <<'EOF'"
    clear = f"{PROGRAM} review clear-flag <<'EOF'"
    assert set(bodies) == {replace, delete, clear}
    payload = json.loads("\n".join(bodies[replace]))
    assert isinstance(payload, dict)
    assert set(payload) == {"card_id", "old_front", "cards"}
    assert isinstance(payload["cards"], list) and payload["cards"]
    for draft in payload["cards"]:
        assert set(draft) == {"question", "answer", "deck"}
    deleted = json.loads("\n".join(bodies[delete]))
    assert isinstance(deleted, dict)
    assert set(deleted) == {"card_id", "old_front"}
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
        "Every read and every write of a flagged card goes through flashcards review. Never call AnkiConnect, and never write a flagged card or its block directly.",
        "Ask which deck to review first, showing each deck's count; take only that deck's cards, newest first, then ask again among the decks still holding flagged cards.",
        "End when the person stops, or when no card is left flagged; a card not reached stays flagged.",
        "Apply nothing before the person's OK for this card.",
        "A new card always keeps the original card's Category; never change it.",
        "Adding prerequisites deletes the original card: say so before asking for the OK, and say when no draft keeps the original's question.",
        "No flagged cards.",
    ):
        assert any(rule in line for line in lines), rule


def test_names_the_four_choices_and_the_l1_rules():
    text = _text()
    lines = text.split("\n")
    choices = (
        "1. Replace",
        "2. Add prerequisites",
        "3. Delete",
        "4. Learning session",
        "5. Clear flag",
        "6. Skip",
    )
    at = [lines.index(choice) for choice in choices]
    assert at == sorted(at)
    for sentence in (
        "The person may answer with the number or the name.",
        "After a learning session the other five are offered with the same numbers, 4 left out.",
    ):
        assert sentence in lines, sentence
    assert "(Reminder:" in text
    lowered = text.lower()
    for rule in ("self-contained", "acronym", "one idea", "plain text"):
        assert rule in lowered, rule


def test_frontmatter_names_the_six_choices_and_keeps_one_review_entry():
    meta, _ = _split()
    assert meta["allowed-tools"] == f"Bash({PROGRAM} review:*)"
    description = meta["description"]
    assert ": " not in description
    for choice in (
        "Replace",
        "Add prerequisites",
        "Delete",
        "Learning session",
        "Clear flag",
        "Skip",
    ):
        assert choice in description, choice


def test_start_offers_the_decks_as_a_numbered_menu_and_quotes_the_deck_name():
    text = _text()
    start = text.index("## Start")
    section = text[start : text.index("\n## ", start + 1)]
    assert "`decks`" in section
    lines = text.split("\n")
    assert "<i>. <deck> (<n> card(s))" in text
    quoting = "Pass the deck name to --deck in single quotes, writing each ' in it as '\\''."
    assert any(quoting in line for line in lines), quoting


def test_delete_says_what_it_removes_before_its_command():
    rule = "Delete removes the card and its review history, and nothing replaces it: say so before asking for the OK."
    lines = _text().split("\n")
    at = next(i for i, line in enumerate(lines) if rule in line)
    command = next(i for i, line in enumerate(lines) if line.endswith("review delete <<'EOF'"))
    assert at < command


def test_learning_session_states_the_v12_rule_line():
    rule = (
        "A learning session never changes the flagged card and runs no flashcards review command: "
        "teach the card's concept step by step, check that the person follows before going on, "
        "then offer the other choices for this card."
    )
    assert rule in _text().split("\n")


def test_old_wording_is_gone():
    text = _text()
    for old in (
        "four choices",
        "End after the last card",
        "never edit the notes file directly",
        "applied, cleared or skipped",
    ):
        assert old not in text, old
    assert "applied, deleted, cleared or skipped" in text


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


def _section(heading: str) -> str:
    text = _text()
    start = text.index(f"\n{heading}\n") + 1
    end = text.find("\n## ", start + 1)
    return text[start:] if end == -1 else text[start:end]


def test_start_passes_the_deck_name_exactly_as_listed():
    line = (
        "Pass the deck name to --deck exactly as the decks list gives it, whatever the person typed: "
        "a number, or the name in any case, stands for that listed name."
    )
    lines = _section("## Start").split("\n")
    command = lines.index(f"{PROGRAM} review list --json --deck '<deck>'")
    assert line in lines
    assert lines.index(line) < command


def test_learning_session_runs_no_review_command_and_leaves_concept_cards_to_the_standing_instruction():
    section = _section("## Learning session")
    for sentence in (
        "Run no flashcards review command, and change nothing on the flagged card, in Anki or in the notes file.",
        "A concept question the person asks may add a concept card as their standing instruction says; that is a new pending block, never this card.",
    ):
        assert sentence in section, sentence
    assert "Run no command" not in _text()


def test_end_lists_again_and_shows_the_deck_menu_again():
    lines = _section("## End").split("\n")
    command = lines.index(f"{PROGRAM} review list --json")
    count_zero = next(i for i, line in enumerate(lines) if "With `count` 0, say `No flagged cards.` and end." in line)
    assert "<i>. <deck> (<n> card(s))" in lines[count_zero]
    end_line = lines.index(
        "End when the person stops, or when no card is left flagged; a card not reached stays flagged."
    )
    assert command < count_zero < end_line


def test_every_command_path_sits_in_a_fenced_block():
    fenced = {line for line, command in _fenced_lines() if command is None}
    body = _text().split("\n---\n", 1)[1]
    for line in body.split("\n"):
        if PROGRAM in line:
            assert line in fenced, line
