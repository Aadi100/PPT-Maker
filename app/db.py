"""The slide maker's own SQLite storage (decks, jobs, uploads, guests). Accounts live in the shared
Radixyn accounts database (app/shared). One file, fine for one server; WAL mode lets reads run while a deck is being written."""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS guests (id TEXT PRIMARY KEY, created_at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS guest_usage (
  guest_id TEXT NOT NULL, month TEXT NOT NULL, decks INTEGER NOT NULL DEFAULT 0,
  ai_calls INTEGER NOT NULL DEFAULT 0, ai_cost REAL NOT NULL DEFAULT 0, PRIMARY KEY (guest_id, month)
);
CREATE TABLE IF NOT EXISTS ip_usage (
  ip_hash TEXT NOT NULL, day TEXT NOT NULL, decks INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (ip_hash, day)
);
CREATE TABLE IF NOT EXISTS brand (user_key TEXT PRIMARY KEY, json TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS sources (
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, filename TEXT, chars INTEGER, pages INTEGER, created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS decks (
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, title TEXT, status TEXT NOT NULL, slides INTEGER DEFAULT 0,
  language TEXT, theme TEXT, created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, user_id TEXT NOT NULL, deck_id TEXT, kind TEXT NOT NULL, status TEXT NOT NULL,
  progress REAL NOT NULL DEFAULT 0, message TEXT, error TEXT, created_at REAL NOT NULL, finished_at REAL
);
CREATE TABLE IF NOT EXISTS shares (
  token TEXT PRIMARY KEY, deck_id TEXT NOT NULL, user_id TEXT NOT NULL, allow_download INTEGER NOT NULL DEFAULT 0,
  views INTEGER NOT NULL DEFAULT 0, revoked INTEGER NOT NULL DEFAULT 0, created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS shares_deck ON shares(deck_id);
CREATE INDEX IF NOT EXISTS decks_user ON decks(user_id, updated_at);
"""


class DB:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA busy_timeout=5000")
            self.conn.executescript(SCHEMA)

    def x(self, sql: str, args: tuple = ()) -> sqlite3.Cursor:
        with self.lock:
            return self.conn.execute(sql, args)

    def one(self, sql: str, args: tuple = ()) -> dict[str, Any] | None:
        with self.lock:
            r = self.conn.execute(sql, args).fetchone()
        return dict(r) if r else None

    def all(self, sql: str, args: tuple = ()) -> list[dict[str, Any]]:
        with self.lock:
            return [dict(r) for r in self.conn.execute(sql, args).fetchall()]


def now() -> float:
    return time.time()


def month_key(t: float | None = None) -> str:
    return time.strftime("%Y-%m", time.gmtime(t or time.time()))


def day_key(t: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t or time.time()))
