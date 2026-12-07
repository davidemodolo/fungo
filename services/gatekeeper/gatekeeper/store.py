"""SQLite storage: pending_actions, audit_log, mode overrides."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS pending_actions(
  id TEXT PRIMARY KEY, created_at REAL, connector TEXT, tool TEXT, args_json TEXT,
  summary TEXT, status TEXT, decided_at REAL, result_json TEXT, session_ref TEXT);
CREATE TABLE IF NOT EXISTS audit_log(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, endpoint TEXT, connector TEXT, tool TEXT,
  class TEXT, decision TEXT, args_redacted_json TEXT, result_status TEXT, duration_ms INTEGER);
CREATE TABLE IF NOT EXISTS mode_overrides(connector TEXT PRIMARY KEY, mode TEXT);
CREATE INDEX IF NOT EXISTS audit_ts ON audit_log(ts);
"""


class Store:
    def __init__(self, path: str):
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)
        self._lock = threading.Lock()

    @contextmanager
    def _cur(self):
        with self._lock:
            yield self._conn

    # pending actions -------------------------------------------------------
    def create_pending(self, connector, tool, args, summary, session_ref="") -> str:
        aid = uuid.uuid4().hex[:12]
        with self._cur() as c:
            c.execute(
                "INSERT INTO pending_actions VALUES(?,?,?,?,?,?,?,?,?,?)",
                (aid, time.time(), connector, tool, json.dumps(args), summary, "pending",
                 None, None, session_ref),
            )
        return aid

    def get_action(self, aid: str) -> dict[str, Any] | None:
        with self._cur() as c:
            row = c.execute("SELECT * FROM pending_actions WHERE id=?", (aid,)).fetchone()
        return self._action(row) if row else None

    def list_actions(self, status: str | None = None, limit: int = 100) -> list[dict[str, Any]]:
        q, p = "SELECT * FROM pending_actions", []
        if status:
            q += " WHERE status=?"
            p.append(status)
        q += " ORDER BY created_at DESC LIMIT ?"
        p.append(limit)
        with self._cur() as c:
            return [self._action(r) for r in c.execute(q, p).fetchall()]

    def transition(self, aid: str, from_status: str, to_status: str, result=None) -> bool:
        """Atomic compare and set, so an action can be decided only once."""
        with self._cur() as c:
            cur = c.execute(
                "UPDATE pending_actions SET status=?, decided_at=?, result_json=COALESCE(?, result_json)"
                " WHERE id=? AND status=?",
                (to_status, time.time(), json.dumps(result) if result is not None else None,
                 aid, from_status),
            )
            return cur.rowcount == 1

    def set_result(self, aid: str, status: str, result: Any) -> None:
        with self._cur() as c:
            c.execute(
                "UPDATE pending_actions SET status=?, result_json=? WHERE id=?",
                (status, json.dumps(result), aid),
            )

    def expire(self, older_than_s: float) -> int:
        with self._cur() as c:
            cur = c.execute(
                "UPDATE pending_actions SET status='expired', decided_at=? "
                "WHERE status='pending' AND created_at<?",
                (time.time(), time.time() - older_than_s),
            )
            return cur.rowcount

    @staticmethod
    def _action(row) -> dict[str, Any]:
        d = dict(row)
        d["args"] = json.loads(d.pop("args_json") or "{}")
        d["result"] = json.loads(d.pop("result_json")) if d.get("result_json") else None
        return d

    # audit -----------------------------------------------------------------
    def audit(self, endpoint, connector, tool, cls, decision, args_redacted, result_status="",
              duration_ms=0) -> None:
        with self._cur() as c:
            c.execute(
                "INSERT INTO audit_log(ts,endpoint,connector,tool,class,decision,"
                "args_redacted_json,result_status,duration_ms) VALUES(?,?,?,?,?,?,?,?,?)",
                (time.time(), endpoint, connector, tool, cls, decision,
                 json.dumps(args_redacted), result_status, duration_ms),
            )

    def list_audit(self, limit: int = 200) -> list[dict[str, Any]]:
        with self._cur() as c:
            rows = c.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["args_redacted"] = json.loads(d.pop("args_redacted_json") or "{}")
            out.append(d)
        return out

    def writes_in_last_hour(self, only: str | None = None, exclude: tuple[str, ...] = ()) -> int:
        """Writes allowed or queued in the last hour, of one connector or of all but some."""
        sql = ("SELECT COUNT(*) FROM audit_log WHERE class='write' "
               "AND decision IN ('allowed','pending') AND ts>?")
        args: list = [time.time() - 3600]
        if only is not None:
            sql += " AND connector=?"
            args.append(only)
        if exclude:
            sql += f" AND connector NOT IN ({','.join('?' * len(exclude))})"
            args.extend(exclude)
        with self._cur() as c:
            return c.execute(sql, args).fetchone()[0]

    # mode overrides --------------------------------------------------------
    def get_modes(self) -> dict[str, str]:
        with self._cur() as c:
            return {r["connector"]: r["mode"] for r in c.execute("SELECT * FROM mode_overrides")}

    def set_mode(self, connector: str, mode: str) -> None:
        with self._cur() as c:
            c.execute("INSERT OR REPLACE INTO mode_overrides VALUES(?,?)", (connector, mode))
