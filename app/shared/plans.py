"""Plans and limits for the slide maker. Plan names are shared by every Radixyn tool; limits are per tool.

Prices are the same in every tool, because one Paddle or Gumroad payment unlocks all of them.
Override with RS_PLANS_JSON='{"pro": {"decks": 80}}' (merged into the defaults).
"""
from __future__ import annotations

import json
import os

TOOL = "slides"

PLANS: dict[str, dict] = {
    "free": {
        "title": "Free", "price_usd": 0,
        "decks": 5,                # decks a month (metered as usage metric "decks" under tool "slides")
        "max_slides": 10, "max_upload_mb": 5, "max_source_pages": 15,
        "pdf_export": True, "watermark": True, "brand_kit": False, "api": False, "images": True,
    },
    "pro": {
        "title": "Pro", "price_usd": 5,
        "decks": 60, "max_slides": 30, "max_upload_mb": 25, "max_source_pages": 150,
        "pdf_export": True, "watermark": False, "brand_kit": True, "api": True, "images": True,
    },
    "max": {
        "title": "Max", "price_usd": 12,
        "decks": 300, "max_slides": 40, "max_upload_mb": 50, "max_source_pages": 400,
        "pdf_export": True, "watermark": False, "brand_kit": True, "api": True, "images": True,
    },
}

_override = os.environ.get("RS_PLANS_JSON", "")
if _override:
    for _name, _vals in json.loads(_override).items():
        PLANS.setdefault(_name, dict(PLANS["free"])).update(_vals)

METRICS = ("decks", "ai_calls", "ai_cost")


def limits(plan: str) -> dict:
    return PLANS.get(plan, PLANS["free"])
