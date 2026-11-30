import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tutor
from test_words import WordTestCase


class LessonTestCase(WordTestCase):
    def start(self, lesson_id="demo-1", day="2026-01-15", *flags):
        code, out, err = self.run_on(day, "lesson-start", "french", "--id", lesson_id, "--title", "Demo", "--started", day, *flags)
        self.assertEqual(code, 0, err)

    def section(self, lesson_id, key, **doc):
        doc.setdefault("kind", "lesson")
        doc.setdefault("label", "Step")
        doc.setdefault("status", "done")
        doc["section"] = key
        code, out, err = self.run_on("2026-01-15", "section-save", "french", "--id", lesson_id, "--key", key,
                                     "--file", self.write_json(doc))
        self.assertEqual(code, 0, err)
        return json.loads(out)


class SectionTests(LessonTestCase):
    def test_section_save_scores_from_feedback(self):
        self.start()
        self.section("demo-1", "translation", feedback={"score": 8, "total": 10, "items": []}, drill_score="4/5",
                     answers={"1": "x"})
        self.assertEqual(self.query("SELECT score, max, status, drill_score, drill_max, checked_by, answers_json "
                                    "FROM sections"), [(8, 10, "done", 4, 5, "tutor", '{"1": "x"}')])

    def test_section_save_flashcards(self):
        self.start()
        cards = {"a": {"first": "right"}, "b": {"first": "wrong"}, "c": {"first": "right", "attempts": 2}}
        self.section("demo-1", "cards", kind="flashcards", cards=cards)
        self.assertEqual(self.query("SELECT score, max FROM sections"), [(2, 3)])

    def test_section_save_again_replaces_and_keeps_tutor_fields(self):
        self.start()
        self.section("demo-1", "s", feedback={"score": 1, "total": 2})
        self.run_on("2026-01-15", "section-fix", "french", "--id", "demo-1", "--key", "s", "--note", "ok")
        self.section("demo-1", "s", feedback={"score": 2, "total": 2})
        self.assertEqual(self.query("SELECT score, tutor_note, COUNT(*) FROM sections"), [(2, "ok", 1)])

    def test_section_save_fractional_score_and_missing_total(self):
        self.start()
        self.section("demo-1", "writing", feedback={"score": 0.75, "total": 1})
        self.section("demo-1", "speaking", feedback={"score": 3, "items": [{}, {}, {}, {}, {}, {}]})
        self.section("demo-1", "reading", feedback={"score": 2})
        self.assertEqual(self.query("SELECT key, score, max FROM sections ORDER BY key"),
                         [("reading", 2, None), ("speaking", 3, 6), ("writing", 0.75, 1)])
        code, out, err = self.run_cmd("check", "french")
        self.assertEqual(code, 0, out)

    def test_section_save_keeps_fields_without_column(self):
        self.start()
        turns = [{"who": "Léon", "text": "Bonjour !"}, {"who": "learner", "text": "Salut."}]
        self.section("demo-1", "roleplay", turns=turns, audio={"url": "/_blob/x", "name": "a.m4a"}, synced=True,
                     updated="2026-01-15T10:00:00Z", answers={"1": "x"})
        self.assertEqual(self.query("SELECT audio_path, extra_json FROM sections"),
                         [("/_blob/x", json.dumps({"turns": turns, "audio": {"url": "/_blob/x", "name": "a.m4a"}},
                                                  ensure_ascii=False))])
        self.section("demo-1", "vocab", audio="/_blob/y")
        self.assertEqual(self.query("SELECT audio_path, extra_json FROM sections WHERE key = 'vocab'"), [("/_blob/y", None)])

    def test_section_fix_accepts_fractional_score(self):
        self.start()
        self.section("demo-1", "writing", feedback={"score": 0, "total": 1})
        code, _, err = self.run_on("2026-01-15", "section-fix", "french", "--id", "demo-1", "--key", "writing",
                                   "--score", "0.5", "--max", "1", "--note", "half")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query('SELECT score, "max" FROM sections'), [(0.5, 1)])
        code, _, err = self.run_on("2026-01-15", "section-fix", "french", "--id", "demo-1", "--key", "writing",
                                   "--score", "half", "--note", "x")
        self.assertEqual(code, 2)
        self.assertIn("score", err)

    def test_section_save_rejects_bad_docs(self):
        self.start()
        for doc in ({"kind": "lesson", "label": "L", "status": "checked", "section": "s"},
                    {"kind": "lesson", "label": "L", "status": "done", "section": "s", "drill_score": "five"},
                    {"kind": "lesson", "label": "L", "status": "done", "section": "other"}):
            code, _, err = self.run_on("2026-01-15", "section-save", "french", "--id", "demo-1", "--key", "s",
                                       "--file", self.write_json(doc))
            self.assertEqual(code, 2)
        code, _, err = self.run_on("2026-01-15", "section-save", "french", "--id", "nope", "--key", "s",
                                   "--file", self.write_json({"kind": "lesson", "label": "L", "status": "done"}))
        self.assertEqual(code, 2)
        self.assertIn("nope", err)
        self.assertEqual(self.query("SELECT COUNT(*) FROM sections"), [(0,)])
        conn = tutor.connect(self.db)
        with self.assertRaises(tutor.Invalid):
            tutor.save_section(conn, "french", "demo-1", {"kind": "lesson", "label": "L", "status": "done"}, "page")
        conn.close()

    def test_section_fix_keeps_answers(self):
        self.start()
        self.section("demo-1", "s", feedback={"score": 1, "total": 2}, answers={"1": "x"})
        code, _, err = self.run_on("2026-01-15", "section-fix", "french", "--id", "demo-1", "--key", "s",
                                   "--score", "2", "--note", "second item was fine")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query("SELECT score, max, answers_json, tutor_note, checked_by FROM sections"),
                         [(2, 2, '{"1": "x"}', "second item was fine", "tutor")])
        code, _, _ = self.run_on("2026-01-15", "section-fix", "french", "--id", "demo-1", "--key", "zzz", "--note", "n")
        self.assertEqual(code, 2)


