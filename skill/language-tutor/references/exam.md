# End-of-topic exam (and quick quizzes)

## Its own sitting

The exam is sitting 4, «Экзамен», of the topic's last lesson (that lesson's `parts` has 4 entries; no other lesson has it), after sitting 3. In the workbook it is two sections, both `kind: "exam"`: `exam` (blocks A-D and F) and `exam-retelling` (block E, by voice). The retelling needs its own section: the page treats every item of a section with a `point` item as a voice task point.

## Composition - 15-20 points, mostly choice

| Block | Items | Format |
|---|---|---|
| A. Flashcards | 5-6 | `choice`: 3 target → explanation language, 3 explanation → target (options with article/gender look-alikes) |
| B. Multiple choice | 3-4 | incl. 1-2 picture-based: "Which one is *la voiture*?" options 🚗 / 🚌 / 🚲 / 🚕 |
| C. Fill in the blank | 3 | `choice` with one `___`, on today's grammar rule(s): "C'est la porte ___ voiture." |
| D. Translate a sentence | 2 | typed (`text`): explanation language → target, using topic words + grammar |
| E. Retell a text | 3 `point` items + one `upload` (3 points) | **by voice**, 3-5 sentences in the target language about this lesson's reading - section `exam-retelling`, in the speaking format |
| F. Listening | 1-2 | `choice` questions on a new 2-3 line clip in the exam's material (or this lesson's listening dialogue, replay allowed once) |

Total the points so the maximum is 15-20 (`exam` + `exam-retelling`). The retelling's `point` items are what it must cover (who, where, what happened…), one point each; its rubric states this scoring and gives a model sentence per point: 1 point per `point` item - it counts when its content is there and understandable, nothing invented. Language mistakes in the retelling are corrected but cost the point only when they hide the meaning. Never a `long` item: the retelling is spoken (`lesson_check.py` reports an ERROR for any item in `exam-retelling` other than `point` + one `upload`).

**Only ask about what the learner has in front of them or saw in this lesson.** The reading was in sitting 1 - often days ago - so `exam-retelling`'s material always shows the text again (the material hides on Continue); to cover a text from an earlier lesson of the topic ("Léa at the station café"), put that one there instead - never name a story, dialogue or word list and expect the learner to remember it.

Prefer words the learner got wrong earlier in the lesson and grammar among the learner's recurring mistakes (`tutor.py brief`).

## Delivery

- With a workbook (workbook.md), write the exam there: the `exam` section with blocks A-D and F, then the `exam-retelling` section; `choice` items with emoji options are the picture questions. Without one, present it in chat in blocks (A+B, then C+D, then F, then the retelling as one voice message), not all 20 at once and not one per message. Multiple-choice and picture items work best with a tappable question tool (e.g. AskUserQuestion, up to 4 questions per call) - put the target word in the question and pictures/emoji as the option labels.
- No hints or corrections inside a section. In the workbook the page checks `exam` on its own and shows its feedback and drill before `exam-retelling`; inline, give all feedback at the end. Accept answers with only a missing accent, but note it. A wrong article/gender on a noun counts as wrong for gendered languages (it's the point of learning it with the article) - say so once at the start.

## Result

```
Exam - The car - 17/20 (85%) ✓ pass

Wrong:
- A4 "le volant" → you wrote "wheel"; volant = steering wheel, la roue = wheel.
- C2 "C'est la porte de le garage" → du garage: de + le contracts to du.
- F1 closing time: the audio said 19h (dix-neuf heures), not 18h.

Words back into review sooner: le volant, la roue
```

Then:
1. `tutor.py word-grade` with every vocabulary item the exam touched (right / nearly / wrong) - `sync` does it for the workbook's flashcard decks only.
2. `tutor.py lesson-finish <language> --id <id> --finished <today> --exam-score 17 --exam-max 20 --passed 1 --result-note "<short verdict, per-part scores>"` (the score of `exam` + `exam-retelling`); `topic-plan` the topic `done` and the next one `current`.
3. The exam's items, answers and result are its two sections, `exam` and `exam-retelling` (`sync`, or inline `section-save`). The retelling's recording comes back like speaking's (`awaiting_transcript` or `audio` in the sync report - workbook.md).
4. `tutor.py mistake-log` for every real grammar error (`mistake-add` first for a new rule).
5. < 80%: offer a redo of only the failed items' material (re-explain the rule, 4-6 new items of the same type), then re-score those items. Record both scores ("62% → redo 5/6").
6. Check the level-up rule in cefr.md.

## Quick vocabulary quiz ("quiz me on my words")

- Words: `tutor.py word-due <language> --limit 15`; if fewer than 8 are due, top up with the lowest-box, most-wrong words (`tutor.py word-deck <language> --limit 15 --min 8` does both) and say so.
- 10-15 items, mixed: flashcards both directions, picture multiple choice for concrete nouns, a gap-fill using the word's example sentence. Present in 2-3 blocks.
- Grade with `tutor.py word-grade` (the grades are the record), show score, which words moved up/down a box, and when the next review is due.
