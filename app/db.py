"""The slide maker's own MongoDB storage (decks, jobs, uploads, guests). Accounts live in the shared
Radixyn accounts database (app/shared). Same pymongo wrapper as the shared one; documents are keyed by a
string "id" field (and "token" for share links), so ids stay the same as they were."""
from __future__ import annotations

import time

from .shared.db import DB as _Base

INDEXES = {
    "guests": [("id", True)],
    "guest_usage": [(["guest_id", "month"], True)],
    "ip_usage": [(["ip_hash", "day"], True)],
    "brand": [("user_key", True)],
    "sources": [("id", True), ("user_id", False)],
    "decks": [("id", True), (["user_id", "updated_at"], False)],
    "jobs": [("id", True), ("status", False)],
    "shares": [("token", True), ("deck_id", False)],
}


class DB(_Base):
    def __init__(self, uri: str, name: str):
        super().__init__(uri, name, INDEXES)


def now() -> float:
    return time.time()


def month_key(t: float | None = None) -> str:
    return time.strftime("%Y-%m", time.gmtime(t or time.time()))


def day_key(t: float | None = None) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(t or time.time()))
