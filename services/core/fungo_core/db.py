"""SQLite (WAL). Plain sqlite3 behind a tiny helper: the schema is small and stable."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Iterable
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, kind TEXT, external_id TEXT,
  occurred_at TEXT, ingested_at REAL, title TEXT, payload_json TEXT, untrusted INTEGER,
  processed_at REAL, UNIQUE(source, external_id));
CREATE TABLE IF NOT EXISTS cards(
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL, title TEXT, body TEXT, why TEXT,
  priority INTEGER, source_event_ids_json TEXT, suggested_prompts_json TEXT,
  status TEXT DEFAULT 'new', feedback TEXT, notified_at REAL, extra_json TEXT);
CREATE TABLE IF NOT EXISTS feedback_notes(
  id INTEGER PRIMARY KEY AUTOINCREMENT, created_at REAL, card_id INTEGER, note TEXT);
CREATE TABLE IF NOT EXISTS job_runs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, job TEXT, started_at REAL, finished_at REAL,
  status TEXT, error TEXT);
CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value_json TEXT);
CREATE TABLE IF NOT EXISTS memory_chunks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT, chunk TEXT, embedding BLOB, updated_at REAL);
CREATE TABLE IF NOT EXISTS conversations(
  id TEXT PRIMARY KEY, title TEXT, created_at REAL, updated_at REAL, channel TEXT);
CREATE TABLE IF NOT EXISTS messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, conversation_id TEXT, role TEXT, content TEXT,
  meta_json TEXT, created_at REAL);
CREATE TABLE IF NOT EXISTS llm_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, logical TEXT, target TEXT, ok INTEGER,
  ms INTEGER, purpose TEXT);
CREATE TABLE IF NOT EXISTS sessions(token_hash TEXT PRIMARY KEY, created_at REAL, expires_at REAL);
CREATE TABLE IF NOT EXISTS notification_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, kind TEXT, card_id INTEGER);
"""


class DB:
    def __init__(self, path: str):
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")
        self.conn.executescript(SCHEMA)
        self._add_column("cards", "extra_json", "TEXT")
        self.lock = threading.RLock()

    def _add_column(self, table: str, column: str, kind: str) -> None:
        """Additive migration for databases created by an older version."""
        cols = {r[1] for r in self.conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")

    def q(self, sql: str, params: Iterable[Any] = ()) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, tuple(params)).fetchall()]

    def one(self, sql: str, params: Iterable[Any] = ()) -> dict[str, Any] | None:
        rows = self.q(sql, params)
        return rows[0] if rows else None

    def x(self, sql: str, params: Iterable[Any] = ()) -> int:
        with self.lock:
            cur = self.conn.execute(sql, tuple(params))
            return cur.lastrowid if cur.lastrowid else cur.rowcount

    # settings ---------------------------------------------------------------
    def get_setting(self, key: str, default: Any = None) -> Any:
        r = self.one("SELECT value_json FROM settings WHERE key=?", (key,))
        return json.loads(r["value_json"]) if r else default

    def set_setting(self, key: str, value: Any) -> None:
        self.x("INSERT OR REPLACE INTO settings VALUES(?,?)", (key, json.dumps(value)))

    # jobs -------------------------------------------------------------------
    def job_start(self, job: str) -> int:
        return self.x("INSERT INTO job_runs(job,started_at,status) VALUES(?,?,?)",
                      (job, time.time(), "running"))

    def job_end(self, run_id: int, status: str, error: str = "") -> None:
        self.x("UPDATE job_runs SET finished_at=?, status=?, error=? WHERE id=?",
               (time.time(), status, error[:500], run_id))
