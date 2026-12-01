"""SQLite veri katmanı: sohbet, işlem geçmişi, hatırlatıcı, otomasyon, çalışma ortamı, geri alma."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Optional

from .paths import data_dir

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations(id INTEGER PRIMARY KEY, title TEXT, created REAL);
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, conv_id INTEGER, ts REAL, role TEXT, content TEXT);
CREATE INDEX IF NOT EXISTS idx_msg_conv ON messages(conv_id);
CREATE TABLE IF NOT EXISTS history(id INTEGER PRIMARY KEY, ts REAL, action TEXT, params TEXT,
    source TEXT, ok INTEGER, message TEXT);
CREATE TABLE IF NOT EXISTS reminders(id INTEGER PRIMARY KEY, due REAL, text TEXT, repeat TEXT DEFAULT '',
    done INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS automations(id INTEGER PRIMARY KEY, name TEXT UNIQUE, steps TEXT,
    schedule TEXT DEFAULT '', enabled INTEGER DEFAULT 1, last_run REAL DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS workspaces(id INTEGER PRIMARY KEY, name TEXT UNIQUE, items TEXT);
CREATE TABLE IF NOT EXISTS undo_log(id INTEGER PRIMARY KEY, ts REAL, op TEXT, data TEXT);
"""


class Database:
    def __init__(self, path: Path | str | None = None):
        self.path = str(path) if path else str(data_dir() / "nexus.db")
        self._lock = threading.RLock()
        self._c = sqlite3.connect(self.path, check_same_thread=False)
        self._c.row_factory = sqlite3.Row
        with self._lock:
            self._c.execute("PRAGMA journal_mode=WAL")
            self._c.executescript(SCHEMA)
            self._c.commit()

    def _x(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self._lock:
            cur = self._c.execute(sql, args)
            self._c.commit()
            return cur

    def _q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self._lock:
            return [dict(r) for r in self._c.execute(sql, args).fetchall()]

    def close(self) -> None:
        with self._lock:
            self._c.close()

    # --- sohbet ---
    def new_conversation(self, title: str = "Yeni sohbet") -> int:
        return self._x("INSERT INTO conversations(title, created) VALUES(?,?)", (title, time.time())).lastrowid

    def rename_conversation(self, conv_id: int, title: str) -> None:
        self._x("UPDATE conversations SET title=? WHERE id=?", (title[:80], conv_id))

    def list_conversations(self, limit: int = 100) -> list[dict]:
        return self._q("SELECT * FROM conversations ORDER BY id DESC LIMIT ?", (limit,))

    def delete_conversation(self, conv_id: int) -> None:
        self._x("DELETE FROM messages WHERE conv_id=?", (conv_id,))
        self._x("DELETE FROM conversations WHERE id=?", (conv_id,))

    def add_message(self, conv_id: int, role: str, content: str) -> int:
        return self._x("INSERT INTO messages(conv_id, ts, role, content) VALUES(?,?,?,?)",
                       (conv_id, time.time(), role, content)).lastrowid

    def messages(self, conv_id: int, limit: Optional[int] = None) -> list[dict]:
        if limit:
            rows = self._q("SELECT * FROM messages WHERE conv_id=? ORDER BY id DESC LIMIT ?", (conv_id, limit))
            return rows[::-1]
        return self._q("SELECT * FROM messages WHERE conv_id=? ORDER BY id", (conv_id,))

    def search_messages(self, text: str, limit: int = 100) -> list[dict]:
        like = f"%{text}%"
        return self._q("""SELECT m.*, c.title FROM messages m JOIN conversations c ON c.id=m.conv_id
                          WHERE m.content LIKE ? ORDER BY m.id DESC LIMIT ?""", (like, limit))

    # --- işlem geçmişi ---
    def add_history(self, action: str, params: dict, source: str, ok: bool, message: str) -> None:
        self._x("INSERT INTO history(ts, action, params, source, ok, message) VALUES(?,?,?,?,?,?)",
                (time.time(), action, json.dumps(params, ensure_ascii=False, default=str)[:2000],
                 source, int(ok), message[:1000]))

    def list_history(self, limit: int = 200, query: str = "") -> list[dict]:
        if query:
            like = f"%{query}%"
            return self._q("""SELECT * FROM history WHERE action LIKE ? OR params LIKE ? OR message LIKE ?
                              ORDER BY id DESC LIMIT ?""", (like, like, like, limit))
        return self._q("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))

    def prune_history(self, keep: int = 5000) -> None:
        self._x("DELETE FROM history WHERE id <= (SELECT MAX(id) FROM history) - ?", (keep,))

    def clear_history(self) -> None:
        self._x("DELETE FROM history")

    # --- hatırlatıcılar ---
    def add_reminder(self, due: float, text: str, repeat: str = "") -> int:
        return self._x("INSERT INTO reminders(due, text, repeat, created) VALUES(?,?,?,?)",
                       (due, text, repeat, time.time())).lastrowid

    def list_reminders(self, include_done: bool = False) -> list[dict]:
        sql = "SELECT * FROM reminders" + ("" if include_done else " WHERE done=0") + " ORDER BY due"
        return self._q(sql)

    def due_reminders(self, now: float) -> list[dict]:
        return self._q("SELECT * FROM reminders WHERE done=0 AND due<=? ORDER BY due", (now,))

    def update_reminder(self, rid: int, **fields: Any) -> None:
        keys = [k for k in fields if k in ("due", "text", "repeat", "done")]
        if keys:
            self._x(f"UPDATE reminders SET {', '.join(k + '=?' for k in keys)} WHERE id=?",
                    tuple(fields[k] for k in keys) + (rid,))

    def delete_reminder(self, rid: int) -> bool:
        return self._x("DELETE FROM reminders WHERE id=?", (rid,)).rowcount > 0

    # --- otomasyonlar ---
    def save_automation(self, name: str, steps: list[dict], schedule: str = "", enabled: bool = True) -> int:
        with self._lock:
            row = self._q("SELECT id FROM automations WHERE name=?", (name,))
            data = json.dumps(steps, ensure_ascii=False)
            if row:
                self._x("UPDATE automations SET steps=?, schedule=?, enabled=? WHERE id=?",
                        (data, schedule, int(enabled), row[0]["id"]))
                return row[0]["id"]
            return self._x("INSERT INTO automations(name, steps, schedule, enabled, created) VALUES(?,?,?,?,?)",
                           (name, data, schedule, int(enabled), time.time())).lastrowid

    def list_automations(self) -> list[dict]:
        rows = self._q("SELECT * FROM automations ORDER BY name")
        for r in rows:
            r["steps"] = json.loads(r["steps"])
        return rows

    def get_automation(self, name: str) -> Optional[dict]:
        for r in self.list_automations():
            if r["name"].lower() == name.lower():
                return r
        return None

    def delete_automation(self, name: str) -> bool:
        return self._x("DELETE FROM automations WHERE name=?", (name,)).rowcount > 0

    def mark_automation_run(self, name: str) -> None:
        self._x("UPDATE automations SET last_run=? WHERE name=?", (time.time(), name))

    def set_automation_enabled(self, name: str, enabled: bool) -> None:
        self._x("UPDATE automations SET enabled=? WHERE name=?", (int(enabled), name))

    # --- çalışma ortamları ---
    def save_workspace(self, name: str, items: list[dict]) -> None:
        data = json.dumps(items, ensure_ascii=False)
        with self._lock:
            if self._q("SELECT id FROM workspaces WHERE name=?", (name,)):
                self._x("UPDATE workspaces SET items=? WHERE name=?", (data, name))
            else:
                self._x("INSERT INTO workspaces(name, items) VALUES(?,?)", (name, data))

    def list_workspaces(self) -> list[dict]:
        rows = self._q("SELECT * FROM workspaces ORDER BY name")
        for r in rows:
            r["items"] = json.loads(r["items"])
        return rows

    def get_workspace(self, name: str) -> Optional[dict]:
        for r in self.list_workspaces():
            if r["name"].lower() == name.lower():
                return r
        return None

    def delete_workspace(self, name: str) -> bool:
        return self._x("DELETE FROM workspaces WHERE name=?", (name,)).rowcount > 0

    # --- geri alma günlüğü ---
    def push_undo(self, op: str, data: Any) -> int:
        return self._x("INSERT INTO undo_log(ts, op, data) VALUES(?,?,?)",
                       (time.time(), op, json.dumps(data, ensure_ascii=False))).lastrowid

    def pop_undo(self, op: str) -> Optional[dict]:
        with self._lock:
            rows = self._q("SELECT * FROM undo_log WHERE op=? ORDER BY id DESC LIMIT 1", (op,))
            if not rows:
                return None
            self._x("DELETE FROM undo_log WHERE id=?", (rows[0]["id"],))
            return {"id": rows[0]["id"], "ts": rows[0]["ts"], "data": json.loads(rows[0]["data"])}
