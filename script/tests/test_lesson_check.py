import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import lesson_check

GRAMMAR = {"known": ["a"], "later": ["b"]}


def texts(n, **extra):
    return [dict({"id": f"t{i}", "type": "text", "prompt": "Q"}, **extra) for i in range(n)]


def section(key, part=None, items=None, **extra):
    s = {"key": key, "title": key, "test": {"items": items or []}}
    if part is not None:
        s["part"] = part
    s.update(extra)
    return s


def run(sections, parts=(1, 2), previous=()):
    lesson = {"grammar": GRAMMAR, "sections": sections}
    if parts:
        lesson["parts"] = [{"title": f"P{i}", "minutes": 10} for i in parts]
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "l.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(lesson, f)
        paths = []
        for i, p in enumerate(previous):
            paths.append(os.path.join(tmp, f"p{i}.json"))
            with open(paths[-1], "w", encoding="utf-8") as f:
                json.dump(p, f)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            code = lesson_check.main(path, paths, True)
    return code, buf.getvalue()


class PartsTest(unittest.TestCase):
    def test_good_parts_are_silent(self):
        code, out = run([section("vocab", 1), section("grammar", 1), section("speaking", 2, [{"id": "u", "type": "upload"}])])
        self.assertEqual(code, 0)
        self.assertNotIn("parts", out)

    def test_audio_button_in_early_section_does_not_break_parts(self):
        early = section("vocab", 1, material={"body": "[un chat](audio)"})
        code, out = run([early, section("grammar", 2)])
        self.assertEqual(code, 0)
        self.assertNotIn("ERROR", out)

    def test_section_without_part_is_error(self):
        code, out = run([section("vocab", 1), section("grammar")])
        self.assertEqual(code, 1)
        self.assertRegex(out, f"ERROR\\s+grammar")

    def test_part_out_of_range_is_error(self):
        code, out = run([section("vocab", 3)])
        self.assertEqual(code, 1)
        self.assertRegex(out, f"ERROR\\s+vocab")

    def test_sections_out_of_order_is_error(self):
        code, out = run([section("vocab", 2), section("grammar", 1)])
        self.assertEqual(code, 1)
        self.assertRegex(out, f"ERROR\\s+grammar")

    def test_old_lesson_without_parts_only_warns_once(self):
        code, out = run([section("vocab"), section("grammar")], parts=())
        self.assertEqual(code, 0)
        self.assertEqual(out.count("WARN"), 1)
        self.assertIn("no lesson.parts", out)


class TypedTest(unittest.TestCase):
    def test_too_many_typed_items(self):
        for key in ("vocab", "grammar", "reading", "listening"):
            _, out = run([section(key, 1, texts(4))])
            self.assertRegex(out, f"WARN\\s+{key}")

    def test_three_typed_items_ok_and_untyped_counts_as_text(self):
        _, out = run([section("vocab", 1, texts(3))])
        self.assertNotIn("WARN", out)
        _, out = run([section("vocab", 1, [{"id": str(i)} for i in range(4)])])
        self.assertRegex(out, f"WARN\\s+vocab")

    def test_choice_and_point_do_not_count(self):
        items = texts(3) + [{"id": "c", "type": "choice", "options": ["x", "y"]}, {"id": "p", "type": "point"}]
        _, out = run([section("reading", 1, items)])
        self.assertNotIn("WARN", out)

    def test_dictation_counts_among_typed(self):
        _, out = run([section("listening", 1, texts(3) + texts(1, dictation=True))])
        self.assertRegex(out, f"WARN\\s+listening")

    def test_two_dictation_lines(self):
        _, out = run([section("listening", 1, texts(2, dictation=True))])
        self.assertIn("dictation", out)
        _, out = run([section("listening", 1, texts(1, dictation=True))])
        self.assertNotIn("WARN", out)

    def test_too_many_sentence_cards(self):
        cards = [{"word": str(i), "mode": "sentence", "audio": "a"} for i in range(4)]
        _, out = run([section("cards", 2, kind="flashcards", cards=cards)])
        self.assertRegex(out, f"WARN\\s+cards")
        _, out = run([section("cards", 2, kind="flashcards", cards=cards[:3])])
        self.assertNotIn("WARN", out)

    def test_translation_limit(self):
        _, out = run([section("translation", 2, texts(6))])
        self.assertRegex(out, f"WARN\\s+translation")
        _, out = run([section("translation", 2, texts(5))])
        self.assertNotIn("WARN", out)

    def test_missed_cards_deck_limit(self):
        cards = [{"word": str(i), "mode": "translate", "audio": "a"} for i in range(7)]
        source = section("cards-1", 1, kind="flashcards", cards=cards[:1])
        _, out = run([source, section("cards", 2, kind="flashcards", repeat_missed_from="cards-1", cards=cards)])
        self.assertRegex(out, f"WARN\\s+cards")
        _, out = run([section("cards", 2, kind="flashcards", cards=cards)])
        self.assertNotIn("WARN", out)
        _, out = run([source, section("cards", 2, kind="flashcards", repeat_missed_from="cards-1", cards=cards[:6])])
        self.assertNotIn("WARN", out)
        self.assertNotIn("ERROR", out)

    def test_repeat_missed_from_must_name_an_earlier_deck(self):
        deck = section("cards-1", 1, kind="flashcards")
        repeats = section("cards-end", 2, kind="flashcards", repeat_missed_from="cards-1")
        code, out = run([deck, repeats])
        self.assertEqual(code, 0)
        self.assertNotIn("ERROR", out)
        bad = {"missing": [repeats], "later": [repeats, deck], "not a deck": [section("cards-1", 1), repeats]}
        for case, sections in bad.items():
            code, out = run(sections)
            self.assertEqual(code, 1, case)
            self.assertRegex(out, "ERROR\\s+cards-end\\s+repeat_missed_from", case)

    def test_exam_retelling_shape(self):
        good = [{"id": "p", "type": "point"}, {"id": "u", "type": "upload"}]
        code, out = run([section("exam-retelling", 2, good, kind="exam")])
        self.assertEqual(code, 0)
        self.assertNotIn("ERROR", out)
        bad = {"typed": good + [{"id": "t", "type": "long"}], "no type": good + [{"id": "t"}],
               "no upload": good[:1], "two uploads": good + [{"id": "u2", "type": "upload"}]}
        for case, items in bad.items():
            code, out = run([section("exam-retelling", 2, items, kind="exam")])
            self.assertEqual(code, 1, case)
            self.assertRegex(out, "ERROR\\s+exam-retelling", case)

    def test_exam_long_item(self):
        _, out = run([section("exam", 2, [{"id": "r", "type": "long"}], kind="exam")])
        self.assertRegex(out, f"WARN\\s+exam")
        self.assertIn("separate `exam-retelling` section", out)
        _, out = run([section("exam-retelling", 2, [{"id": "p", "type": "point"}, {"id": "u", "type": "upload"}], kind="exam")])
        self.assertNotIn("WARN", out)

    def test_previous_lessons_are_not_checked(self):
        old = {"grammar": GRAMMAR, "sections": [section("vocab", None, texts(9))]}
        _, out = run([section("vocab", 1, texts(1))], previous=[old])
        self.assertNotIn("WARN", out)
        self.assertNotIn("ERROR", out)


if __name__ == "__main__":
    unittest.main()
