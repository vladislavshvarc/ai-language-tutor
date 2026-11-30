import contextlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tutor


class TutorTestCase(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.db = os.path.join(self.dir.name, "test.db")

    def run_cmd(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = tutor.main(["--db", self.db, "--today", "2026-01-15"] + list(argv))
        return code, out.getvalue(), err.getvalue()

    def init_french(self, level="A1"):
        return self.run_cmd(
            "init", "french", "--label", "French", "--target-lang", "fr",
            "--level", level, "--explain-lang", "Russian",
        )

    def query(self, sql, params=()):
        conn = sqlite3.connect(self.db)
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()


class InitTests(TutorTestCase):
    def test_init_creates_language(self):
        code, _, _ = self.init_french()
        self.assertEqual(code, 0)
        self.assertEqual(self.query("SELECT level, started FROM languages WHERE code='french'"),
                         [("A1", "2026-01-15")])

    def test_init_twice_keeps_row(self):
        self.init_french("A1")
        code, _, err = self.init_french("B2")
        self.assertEqual(code, 2)
        self.assertIn("french", err)
        self.assertEqual(self.query("SELECT level FROM languages WHERE code='french'"), [("A1",)])


class ConstraintTests(TutorTestCase):
    def test_unique_violation_exits_2_and_writes_nothing(self):
        def collide(conn, args):
            with conn:
                conn.execute("INSERT INTO notes (language, kind, text, created) VALUES ('french', 'preference', 'x', '2026-01-15')")
                conn.execute("INSERT INTO languages (code, label, target_lang, level, explain_lang, started) "
                             "VALUES ('french', 'F', 'fr', 'A1', 'Russian', '2026-01-15')")
            return 0

        self.init_french()
        tutor.COMMANDS["collide"] = (lambda p: None, collide)
        self.addCleanup(tutor.COMMANDS.pop, "collide")
        code, out, err = self.run_cmd("collide")
        self.assertEqual(code, 2)
        self.assertIn("languages.code", err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(self.query("SELECT count(*) FROM notes"), [(0,)])


class ValidateTests(unittest.TestCase):
    def test_validate_rejects_unknown_enum(self):
        with self.assertRaises(tutor.Invalid) as ctx:
            tutor.validate("status", "finished", "lesson_status")
        self.assertIn("'finished'", str(ctx.exception))

    def test_validate_accepts_known_enum(self):
        self.assertEqual(tutor.validate("status", "done", "lesson_status"), "done")

    def test_validate_date(self):
        self.assertEqual(tutor.validate("d", "2026-01-31", "date"), "2026-01-31")
        for bad in ("2026-13-01", "20260131", "2026-1-5", None, 5):
            with self.assertRaises(tutor.Invalid):
                tutor.validate("d", bad, "date")

    def test_validate_int(self):
        self.assertEqual(tutor.validate("n", 3, "int"), 3)
        for bad in ("3", 1.5, True, None):
            with self.assertRaises(tutor.Invalid):
                tutor.validate("n", bad, "int")

    def test_validate_number(self):
        self.assertEqual(tutor.validate("n", 0.75, "number"), 0.75)
        self.assertEqual(tutor.validate("n", 3, "number"), 3)
        for bad in ("3", True, None):
            with self.assertRaises(tutor.Invalid):
                tutor.validate("n", bad, "number")
        self.assertIsNone(tutor.validate("n", None, "number_or_none"))

    def test_validate_nullable_kinds(self):
        for kind in ("int_or_none", "text_or_none", "date_or_none", "gender_or_none", "flag_or_none"):
            self.assertIsNone(tutor.validate("f", None, kind))
        for kind in ("int", "text", "date", "lesson_status", "flag"):
            with self.assertRaises(tutor.Invalid):
                tutor.validate("f", None, kind)
        with self.assertRaises(tutor.Invalid):
            tutor.validate("f", "x", "gender_or_none")

    def test_validate_flag(self):
        self.assertEqual(tutor.validate("passed", 1, "flag_or_none"), 1)
        with self.assertRaises(tutor.Invalid):
            tutor.validate("passed", 2, "flag_or_none")

    def test_normalize_is_vocab_py(self):
        self.assertEqual(tutor.normalize("l’île"), tutor.normalize("l'île"))
        self.assertEqual(tutor.normalize("Le collègue (m)"), "collègue")


class CheckTests(TutorTestCase):
    def test_check_clean_db_ok(self):
        self.init_french()
        code, out, _ = self.run_cmd("check")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"ok": True, "problems": []})

    def test_check_reports_bad_row(self):
        self.init_french()
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO topics (language, position, title, status) VALUES ('french', 1, 'Intro', 'сейчас')")
        conn.commit()
        conn.close()
        code, out, _ = self.run_cmd("check")
        self.assertEqual(code, 1)
        report = json.loads(out)
        self.assertFalse(report["ok"])
        self.assertEqual(len(report["problems"]), 1)
        problem = report["problems"][0]
        self.assertEqual((problem["table"], problem["field"], problem["value"]), ("topics", "status", "сейчас"))
        self.assertIn("rowid", problem)
        self.assertIn("error", problem)

    def test_check_filters_by_language(self):
        self.init_french()
        self.run_cmd("init", "spanish", "--label", "Spanish", "--target-lang", "es",
                     "--level", "A1", "--explain-lang", "Russian")
        conn = sqlite3.connect(self.db)
        conn.execute("INSERT INTO topics (language, position, title, status) VALUES ('spanish', 1, 'Intro', 'bad')")
        conn.commit()
        conn.close()
        self.assertEqual(self.run_cmd("check", "french")[0], 0)
        self.assertEqual(self.run_cmd("check", "spanish")[0], 1)

    def test_check_covers_every_column(self):
        conn = tutor.connect(self.db)
        for table, kinds in tutor.COLUMN_KINDS.items():
            columns = [r["name"] for r in conn.execute("PRAGMA table_info(%s)" % table)]
            self.assertEqual(sorted(columns), sorted(kinds), table)
        tables = [r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        self.assertEqual(sorted(tables), sorted(tutor.COLUMN_KINDS))
        conn.close()

    def test_check_unknown_language(self):
        code, _, err = self.run_cmd("check", "klingon")
        self.assertEqual(code, 2)
        self.assertIn("klingon", err)



class LanguageTests(TutorTestCase):
    def test_languages_lists_all(self):
        self.init_french()
        self.run_cmd("init", "spanish", "--label", "Spanish", "--target-lang", "es", "--level", "A0",
                     "--explain-lang", "English", "--workbook-url", "https://claude.ai/artifact/x")
        code, out, err = self.run_cmd("languages")
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(out), [
            {"code": "french", "label": "French", "level": "A1", "explain_lang": "Russian", "name": None,
             "workbook_url": None, "paused_at": None},
            {"code": "spanish", "label": "Spanish", "level": "A0", "explain_lang": "English", "name": None,
             "workbook_url": "https://claude.ai/artifact/x", "paused_at": None},
        ])

    def test_language_set_changes_only_given_fields(self):
        self.init_french()
        code, _, err = self.run_cmd("language-set", "french", "--explain-lang", "English", "--paused-at", "step 4: writing")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query("SELECT label, level, explain_lang, name, paused_at FROM languages"),
                         [("French", "A1", "English", None, "step 4: writing")])
        code, _, err = self.run_cmd("language-set", "french", "--clear-pause", "--name", "Anna")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.query("SELECT name, paused_at FROM languages"), [("Anna", None)])

    def test_language_set_rejects_bad_calls(self):
        self.init_french()
        self.assertEqual(self.run_cmd("language-set", "french")[0], 2)
        self.assertEqual(self.run_cmd("language-set", "klingon", "--name", "x")[0], 2)
        with self.assertRaises(SystemExit):
            self.run_cmd("language-set", "french", "--paused-at", "x", "--clear-pause")
        self.assertEqual(self.query("SELECT explain_lang, paused_at FROM languages"), [("Russian", None)])

    def test_brief_prints_workbook_and_pause(self):
        self.init_french()
        self.run_cmd("language-set", "french", "--workbook-url", "https://claude.ai/artifact/x", "--paused-at", "step 4")
        code, out, err = self.run_cmd("brief", "french")
        self.assertEqual(code, 0, err)
        self.assertIn("workbook: https://claude.ai/artifact/x", out)
        self.assertIn("paused at: step 4", out)

class CourseCheckTests(TutorTestCase):
    def test_course_check_db(self):
        self.init_french()
        self.run_cmd("course-set", "french", "--unit", "G1", "--status", "-", "--date", "2026-01-10")
        self.run_cmd("course-set", "french", "--unit", "G2", "--status", "current", "--date", "2026-01-12")
        course = os.path.join(self.dir.name, "course")
        os.makedirs(course)
        with open(os.path.join(course, "syllabus.md"), "w", encoding="utf-8") as f:
            f.write("| id | title | level | prerequisites | file |\n|---|---|---|---|---|\n"
                    "| G1 | Nouns | A1 | - | units/G1-nouns.md |\n| G2 | Verbs | A1 | G1 | units/G2-verbs.md |\n")
        script = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "course_check.py")
        result = subprocess.run([sys.executable, script, course, "--db", self.db, "--language", "french"],
                                capture_output=True, text=True)
        self.assertIn("progress: G2 was started before its prerequisite(s) G1", result.stdout)
        self.assertIn("Next units in course order: G1, G2", result.stdout)
        self.assertEqual([n for n in os.listdir(self.dir.name) if n.startswith("test.db")], ["test.db"])


if __name__ == "__main__":
    unittest.main()
