# Progress database - tables and commands

```
languages/
  languages.db            the learner's progress for every language (SQLite) - written ONLY by tutor.py
  script/                 helpers: tutor.py, tutor_migrate.py, lesson_check.py, course_check.py, tts.py, stt.py, voice-to-text/ ...
languages/<language>/
  course/                 the language's grammar course - shareable; see course.md
  sessions/audio/         speaking recordings and listening audio (files; sections keep their path)
```

Folder and slug names: lowercase English, hyphens (`french`, `missed-train`). Language code = the folder name (`french`). Dates: ISO `YYYY-MM-DD` in the user's timezone.

**Write the database only through `tutor.py` commands. Never open it with `sqlite3`, never run SQL on it, never recreate `progress.md`, `vocabulary.json`, `mistakes.md`, `course-progress.md`, `sessions/*.md` or `dash.json`. If no command does what you need, stop and tell the learner what is missing - don't work around it.**

Every write command checks its values (codes, numbers, dates, that the lesson / word / rule exists); on any error it writes nothing, exits 2 and names the field and the bad value on stderr - fix the value and run it again. Output is JSON, except `brief` and `lesson-show` (text).

## Running it

```
python3 <root>/script/tutor.py [--db <root>/languages.db] [--today YYYY-MM-DD] <command> <language> [options]
```

- The database is `<root>/languages.db`, found from where `tutor.py` lives (`<root>/script/`). A copy anywhere else (this skill's `scripts/`, a remote shell's scratch folder) would create a new empty database beside itself, so a copy always gets `--db <root>/languages.db`. Copy `lesson_check.py` next to it - `brief` uses it to list the last lessons' places.
- `--db` and `--today` go **before** the command: `tutor.py --today 2026-11-27 brief french`.
- JSON input comes from `--file <path>` or stdin.

**Every session starts with `tutor.py brief <language>`** (SKILL.md §1b). It runs `check` first: a line «БАЗА ПОВРЕЖДЕНА» means rows break the rules - run `tutor.py check <language>`, show the learner the problems and don't write until they are understood.

## Tables

