import json
import os
import sqlite3
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_lessons import LessonTestCase

TODAY = "2026-01-15"


class DashTestCase(LessonTestCase):
    def sql(self, statement, params=()):
        conn = sqlite3.connect(self.db)
        with conn:
            conn.execute(statement, params)
        conn.close()

    def add_word(self, word, status, box, next_review=None):
        self.sql("INSERT INTO words (language, norm, word, translation, status, box, next_review) "
                 "VALUES ('french', ?, ?, 'tr', ?, ?, ?)", (word, word, status, box, next_review))

    def save_lesson_json(self, lesson_id, sections):
        doc = {"id": lesson_id, "sections": sections}
        code, _, err = self.run_on(TODAY, "lesson-save", "french", "--id", lesson_id, "--file", self.write_json(doc))
        self.assertEqual(code, 0, err)

    def dash(self):
        out = os.path.join(self.dir.name, "dash.json")
        code, _, err = self.run_on(TODAY, "dash", "french", "--out", out)
        self.assertEqual(code, 0, err)
        with open(out, encoding="utf-8") as f:
            return json.load(f)

    def brief(self):
        code, out, err = self.run_on(TODAY, "brief", "french")
        self.assertEqual(code, 0, err)
        return out


class DashTests(DashTestCase):
    def test_dash_empty_language(self):
        doc = self.dash()
        self.assertEqual(doc, {
            "language": "french", "label": "French", "name": None, "level": "A1", "explain_lang": "Russian",
            "target_lang": "fr", "current": None,
            "stats": {"lessons_done": 0, "avg_percent": None, "words_learned": 0, "due_today": 0, "words_total": 0},
            "mistakes": [], "sessions": [], "words": [], "roadmap": [], "updated": TODAY,
        })

    def test_dash_word_statuses(self):
        self.add_word("b-queued", "queued", 0)
        self.add_word("a-box3", "learning", 3, "2026-01-10")
        self.add_word("c-box5", "learning", 5, "2026-03-01")
        self.add_word("a-box1", "learning", 1, "2026-01-20")
        doc = self.dash()
        self.assertEqual([(w["word"], w["status"], w["next_review"]) for w in doc["words"]], [
            ("b-queued", "new", None), ("a-box1", "progress", "2026-01-20"),
            ("a-box3", "progress", "2026-01-10"), ("c-box5", "learned", "2026-03-01")])
        self.assertEqual(doc["stats"]["words_learned"], 1)
        self.assertEqual(doc["stats"]["due_today"], 1)
        self.assertEqual(doc["stats"]["words_total"], 4)

    def test_dash_current_step_from_sections(self):
        self.start("demo-1")
        labels = ["One", "Two", "Three", "Four"]
        self.save_lesson_json("demo-1", [{"key": "s%d" % i, "label": l} for i, l in enumerate(labels)])
        self.section("demo-1", "s0", label="One")
        self.section("demo-1", "s1", label="Two", status="skipped")
        self.assertEqual(self.dash()["current"],
                         {"lesson_id": "demo-1", "title": "Demo", "step": 3, "steps": 4, "step_label": "Three",
                          "part": None, "parts": None, "part_title": None})
        self.section("demo-1", "s2", label="Three")
        self.section("demo-1", "s3", label="Four")
        current = self.dash()["current"]
        self.assertEqual((current["step"], current["steps"], current["step_label"]), (4, 4, "Four"))

    def test_dash_current_without_lesson_json(self):
        self.start("demo-1")
        self.assertEqual(self.dash()["current"], {"lesson_id": "demo-1", "title": "Demo", "step": None,
                                                  "steps": None, "step_label": None, "part": None,
                                                  "parts": None, "part_title": None})

    def test_current_lesson_with_parts(self):
        self.start("demo-1")
        doc = {"id": "demo-1", "parts": [{"title": "Понять"}, {"title": "Потренировать"}, {"title": "Сказать"}],
               "sections": [{"key": "s%d" % i, "label": "L%d" % i, "part": i // 2 + 1} for i in range(6)]}
        code, _, err = self.run_on(TODAY, "lesson-save", "french", "--id", "demo-1", "--file", self.write_json(doc))
        self.assertEqual(code, 0, err)
        self.section("demo-1", "s0")
        self.section("demo-1", "s1")
        current = self.dash()["current"]
        self.assertEqual((current["part"], current["parts"], current["part_title"], current["step"]),
                         (2, 3, "Потренировать", 3))
        self.assertIn("sitting 2/3 «Потренировать» · step 3/6: L2", self.brief())

    def test_current_lesson_without_parts_unchanged(self):
        self.start("demo-1")
        self.save_lesson_json("demo-1", [{"key": "s0", "label": "One"}, {"key": "s1", "label": "Two"}])
        self.section("demo-1", "s0")
        current = self.dash()["current"]
        self.assertEqual((current["part"], current["parts"], current["part_title"]), (None, None, None))
        self.assertEqual((current["step"], current["steps"], current["step_label"]), (2, 2, "Two"))
        self.assertIn("step 2/2: Two", self.brief())
        self.assertNotIn("sitting", self.brief())

    def finish_lesson(self, lesson_id, day, writing=False):
        self.start(lesson_id, day)
        if writing:
            self.section(lesson_id, "writing", label="Short text")
        code, _, err = self.run_on(TODAY, "lesson-finish", "french", "--id", lesson_id, "--finished", day)
        self.assertEqual(code, 0, err)

    def test_brief_short_text_never(self):
        self.finish_lesson("demo-1", "2026-01-10")
        out = self.brief()
        self.assertIn("short text: never yet", out)
        self.assertIn("→ include a short text in the next lesson", out)

    def test_brief_short_text_two_lessons_ago_recommends(self):
        self.finish_lesson("demo-1", "2026-01-10", writing=True)
        self.finish_lesson("demo-2", "2026-01-11")
        self.finish_lesson("demo-3", "2026-01-12")
        out = self.brief()
        self.assertIn("short text: last in demo-1 (2026-01-10), 2 lessons ago", out)
        self.assertIn("→ include a short text in the next lesson", out)

    def test_brief_short_text_one_lesson_ago_no_hint(self):
        self.finish_lesson("demo-1", "2026-01-10", writing=True)
        self.finish_lesson("demo-2", "2026-01-11")
        out = self.brief()
        self.assertIn("short text: last in demo-1 (2026-01-10), 1 lesson ago", out)
        self.assertNotIn("include a short text", out)

    def test_dash_session_has_skipped(self):
        self.start("demo-1")
        self.section("demo-1", "a", label="A", feedback={"score": 3, "total": 4})
        self.section("demo-1", "b", label="B", status="skipped")
        self.start("demo-2", "2026-01-16")
        self.run_on(TODAY, "lesson-finish", "french", "--id", "demo-2", "--finished", "2026-01-17")
        sessions = self.dash()["sessions"]
        self.assertEqual([s["id"] for s in sessions], ["demo-2", "demo-1"])
        self.assertEqual(sessions[0]["status"], "done")
        self.assertEqual(sessions[0]["date"], "2026-01-17")
        self.assertEqual((sessions[0]["score"], sessions[0]["max"]), (None, None))
        self.assertEqual(sessions[1]["status"], "has_skipped")
        self.assertEqual((sessions[1]["score"], sessions[1]["max"]), (3, 4))
        self.assertEqual([(s["key"], s["status"], s["score"], s["max"]) for s in sessions[1]["sections"]],
                         [("a", "done", 3, 4), ("b", "skipped", None, None)])

    def test_lessons_newest_by_finish_date(self):
        self.start("long-1", "2026-01-10")
        self.start("short-2", "2026-01-12")
        for lesson_id, finished in (("long-1", "2026-01-14"), ("short-2", "2026-01-13")):
            self.save_lesson_json(lesson_id, [{"key": "a", "label": "A"}])
            code, _, err = self.run_on(TODAY, "lesson-finish", "french", "--id", lesson_id, "--finished", finished)
            self.assertEqual(code, 0, err)
        self.assertEqual([s["id"] for s in self.dash()["sessions"]], ["long-1", "short-2"])
        last = self.brief().split("## last lessons\n")[1]
        self.assertLess(last.index("long-1"), last.index("short-2"))
        out_dir = os.path.join(self.dir.name, "previous")
        code, out, err = self.run_on(TODAY, "lesson-export", "french", "--last", "1", "--out-dir", out_dir)
        self.assertEqual(code, 0, err)
        self.assertEqual([os.path.basename(f) for f in json.loads(out)["files"]], ["long-1.lesson.json"])

    def test_dash_sections_follow_lesson_json_order(self):
        self.start("demo-1")
        self.save_lesson_json("demo-1", [{"key": "vocab", "label": "V"}, {"key": "grammar", "label": "G"},
                                         {"key": "reading", "label": "R"}])
        for key in ("reading", "extra", "vocab", "grammar"):
            self.section("demo-1", key, label=key)
        keys = [s["key"] for s in self.dash()["sessions"][0]["sections"]]
        self.assertEqual(keys, ["vocab", "grammar", "reading", "extra"])

    def test_dash_stats_and_mistakes(self):
        self.start("demo-1")
        self.section("demo-1", "a", feedback={"score": 3, "total": 4})
        self.section("demo-1", "b", feedback={"score": 1, "total": 4})
        self.run_on(TODAY, "lesson-finish", "french", "--id", "demo-1", "--finished", TODAY)
        for rule, count, status in (("r1", 5, "active"), ("r2", 9, "active"), ("r3", 20, "fixed")):
            self.sql("INSERT INTO mistakes (language, rule, count, status) VALUES ('french', ?, ?, ?)",
                     (rule, count, status))
        doc = self.dash()
        self.assertEqual(doc["stats"]["lessons_done"], 1)
        self.assertEqual(doc["stats"]["avg_percent"], 50)
        self.assertEqual(doc["mistakes"], [{"rule": "r2", "count": 9}, {"rule": "r1", "count": 5}])
        self.assertEqual(doc["current"], None)


class BriefTests(DashTestCase):
    def test_brief_empty_language_no_error(self):
        out = self.brief()
        self.assertIn("french", out)
        self.assertNotIn("БАЗА ПОВРЕЖДЕНА", out)

    def test_brief_reports_corrupt_db(self):
        self.sql("INSERT INTO notes (language, kind, text, created) VALUES ('french', 'bogus', 'x', ?)", (TODAY,))
        self.assertIn("БАЗА ПОВРЕЖДЕНА", self.brief())

    def test_brief_roadmap(self):
        self.sql("INSERT INTO topics (language, position, title, grammar, status) VALUES ('french', 2, 'Food', 'partitive', 'next')")
        self.sql("INSERT INTO topics (language, position, title, grammar, status) VALUES ('french', 1, 'Cafe', 'articles', 'done')")
        out = self.brief()
        self.assertIn("## roadmap\n1. Cafe — articles [done]\n2. Food — partitive [next]\n", out)

    def test_brief_sections(self):
        self.start("demo-1")
        self.save_lesson_json("demo-1", [{"key": "s0", "label": "One"}, {"key": "s1", "label": "Two"}])
        self.section("demo-1", "s0", label="One")
        self.run_on(TODAY, "note-add", "french", "--kind", "open_item", "--text", "ask about liaison")
        self.run_on(TODAY, "course-set", "french", "--unit", "unit-1", "--status", "done", "--date", TODAY)
        self.add_word("q", "queued", 0)
        self.add_word("d", "learning", 2, "2026-01-10")
        self.sql("INSERT INTO mistakes (language, rule, count, status, streak) VALUES ('french', 'partitive', 4, 'active', 1)")
        self.sql("INSERT INTO mistake_examples (mistake_id, date, text) VALUES (1, '2026-01-14', 'du pain bad')")
        out = self.brief()
        for text in ("demo-1", "Demo", "2/2", "Two", "ask about liaison", "partitive", "du pain bad", "unit-1",
                     "1 learning", "1 queued", "1 due"):
            self.assertIn(text, out)


if __name__ == "__main__":
    unittest.main()
