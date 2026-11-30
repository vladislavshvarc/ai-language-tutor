# Flashcard decks - review at the start, new words at the end

Two decks per lesson:

| Deck (key) | When | Cards |
|---|---|---|
| **Review** (`cards-start`) | first section of sitting 1 | taught words from earlier lessons that are due: `tutor.py word-deck <language>` (due words, topped up with the weakest ones to at least 6, max 12). Queued words - picked in the workbook or prepared but not studied yet - are never in it |
| **New words** (`cards-end`) | last section of sitting 4, after the role-play | the words of this lesson's vocabulary section (incl. the workbook-picked words this lesson teaches). Write them from the lesson's vocabulary table: while you prepare the lesson they are still queued, and `word-deck` lists only taught words; grading a queued word in this deck teaches it (storage.md) |

Older lessons had a third deck, `cards-new`, and a `cards-end` with construction cards and `"repeat_missed_from": "cards-new"` (the page added the missed `cards-new` cards); the page still shows them, but a new lesson never has them.

**Cards per word.** `cards-start`: 12-16 cards - **2 cards in different modes** per word while that fits, one card for the rest (`word-deck` lists the weakest words first; they get the two cards): 6 words → 12 cards, 12 words → 16 cards (4 words twice, 8 once). Order the deck so the same word's two cards are not next to each other. `cards-end`: **one card per word** (10-15 words → 10-15 cards) - `translate` (recall and reveal), or `choice` for a word with look-alikes; `sentence` only for a verb or phrase, at most 3. Card ids are per deck: the same word gets new ids in another deck.

## Card modes

1. `translate` - the target-language word (with its article) → the learner recalls the meaning and presses **Вспомнить и открыть**: the page shows the translation, the example and ▶, and the learner grades themselves (Wrong / Nearly right / Right). Nothing is typed. **Ввести ответ** optionally opens an answer field instead, checked against the stored translation (all variants separated by `,` `;` `/` count); if it doesn't match exactly, the learner sees the answer and grades themselves - synonyms are fine.
2. `sentence` - the only typed mode: **at most 3 per deck**. The meaning in the explanation language → the learner writes a short sentence in the target language using the word. Claude in the page judges it (right / nearly / wrong + corrected sentence + one-line note); without that, the learner compares with the example and self-grades. The learner sees only the meaning, so any correct form of the word counts - the other gender of a noun that has both (*un / une collègue*), plural, another verb form; a slip in grammar not taught yet is noted but doesn't lower the verdict.
3. `choice` - the meaning → pick the correct target-language form among 3-4 look-alikes. Build the distractors from **the learner's real error patterns** (`tutor.py mistake-list`): wrong accent (le musèe), wrong gender/article (la musée), wrong ending (je prend), wrong look-alike word (près / prêt), a false friend. Always give `answer` and a one-line `why`.

Prefer `choice` for words connected to recurring mistakes, `sentence` for verbs and phrases (at most 3 per deck), `translate` for nouns. A word the learner got wrong last time gets `choice` + `sentence` while the deck has room for a `sentence` card, else `choice` + `translate`.

## Mistakes - not in the decks

Construction cards on the learner's mistakes are gone from the decks: those constructions are trained in the `mistakes` section at the start of the lesson (lesson-steps.md, "Work on mistakes"), with the same rules for writing the items.

## Section shape (workbook)

`cards-start`:

```json
{"key": "cards-start", "part": 1, "kind": "flashcards", "short": "Карточки", "label": "Этап 1 · Карточки", "title": "Слова прошлых уроков",
 "material": {"instructions": "one line in the explanation language"},
 "prompts": {"translate": "Переведи на русский", "sentence": "Составь короткое предложение по-французски", "choice": "Выбери правильное слово"},
 "cards": [
  {"id": "c1", "word": "la gare", "translation": "вокзал", "gender": "f", "example": "La gare est loin.", "example_translation": "Вокзал далеко.", "mode": "translate", "audio": "/_blob/<word clip>", "example_audio": "/_blob/<example clip>"},
  {"id": "c2", "word": "le musée", "translation": "музей", "mode": "choice", "options": ["le musée", "la musée", "le musèe", "le musé"], "answer": "le musée", "why": "musée - мужской род; é (accent aigu)"},
  {"id": "c3", "word": "prendre", "translation": "брать; садиться на (транспорт)", "mode": "sentence", "example": "Je prends le bus.", "example_translation": "Я сажусь на автобус."}
 ]}
```

`cards-end` - the same shape, one card per new word of this lesson, written from its vocabulary table:

```json
{"key": "cards-end", "part": 4, "kind": "flashcards", "short": "Карточки", "label": "Этап 4 · Карточки", "title": "Новые слова урока",
 "material": {"instructions": "one line in the explanation language"},
 "prompts": {"translate": "Переведи на русский", "sentence": "Составь короткое предложение по-французски", "choice": "Выбери правильное слово"},
 "cards": [
  {"id": "n1", "word": "la voiture", "translation": "машина", "gender": "f", "example": "La voiture est rouge.", "example_translation": "Машина красная.", "mode": "translate", "audio": "/_blob/<word clip>", "example_audio": "/_blob/<example clip>"},
  {"id": "n2", "word": "le volant", "translation": "руль", "mode": "choice", "options": ["le volant", "la volant", "le vollant"], "answer": "le volant", "why": "volant - мужской род, одна l", "audio": "/_blob/<word clip>"},
  {"id": "n3", "word": "conduire", "translation": "водить (машину)", "mode": "sentence", "example": "Je conduis la voiture.", "example_translation": "Я веду машину.", "audio": "/_blob/<word clip>", "example_audio": "/_blob/<example clip>"}
 ]}
```

The page shows a "learned / coming up" counter like a card stack: Right → learned; Nearly right / Wrong → the card goes to the next **round**: it comes back only after every other card of the current round (never right away or one card later - the learner wants a pause before a repeat), then the missed cards are shuffled into a new round after a short "Круг пройден" screen, until all are right. In chat do the same: collect misses and repeat them after the whole deck.

## Results and sync

The sub doc stores `cards` (per card: first grade, attempts, done) and `word_results` (per word: the worst first-try grade among its cards). Construction cards of older lessons stored `mistake_results` (per rule: the first-try grade) - `sync` lists them under `needs_tutor.mistake_results` like the `mistakes` section's (`nearly` counts as `wrong`). `sync` grades `word_results` itself, once per deck: `"right"`, `"nearly"` (same box, due tomorrow), `"wrong"` (back to box 1); decks on the same day count once per word (a word is never promoted twice in one day); a deck done on a later day grades it again - that is the spaced repetition. Inline, grade the deck with `tutor.py word-grade`.

## Inline (no workbook)

Run the same decks in chat, `cards-start` at the start of sitting 1 and `cards-end` at the end of sitting 4: one card per message for `translate` (the learner recalls the meaning, you reveal it and they grade themselves) and `sentence`; `choice` cards can go 4 at a time through a tappable question tool. Keep the counter in your message ("✓ 5 learned · 7 coming up").

Audio: give every card `audio` (the word) and, when it has an example, `example_audio` - reuse the clips made for the vocabulary table (`/_blob/...`). The page shows ▶ next to the word in translate mode and after answering in the other modes (never before - the sound would give the answer away).
