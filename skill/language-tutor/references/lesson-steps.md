# Lesson steps - templates

A lesson is four sittings (SKILL.md §3) - five in the topic's last lesson, with the exam. `lesson.sections` follows this file's order; every section's `part` is its sitting (workbook.md). Each step: short intro line ("Этап 2 · Грамматика"), the content, a clear request for the learner's answer, then stop and wait. After the learner answers: correct, save (inline: `tutor.py section-save`; from the workbook: `sync` - storage.md), then start the next step. Inline, one sitting per chat session.

**Typed items - only where this file lists them.** Vocabulary and grammar tests: 2-3 `text` items (spelling, accents), the rest `choice`; work on mistakes: at most 3 `text` items; reading: none; listening: one dictation line; translation: 5 sentences, only in a lesson without a short text; the short text; the role-play chat. A blank to fill is a `choice` with one `___`, true / false is a `choice` with two options, a picture question a `choice` with emoji options. Give every item its `type` - an item without one counts as `text`. `lesson_check.py` warns above 3 typed items in a vocabulary / grammar / reading / listening / mistakes test, above 1 dictation line, above 5 translation sentences.

## Every step: this lesson's topic, new scenes

**Stay on this lesson's topic - and make every scene new.** Every task after the words - reading, speaking, translation, listening, role-play, short text - is about the lesson's topic and uses its words. Old mistakes and old words come back **inside a new scene that fits this topic**, never as a rerun of the old one: café-topic errors (du / de la, café, viande) fit an introductions lesson when two passengers meet on a plane and the steward asks «du poulet ou du bœuf ? du café ou du thé ?»; «pas de» fits «Je n'ai pas de frère». A short-text or speaking checklist never asks about the previous topic directly (the learner noticed a self-introduction asking what he eats for breakfast).

**Variety.** Before writing the lesson, list the cities, places and characters of the last 3 lessons (`tutor.py brief` lists them; `tutor.py lesson-export <language> --last 3 --out-dir <tmp>/previous`, then `lesson_check.py lesson.json --previous <tmp>/previous/*.lesson.json` prints them and warns about repeats). Then:
- each section gets its own place - reading, listening, speaking and role-play never share a setting (one in a café, one on a plane, one at a language school, one by the sea…);
- no city in more than two sections, and a different main city from the previous lessons (France has more than Lyon: Nice, Bordeaux, Toulouse, Lille, Nantes, Strasbourg, Marseille, Rennes, Annecy; also Brussels, Geneva, Montréal, Dakar);
- new characters with new names and jobs each lesson; the learner remembers settings, so a repeated scene feels like the same lesson again.

---

## Sitting 1 «Повторение»

### Flashcards - review (`cards-start`)

The words due from earlier lessons, 12-16 cards - flashcards.md.

### Work on mistakes (`mistakes`)

«Работа над ошибками»: a test only (`kind: "lesson"`, no `material`), `short` «Работа над ошибками», `label` «Этап 1 · Работа над ошибками». It is where the learner's recurring mistakes are trained - there is no construction-card deck and no mistake drill after the tests any more.

