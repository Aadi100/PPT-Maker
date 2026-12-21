"""Deck files on disk: data/decks/<id>/deck.json plus its images, exports and previews."""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

from .models import Deck


HISTORY_MAX = 30
VERSION_ID = re.compile(r"^\d{10,16}-[a-z_]{1,20}$")


class DeckStore:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def dir(self, deck_id: str) -> Path:
        if not deck_id.isalnum():
            raise ValueError("bad deck id")
        return self.root / deck_id

    def save(self, deck: Deck) -> None:
        d = self.dir(deck.id)
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / "deck.json.tmp"
        tmp.write_text(deck.model_dump_json(indent=1), encoding="utf-8")
        tmp.replace(d / "deck.json")
        for stale in ("deck.pptx", "deck.pdf"):
            (d / stale).unlink(missing_ok=True)
        shutil.rmtree(d / "preview", ignore_errors=True)
        for old in d.glob("preview-*"):
            shutil.rmtree(old, ignore_errors=True)

    def load(self, deck_id: str) -> Deck:
        return Deck(**json.loads((self.dir(deck_id) / "deck.json").read_text(encoding="utf-8")))

    def exists(self, deck_id: str) -> bool:
        try:
            return (self.dir(deck_id) / "deck.json").exists()
        except ValueError:
            return False

    def delete(self, deck_id: str) -> None:
        shutil.rmtree(self.dir(deck_id), ignore_errors=True)

    # ----- version history: copies of deck.json in <deck>/history/<ms>-<reason>.json -----
    def checkpoint(self, deck_id: str, reason: str, min_gap: float = 0) -> bool:
        """Keeps a copy of the deck as it is now. With min_gap, skips if the last copy is younger than that."""
        d = self.dir(deck_id)
        cur = d / "deck.json"
        if not cur.exists():
            return False
        hist = d / "history"
        hist.mkdir(exist_ok=True)
        snaps = sorted(hist.glob("*.json"))
        data = cur.read_bytes()
        if snaps:
            newest = snaps[-1]
            if min_gap and time.time() - int(newest.name.split("-")[0]) / 1000 < min_gap:
                return False
            if newest.read_bytes() == data:
                return False
        ms = max(int(time.time() * 1000), int(snaps[-1].name.split("-")[0]) + 1 if snaps else 0)
        (hist / f"{ms}-{re.sub(r'[^a-z_]', '', reason)[:20] or 'edit'}.json").write_bytes(data)
        for old in sorted(hist.glob("*.json"))[:-HISTORY_MAX]:
            old.unlink(missing_ok=True)
        return True

    def versions(self, deck_id: str) -> list[dict]:
        out = []
        for p in sorted((self.dir(deck_id) / "history").glob("*.json"), reverse=True):
            try:
                deck = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            ms, reason = p.stem.split("-", 1)
            slides = deck.get("slides") or []
            out.append({"id": p.stem, "at": int(ms) / 1000, "reason": reason, "title": deck.get("title", ""),
                        "slides": len(slides), "titles": [str(s.get("title", ""))[:80] for s in slides[:6]]})
        return out

    def load_version(self, deck_id: str, version_id: str) -> Deck:
        if not VERSION_ID.match(version_id or ""):
            raise ValueError("bad version id")
        p = self.dir(deck_id) / "history" / f"{version_id}.json"
        if not p.exists():
            raise FileNotFoundError(version_id)
        return Deck(**json.loads(p.read_text(encoding="utf-8")))
