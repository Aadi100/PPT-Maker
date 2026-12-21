"""AI quality check: makes a set of test decks with your real AI key and writes a short report.

Run it on your server, from the app folder. It reads the same .env as the app (RS_AI_PROVIDER, DEEPSEEK_API_KEY):

    cd /opt/radixyn-slides
    sudo -u radixyn .venv/bin/python scripts/ai_quality_check.py

It makes about 20 small decks (English, Urdu, Roman Urdu, from topics, a document and templates), with no
photos, and stops early if the AI cost passes --max-cost (default $0.10). The report goes to
<data folder>/reports/ai-quality-<date>/: report.md to read, report.json to send back, and the .pptx files to open.
The report never contains your key. Send report.json (and report.md) back for prompt tuning.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import quality  # noqa: E402
from app.config import load_settings  # noqa: E402
from app.designer import normalize  # noqa: E402
from app.generator import add_images, guard_facts, make_outline, write_slides  # noqa: E402
from app.images import ImageSource  # noqa: E402
from app.llm import Usage, get_provider  # noqa: E402
from app.models import Deck, GenerateRequest  # noqa: E402
from app.render_pptx import render_pptx  # noqa: E402

DOC = """Rooftop solar for government schools in Punjab. In 2025 about 48,000 public schools in Punjab had no
reliable power during school hours. A 5 kW rooftop system costs around Rs 1.1 million and pays back in about four
years through lower bills. Pilot schools in Bahawalpur cut their electricity bills by 70% and kept fans running
during load-shedding. Teachers reported better attendance in summer months. The plan has three phases: survey
roofs and wiring, install systems in 500 schools, then train school staff to clean panels and read the meter.
Risks include theft of panels, poor maintenance and delays in net-metering approval. Funding can come from the
provincial budget, donors and a small monthly saving share from each school."""

_ALL = [
    # (name, request fields)
    ("en_topic_pitch", dict(topic="A food delivery app for students in Lahore", slides=8, tone="persuasive")),
    ("en_topic_class", dict(topic="Photosynthesis for class 7 students", slides=7, tone="simple")),
    ("en_topic_business", dict(topic="Business plan for a home bakery in Karachi", slides=10)),
    ("en_topic_academic", dict(topic="Effects of social media on teenagers' sleep", slides=9, tone="academic")),
    ("en_doc", dict(topic="", source_text=DOC, slides=8)),
    ("en_doc_brief", dict(topic="", source_text=DOC, slides=6, detail="brief")),
    ("en_doc_detailed", dict(topic="", source_text=DOC, slides=10, detail="detailed")),
    ("en_tpl_pitch", dict(topic="Radixyn: AI tools for small businesses in Pakistan", slides=10, template="pitch",
                          tone="persuasive")),
    ("en_tpl_report", dict(topic="Clean water project in 20 villages of Thar", slides=9, template="report")),
    ("en_tpl_marketing", dict(topic="Eid sale campaign for an online clothing shop", slides=8, template="marketing")),
    ("en_tpl_thesis", dict(topic="Mobile banking use among women in rural Sindh", slides=9, template="thesis",
                           tone="academic")),
    ("ur_topic", dict(topic="پاکستان میں فری لانسنگ کیسے شروع کریں", slides=8, language="ur")),
    ("ur_topic_class", dict(topic="پانی کا چکر، چھٹی جماعت کے لیے", slides=7, language="ur", tone="simple")),
    ("ur_from_english_topic", dict(topic="Digital marketing for small shops", slides=8, language="ur")),
    ("ur_doc", dict(topic="", source_text=DOC, slides=8, language="ur")),
    ("ur_tpl_lesson", dict(topic="کسر (fractions) پانچویں جماعت کے لیے", slides=9, language="ur", template="lesson")),
    ("ur_tpl_business", dict(topic="گھریلو بیکری کا کاروبار", slides=10, language="ur", template="business_plan")),
    ("roman_topic", dict(topic="Ghar se online business kaise shuru karein", slides=8, language="roman_ur")),
    ("roman_doc", dict(topic="", source_text=DOC, slides=7, language="roman_ur")),
    ("en_long_deck", dict(topic="History of the Indus Valley Civilisation", slides=16)),
]

_FIRST = ["en_topic_pitch", "ur_topic", "en_doc", "roman_topic", "en_tpl_pitch", "ur_doc", "en_topic_class",
          "ur_tpl_lesson"]
CASES = sorted(_ALL, key=lambda c: _FIRST.index(c[0]) if c[0] in _FIRST else len(_FIRST))

URDU = re.compile(r"[\u0600-\u06FF]")
LATIN = re.compile(r"[A-Za-z]")


def deck_text(deck: Deck) -> str:
    parts = [deck.title, deck.subtitle]
    for s in deck.slides:
        parts += [s.title, s.subtitle, s.quote, *s.bullets, *s.left_bullets, *s.right_bullets]
        for it in s.items:
            parts += [it.title, it.text]
    return " ".join(p for p in parts if p)


def slide_summary(s) -> dict:
    """What the slide says, kept short, so the wording can be judged from the report."""
    out = {"layout": s.layout, "title": s.title}
    if s.subtitle:
        out["subtitle"] = s.subtitle[:160]
    if s.bullets:
        out["bullets"] = [b[:120] for b in s.bullets[:6]]
    if s.items:
        out["items"] = [" | ".join(x for x in (it.value, it.title, it.text[:100]) if x) for it in s.items[:6]]
    if s.left_bullets or s.right_bullets:
        out["left"], out["right"] = s.left_bullets[:4], s.right_bullets[:4]
    if s.quote:
        out["quote"] = s.quote[:160]
    if s.chart:
        out["chart"] = {"type": s.chart.type, "categories": s.chart.categories[:8], "source": s.chart.source,
                        "series": [{"name": se.name, "values": se.values[:8]} for se in s.chart.series[:3]]}
    if s.table:
        out["table"] = [r[:4] for r in s.table[:4]]
    out["notes_words"] = len(s.notes.split())
    return out


def language_share(text: str) -> float:
    u, latin = len(URDU.findall(text)), len(LATIN.findall(text))
    return round(u / max(1, u + latin), 2)


def run_case(name: str, fields: dict, provider, settings, out: Path) -> dict:
    req = GenerateRequest(images=False, **fields)
    row: dict = {"case": name, "language": req.language, "slides_asked": req.slides, "template": req.template,
                 "from_document": bool(req.source_text), "tone": req.tone, "detail": req.detail}
    t0 = time.time()
    usage = Usage()
    outline, u = make_outline(req, provider)
    usage.add(u)
    req.outline = outline
    slides, u = write_slides(req, outline, provider)
    usage.add(u)
    raw_layouts = [s.layout for s in slides]
    deck = Deck(title=outline.title, subtitle=outline.subtitle, language=req.language, theme="radixyn",
                tone=req.tone, slides=[s.model_copy(deep=True) for s in slides])
    deck = normalize(deck, images=False)
    guard_facts(deck, req)
    ddir = out / name
    ddir.mkdir(parents=True, exist_ok=True)
    add_images(deck, ImageSource(), ddir, lambda *a: None)
    render_pptx(deck, ddir, settings.cache_dir, out / f"{name}.pptx")
    q = quality.report(deck, ddir, settings.cache_dir)
    text = deck_text(deck)
    final_layouts = [s.layout for s in deck.slides]
    planned = [o.layout for o in outline.slides]
    row.update({
        "seconds": round(time.time() - t0, 1), "ai_calls": usage.calls, "cost_usd": round(usage.cost_usd, 5),
        "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
        "outline_slides": len(outline.slides), "slides_made": len(deck.slides),
        "layouts_planned": planned, "layouts_written": raw_layouts, "layouts_final": final_layouts,
        "layouts_changed_by_designer": sum(1 for a, b in zip(raw_layouts, final_layouts) if a != b),
        "layouts_differ_from_plan": sum(1 for a, b in zip(planned, raw_layouts) if a != b),
        "urdu_share": language_share(text),
        "slides_without_notes": sum(1 for s in deck.slides if not s.notes.strip()),
        "charts": sum(1 for s in deck.slides if s.layout == "chart"),
        "charts_with_source": sum(1 for s in deck.slides if s.layout == "chart" and s.chart and s.chart.source),
        "quality_score": q["score"], "quality_issues": [f"{i['slide']}:{i['kind']}" for i in q["issues"]],
        "body_font_avg": q["body_font_avg"], "body_font_min": q["body_font_min"],
        "deck_title": deck.title, "slide_titles": [s.title for s in deck.slides],
        "slides": [slide_summary(s) for s in deck.slides],
    })
    want_urdu = req.language == "ur"
    row["language_ok"] = row["urdu_share"] >= 0.75 if want_urdu else row["urdu_share"] <= 0.05
    return row


def model_name(settings) -> str:
    return settings.deepseek_model if settings.ai_provider == "deepseek" else "offline mock"


def summary_md(rows: list[dict], settings, total: float, stopped: str) -> str:
    ok = [r for r in rows if "error" not in r]
    lines = [f"# AI quality check · {dt.date.today().isoformat()}", "",
             f"Provider: {settings.ai_provider} · model: {model_name(settings)}",
             f"Decks made: {len(ok)} of {len(rows)} · total AI cost: ${total:.4f}" + (f" · {stopped}" if stopped else ""), ""]
    if ok:
        avg = lambda k: sum(r[k] for r in ok) / len(ok)  # noqa: E731
        lines += [f"- Average quality score: {avg('quality_score'):.0f} / 100",
                  f"- Average time per deck: {avg('seconds'):.1f} s · average cost: ${avg('cost_usd'):.4f}",
                  f"- Wrong language in {sum(1 for r in ok if not r['language_ok'])} decks",
                  f"- Layouts the designer had to change: {sum(r['layouts_changed_by_designer'] for r in ok)}",
                  f"- Slide count off from what was asked: "
                  f"{sum(1 for r in ok if r['slides_made'] != r['slides_asked'])} decks", ""]
    lines += ["| Case | Score | Slides | Lang ok | Designer fixes | Cost | Issues |", "|---|---|---|---|---|---|---|"]
    for r in rows:
        if "error" in r:
            lines.append(f"| {r['case']} | failed | | | | | {r['error'][:80]} |")
        else:
            lines.append(f"| {r['case']} | {r['quality_score']} | {r['slides_made']}/{r['slides_asked']} | "
                         f"{'yes' if r['language_ok'] else 'NO'} | {r['layouts_changed_by_designer']} | "
                         f"${r['cost_usd']:.4f} | {', '.join(r['quality_issues'][:4])} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):        # Windows consoles can't print every character
        try:
            stream.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--max-cost", type=float, default=0.10, help="stop once AI cost passes this many US dollars")
    ap.add_argument("--cases", type=int, default=len(CASES), help="how many test decks to make (default all)")
    ap.add_argument("--only", default="", help="comma list of case names to run")
    ap.add_argument("--out", default="", help="report folder (default reports/ai-quality-<date>)")
    ap.add_argument("--allow-mock", action="store_true", help="run with the offline mock writer (for testing)")
    a = ap.parse_args()
    settings = load_settings()
    if settings.ai_provider == "mock" and not a.allow_mock:
        print("RS_AI_PROVIDER is 'mock'. Set RS_AI_PROVIDER=deepseek and DEEPSEEK_API_KEY in .env so the real AI is used.")
        return 2
    try:
        provider = get_provider(settings)
    except Exception as e:  # noqa: BLE001
        print(f"Can't start the AI: {e}")
        return 2
    secrets = [x for x in (settings.deepseek_api_key,) if x]
    cases = [c for c in CASES if not a.only or c[0] in a.only.split(",")][: a.cases]
    out = Path(a.out or settings.data_dir / "reports" / f"ai-quality-{dt.datetime.now():%Y%m%d-%H%M}")
    out.mkdir(parents=True, exist_ok=True)
    print(f"Making {len(cases)} test decks with {settings.ai_provider}; stops if cost passes ${a.max_cost:.2f}.")
    rows, total, stopped = [], 0.0, ""
    for i, (name, fields) in enumerate(cases, 1):
        if total >= a.max_cost:
            stopped = f"stopped early at ${total:.4f} (limit ${a.max_cost:.2f})"
            print(stopped)
            break
        print(f"[{i}/{len(cases)}] {name} …", end=" ", flush=True)
        try:
            row = run_case(name, fields, provider, settings, out)
            total += row["cost_usd"]
            print(f"score {row['quality_score']}, {row['seconds']} s, ${row['cost_usd']:.4f}")
        except Exception as e:  # noqa: BLE001 - one failed deck must not stop the check
            msg = f"{type(e).__name__}: {e}"
            if getattr(e, "status", 0) in (400, 401, 402, 403, 404) or "is not set" in str(e):
                for sec in secrets:
                    msg = msg.replace(sec, "[key]")
                print("failed.\n\nStopping: this is a settings problem, not a slide problem, so every deck would fail.")
                print(msg[:400])
                rows.append({"case": name, "error": msg[:400]})
                stopped = "stopped: AI settings problem"
                break
            for sec in secrets:
                msg = msg.replace(sec, "[key]")
            row = {"case": name, "error": msg[:400],
                   "where": "".join(traceback.format_exception(e)[-3:])[-600:]}
            for sec in secrets:
                row["where"] = row["where"].replace(sec, "[key]")
            print("failed:", msg[:120])
        rows.append(row)
    report = {"date": dt.datetime.now().isoformat(timespec="seconds"), "provider": settings.ai_provider,
              "model": model_name(settings),
              "total_cost_usd": round(total, 5), "stopped": stopped, "cases": rows}
    text = json.dumps(report, ensure_ascii=False, indent=1)
    for sec in secrets:
        text = text.replace(sec, "[key]")
    (out / "report.json").write_text(text, encoding="utf-8")
    (out / "report.md").write_text(summary_md(rows, settings, total, stopped), encoding="utf-8")
    print(f"\nDone. Total AI cost ${total:.4f}. Report: {out / 'report.md'}")
    print("Send back report.json (and report.md). It holds no keys.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