- **Which rules** (`brief`'s top mistakes and examples, all rules in `tutor.py mistake-list`): every mistake from the previous lesson first (also one seen once; `brief` shows the latest examples with their dates), then `active` rules with the lowest `streak` (`mistake-list --status active`), one `fixed?` rule that is due again - every 4-5 lessons (`mistake-list --status fixed?`), and `later` rules whose unit is now taught (by then switched to `active` - course.md) (storage.md, "Mistakes"). Only grammar already taught: a rule still `later` never.
- **6-8 items**, mostly `choice`: a sentence with one blank `___` and look-alike options, or true / false (a `choice` with two options). At most **3 `text` items** - «Составь предложение…» / «Переведи…» - that make the learner build the construction themselves (`lesson_check.py` warns above 3 typed items).
- **Options differ only in the construction.** Every option is spelled correctly, with the right accents and elision; only the article, preposition, word order, verb form or agreement changes - «Je suis ingénieur. / Je suis un ingénieur. / Je suis l'ingénieur.», never «Je suis ingenieur.» (an accent is a spelling trap - the word cards drill that). Exactly one option is correct; no other option is also correct in the target language with that meaning. A `choice` item never contains or describes its own answer (`lesson_check.py` flags it as ERROR).
- **New sentences with known words**, not the learner's original ones. The section comes before this lesson's vocabulary, so it uses taught words only (`tutor.py word-known`).
- **Every item has `"rule"`** = the rule exactly as `brief` / `mistake-list` prints it (`mistake-check --rule` refuses any other text and lists the closest rules). Several items may train one rule. The rubric gives the answer key, the accepted variants of the `text` items and their rule - the in-page check sees only the section (workbook.md).
- **Results.** The page stores a verdict per rule in the sub as `mistake_results` (`{rule: "right"|"wrong"}`; a miss on any item of the rule = `wrong`). The checker judges each such item twice: `ok` for the whole answer (the score) and `rule_ok` for the tested rule alone, so a slip outside the rule (a misspelt word: «Mon père est cuisiner») fails the item but leaves the rule `right`, and `sync` lists them under `needs_tutor.mistake_results` → `mistake-check` (workbook.md, "Your loop in chat"). Inline, record each rule with `mistake-check` yourself.
- **No rule to train yet** (a new learner's first lessons): leave the section out. With no words for `cards-start` either, the lesson has no «Повторение» sitting - `parts` starts with «Новая тема».

```json
{"key": "mistakes", "part": 1, "kind": "lesson", "short": "Работа над ошибками", "label": "Этап 1 · Работа над ошибками", "title": "Работа над ошибками",
 "test": {"instructions": "one line in the explanation language",
  "items": [
   {"id": "m1", "type": "choice", "rule": "Артикль перед профессией после être", "prompt": "Мой брат - инженер. Mon frère est ___ .", "options": ["ingénieur", "un ingénieur", "l'ingénieur"]},
   {"id": "m2", "type": "text", "rule": "Артикль перед профессией после être", "prompt": "Переведи: Моя сестра - врач."}],
  "rubric": "m1: ingénieur - профессия после être без артикля (с c'est - с артиклем: C'est un ingénieur). m2: Ma sœur est médecin. Accept also: Ma soeur est médecin. Rule of both: «Артикль перед профессией после être»."}}
```

---

## Sitting 2 «Новая тема»

### Vocabulary (10-15 items)

1. Run `tutor.py word-known <language>` (taught words) and exclude them, and `tutor.py word-queue <language>` - words the learner picked in the workbook or that a lesson prepared but never taught. **Words the learner picked are taught here, in a lesson whose topic fits them** (2-4 per lesson, oldest first): they get a row in the table, they appear in the reading / listening texts, and they go into the `cards-end` deck. A queued word is never shown in a review deck before that - the learner doesn't know it and can't answer.
2. Pick 10-15 items central to the topic: mostly concrete nouns and key verbs at A0-A2; more phrases/collocations from B1. Include items the reading will use, and the fitting queued words.
3. Show a table:

| | Word | Translation | Example |
|---|---|---|---|
| 🚗 | **la voiture** (f) *[la vwa-TÜR]* | car | *La voiture de mon père est rouge.* - My father's car is red. |
| 🚪 | **la porte de la voiture** (f) *[la port də la vwa-TÜR]* | car door | *Ferme la porte de la voiture, s'il te plaît.* |

   - Gender/article always for gendered languages; plural if irregular; verb type if useful (e.g. *-er* verb, separable verb in German).
   - Visual cue: an emoji or small image for concrete things (see media.md); skip it for abstract words rather than forcing a bad one.
   - Pronunciation for **every** word, in the word's own cell right after it, in italics and square brackets: `*[жантú] / [жантúй]*`. Write it as a simple approximation in the alphabet of the learner's explanation language (Cyrillic for a Russian speaker, not IPA unless the learner wants it), mark the stressed syllable (an acute accent: ú, or capitals in Latin script), and give both forms when they sound different (gentil / gentille). The workbook shows it on its own line under the word. It never goes into the translation cell; a spelling-to-sound note (*d* is heard only in *grande*) may stay there.
   - Audio: one clip for every word and one for every example sentence (`tts.py --each --vary --verify`, media.md); in the workbook the word and the example are each a ▶ button.
4. When preparing the lesson, save them with `tutor.py word-add <language> --topic <slug> --queue --file words.json` (JSON list with word, translation, gender, pos, example, example_translation): queued until studied. When the learner has done the vocabulary section (`sync` lists it as `teach_words`, or in chat), run `tutor.py word-teach <language> --topic <slug> --words "…; …"` - only then do they enter the Leitner boxes and later review decks.
5. Ask the learner to read through and say when ready.
6. Test: 6-10 items in both directions, mostly `choice` (1-2 picture choices), plus 2-3 `text` items on spelling and accents.

### Sounds (only while a pronunciation unit is current)

Its own short section ("Звуки", 5 minutes, 4-6 listening / `choice` items), never inside grammar - or the unit waits for another lesson.

### Grammar - from the grammar course

The lesson's grammar is the next unit of the grammar course (course.md says how to choose the unit and build the section from its file in `<language>/course/units/`; pronunciation units come before everything else).

**One theme per lesson.** The grammar section teaches exactly one theme the learner can name in a few words ("être и avoir", "род и артикли"). Never bundle a pronunciation unit, a second unit, or side rules into it - the learner found a section mixing nasal vowels, tu/vous, s'appeler and professions impossible to remember. If a unit holds several separate rules (G2: être/avoir + pronouns/tu-vous), split it into lesson parts (the unit's `## Lesson parts`) and teach one part per lesson. Phrases the topic needs but that belong to later grammar (je m'appelle, je suis ingénieur) are taught in the vocabulary step as phrases to learn whole, without rules. A current pronunciation unit gets its own short section just before the grammar ("Sounds" above).

For the theme:
- **Video**: the unit's YouTube explanation(s) from its `## Videos` section, found once per unit (course.md, "Videos for units").
- **Rule** in one or two plain sentences in the explanation language, compared with the learner's language where useful.
- **Look-alikes**: when the rule has a construction that looks similar but means something else, show both side by side with an example each (*un pain au chocolat* - flavour; *un café avec du lait* - something added; *à la pomme / aux pommes*). The learner asked for this.
- **Wrong examples (✗)**: each one is followed by **its own corrected version** - the same sentence with only the error fixed - and a few words on what was wrong (✗ *Est-ce que la piscine est ouvre ?* → ✓ *Est-ce que la piscine ouvre ?* - *est* и *ouvre* - два глагола). Never a different correct sentence next to it: the learner then can't see what changed (2026-11-02).
- **Pattern** / small table, 4-8 examples - built from the lesson's words, just learned in `vocab`, wherever they fit (*du pain, de la confiture* right after learning *le pain, la confiture*) - and the common trap. One audio clip per example (media.md), never a list of examples in one clip.
- A 6-10 item test with the material hidden - mostly `choice`, 2-3 `text` items.

Then make the rest of the lesson use it: the reading (sitting 3) contains its forms, the translation or the short text practises it, and the exam has 2-3 items on it.

---

## Sitting 3 «Практика»

### Reading

- Length from cefr.md for the level. **Built on the lesson's words** (bold them) plus known vocabulary, and it **naturally contains the forms of the grammar theme** the learner has just learned in sitting 2 - practice, not first contact. Don't explain the grammar again in the reading.
- Give a title. A0-A1: short sentences, present tense, high-frequency words; you may add a glossary for 1-2 unavoidable unknown words.
- From B1, you may base it on real material (adapt and cite the source).
- Then a short comprehension test (4-6 items: details, true / false, a picture choice, one "why" - all `choice`) with the text hidden - in the workbook the Continue button hides it; inline, ask the learner to scroll away/not look. If this lesson has the exam sitting, mention that the exam will ask for a spoken 3-5 sentence retelling of this text.
- The text stays in the lesson JSON (`tutor.py lesson-save`).

### Listening (IELTS-style)

- Setting: put the dialogue in a real place with a background (metro, café, airport, street, park... - media.md, "Background sounds"), quieter at A0-A2.
- Content: a 4-10 turn dialogue or short monologue at the level, on the topic (e.g. two people talking about where the bakery is and when it closes), containing specific details that questions can target (places, times, prices, yes/no facts).
- Audio options (media.md): real short audio/video at the right level if you can find and link one, otherwise write the dialogue and generate audio with `tts.py` (use `--slow` at A0-A2). Deliver the audio file; **don't** show the transcript.
- 4-6 questions as `choice` items: detail (what time does it close?), true / false (is it open?), and at B1+ one inference question. A0-A1: questions and options in the explanation language; B1+: in the target language.
- At most **one dictation line**: a `text` item with `"dictation": true`. The flag is for `lesson_check.py` only - the page doesn't read it - so the item's prompt and the rubric both say it is a dictation, judged word for word.
- **Check every question against the transcript before publishing** (reading questions against the text). Each question points to one moment and one speaker, and its wording adds no premise the recording doesn't have: «Что Юго просит попить вместо кофе?» was wrong - he asked for water with the meal and said only «Pas de café» to the coffee; «Что Юго просит попить к обеду?» is right. Watch for answers another speaker gives in the same scene (Amélie orders the tea), and don't make the dictation sentence the answer to another question. Put the answer's exact line in the rubric ("5 de l'eau - line 10, with the beef").
- If a learner shows a question was flawed: accept the answer, correct the stored feedback and score, fix the question in the lesson, and say so - never call it inattention.
- The learner may listen twice. After their answers: score and explain what caused each miss (in the workbook the per-item feedback does this; the transcript opens under the player after two full listens).
- Fallback when no audio can be made: say so plainly, show the dialogue once, ask them to read it once and reply "done", then ask the questions without the text visible (in a chat they could scroll up - ask them not to). After saving the step, record that listening was done as text: `tutor.py section-fix <language> --id <id> --key listening --note "аудирование - текстом"`.

### Short text or translation - exactly one

The last section of sitting 3 is **either** the short text (`writing`) **or** the translation (`translation`), never both: `writing` when `brief` prints `→ include a short text in the next lesson`, or when the lesson closes the topic (it has the exam sitting); otherwise `translation` (SKILL.md §3, "The short text").

### Translation (5 sentences)

- Only in a lesson without a short text (above). 5 sentences in the explanation language → target language, typed. Use the new words and today's grammar; slip in 1-2 items that target a recurring mistake from `brief` - written with this topic's words and situations.
- Number them; learner answers all at once.
- Check each: ✓ if correct (accept any correct variant - there is rarely one right translation), otherwise the correction format with a one-line explanation per change. End with a score (e.g. 4/5) and the 1-2 patterns to watch.

### Short text (`writing`) - only by the rule

- **When:** `brief` prints `→ include a short text in the next lesson` (the last short text was 2 or more lessons ago, or there was none yet), or the lesson closes the topic. Otherwise there is no `writing` section - the sitting ends with the translation. The key is exactly `writing` - `brief` counts that key.
- **What:** A1: 2-5 sentences, ~40 words; at higher levels the length follows cefr.md ("Short text length"). A real genre **on this lesson's topic** with a concrete goal: a chat message, a postcard, a form, a note to a neighbour, a profile on a language-exchange site… **Vary the genre** and don't repeat the speaking task of the same lesson: look at the short texts in the last lessons (the exported lesson JSONs) and pick another; give 2-4 content points in a fresh order with new angles (why you learn the language, one thing you have, a question back). Example (car, A1): "Your car broke down this morning. Write to a colleague: say what happened and when you'll arrive." At A0 give a model sentence or sentence starters.
- Feedback:
  1. Full corrected version (keep the learner's ideas, facts and style; fix, don't rewrite - never change what they said they like, do or have; missing task points may be added as short extra sentences in **bold**, the rest stays theirs).
  2. Numbered changes: *what was wrong → rule → fix*. Separate real errors from "more natural:" suggestions.
  3. 1-2 things done well, and a one-line summary of the main pattern to work on.
- Log mistakes with `tutor.py mistake-log` (`mistake-add` first for a new rule). The genre used stays in the lesson JSON's `writing` section.

---

## Sitting 4 «Разговор»

### Speaking

- A situation that needs 30-90 seconds of speech (longer at higher levels), e.g. "You woke up late and missed the train. Call your manager: explain, say you're taking a taxi, give your new arrival time." Give 3-4 task points and 3-4 useful phrases from the lesson.
- In the workbook: the task points are `point` items and the learner answers them all in ONE voice message - never ask them to type their answers first (workbook.md, `speaking`). Inline: ask for a voice message. When audio arrives: transcribe with `stt.py` (media.md). Show the transcript, then:
  - grammar/vocabulary corrections (correction format),
  - pronunciation: only what the audio evidence supports - words the recognizer misheard or was unsure about are likely trouble spots; name the typical issue for that sound in this language (see the language notes) and give a tip. Don't invent precise judgements you can't hear.
  - fluency/content: covered the task points? natural connectors?
- If audio can't be processed: say so, ask the learner to use their device's dictation or type exactly what they said, correct that, and state clearly that pronunciation feedback isn't possible this way.

### Role-play

The typed conversation with a stranger - SKILL.md §5, workbook.md "The role-play".

### Flashcards - new words (`cards-end`)

The words of this lesson's vocabulary, one card per word (10-15 cards) - the lesson's last section, after the role-play - flashcards.md.

---

## Sitting 5 «Экзамен» (only the topic's last lesson)

exam.md.
