"""Flagged-card review: join Anki flags to Markdown and replace cards.

Stage 1 is manual Q/A editing. Splits, prereqs, and LLM proposals are stage 2.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from .anki import AnkiClient
from .deck_migration import QUEUE_LABELS
from .models import Card
from .validator import normalise_tag
from .writeback import append_cards, delete_block, write_file_atomic

FLAG_QUERY = "-flag:0"


class ReviewError(Exception):
    """User-fixable problem with a review request."""


@dataclass
class FlaggedCard:
    card_id: int
    note_id: int
    flag: int
    question: str
    answer: str
    deck: str
    queue: int
    in_markdown: bool
    category: str = ""

    @property
    def queue_label(self) -> str:
        return QUEUE_LABELS.get(self.queue, "other")

    def to_dict(self) -> dict:
        return {
            "card_id": self.card_id,
            "note_id": self.note_id,
            "flag": self.flag,
            "question": self.question,
            "answer": self.answer,
            "deck": self.deck,
            "queue": self.queue,
            "queue_label": self.queue_label,
            "in_markdown": self.in_markdown,
            "category": self.category,
        }


@dataclass
class RewriteResult:
    note_id: int
    in_markdown: bool
    question: str


def _field(info: dict, name: str) -> str:
    fields = info.get("fields") or {}
    value = fields.get(name) or {}
    if isinstance(value, dict):
        return str(value.get("value", ""))
    return str(value)


def list_flagged(md_cards: list[Card], anki_infos: list[dict]) -> list[FlaggedCard]:
    """Join Anki flagged cards to Markdown blocks on the Front / question."""
    by_question = {c.question: c for c in md_cards}
    rows: list[FlaggedCard] = []
    for info in anki_infos:
        front = _field(info, "Front")
        md = by_question.get(front)
        rows.append(FlaggedCard(
            card_id=int(info["cardId"]),
            note_id=int(info.get("note") or 0),
            flag=int(info.get("flags") or 0),
            question=md.question if md is not None else front,
            answer=md.answer if md is not None else _field(info, "Back"),
            deck=str(info.get("deckName") or (md.deck if md else "")),
            queue=int(info.get("queue") or 0),
            in_markdown=md is not None,
            category=md.category if md is not None else "",
        ))
    return rows


def category_from_tags(tags: list[str], categories) -> str:
    """The one taxonomy category a note's tags name, ignoring case; else ""."""
    tag_keys = {str(t).casefold() for t in tags}
    matches = [c for c in categories
               if normalise_tag(c).casefold() in tag_keys]
    return matches[0] if len(matches) == 1 else ""


def fetch_flagged(
    client: AnkiClient, md_cards: list[Card], categories=(),
) -> list[FlaggedCard]:
    ids = client.find_cards(FLAG_QUERY)
    if not ids:
        return []
    rows = list_flagged(md_cards, client.cards_info(ids))
    orphans = [r for r in rows if not r.in_markdown]
    if orphans:
        infos = client.notes_info(sorted({r.note_id for r in orphans}))
        tags_by_note = {
            int(i["noteId"]): i.get("tags") or [] for i in infos if i
        }
        for r in orphans:
            r.category = category_from_tags(
                tags_by_note.get(r.note_id, []), categories)
    return rows


def _resolve_note_id(client: AnkiClient, old_front: str) -> int:
    note_ids = client.find_duplicate(old_front)
    if not note_ids:
        raise ReviewError(
            f"No Anki note with Front {old_front!r} — resolve before rewriting."
        )
    if len(note_ids) > 1:
        raise ReviewError(
            f"Front {old_front!r} matches {len(note_ids)} Anki notes; "
            "refusing to guess."
        )
    return int(note_ids[0])


def rewrite_card(
    md_cards: list[Card],
    lines: list[str],
    client: AnkiClient,
    path: Path,
    *,
    card_id: int,
    old_front: str,
    question: str,
    answer: str,
    added: str | None = None,
    categories=(),
) -> tuple[RewriteResult, list[str]]:
    """Save a rewrite as a replace: the block out, one new block in, note deleted.

    Resolves the note id from ``old_front`` (R5) before writing anything.
    """
    for key, value in (("question", question), ("answer", answer)):
        if not str(value or "").strip():
            raise ReviewError(f"A draft card is missing its {key}.")
    note_id = _resolve_note_id(client, old_front)
    md_card = next((c for c in md_cards if c.question == old_front), None)
    if md_card is not None:
        deck = md_card.deck
    else:
        infos = client.cards_info([int(card_id)])
        deck = str((infos[0] if infos else {}).get("deckName") or "")
    draft = {"question": question, "answer": answer, "deck": deck}
    validate_replace_drafts([draft])
    split, lines = _replace(
        md_cards, lines, client, path, note_id=note_id, old_front=old_front,
        cards=[draft], added=added or date.today().isoformat(),
        categories=categories,
    )
    return RewriteResult(note_id=split.note_id,
                         in_markdown=split.in_markdown,
                         question=question), lines


