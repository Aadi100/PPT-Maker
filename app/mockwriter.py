"""Offline writer used by the mock provider. It returns the same JSON a real model would.

It is deliberately simple: extractive for documents, template-based for topics. It exists so the app,
the tests and a demo all work with no AI key and no network.
"""
from __future__ import annotations

import re

from .sources import keywords, sentences

T = {
    "en": dict(intro="What is {t}?", why="Why {t} matters", how="How {t} works", benefits="Key benefits",
               challenges="Challenges to plan for", examples="Where it is used", start="How to get started",
               takeaways="Key takeaways", thanks="Thank you", questions="Questions?", agenda="Agenda",
               steps=["Define the goal", "Gather what you need", "Start small", "Measure and improve"],
               generic=["Saves time", "Cuts cost", "Easy to start", "Scales with you"],
               cons="Watch out for", pros="What works"),
    "roman_ur": dict(intro="{t} kya hai?", why="{t} kyun zaroori hai", how="{t} kaise kaam karta hai",
                     benefits="Ahem faide", challenges="Mushkilat", examples="Kahan istemal hota hai",
                     start="Shuru kaise karein", takeaways="Khulasa", thanks="Shukriya", questions="Sawalat?",
                     agenda="Agenda", steps=["Maqsad tay karein", "Zaroori cheezein jama karein",
                                             "Chhote se shuru karein", "Napein aur behtar karein"],
                     generic=["Waqt bachata hai", "Kharcha kam", "Shuru karna aasaan", "Barhne ke sath chalta hai"],
                     cons="Ehtiyat", pros="Kya kaam karta hai"),
    "ur": dict(intro="{t} کیا ہے؟", why="{t} کیوں ضروری ہے", how="{t} کیسے کام کرتا ہے", benefits="اہم فائدے",
               challenges="مشکلات", examples="کہاں استعمال ہوتا ہے", start="شروع کیسے کریں", takeaways="خلاصہ",
               thanks="شکریہ", questions="سوالات؟", agenda="ایجنڈا",
               steps=["مقصد طے کریں", "ضروری چیزیں جمع کریں", "چھوٹے پیمانے سے شروع کریں", "جانچیں اور بہتر کریں"],
               generic=["وقت کی بچت", "کم خرچ", "شروع کرنا آسان", "ضرورت کے ساتھ بڑھتا ہے"],
               cons="احتیاط", pros="کیا کام کرتا ہے"),
}
ICONS = ["target", "lightbulb", "shield", "users", "trending-up", "clock", "globe", "zap"]


def _short(s: str, words: int = 9) -> str:
    w = s.split()
    out = " ".join(w[:words])
    return out.rstrip(",;:") + ("…" if len(w) > words else "")


def _topic(ctx: dict) -> str:
    t = (ctx.get("topic") or "").strip()
    if t:
        return t[:80]
    src = ctx.get("source") or ""
    first = next((s for s in sentences(src) if len(s.split()) >= 3), "Your document")
    return _short(first, 7)


