---
name: flashcard-review-flagged
description: Review the Anki cards the person has flagged, one card at a time, choosing for each Replace (one new card, or several to split it), Add prerequisites, Clear flag or Skip. Use only when the person asks for it in their own message, for example "review my flagged cards", "review flagged flashcards", "go through my flagged Anki cards", "fix the flagged cards" or "flashcard review session".
allowed-tools: Bash(/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review:*)
---

# Review flagged cards

Go through the person's flagged Anki cards one at a time. You draft, the person decides, and the commands below write.

## Rules

Run only when the person asks for it in their own message, never on your own initiative.

Every read and every write goes through flashcards review. Never call AnkiConnect, and never edit the notes file directly.

Apply nothing before the person's OK for this card.

A new card always keeps the original card's Category; never change it.

Adding prerequisites deletes the original card: say so before asking for the OK, and say when no draft keeps the original's question.

One OK applies one card's drafts, never several cards' at once.

## Start

Read the flagged cards and say how many there are:

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review list --json
```

The output is one JSON object: `count`, `cards` (each with `card_id`, `question`, `answer`, `category`, `deck`, `queue_label`, `in_markdown`) and `taxonomy` (`approved_decks`). With `count` 0, say `No flagged cards.` and end.

## One card at a time

Show the card's question, answer, Category, Deck and queue label, and say `Anki-only` when `in_markdown` is false. Offer four choices: `Replace`, `Add prerequisites`, `Clear flag` and `Skip`. A split is a Replace with several drafts; a Replace with one draft is a rewrite. You may suggest one; the person decides. Move on only when the card is applied, cleared or skipped.

## Drafts

Write each new card under these card-quality rules, following the person's guidance or using the text they give:

- self-contained: it makes sense alone, months later, with no reference to this chat.
- Acronyms expanded, in both question and answer.
- Optionally start the question with `(Reminder: ...)`, one short sentence of background that does not give the answer away.
- One idea per card; split when the answer needs more than three sentences.
- Plain text: no Markdown styling in the question or answer.

Each draft takes the original's Category, which you show and never ask for; an empty one stays empty. It takes the original's Deck unless the person names another of `approved_decks`. Show every draft in full (question, answer, Category, Deck) and redraft on request before asking for the OK.

## Replace and Add prerequisites

Both run the same command, with the person's OK for this card. Before asking for the OK on a Replace, say that the original card will be deleted, with its review history. For a prerequisite, first say that the original will be deleted. `old_front` is the card's `question` from the list, unchanged. Each draft has `question`, `answer` and `deck`. Do not put a Category in the input.

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review replace <<'EOF'
{
  "card_id": 1700000000001,
  "old_front": "The card's question from the list, unchanged",
  "cards": [
    {"question": "First new question", "answer": "First new answer", "deck": "The original's deck"},
    {"question": "Second new question", "answer": "Second new answer", "deck": "The original's deck"}
  ]
}
EOF
```

Report the result.

## Clear flag

Choosing it is the OK, since it writes no card text.

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review clear-flag <<'EOF'
{"card_id": 1700000000001}
EOF
```

## Skip

Run nothing. The card stays flagged.

## Failures

When a command fails, show its error as printed, say whether anything changed, and wait for the person before going on.

## End

End after the last card, or when the person stops. A card not reached stays flagged.