PROPOSE_SYSTEM = """\
You improve spaced-repetition flashcards (Anki, Basic model). Rewrite the
card you are given, keeping its meaning. Follow every rule:
- The card must be understandable on its own, months later, with no outside
  context.
- Write the expanded form of every acronym alongside the abbreviation, e.g.
  "Pull Request (PR)", in both question and answer.
- If understanding the question requires background knowledge the reader may
  lack, start the question with a reminder in parentheses of at most one
  short sentence that does not give away the answer.
- One idea per card; answer in 1-3 short sentences, plain language.
- Plain text only: no Markdown styling, no code fences, no HTML.
Reply with exactly one JSON object: {"question": "...", "answer": "..."}"""


def propose_rewrite(llm, *, question: str, answer: str,
                    guidance: str = "") -> dict:
    """Ask the LLM for an improved Q/A. Read-only — the caller decides
    whether to apply it via rewrite_card."""
    user = (
        f"Current question: {question}\n"
        f"Current answer: {answer}\n"
        f"User guidance: {guidance.strip() or 'none'}"
    )
    reply = llm.complete_json(PROPOSE_SYSTEM, user)
    new_question = str(reply.get("question") or "").strip()
    new_answer = str(reply.get("answer") or "").strip()
    if not new_question or not new_answer:
        raise ReviewError(
            "The LLM proposal was missing the question or answer — try again."
        )
    return {"question": new_question, "answer": new_answer}


_CARD_RULES = """\
Every card must follow these rules:
- Understandable on its own, months later, with no outside context.
- Write the expanded form of every acronym alongside the abbreviation, e.g.
  "Pull Request (PR)", in both question and answer.
- If understanding the question requires background knowledge the reader may
  lack, start the question with a reminder in parentheses of at most one
  short sentence that does not give away the answer.
- One idea per card; answer in 1-3 short sentences, plain language.
- Plain text only: no Markdown styling, no code fences, no HTML."""

PROPOSE_PREREQ_SYSTEM = f"""\
You author spaced-repetition flashcards (Anki, Basic model). The user did
not understand the card they give you because it assumes background
knowledge they lack. Write 1-4 NEW prerequisite cards that teach exactly
that missing background, from fundamental to specific. Do not restate or
rewrite the original card.
{_CARD_RULES}
Reply with exactly one JSON object:
{{"cards": [{{"question": "...", "answer": "..."}}, ...]}}"""

PROPOSE_SPLIT_SYSTEM = f"""\
You author spaced-repetition flashcards (Anki, Basic model). The card the
user gives you is too dense — it packs several ideas into one card. Split
it into 2-4 NEW cards that together cover everything the original taught,
each carrying exactly one idea.
{_CARD_RULES}
Reply with exactly one JSON object:
{{"cards": [{{"question": "...", "answer": "..."}}, ...]}}"""

PROPOSE_KIND_SYSTEMS = {
    "prereq": PROPOSE_PREREQ_SYSTEM,
    "split": PROPOSE_SPLIT_SYSTEM,
}


def propose_cards(llm, *, kind: str, question: str, answer: str,
                  guidance: str = "") -> list[dict]:
    """Ask the LLM for new-card drafts (prereq or split). Read-only."""
    system = PROPOSE_KIND_SYSTEMS.get(kind)
    if system is None:
        raise ReviewError(
            f"kind must be 'prereq' or 'split' for card drafts; got {kind!r}."
        )
    user = (
        f"Current question: {question}\n"
        f"Current answer: {answer}\n"
        f"User guidance: {guidance.strip() or 'none'}"
    )
    reply = llm.complete_json(system, user)
    raw = reply.get("cards")
    if not isinstance(raw, list) or not raw:
        raise ReviewError("The LLM reply had no cards — try again.")

    cards: list[dict] = []
    for entry in raw:
        entry = entry if isinstance(entry, dict) else {}
        q = str(entry.get("question") or "").strip()
        a = str(entry.get("answer") or "").strip()
        if not q or not a:
            raise ReviewError(
                "An LLM draft was missing its question or answer — try again."
            )
        cards.append({"question": q, "answer": a})

    if kind == "split" and len(cards) < 2:
        raise ReviewError("A split needs at least 2 cards — try again.")
    return cards


