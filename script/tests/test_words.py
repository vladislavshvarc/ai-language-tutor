import contextlib
import io
import json
import os
import sys
import unicodedata
from datetime import date
from unittest import mock
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import tutor
from test_tutor import TutorTestCase


class WordTestCase(TutorTestCase):
    def setUp(self):
        super().setUp()
        self.init_french()

    def run_on(self, day, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = tutor.main(["--db", self.db, "--today", day] + list(argv))
        return code, out.getvalue(), err.getvalue()

    def write_json(self, data, name="in.json"):
        path = os.path.join(self.dir.name, name)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return path

    def add(self, items, *flags, day="2026-01-15"):
        code, out, err = self.run_on(day, "word-add", "french", "--file", self.write_json(items), *flags)
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def grade(self, results, day="2026-01-15"):
        code, out, err = self.run_on(day, "word-grade", "french", "--file", self.write_json(results))
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def row(self, word, columns="box, next_review, status, \"right\", wrong, nearly"):
        return self.query("SELECT %s FROM words WHERE norm = ?" % columns, (tutor.normalize(word),))


class AddTests(WordTestCase):
    def test_add_and_duplicate(self):
        out = self.add([{"word": "la voiture", "translation": "car", "gender": "f"}], "--topic", "car")
        self.assertEqual(out["added"], ["la voiture"])
        self.assertEqual(out["total"], 1)
        again = self.add([{"word": "la voiture", "translation": "car"}])
        self.assertEqual(again["added"], [])
        self.assertEqual(again["skipped"], [["la voiture", "already known (topic: car)"]])
        self.assertEqual(self.row("voiture"), [(1, "2026-01-16", "learning", 0, 0, 0)])

    def test_norm_merges_variants(self):
        self.add([{"word": "l'île", "translation": "island"}])
        self.add([{"word": "l’île", "translation": "island"}])
        self.add([{"word": unicodedata.normalize("NFD", "l'île"), "translation": "island"}])
        self.add([{"word": "le / la collègue", "translation": "colleague"}])
        self.add([{"word": "Le / la  collègue (f)", "translation": "colleague"}])
        self.assertEqual(self.query("SELECT norm FROM words ORDER BY norm"), [("/ la collègue",), ("île",)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM words WHERE norm = ?", (tutor.normalize("l'île"),)), [(1,)])
        self.assertEqual(self.query("SELECT COUNT(*) FROM words"), [(2,)])

    def test_add_queued_then_teach(self):
        out = self.add([{"word": "le bus", "translation": "bus"}], "--queue")
        self.assertTrue(out["queued"])
        self.assertEqual(self.row("bus"), [(1, None, "queued", 0, 0, 0)])
        due = json.loads(self.run_cmd("word-due", "french")[1])
        self.assertEqual(due["due_total"], 0)
        code, out, _ = self.run_on("2026-01-20", "word-teach", "french", "--topic", "city", "--words", "le bus; le tram")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"taught": ["le bus"], "already_learning": [], "not_found": ["le tram"]})
        self.assertEqual(self.row("bus", "box, next_review, status, added, topic"),
                         [(1, "2026-01-21", "learning", "2026-01-20", "city")])

    def test_add_queued_word_again_teaches_it(self):
        self.add([{"word": "le bus", "translation": "bus"}], "--queue")
        out = self.add([{"word": "le bus", "translation": "autobus", "pos": "noun"}], "--topic", "city")
        self.assertEqual(out["taught_now"], ["le bus"])
        self.assertEqual(self.row("bus", "status, translation, pos, topic"), [("learning", "autobus", "noun", "city")])

    def test_add_item_status_queued(self):
        self.add([{"word": "le bus", "translation": "bus", "status": "queued"}])
        self.assertEqual(self.row("bus", "status"), [("queued",)])

    def test_add_batch_atomic(self):
        items = [{"word": "w%d" % i, "translation": "t"} for i in range(5)]
        items[2]["gender"] = "x"
        code, _, err = self.run_cmd("word-add", "french", "--file", self.write_json(items))
        self.assertEqual(code, 2)
        self.assertIn("gender", err)
        self.assertIn("'x'", err)
        self.assertEqual(self.query("SELECT COUNT(*) FROM words"), [(0,)])

    def test_add_rejects_missing_translation_and_bad_input(self):
        for bad in ([{"word": "x"}], [{"word": "(m)", "translation": "t"}], ["x"], 5):
            code, _, err = self.run_cmd("word-add", "french", "--file", self.write_json(bad))
            self.assertEqual(code, 2, bad)
            self.assertTrue(err)
        self.assertEqual(self.query("SELECT COUNT(*) FROM words"), [(0,)])

    def test_add_unknown_language_and_stdin(self):
        code, _, err = self.run_cmd("word-add", "klingon", "--file", self.write_json([]))
        self.assertEqual((code, "klingon" in err), (2, True))
        with mock.patch("sys.stdin", io.StringIO('{"word": "le pain", "translation": "bread"}')):
            code, out, _ = self.run_cmd("word-add", "french")
        self.assertEqual((code, json.loads(out)["added"]), (0, ["le pain"]))
        with mock.patch("sys.stdin", io.StringIO("  ")):
            self.assertEqual(self.run_cmd("word-add", "french")[0], 2)
        with mock.patch("sys.stdin", io.StringIO("{oops")):
            self.assertEqual(self.run_cmd("word-add", "french")[0], 2)



class EditTests(WordTestCase):
    def test_word_edit_changes_only_given_fields(self):
        self.add([{"word": "le chat", "translation": "cat", "gender": "m", "example": "Le chat dort."}], "--queue")
        code, out, err = self.run_on("2026-01-16", "word-edit", "french", "--word", "Chat", "--translation", "кот",
                                     "--topic", "animals")
        self.assertEqual(code, 0, err)
        self.assertEqual(self.row("le chat", "translation, gender, example, topic, status"),
                         [("кот", "m", "Le chat dort.", "animals", "queued")])

    def test_word_edit_rejects_bad_calls(self):
        self.add([{"word": "le chat", "translation": "cat"}])
        self.assertEqual(self.run_on("2026-01-16", "word-edit", "french", "--word", "le chien", "--translation", "dog")[0], 2)
        self.assertEqual(self.run_on("2026-01-16", "word-edit", "french", "--word", "le chat")[0], 2)
        self.assertEqual(self.run_on("2026-01-16", "word-edit", "french", "--word", "le chat", "--translation", "кот",
                                     "--gender", "x")[0], 2)
        self.assertEqual(self.row("le chat", "translation, gender"), [("cat", None)])

class GradeTests(WordTestCase):
    def setUp(self):
        super().setUp()
        self.add([{"word": "le pain", "translation": "bread"}])

    def test_grade_right_once_per_day(self):
        self.grade({"le pain": True}, day="2026-01-16")
        out = self.grade([{"word": "pain", "correct": True}], day="2026-01-16")
        self.assertEqual(out["graded"], [{"word": "le pain", "result": "right", "box": "2->2", "next_review": "2026-01-19"}])
        self.assertEqual(self.row("pain"), [(2, "2026-01-19", "learning", 2, 0, 0)])
        self.grade({"le pain": "right"}, day="2026-01-19")
        self.assertEqual(self.row("pain", "box"), [(3,)])

    def test_grade_nearly(self):
        out = self.grade({"le pain": "nearly"}, day="2026-01-16")
        self.assertEqual(out["graded"][0]["box"], "1->1")
        self.assertEqual(self.row("pain"), [(1, "2026-01-17", "learning", 0, 0, 1)])

    def test_grade_wrong_resets(self):
        conn = tutor.connect(self.db)
        conn.execute("UPDATE words SET box = 4, next_review = '2026-01-10'")
        conn.commit()
        conn.close()
        out = self.grade({"le pain": False})
        self.assertEqual(out["graded"], [{"word": "le pain", "result": "wrong", "box": "4->1", "next_review": "2026-01-16"}])
        self.assertEqual(self.row("pain"), [(1, "2026-01-16", "learning", 0, 1, 0)])

    def test_grade_not_found_and_queued_taught_first(self):
        self.add([{"word": "le bus", "translation": "bus"}], "--queue")
        out = self.grade({"le bus": True, "le tram": True})
        self.assertEqual(out["not_found"], ["le tram"])
        self.assertEqual(out["graded"][0]["box"], "1->2")
        self.assertEqual(self.row("bus", "status, added"), [("learning", "2026-01-15")])

    def test_grade_batch_atomic(self):
        code, _, err = self.run_cmd("word-grade", "french", "--file",
                                    self.write_json([{"word": "le pain", "correct": True}, {"correct": True}]))
        self.assertEqual(code, 2)
        self.assertIn("word", err)
        self.assertEqual(self.row("pain", "box"), [(1,)])

    def test_grade_words_function_has_no_transaction_of_its_own(self):
        conn = tutor.connect(self.db)
        out = tutor.grade_words(conn, "french", [{"word": "le pain", "result": "wrong"}], date(2026, 1, 16))
        self.assertEqual(out["graded"][0]["result"], "wrong")
        conn.rollback()
        conn.close()
        self.assertEqual(self.row("pain", "wrong"), [(0,)])


class QueryTests(WordTestCase):
    def test_queue_lists_oldest_first(self):
        self.add([{"word": "le bus", "translation": "bus", "notes": "heard"}], "--queue", day="2026-01-10")
        self.add([{"word": "le tram", "translation": "tram"}], "--queue", day="2026-01-05")
        self.add([{"word": "le pain", "translation": "bread"}])
        out = json.loads(self.run_cmd("word-queue", "french", "--limit", "1")[1])
        self.assertEqual(out["queued_total"], 2)
        self.assertEqual([i["word"] for i in out["items"]], ["le tram"])
        self.assertEqual(set(out["items"][0]), {"word", "translation", "gender", "pos", "example", "noted", "context"})

    def test_due_order_and_topic(self):
        self.add([{"word": "a1", "translation": "t"}, {"word": "b1", "translation": "t"},
                  {"word": "c1", "translation": "t", "topic": "other"}], "--topic", "car")
        conn = tutor.connect(self.db)
        conn.execute("UPDATE words SET box = 3, next_review = '2026-01-10' WHERE norm = 'a1'")
        conn.execute("UPDATE words SET box = 1, next_review = '2026-01-14' WHERE norm = 'b1'")
        conn.execute("UPDATE words SET box = 1, next_review = '2026-01-12' WHERE norm = 'c1'")
        conn.commit()
        conn.close()
        out = json.loads(self.run_cmd("word-due", "french")[1])
        self.assertEqual([(i["word"], i["overdue_days"]) for i in out["items"]], [("c1", 3), ("b1", 1), ("a1", 5)])
        self.assertEqual(out["due_total"], 3)
        self.assertEqual(out["today"], "2026-01-15")
        limited = json.loads(self.run_cmd("word-due", "french", "--topic", "car", "--limit", "1")[1])
        self.assertEqual((limited["due_total"], [i["word"] for i in limited["items"]]), (2, ["b1"]))

    def test_stats(self):
        self.add([{"word": "a1", "translation": "t"}, {"word": "b1", "translation": "t"}])
        self.add([{"word": "q1", "translation": "t"}], "--queue")
        self.grade({"a1": True, "b1": False}, day="2026-01-16")
        out = json.loads(self.run_on("2026-01-16", "word-stats", "french")[1])
        self.assertEqual(out, {"total": 2, "queued": 1, "boxes": {"1": 1, "2": 1, "3": 0, "4": 0, "5": 0},
                               "due_today": 0, "due_within_7_days": 2, "review_accuracy_pct": 50, "mastered_box5": 0})

    def test_stats_empty_language(self):
        out = json.loads(self.run_cmd("word-stats", "french")[1])
        self.assertEqual((out["total"], out["review_accuracy_pct"], out["due_today"]), (0, None, 0))

    def test_deck_excludes_queued(self):
        self.add([{"word": "a1", "translation": "t"}], "--topic", "car")
        self.add([{"word": "q1", "translation": "t"}], "--queue", "--topic", "car")
        for argv in (("--topic", "car"), ("--added", "2026-01-15"), ()):
            out = json.loads(self.run_cmd("word-deck", "french", *argv)[1])
            self.assertEqual([w["word"] for w in out["words"]], ["a1"], argv)
            self.assertEqual(out["count"], 1)

    def test_deck_tops_up_to_min_with_weakest(self):
        self.add([{"word": "w%d" % i, "translation": "t"} for i in range(8)])
        conn = tutor.connect(self.db)
        conn.execute("UPDATE words SET next_review = '2026-01-14' WHERE norm IN ('w0', 'w1')")
        conn.execute("UPDATE words SET wrong = 3, box = 2 WHERE norm = 'w5'")
        conn.execute("UPDATE words SET wrong = 1 WHERE norm = 'w6'")
        conn.commit()
        conn.close()
        out = json.loads(self.run_cmd("word-deck", "french", "--min", "4", "--limit", "10")[1])
        self.assertEqual([w["word"] for w in out["words"]], ["w0", "w1", "w6", "w2"])
        self.assertEqual(set(out["words"][0]), {"word", "translation", "gender", "pos", "example",
                                                 "example_translation", "box", "wrong", "nearly", "topic"})

    def test_known_lists_taught_only(self):
        self.add([{"word": "a1", "translation": "tr"}], "--topic", "car")
        self.add([{"word": "q1", "translation": "t"}], "--queue")
        code, out, err = self.run_cmd("word-known", "french")
        self.assertEqual((code, out), (0, "a1\ttr\tbox 1\tcar\n"))
        self.assertIn("1 words taught", err)
        self.assertIn("1 queued", err)


if __name__ == "__main__":
    unittest.main()