class MistakeTests(LessonTestCase):
    def add_rule(self, rule="gender of nouns"):
        code, _, err = self.run_on("2026-01-15", "mistake-add", "french", "--rule", rule)
        self.assertEqual(code, 0, err)

    def log(self, day="2026-01-15", rule="gender of nouns"):
        code, out, err = self.run_on(day, "mistake-log", "french", "--rule", rule, "--date", day, "--text", "une livre")
        self.assertEqual(code, 0, err)

    def check(self, result, lesson, day="2026-01-15", *flags):
        code, out, err = self.run_on(day, "mistake-check", "french", "--rule", "gender of nouns", "--result", result,
                                     "--date", day, "--lesson", lesson, *flags)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_mistake_log_resets_streak(self):
        self.add_rule()
        self.start("l1")
        self.query("SELECT 1")
        self.log()
        self.check("right", "l1")
        self.log("2026-01-16")
        self.assertEqual(self.query("SELECT count, last, status, streak FROM mistakes"), [(2, "2026-01-16", "active", 0)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM mistake_examples"), [(2,)])

    def test_mistake_check_streak_to_fixed_q_and_fixed(self):
        self.add_rule()
        for i in range(1, 7):
            self.start("l%d" % i)
        self.check("right", "l1")
        again = self.check("right", "l1")
        self.assertFalse(again["counted"])
        self.assertEqual(again["streak"], 1)
        self.assertEqual(self.check("right", "l2")["status"], "active")
        self.assertEqual(self.check("right", "l3")["status"], "fixed?")
        self.assertEqual(self.check("right", "l4")["status"], "fixed?")
        self.assertEqual(self.check("right", "l5")["status"], "fixed?")
        self.assertEqual(self.check("right", "l6")["status"], "fixed")
        self.assertEqual(self.query("SELECT status, streak FROM mistakes"), [("fixed", 6)])

    def test_wrong_check_is_a_logged_mistake(self):
        self.add_rule()
        self.start("l1")
        out = self.check("wrong", "l1", "2026-01-15", "--text", "un voiture")
        self.assertEqual((out["count"], out["status"], out["streak"]), (1, "active", 0))
        self.assertEqual(self.query("SELECT lesson_id, text FROM mistake_examples"), [("l1", "un voiture")])
        code, _, _ = self.run_on("2026-01-15", "mistake-check", "french", "--rule", "gender of nouns",
                                 "--result", "wrong", "--date", "2026-01-15")
        self.assertEqual(code, 2)

    def test_mistake_unknown_rule_suggests(self):
        for rule in ("gender of nouns", "gender of adjectives", "elision", "a", "b", "c", "d"):
            self.add_rule(rule)
        code, _, err = self.run_on("2026-01-15", "mistake-log", "french", "--rule", "gender nouns",
                                   "--date", "2026-01-15", "--text", "x")
        self.assertEqual(code, 2)
        self.assertIn("gender of nouns | gender of adjectives", err)
        self.assertEqual(len(err.split("closest: ")[1].strip().split(" | ")), 5)


    def test_mistake_list_by_count_and_status(self):
        for rule in ("gender of nouns", "elision"):
            self.add_rule(rule)
        self.run_on("2026-01-15", "mistake-add", "french", "--rule", "partitive", "--status", "later", "--later-unit", "G5")
        self.log()
        self.log("2026-01-16")
        self.log(rule="elision")
        code, out, err = self.run_on("2026-01-16", "mistake-list", "french")
        self.assertEqual(code, 0, err)
        rows = json.loads(out)
        self.assertEqual([(r["rule"], r["count"]) for r in rows], [("gender of nouns", 2), ("elision", 1), ("partitive", 0)])
        self.assertEqual(rows[2], {"rule": "partitive", "count": 0, "last": None, "status": "later", "later_unit": "G5",
                                   "streak": 0, "note": None})
        code, out, _ = self.run_on("2026-01-16", "mistake-list", "french", "--status", "later")
        self.assertEqual([r["rule"] for r in json.loads(out)], ["partitive"])
        self.assertEqual(self.run_on("2026-01-16", "mistake-list", "french", "--status", "gone")[0], 2)

    def test_mistake_set_later_to_active(self):
        self.run_on("2026-01-15", "mistake-add", "french", "--rule", "partitive", "--status", "later", "--later-unit", "G5")
        code, _, err = self.run_on("2026-01-15", "mistake-set", "french", "--rule", "partitive", "--status", "active",
                                   "--clear-later-unit", "--note", "G5 taught")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query("SELECT status, later_unit, note, count FROM mistakes"), [("active", None, "G5 taught", 0)])

    def test_mistake_set_rejects_bad_calls(self):
        self.add_rule()
        code, _, err = self.run_on("2026-01-15", "mistake-set", "french", "--rule", "gender nouns", "--status", "fixed")
        self.assertEqual(code, 2)
        self.assertIn("closest: gender of nouns", err)
        self.assertEqual(self.run_on("2026-01-15", "mistake-set", "french", "--rule", "gender of nouns")[0], 2)
        self.assertEqual(self.run_on("2026-01-15", "mistake-set", "french", "--rule", "gender of nouns",
                                     "--status", "gone")[0], 2)
        self.assertEqual(self.query("SELECT status FROM mistakes"), [("active",)])

    def test_mistake_log_on_later_rule_keeps_later(self):
        self.run_on("2026-01-15", "mistake-add", "french", "--rule", "partitive", "--status", "later", "--later-unit", "G5")
        self.log(rule="partitive")
        self.assertEqual(self.query("SELECT count, last, status, later_unit, streak FROM mistakes"),
                         [(1, "2026-01-15", "later", "G5", 0)])
        self.assertEqual(self.query("SELECT text FROM mistake_examples"), [("une livre",)])

class CourseTests(LessonTestCase):
    def test_course_set_appends_history(self):
        self.run_on("2026-01-15", "course-set", "french", "--unit", "G5", "--status", "current", "--date", "2026-01-15")
        code, _, err = self.run_on("2026-01-20", "course-set", "french", "--unit", "G5", "--status", "done",
                                   "--date", "2026-01-20", "--score", "7/10", "--note", "ok")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query("SELECT status, date, score, note FROM course_units"),
                         [("done", "2026-01-20", "7/10", "2026-01-15: current\n2026-01-20: done 7/10 ok")])

    def test_level_set_records_history(self):
        self.run_on("2026-01-20", "level-set", "french", "--level", "A2", "--date", "2026-01-20", "--why", "exam")
        self.assertEqual(self.query("SELECT level FROM languages"), [("A2",)])
        self.assertEqual(self.query("SELECT date, level, why FROM level_history"), [("2026-01-20", "A2", "exam")])

    def test_topic_plan_keeps_done(self):
        plan = [{"position": 1, "title": "One", "grammar": None, "status": "done"},
                {"position": 2, "title": "Two", "grammar": "g", "status": "next"}]
        first = self.run_on("2026-01-15", "topic-plan", "french", "--file", self.write_json(plan))
        self.assertEqual(json.loads(first[1])["added"], [1, 2])
        plan[0]["title"] = "Changed"
        plan[1]["title"] = "Two b"
        out = self.run_on("2026-01-15", "topic-plan", "french", "--file", self.write_json(plan))
        self.assertEqual(json.loads(out[1]), {"added": [], "updated": [2], "kept": [1]})
        self.assertEqual(self.query("SELECT position, title FROM topics ORDER BY position"), [(1, "One"), (2, "Two b")])

    def test_notes_add_and_close(self):
        code, out, _ = self.run_on("2026-01-15", "note-add", "french", "--kind", "open_item", "--text", "redo step 3")
        note_id = json.loads(out)["id"]
        self.assertEqual(self.run_on("2026-01-16", "note-close", "french", "--id", str(note_id), "--date", "2026-01-16")[0], 0)
        self.assertEqual(self.query("SELECT kind, created, closed FROM notes"), [("open_item", "2026-01-15", "2026-01-16")])
        self.assertEqual(self.run_on("2026-01-16", "note-close", "french", "--id", str(note_id), "--date", "2026-01-16")[0], 2)