- **languages** - one row per language: code, label (the language's name in the explanation language, e.g. «Французский»), target_lang (`fr`), level, explain_lang, learner's name, started, workbook_url, paused_at (where a paused lesson stopped).
- **topics** - the roadmap: position, title, grammar, status `done` / `current` / `next` / `planned`. Titles and grammar in the explanation language.
- **lessons** - one row per lesson or separate exam: id (`fr-intro-6`), topic, part, title, started, finished, status `in_progress` / `done`, kind `lesson` / `exam` / `retake`, exam_score / exam_max / passed, result_note, recap (the Finish page's text), lesson_json (the whole lesson as set in the workbook), log_md (the old session file, for migrated lessons).
- **sections** - one row per lesson step (`vocab`, `grammar`, `cards-start`, ...): status `open` / `done` / `skipped`, score / max, drill score, checked_by `page` / `tutor`, the learner's answers and the check's feedback (JSON), tutor_note (your correction of the page's check), audio path, every other field of the page's document kept whole (role-play turns, cards, pronunciation notes).
- **words** - the vocabulary: word, translation, gender, pos, example, example_translation, notes, topic, added, status `queued` / `learning`, Leitner box, next_review, last result, right / wrong / nearly counts. One row per word: `l'île` / `l’île`, `le / la collègue`, `collègue (f)` are the same word.
- **mistakes** - recurring errors, one row per rule: rule (the heading, in the explanation language), count, last, status `active` / `fixed?` / `fixed` / `later` (+ later_unit `G5`), streak, note.
- **mistake_examples** - dated examples of each rule, with the lesson they came from.
- **course_units** - this learner's position in the course: unit (`G5`, `P2`), status `-` / `current` / `review` / `done` / `known` / `partly`, date, score, note (dated history lines). A unit without a row is `-`.
- **level_history** - date, level, why.
- **notes** - your memory that fits no field: kind `preference` (likes short readings, asked for "harder") or `open_item` (a skipped step to bring back, something promised), created, closed.

## Commands

Read:

| Command | Purpose |
|---|---|
| `languages` | every language: code, label, level, explain_lang, name, workbook_url, paused_at |
| `brief french` | session start: problems, level, workbook URL, where a pause stopped, current lesson, sitting and step (`fr-people-2 · Люди вокруг · sitting 2/3 «Потренировать» · step 6/11: <label>`; no sitting for a lesson without `parts`), the short text (`short text: last in fr-intro-6 (2026-11-20), 2 lessons ago` or `short text: never yet`, then `→ include a short text in the next lesson` when it is due - SKILL.md §3), roadmap, open notes (with ids), top mistakes with 2 examples, course units in use, word counts, last 3 lessons with their places |
| `check [french]` | validates every row; `{"ok": true}` or the problem rows |
| `lesson-show french --id fr-intro-6` | one lesson: steps with scores, tutor notes, role-play turns, pronunciation notes, recap, log |
| `lesson-export french --last 3 --out-dir <tmp>` (or `--id <id>`) | writes `<id>.lesson.json` files - for `lesson_check.py --previous` |
| `word-due french [--limit 15] [--topic car]` | due words, weakest first |
| `word-deck french [--limit 12] [--min 6]` | the review deck: due words topped up with the weakest; `--added 2026-11-27` or `--topic car` = a lesson's new words |
| `word-known french` | every taught word (tab-separated) - to avoid re-teaching |
| `word-queue french [--limit 20]` | words noted to learn but not taught yet, oldest first |
| `word-stats french` | box counts, due today / this week, accuracy |
| `mistake-list french [--status active] [--limit 200]` | every rule (rule, count, last, status, later_unit, streak, note), most frequent first - `brief` shows only the top 8 |
| `dash french --out <file>` | builds the workbook's `dash/<language>` document (workbook.md) |

Write:

| Command | Purpose | Example |
|---|---|---|
| `init` | a new language | `init french --label Французский --target-lang fr --level A1 --explain-lang Russian [--name Анна] [--workbook-url <url>]` |
| `language-set` | explanation language, learner's name, label, workbook URL, pause - only the options given change (level: `level-set`) | `language-set french --explain-lang English` · `--workbook-url <url>` · `--paused-at "sitting 2, translation half done"` · `--clear-pause` |
| `level-set` | level change + history row | `level-set french --level A1 --date 2026-11-27 --why "placement 9/15"` |
| `topic-plan` | add / re-plan roadmap rows; rows already `done` are kept | `topic-plan french --file plan.json` with `[{"position": 3, "title": "Моё утро", "grammar": "возвратные глаголы", "status": "next"}]` |
| `note-add` / `note-close` | preference or open item / close one by its id from `brief` | `note-add french --kind preference --text "просит тексты короче"` · `note-close french --id 4 --date 2026-11-27` |
| `lesson-start` | a lesson exists (needed before any of its steps can be saved or synced) | `lesson-start french --id fr-people-2 --title "Люди вокруг" --started 2026-11-27 --topic-position 6 [--part 2] [--kind lesson\|exam\|retake]` |
| `lesson-save` | stores the lesson JSON (its `id` must equal `--id`) | `lesson-save french --id fr-people-2 --file lesson.json` |
| `section-save` | one step's result, in the page's document shape (below) | `section-save french --id fr-people-2 --key writing --file writing.json` |
| `section-fix` | corrects a page check: score and your note; nothing else changes | `section-fix french --id fr-people-2 --key reading --score 5 --max 6 --note "Q3 верно: ответ есть в тексте"` |
| `lesson-reset` | a lesson started over: removes its steps' results, sets it `in_progress` again and clears its finished date and recap; keeps its lesson JSON, words and their grades, mistakes, notes (with a workbook, the whole procedure is in workbook.md, "Starting a lesson over" - sync first) | `lesson-reset french --id fr-people-2` |
| `lesson-finish` | closes a lesson; exam result | `lesson-finish french --id fr-people-2 --finished 2026-11-27 [--exam-score 17 --exam-max 20 --passed 1 --result-note "сдан, слова 8/10"] [--recap-file recap.md]` |
| `word-add` | new words (JSON object or list: word, translation, gender, pos, example, example_translation, notes, topic) | `word-add french --topic people --queue --file words.json` |
| `word-edit` | fixes a word's fields (not the word itself); only the options given change | `word-edit french --word "la voisine" --translation соседка [--gender f] [--pos noun] [--example …] [--example-translation …] [--notes …] [--topic people]` |
| `word-teach` | queued words studied in a lesson → box 1, due tomorrow | `word-teach french --topic people --words "le voisin; la voisine"` |
| `word-grade` | Leitner grades: `{"le voisin": "right", "la rue": "nearly"}` or `[{"word", "result"}]` | `word-grade french --file grades.json` |
| `mistake-add` | a new rule | `mistake-add french --rule "Артикль перед профессией после être" [--status later --later-unit G5]` |
| `mistake-set` | a rule's status, later_unit, note - e.g. `later` → `active` once its unit is taught | `mistake-set french --rule "<rule>" --status active --clear-later-unit [--note "…"]` |
| `mistake-log` | one more error on a rule: count +1, dated example, streak 0, status `active` (a `later` rule stays `later`) | `mistake-log french --rule "<rule>" --date 2026-11-27 --lesson fr-people-2 --text "«Je suis un docteur» → Je suis docteur"` |
| `mistake-check` | an item aimed at a rule: right → streak; wrong → like `mistake-log` (`--text` needed) | `mistake-check french --rule "<rule>" --result right --date 2026-11-27 --lesson fr-people-2` |
| `course-set` | a unit's status; adds a dated line to its note, keeps the old ones | `course-set french --unit G5 --status done --date 2026-11-27 --score 8/10 [--note "part 2/2"]` |
| `sync` | applies the workbook's dump (workbook.md) | `sync french --dump <dir>` |

Codes the commands accept: lesson kind `lesson` / `exam` / `retake`; section status `open` / `done` / `skipped`; topic status `done` / `current` / `next` / `planned`; course status `-` / `current` / `review` / `done` / `known` / `partly`; mistake status `active` / `fixed?` / `fixed` / `later`; note kind `preference` / `open_item`; gender `m` / `f` / `n`.

### A step's result (`section-save`)

The same JSON as the page's `sub` document: `{"section": "<key>", "kind": "lesson", "label": "Заход 3 · Короткий текст", "status": "done", "answers": {...}, "feedback": {"score": 6, "total": 8, "items": [...], "summary": "...", "mistakes": [...]}, "drill_score": "3/4"}` - `kind` and `label` are required; `status` only `open` / `done` / `skipped`; for flashcards `cards` gives the score. Any other field (`turns`, `pronunciation: {"by": "tutor", "transcript_heard": "...", "notes": ["..."]}`, `text`) is kept whole. Saving the same key again replaces the step. For a step that came from the workbook, start from its dumped sub file and keep its `updated` field, so the next `sync` knows it is already applied.

## Words - Leitner rules

- `word`: nouns with their article (la voiture, el coche, das Auto); verbs in the infinitive; phrases as taught. `translation` in the explanation language. `topic` = the topic slug; words met outside a lesson (e.g. in a correction) use `misc`.
- `queued` = noted to learn (picked in the workbook, prepared for a lesson): never due, never in a review deck. It can be in this lesson's `cards-new`, and the learner may grade it there before `word-teach`: grading a queued word teaches it (`learning`, from box 1). `word-teach` makes it `learning`, box 1, due tomorrow.
- Boxes 1-5; days to next review after landing in a box: 1, 3, 7, 14, 30. Right → box+1 (max 5), at most one promotion per day (review deck + exam on the same day count once). Nearly → same box, due tomorrow. Wrong → box 1, due tomorrow.
- `word-add` on a word that exists already skips it (`skipped` in the output); a queued word added without `--queue` is taught with the new values.

## Mistakes - count and streak

**Log a mistake the first time you see it** in a writing / speaking / translation answer too: if `brief` (or a failed `mistake-log`, which lists the closest rules) shows no fitting rule, `mistake-add` it, then `mistake-log` the example (count: 1) - so the second occurrence is recognisable as recurring. Don't log pure typos. Keep one rule per construction: reuse the existing rule's exact text rather than adding a near-duplicate.

**Streak and `fixed?`.** `streak` = lessons in a row in which the learner got the construction right on the first try in an item aimed at it (a construction card, a translation sentence, an exam item) - recorded with `mistake-check`.
- Right → `mistake-check --result right` → streak +1, at most +1 per lesson (always pass `--lesson`, or one lucky lesson counts several times). At streak 3 the rule becomes `fixed?`.
- Wrong or nearly, or the same error in free writing / speaking → `mistake-check --result wrong --text "..."` or `mistake-log`: streak 0, count +1, a dated example, `status: active` again.
- A `fixed?` rule still comes back as one construction card every 4-5 lessons; a miss makes it `active` again; three more right answers (streak 6) make it `fixed`.

**Grammar not taught yet** (SKILL.md, "Only taught grammar counts"): the rule is `later` - `mistake-add --status later --later-unit G5` when it doesn't exist yet. `mistake-log` the slip as usual: on a `later` rule it adds the example and counts it but keeps the rule `later` (streak unchanged), so it is not treated as a failure. Once the unit is taught (`course-set ... done`), switch its waiting rules (`mistake-list --status later`) with `mistake-set --status active --clear-later-unit`.
