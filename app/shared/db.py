"""Shared Radixyn MongoDB helper (pymongo). Used by the accounts database and by each tool's own database.

One MONGODB_URI works for a local server (mongodb://localhost:27017) and for MongoDB Atlas
(mongodb+srv://...). A "mongomock://" URI gives an in-memory fake, used by the tests only."""
from __future__ import annotations

import json
import threading
import time
from typing import Any

from pymongo import ASCENDING, MongoClient, ReturnDocument

DEFAULT_URI = "mongodb://localhost:27017"
_NO_ID = {"_id": 0}
_fake_clients: dict[str, Any] = {}
_lock = threading.Lock()


def make_client(uri: str):
    if uri.startswith("mongomock://"):
        import mongomock  # test-only dependency
        with _lock:   # one fake server per URI, so two "tools" given the same URI see the same data
            if uri not in _fake_clients:
                _fake_clients[uri] = mongomock.MongoClient()
            return _fake_clients[uri]
    return MongoClient(uri or DEFAULT_URI, serverSelectionTimeoutMS=8000, tz_aware=False)


class DB:
    """Thin wrapper over one Mongo database. Documents come back as plain dicts without Mongo's _id."""

    def __init__(self, uri: str, name: str, indexes: dict[str, list[tuple]] | None = None):
        self.client = make_client(uri)
        self.d = self.client[name]
        # indexes: {collection: [(fields, unique), ...]}, fields = "a" or ["a", "b"]; safe to run on every start
        for coll, specs in (indexes or {}).items():
            for fields, unique in specs:
                keys = [(f, ASCENDING) for f in ([fields] if isinstance(fields, str) else fields)]
                self.d[coll].create_index(keys, unique=unique)

    def c(self, coll: str):
        return self.d[coll]

    def one(self, coll: str, flt: dict, sort: list | None = None) -> dict | None:
        return self.d[coll].find_one(flt, _NO_ID, sort=sort)

    def all(self, coll: str, flt: dict | None = None, sort: list | None = None, limit: int = 0,
            fields: list[str] | None = None) -> list[dict]:
        proj = {**_NO_ID, **{f: 1 for f in fields}} if fields else _NO_ID
        cur = self.d[coll].find(flt or {}, proj)
        if sort:
            cur = cur.sort(sort)
        if limit:
            cur = cur.limit(limit)
        return list(cur)

    def insert(self, coll: str, doc: dict) -> None:
        self.d[coll].insert_one(dict(doc))

    def update(self, coll: str, flt: dict, set: dict | None = None, inc: dict | None = None,
               upsert: bool = False, many: bool = False) -> int:
        ops: dict = {}
        if set:
            ops["$set"] = set
        if inc:
            ops["$inc"] = inc
        fn = self.d[coll].update_many if many else self.d[coll].update_one
        return fn(flt, ops, upsert=upsert).modified_count

    def delete(self, coll: str, flt: dict) -> int:
        return self.d[coll].delete_many(flt).deleted_count

    def count(self, coll: str, flt: dict | None = None) -> int:
        return self.d[coll].count_documents(flt or {})

    def next_id(self, seq: str) -> int:
        """Auto-increment integer ids (users, api keys) so ids stay compatible with tokens and other tools."""
        r = self.d["counters"].find_one_and_update({"_id": seq}, {"$inc": {"n": 1}}, upsert=True,
                                                   return_document=ReturnDocument.AFTER)
        return int(r["n"])


def now() -> float:
    return time.time()


def dumps(x: Any) -> str:
    return json.dumps(x, ensure_ascii=False)


ACCOUNTS_INDEXES = {
    "users": [("id", True), ("email", True), ("email_canon", False)],
    "api_keys": [("id", True), ("key_hash", True), ("user_id", False)],
    "usage": [(["user_id", "tool", "period", "metric"], True)],
    "billing_events": [(["source", "event_id"], True), ("email", False)],
}