class LessonCommandTests(LessonTestCase):
    def test_lesson_start_finish_show(self):
        self.run_on("2026-01-15", "topic-plan", "french", "--file",
                    self.write_json([{"position": 3, "title": "T", "grammar": None, "status": "current"}]))
        self.start("demo-1", "2026-01-15", "--topic-position", "3", "--part", "1")
        self.assertEqual(self.query("SELECT status, kind, part, topic_id IS NOT NULL FROM lessons"),
                         [("in_progress", "lesson", 1, 1)])
        self.section("demo-1", "vocab", feedback={"score": 3, "total": 4})
        recap = os.path.join(self.dir.name, "recap.md")
        with open(recap, "w", encoding="utf-8") as f:
            f.write("Recap text")
        code, _, err = self.run_on("2026-01-16", "lesson-finish", "french", "--id", "demo-1", "--finished", "2026-01-16",
                                   "--exam-score", "7", "--exam-max", "10", "--passed", "1", "--recap-file", recap)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query("SELECT status, finished, exam_score, passed, recap FROM lessons"),
                         [("done", "2026-01-16", 7, 1, "Recap text")])
        code, out, _ = self.run_on("2026-01-16", "lesson-show", "french", "--id", "demo-1")
        self.assertEqual(code, 0)
        self.assertIn("vocab\tlesson\tdone\t3/4", out)
        self.assertIn("Recap text", out)

    def test_lesson_show_prints_turns_pronunciation_and_digest(self):
        self.start()
        self.section("demo-1", "roleplay", turns=[{"who": "Léon", "text": "Bonjour !"}],
                     pronunciation={"by": "tutor", "transcript_heard": "bonjour", "notes": ["r trop dur"]})
        digest = [{"key": "vocab", "title": "Слова", "status": "done", "score": "3/4", "summary": "хорошо"}]
        conn = tutor.connect(self.db)
        with conn:
            conn.execute("UPDATE lessons SET finish_json = ?", (json.dumps({"digest": digest}),))
        conn.close()
        code, out, _ = self.run_on("2026-01-16", "lesson-show", "french", "--id", "demo-1")
        self.assertEqual(code, 0)
        self.assertIn("## roleplay: turns\nLéon: Bonjour !", out)
        self.assertIn("## roleplay: pronunciation (tutor)\nheard: bonjour\n- r trop dur", out)
        self.assertIn("## finish digest\nvocab · Слова · done · 3/4 — хорошо", out)

    def test_lesson_start_rejects_bad_input(self):
        self.start()
        for flags in (("--id", "demo-1"), ("--id", "x", "--topic-position", "9"), ("--id", "y", "--kind", "party")):
            code, _, _ = self.run_on("2026-01-15", "lesson-start", "french", "--title", "T", "--started", "2026-01-15", *flags)
            self.assertEqual(code, 2)
        self.assertEqual(self.query("SELECT COUNT(*) FROM lessons"), [(1,)])

    def test_lesson_save_id_mismatch_rejected(self):
        self.start()
        code, _, err = self.run_on("2026-01-15", "lesson-save", "french", "--id", "demo-1",
                                   "--file", self.write_json({"id": "other"}))
        self.assertEqual(code, 2)
        self.assertIn("demo-1", err)
        self.assertEqual(self.query("SELECT lesson_json FROM lessons"), [(None,)])

    def test_lesson_export_roundtrip(self):
        self.start("demo-1", "2026-01-15")
        self.start("demo-2", "2026-01-16")
        doc = {"id": "demo-1", "title": "Привет", "items": [1, 2]}
        self.run_on("2026-01-15", "lesson-save", "french", "--id", "demo-1", "--file", self.write_json(doc))
        out_dir = os.path.join(self.dir.name, "out")
        code, out, err = self.run_on("2026-01-15", "lesson-export", "french", "--id", "demo-1", "--out-dir", out_dir)
        self.assertEqual(code, 0, err)
        path = json.loads(out)["files"][0]
        self.assertEqual(os.path.basename(path), "demo-1.lesson.json")
        with open(path, encoding="utf-8") as f:
            self.assertEqual(json.load(f), doc)
        code, out, _ = self.run_on("2026-01-15", "lesson-export", "french", "--last", "5", "--out-dir", out_dir)
        self.assertEqual(len(json.loads(out)["files"]), 1)
        self.assertEqual(self.run_on("2026-01-15", "lesson-export", "french", "--id", "demo-2", "--out-dir", out_dir)[0], 2)


