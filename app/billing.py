"""Paid plans, through the shared Radixyn billing code (app/shared/accounts.py).

Paddle: the web page opens Paddle checkout with custom_data {"user_id", "email"}. Paddle calls
/api/billing/paddle/webhook (or /billing/paddle); the signature is checked and the shared plan is set.
Gumroad: a Ping to /billing/gumroad/<RADIXYN_GUMROAD_SECRET> sets the plan for the account with the buyer's email.
Only one Radixyn tool needs to receive these, since every tool reads the same accounts database.
"""
from __future__ import annotations

import hmac
import json

from .accounts import Accounts
from .config import Settings


class BillingError(Exception):
    def __init__(self, msg: str, status: int = 400):
        super().__init__(msg)
        self.status = status


def verify_paddle_signature(raw_body: bytes, header: str, secret: str) -> bool:
    from .shared.accounts import Accounts as Shared
    return bool(secret) and Shared.verify_paddle(raw_body, header or "", secret)


class Billing:
    def __init__(self, accounts: Accounts, settings: Settings):
        self.acc, self.s = accounts, settings

    def handle_paddle(self, raw_body: bytes, signature: str) -> dict:
        if not verify_paddle_signature(raw_body, signature, self.s.paddle_webhook_secret):
            raise BillingError("bad signature", 401)
        prices = {p: n for n, p in (("pro", self.s.paddle_price_pro), ("max", self.s.paddle_price_max)) if p}
        return {"result": self.acc.shared.paddle_event(json.loads(raw_body), prices)}

    def handle_gumroad(self, secret: str, form: dict) -> dict:
        if not self.s.gumroad_secret or not hmac.compare_digest(secret, self.s.gumroad_secret):
            raise BillingError("not found", 404)
        products = {p: n for n, p in (("pro", self.s.gumroad_product_pro), ("max", self.s.gumroad_product_max)) if p}
        return {"result": self.acc.shared.gumroad_event(form, products)}

    def config(self) -> dict:
        return {"paddle": {"client_token": self.s.paddle_client_token, "environment": self.s.paddle_env,
                           "prices": {"pro": self.s.paddle_price_pro, "max": self.s.paddle_price_max}},
                "gumroad": {"pro_url": self.s.gumroad_url_pro, "max_url": self.s.gumroad_url_max},
                "plans": {k: v.__dict__ for k, v in self.s.plans.items()}}
