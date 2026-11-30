# Flashcard decks - one at the start of every sitting

Three decks per lesson:

| Deck (key) | When | Cards |
|---|---|---|
| **Review** (`cards-start`) | first section of sitting 1 | taught words from earlier lessons that are due: `tutor.py word-deck <language>` (due words, topped up with the weakest ones to at least 6, max 12). Queued words - picked in the workbook or prepared but not studied yet - are never in it |
| **New words** (`cards-new`) | first section of sitting 2 | the words of sitting 1's vocabulary section (incl. the workbook-picked words this lesson teaches). Write them from the lesson's vocabulary table: while you prepare the lesson they are still queued, and `word-deck` lists only taught words |
| **Short deck** (`cards-end`) | first section of sitting 3 | at most 6 cards: 2-4 construction cards (below) as its own `cards`, plus `"repeat_missed_from": "cards-new"` - the page adds the `cards-new` cards whose first grade was not right, after its own cards, up to 6 in all (6 own cards leave no room for them). A skipped or half-done `cards-new` still gives the misses it graded; with no misses and no own cards the page shows «Повторять нечего» and Next |

**Cards per word.** `cards-start`: 12-16 cards - **2 cards in different modes** per word while that fits, one card for the rest (`word-deck` lists the weakest words first; they get the two cards): 6 words → 12 cards, 12 words → 16 cards (4 words twice, 8 once). Order the deck so the same word's two cards are not next to each other. `cards-new`: **one card per word** (10-15 words → 10-15 cards) - `translate` (recall and reveal), or `choice` for a word with look-alikes; `sentence` only for a verb or phrase, at most 3. Card ids are per deck: the same word gets new ids in another deck.

## Card modes

1. `translate` - the target-language word (with its article) → the learner recalls the meaning and presses **Вспомнить и открыть**: the page shows the translation, the example and ▶, and the learner grades themselves (Wrong / Nearly right / Right). Nothing is typed. **Ввести ответ** optionally opens an answer field instead, checked against the stored translation (all variants separated by `,` `;` `/` count); if it doesn't match exactly, the learner sees the answer and grades themselves - synonyms are fine.
2. `sentence` - the only typed mode: **at most 3 per deck**. The meaning in the explanation language → the learner writes a short sentence in the target language using the word. Claude in the page judges it (right / nearly / wrong + corrected sentence + one-line note); without that, the learner compares with the example and self-grades. The learner sees only the meaning, so any correct form of the word counts - the other gender of a noun that has both (*un / une collègue*), plural, another verb form; a slip in grammar not taught yet is noted but doesn't lower the verdict.
3. `choice` - the meaning → pick the correct target-language form among 3-4 look-alikes. Build the distractors from **the learner's real error patterns** (`tutor.py mistake-list`, the page's drill history): wrong accent (le musèe), wrong gender/article (la musée), wrong ending (je prend), wrong look-alike word (près / prêt), a false friend. Always give `answer` and a one-line `why`.

Prefer `choice` for words connected to recurring mistakes, `sentence` for verbs and phrases (at most 3 per deck), `translate` for nouns. A word the learner got wrong last time gets `choice` + `sentence` while the deck has room for a `sentence` card, else `choice` + `translate`.

## Construction cards - mistakes, in the `cards-end` deck

The `cards-end` deck's own cards are **2-4 construction cards**: `choice` cards on a grammar construction the learner got wrong - every mistake from the previous lesson first (also one seen once; `brief` shows the latest examples with their dates), then `active` rules with the lowest `streak` (`mistake-list --status active`), then one `fixed?` rule that is due (`mistake-list --status fixed?`) (storage.md, "Mistakes"). Only constructions from grammar already taught (`status: later` rules never).

- The front (`translation`) is the meaning of a whole sentence in the explanation language; `prompt` replaces the section's prompt («Выбери правильное предложение»).
- **Options differ only in the construction.** Every option is spelled correctly, with the right accents and elision; only the article, preposition, word order, verb form or agreement changes - «Je suis ingénieur. / Je suis un ingénieur. / Je suis l'ingénieur.», never «Je suis ingenieur.» (an accent is a spelling trap - the word cards drill that). Exactly one option is correct; no other option is also correct French with that meaning.
- A new sentence with this lesson's or known words, not the learner's original one.
- `mistake` = the rule exactly as `brief` prints it (`mistake-check --rule` refuses any other text and lists the closest rules); no `word`, so the card stays out of the vocabulary. `audio` = the correct sentence.

