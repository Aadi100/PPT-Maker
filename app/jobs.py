"""Background jobs with progress, in a small thread pool (CPU server: keep it at 2)."""
from __future__ import annotations

import concurrent.futures as cf
import traceback
import uuid
from typing import Callable

from .db import DB, now


class Jobs:
    def __init__(self, db: DB, workers: int = 2):
        self.db = db
        self.pool = cf.ThreadPoolExecutor(max_workers=max(1, workers), thread_name_prefix="rs-job")
        # anything left running by a restart is failed, so the page doesn't spin forever
        db.update("jobs", {"status": {"$in": ["queued", "running"]}},
                  set={"status": "failed", "error": "Server restarted, please try again."}, many=True)

    def submit(self, user_id: str, kind: str, fn: Callable, deck_id: str | None = None) -> str:
        jid = uuid.uuid4().hex[:16]
        self.db.insert("jobs", {"id": jid, "user_id": user_id, "deck_id": deck_id, "kind": kind, "status": "queued",
                                "progress": 0, "message": None, "error": None, "created_at": now(), "finished_at": None})

        def progress(msg: str, frac: float) -> None:
            self.db.update("jobs", {"id": jid}, set={"progress": round(min(1, frac), 3), "message": msg})

        def run():
            self.db.update("jobs", {"id": jid}, set={"status": "running"})
            try:
                fn(progress)
                self.db.update("jobs", {"id": jid}, set={"status": "done", "progress": 1, "message": "Done",
                                                         "finished_at": now()})
            except Exception as e:  # report a plain message; keep the trace in the server log
                traceback.print_exc()
                msg = str(e) if e.__class__.__name__ in ("LLMError", "SourceError", "ExportError") else \
                    "Something went wrong while making the deck. Please try again."
                self.db.update("jobs", {"id": jid}, set={"status": "failed", "error": msg, "finished_at": now()})

        self.pool.submit(run)
        return jid

    def get(self, jid: str) -> dict | None:
        return self.db.one("jobs", {"id": jid})
