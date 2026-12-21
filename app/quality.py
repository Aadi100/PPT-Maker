"""A quick quality report for a deck: the checks a careful designer would make before presenting.

Used in the editor (warnings per slide) and in tests, as a number we can improve round by round.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from .models import Deck
from .render_pptx import Renderer, H, W


def report(deck: Deck, deck_dir: Path, cache_dir: Path) -> dict:
    r = Renderer(deck, deck_dir, cache_dir)
    tmp = deck_dir / ".quality.pptx"
    r.render(tmp)
    tmp.unlink(missing_ok=True)
    issues: list[dict] = []
    body = [b for b in r.boxes if not b["heading"] and b["h"] >= 1.2]
    for b in body:
        if b["size"] <= b["min"] and b["fill"] > 0.98:
            issues.append({"slide": b["slide"], "kind": "too_much_text",
                           "message": "Too much text for this slide; split it or cut words."})
        elif b["size"] < 14:
            issues.append({"slide": b["slide"], "kind": "small_text",
                           "message": f"Text is small ({b['size']} pt); it may be hard to read."})
    # empty space: how much of the slide's body area the content block covers
    per_slide = {}
    for b in body:
        per_slide.setdefault(b["slide"], []).append(b)
    for n, bs in per_slide.items():
        biggest = max(bs, key=lambda b: b["w"] * b["h"])
        if len(bs) == 1 and biggest["w"] * biggest["h"] > 0.45 * W * H * 0.66 and biggest["fill"] < 0.35:
            issues.append({"slide": n, "kind": "sparse", "message": "Lots of empty space on this slide."})
    titles = Counter(s.title.strip().lower() for s in deck.slides if s.title.strip())
    for i, s in enumerate(deck.slides, start=1):
        if titles[s.title.strip().lower()] > 1 and s.layout not in ("title", "closing"):
            issues.append({"slide": i, "kind": "duplicate_title", "message": "Another slide has the same title."})
        if not s.notes.strip() and s.layout not in ("title", "closing", "section"):
            issues.append({"slide": i, "kind": "no_notes", "message": "No speaker notes."})
        if not deck.from_source and s.layout in ("stats", "chart", "table", "pricing"):
            issues.append({"slide": i, "kind": "example_figures",
                           "message": "These figures are examples, since the deck was made from a topic. "
                                      "Replace them with your own before presenting."})
        if len(s.title) > 90:
            issues.append({"slide": i, "kind": "long_title", "message": "The title is long; aim for one line."})
    sizes = [b["size"] for b in body] or [0]
    n = len(deck.slides) or 1
    counted = [i for i in issues if i["kind"] != "example_figures"]   # a reminder, not a design flaw
    score = 100 - 100 * len(counted) / (n * 2)
    return {"score": max(0, round(score)), "issues": issues, "slides": len(deck.slides),
            "body_font_avg": round(sum(sizes) / len(sizes), 1), "body_font_min": min(sizes),
            "sparse": sum(1 for i in issues if i["kind"] == "sparse")}