```json
{"id": "m1", "mode": "choice", "mistake": "Артикль перед профессией после être", "prompt": "Выбери правильное предложение",
 "translation": "Мой брат - инженер.", "options": ["Mon frère est ingénieur.", "Mon frère est un ingénieur.", "Mon frère est l'ingénieur."],
 "answer": "Mon frère est ingénieur.", "why": "профессия после être - без артикля; с c'est - с артиклем: C'est un ingénieur.", "audio": "/_blob/<clip>"}
```

## Section shape (workbook)

`cards-start` (`cards-new` has the same shape):

```json
{"key": "cards-start", "part": 1, "kind": "flashcards", "short": "Карточки", "label": "Заход 1 · Карточки", "title": "Слова прошлых уроков",
 "material": {"instructions": "one line in the explanation language"},
 "prompts": {"translate": "Переведи на русский", "sentence": "Составь короткое предложение по-французски", "choice": "Выбери правильное слово"},
 "cards": [
  {"id": "c1", "word": "la gare", "translation": "вокзал", "gender": "f", "example": "La gare est loin.", "example_translation": "Вокзал далеко.", "mode": "translate", "audio": "/_blob/<word clip>", "example_audio": "/_blob/<example clip>"},
  {"id": "c2", "word": "le musée", "translation": "музей", "mode": "choice", "options": ["le musée", "la musée", "le musèe", "le musé"], "answer": "le musée", "why": "musée - мужской род; é (accent aigu)"},
  {"id": "c3", "word": "prendre", "translation": "брать; садиться на (транспорт)", "mode": "sentence", "example": "Je prends le bus.", "example_translation": "Я сажусь на автобус."}
 ]}
```

`cards-end` - its own cards are construction cards; the page appends the missed `cards-new` cards (at most 6 cards in all; with no misses, or `cards-new` not done yet, only its own cards), so give it all three `prompts`:

```json
{"key": "cards-end", "part": 3, "kind": "flashcards", "short": "Карточки", "label": "Заход 3 · Карточки", "title": "Ошибки и трудные слова",
 "repeat_missed_from": "cards-new",
 "material": {"instructions": "one line in the explanation language"},
 "prompts": {"translate": "Переведи на русский", "sentence": "Составь короткое предложение по-французски", "choice": "Выбери правильное слово"},
 "cards": [{"id": "m1", "prompt": "Выбери правильное предложение", "mode": "choice", "mistake": "...", "translation": "...", "options": ["...", "...", "..."], "answer": "...", "why": "...", "audio": "/_blob/<clip>"}]}
```

The page shows a "learned / coming up" counter like a card stack: Right → learned; Nearly right / Wrong → the card goes to the next **round**: it comes back only after every other card of the current round (never right away or one card later - the learner wants a pause before a repeat), then the missed cards are shuffled into a new round after a short "Круг пройден" screen, until all are right. In chat do the same: collect misses and repeat them after the whole deck.

## Results and sync

The sub doc stores `cards` (per card: first grade, attempts, done) and `word_results` (per word: the worst first-try grade among its cards). Construction cards go into `mistake_results` instead (per rule: the first-try grade): `sync` lists them under `needs_tutor.mistake_results`, and you record each with `tutor.py mistake-check` - `right` → `--result right` (`streak` +1), `nearly` / `wrong` → `--result wrong` (`streak: 0`, `status: active`) (storage.md, "Mistakes"). `sync` grades `word_results` itself, once per deck: `"right"`, `"nearly"` (same box, due tomorrow), `"wrong"` (back to box 1); decks on the same day count once per word (a word is never promoted twice in one day); a deck done on a later day grades it again - that is the spaced repetition. Inline, grade the deck with `tutor.py word-grade`.

## Inline (no workbook)

Run the same decks in chat, each at the start of its sitting: one card per message for `translate` (the learner recalls the meaning, you reveal it and they grade themselves) and `sentence`; in `cards-end`, repeat the cards they missed in `cards-new` after its construction cards; `choice` cards can go 4 at a time through a tappable question tool. Keep the counter in your message ("✓ 5 learned · 7 coming up").

Audio: give every card `audio` (the word) and, when it has an example, `example_audio` - reuse the clips made for the vocabulary table (`/_blob/...`). The page shows ▶ next to the word in translate mode and after answering in the other modes (never before - the sound would give the answer away).
