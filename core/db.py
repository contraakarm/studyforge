"""Storage layer: SQLite locally, PostgreSQL online (no ORM)."""
from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from . import config
from .levels import norm

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    icon TEXT DEFAULT '📘',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS topics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL REFERENCES courses(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    source_file TEXT,
    summary TEXT DEFAULT '',
    markdown TEXT DEFAULT '',
    origin TEXT DEFAULT 'upload',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    owner_id INTEGER,
    size_bytes INTEGER DEFAULT 0,
    pool_key TEXT,
    level TEXT,
    share INTEGER DEFAULT 1
);
CREATE TABLE IF NOT EXISTS slides (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    page_no INTEGER NOT NULL,
    title TEXT,
    clean_text TEXT
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    slide_id INTEGER REFERENCES slides(id) ON DELETE SET NULL,
    kind TEXT NOT NULL CHECK (kind IN ('heading','definition','law','equation','example','note')),
    title TEXT,
    body TEXT,
    latex TEXT
);
CREATE TABLE IF NOT EXISTS flashcards (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    front TEXT NOT NULL,
    back_latex TEXT DEFAULT '',
    back_text TEXT DEFAULT '',
    origin TEXT DEFAULT 'parsed',
    box INTEGER DEFAULT 1,
    reviews INTEGER DEFAULT 0,
    last_reviewed TEXT
);
CREATE TABLE IF NOT EXISTS problems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    title TEXT,
    question TEXT NOT NULL,
    given_json TEXT DEFAULT '[]',
    answer TEXT DEFAULT '',
    angle_mode TEXT DEFAULT 'Deg',
    steps_json TEXT DEFAULT '[]',
    origin TEXT DEFAULT 'sample'
);
CREATE TABLE IF NOT EXISTS exams (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    title TEXT,
    minutes INTEGER,
    problem_ids TEXT,
    finished_at TEXT,
    score REAL,
    total INTEGER,
    detail_json TEXT,
    user_id INTEGER
);
CREATE TABLE IF NOT EXISTS card_progress (
    user_id INTEGER NOT NULL,
    card_id INTEGER NOT NULL REFERENCES flashcards(id) ON DELETE CASCADE,
    box INTEGER DEFAULT 1,
    reviews INTEGER DEFAULT 0,
    last_reviewed TEXT,
    PRIMARY KEY (user_id, card_id)
);
CREATE TABLE IF NOT EXISTS images (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    topic_id INTEGER NOT NULL REFERENCES topics(id) ON DELETE CASCADE,
    slide_id INTEGER REFERENCES slides(id) ON DELETE SET NULL,
    filename TEXT,
    mime TEXT DEFAULT 'image/jpeg',
    width INTEGER,
    height INTEGER,
    data BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_images_topic ON images(topic_id);
CREATE INDEX IF NOT EXISTS ix_topics_course ON topics(course_id);
CREATE INDEX IF NOT EXISTS ix_items_topic ON items(topic_id);
CREATE INDEX IF NOT EXISTS ix_cards_topic ON flashcards(topic_id);
CREATE INDEX IF NOT EXISTS ix_problems_topic ON problems(topic_id);
"""

_lock = threading.RLock()

# tables whose INSERTs report the new row id
_ID_TABLES = {"courses", "topics", "slides", "items", "flashcards", "problems", "exams", "users", "images",
              "lessons", "study_sessions"}
_INSERT_RE = re.compile(r"^\s*INSERT\s+INTO\s+(\w+)", re.I)


def pg_ddl(script: str) -> str:
    """Translate the SQLite schema to PostgreSQL."""
    out = []
    for line in script.splitlines():
        if line.strip().upper().startswith("PRAGMA"):
            continue
        line = line.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        line = line.replace(" COLLATE NOCASE", "")
        line = re.sub(r"\bREAL\b", "DOUBLE PRECISION", line)
        line = re.sub(r"\bBLOB\b", "BYTEA", line)
        line = line.replace("DEFAULT CURRENT_TIMESTAMP",
                            "DEFAULT (to_char(now() AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS'))")
        out.append(line)
    return "\n".join(out)


def pg_sql(sql: str) -> str:
    """Translate one SQLite-flavoured query (``?`` params, case-insensitive LIKE) to PostgreSQL."""
    sql = sql.replace("%", "%%").replace("?", "%s")
    sql = re.sub(r"\bLIKE\b", "ILIKE", sql)
    return sql


class _PgCursor:
    def __init__(self, cur, lastrowid):
        self._cur, self.lastrowid, self.rowcount = cur, lastrowid, cur.rowcount

    def fetchall(self):
        return self._cur.fetchall()

    def fetchone(self):
        return self._cur.fetchone()


class _PgConn:
    """Tiny sqlite3-like facade over a psycopg connection (execute/lastrowid/executescript)."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql: str, args: tuple | list = ()):
        m = _INSERT_RE.match(sql)
        want_id = bool(m and m.group(1).lower() in _ID_TABLES and "RETURNING" not in sql.upper())
        q = pg_sql(sql) + (" RETURNING id" if want_id else "")
        cur = self._conn.execute(q, tuple(args))
        rid = cur.fetchone()["id"] if want_id else None
        return _PgCursor(cur, rid)

    def executescript(self, script: str) -> None:
        self._conn.execute(pg_ddl(script))


class Database:
    """SQLite locally; PostgreSQL when a ``DATABASE_URL`` (or ``url``) is given."""

    def __init__(self, path: Path | str | None = None, url: str | None = None):
        url = url if url is not None else (config.database_url() if path is None else "")
        self.pg = url.startswith(("postgres://", "postgresql://"))
        if self.pg:
            from psycopg.rows import dict_row
            from psycopg_pool import ConnectionPool
            self.path = "postgres"
            self._pool = ConnectionPool(
                url, min_size=1, max_size=int(os.environ.get("DB_POOL", "4")), open=True,
                kwargs={"row_factory": dict_row, "prepare_threshold": None},
                check=ConnectionPool.check_connection, timeout=30)
            self.script(SCHEMA)
        else:
            self.path = str(path or config.db_path())
            self._conn = sqlite3.connect(self.path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
            self._conn.execute("PRAGMA foreign_keys = ON")
            self._conn.executescript(SCHEMA)
            self._conn.commit()
        self._migrate()

    def _migrate(self) -> None:
        if self.pg:
            self.script("ALTER TABLE exams ADD COLUMN IF NOT EXISTS user_id INTEGER;\n"
                        "ALTER TABLE topics ADD COLUMN IF NOT EXISTS owner_id INTEGER;\n"
                        "ALTER TABLE topics ADD COLUMN IF NOT EXISTS size_bytes INTEGER DEFAULT 0;\n"
                        "ALTER TABLE topics ADD COLUMN IF NOT EXISTS pool_key TEXT;\n"
                        "ALTER TABLE topics ADD COLUMN IF NOT EXISTS level TEXT;\n"
                        "ALTER TABLE topics ADD COLUMN IF NOT EXISTS share INTEGER DEFAULT 1;\n"
                        "ALTER TABLE problems ADD COLUMN IF NOT EXISTS level TEXT;\n"
                        "CREATE INDEX IF NOT EXISTS ix_topics_pool ON topics(pool_key);\n"
                        "CREATE INDEX IF NOT EXISTS ix_topics_owner ON topics(owner_id);")
            self._levels()
            return
        for table, col, typ in (("exams", "user_id", "INTEGER"), ("topics", "owner_id", "INTEGER"),
                                ("topics", "size_bytes", "INTEGER DEFAULT 0"), ("topics", "pool_key", "TEXT"),
                                ("topics", "level", "TEXT"), ("topics", "share", "INTEGER DEFAULT 1"),
                                ("problems", "level", "TEXT")):
            cols = {r["name"] for r in self.q(f"PRAGMA table_info({table})")}
            if col not in cols:
                with self.tx() as c:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {typ}")
        with self.tx() as c:
            c.execute("CREATE INDEX IF NOT EXISTS ix_topics_owner ON topics(owner_id)")
            c.execute("CREATE INDEX IF NOT EXISTS ix_topics_pool ON topics(pool_key)")
        self._levels()

    def _levels(self) -> None:
        """kolay / orta / zor (old names) → beginner / intermediate / advanced."""
        from .levels import OLD
        with self.tx() as c:
            for old, new in OLD.items():
                c.execute("UPDATE topics SET level=? WHERE level=?", (new, old))
            # questions read from photos before levels existed: the photo topic's level
            c.execute("UPDATE problems SET level=(SELECT t.level FROM topics t WHERE t.id=problems.topic_id) "
                      "WHERE level IS NULL AND origin='ai-photo'")

    def script(self, sql: str) -> None:
        """Run a multi-statement DDL script (SQLite syntax, translated for Postgres)."""
        with self.tx() as c:
            c.executescript(sql)

    @contextmanager
    def tx(self) -> Iterator[Any]:
        if self.pg:
            with self._pool.connection() as conn:  # commits on success, rolls back on error
                yield _PgConn(conn)
            return
        with _lock:
            try:
                yield self._conn
                self._conn.commit()
            except Exception:
                self._conn.rollback()
                raise

    def q(self, sql: str, args: tuple | list = ()) -> list[dict[str, Any]]:
        if self.pg:
            with self._pool.connection() as conn:
                return [dict(r) for r in conn.execute(pg_sql(sql), tuple(args)).fetchall()]
        with _lock:
            return [dict(r) for r in self._conn.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple | list = ()) -> dict[str, Any] | None:
        rows = self.q(sql, args)
        return rows[0] if rows else None

    # ---------- helpers ----------
    def get_or_create_course(self, name: str, icon: str = "📘") -> int:
        name = name.strip() or "Uncategorized"
        row = self.one("SELECT id FROM courses WHERE name = ?", (name,))
        if row:
            return row["id"]
        with self.tx() as c:
            return c.execute("INSERT INTO courses(name, icon) VALUES (?,?)", (name, icon)).lastrowid

    def create_topic(self, course_id: int, title: str, source_file: str = "", summary: str = "",
                     markdown: str = "", origin: str = "upload", owner_id: int | None = None) -> int:
        with self.tx() as c:
            return c.execute(
                "INSERT INTO topics(course_id,title,source_file,summary,markdown,origin,owner_id) VALUES (?,?,?,?,?,?,?)",
                (course_id, title, source_file, summary, markdown, origin, owner_id)).lastrowid

    def add_slide(self, topic_id: int, page_no: int, title: str, clean_text: str) -> int:
        with self.tx() as c:
            return c.execute("INSERT INTO slides(topic_id,page_no,title,clean_text) VALUES (?,?,?,?)",
                             (topic_id, page_no, title, clean_text)).lastrowid

    def add_item(self, topic_id: int, kind: str, title: str, body: str = "", latex: str = "",
                 slide_id: int | None = None) -> int:
        with self.tx() as c:
            return c.execute("INSERT INTO items(topic_id,slide_id,kind,title,body,latex) VALUES (?,?,?,?,?,?)",
                             (topic_id, slide_id, kind, title, body, latex)).lastrowid

    def add_flashcard(self, topic_id: int, front: str, back_latex: str = "", back_text: str = "",
                      origin: str = "parsed") -> int:
        with self.tx() as c:
            return c.execute(
                "INSERT INTO flashcards(topic_id,front,back_latex,back_text,origin) VALUES (?,?,?,?,?)",
                (topic_id, front, back_latex, back_text, origin)).lastrowid

    def add_problem(self, topic_id: int, p: dict[str, Any], origin: str = "sample") -> int:
        with self.tx() as c:
            return c.execute(
                "INSERT INTO problems(topic_id,title,question,given_json,answer,angle_mode,steps_json,origin,level)"
                " VALUES (?,?,?,?,?,?,?,?,?)",
                (topic_id, p.get("title", ""), p["question"], json.dumps(p.get("given", []), ensure_ascii=False),
                 p.get("answer", ""), p.get("angle_mode", "Deg"),
                 json.dumps(p.get("steps", []), ensure_ascii=False), origin, norm(p.get("level")))).lastrowid

    def close(self) -> None:
        if self.pg:
            self._pool.close()
        else:
            self._conn.close()