class CountArgumentTests(LessonTestCase):
    def test_counts_must_be_positive(self):
        out_dir = os.path.join(self.dir.name, "out")
        for argv in (("word-queue", "french", "--limit"), ("word-due", "french", "--limit"),
                     ("word-deck", "french", "--limit"), ("word-known", "french", "--limit"),
                     ("mistake-list", "french", "--limit"), ("lesson-export", "french", "--out-dir", out_dir, "--last")):
            for value in ("-1", "0"):
                with self.assertRaises(SystemExit) as raised:
                    self.run_on("2026-01-15", *(argv + (value,)))
                self.assertEqual(raised.exception.code, 2, (argv, value))


class LessonResetTests(LessonTestCase):
    def test_lesson_reset_keeps_words_and_mistakes(self):
        self.start()
        self.run_on("2026-01-15", "lesson-save", "french", "--id", "demo-1",
                    "--file", self.write_json({"id": "demo-1", "sections": [{"key": "a"}, {"key": "b"}]}))
        self.section("demo-1", "a", kind="flashcards", cards={"chat": {"first": "right"}})
        self.section("demo-1", "b")
        self.run_on("2026-01-15", "lesson-finish", "french", "--id", "demo-1", "--finished", "2026-01-15")
        conn = tutor.connect(self.db)
        with conn:
            conn.execute("INSERT INTO words (language, norm, word, translation, status, box, next_review) "
                         "VALUES ('french', 'chat', 'chat', 'cat', 'learning', 3, '2026-01-20')")
            conn.execute("INSERT INTO mistakes (language, rule, count, status) VALUES ('french', 'r', 1, 'active')")
            conn.execute("UPDATE lessons SET recap = 'r', finish_json = '{}', log_md = 'log' WHERE id = 'demo-1'")
        conn.close()
        words = self.query("SELECT * FROM words")
        mistakes = self.query("SELECT * FROM mistakes")
        code, out, err = self.run_on("2026-01-15", "lesson-reset", "french", "--id", "demo-1")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), {"lesson": "demo-1", "sections_removed": 2})
        self.assertEqual(self.query("SELECT COUNT(*) FROM sections"), [(0,)])
        self.assertEqual(self.query("SELECT status, finished, recap, finish_json, log_md, lesson_json IS NOT NULL "
                                    "FROM lessons"), [("in_progress", None, None, None, "log", 1)])
        self.assertEqual(self.query("SELECT * FROM words"), words)
        self.assertEqual(self.query("SELECT * FROM mistakes"), mistakes)

    def test_lesson_reset_unknown_lesson_exit_2(self):
        code, _, err = self.run_on("2026-01-15", "lesson-reset", "french", "--id", "nope")
        self.assertEqual(code, 2)
        self.assertIn("nope", err)


if __name__ == "__main__":
    unittest.main()
