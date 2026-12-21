"""Clean up what the AI wrote so every slide renders well: fix counts, split long slides, vary layouts."""
from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from .models import LAYOUTS, Chart, Deck, Item, Slide

MAX_BULLETS = 6
MAX_BULLET_CHARS = 200


def _s(v: Any, limit: int = 400) -> str:
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        v = str(v)
    if isinstance(v, dict):
        v = v.get("text") or v.get("title") or ""
    return re.sub(r"\s+", " ", str(v)).strip()[:limit]


def _item(v: Any) -> Item:
    if isinstance(v, dict):
        return Item(title=_s(v.get("title") or v.get("label") or v.get("name"), 120),
                    text=str(v.get("text") or v.get("description") or v.get("body") or "")[:400].strip(),
                    icon=_s(v.get("icon"), 40), value=_s(v.get("value") or v.get("date") or v.get("year"), 30))
    return Item(title=_s(v, 120))


def coerce_slide(raw: Any) -> Slide:
    """Turn whatever the model returned for one slide into a valid Slide, dropping junk."""
    if not isinstance(raw, dict):
        return Slide(layout="bullets", title=_s(raw, 200))
    layout = str(raw.get("layout") or "bullets").strip().lower().replace("-", "_").replace(" ", "_")
    if layout not in LAYOUTS:
        layout = {"image": "bullets_image", "content": "bullets", "list": "bullets", "steps": "process",
                  "cards": "icon_grid", "grid": "icon_grid", "numbers": "stats", "graph": "chart",
                  "end": "closing", "thanks": "closing", "cover": "title"}.get(layout, "bullets")
    d: dict = {"layout": layout, "title": _s(raw.get("title"), 200), "subtitle": _s(raw.get("subtitle"), 300),
               "notes": str(raw.get("notes") or "")[:2000].strip(), "icon": _s(raw.get("icon"), 40),
               "image_query": _s(raw.get("image_query"), 80), "quote": _s(raw.get("quote"), 400),
               "quote_author": _s(raw.get("quote_author") or raw.get("author"), 100)}
    for k in ("bullets", "left_bullets", "right_bullets"):
        v = raw.get(k) or []
        if isinstance(v, str):
            v = [x for x in v.split("\n") if x.strip()]
        d[k] = [_s(x, MAX_BULLET_CHARS) for x in v if _s(x)]
    items = raw.get("items") or []
    if isinstance(items, list):
        d["items"] = [_item(x) for x in items if x][:8]
    for side in ("left", "right"):
        v = raw.get(side)
        if v:
            d[side] = _item(v)
    tbl = raw.get("table")
    if isinstance(tbl, list):
        d["table"] = [[_s(c, 80) for c in (r if isinstance(r, list) else [r])][:6] for r in tbl][:8]
    ch = raw.get("chart")
    if isinstance(ch, dict):
        try:
            series = []
            for se in ch.get("series") or []:
                vals = []
                for x in (se.get("values") or []):
                    try:
                        vals.append(float(str(x).replace(",", "").replace("%", "")))
                    except ValueError:
                        vals.append(0.0)
                series.append({"name": _s(se.get("name"), 40) or "Series", "values": vals})
            ctype = str(ch.get("type") or "column").lower()
            if ctype not in ("bar", "column", "line", "pie", "doughnut"):
                ctype = "column"
            d["chart"] = Chart(type=ctype, categories=[_s(c, 40) for c in ch.get("categories") or []],
                               series=series, unit=_s(ch.get("unit"), 20), source=_s(ch.get("source"), 120))
        except (ValidationError, AttributeError, TypeError):
            d["chart"] = None
    try:
        return Slide(**d)
    except ValidationError:
        return Slide(layout="bullets", title=d["title"], bullets=d.get("bullets", []), notes=d["notes"])


def _to_bullets(s: Slide) -> Slide:
    bl = list(s.bullets)
    if not bl and s.items:
        bl = [f"{(it.value + ' ') if it.value else ''}{it.title}{(': ' + it.text) if it.text else ''}".strip()
              for it in s.items]
    if not bl and (s.left_bullets or s.right_bullets):
        bl = s.left_bullets + s.right_bullets
    if not bl and s.chart:
        bl = s.chart.categories
    s.layout, s.bullets = "bullets", [b.replace("\n", " ") for b in bl if b]
    return s