def accept_prereqs(
    md_cards: list[Card],
    lines: list[str],
    client: AnkiClient,
    path: Path,
    *,
    card_id: int,
    old_front: str,
    cards: list[dict],
    added: str,
    categories=(),
) -> tuple["SplitResult", list[str]]:
    """Replace the original card with the prerequisite drafts (R9).

    The same replace as Accept split: the original block out and the drafts
    in with its Category, one atomic write, the Anki note deleted last.
    """
    return replace_card(
        md_cards, lines, client, path, old_front=old_front, cards=cards,
        added=added, categories=categories,
    )


@dataclass
class SplitResult:
    note_id: int
    in_markdown: bool
    count: int


def accept_split(
    md_cards: list[Card],
    lines: list[str],
    client: AnkiClient,
    path: Path,
    *,
    card_id: int,
    old_front: str,
    cards: list[dict],
    added: str,
    categories=(),
) -> tuple[SplitResult, list[str]]:
    """Replace the original card with the drafts, then delete its Anki note.

    Order: resolve the note id first, one atomic Markdown write (remove the
    original block when matched, append replacements), and the irreversible
    Anki delete strictly last.
    """
    return replace_card(
        md_cards, lines, client, path, old_front=old_front, cards=cards,
        added=added, categories=categories,
    )


def validate_replace_drafts(cards) -> None:
    """The draft check every replace makes: question, answer and deck."""
    if not isinstance(cards, list) or not cards:
        raise ReviewError("Need at least one card to accept.")
    for card in cards:
        for key in ("question", "answer", "deck"):
            value = card.get(key) if isinstance(card, dict) else None
            if not str(value or "").strip():
                raise ReviewError(f"A draft card is missing its {key}.")


def replace_card(
    md_cards: list[Card],
    lines: list[str],
    client: AnkiClient,
    path: Path,
    *,
    old_front: str,
    cards: list[dict],
    added: str,
    categories=(),
) -> tuple[SplitResult, list[str]]:
    """Replace a card with drafts that all carry the original's Category.

    One atomic Markdown write (original block out, drafts in), then the
    irreversible Anki delete strictly last.
    """
    validate_replace_drafts(cards)
    note_id = _resolve_note_id(client, old_front)
    return _replace(
        md_cards, lines, client, path, note_id=note_id, old_front=old_front,
        cards=cards, added=added, categories=categories,
    )


def delete_card(
    md_cards: list[Card],
    lines: list[str],
    client: AnkiClient,
    path: Path,
    *,
    old_front: str,
) -> tuple[SplitResult, list[str]]:
    """Delete a flagged card: the replace path with no drafts."""
    note_id = _resolve_note_id(client, old_front)
    return _replace(
        md_cards, lines, client, path, note_id=note_id, old_front=old_front,
        cards=[], added="",
    )


def _replace(
    md_cards: list[Card],
    lines: list[str],
    client: AnkiClient,
    path: Path,
    *,
    note_id: int,
    old_front: str,
    cards: list[dict],
    added: str,
    categories=(),
) -> tuple[SplitResult, list[str]]:
    """The body of every replace, once the note is resolved and drafts checked."""
    md_card = next((c for c in md_cards if c.question == old_front), None)
    in_markdown = md_card is not None
    if md_card is not None:
        lines = delete_block(lines, md_card)
    if cards:
        if md_card is not None:
            category = md_card.category
        else:
            info = (client.notes_info([note_id]) or [{}])[0] or {}
            category = category_from_tags(info.get("tags") or [], categories)
        drafts = [{**d, "category": category} for d in cards]
        lines = append_cards(lines, drafts, added=added,
                             allow_empty_category=True)
    if in_markdown or cards:
        write_file_atomic(path, lines)

    client.delete_notes([note_id])
    return SplitResult(note_id=note_id, in_markdown=in_markdown,
                       count=len(cards)), lines


def clear_flag(client: AnkiClient, card_id: int) -> None:
    client.set_card_flag(int(card_id), 0)
