---
name: flashcard-review-flagged
description: Review the Anki cards the person has flagged, deck by deck, one card at a time, choosing for each Replace (one new card, or several to split it), Add prerequisites, Delete, Learning session, Clear flag or Skip. Use only when the person asks for it in their own message, for example "review my flagged cards", "review flagged flashcards", "go through my flagged Anki cards", "fix the flagged cards" or "flashcard review session".
allowed-tools: Bash(/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review:*)
---

# Review flagged cards

Go through the person's flagged Anki cards, deck by deck, one card at a time. You draft, the person decides, and the commands below write.

## Rules

Run only when the person asks for it in their own message, never on your own initiative.

Every read and every write of a flagged card goes through flashcards review. Never call AnkiConnect, and never write a flagged card or its block directly.

Ask which deck to review first, showing each deck's count; take only that deck's cards, newest first, then ask again among the decks still holding flagged cards.

Apply nothing before the person's OK for this card.

A new card always keeps the original card's Category; never change it.

Adding prerequisites deletes the original card: say so before asking for the OK, and say when no draft keeps the original's question.

Delete removes the card and its review history, and nothing replaces it: say so before asking for the OK.

A learning session never changes the flagged card and runs no flashcards review command: teach the card's concept step by step, check that the person follows before going on, then offer the other choices for this card.

One OK applies one card's drafts, never several cards' at once.

## Start

Read the flagged cards and say how many there are:

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review list --json
```

The output is one JSON object: `count`, `decks` (each with `deck` and `count`, every deck holding a flagged card), `cards` (each with `card_id`, `question`, `answer`, `category`, `deck`, `queue_label`, `in_markdown`) and `taxonomy` (`approved_decks`). With `count` 0, say `No flagged cards.` and end.

Otherwise show `decks` as a numbered menu, one line per deck in the order given, numbered from 1, and ask which to review first. Each line reads

`<i>. <deck> (<n> card(s))`

The person may answer with the number or the name. Then read only that deck's cards, which come newest first, and take them in that order. Pass the deck name to --deck in single quotes, writing each ' in it as '\''.

Pass the deck name to --deck exactly as the decks list gives it, whatever the person typed: a number, or the name in any case, stands for that listed name.

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review list --json --deck '<deck>'
```

## One card at a time

Show the card's question, answer, Category, Deck and queue label, and say `Anki-only` when `in_markdown` is false. Offer six choices, each alone on a line, with these numbers:

1. Replace
2. Add prerequisites
3. Delete
4. Learning session
5. Clear flag
6. Skip

The person may answer with the number or the name.

After a learning session the other five are offered with the same numbers, 4 left out.

A split is a Replace with several drafts; a Replace with one draft is a rewrite. You may suggest one choice; the person decides. Move on only when the card is applied, deleted, cleared or skipped; a learning session leaves it the current card.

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

## Delete

Delete removes the card and its review history, and nothing replaces it: say so before asking for the OK. Then, with the OK for this card, run the command; `old_front` is the card's `question` from the list, unchanged. Put no `cards` in the input.

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review delete <<'EOF'
{"card_id": 1700000000001, "old_front": "The card's question from the list, unchanged"}
EOF
```

Report the result; `in_markdown` false means an Anki-only card, with no block to remove.

## Learning session

Run no flashcards review command, and change nothing on the flagged card, in Anki or in the notes file. A concept question the person asks may add a concept card as their standing instruction says; that is a new pending block, never this card.

Teach the concept the card asks about, one small piece at a time, checking after each that the person follows and answering their questions. When the person follows, or asks to stop, offer the other five choices with their numbers. The card stays flagged and stays the current card until one of them is applied.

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

When the deck is done, or the person moves on, read the flagged cards again:

```
/Users/yagizonat/Documents/Projects/productivity-flash-card-manager/.venv/bin/flashcards review list --json
```

With `count` 0, say `No flagged cards.` and end. Otherwise show the deck menu again, one line per deck in `decks`, numbered from 1, each `<i>. <deck> (<n> card(s))`, and ask which deck next, or whether to stop.

End when the person stops, or when no card is left flagged; a card not reached stays flagged.
