"""The slide maker's side of the shared Radixyn account.

Sign-in, API keys, plans, paid usage and billing events live in the shared accounts database
(app/shared/accounts.py, the same code as the summarizer), so one account works in every Radixyn tool.
This file adds what only the slide maker has: guests who try it before signing up, and the per-deck limits.

A user dict here always has "id": the key the slide maker's own tables use ("u<number>" for accounts,
"g_..." for guests).
"""
from __future__ import annotations

from pathlib import Path

import hashlib
import json
import uuid

from .config import Plan, Settings, plan_from_limits
from .db import DB, day_key, month_key, now
from .shared.accounts import Accounts as SharedAccounts
from .shared.accounts import AuthError as SharedAuthError
from .shared.plans import PLANS, TOOL, limits

COOKIE = "rdx_token"          # shared with the other Radixyn tools
GUEST_COOKIE = "rs_guest"     # slide maker only
GUEST_DECKS_PER_IP_PER_DAY = 3


class AuthError(Exception):
    def __init__(self, msg: str, status: int = 401):
        super().__init__(msg)
        self.status = status


class LimitError(Exception):
    def __init__(self, msg: str, status: int = 402):
        super().__init__(msg)
        self.status = status


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


class Accounts:
    def __init__(self, db: DB, settings: Settings):
        self.db = db
        self.s = settings
        Path(settings.accounts_db_path).parent.mkdir(parents=True, exist_ok=True)   # e.g. a fresh Windows PC
        self.shared = SharedAccounts(settings.accounts_db_path, settings.secret_key, settings.admin_emails)

    # ----- turning shared users into slide-maker users -----
    def _wrap(self, u: dict) -> dict:
        key = f"u{u['id']}"
        brand = self.db.one("SELECT json FROM brand WHERE user_key=?", (key,))
        return {"id": key, "uid": u["id"], "email": u["email"], "is_guest": False, "plan": u["effective_plan"],
                "plan_until": u.get("plan_until"), "plan_source": u.get("plan_source"),
                "is_admin": u.get("is_admin", False), "brand_json": brand["json"] if brand else None}

    def from_token(self, token: str) -> dict | None:
        try:
            return self._wrap(self.shared.read_token(token))
        except SharedAuthError:
            return None

    def from_api_key(self, raw: str) -> dict:
        try:
            return self._wrap(self.shared.user_for_key(raw))
        except SharedAuthError as e:
            raise AuthError(str(e))

    def make_token(self, user: dict) -> str:
        return self.shared.make_token(user["uid"])

    # ----- guests (slide maker only) -----
    def guest(self, gid: str | None) -> dict | None:
        if not gid or not gid.startswith("g_"):
            return None
        row = self.db.one("SELECT id FROM guests WHERE id=?", (gid,))
        if not row:
            return None
        return {"id": gid, "uid": None, "email": None, "is_guest": True, "plan": "free", "plan_until": None,
                "plan_source": None, "is_admin": False, "brand_json": None}

    def create_guest(self) -> dict:
        gid = "g_" + uuid.uuid4().hex[:16]
        self.db.x("INSERT INTO guests (id, created_at) VALUES (?,?)", (gid, now()))
        return self.guest(gid)

    def _adopt_guest(self, guest_id: str | None, user: dict) -> None:
        """Decks made before signing up move to the account, and so does this month's count."""
        g = self.guest(guest_id)
        if not g:
            return
        for table in ("decks", "sources", "jobs"):
            self.db.x(f"UPDATE {table} SET user_id=? WHERE user_id=?", (user["id"], g["id"]))
        row = self.db.one("SELECT * FROM guest_usage WHERE guest_id=? AND month=?", (g["id"], month_key()))
        if row:
            for metric in ("decks", "ai_calls", "ai_cost"):
                if row[metric]:
                    self.shared.charge(user["uid"], TOOL, metric, row[metric])
        self.db.x("DELETE FROM guest_usage WHERE guest_id=?", (g["id"],))
        self.db.x("DELETE FROM guests WHERE id=?", (g["id"],))

    # ----- sign up and log in -----
    def signup(self, email: str, password: str, guest_id: str | None = None) -> dict:
        try:
            u = self._wrap(self.shared.signup(email, password))
        except SharedAuthError as e:
            status = 409 if "already exists" in str(e) else 400
            raise AuthError(str(e), status)
        self._adopt_guest(guest_id, u)
        return u

    def login(self, email: str, password: str, guest_id: str | None = None) -> dict:
        try:
            u = self._wrap(self.shared.login(email, password))
        except SharedAuthError as e:
            raise AuthError(str(e))
        self._adopt_guest(guest_id, u)
        return u

    def by_email(self, email: str) -> dict | None:
        row = self.shared.db.one("SELECT id FROM users WHERE email=?", (email.strip().lower(),))
        return self._wrap(self.shared.user(row["id"])) if row else None

    def set_plan(self, user: dict, plan: str, until: float | None, source: str) -> None:
        if plan not in PLANS:
            raise ValueError(f"unknown plan {plan}")
        self.shared.set_plan(user["uid"], plan, until, source)

    def plan_of(self, user: dict) -> Plan:
        name = user.get("plan") if user.get("plan") in PLANS else "free"
        return plan_from_limits(name, limits(name))

    # ----- API keys -----
    def create_key(self, user: dict, name: str = "") -> str:
        return self.shared.create_key(user["uid"], name)

    def list_keys(self, user: dict) -> list[dict]:
        return self.shared.list_keys(user["uid"])

    def revoke_key(self, user: dict, key_id: int) -> None:
        self.shared.revoke_key(user["uid"], key_id)

    # ----- usage and limits -----
    def usage(self, user: dict) -> dict:
        if user["is_guest"]:
            row = self.db.one("SELECT * FROM guest_usage WHERE guest_id=? AND month=?", (user["id"], month_key()))
            return {k: (row or {}).get(k, 0) for k in ("decks", "ai_calls", "ai_cost")}
        u = self.shared.usage(user["uid"], TOOL)
        return {"decks": int(u.get("decks", 0)), "ai_calls": int(u.get("ai_calls", 0)), "ai_cost": u.get("ai_cost", 0.0)}

    def check_deck_allowed(self, user: dict, slides: int, ip: str) -> Plan:
        plan = self.plan_of(user)
        if slides > plan.max_slides:
            raise LimitError(f"Your plan allows up to {plan.max_slides} slides per deck.")
        if self.usage(user)["decks"] >= plan.decks_per_month:
            raise LimitError(f"You have used all {plan.decks_per_month} decks for this month on the "
                             f"{plan.name} plan.")
        if user["is_guest"]:
            row = self.db.one("SELECT decks FROM ip_usage WHERE ip_hash=? AND day=?", (sha(ip), day_key()))
            if row and row["decks"] >= GUEST_DECKS_PER_IP_PER_DAY:
                raise LimitError("Please sign up (free) to make more decks today.", 429)
        return plan

    def _add(self, user: dict, metric: str, amount: float) -> None:
        if user["is_guest"]:
            self.db.x(f"INSERT INTO guest_usage (guest_id, month, {metric}) VALUES (?,?,?) "
                      f"ON CONFLICT(guest_id, month) DO UPDATE SET {metric}={metric}+?",
                      (user["id"], month_key(), amount, amount))
        else:
            self.shared.charge(user["uid"], TOOL, metric, amount)

    def count_deck(self, user: dict, ip: str) -> None:
        self._add(user, "decks", 1)
        if user["is_guest"]:
            self.db.x("INSERT INTO ip_usage (ip_hash, day, decks) VALUES (?,?,1) ON CONFLICT(ip_hash, day) "
                      "DO UPDATE SET decks=decks+1", (sha(ip), day_key()))

    def uncount_deck(self, user: dict) -> None:
        """A deck that failed to build doesn't use up the month's allowance."""
        if self.usage(user)["decks"] > 0:
            self._add(user, "decks", -1)

    def add_ai_cost(self, user: dict, calls: int, cost: float) -> None:
        if calls:
            self._add(user, "ai_calls", calls)
        if cost:
            self._add(user, "ai_cost", cost)

    # ----- brand kit (slide maker only) -----
    def save_brand(self, user: dict, brand_json: str) -> None:
        self.db.x("INSERT INTO brand (user_key, json) VALUES (?,?) ON CONFLICT(user_key) DO UPDATE SET json=?",
                  (user["id"], brand_json, brand_json))