def outline(ctx: dict) -> dict:
    n = int(ctx.get("n", 8))
    lang = ctx.get("language", "en")
    L = T[lang]
    topic = _topic(ctx)
    src = ctx.get("source") or ""
    body_n = max(1, n - 2)
    slides = [{"title": topic, "layout": "title", "points": []}]
    structure = [(t.replace("{t}", topic), lay) for t, lay in (ctx.get("structure") or [])]
    if structure:
        sents = [_short(s, 14) for s in sentences(src) if len(s.split()) >= 4] if src else []
        body = [(t, lay) for t, lay in structure[1:-1]]
        while len(body) < body_n:
            body.insert(len(body), (f"{L['examples']}", "bullets"))
        for i, (title, layout) in enumerate(body[:body_n]):
            pts = sents[i * 3:(i + 1) * 3] or L["generic"][:3]
            slides.append({"title": title, "layout": layout, "points": pts})
        slides.append({"title": structure[-1][0], "layout": "closing", "points": [L["questions"]]})
        return {"title": topic, "subtitle": "", "slides": slides[:n]}
    if src:
        sents = [s for s in sentences(src) if len(s.split()) >= 4]
        chunk = max(1, len(sents) // body_n) if sents else 1
        layouts = ["bullets", "icon_grid", "bullets_image", "process", "two_column", "bullets"]
        for i in range(body_n):
            group = sents[i * chunk:(i + 1) * chunk] or sents[-3:] or [topic]
            has_num = any(re.search(r"\d+(\.\d+)?\s*%|\b\d{2,}\b", s) for s in group)
            layout = "stats" if has_num and i % 3 == 1 else layouts[i % len(layouts)]
            slides.append({"title": _short(group[0], 8), "layout": layout,
                           "points": [_short(s, 14) for s in group[:5]]})
    else:
        plan = [(L["intro"].format(t=topic), "bullets_image"), (L["why"].format(t=topic), "icon_grid"),
                (L["how"].format(t=topic), "process"), (L["benefits"], "bullets"),
                (L["challenges"], "comparison"), (L["examples"], "two_column"),
                (L["start"], "process"), (L["takeaways"], "bullets")]
        while len(plan) < body_n:
            plan.append((f"{topic} ({len(plan) + 1})", "bullets"))
        for title, layout in plan[:body_n]:
            slides.append({"title": title, "layout": layout, "points": L["generic"][:3]})
    slides.append({"title": L["thanks"], "layout": "closing", "points": [L["questions"]]})
    return {"title": topic, "subtitle": ", ".join(keywords(src, 3)) if src else "", "slides": slides[:n]}


def _numbers(points: list[str]) -> list[tuple[str, str]]:
    out = []
    for p in points:
        m = re.search(r"(Rs\.?\s?[\d,]+|\$[\d,.]+|\d+(?:\.\d+)?\s*%|\d[\d,]*(?:\.\d+)?)", p)
        if m:
            label = (p[:m.start()] + p[m.end():]).strip(" ,.:-") or p
            out.append((m.group(1).strip(), _short(label, 6)))
    return out


def _slide(o: dict, lang: str, topic: str) -> dict:
    L = T[lang]
    layout, title = o.get("layout", "bullets"), o.get("title", "")
    pts = [p for p in o.get("points", []) if p] or L["generic"][:3]
    notes = " ".join(pts)
    s: dict = {"layout": layout, "title": title,
               "notes": (notes if len(notes.split()) > 20 else f"{title}. {notes}")[:600]}
    s["icon"] = ICONS[(len(title) + len(pts)) % len(ICONS)]
    if layout == "title":
        s["subtitle"] = o.get("subtitle", "")
    elif layout in ("bullets", "agenda", "bullets_image"):
        s["bullets"] = [_short(p, 12) for p in pts[:5]]
        if layout == "bullets_image":
            s["image_query"] = " ".join(keywords(title + " " + topic, 3)) or topic
    elif layout == "image_full":
        s["subtitle"], s["image_query"] = _short(pts[0], 12), topic
    elif layout == "section":
        s["subtitle"] = _short(pts[0], 10)
    elif layout == "icon_grid":
        s["items"] = [{"title": _short(p, 4), "text": _short(p, 12), "icon": ICONS[i % len(ICONS)]}
                      for i, p in enumerate(pts[:4])]
    elif layout == "process":
        src = pts if len(pts) >= 3 else L["steps"]
        s["items"] = [{"title": _short(p, 5), "text": _short(p, 12)} for p in src[:5]]
    elif layout == "timeline":
        s["items"] = [{"value": str(2020 + i), "title": _short(p, 5), "text": _short(p, 10)}
                      for i, p in enumerate(pts[:4])]
    elif layout == "two_column":
        half = max(1, len(pts) // 2)
        s["items"] = [{"title": _short(pts[0], 4), "text": "\n".join(_short(p, 8) for p in pts[:half])},
                      {"title": _short(pts[-1], 4), "text": "\n".join(_short(p, 8) for p in pts[half:] or pts)}]
    elif layout == "comparison":
        s["left"], s["right"] = {"title": L["pros"]}, {"title": L["cons"]}
        s["left_bullets"] = [_short(p, 8) for p in pts[:3]]
        s["right_bullets"] = [_short(p, 8) for p in (pts[3:] or L["generic"][:2])]
    elif layout == "stats":
        nums = _numbers(pts)
        if len(nums) >= 2:
            s["items"] = [{"value": v, "title": l, "text": ""} for v, l in nums[:4]]
        else:
            s["layout"], s["bullets"] = "bullets", [_short(p, 12) for p in pts[:5]]
    elif layout == "statement":
        s["subtitle"] = _short(pts[0], 12)
    elif layout == "quote":
        s["quote"], s["quote_author"] = pts[0], ""
    elif layout == "closing":
        s["subtitle"] = pts[0]
    else:
        s["layout"], s["bullets"] = "bullets", [_short(p, 12) for p in pts[:5]]
    return s


def slides(ctx: dict) -> dict:
    o = ctx["outline"]
    lang = ctx.get("language", "en")
    return {"slides": [_slide(o["slides"][i] | ({"subtitle": o.get("subtitle", "")} if i == 0 else {}),
                              lang, o.get("title", "")) for i in ctx["indices"]]}


def rewrite(ctx: dict) -> dict:
    s = dict(ctx["slide"])
    instr = (ctx.get("instruction") or "").lower()
    if "short" in instr or "concise" in instr:
        s["bullets"] = [_short(b, 6) for b in s.get("bullets", [])][:3]
    if "layout" in instr:
        for lay in ("icon_grid", "process", "bullets_image", "two_column", "bullets"):
            if lay.replace("_", " ") in instr or lay in instr:
                s["layout"] = lay
                bl = s.get("bullets") or [i.get("title", "") for i in s.get("items", [])]
                s["items"] = [{"title": _short(b, 4), "text": b, "icon": ICONS[k % 8]} for k, b in enumerate(bl[:5])]
                s["bullets"] = bl
    return {"slide": s}


def translate(ctx: dict) -> dict:
    """The mock can't translate; it returns the slides unchanged so the flow can be tested."""
    return {"slides": ctx["slides"]}


def insert(ctx: dict) -> dict:
    req = ctx.get("request", "New slide")
    return {"slide": _slide({"title": _short(req, 8), "layout": "bullets",
                             "points": [req] + T[ctx.get("language", "en")]["generic"][:2]},
                            ctx.get("language", "en"), ctx.get("deck_title", ""))}
