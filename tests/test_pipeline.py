import json

import httpx
import pytest

from app import llm
from app.designer import coerce_slide, normalize
from app.generator import build_deck, make_outline, rewrite_slide
from app.images import ImageSource, fetch_for, fit_image
from app.llm import DeepSeekProvider, MockProvider, parse_json_loose
from app.models import Deck, GenerateRequest, Slide
from app.sources import condense, extract
from tests.conftest import jpeg_bytes


# ---------- JSON parsing and providers ----------
def test_parse_json_loose_handles_fences_prose_and_trailing_commas():
    assert parse_json_loose('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_loose('Sure! Here it is: {"a": [1, 2,],} thanks') == {"a": [1, 2]}
    with pytest.raises(Exception):
        parse_json_loose("no json here")


class FakeResp:
    def __init__(self, data, status=200):
        self._d, self.status_code, self.text = data, status, json.dumps(data)

    def json(self):
        return self._d


def test_deepseek_request_shape_and_cost(settings, monkeypatch):
    settings.ai_provider, settings.deepseek_api_key = "deepseek", "k"
    seen = {}

    def fake_post(url, json=None, headers=None, timeout=None):
        seen.update(url=url, body=json, headers=headers)
        return FakeResp({"choices": [{"message": {"content": '{"ok": true}'}}],
                         "usage": {"prompt_tokens": 1000, "completion_tokens": 2000, "prompt_cache_hit_tokens": 400}})
    monkeypatch.setattr(httpx, "post", fake_post)
    monkeypatch.setattr(llm, "is_peak", lambda t=None: False)
    data, usage = DeepSeekProvider(settings).json("sys", "hello")
    assert data == {"ok": True}
    assert seen["url"] == "https://api.deepseek.com/chat/completions"
    assert seen["headers"]["Authorization"] == "Bearer k"
    b = seen["body"]
    assert b["model"] == "deepseek-flash" and b["response_format"] == {"type": "json_object"}
    assert b["thinking"] == {"type": "disabled"}
    assert usage.cost_usd == pytest.approx((400 * 0.003 + 600 * 0.15 + 2000 * 0.60) / 1e6)
    monkeypatch.setattr(llm, "is_peak", lambda t=None: True)
    _, usage = DeepSeekProvider(settings).json("sys", "hello")
    assert usage.cost_usd == pytest.approx(2 * (400 * 0.003 + 600 * 0.15 + 2000 * 0.60) / 1e6)


def test_deepseek_peak_hours():
    import calendar
    t = lambda *a: calendar.timegm(a)          # noqa: E731
    assert llm.is_peak(t(2026, 12, 21, 7, 0, 0))       # Monday 07:00 UTC
    assert not llm.is_peak(t(2026, 12, 21, 12, 0, 0))  # Monday noon UTC
    assert not llm.is_peak(t(2026, 12, 20, 7, 0, 0))   # Sunday


def test_deepseek_retries_on_bad_json(settings, monkeypatch):
    settings.deepseek_api_key = "k"
    answers = iter(["not json", '{"slides": []}'])

    def fake_post(url, json=None, headers=None, timeout=None):
        return FakeResp({"choices": [{"message": {"content": next(answers)}}],
                         "usage": {"prompt_tokens": 10, "completion_tokens": 5}})
    monkeypatch.setattr(httpx, "post", fake_post)
    data, usage = DeepSeekProvider(settings).json("s", "p")
    assert data == {"slides": []} and usage.calls == 2


def test_deepseek_errors_are_clear(settings, monkeypatch):
    settings.deepseek_api_key = "k"
    for status, words in ((401, "DEEPSEEK_API_KEY"), (402, "balance")):
        monkeypatch.setattr(httpx, "post", lambda *a, s=status, **k: FakeResp({"error": "x"}, s))
        with pytest.raises(llm.LLMError) as e:
            DeepSeekProvider(settings).json("s", "p")
        assert e.value.status == status and words in str(e.value)
    settings.deepseek_api_key = ""
    with pytest.raises(llm.LLMError):
        DeepSeekProvider(settings)


# ---------- designer ----------
def test_coerce_slide_survives_junk():
    s = coerce_slide({"layout": "Steps", "title": "  Do it ", "items": ["a", {"title": "b", "description": "x"}],
                      "chart": {"type": "weird", "categories": [1, 2], "series": [{"values": ["5%", "x"]}]}})
    assert s.layout == "process" and s.title == "Do it" and s.items[1].text == "x"
    assert s.chart.type == "column" and s.chart.series[0].values == [5.0, 0.0]
    assert coerce_slide("just text").layout == "bullets"


def test_normalize_fixes_counts_splits_and_varies():
    deck = Deck(title="T", slides=[
        Slide(layout="bullets", title="Long", bullets=[f"b{i}" for i in range(9)]),
        Slide(layout="stats", title="No numbers", items=[]),
        Slide(layout="chart", title="Empty chart"),
        Slide(layout="bullets", title="A", bullets=["x"]),
        Slide(layout="bullets", title="B", bullets=["y"]),
        Slide(layout="bullets", title="C", bullets=["z"]),
        Slide(layout="timeline", title="No dates", items=[{"title": "a"}, {"title": "b"}]),
    ])
    out = normalize(deck, images=True).slides
    assert out[0].layout == "title"
    titles = [s.title for s in out]
    assert "Long (2)" in titles
    assert all(len(s.bullets) <= 6 for s in out)
    assert out[titles.index("No numbers")].layout == "bullets"
    assert out[titles.index("No dates")].layout == "process"
    layouts = [s.layout for s in out]
    assert not any(layouts[i] == layouts[i + 1] == layouts[i + 2] == "bullets" for i in range(len(layouts) - 2))
    assert all(s.notes for s in out)


# ---------- pipeline with the mock writer ----------
def test_outline_then_deck_topic_only(settings, tmp_path):
    p = MockProvider(settings)
    req = GenerateRequest(topic="Digital marketing for shops", slides=8)
    ol, _ = make_outline(req, p)
    assert len(ol.slides) == 8 and ol.slides[0].layout == "title" and ol.slides[-1].layout == "closing"
    req.outline = ol
    deck, usage = build_deck(req, p, ImageSource(), tmp_path)
    assert deck.slides[0].layout == "title" and len(deck.slides) >= 8 and usage.calls >= 2


def test_deck_from_document_uses_its_facts(settings, tmp_path):
    text = ("Solar panel prices fell 40% in two years. Net metering lets shops sell power back to the grid. "
            "A 10 kW system costs about Rs 1,700,000 and pays back in 4 years. Batteries add backup during "
            "load shedding. Choose installers with 10 year warranties. ") * 20
    req = GenerateRequest(source_text=text, slides=7)
    deck, _ = build_deck(req, MockProvider(settings), ImageSource(), tmp_path)
    blob = json.dumps(deck.model_dump())
    assert "Net metering" in blob or "net metering" in blob


def test_images_are_fetched_cropped_and_unique(settings, tmp_path, fake_images):
    req = GenerateRequest(topic="Healthy food", slides=8)
    deck, _ = build_deck(req, MockProvider(settings), fake_images, tmp_path)
    imgs = [s.image for s in deck.slides if s.image]
    assert imgs and len({i.url for i in imgs}) == len(imgs)
    from PIL import Image
    im = Image.open(tmp_path / imgs[0].path)
    assert im.width <= 1600


def test_fit_image_rejects_tiny_and_crops(tmp_path):
    assert not fit_image(jpeg_bytes(200, 100), tmp_path / "a.jpg", 1.5)
    assert not fit_image(b"not an image", tmp_path / "b.jpg", 1.5)
    assert fit_image(jpeg_bytes(2000, 2000), tmp_path / "c.jpg", 2.0)
    from PIL import Image
    w, h = Image.open(tmp_path / "c.jpg").size
    assert abs(w / h - 2.0) < 0.02


def test_openverse_filters_licenses(monkeypatch):
    from app.images import OpenverseSource
    import app.images as im

    def fake_get(url, params=None, timeout=None, headers=None):
        assert params["license"] == "cc0,pdm,by" and params["mature"] == "false"
        return type("R", (), {"raise_for_status": lambda self: None, "json": lambda self: {"results": [
            {"url": "u1", "license": "by-sa", "title": "no"},
            {"url": "u2", "license": "by", "license_version": "4.0", "title": "ok", "creator": "C"},
            {"url": "u3", "license": "cc0", "title": "free"}]}})()
    monkeypatch.setattr(im.httpx, "get", fake_get)
    monkeypatch.setattr(im, "_last_openverse", [0.0])
    res = OpenverseSource().search("cats", 5)
    assert [r.url for r in res] == ["u2", "u3"] and res[0].license == "CC BY 4.0"


def test_rewrite_keeps_title_and_changes_layout(settings):
    deck = Deck(title="T", slides=[Slide(layout="title", title="T"),
                                   Slide(layout="bullets", title="Ideas", bullets=["one", "two", "three"])])
    new, _ = rewrite_slide(deck, 1, "use the icon grid layout", MockProvider(settings))
    assert new.title == "Ideas" and new.layout == "icon_grid" and len(new.items) == 3


# ---------- sources ----------
def test_docx_and_txt_extraction_and_condense():
    import io
    import docx
    d = docx.Document()
    d.add_heading("Plan", 1)
    d.add_paragraph("We will grow sales by 20% this year.")
    buf = io.BytesIO()
    d.save(buf)
    doc = extract("plan.docx", buf.getvalue(), 10)
    assert "20%" in doc.text and doc.headings == ["Plan"]
    assert extract("a.md", b"# Title\nbody text here", 10).headings == ["Title"]
    with pytest.raises(Exception):
        extract("a.exe", b"x", 10)
    long = ("Filler sentence about nothing much at all. " * 400) + "Revenue grew 35% to Rs 2 billion in 2026."
    short = condense(long, 2000)
    assert len(short) <= 2000 and "35%" in short


def test_pdf_extraction_and_page_limit(settings, tmp_path):
    """Make a real PDF with LibreOffice from a deck, then read it back."""
    import shutil
    if not shutil.which("soffice"):
        pytest.skip("LibreOffice not installed")
    from app.export import pptx_to_pdf
    from app.render_pptx import render_pptx
    deck = Deck(id="d", title="Readable PDF", slides=[Slide(layout="title", title="Readable PDF text"),
                                                      Slide(layout="bullets", title="Point", bullets=["Alpha beta gamma"])])
    pptx = render_pptx(deck, tmp_path, tmp_path / "c", tmp_path / "d.pptx")
    pdf = pptx_to_pdf(pptx, tmp_path / "d.pdf")
    doc = extract("d.pdf", pdf.read_bytes(), 10)
    assert "Alpha beta gamma" in doc.text and doc.pages == 2
    with pytest.raises(Exception):
        extract("d.pdf", pdf.read_bytes(), 1)


class ScriptedProvider(llm.Provider):
    """Returns answers shaped like a real model's, including common slips."""
    name, model = "scripted", "x"

    def complete(self, system, prompt, *, max_tokens=4096, task="", context=None):
        if task == "outline":
            out = {"title": "سولر توانائی", "subtitle": "دکانداروں کے لیے", "slides": [
                {"title": "سولر توانائی", "layout": "title"},
                {"title": "بل آدھا کیسے ہو", "layout": "Bullets", "points": ["a"]},
                {"title": "اعداد و شمار", "layout": "stats"},
                {"title": "مراحل", "layout": "process"},
                {"title": "شکریہ", "layout": "closing"}]}
            return "```json\n" + json.dumps(out, ensure_ascii=False) + "\n```", llm.Usage(100, 100, 1)
        out = {"slides": [
            {"layout": "title", "title": "سولر توانائی", "subtitle": "دکانداروں کے لیے", "notes": "خوش آمدید"},
            {"layout": "bullets", "title": "بل آدھا کیسے ہو", "bullets": ["• نیٹ میٹرنگ", "- دن میں بجلی", ""]},
            {"layout": "stats", "title": "اعداد و شمار", "items": [{"value": "50%", "title": "کم بل"},
                                                               {"value": "4 سال", "title": "واپسی"}]},
            {"layout": "process", "title": "مراحل", "items": ["سروے", "قیمتیں", "تنصیب"]},
        ]}  # the closing slide is missing on purpose
        return json.dumps(out, ensure_ascii=False), llm.Usage(100, 100, 1)


def test_realistic_model_output_in_urdu_renders(settings, tmp_path):
    from app.render_pptx import render_pptx
    req = GenerateRequest(topic="سولر", slides=5, language="ur")
    deck, usage = build_deck(req, ScriptedProvider(settings), ImageSource(), tmp_path)
    assert [s.layout for s in deck.slides][:4] == ["title", "bullets", "stats", "process"]
    assert deck.slides[1].bullets == ["نیٹ میٹرنگ", "دن میں بجلی"]
    assert deck.slides[-1].title == "شکریہ"  # filled from the outline when the model dropped it
    render_pptx(deck, tmp_path, tmp_path / "c", tmp_path / "u.pptx")


def test_translation_keeps_layouts_numbers_and_pictures(settings):
    from app.generator import translate_deck
    from app.models import Chart, ChartSeries, ImageRef

    class Translator(llm.Provider):
        name, model = "t", "x"

        def complete(self, system, prompt, *, max_tokens=4096, task="", context=None):
            out = []
            for s in context["slides"]:
                s = dict(s)
                s["title"] = "اردو " + s["title"]
                s["layout"] = "bullets"          # a careless model changes the layout...
                if s.get("chart"):
                    s["chart"]["series"][0]["values"] = [999, 999]   # ...and the numbers
                out.append(s)
            return json.dumps({"slides": out}, ensure_ascii=False), llm.Usage(1, 1, 1)

    deck = Deck(title="T", slides=[
        Slide(layout="title", title="Hello", image=ImageRef(path="a.jpg", license="CC0")),
        Slide(layout="chart", title="Sales", chart=Chart(categories=["A", "B"], series=[ChartSeries(values=[1, 2])])),
        Slide(layout="closing", title="Thanks")])
    new, _ = translate_deck(deck, "ur", Translator(settings))
    assert new.language == "ur" and [s.layout for s in new.slides] == ["title", "chart", "closing"]
    assert new.slides[1].chart.series[0].values == [1, 2]
    assert new.slides[0].image.path == "a.jpg" and new.slides[1].title.startswith("اردو")


def test_template_structure_reaches_outline_prompt_and_mock(settings, tmp_path):
    from app import prompts, templates
    rows = templates.structure_for("pitch", 10, "en", "Bakery app")
    assert rows[0] == ("Bakery app", "title") and rows[-1][1] == "closing" and len(rows) == 10
    short = templates.structure_for("pitch", 5, "ur", "بیکری")
    assert len(short) == 5 and short[-1][1] == "closing" and short[1][0] == "مسئلہ"
    assert templates.structure_for("nope", 8, "en", "x") == []
    text = prompts.outline_prompt("Bakery app", "", 10, "en", "persuasive", "", "normal", rows)
    assert "Follow this proven structure" in text and "Market size (stats)" in text
    p = MockProvider(settings)
    req = GenerateRequest(topic="Bakery app", slides=9, template="lesson")
    ol, _ = make_outline(req, p)
    assert [s.layout for s in ol.slides][:4] == ["title", "agenda", "statement", "process"]
    assert ol.slides[-1].layout == "closing" and len(ol.slides) == 9
    req.outline = ol
    deck, _ = build_deck(req, p, ImageSource(), tmp_path)
    assert deck.slides[2].layout == "statement" and deck.slides[2].subtitle


def test_urdu_chart_note_is_in_urdu(tmp_path):
    from pptx import Presentation
    from app.models import Chart, ChartSeries
    from app.render_pptx import render_pptx
    d = Deck(title="ٹیسٹ", language="ur", theme="radixyn", slides=[
        Slide(layout="title", title="ٹیسٹ"),
        Slide(layout="chart", title="فروخت", chart=Chart(categories=["جنوری", "فروری"], series=[
            ChartSeries(name="2025", values=[3, 4]), ChartSeries(name="2026", values=[5, 6])]))])
    out = tmp_path / "d.pptx"
    render_pptx(d, tmp_path, tmp_path, out)
    texts = [sh.text_frame.text for sl in Presentation(out).slides for sh in sl.shapes if sh.has_text_frame]
    assert any("مثالی اعداد" in t for t in texts)


def test_ai_quality_check_script_runs_offline(tmp_path, monkeypatch):
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    env = {"PATH": "/usr/bin:/bin", "RS_DATA_DIR": str(tmp_path / "data"), "RS_AI_PROVIDER": "mock",
           "HOME": str(tmp_path)}
    r = subprocess.run([sys.executable, "scripts/ai_quality_check.py", "--allow-mock", "--only", "en_doc,ur_topic",
                        "--out", str(tmp_path / "rep")], cwd=root, env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stderr[-800:]
    rep = json.loads((tmp_path / "rep" / "report.json").read_text(encoding="utf-8"))
    assert sorted(c["case"] for c in rep["cases"]) == ["en_doc", "ur_topic"] and rep["model"] == "offline mock"
    assert (tmp_path / "rep" / "en_doc.pptx").exists() and "Average quality score" in (tmp_path / "rep" / "report.md").read_text()
    r2 = subprocess.run([sys.executable, "scripts/ai_quality_check.py"], cwd=root, env=env, capture_output=True,
                        text=True, timeout=60)
    assert r2.returncode == 2 and "mock" in r2.stdout                     # refuses to run without a real AI


def test_topic_only_decks_get_no_invented_sources_or_names(tmp_path):
    from app.generator import guard_facts
    from app.models import Chart, ChartSeries, Item
    from app import quality
    d = Deck(title="Acme pitch", slides=[
        Slide(layout="title", title="A long sentence instead of the title"),
        Slide(layout="chart", title="Traction", chart=Chart(categories=["Q1", "Q2"], series=[ChartSeries(values=[1, 2])],
                                                           source="Internal data 2025")),
        Slide(layout="team", title="Team", items=[Item(title="Ali Khan", text="CEO"), Item(title="Sara", text="CTO")]),
        Slide(layout="closing", title="Thanks")])
    guard_facts(d, GenerateRequest(topic="Acme pitch with Sara as CTO"))
    assert d.slides[0].title == "Acme pitch" and d.slides[1].chart.source == ""
    assert [it.title for it in d.slides[2].items] == ["[Name]", "Sara"] and d.from_source is False
    q = quality.report(d, tmp_path, tmp_path)
    assert any(i["kind"] == "example_figures" and i["slide"] == 2 for i in q["issues"])
    d2 = Deck(title="x", slides=[Slide(layout="chart", title="c", chart=Chart(categories=["a"], series=[ChartSeries(values=[1])], source="Report"))])
    guard_facts(d2, GenerateRequest(source_text="Some document text"))
    assert d2.slides[0].chart.source == "Report" and d2.from_source


def test_prompts_ask_for_example_figures_and_short_urdu_text():
    from app import prompts
    ol = {"title": "t", "slides": [{"title": "a", "layout": "stats", "points": []}]}
    p = prompts.slides_prompt(ol, [0], "ur", "professional", "normal", "", "")
    assert "example values" in p and "at most 9 words" in p
    p2 = prompts.slides_prompt(ol, [0], "en", "professional", "normal", "a real document", "")
    assert "example values" not in p2 and "at most 12 words" in p2


def test_outline_without_cover_gets_one_and_keeps_count(settings, monkeypatch):
    p = MockProvider(settings)
    plan = {"title": "Rooftop Solar", "slides": [{"title": "Rooftop Solar", "layout": "agenda", "points": ["a"]},
            {"title": "Stats", "layout": "stats", "points": ["b"]}, {"title": "More", "layout": "bullets", "points": ["c"]},
            {"title": "Thanks", "layout": "closing", "points": []}]}
    monkeypatch.setattr(p, "json", lambda *a, **k: (plan, llm.Usage()))
    ol, _ = make_outline(GenerateRequest(topic="x", slides=4), p)
    assert [s.layout for s in ol.slides] == ["title", "agenda", "stats", "closing"]
    assert ol.slides[1].title == "Agenda"


def test_long_closing_subtitle_moves_to_notes():
    d = normalize(Deck(title="t", slides=[Slide(layout="title", title="t"), Slide(layout="bullets", title="b", bullets=["x"]),
                  Slide(layout="closing", title="Go", subtitle="Step one is this. " + "word " * 40)]))
    last = d.slides[-1]
    assert last.subtitle == "Step one is this." and "word word" in last.notes