def fix_slide(s: Slide) -> list[Slide]:
    L = s.layout
    if L in ("icon_grid", "process", "timeline", "stats", "two_column", "team") and not s.items and s.bullets:
        s.items = [Item(title=b) for b in s.bullets]
    if L == "icon_grid" and len(s.items) < 2:
        _to_bullets(s)
    elif L == "process" and len(s.items) < 2:
        _to_bullets(s)
    elif L == "timeline" and (len(s.items) < 2 or not any(it.value for it in s.items)):
        if len(s.items) >= 2:
            s.layout = "process"
        else:
            _to_bullets(s)
    elif L == "stats":
        s.items = [it for it in s.items if it.value][:4]
        if not s.items:
            _to_bullets(s)
    elif L == "two_column" and len(s.items) < 2:
        _to_bullets(s)
    elif L == "comparison" and not (s.left_bullets and s.right_bullets):
        if s.items and len(s.items) >= 2:
            s.layout = "two_column"
        else:
            _to_bullets(s)
    elif L == "table" and (len(s.table) < 2 or max((len(r) for r in s.table), default=0) < 2):
        _to_bullets(s)
    elif L == "chart" and (not s.chart or not s.chart.categories or not s.chart.series
                           or not any(se.values for se in s.chart.series)):
        _to_bullets(s)
    elif L == "quote" and not s.quote:
        _to_bullets(s)
    elif L == "team" and len(s.items) < 2:
        _to_bullets(s)
    elif L == "pricing" and (len(s.items) < 2 or not all(it.value for it in s.items)):
        _to_bullets(s)
    elif L == "statement" and len(s.title) > 160:
        s.layout = "bullets"
        if not s.bullets and s.subtitle:
            s.bullets = [s.subtitle]
    if s.subtitle and s.layout in ("title", "closing", "section", "statement") and len(s.subtitle.split()) > 24:
        words = s.subtitle.split()
        s.notes = (s.notes + " " + s.subtitle).strip() if s.subtitle not in s.notes else s.notes
        cut = " ".join(words[:18])
        for mark in ("۔", ". ", "! ", "؟", "? "):     # end at a sentence if one ends early enough
            i = s.subtitle.find(mark)
            if 0 < i < len(cut) + 10:
                cut = s.subtitle[:i + 1].strip()
                break
        s.subtitle = cut
    if s.layout in ("icon_grid", "process", "timeline", "team"):
        s.items = s.items[:6]
    if s.layout == "pricing":
        s.items = s.items[:4]
    for it in s.items:
        if not it.icon and s.layout == "icon_grid":
            it.icon = it.title
    # long bullet slides become two slides
    out = [s]
    if s.layout in ("bullets", "bullets_image", "agenda") and len(s.bullets) > MAX_BULLETS and s.layout != "agenda":
        half = (len(s.bullets) + 1) // 2
        second = s.model_copy(deep=True)
        s.bullets, second.bullets = s.bullets[:half], s.bullets[half:]
        second.title = s.title + " (2)"
        second.layout = "bullets"
        second.image = None
        second.notes = ""
        out.append(second)
    if s.layout == "agenda":
        s.bullets = s.bullets[:10]
    return out


def normalize(deck: Deck, images: bool = True, edit: bool = False) -> Deck:
    """Clean a deck. AI output gets the full treatment (layout fixes, splits, variety).

    With edit=True (a person saving their own changes) layouts and order are left as they chose; the renderer
    falls back on its own when a layout has nothing to show yet.
    """
    if edit:
        for s in deck.slides:
            if s.layout in ("icon_grid", "process", "timeline", "team"):
                s.items = s.items[:6]
            if s.layout == "pricing":
                s.items = s.items[:4]
            if s.layout in ("bullets_image", "image_full") and not s.image_query:
                s.image_query = " ".join(re.findall(r"[A-Za-z]{4,}", s.title)[:4]) or deck.title
        if not deck.title and deck.slides:
            deck.title = deck.slides[0].title
        return deck
    slides: list[Slide] = []
    for s in deck.slides:
        slides.extend(fix_slide(s))
    if not slides:
        slides = [Slide(layout="title", title=deck.title)]
    if slides[0].layout != "title":
        slides.insert(0, Slide(layout="title", title=deck.title, subtitle=deck.subtitle))
    for i, s in enumerate(slides[1:-1], start=1):
        if s.layout in ("title", "closing"):
            s.layout = "section" if not s.bullets else "bullets"
    # never three of the same body layout in a row
    for i in range(2, len(slides)):
        a, b, c = slides[i - 2], slides[i - 1], slides[i]
        if a.layout == b.layout == c.layout == "bullets":
            if images and len(b.bullets) <= 5:
                b.layout = "bullets_image"
            elif 3 <= len(b.bullets) <= 6:
                b.layout = "icon_grid"
                b.items = [Item(title=_short_title(x), text=x, icon=x) for x in b.bullets]
    for s in slides:
        if s.layout in ("bullets_image", "image_full") and not s.image_query:
            s.image_query = " ".join(re.findall(r"[A-Za-z]{4,}", s.title)[:4]) or deck.title
        if not images and s.layout == "image_full":
            s.layout = "section"
        if not s.notes:
            s.notes = " ".join([s.title] + s.bullets + [it.title + ". " + it.text for it in s.items])[:800]
    deck.slides = slides
    if not deck.title and slides:
        deck.title = slides[0].title
    return deck


def _short_title(text: str, words: int = 4) -> str:
    w = text.replace(":", " ").split()
    return " ".join(w[:words])
