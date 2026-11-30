#!/usr/bin/env python3
"""One-time move of a language's old progress files and workbook dump into a fresh tutor.py database.

usage: tutor_migrate.py <language> --from LANG_DIR --workbook-dump DUMP_DIR --db NEW_DB [--map MAP_JSON] [--expect EXPECT_JSON]
--map is a JSON object {key: lesson id}; a key is a Topic history row "<date>|<topic>", a Reviews row
"<date>|<words>", or a lesson_id named by dump sub documents.
"""
import argparse
import json
import os
import re
import sqlite3
import sys

import tutor
from tutor import COLUMN_KINDS, ENUMS, Invalid, validate

ROADMAP_STATUS = {"пройдено": "done", "done": "done", "сейчас": "current", "current": "current",
                  "закрывается": "current", "дальше": "next", "next": "next", "-": "planned"}
# Step names that open a part of a Topic history Result cell ("слова 8/10") -> section keys.
STEPS = {"слова": "vocab", "грамматика": "grammar", "чтение": "reading", "перевод": "translation",
         "письмо": "writing", "аудирование": "listening", "говорение": "speaking", "звуки": "sounds",
         "экзамен": "exam", "разговор": "roleplay"}
SCORE = re.compile(r"(\d+)/(\d+)")


def _table(lines, start):
    """Parse a markdown table beginning at or after line index `start`."""
    i = start
    while i < len(lines) and not lines[i].lstrip().startswith("|"):
        if lines[i].startswith("## "):
            return []
        i += 1
    rows = []
    while i < len(lines) and lines[i].lstrip().startswith("|"):
        cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            rows.append(cells)
        i += 1
    if not rows:
        return []
    head = [h.lower() for h in rows[0]]
    return [dict(zip(head, r)) for r in rows[1:]]


def _section(lines, *names):
    for i, l in enumerate(lines):
        if l.startswith("## ") and any(n in l.lower() for n in names):
            return i
    return None


def _pick(row, *keys):
    for k in row:
        if any(x in k for x in keys):
            return row[k]
    return ""


