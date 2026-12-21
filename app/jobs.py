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
        db.x("UPDATE jobs SET status='failed', error='Server restarted, please try again.' "
             "WHERE status IN ('queued','running')")

    def submit(self, user_id: str, kind: str, fn: Callable, deck_id: str | None = None) -> str:
        jid = uuid.uuid4().hex[:16]
        self.db.x("INSERT INTO jobs (id, user_id, deck_id, kind, status, created_at) VALUES (?,?,?,?,?,?)",
                  (jid, user_id, deck_id, kind, "queued", now()))

        def progress(msg: str, frac: float) -> None:
            self.db.x("UPDATE jobs SET progress=?, message=? WHERE id=?", (round(min(1, frac), 3), msg, jid))

        def run():
            self.db.x("UPDATE jobs SET status='running' WHERE id=?", (jid,))
            try:
                fn(progress)
                self.db.x("UPDATE jobs SET status='done', progress=1, message='Done', finished_at=? WHERE id=?",
                          (now(), jid))
            except Exception as e:  # report a plain message; keep the trace in the server log
                traceback.print_exc()
                msg = str(e) if e.__class__.__name__ in ("LLMError", "SourceError", "ExportError") else \
                    "Something went wrong while making the deck. Please try again."
                self.db.x("UPDATE jobs SET status='failed', error=?, finished_at=? WHERE id=?", (msg, now(), jid))

        self.pool.submit(run)
        return jid

    def get(self, jid: str) -> dict | None:
        return self.db.one("SELECT * FROM jobs WHERE id=?", (jid,))
