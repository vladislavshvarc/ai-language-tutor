#!/usr/bin/env python3
"""Language-tutor progress database: schema, validation and commands over one SQLite file."""
import argparse
import datetime as dt
import difflib
import json
import os
import re
import sqlite3
import sys
import unicodedata

DEFAULT_DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "languages.db")

ENUMS = {
    "topic_status": ["done", "current", "next", "planned"],
    "lesson_status": ["in_progress", "done"],
    "lesson_kind": ["lesson", "exam", "retake"],
    "section_status": ["open", "done", "skipped"],
    "checked_by": ["page", "tutor"],
    "word_status": ["queued", "learning"],
    "mistake_status": ["active", "fixed?", "fixed", "later"],
    "course_status": ["-", "current", "review", "done", "known", "partly"],
    "note_kind": ["preference", "open_item"],
    "gender": ["m", "f", "n"],
}

# Kinds: an ENUMS key, or date / int / number (int or float) / flag (0 or 1) / text. A "_or_none" suffix allows NULL.
COLUMN_KINDS = {
    "languages": {
        "code": "text", "label": "text", "target_lang": "text", "level": "text",
        "explain_lang": "text", "started": "date", "workbook_url": "text_or_none",
        "paused_at": "text_or_none", "name": "text_or_none",
    },
    "topics": {
        "id": "int", "language": "text", "position": "int", "title": "text",
        "grammar": "text_or_none", "status": "topic_status",
    },
    "lessons": {
        "id": "text", "language": "text", "topic_id": "int_or_none", "part": "int_or_none",
        "title": "text", "started": "date", "finished": "date_or_none", "status": "lesson_status",
        "kind": "lesson_kind", "exam_score": "int_or_none", "exam_max": "int_or_none",
        "passed": "flag_or_none", "result_note": "text_or_none", "recap": "text_or_none",
        "lesson_json": "text_or_none", "log_md": "text_or_none", "finish_json": "text_or_none",
    },
    "sections": {
        "lesson_id": "text", "key": "text", "kind": "text", "label": "text",
        "status": "section_status", "score": "number_or_none", "max": "number_or_none",
        "drill_score": "number_or_none", "drill_max": "number_or_none",
        "checked_by": "checked_by_or_none", "answers_json": "text_or_none",
        "feedback_json": "text_or_none", "tutor_note": "text_or_none",
        "audio_path": "text_or_none", "done_at": "text_or_none",
        "doc_updated": "text_or_none", "graded": "flag", "extra_json": "text_or_none",
    },
    "words": {
        "language": "text", "norm": "text", "word": "text", "translation": "text",
        "gender": "gender_or_none", "pos": "text_or_none", "example": "text_or_none",
        "example_translation": "text_or_none", "notes": "text_or_none", "topic": "text_or_none",
        "added": "date_or_none", "status": "word_status", "box": "int",
        "next_review": "date_or_none", "last_reviewed": "date_or_none",
        "last_result": "text_or_none", "right": "int", "wrong": "int", "nearly": "int",
    },
    "mistakes": {
        "id": "int", "language": "text", "rule": "text", "count": "int", "last": "date_or_none",
        "status": "mistake_status", "later_unit": "text_or_none", "streak": "int",
        "note": "text_or_none", "streak_lesson": "text_or_none",
    },
    "mistake_examples": {
        "mistake_id": "int", "date": "date", "lesson_id": "text_or_none", "text": "text",
    },
    "course_units": {
        "language": "text", "unit": "text", "status": "course_status",
        "date": "date_or_none", "score": "text_or_none", "note": "text_or_none",
    },
    "level_history": {
        "language": "text", "date": "date", "level": "text", "why": "text_or_none",
    },
    "notes": {
        "language": "text", "kind": "note_kind", "text": "text", "created": "date",
        "closed": "date_or_none",
    },
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS languages (
    code TEXT NOT NULL, label TEXT NOT NULL, target_lang TEXT NOT NULL, level TEXT NOT NULL,
    explain_lang TEXT NOT NULL, started TEXT NOT NULL, workbook_url TEXT, paused_at TEXT, name TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS languages_code ON languages (code);

CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY, language TEXT NOT NULL REFERENCES languages (code),
    position INTEGER NOT NULL, title TEXT NOT NULL, grammar TEXT, status TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS topics_language_position ON topics (language, position);

CREATE TABLE IF NOT EXISTS lessons (
    id TEXT NOT NULL, language TEXT NOT NULL REFERENCES languages (code),
    topic_id INTEGER REFERENCES topics (id), part INTEGER, title TEXT NOT NULL,
    started TEXT NOT NULL, finished TEXT, status TEXT NOT NULL, kind TEXT NOT NULL,
    exam_score INTEGER, exam_max INTEGER, passed INTEGER, result_note TEXT, recap TEXT,
    lesson_json TEXT, log_md TEXT, finish_json TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS lessons_id ON lessons (id);
CREATE INDEX IF NOT EXISTS lessons_language_started ON lessons (language, started);

CREATE TABLE IF NOT EXISTS sections (
    lesson_id TEXT NOT NULL REFERENCES lessons (id), key TEXT NOT NULL, kind TEXT NOT NULL,
    label TEXT NOT NULL, status TEXT NOT NULL, score INTEGER, "max" INTEGER,
    drill_score INTEGER, drill_max INTEGER, checked_by TEXT, answers_json TEXT,
    feedback_json TEXT, tutor_note TEXT, audio_path TEXT, done_at TEXT, doc_updated TEXT,
    graded INTEGER NOT NULL DEFAULT 0, extra_json TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS sections_lesson_key ON sections (lesson_id, key);

CREATE TABLE IF NOT EXISTS words (
    language TEXT NOT NULL REFERENCES languages (code), norm TEXT NOT NULL, word TEXT NOT NULL,
    translation TEXT NOT NULL, gender TEXT, pos TEXT, example TEXT, example_translation TEXT,
    notes TEXT, topic TEXT, added TEXT, status TEXT NOT NULL, box INTEGER NOT NULL,
    next_review TEXT, last_reviewed TEXT, last_result TEXT, "right" INTEGER NOT NULL DEFAULT 0,
    wrong INTEGER NOT NULL DEFAULT 0, nearly INTEGER NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX IF NOT EXISTS words_language_norm ON words (language, norm);
CREATE INDEX IF NOT EXISTS words_language_status_review ON words (language, status, next_review);

CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY, language TEXT NOT NULL REFERENCES languages (code),
    rule TEXT NOT NULL, count INTEGER NOT NULL, last TEXT, status TEXT NOT NULL,
    later_unit TEXT, streak INTEGER NOT NULL DEFAULT 0, note TEXT, streak_lesson TEXT
);
CREATE INDEX IF NOT EXISTS mistakes_language_status_count ON mistakes (language, status, count);
CREATE INDEX IF NOT EXISTS mistakes_language_rule ON mistakes (language, rule);

CREATE TABLE IF NOT EXISTS mistake_examples (
    mistake_id INTEGER NOT NULL REFERENCES mistakes (id), date TEXT NOT NULL,
    lesson_id TEXT REFERENCES lessons (id), text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS mistake_examples_mistake_date ON mistake_examples (mistake_id, date);

CREATE TABLE IF NOT EXISTS course_units (
    language TEXT NOT NULL REFERENCES languages (code), unit TEXT NOT NULL,
    status TEXT NOT NULL, date TEXT, score TEXT, note TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS course_units_language_unit ON course_units (language, unit);

CREATE TABLE IF NOT EXISTS level_history (
    language TEXT NOT NULL REFERENCES languages (code), date TEXT NOT NULL,
    level TEXT NOT NULL, why TEXT
);
CREATE INDEX IF NOT EXISTS level_history_language_date ON level_history (language, date);

CREATE TABLE IF NOT EXISTS notes (
    language TEXT NOT NULL REFERENCES languages (code), kind TEXT NOT NULL,
    text TEXT NOT NULL, created TEXT NOT NULL, closed TEXT
);
CREATE INDEX IF NOT EXISTS notes_language_closed ON notes (language, closed);
CREATE INDEX IF NOT EXISTS notes_language_text ON notes (language, text);
"""

# Leading articles stripped when checking whether a word is already known.
ARTICLES = [
    "l'", "l’", "le ", "la ", "les ", "un ", "une ", "des ", "du ", "de la ", "de l'",
    "el ", "los ", "las ", "unos ", "unas ",
    "der ", "die ", "das ", "den ", "dem ", "des ", "ein ", "eine ", "einen ",
    "il ", "lo ", "gli ", "i ", "uno ", "un'",
    "o ", "a ", "os ", "as ", "um ", "uma ",
    "the ", "a ", "an ", "to ",
]

# Subcommands register here: name -> (add_args(parser), run(conn, args) -> exit code).
COMMANDS = {}


class Invalid(Exception):
    pass


def normalize(word):
    w = unicodedata.normalize("NFC", word.strip().lower())
    changed = True
    while changed:
        changed = False
        for a in ARTICLES:
            if w.startswith(a) and len(w) > len(a):
                w = w[len(a):].strip()
                changed = True
    w = re.sub(r"\s*\(.*?\)\s*", " ", w)  # drop "(m)", "(f)" style notes
    return re.sub(r"\s+", " ", w).strip()


def validate(field, value, kind):
    """Returns value if it fits kind, otherwise raises Invalid naming the field and value."""
    if kind.endswith("_or_none"):
        if value is None:
            return None
        kind = kind[:-len("_or_none")]
    if kind in ENUMS:
        if value in ENUMS[kind]:
            return value
        raise Invalid("%s: %r is not one of %s" % (field, value, ", ".join(ENUMS[kind])))
    if kind == "date":
        # fromisoformat alone also accepts "20260131" on Python 3.11+
        if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            try:
                dt.date.fromisoformat(value)
                return value
            except ValueError:
                pass
        raise Invalid("%s: %r is not a date in YYYY-MM-DD form" % (field, value))
    if kind == "int":
        if isinstance(value, int) and not isinstance(value, bool):
            return value
        raise Invalid("%s: %r is not an integer" % (field, value))
    if kind == "number":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return value
        raise Invalid("%s: %r is not a number" % (field, value))
    if kind == "flag":
        if value in (0, 1) and isinstance(value, int) and not isinstance(value, bool):
            return value
        raise Invalid("%s: %r is not one of 0, 1" % (field, value))
    if isinstance(value, str):
        return value
    raise Invalid("%s: %r is not text" % (field, value))


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    return conn


def today(args):
    if args.today:
        return dt.date.fromisoformat(args.today)
    return dt.date.today()


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=1))


def positive_int(text):
    """Parses a count option that must be 1 or more."""
    value = int(text)
    if value < 1:
        raise argparse.ArgumentTypeError("%r is not 1 or more" % text)
    return value


def init_args(p):
    p.add_argument("language")
    p.add_argument("--label", required=True)
    p.add_argument("--target-lang", required=True)
    p.add_argument("--level", required=True)
    p.add_argument("--explain-lang", required=True)
    p.add_argument("--name")
    p.add_argument("--workbook-url")


def init_run(conn, args):
    row = {
        "code": validate("language", args.language, "text"),
        "label": args.label,
        "target_lang": args.target_lang,
        "level": args.level,
        "explain_lang": args.explain_lang,
        "started": today(args).isoformat(),
        "workbook_url": args.workbook_url,
        "name": args.name,
    }
    for column, value in row.items():
        validate(column, value, COLUMN_KINDS["languages"][column])
    if conn.execute("SELECT 1 FROM languages WHERE code = ?", (args.language,)).fetchone():
        raise Invalid("language: %r already exists" % args.language)
    with conn:
        conn.execute(
            "INSERT INTO languages (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))),
            list(row.values()),
        )
    emit({"language": args.language, "level": args.level, "started": row["started"]})
    return 0


def languages_run(conn, args):
    rows = conn.execute("SELECT code, label, level, explain_lang, name, workbook_url, paused_at FROM languages "
                        "ORDER BY code LIMIT 100")
    emit([dict(r) for r in rows])
    return 0


def language_set_args(p):
    p.add_argument("language")
    p.add_argument("--explain-lang")
    p.add_argument("--name")
    p.add_argument("--label")
    p.add_argument("--workbook-url")
    pause = p.add_mutually_exclusive_group()
    pause.add_argument("--paused-at")
    pause.add_argument("--clear-pause", action="store_true")


def language_set_run(conn, args):
    need_language(conn, args.language)
    fields = {column: value for column, value in (("explain_lang", args.explain_lang), ("name", args.name),
                                                  ("label", args.label), ("workbook_url", args.workbook_url),
                                                  ("paused_at", args.paused_at)) if value is not None}
    if args.clear_pause:
        fields["paused_at"] = None
    if not fields:
        raise Invalid("input: give at least one of --explain-lang, --name, --label, --workbook-url, --paused-at, --clear-pause")
    for column, value in fields.items():
        validate(column, value, COLUMN_KINDS["languages"][column])
    with conn:
        conn.execute("UPDATE languages SET %s WHERE code = ?" % ", ".join("%s = ?" % c for c in fields),
                     list(fields.values()) + [args.language])
    emit({"language": args.language, "changed": sorted(fields)})
    return 0


def check_args(p):
    p.add_argument("language", nargs="?")


def find_problems(conn, language):
    # tables without a language column: WHERE clause restricting rows to one language
    scope = {
        "languages": "code = ?",
        "sections": "lesson_id IN (SELECT id FROM lessons WHERE language = ?)",
        "mistake_examples": "mistake_id IN (SELECT id FROM mistakes WHERE language = ?)",
    }
    if language:
        need_language(conn, language)
    problems = []
    for table, kinds in COLUMN_KINDS.items():
        sql = "SELECT rowid AS _rowid, * FROM %s" % table
        params = ()
        if language:
            sql += " WHERE " + scope.get(table, "language = ?")
            params = (language,)
        for row in conn.execute(sql, params):
            for column, kind in kinds.items():
                try:
                    validate(column, row[column], kind)
                except Invalid as e:
                    problems.append({
                        "table": table, "rowid": row["_rowid"], "field": column,
                        "value": row[column], "error": str(e),
                    })
    return problems


def check_run(conn, args):
    problems = find_problems(conn, args.language)
    emit({"ok": not problems, "problems": problems})
    return 1 if problems else 0


INTERVALS = {1: 1, 2: 3, 3: 7, 4: 14, 5: 30}


def read_input(file):
    """Parses JSON from the file, or from stdin when no file is given."""
    try:
        if file:
            with open(file, encoding="utf-8") as f:
                return json.load(f)
        raw = sys.stdin.read()
        if not raw.strip():
            raise Invalid("input: expected JSON on stdin or --file")
        return json.loads(raw)
    except (OSError, ValueError) as e:
        raise Invalid("input: %s" % e)


def word_add_args(p):
    p.add_argument("language")
    p.add_argument("--topic")
    p.add_argument("--queue", action="store_true")
    p.add_argument("--file")


def word_add_run(conn, args):
    items = read_input(args.file)
    if isinstance(items, dict):
        items = [items]
    if not isinstance(items, list):
        raise Invalid("input: expected a JSON object or a list of objects")
    if not conn.execute("SELECT 1 FROM languages WHERE code = ?", (args.language,)).fetchone():
        raise Invalid("language: %r does not exist" % args.language)
    today_ = today(args)
    tomorrow = (today_ + dt.timedelta(days=INTERVALS[1])).isoformat()
    added, taught, skipped = [], [], []
    with conn:
        for item in items:
            if not isinstance(item, dict):
                raise Invalid("input: %r is not an object" % (item,))
            fields = {}
            for column in ("word", "translation", "gender", "pos", "example", "example_translation", "notes", "topic"):
                value = item.get(column)
                if column == "topic" and not value:
                    value = args.topic
                fields[column] = validate(column, value, COLUMN_KINDS["words"][column])
            validate("status", item.get("status"), "word_status_or_none")
            fields["word"] = fields["word"].strip()
            fields["translation"] = fields["translation"].strip()
            norm = normalize(fields["word"])
            if not norm:
                raise Invalid("word: %r has no word in it" % fields["word"])
            want_queue = args.queue or item.get("status") == "queued"
            old = conn.execute("SELECT word, status, topic FROM words WHERE language = ? AND norm = ?",
                               (args.language, norm)).fetchone()
            if old and old["status"] == "queued" and not want_queue:
                # a queued word reaching a lesson: fresh values overwrite, empty ones keep the noted data
                kept = {c: v for c, v in fields.items() if v and c != "word"}
                kept.update(status="learning", box=1, next_review=tomorrow, added=today_.isoformat())
                conn.execute("UPDATE words SET %s WHERE language = ? AND norm = ?"
                             % ", ".join("%s = ?" % c for c in kept), list(kept.values()) + [args.language, norm])
                taught.append(old["word"])
            elif old:
                skipped.append([item["word"], "already %s (topic: %s)" % (
                    "queued" if old["status"] == "queued" else "known", old["topic"] or "?")])
            else:
                fields.update(language=args.language, norm=norm, added=today_.isoformat(), box=1,
                              status="queued" if want_queue else "learning",
                              next_review=None if want_queue else tomorrow)
                conn.execute("INSERT INTO words (%s) VALUES (%s)" % (", ".join(fields), ", ".join("?" * len(fields))),
                             list(fields.values()))
                added.append(fields["word"])
    total = conn.execute("SELECT COUNT(*) FROM words WHERE language = ?", (args.language,)).fetchone()[0]
    emit({"added": added, "queued": args.queue, "taught_now": taught, "skipped": skipped, "total": total})
    return 0


def word_edit_args(p):
    p.add_argument("language")
    p.add_argument("--word", required=True)
    for column in ("translation", "gender", "pos", "example", "example-translation", "notes", "topic"):
        p.add_argument("--" + column)


def word_edit_run(conn, args):
    fields = {column: getattr(args, column) for column in ("translation", "gender", "pos", "example",
                                                          "example_translation", "notes", "topic")
              if getattr(args, column) is not None}
    if not fields:
        raise Invalid("input: give at least one field to change")
    for column, value in fields.items():
        validate(column, value, COLUMN_KINDS["words"][column])
    with conn:
        changed = conn.execute("UPDATE words SET %s WHERE language = ? AND norm = ?" % ", ".join("%s = ?" % c for c in fields),
                               list(fields.values()) + [args.language, normalize(args.word)]).rowcount
    if not changed:
        raise Invalid("word: %r is not in the vocabulary of %s" % (args.word, args.language))
    emit({"word": args.word, "changed": sorted(fields)})
    return 0


def word_queue_args(p):
    p.add_argument("language")
    p.add_argument("--limit", type=positive_int, default=20)


def word_queue_run(conn, args):
    total = conn.execute("SELECT COUNT(*) FROM words WHERE language = ? AND status = 'queued'",
                         (args.language,)).fetchone()[0]
    rows = conn.execute(
        "SELECT word, translation, gender, pos, example, added, notes FROM words "
        "WHERE language = ? AND status = 'queued' ORDER BY added, rowid LIMIT ?", (args.language, args.limit))
    emit({"queued_total": total, "items": [
        {"word": r["word"], "translation": r["translation"], "gender": r["gender"], "pos": r["pos"],
         "example": r["example"], "noted": r["added"], "context": r["notes"]} for r in rows]})
    return 0


def word_teach_args(p):
    p.add_argument("language")
    p.add_argument("--topic", required=True)
    p.add_argument("--words")
    p.add_argument("--file")


def word_teach_run(conn, args):
    if args.file:
        names = read_input(args.file)
    elif args.words:
        names = [x.strip() for x in re.split(r"[;\n]", args.words) if x.strip()]
    else:
        raise Invalid("input: give --words or --file")
    if not isinstance(names, list):
        raise Invalid("input: expected a list of words")
    today_ = today(args)
    tomorrow = (today_ + dt.timedelta(days=INTERVALS[1])).isoformat()
    taught, already, missing = [], [], []
    with conn:
        for name in names:
            if isinstance(name, dict):
                name = name.get("word")
            validate("word", name, "text")
            norm = normalize(name)
            row = conn.execute("SELECT word, status FROM words WHERE language = ? AND norm = ?",
                               (args.language, norm)).fetchone()
            if not row:
                missing.append(name)
            elif row["status"] == "queued":
                conn.execute("UPDATE words SET status = 'learning', box = 1, next_review = ?, added = ?, topic = ? "
                             "WHERE language = ? AND norm = ?",
                             (tomorrow, today_.isoformat(), args.topic, args.language, norm))
                taught.append(row["word"])
            else:
                already.append(row["word"])
    emit({"taught": taught, "already_learning": already, "not_found": missing})
    return 0


def word_due_args(p):
    p.add_argument("language")
    p.add_argument("--limit", type=positive_int, default=15)
    p.add_argument("--topic")


def word_due_run(conn, args):
    today_ = today(args)
    where = "language = ? AND status = 'learning' AND next_review <= ?"
    params = [args.language, today_.isoformat()]
    if args.topic:
        where += " AND topic = ?"
        params.append(args.topic)
    total = conn.execute("SELECT COUNT(*) FROM words WHERE " + where, params).fetchone()[0]
    rows = conn.execute(
        "SELECT word, translation, gender, box, next_review, topic FROM words WHERE %s "
        "ORDER BY box, next_review, \"right\" - wrong LIMIT ?" % where, params + [args.limit])
    emit({"today": today_.isoformat(), "due_total": total, "items": [
        {"word": r["word"], "translation": r["translation"], "gender": r["gender"], "box": r["box"],
         "overdue_days": (today_ - dt.date.fromisoformat(r["next_review"])).days, "topic": r["topic"]}
        for r in rows]})
    return 0


def grade_words(conn, language, results, today):
    """Applies Leitner grades to words and returns the graded and not found words; the caller owns the transaction."""
    graded, missing = [], []
    today_text = today.isoformat()
    for result in results:
        word = validate("word", result.get("word"), "text")
        if "correct" not in result and "result" not in result:
            raise Invalid("word %r: missing correct/result" % word)
        norm = normalize(word)
        row = conn.execute('SELECT * FROM words WHERE language = ? AND norm = ?', (language, norm)).fetchone()
        if not row:
            missing.append(word)
            continue
        verdict = result.get("correct", result.get("result"))
        if isinstance(verdict, str):
            verdict = verdict.strip().lower()
            if verdict in ("right", "correct", "true", "yes", "ok"):
                verdict = "right"
            elif verdict in ("nearly", "nearly right", "almost", "partial"):
                verdict = "nearly"
            else:
                verdict = "wrong"
        elif isinstance(verdict, bool):
            verdict = "right" if verdict else "wrong"
        else:
            raise Invalid("word %r: result %r is not true/false or a text grade" % (word, verdict))
        # a word graded in a lesson was taught there
        queued = row["status"] == "queued"
        old = 1 if queued else row["box"]
        next_review = (today + dt.timedelta(days=INTERVALS[1])).isoformat() if queued else row["next_review"]
        right, wrong, nearly = row["right"], row["wrong"], row["nearly"]
        # at most one promotion per day: practice rounds plus an exam on the same day must not push a new word to box 3-4
        already = row["last_reviewed"] == today_text and row["last_result"] == "right"
        new = old
        if verdict == "nearly":
            nearly += 1
            next_review = (today + dt.timedelta(days=1)).isoformat()
        elif verdict == "right":
            right += 1
            if not already:
                new = min(5, old + 1)
                next_review = (today + dt.timedelta(days=INTERVALS[new])).isoformat()
        else:
            wrong += 1
            new = 1
            next_review = (today + dt.timedelta(days=INTERVALS[1])).isoformat()
        conn.execute(
            'UPDATE words SET status = \'learning\', added = ?, box = ?, next_review = ?, last_reviewed = ?, '
            'last_result = ?, "right" = ?, wrong = ?, nearly = ? WHERE language = ? AND norm = ?',
            (today_text if queued else row["added"], new, next_review, today_text, verdict, right, wrong, nearly,
             language, norm))
        graded.append({"word": row["word"], "result": verdict, "box": "%d->%d" % (old, new), "next_review": next_review})
    return {"graded": graded, "not_found": missing}


def word_grade_args(p):
    p.add_argument("language")
    p.add_argument("--file")


def word_grade_run(conn, args):
    results = read_input(args.file)
    if isinstance(results, dict):
        results = [{"word": word, "correct": verdict} for word, verdict in results.items()]
    if not isinstance(results, list) or not all(isinstance(r, dict) for r in results):
        raise Invalid("input: expected an object {word: verdict} or a list of objects")
    with conn:
        report = grade_words(conn, args.language, results, today(args))
    emit(report)
    return 0


def word_stats_args(p):
    p.add_argument("language")


def word_stats_run(conn, args):
    today_ = today(args)
    queued = conn.execute("SELECT COUNT(*) FROM words WHERE language = ? AND status = 'queued'",
                          (args.language,)).fetchone()[0]
    rows = conn.execute(
        'SELECT box, COUNT(*) AS n, SUM(next_review <= ?) AS due_today, SUM(next_review <= ?) AS due_week, '
        'SUM("right") AS right, SUM(wrong) AS wrong FROM words WHERE language = ? AND status = \'learning\' '
        'GROUP BY box', (today_.isoformat(), (today_ + dt.timedelta(days=7)).isoformat(), args.language)).fetchall()
    boxes = {str(box): 0 for box in INTERVALS}
    for r in rows:
        boxes[str(r["box"])] = r["n"]
    right = sum(r["right"] for r in rows)
    wrong = sum(r["wrong"] for r in rows)
    emit({"total": sum(r["n"] for r in rows), "queued": queued, "boxes": boxes,
          "due_today": sum(r["due_today"] for r in rows), "due_within_7_days": sum(r["due_week"] for r in rows),
          "review_accuracy_pct": round(100 * right / (right + wrong)) if right + wrong else None,
          "mastered_box5": boxes["5"]})
    return 0


def word_deck_args(p):
    p.add_argument("language")
    p.add_argument("--topic")
    p.add_argument("--added")
    p.add_argument("--limit", type=positive_int, default=12)
    p.add_argument("--min", type=int, default=6)


def word_deck_run(conn, args):
    today_ = today(args).isoformat()
    columns = "word, translation, gender, pos, example, example_translation, box, wrong, nearly, topic"
    weakest = "ORDER BY box, -(wrong + nearly), rowid"
    if args.topic or args.added:
        where, value = ("topic = ?", args.topic) if args.topic else ("added = ?", validate("--added", args.added, "date"))
        rows = conn.execute("SELECT %s FROM words WHERE language = ? AND status = 'learning' AND %s ORDER BY rowid LIMIT ?"
                            % (columns, where), (args.language, value, args.limit)).fetchall()
    else:
        rows = conn.execute("SELECT %s FROM words WHERE language = ? AND status = 'learning' AND next_review <= ? %s LIMIT ?"
                            % (columns, weakest), (args.language, today_, args.limit)).fetchall()
        if len(rows) < args.min:
            rows += conn.execute("SELECT %s FROM words WHERE language = ? AND status = 'learning' AND next_review > ? %s LIMIT ?"
                                 % (columns, weakest), (args.language, today_, args.min - len(rows))).fetchall()
        rows = rows[:args.limit]
    emit({"today": today_, "count": len(rows), "words": [dict(r) for r in rows]})
    return 0


def word_known_args(p):
    p.add_argument("language")
    p.add_argument("--limit", type=positive_int, default=5000)


def word_known_run(conn, args):
    taught = queued = 0
    for status, count in conn.execute("SELECT status, COUNT(*) FROM words WHERE language = ? GROUP BY status", (args.language,)):
        if status == "queued":
            queued = count
        else:
            taught += count
    rows = conn.execute("SELECT word, translation, box, topic FROM words WHERE language = ? AND status = 'learning' "
                        "ORDER BY rowid LIMIT ?", (args.language, args.limit))
    for r in rows:
        print("%s\t%s\tbox %d\t%s" % (r["word"], r["translation"], r["box"], r["topic"] or ""))
    print("# %d words taught · %d queued (tutor.py word-queue)" % (taught, queued), file=sys.stderr)
    return 0


def need_language(conn, code):
    if not conn.execute("SELECT 1 FROM languages WHERE code = ?", (code,)).fetchone():
        raise Invalid("language: %r does not exist" % code)


def need_lesson(conn, language, lesson_id):
    row = conn.execute("SELECT * FROM lessons WHERE id = ?", (lesson_id,)).fetchone()
    if not row or row["language"] != language:
        raise Invalid("lesson: %r does not exist in %s" % (lesson_id, language))
    return row


def lesson_start_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)
    p.add_argument("--title", required=True)
    p.add_argument("--started", required=True)
    p.add_argument("--topic-position", type=int)
    p.add_argument("--part", type=int)
    p.add_argument("--kind", default="lesson")


def lesson_start_run(conn, args):
    need_language(conn, args.language)
    topic_id = None
    if args.topic_position is not None:
        topic = conn.execute("SELECT id FROM topics WHERE language = ? AND position = ? LIMIT 1",
                             (args.language, args.topic_position)).fetchone()
        if not topic:
            raise Invalid("topic-position: %r is not in the topic plan" % args.topic_position)
        topic_id = topic["id"]
    row = {"id": args.id, "language": args.language, "topic_id": topic_id, "part": args.part, "title": args.title,
           "started": args.started, "status": "in_progress", "kind": args.kind}
    for column, value in row.items():
        validate(column, value, COLUMN_KINDS["lessons"][column])
    if conn.execute("SELECT 1 FROM lessons WHERE id = ?", (args.id,)).fetchone():
        raise Invalid("id: lesson %r already exists" % args.id)
    with conn:
        conn.execute("INSERT INTO lessons (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))),
                     list(row.values()))
    emit({"lesson": args.id, "status": "in_progress", "topic_id": topic_id})
    return 0


def lesson_save_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)
    p.add_argument("--file")


def lesson_save_run(conn, args):
    doc = read_input(args.file)
    if not isinstance(doc, dict) or doc.get("id") != args.id:
        raise Invalid("input: the lesson JSON must be an object with id %r" % args.id)
    need_lesson(conn, args.language, args.id)
    with conn:
        conn.execute("UPDATE lessons SET lesson_json = ? WHERE id = ?", (json.dumps(doc, ensure_ascii=False), args.id))
    emit({"lesson": args.id, "saved": True})
    return 0


def lesson_export_args(p):
    p.add_argument("language")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--id")
    group.add_argument("--last", type=positive_int)
    p.add_argument("--out-dir", required=True)


def lesson_export_run(conn, args):
    if args.id:
        need_lesson(conn, args.language, args.id)
        rows = conn.execute("SELECT id, lesson_json FROM lessons WHERE id = ?", (args.id,)).fetchall()
        if rows[0]["lesson_json"] is None:
            raise Invalid("id: lesson %r has no saved lesson JSON" % args.id)
    else:
        rows = conn.execute("SELECT id, lesson_json FROM lessons WHERE language = ? AND lesson_json IS NOT NULL "
                            "ORDER BY COALESCE(finished, started) DESC, rowid DESC LIMIT ?", (args.language, args.last)).fetchall()
    os.makedirs(args.out_dir, exist_ok=True)
    paths = []
    for row in rows:
        path = os.path.join(args.out_dir, row["id"] + ".lesson.json")
        with open(path, "w", encoding="utf-8") as f:
            f.write(row["lesson_json"])
        paths.append(path)
    emit({"files": paths})
    return 0


def lesson_show_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)


def lesson_show_run(conn, args):
    lesson = need_lesson(conn, args.language, args.id)
    print("%s · %s · %s · %s · started %s%s" % (
        lesson["id"], lesson["title"], lesson["kind"], lesson["status"], lesson["started"],
        " · finished %s" % lesson["finished"] if lesson["finished"] else ""))
    if lesson["exam_score"] is not None:
        print("exam: %s/%s%s %s" % (lesson["exam_score"], lesson["exam_max"],
                                    "" if lesson["passed"] is None else (" passed" if lesson["passed"] else " not passed"),
                                    lesson["result_note"] or ""))
    print()
    print("key\tkind\tstatus\tscore\tdrill\tchecked_by\ttutor_note")
    sections = conn.execute("SELECT * FROM sections WHERE lesson_id = ? ORDER BY rowid LIMIT 200", (args.id,)).fetchall()
    for s in sections:
        score = "" if s["score"] is None else "%s/%s" % (s["score"], s["max"])
        drill = "" if s["drill_score"] is None else "%s/%s" % (s["drill_score"], s["drill_max"])
        print("\t".join([s["key"], s["kind"], s["status"], score, drill, s["checked_by"] or "", s["tutor_note"] or ""]))
    for s in sections:
        extra = json.loads(s["extra_json"]) if s["extra_json"] else {}
        turns = extra.get("turns")
        if isinstance(turns, list) and turns:
            print("\n## %s: turns" % s["key"])
            for turn in turns:
                if isinstance(turn, dict):
                    print("%s: %s" % (turn.get("who"), turn.get("text")))
        pronunciation = extra.get("pronunciation")
        if isinstance(pronunciation, dict):
            print("\n## %s: pronunciation (%s)" % (s["key"], pronunciation.get("by")))
            if pronunciation.get("transcript_heard"):
                print("heard: %s" % pronunciation["transcript_heard"])
            for note in pronunciation.get("notes") or []:
                print("- %s" % note)
    if lesson["recap"]:
        print("\n## recap\n" + lesson["recap"])
    finish = json.loads(lesson["finish_json"]) if lesson["finish_json"] else {}
    if isinstance(finish.get("digest"), list) and finish["digest"]:
        print("\n## finish digest")
        for item in finish["digest"]:
            if isinstance(item, dict):
                print("%s · %s · %s · %s%s" % (item.get("key"), item.get("title"), item.get("status"), item.get("score"),
                                              " — %s" % item["summary"] if item.get("summary") else ""))
    if lesson["log_md"]:
        print("\n## log\n" + lesson["log_md"])
    return 0


def lesson_finish_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)
    p.add_argument("--finished", required=True)
    p.add_argument("--exam-score", type=int)
    p.add_argument("--exam-max", type=int)
    p.add_argument("--passed", type=int)
    p.add_argument("--result-note")
    p.add_argument("--recap-file")


def lesson_finish_run(conn, args):
    need_lesson(conn, args.language, args.id)
    fields = {"finished": args.finished, "status": "done", "exam_score": args.exam_score, "exam_max": args.exam_max,
              "passed": args.passed, "result_note": args.result_note}
    if args.recap_file:
        try:
            with open(args.recap_file, encoding="utf-8") as f:
                fields["recap"] = f.read()
        except OSError as e:
            raise Invalid("recap-file: %s" % e)
    for column, value in fields.items():
        validate(column, value, COLUMN_KINDS["lessons"][column])
    # options not given keep what the lesson already has
    fields = {c: v for c, v in fields.items() if v is not None}
    with conn:
        conn.execute("UPDATE lessons SET %s WHERE id = ?" % ", ".join("%s = ?" % c for c in fields),
                     list(fields.values()) + [args.id])
    emit({"lesson": args.id, "status": "done", "finished": args.finished})
    return 0


def save_section(conn, language, lesson_id, doc, checked_by):
    """Upserts one lesson section from a page document; the caller owns the transaction."""
    if not isinstance(doc, dict):
        raise Invalid("section: %r is not an object" % (doc,))
    need_lesson(conn, language, lesson_id)
    kinds = COLUMN_KINDS["sections"]
    key = validate("section", doc.get("section"), "text")
    audio = doc.get("audio")
    row = {
        "kind": validate("kind", doc.get("kind"), kinds["kind"]),
        "label": validate("label", doc.get("label"), kinds["label"]),
        "status": validate("status", doc.get("status"), kinds["status"]),
        "checked_by": validate("checked_by", checked_by, kinds["checked_by"]),
        "audio_path": validate("audio", audio.get("url") if isinstance(audio, dict) else audio, kinds["audio_path"]),
        "done_at": validate("checked_at", doc.get("checked_at"), kinds["done_at"]),
        "doc_updated": validate("updated", doc.get("updated"), kinds["doc_updated"]),
        "score": None, "max": None, "drill_score": None, "drill_max": None,
    }
    feedback = doc.get("feedback")
    if isinstance(feedback, dict) and "score" in feedback:
        row["score"] = validate("feedback.score", feedback["score"], "number")
        if feedback.get("total") is not None:
            row["max"] = validate("feedback.total", feedback["total"], "number")
        elif isinstance(feedback.get("items"), list):
            # a check written without a total still lists the items it scored
            row["max"] = len(feedback["items"])
    cards = doc.get("cards")
    if row["kind"] == "flashcards" and isinstance(cards, dict):
        row["score"] = sum(1 for card in cards.values() if isinstance(card, dict) and card.get("first") == "right")
        row["max"] = len(cards)
    drill = doc.get("drill_score")
    if drill is not None:
        match = re.fullmatch(r"(\d+)/(\d+)", str(drill))
        if not match:
            raise Invalid("drill_score: %r is not in N/M form" % (drill,))
        row["drill_score"], row["drill_max"] = int(match.group(1)), int(match.group(2))
    for column, field in (("answers_json", "answers"), ("feedback_json", "feedback")):
        row[column] = json.dumps(doc[field], ensure_ascii=False) if doc.get(field) is not None else None
    # page bookkeeping and the fields stored in columns above; every other field is kept whole in extra_json
    columned = {"language", "lesson_id", "section", "kind", "label", "title", "status", "synced", "synced_at",
                "updated", "checked_at", "checked_by", "submitted_at", "skipped_at", "exercise_id", "step_label",
                "answers", "feedback", "drill_score"}
    extra = {field: value for field, value in doc.items()
             if field not in columned and not (field == "audio" and not isinstance(value, dict))}
    row["extra_json"] = json.dumps(extra, ensure_ascii=False) if extra else None
    old = conn.execute("SELECT 1 FROM sections WHERE lesson_id = ? AND key = ?", (lesson_id, key)).fetchone()
    if old:
        conn.execute('UPDATE sections SET %s WHERE lesson_id = ? AND key = ?'
                     % ", ".join('"%s" = ?' % c for c in row), list(row.values()) + [lesson_id, key])
    else:
        row.update(lesson_id=lesson_id, key=key)
        conn.execute("INSERT INTO sections (%s) VALUES (%s)"
                     % (", ".join('"%s"' % c for c in row), ", ".join("?" * len(row))), list(row.values()))
    return {"lesson": lesson_id, "key": key, "created": not old, "status": row["status"],
            "score": row["score"], "max": row["max"], "drill_score": row["drill_score"], "drill_max": row["drill_max"]}


def lesson_reset_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)


def lesson_reset_run(conn, args):
    need_lesson(conn, args.language, args.id)
    with conn:
        removed = conn.execute("DELETE FROM sections WHERE lesson_id = ?", (args.id,)).rowcount
        conn.execute("UPDATE lessons SET status = 'in_progress', finished = NULL, recap = NULL, finish_json = NULL "
                     "WHERE id = ?", (args.id,))
    emit({"lesson": args.id, "sections_removed": removed})
    return 0


def section_save_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--file")


def section_save_run(conn, args):
    doc = read_input(args.file)
    if not isinstance(doc, dict):
        raise Invalid("input: expected a JSON object")
    if doc.get("section", args.key) != args.key:
        raise Invalid("section: %r in the file is not %r" % (doc["section"], args.key))
    doc["section"] = args.key
    with conn:
        report = save_section(conn, args.language, args.id, doc, "tutor")
    emit(report)
    return 0


def section_fix_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--score")
    p.add_argument("--max")
    p.add_argument("--note", required=True)


def section_fix_run(conn, args):
    need_lesson(conn, args.language, args.id)
    fields = {}
    for column, value in (("score", args.score), ("max", args.max)):
        if value is None:
            continue
        if not re.fullmatch(r"\d+(\.\d+)?", value):
            raise Invalid("%s: %r is not a number" % (column, value))
        fields[column] = validate(column, float(value) if "." in value else int(value), "number")
    fields.update(tutor_note=args.note, checked_by="tutor")
    with conn:
        changed = conn.execute('UPDATE sections SET %s WHERE lesson_id = ? AND key = ?'
                               % ", ".join('"%s" = ?' % c for c in fields),
                               list(fields.values()) + [args.id, args.key]).rowcount
    if not changed:
        raise Invalid("key: lesson %r has no section %r" % (args.id, args.key))
    emit({"lesson": args.id, "key": args.key, "fixed": sorted(fields)})
    return 0


def find_mistake(conn, language, rule):
    row = conn.execute("SELECT * FROM mistakes WHERE language = ? AND rule = ? LIMIT 1", (language, rule)).fetchone()
    if not row:
        rules = [r["rule"] for r in conn.execute("SELECT rule FROM mistakes WHERE language = ? LIMIT 5000", (language,))]
        close = difflib.get_close_matches(rule, rules, n=5, cutoff=0)
        raise Invalid("rule: %r is not in the mistakes of %s; closest: %s" % (rule, language, " | ".join(close) or "none"))
    return row


def mistake_add_args(p):
    p.add_argument("language")
    p.add_argument("--rule", required=True)
    p.add_argument("--status", default="active")
    p.add_argument("--later-unit")


def mistake_add_run(conn, args):
    need_language(conn, args.language)
    row = {"language": args.language, "rule": args.rule, "count": 0, "status": args.status,
           "later_unit": args.later_unit, "streak": 0}
    for column, value in row.items():
        validate(column, value, COLUMN_KINDS["mistakes"][column])
    if conn.execute("SELECT 1 FROM mistakes WHERE language = ? AND rule = ? LIMIT 1",
                    (args.language, args.rule)).fetchone():
        raise Invalid("rule: %r already exists" % args.rule)
    with conn:
        conn.execute("INSERT INTO mistakes (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))),
                     list(row.values()))
    emit({"rule": args.rule, "status": args.status})
    return 0


def mistake_list_args(p):
    p.add_argument("language")
    p.add_argument("--status")
    p.add_argument("--limit", type=positive_int, default=200)


def mistake_list_run(conn, args):
    need_language(conn, args.language)
    where, params = "language = ?", [args.language]
    if args.status is not None:
        where += " AND status = ?"
        params.append(validate("status", args.status, "mistake_status"))
    rows = conn.execute("SELECT rule, count, last, status, later_unit, streak, note FROM mistakes WHERE %s "
                        "ORDER BY count DESC, id LIMIT ?" % where, params + [args.limit])
    emit([dict(r) for r in rows])
    return 0


def mistake_set_args(p):
    p.add_argument("language")
    p.add_argument("--rule", required=True)
    p.add_argument("--status")
    later = p.add_mutually_exclusive_group()
    later.add_argument("--later-unit")
    later.add_argument("--clear-later-unit", action="store_true")
    p.add_argument("--note")


def mistake_set_run(conn, args):
    mistake = find_mistake(conn, args.language, args.rule)
    fields = {column: value for column, value in (("status", args.status), ("later_unit", args.later_unit),
                                                  ("note", args.note)) if value is not None}
    if args.clear_later_unit:
        fields["later_unit"] = None
    if not fields:
        raise Invalid("input: give at least one of --status, --later-unit, --clear-later-unit, --note")
    for column, value in fields.items():
        validate(column, value, COLUMN_KINDS["mistakes"][column])
    with conn:
        conn.execute("UPDATE mistakes SET %s WHERE id = ?" % ", ".join("%s = ?" % c for c in fields),
                     list(fields.values()) + [mistake["id"]])
    emit({"rule": args.rule, "changed": sorted(fields)})
    return 0


def log_mistake(conn, mistake, date, lesson_id, text):
    """Counts one more error on the rule and adds a dated example; the caller owns the transaction."""
    validate("date", date, "date")
    validate("text", text, "text")
    if lesson_id is not None and not conn.execute("SELECT 1 FROM lessons WHERE id = ?", (lesson_id,)).fetchone():
        raise Invalid("lesson: %r does not exist" % lesson_id)
    later = mistake["status"] == "later"
    if later:
        # a slip in grammar not taught yet is kept as an example; the rule waits for its unit
        conn.execute("UPDATE mistakes SET count = count + 1, last = ? WHERE id = ?", (date, mistake["id"]))
    else:
        conn.execute("UPDATE mistakes SET count = count + 1, last = ?, status = 'active', streak = 0, "
                     "streak_lesson = NULL WHERE id = ?", (date, mistake["id"]))
    conn.execute("INSERT INTO mistake_examples (mistake_id, date, lesson_id, text) VALUES (?, ?, ?, ?)",
                 (mistake["id"], date, lesson_id, text))
    return {"rule": mistake["rule"], "count": mistake["count"] + 1, "status": "later" if later else "active",
            "streak": mistake["streak"] if later else 0}


def mistake_log_args(p):
    p.add_argument("language")
    p.add_argument("--rule", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--lesson")
    p.add_argument("--text", required=True)


def mistake_log_run(conn, args):
    mistake = find_mistake(conn, args.language, args.rule)
    with conn:
        report = log_mistake(conn, mistake, args.date, args.lesson, args.text)
    emit(report)
    return 0


def mistake_check_args(p):
    p.add_argument("language")
    p.add_argument("--rule", required=True)
    p.add_argument("--result", required=True, choices=["right", "wrong"])
    p.add_argument("--date", required=True)
    p.add_argument("--lesson")
    p.add_argument("--text")


def mistake_check_run(conn, args):
    mistake = find_mistake(conn, args.language, args.rule)
    with conn:
        if args.result == "wrong":
            report = log_mistake(conn, mistake, args.date, args.lesson, args.text)
        else:
            validate("date", args.date, "date")
            counted = args.lesson is None or args.lesson != mistake["streak_lesson"]
            streak = mistake["streak"] + 1 if counted else mistake["streak"]
            status = mistake["status"]
            if status in ("active", "fixed?"):
                if streak >= 6:
                    status = "fixed"
                elif streak >= 3:
                    status = "fixed?"
            conn.execute("UPDATE mistakes SET streak = ?, status = ?, streak_lesson = ? WHERE id = ?",
                         (streak, status, args.lesson, mistake["id"]))
            report = {"rule": args.rule, "count": mistake["count"], "status": status, "streak": streak,
                      "counted": counted}
    emit(report)
    return 0


def course_set_args(p):
    p.add_argument("language")
    p.add_argument("--unit", required=True)
    p.add_argument("--status", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--score")
    p.add_argument("--note")


def course_set_run(conn, args):
    need_language(conn, args.language)
    validate("status", args.status, "course_status")
    validate("date", args.date, "date")
    line = " ".join(part for part in (args.date + ":", args.status, args.score, args.note) if part)
    old = conn.execute("SELECT note FROM course_units WHERE language = ? AND unit = ?",
                       (args.language, args.unit)).fetchone()
    with conn:
        if old:
            note = old["note"] + "\n" + line if old["note"] else line
            conn.execute("UPDATE course_units SET status = ?, date = ?, score = ?, note = ? "
                         "WHERE language = ? AND unit = ?", (args.status, args.date, args.score, note,
                                                             args.language, args.unit))
        else:
            conn.execute("INSERT INTO course_units (language, unit, status, date, score, note) VALUES (?, ?, ?, ?, ?, ?)",
                         (args.language, args.unit, args.status, args.date, args.score, line))
    emit({"unit": args.unit, "status": args.status, "date": args.date})
    return 0


def level_set_args(p):
    p.add_argument("language")
    p.add_argument("--level", required=True)
    p.add_argument("--date", required=True)
    p.add_argument("--why", required=True)


def level_set_run(conn, args):
    need_language(conn, args.language)
    validate("level", args.level, "text")
    validate("date", args.date, "date")
    with conn:
        conn.execute("UPDATE languages SET level = ? WHERE code = ?", (args.level, args.language))
        conn.execute("INSERT INTO level_history (language, date, level, why) VALUES (?, ?, ?, ?)",
                     (args.language, args.date, args.level, args.why))
    emit({"level": args.level, "date": args.date})
    return 0


def topic_plan_args(p):
    p.add_argument("language")
    p.add_argument("--file")


def topic_plan_run(conn, args):
    need_language(conn, args.language)
    items = read_input(args.file)
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise Invalid("input: expected a list of objects")
    added, updated, kept = [], [], []
    with conn:
        for item in items:
            row = {c: validate(c, item.get(c), COLUMN_KINDS["topics"][c]) for c in ("position", "title", "grammar", "status")}
            old = conn.execute("SELECT id, status FROM topics WHERE language = ? AND position = ? LIMIT 1",
                               (args.language, row["position"])).fetchone()
            if not old:
                row["language"] = args.language
                conn.execute("INSERT INTO topics (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))),
                             list(row.values()))
                added.append(row["position"])
            elif old["status"] == "done":
                kept.append(row["position"])
            else:
                conn.execute("UPDATE topics SET title = ?, grammar = ?, status = ? WHERE id = ?",
                             (row["title"], row["grammar"], row["status"], old["id"]))
                updated.append(row["position"])
    emit({"added": added, "updated": updated, "kept": kept})
    return 0


def note_add_args(p):
    p.add_argument("language")
    p.add_argument("--kind", required=True)
    p.add_argument("--text", required=True)
    p.add_argument("--date")


def note_add_run(conn, args):
    need_language(conn, args.language)
    row = {"language": args.language, "kind": args.kind, "text": args.text,
           "created": args.date or today(args).isoformat()}
    for column, value in row.items():
        validate(column, value, COLUMN_KINDS["notes"][column])
    with conn:
        cursor = conn.execute("INSERT INTO notes (%s) VALUES (%s)" % (", ".join(row), ", ".join("?" * len(row))),
                              list(row.values()))
    emit({"id": cursor.lastrowid, "kind": args.kind})
    return 0


def note_close_args(p):
    p.add_argument("language")
    p.add_argument("--id", required=True, type=int)
    p.add_argument("--date", required=True)


def note_close_run(conn, args):
    validate("date", args.date, "date")
    with conn:
        changed = conn.execute("UPDATE notes SET closed = ? WHERE rowid = ? AND language = ? AND closed IS NULL",
                               (args.date, args.id, args.language)).rowcount
    if not changed:
        raise Invalid("id: no open note %r in %s" % (args.id, args.language))
    emit({"id": args.id, "closed": args.date})
    return 0


# Page statuses that map to a section status; "saved" belongs to the finish document only.
PAGE_STATUS = {"done": "done", "checked": "done", "skipped": "skipped", "awaiting_transcript": "open",
               "in-progress": "open"}
DOC_KINDS = ["lesson", "exam", "roleplay", "flashcards", "finish"]


def sync_args(p):
    p.add_argument("language")
    p.add_argument("--dump", required=True)


def sync_run(conn, args):
    need_language(conn, args.language)
    docs = {"words": [], "sub": []}
    for collection, found in docs.items():
        folder = os.path.join(args.dump, collection)
        names = sorted(n for n in os.listdir(folder) if n.endswith(".json")) if os.path.isdir(folder) else []
        for name in names:
            try:
                with open(os.path.join(folder, name), encoding="utf-8") as f:
                    doc = json.load(f)
            except (OSError, ValueError) as e:
                raise Invalid("dump: %s/%s: %s" % (collection, name, e))
            if not isinstance(doc, dict):
                raise Invalid("dump: %s/%s is not a JSON object" % (collection, name))
            found.append((name[:-len(".json")], doc))
    # oldest first: cards-end grades again the words cards-new graded earlier that day
    docs["sub"].sort(key=lambda item: (str(item[1].get("updated") or item[1].get("submitted_at") or ""), item[0]))
    today_ = today(args)
    report = {"applied": [], "skipped": [], "changed_after_tutor": [], "unknown": [],
              "needs_tutor": {"awaiting_transcript": [], "audio": [], "needs_lookup": [], "word_not_found": [],
                              "mistake_results": [], "teach_words": [], "course_hint": []},
              "mark_synced": []}
    needs = report["needs_tutor"]
    finished = []
    with conn:
        for doc_id, doc in docs["words"]:
            try:
                word = doc.get("word")
                if not isinstance(word, str) or not normalize(word):
                    report["unknown"].append(doc_id)
                elif doc.get("language") != args.language:
                    report["skipped"].append({"id": doc_id, "reason": "other language"})
                elif doc.get("synced") in (True, "True", "true"):
                    report["skipped"].append({"id": doc_id, "reason": "already synced"})
                elif doc.get("needs_lookup") or not str(doc.get("translation") or "").strip():
                    needs["needs_lookup"].append({"doc_id": doc_id, "word": word, "context": doc.get("context")})
                else:
                    translation = validate("translation", doc["translation"], "text")
                    fields = {"word": word.strip(), "translation": translation.strip(), "notes": doc.get("context")}
                    for column in ("gender", "pos", "example", "example_translation"):
                        fields[column] = doc.get(column)
                    for column, value in fields.items():
                        validate(column, value, COLUMN_KINDS["words"][column])
                    norm = normalize(word)
                    if conn.execute("SELECT 1 FROM words WHERE language = ? AND norm = ?", (args.language, norm)).fetchone():
                        report["skipped"].append({"id": doc_id, "reason": "already known"})
                    else:
                        fields.update(language=args.language, norm=norm, added=today_.isoformat(), box=1, status="queued")
                        conn.execute("INSERT INTO words (%s) VALUES (%s)" % (", ".join(fields), ", ".join("?" * len(fields))),
                                     list(fields.values()))
                        report["applied"].append(doc_id)
                    report["mark_synced"].append({"collection": "words", "doc_id": doc_id})
            except Invalid as e:
                raise Invalid("words/%s: %s" % (doc_id, e))
        for doc_id, doc in docs["sub"]:
            try:
                # checked before the shape: old-shape docs and docs of remapped lessons were applied long ago
                if doc.get("synced") in (True, "True", "true"):
                    report["skipped"].append({"id": doc_id, "reason": "already synced"})
                    continue
                kind, lesson_id, key = doc.get("kind"), doc.get("lesson_id"), doc.get("section")
                status = "saved" if kind == "finish" else PAGE_STATUS.get(doc.get("status"))
                if kind not in DOC_KINDS or not isinstance(lesson_id, str) or not isinstance(key, str) or not status:
                    report["unknown"].append(doc_id)
                    continue
                lesson = conn.execute("SELECT * FROM lessons WHERE id = ? AND language = ?",
                                      (lesson_id, args.language)).fetchone()
                if not lesson:
                    report["skipped"].append({"id": doc_id, "reason": "unknown lesson"})
                    continue
                marker = doc.get("updated") or doc.get("submitted_at")
                mark = {"collection": "sub", "doc_id": doc_id}
                if kind == "finish":
                    # an empty recap (the page's Claude call failed) still means the finish doc was applied
                    if lesson["recap"] is not None:
                        report["skipped"].append({"id": doc_id, "reason": "already finished"})
                        report["mark_synced"].append(mark)
                        continue
                    recap = validate("recap", doc.get("recap"), "text")
                    finish = {field: doc[field] for field in ("digest", "new_words") if field in doc}
                    finish_json = json.dumps(finish, ensure_ascii=False) if finish else None
                    if lesson["finished"]:
                        # the date the tutor gave lesson-finish stays
                        conn.execute("UPDATE lessons SET recap = ?, status = 'done', finish_json = ? WHERE id = ?",
                                     (recap, finish_json, lesson_id))
                    else:
                        finished_on = validate("finished_at", str(doc.get("finished_at"))[:10], "date")
                        conn.execute("UPDATE lessons SET recap = ?, finished = ?, status = 'done', finish_json = ? "
                                     "WHERE id = ?", (recap, finished_on, finish_json, lesson_id))
                    finished.append(lesson)
                    report["applied"].append(doc_id)
                    report["mark_synced"].append(mark)
                    continue
                section = conn.execute("SELECT * FROM sections WHERE lesson_id = ? AND key = ?", (lesson_id, key)).fetchone()
                if section and section["doc_updated"] and (marker or "") <= section["doc_updated"]:
                    report["skipped"].append({"id": doc_id, "reason": "already applied"})
                    report["mark_synced"].append(mark)
                    continue
                if section and (section["checked_by"] == "tutor" or section["tutor_note"]):
                    report["changed_after_tutor"].append(doc_id)
                    continue
                audio = doc.get("audio")
                audio = audio.get("url") if isinstance(audio, dict) else audio
                checked_by = doc.get("checked_by") if doc.get("checked_by") in ENUMS["checked_by"] else "page"
                save_section(conn, args.language, lesson_id, dict(doc, status=status, updated=marker), checked_by)
                report["applied"].append(doc_id)
                report["mark_synced"].append(mark)
                if status == "open" and audio:
                    needs["awaiting_transcript"].append({"lesson": lesson_id, "section": key, "audio": audio})
                elif audio:
                    needs["audio"].append({"lesson": lesson_id, "section": key, "audio": audio})
                if status == "skipped":
                    text = "%s: шаг %s пропущен" % (lesson_id, doc.get("label"))
                    if not conn.execute("SELECT 1 FROM notes WHERE language = ? AND text = ? LIMIT 1",
                                        (args.language, text)).fetchone():
                        conn.execute("INSERT INTO notes (language, kind, text, created) VALUES (?, 'open_item', ?, ?)",
                                     (args.language, text, today_.isoformat()))
                if status == "done" and key == "vocab":
                    needs["teach_words"].append({"lesson": lesson_id, "section": "vocab"})
                # the «Работа над ошибками» test: items aimed at a rule carry their verdicts, like construction cards
                mistakes = doc.get("mistake_results")
                if kind != "flashcards" and status == "done" and isinstance(mistakes, dict):
                    needs["mistake_results"].extend({"lesson": lesson_id, "rule": rule, "result": result}
                                                    for rule, result in mistakes.items())
                if kind == "flashcards" and status == "done":
                    if not conn.execute("SELECT graded FROM sections WHERE lesson_id = ? AND key = ?",
                                        (lesson_id, key)).fetchone()["graded"]:
                        results = doc.get("word_results")
                        results = [{"word": w, "result": r} for w, r in results.items()] if isinstance(results, dict) else []
                        graded = grade_words(conn, args.language, results, today_)
                        conn.execute("UPDATE sections SET graded = 1 WHERE lesson_id = ? AND key = ?", (lesson_id, key))
                        needs["word_not_found"].extend(graded["not_found"])
                        mistakes = doc.get("mistake_results")
                        if isinstance(mistakes, dict):
                            needs["mistake_results"].extend({"lesson": lesson_id, "rule": rule, "result": result}
                                                            for rule, result in mistakes.items())
            except Invalid as e:
                raise Invalid("sub/%s: %s" % (doc_id, e))
        for lesson in finished:
            grammar = conn.execute("SELECT score, \"max\" FROM sections WHERE lesson_id = ? AND key = 'grammar'",
                                   (lesson["id"],)).fetchone()
            if grammar and grammar["score"] is not None and grammar["max"]:
                unit_hint = None
                lesson_doc = parse_lesson_json(lesson["lesson_json"])
                if lesson_doc:
                    unit_hint = next((s.get("title") for s in lesson_doc.get("sections") or []
                                      if isinstance(s, dict) and s.get("key") == "grammar"), None)
                needs["course_hint"].append({"lesson": lesson["id"], "unit_hint": unit_hint,
                                             "percent": round(100 * grammar["score"] / grammar["max"])})
    emit(report)
    return 0


try:
    import lesson_check
except ImportError:
    lesson_check = None


def parse_lesson_json(text):
    """Returns the lesson document stored in lessons.lesson_json, or None when absent or unreadable."""
    try:
        doc = json.loads(text) if text else None
    except ValueError:
        return None
    return doc if isinstance(doc, dict) else None


def current_lesson(conn, language):
    """Returns the latest in-progress lesson with its first unfinished step, or None."""
    lesson = conn.execute("SELECT id, title, lesson_json FROM lessons WHERE language = ? AND status = 'in_progress' "
                          "ORDER BY started DESC, rowid DESC LIMIT 1", (language,)).fetchone()
    if not lesson:
        return None
    current = {"lesson_id": lesson["id"], "title": lesson["title"], "step": None, "steps": None, "step_label": None,
               "part": None, "parts": None, "part_title": None}
    doc = parse_lesson_json(lesson["lesson_json"])
    steps = [s for s in doc.get("sections") or [] if isinstance(s, dict)] if doc else []
    if not steps:
        return current
    finished = {r["key"] for r in conn.execute("SELECT key FROM sections WHERE lesson_id = ? "
                                               "AND status IN ('done', 'skipped') LIMIT 200", (lesson["id"],))}
    index = next((i for i, s in enumerate(steps) if s.get("key") not in finished), len(steps) - 1)
    current.update(step=index + 1, steps=len(steps), step_label=steps[index].get("label"))
    parts = doc.get("parts")
    if isinstance(parts, list) and parts:
        part = steps[index].get("part")
        title = parts[part - 1].get("title") if isinstance(part, int) and 0 < part <= len(parts) \
            and isinstance(parts[part - 1], dict) else None
        current.update(part=part, parts=len(parts), part_title=title)
    return current


def brief_args(p):
    p.add_argument("language")


def brief_run(conn, args):
    need_language(conn, args.language)
    language = args.language
    problems = find_problems(conn, language)
    if problems:
        print("БАЗА ПОВРЕЖДЕНА: %d problems, run `tutor.py check %s`" % (len(problems), language))
        for p in problems[:10]:
            print("  %s #%s %s = %r" % (p["table"], p["rowid"], p["field"], p["value"]))
    row = conn.execute("SELECT * FROM languages WHERE code = ?", (language,)).fetchone()
    print("language: %s (%s) · level %s · explain in %s%s" % (
        language, row["label"], row["level"], row["explain_lang"], " · name %s" % row["name"] if row["name"] else ""))
    if row["workbook_url"]:
        print("workbook: %s" % row["workbook_url"])
    if row["paused_at"]:
        print("paused at: %s" % row["paused_at"])

    current = current_lesson(conn, language)
    print("\n## current lesson")
    if not current:
        print("none")
    elif current["step"] is None:
        print("%s · %s" % (current["lesson_id"], current["title"]))
    else:
        sitting = ""
        if current["parts"]:
            sitting = "sitting %s/%d «%s» · " % (current["part"], current["parts"], current["part_title"])
        print("%s · %s · %sstep %d/%d: %s" % (current["lesson_id"], current["title"], sitting, current["step"],
                                              current["steps"], current["step_label"]))

    last_text = conn.execute(
        "SELECT l.id, COALESCE(l.finished, l.started) AS day FROM lessons l JOIN sections s ON s.lesson_id = l.id "
        "AND s.key = 'writing' AND s.status = 'done' WHERE l.language = ? "
        "ORDER BY day DESC, l.rowid DESC LIMIT 1", (language,)).fetchone()
    if last_text:
        lessons_ago = conn.execute("SELECT COUNT(*) FROM lessons WHERE language = ? AND kind = 'lesson' "
                                   "AND status = 'done' AND COALESCE(finished, started) > ?",
                                   (language, last_text["day"])).fetchone()[0]
        print("short text: last in %s (%s), %d %s ago" % (last_text["id"], last_text["day"], lessons_ago,
                                                          "lesson" if lessons_ago == 1 else "lessons"))
    else:
        print("short text: never yet")
    if not last_text or lessons_ago >= 2:
        print("→ include a short text in the next lesson")

    print("\n## roadmap")
    for t in conn.execute("SELECT position, title, grammar, status FROM topics WHERE language = ? "
                          "ORDER BY position LIMIT 500", (language,)):
        print("%d. %s — %s [%s]" % (t["position"], t["title"], t["grammar"] or "", t["status"]))

    print("\n## open notes")
    for n in conn.execute("SELECT rowid, kind, text, created FROM notes WHERE language = ? AND closed IS NULL "
                          "ORDER BY rowid LIMIT 50", (language,)):
        print("#%d %s %s: %s" % (n["rowid"], n["created"], n["kind"], n["text"]))

    print("\n## top mistakes")
    mistakes = conn.execute("SELECT id, rule, count, status, streak FROM mistakes WHERE language = ? "
                            "AND status IN ('active', 'fixed?') ORDER BY count DESC LIMIT 8", (language,)).fetchall()
    for m in mistakes:
        print("%s ×%d [%s] streak %d" % (m["rule"], m["count"], m["status"], m["streak"]))
        examples = conn.execute("SELECT date, text FROM mistake_examples WHERE mistake_id = ? "
                                "ORDER BY date DESC, rowid DESC LIMIT 2", (m["id"],))
        for e in examples:
            print("  %s %s" % (e["date"], e["text"]))

    print("\n## course units")
    for u in conn.execute("SELECT unit, status, note FROM course_units WHERE language = ? AND status != '-' "
                          "ORDER BY rowid LIMIT 200", (language,)):
        print("%s [%s] %s" % (u["unit"], u["status"], u["note"].splitlines()[-1] if u["note"] else ""))

    print("\n## words")
    counts = dict(conn.execute("SELECT status, COUNT(*) FROM words WHERE language = ? GROUP BY status",
                               (language,)).fetchall())
    due = conn.execute("SELECT COUNT(*) FROM words WHERE language = ? AND status = 'learning' AND next_review <= ?",
                       (language, today(args).isoformat())).fetchone()[0]
    print("%d learning · %d queued · %d due today" % (counts.get("learning", 0), counts.get("queued", 0), due))

    print("\n## last lessons")
    for lesson in conn.execute("SELECT id, title, finished, lesson_json FROM lessons WHERE language = ? "
                               "ORDER BY COALESCE(finished, started) DESC, rowid DESC LIMIT 3", (language,)):
        print("%s · %s · %s" % (lesson["id"], lesson["title"], lesson["finished"] or "in progress"))
        doc = parse_lesson_json(lesson["lesson_json"])
        if doc and lesson_check:
            for key, scene in lesson_check.scenes(doc).items():
                print("  %s: %s%s" % (key, scene["title"], " [%s]" % ", ".join(scene["cities"]) if scene["cities"] else ""))
    return 0


def dash_args(p):
    p.add_argument("language")
    p.add_argument("--out", required=True)


def dash_run(conn, args):
    need_language(conn, args.language)
    language = args.language
    day = today(args).isoformat()
    row = conn.execute("SELECT * FROM languages WHERE code = ?", (language,)).fetchone()

    lessons_done = conn.execute("SELECT COUNT(*) FROM lessons WHERE language = ? AND kind = 'lesson' "
                                "AND status = 'done'", (language,)).fetchone()[0]
    points = conn.execute('SELECT SUM(s.score), SUM(s."max") FROM lessons l JOIN sections s ON s.lesson_id = l.id '
                          'WHERE l.language = ? AND l.status = \'done\' AND s.status = \'done\' '
                          'AND s."max" > 0 AND s.score IS NOT NULL', (language,)).fetchone()
    word_counts = conn.execute("SELECT COUNT(*), SUM(status = 'learning' AND box = 5), "
                               "SUM(status = 'learning' AND next_review <= ?) FROM words WHERE language = ?",
                               (day, language)).fetchone()
    stats = {
        "lessons_done": lessons_done,
        "avg_percent": round(100 * points[0] / points[1]) if points[1] else None,
        "words_learned": word_counts[1] or 0,
        "due_today": word_counts[2] or 0,
        "words_total": word_counts[0],
    }

    mistakes = [{"rule": m["rule"], "count": m["count"]} for m in conn.execute(
        "SELECT rule, count FROM mistakes WHERE language = ? AND status = 'active' ORDER BY count DESC LIMIT 4",
        (language,))]

    sessions = []
    lessons = conn.execute("SELECT * FROM lessons WHERE language = ? ORDER BY COALESCE(finished, started) DESC, "
                           "rowid DESC LIMIT 100", (language,)).fetchall()
    for lesson in lessons:
        sections = [{"key": s["key"], "label": s["label"], "status": s["status"], "score": s["score"], "max": s["max"]}
                    for s in conn.execute('SELECT key, label, status, score, "max" FROM sections WHERE lesson_id = ? '
                                          'ORDER BY rowid LIMIT 200', (lesson["id"],))]
        doc = parse_lesson_json(lesson["lesson_json"])
        if doc:
            order = {s.get("key"): i for i, s in enumerate(doc.get("sections") or []) if isinstance(s, dict)}
            sections.sort(key=lambda s: order.get(s["key"], len(order)))
        scored = [s for s in sections if s["max"] and s["max"] > 0]
        if any(s["status"] == "skipped" for s in sections):
            status = "has_skipped"
        else:
            status = lesson["status"]
        sessions.append({
            "id": lesson["id"], "date": lesson["finished"] or lesson["started"], "title": lesson["title"],
            "kind": lesson["kind"], "status": status,
            "score": sum(s["score"] or 0 for s in scored) if scored else None,
            "max": sum(s["max"] for s in scored) if scored else None,
            "exam_score": lesson["exam_score"], "exam_max": lesson["exam_max"],
            "passed": None if lesson["passed"] is None else bool(lesson["passed"]),
            "sections": sections,
        })

    words = [{"word": w["word"], "translation": w["translation"], "status": w["state"], "next_review": w["next_review"]}
             for w in conn.execute(
                 "SELECT word, translation, next_review, CASE WHEN status = 'queued' THEN 'new' "
                 "WHEN box < 5 THEN 'progress' ELSE 'learned' END AS state FROM words WHERE language = ? "
                 "ORDER BY CASE WHEN status = 'queued' THEN 0 WHEN box < 5 THEN 1 ELSE 2 END, word LIMIT 3000",
                 (language,))]

    roadmap = [{"position": t["position"], "title": t["title"], "grammar": t["grammar"], "status": t["status"]}
               for t in conn.execute("SELECT position, title, grammar, status FROM topics WHERE language = ? "
                                     "ORDER BY position LIMIT 500", (language,))]

    doc = {
        "language": language, "label": row["label"], "name": row["name"], "level": row["level"],
        "explain_lang": row["explain_lang"], "target_lang": row["target_lang"], "current": current_lesson(conn, language), "stats": stats,
        "mistakes": mistakes, "sessions": sessions, "words": words, "roadmap": roadmap, "updated": day,
    }
    try:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False, indent=1)
    except OSError as e:
        raise Invalid("out: %s" % e)
    emit({"out": args.out, "sessions": len(sessions), "words": len(words)})
    return 0


COMMANDS["init"] = (init_args, init_run)
COMMANDS["languages"] = (lambda p: None, languages_run)
COMMANDS["language-set"] = (language_set_args, language_set_run)
COMMANDS["word-add"] = (word_add_args, word_add_run)
COMMANDS["word-edit"] = (word_edit_args, word_edit_run)
COMMANDS["word-queue"] = (word_queue_args, word_queue_run)
COMMANDS["word-teach"] = (word_teach_args, word_teach_run)
COMMANDS["word-due"] = (word_due_args, word_due_run)
COMMANDS["word-grade"] = (word_grade_args, word_grade_run)
COMMANDS["word-stats"] = (word_stats_args, word_stats_run)
COMMANDS["word-deck"] = (word_deck_args, word_deck_run)
COMMANDS["word-known"] = (word_known_args, word_known_run)
COMMANDS["check"] = (check_args, check_run)
COMMANDS["lesson-start"] = (lesson_start_args, lesson_start_run)
COMMANDS["lesson-save"] = (lesson_save_args, lesson_save_run)
COMMANDS["lesson-export"] = (lesson_export_args, lesson_export_run)
COMMANDS["lesson-show"] = (lesson_show_args, lesson_show_run)
COMMANDS["lesson-finish"] = (lesson_finish_args, lesson_finish_run)
COMMANDS["lesson-reset"] = (lesson_reset_args, lesson_reset_run)
COMMANDS["section-save"] = (section_save_args, section_save_run)
COMMANDS["section-fix"] = (section_fix_args, section_fix_run)
COMMANDS["mistake-add"] = (mistake_add_args, mistake_add_run)
COMMANDS["mistake-log"] = (mistake_log_args, mistake_log_run)
COMMANDS["mistake-check"] = (mistake_check_args, mistake_check_run)
COMMANDS["mistake-list"] = (mistake_list_args, mistake_list_run)
COMMANDS["mistake-set"] = (mistake_set_args, mistake_set_run)
COMMANDS["course-set"] = (course_set_args, course_set_run)
COMMANDS["level-set"] = (level_set_args, level_set_run)
COMMANDS["topic-plan"] = (topic_plan_args, topic_plan_run)
COMMANDS["note-add"] = (note_add_args, note_add_run)
COMMANDS["note-close"] = (note_close_args, note_close_run)
COMMANDS["sync"] = (sync_args, sync_run)
COMMANDS["brief"] = (brief_args, brief_run)
COMMANDS["dash"] = (dash_args, dash_run)


def main(argv):
    parser = argparse.ArgumentParser(prog="tutor.py")
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--today", help="override today's date, YYYY-MM-DD")
    sub = parser.add_subparsers(dest="command", required=True)
    for name, (add_args, _) in COMMANDS.items():
        add_args(sub.add_parser(name))
    args = parser.parse_args(argv)
    try:
        if args.today:
            validate("--today", args.today, "date")
        conn = connect(args.db)
        try:
            return COMMANDS[args.command][1](conn, args)
        finally:
            conn.close()
    except (Invalid, sqlite3.IntegrityError) as e:
        # a failed write rolls back with its transaction, so nothing is stored
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