def read_text(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Invalid("%s: %s" % (path, e))


def read_json(path):
    try:
        return json.loads(read_text(path))
    except ValueError as e:
        raise Invalid("%s: %s" % (path, e))


def insert(conn, table, row):
    """Validates a row with tutor.py's column kinds, inserts it and returns its rowid."""
    for column, value in row.items():
        try:
            validate(column, value, COLUMN_KINDS[table][column])
        except Invalid as e:
            raise Invalid("%s: %s" % (table, e))
    return conn.execute("INSERT INTO %s (%s) VALUES (%s)" % (table, ", ".join('"%s"' % c for c in row),
                                                            ", ".join("?" * len(row))), list(row.values())).lastrowid


def main(argv):
    parser = argparse.ArgumentParser(prog="tutor_migrate.py")
    parser.add_argument("language")
    parser.add_argument("--from", dest="source", required=True)
    parser.add_argument("--workbook-dump", required=True)
    parser.add_argument("--db", required=True)
    parser.add_argument("--map")
    parser.add_argument("--expect")
    args = parser.parse_args(argv)
    language = args.language
    conn = None
    try:
        place = read_json(args.map) if args.map else {}
        if not isinstance(place, dict) or not all(isinstance(v, str) for v in place.values()):
            raise Invalid("map: expected a JSON object {\"<key>\": \"<lesson id>\"}")
        expect = read_json(args.expect) if args.expect else {}
        if not isinstance(expect, dict):
            raise Invalid("expect: expected a JSON object")
        conn = tutor.connect(args.db)
        for table in COLUMN_KINDS:
            if conn.execute("SELECT 1 FROM %s LIMIT 1" % table).fetchone():
                raise Invalid("db: %s is not empty (%s has rows); migrate writes only into a new database" % (args.db, table))
        unplaced, skipped, left_for_sync, mismatches, used = [], [], [], [], set()

        # LANGUAGE AND NOTES
        lines = read_text(os.path.join(args.source, "progress.md")).splitlines()
        title = re.match(r"# (.+?) - progress", lines[0]) if lines else None
        if not title:
            raise Invalid("progress.md: the first line is not '# <Language> - progress'")
        header = {}
        for line in lines:
            field = re.match(r"- \*\*([^*]+?):\*\*\s*(.*)$", line)
            if field:
                header[field.group(1)] = field.group(2).strip()
        level = re.search(r"\b(A0|A1|A2|B1|B2|C1|C2)\b", header.get("Level", ""))
        if not level:
            raise Invalid("progress.md: Level %r has no A0…C2 code" % header.get("Level"))
        sessions = os.path.join(args.source, "sessions")
        names = sorted(os.listdir(sessions)) if os.path.isdir(sessions) else []
        lesson_files = {}
        for name in names:
            if name.endswith(".lesson.json"):
                raw = read_text(os.path.join(sessions, name))
                doc = read_json(os.path.join(sessions, name))
                if not isinstance(doc, dict):
                    raise Invalid("sessions/%s: not a JSON object" % name)
                lesson_files[name[:-len(".lesson.json")]] = (raw, doc)
        codes = sorted({doc.get("target_lang") for _, doc in lesson_files.values()}, key=str)
        if len(codes) != 1 or not isinstance(codes[0], str):
            raise Invalid("target_lang: sessions/*.lesson.json name %s, expected exactly one" % (codes or "none"))
        code = codes[0]
        started = header.get("Started")
        workbook = re.search(r"https?://\S+", header.get("Workbook", ""))
        insert(conn, "languages", {
            "code": language, "label": title.group(1), "target_lang": code, "level": level.group(1),
            "explain_lang": header.get("Explanations in"), "started": started,
            "workbook_url": workbook.group(0) if workbook else None,
            "paused_at": None if header.get("Paused at", "-") == "-" else header["Paused at"],
        })
        # the files keep no date for these notes, so they count from the language's start
        if header.get("Preferences", "-") != "-":
            insert(conn, "notes", {"language": language, "kind": "preference", "text": header["Preferences"],
                                   "created": started})
        for item in header.get("Open items", "").split("; "):
            if item.strip() and item.strip() != "-":
                insert(conn, "notes", {"language": language, "kind": "open_item", "text": item.strip(), "created": started})

        # LEVEL HISTORY AND ROADMAP
        i = _section(lines, "level history")
        for row in _table(lines, i + 1) if i is not None else []:
            insert(conn, "level_history", {"language": language, "date": _pick(row, "date"), "level": _pick(row, "level"),
                                           "why": _pick(row, "why") or None})
        i = _section(lines, "roadmap")
        for row in _table(lines, i + 1) if i is not None else []:
            position, status = _pick(row, "#"), _pick(row, "status")
            if not re.fullmatch(r"\d+", position):
                raise Invalid("progress.md: roadmap position %r is not a number" % position)
            words = status.split()
            topic_status = ROADMAP_STATUS.get(words[0].lower()) if words else None
            if not topic_status:
                unplaced.append({"source": "roadmap", "key": position, "text": status, "reason": "status maps to no code"})
                continue
            grammar = _pick(row, "grammar")
            # text after the status word ("пройдено (…)") has no column of its own, so it joins the grammar details
            rest = status[len(words[0]):].strip()
            if rest:
                rest = rest if rest.startswith("(") and rest.endswith(")") else "(%s)" % rest
                grammar = "%s %s" % (grammar, rest) if grammar else rest
            insert(conn, "topics", {"language": language, "position": int(position), "title": _pick(row, "topic"),
                                    "grammar": grammar or None, "status": topic_status})

        # LESSONS FROM SESSION FILES
        lessons = {}
        for name in names:
            found = re.fullmatch(r"(\d{4}-\d{2}-\d{2})_(.+)\.md", name)
            if not found:
                if name.endswith(".md"):
                    unplaced.append({"source": "sessions", "key": name, "reason": "file name is not YYYY-MM-DD_<slug>.md"})
                continue
            text = read_text(os.path.join(sessions, name))
            first = text.splitlines()[0] if text else ""
            named = re.search(r"`(%s-[^`]+)`" % re.escape(code), first)
            lesson_id = named.group(1) if named else "%s-%s" % (code, found.group(2))
            raw, doc = lesson_files.pop(name[:-len(".md")], (None, None))
            if lesson_id in lessons:
                unplaced.append({"source": "sessions", "key": name, "reason": "lesson id %r is used twice" % lesson_id})
                continue
            if doc and doc.get("id") != lesson_id:
                unplaced.append({"source": "sessions", "key": name,
                                 "reason": "lesson.json id %r is not %r" % (doc.get("id"), lesson_id)})
            if doc and isinstance(doc.get("topic"), str) and doc["topic"].strip():
                title = doc["topic"].strip()
            else:
                # the H1 carries the backticked id and service tails: " - prepared …", " - done …", " - <date>", " - <level>"
                title = re.sub(r"\s*\(`[^`]*`\)", "", re.sub(r"^#\s*", "", first))
                title = re.split(r" - (?=prepared|done|\d{4}-\d{2}-\d{2}|(?:A0|A1|A2|B1|B2|C1|C2)\b)", title, maxsplit=1)[0].strip()
            lessons[lesson_id] = {
                "id": lesson_id, "language": language, "title": title, "started": found.group(1),
                "finished": None, "status": "in_progress", "kind": "lesson", "exam_score": None, "exam_max": None,
                "passed": None, "result_note": None, "lesson_json": raw, "log_md": text,
            }
        for name in lesson_files:
            unplaced.append({"source": "sessions", "key": name + ".lesson.json", "reason": "no session file of that name"})

        # TOPIC HISTORY -> LESSON RESULTS
        history, placed_history, previous = [], 0, None
        i = _section(lines, "topic history")
        for row in _table(lines, i + 1) if i is not None else []:
            date, topic, exam, result = _pick(row, "date"), _pick(row, "topic"), _pick(row, "exam"), _pick(row, "result")
            key = "%s|%s" % (date, topic)
            named = re.search(r"`(%s-[^`]+)`" % re.escape(code), topic)
            same_day = [l["id"] for l in lessons.values() if l["kind"] == "lesson" and l["started"] == date]
            if key in place:
                used.add(key)
                lesson_id = place[key]
            elif named:
                lesson_id = named.group(1)
            elif previous and previous[0] == date:
                lesson_id = previous[1]
            elif len(same_day) == 1:
                lesson_id = same_day[0]
            else:
                unplaced.append({"source": "history", "key": key, "reason": "%d lessons start on %s" % (len(same_day), date)})
                continue
            if lesson_id not in lessons:
                unplaced.append({"source": "history", "key": key, "reason": "no lesson %r" % lesson_id})
                continue
            score = SCORE.search(exam)
            verdict = result.lower()
            if not score:
                passed = None
            elif re.search(r"не сдан|fail", verdict):
                passed = 0
            elif re.search(r"сдан|pass", verdict):
                passed = 1
            else:
                unplaced.append({"source": "history", "key": key, "text": result, "reason": "an exam score but no сдан / не сдан"})
                continue
            outcome = {"finished": date, "status": "done", "result_note": result, "passed": passed,
                       "exam_score": int(score.group(1)) if score else None,
                       "exam_max": int(score.group(2)) if score else None}
            if any(h[0] == lesson_id for h in history):
                extra = dict(outcome, id=lesson_id + "-exam", kind="exam", title=topic)
            elif "мини-пересдача" in topic:
                extra = dict(outcome, id=lesson_id + "-retake", kind="retake", title=topic[topic.index("мини-пересдача"):])
            else:
                extra = None
            if extra and extra["id"] in lessons:
                unplaced.append({"source": "history", "key": key, "reason": "lesson %r already exists" % extra["id"]})
                continue
            if not extra:
                lessons[lesson_id].update(outcome)
            else:
                lessons[extra["id"]] = dict(extra, language=language, started=date, lesson_json=None, log_md=None)
            if extra and extra["kind"] == "retake":
                lessons[lesson_id].update(finished=date, status="done", result_note=result)
            # the parts of an extra exam row describe that exam, the parts of a retake row the lesson around it
            if extra and extra["kind"] == "exam":
                history.append((lesson_id, extra["id"], result))
            else:
                history.append((lesson_id, lesson_id, result))
            placed_history += 1
            previous = (date, lesson_id)
        for lesson in lessons.values():
            insert(conn, "lessons", lesson)

        # WORKBOOK SECTIONS FROM THE DUMP
        sub_docs = 0
        folder = os.path.join(args.workbook_dump, "sub")
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not name.endswith(".json"):
                continue
            sub_docs += 1
            try:
                doc = read_json(os.path.join(folder, name))
                if not isinstance(doc, dict):
                    raise Invalid("not a JSON object")
                # a doc the old sync never saw still has grades and notes to apply: tutor.py sync of the same dump applies it
                if doc.get("synced") not in (True, "True", "true"):
                    left_for_sync.append(name[:-len(".json")])
                    continue
                kind = doc.get("kind")
                if kind is None and "exercise_id" in doc:
                    old = re.fullmatch(r"%s-(\d{4}-\d{2}-\d{2})-([a-z]+)-.+" % re.escape(code), str(doc["exercise_id"]))
                    if not old:
                        raise Invalid("exercise_id %r has no date and step" % doc["exercise_id"])
                    done_then = [l["id"] for l in lessons.values() if l["kind"] == "lesson" and l["finished"] == old.group(1)]
                    if len(done_then) != 1:
                        raise Invalid("%d lessons finished on %s" % (len(done_then), old.group(1)))
                    kind = "lesson"
                    doc = dict(doc, kind=kind, lesson_id=done_then[0], section=old.group(2), label=doc.get("step_label"))
                if kind not in tutor.DOC_KINDS:
                    raise Invalid("unknown kind %r" % kind)
                if not all(isinstance(doc.get(field), str) for field in ("lesson_id", "section", "status")):
                    raise Invalid("lesson_id, section and status must be text")
                lesson_id = doc.get("lesson_id")
                if lesson_id in place:
                    used.add(lesson_id)
                    lesson_id = place[lesson_id]
                if lesson_id not in lessons:
                    raise Invalid("no lesson %r" % lesson_id)
                if kind == "finish":
                    recap = validate("recap", doc.get("recap"), "text")
                    if conn.execute("SELECT recap FROM lessons WHERE id = ?", (lesson_id,)).fetchone()["recap"]:
                        raise Invalid("lesson %s already has a recap from another document" % lesson_id)
                    finish = {field: doc[field] for field in ("digest", "new_words") if field in doc}
                    finish_json = None
                    if finish:
                        finish_json = json.dumps(finish, ensure_ascii=False)
                    if lessons[lesson_id]["finished"]:
                        conn.execute("UPDATE lessons SET recap = ?, finish_json = ? WHERE id = ?",
                                     (recap, finish_json, lesson_id))
                    else:
                        finished = validate("finished_at", str(doc.get("finished_at"))[:10], "date")
                        conn.execute("UPDATE lessons SET recap = ?, finish_json = ?, finished = ?, status = 'done' "
                                     "WHERE id = ?", (recap, finish_json, finished, lesson_id))
                    continue
                status = tutor.PAGE_STATUS.get(doc.get("status"))
                if not status:
                    raise Invalid("status %r is not a page status" % doc.get("status"))
                if conn.execute("SELECT 1 FROM sections WHERE lesson_id = ? AND key = ?",
                                (lesson_id, doc.get("section"))).fetchone():
                    raise Invalid("section %r of %s is already filled by another document" % (doc.get("section"), lesson_id))
                saved = dict(doc, status=status, updated=doc.get("updated") or doc.get("submitted_at"))
                tutor.save_section(conn, language, lesson_id, saved, doc.get("checked_by"))
                # vocabulary.json already holds these grades
                if kind == "flashcards":
                    conn.execute("UPDATE sections SET graded = 1 WHERE lesson_id = ? AND key = ?", (lesson_id, doc["section"]))
            except Invalid as e:
                unplaced.append({"source": "sub", "key": name[:-len(".json")], "reason": str(e)})
        # exercise definitions of the oldest page go into the log of the lesson they were set in
        folder = os.path.join(args.workbook_dump, "ex")
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not name.endswith(".json"):
                continue
            doc = read_json(os.path.join(folder, name))
            exercise_id = doc.get("id") if isinstance(doc, dict) else None
            done_then = []
            if isinstance(exercise_id, str):
                old = re.fullmatch(r"%s-(\d{4}-\d{2}-\d{2})-.+" % re.escape(code), exercise_id)
                if old:
                    done_then = [l["id"] for l in lessons.values() if l["kind"] == "lesson" and l["finished"] == old.group(1)]
            if len(done_then) != 1:
                unplaced.append({"source": "ex", "key": name, "reason": "id names no date with exactly one finished lesson"})
                continue
            lesson = lessons[done_then[0]]
            lesson["log_md"] = "%s\n\n## Legacy workbook exercise (ex/%s)\n\n```json\n%s\n```\n" % (
                (lesson["log_md"] or "").rstrip("\n"), name[:-len(".json")], json.dumps(doc, ensure_ascii=False, indent=1))
            conn.execute("UPDATE lessons SET log_md = ? WHERE id = ?", (lesson["log_md"], lesson["id"]))

        # FILES WIN: TOPIC HISTORY PARTS
        for _, lesson_id, result in history:
            for part in result.split(" · "):
                words = part.split()
                key = STEPS.get(words[0].lower()) if words else None
                score = SCORE.search(part)
                if not key or not score:
                    continue
                file_score = (int(score.group(1)), int(score.group(2)))
                section = conn.execute('SELECT score, "max" FROM sections WHERE lesson_id = ? AND key = ?',
                                       (lesson_id, key)).fetchone()
                if not section:
                    mismatches.append({"lesson": lesson_id, "key": key, "dump": None, "file": score.group(0)})
                elif (section["score"], section["max"]) != file_score:
                    mismatches.append({"lesson": lesson_id, "key": key, "file": score.group(0),
                                       "dump": "%s/%s" % (section["score"], section["max"])})
                    conn.execute('UPDATE sections SET score = ?, "max" = ?, checked_by = \'tutor\' '
                                 'WHERE lesson_id = ? AND key = ?', file_score + (lesson_id, key))

        # FILES WIN: REVIEWS -> FLASHCARD SECTIONS
        placed_reviews, reviewed = 0, set()
        i = _section(lines, "reviews")
        for row in _table(lines, i + 1) if i is not None else []:
            date, words, score_text = _pick(row, "date"), _pick(row, "words"), _pick(row, "score")
            key = "%s|%s" % (date, words)
            if "review" in words.lower():
                section_key = "cards-start"
            elif "new" in words.lower():
                section_key = "cards-end"
            else:
                unplaced.append({"source": "reviews", "key": key, "reason": "Words names neither review nor new words"})
                continue
            done_then = [l["id"] for l in lessons.values() if l["kind"] == "lesson" and l["finished"] == date]
            if key in place:
                used.add(key)
                lesson_id = place[key]
            elif len(done_then) == 1:
                lesson_id = done_then[0]
            else:
                unplaced.append({"source": "reviews", "key": key, "reason": "%d lessons finished on %s" % (len(done_then), date)})
                continue
            if lesson_id not in lessons or (lesson_id, section_key) in reviewed:
                unplaced.append({"source": "reviews", "key": key,
                                 "reason": "no lesson %r or its %s already has a Reviews row" % (lesson_id, section_key)})
                continue
            reviewed.add((lesson_id, section_key))
            score = SCORE.search(score_text)
            file_score = None
            if score:
                file_score = (int(score.group(1)), int(score.group(2)))
            section = conn.execute('SELECT score, "max" FROM sections WHERE lesson_id = ? AND key = ?',
                                   (lesson_id, section_key)).fetchone()
            fields = {"tutor_note": "%s · %s" % (words, score_text), "graded": 1}
            if not section:
                tutor.save_section(conn, language, lesson_id, {"section": section_key, "kind": "flashcards",
                                                               "label": words, "status": "done"}, "tutor")
                if file_score:
                    fields.update(score=file_score[0], max=file_score[1])
            elif file_score and (section["score"], section["max"]) != file_score:
                mismatches.append({"lesson": lesson_id, "key": section_key, "file": score.group(0),
                                   "dump": "%s/%s" % (section["score"], section["max"])})
                fields.update(score=file_score[0], max=file_score[1], checked_by="tutor")
            conn.execute('UPDATE sections SET %s WHERE lesson_id = ? AND key = ?' % ", ".join('"%s" = ?' % c for c in fields),
                         list(fields.values()) + [lesson_id, section_key])
            placed_reviews += 1

        # MISTAKES
        rule = mistake_id = None
        for line in read_text(os.path.join(args.source, "mistakes.md")).splitlines():
            if line.startswith("## "):
                rule, mistake_id = line[3:].strip(), None
            elif rule is None or not line.strip():
                continue
            elif mistake_id is None:
                head = re.fullmatch(r"- count: (\d+) · last: (\d{4}-\d{2}-\d{2}) · status: (\S+)(.*)", line)
                if not head or head.group(3) not in ENUMS["mistake_status"]:
                    unplaced.append({"source": "mistakes", "key": rule, "text": line,
                                     "reason": "first bullet is not 'count · last · status' with a known status"})
                    rule = None
                    continue
                tail = head.group(4)
                streak = re.search(r" · streak: (\d+)", tail)
                if streak:
                    tail = tail.replace(streak.group(0), "", 1)
                unit = re.match(r"\s*\(([GP]\d+)", tail) if head.group(3) == "later" else None
                mistake_id = insert(conn, "mistakes", {
                    "language": language, "rule": rule, "count": int(head.group(1)), "last": head.group(2),
                    "status": head.group(3), "later_unit": unit.group(1) if unit else None,
                    "streak": int(streak.group(1)) if streak else 0, "note": tail.strip() or None,
                })
            else:
                example = re.fullmatch(r"- (\d{4}-\d{2}-\d{2})(?: \(([^)]*)\))?: (.*)", line)
                if not example:
                    unplaced.append({"source": "mistakes", "key": rule, "text": line, "reason": "not a '- YYYY-MM-DD: text' example"})
                    continue
                date, paren, body = example.groups()
                parts = [p.strip() for p in paren.split(",")] if paren else []
                lesson_id = parts.pop(0) if parts and re.fullmatch(r"%s-[a-z0-9-]+" % re.escape(code), parts[0]) else None
                if lesson_id is not None and lesson_id not in lessons:
                    unplaced.append({"source": "mistakes", "key": rule, "text": line, "reason": "no lesson %r" % lesson_id})
                    continue
                insert(conn, "mistake_examples", {"mistake_id": mistake_id, "date": date, "lesson_id": lesson_id,
                                                  "text": "(%s) %s" % (", ".join(parts), body) if parts else body})

        # COURSE UNITS
        for row in _table(read_text(os.path.join(args.source, "course-progress.md")).splitlines(), 0):
            unit, cell = _pick(row, "#"), _pick(row, "status")
            first = cell.split()[0] if cell.split() else ""
            parts = re.split(r"(?=\bpart \d+)", cell)[1:]
            part_words = [re.match(r"part \d+(?: \([^)]*\))? (\S+)", part) for part in parts]
            if first == "part" and all(word and word.group(1) == "done" for word in part_words):
                status, scored = "done", parts[-1]
            elif first == "part":
                status, scored = "partly", cell
            else:
                status, scored = first, cell
            if status not in ENUMS["course_status"]:
                unplaced.append({"source": "course", "key": unit, "text": cell, "reason": "status maps to no code"})
                continue
            if conn.execute("SELECT 1 FROM course_units WHERE language = ? AND unit = ?", (language, unit)).fetchone():
                unplaced.append({"source": "course", "key": unit, "reason": "unit listed twice"})
                continue
            when = re.search(r"(\d{4}-\d{2}-\d{2}),? (\d+/\d+)", scored)
            insert(conn, "course_units", {"language": language, "unit": unit, "status": status,
                                          "date": when.group(1) if when else None,
                                          "score": when.group(2) if when else None, "note": cell})

        # WORDS
        vocabulary = read_json(os.path.join(args.source, "vocabulary.json"))
        items = vocabulary.get("words") if isinstance(vocabulary, dict) else None
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise Invalid("vocabulary.json: expected {\"words\": [objects]}")
        for item in items:
            extra_fields = set(item) - set(COLUMN_KINDS["words"])
            if extra_fields:
                raise Invalid("vocabulary.json: %r has fields with no column: %s" % (item.get("word"), sorted(extra_fields)))
            norm = tutor.normalize(validate("word", item.get("word"), "text"))
            if conn.execute("SELECT 1 FROM words WHERE language = ? AND norm = ?", (language, norm)).fetchone():
                unplaced.append({"source": "vocabulary", "key": item["word"], "reason": "same norm as another word"})
                continue
            insert(conn, "words", dict(item, language=language, norm=norm, status=item.get("status") or "learning",
                                       nearly=item.get("nearly") or 0))
        folder = os.path.join(args.workbook_dump, "words")
        for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
            if not name.endswith(".json"):
                continue
            doc_id = name[:-len(".json")]
            doc = read_json(os.path.join(folder, name))
            if not isinstance(doc, dict):
                unplaced.append({"source": "words", "key": doc_id, "reason": "not a word document"})
                continue
            try:
                validate("word", doc.get("word"), "text")
                validate("translation", doc.get("translation"), "text_or_none")
            except Invalid as e:
                unplaced.append({"source": "words", "key": doc_id, "reason": str(e)})
                continue
            norm = tutor.normalize(doc["word"])
            if doc.get("synced") in (True, "True", "true"):
                skipped.append({"source": "words", "id": doc_id, "reason": "already synced"})
            elif conn.execute("SELECT 1 FROM words WHERE language = ? AND norm = ?", (language, norm)).fetchone():
                skipped.append({"source": "words", "id": doc_id, "reason": "already known"})
            elif not (doc.get("translation") or "").strip():
                unplaced.append({"source": "words", "key": doc_id, "reason": "needs a translation"})
            else:
                insert(conn, "words", {
                    "language": language, "norm": norm, "word": doc["word"].strip(),
                    "translation": doc["translation"].strip(), "gender": doc.get("gender"), "pos": doc.get("pos"),
                    "example": doc.get("example"), "example_translation": doc.get("example_translation"),
                    "notes": doc.get("context"), "added": doc.get("added"), "status": "queued", "box": 1,
                    "right": 0, "wrong": 0, "nearly": 0,
                })

        # REPORT AND CHECKS
        for key in sorted(set(place) - used):
            unplaced.append({"source": "map", "key": key, "reason": "matches nothing"})
        boxes = [0, 0, 0, 0, 0]
        statuses = {"learning": 0, "queued": 0}
        for row in conn.execute("SELECT status, box, COUNT(*) AS n FROM words WHERE language = ? GROUP BY status, box",
                                (language,)):
            statuses[row["status"]] += row["n"]
            boxes[row["box"] - 1] += row["n"]
        counts = {
            "words": sum(statuses.values()), "learning": statuses["learning"], "queued": statuses["queued"],
            "boxes": boxes,
            "mistake_rules": conn.execute("SELECT COUNT(*) FROM mistakes WHERE language = ?", (language,)).fetchone()[0],
            "history_rows": placed_history, "review_rows": placed_reviews,
            "lesson_json": conn.execute("SELECT COUNT(*) FROM lessons WHERE language = ? AND lesson_json IS NOT NULL",
                                        (language,)).fetchone()[0],
            "sub_docs": sub_docs, "lessons": len(lessons),
        }
        checks = []
        for name, expected in expect.items():
            if name not in counts:
                raise Invalid("expect: %r is not one of %s" % (name, ", ".join(counts)))
            checks.append({"name": name, "expected": expected, "actual": counts[name], "ok": counts[name] == expected})
        problems = tutor.find_problems(conn, language)
        checks.append({"name": "check", "expected": 0, "actual": len(problems), "ok": not problems})
        ok = all(c["ok"] for c in checks) and not unplaced
        # a failed run leaves the database empty, so it can be rerun as it is
        if ok:
            conn.commit()
        else:
            conn.rollback()
        tutor.emit({"counts": counts, "checks": checks, "mismatches": mismatches, "unplaced": unplaced,
                    "skipped": skipped, "left_for_sync": left_for_sync, "problems": problems})
        return 0 if ok else 1
    except (Invalid, sqlite3.IntegrityError) as e:
        if conn:
            conn.rollback()
        print(str(e), file=sys.stderr)
        return 2
    finally:
        if conn:
            conn.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
