from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn

from app.models import Chart, ChartSeries, Deck, ImageRef, Item, Slide
from app.render_pptx import render_pptx
from app.themes import THEMES
from tests.conftest import jpeg_bytes


def all_layouts(img_path: str, urdu=False):
    t = (lambda en, ur: ur if urdu else en)
    img = ImageRef(path=img_path, title="Pic", creator="A", license="CC BY 4.0", landing_url="https://x.example/p")
    return [
        Slide(layout="title", title=t("Solar for shops", "دکانوں کے لیے شمسی توانائی"), subtitle="2026", image=img),
        Slide(layout="agenda", title="Agenda", bullets=["One", "Two", "Three", "Four", "Five", "Six"]),
        Slide(layout="section", title="Part one", subtitle="Why"),
        Slide(layout="bullets", title=t("Savings", "بچت"), bullets=[t("Bills fall by half", "بل آدھے ہو جاتے ہیں")] * 4, icon="money"),
        Slide(layout="bullets_image", title="How", bullets=["a", "b"], image=img),
        Slide(layout="bullets_image", title="No image falls back", bullets=["a", "b"]),
        Slide(layout="image_full", title="Rooftops", subtitle="Lahore", image=img),
        Slide(layout="two_column", title="Options", items=[Item(title="A", text="x\ny"), Item(title="B", text="z")]),
        Slide(layout="comparison", title="Compare", left=Item(title="Pros"), right=Item(title="Cons"),
              left_bullets=["p1", "p2"], right_bullets=["c1"]),
        Slide(layout="icon_grid", title="Grid", items=[Item(title=f"T{i}", text="text", icon="shield") for i in range(5)]),
        Slide(layout="stats", title="Numbers", items=[Item(value="50%", title="Lower bills"), Item(value="25 yrs", title="Life")]),
        Slide(layout="process", title="Steps", items=[Item(title=f"S{i}", text="do") for i in range(4)]),
        Slide(layout="timeline", title="History", items=[Item(value=str(2020 + i), title=f"E{i}") for i in range(4)]),
        Slide(layout="quote", title="q", quote="Act now.", quote_author="Someone"),
        Slide(layout="table", title="Table", table=[["Size", "Cost"], ["5 kW", "900,000"], ["10 kW", "1,700,000"]]),
        Slide(layout="chart", title="Chart", chart=Chart(type="column", categories=["Jan", "Feb"],
              series=[ChartSeries(name="Bill", values=[10, 5])]), bullets=["Down"]),
        Slide(layout="chart", title="Pie", chart=Chart(type="pie", categories=["A", "B"],
              series=[ChartSeries(name="S", values=[60, 40])], unit="%", source="Survey")),
        Slide(layout="closing", title=t("Thank you", "شکریہ"), subtitle="hello@radixyn.com"),
    ]


def _render(tmp_path, theme="radixyn", lang="en", watermark=False):
    (tmp_path / "pic.jpg").write_bytes(jpeg_bytes())
    slides = all_layouts("pic.jpg", urdu=lang == "ur")
    for s in slides:
        s.notes = f"Notes for {s.title}"
    deck = Deck(id="abc", title="Deck", theme=theme, language=lang, slides=slides, watermark=watermark)
    out = render_pptx(deck, tmp_path, tmp_path / "cache", tmp_path / "out.pptx")
    return deck, Presentation(str(out))


def test_every_layout_renders_one_slide_each_plus_credits(tmp_path):
    deck, prs = _render(tmp_path)
    assert len(prs.slides) == len(deck.slides) + 1  # + image credits slide
    assert abs(prs.slide_width / prs.slide_height - 16 / 9) < 0.01
    last = prs.slides[-1]
    text = " ".join(sh.text_frame.text for sh in last.shapes if sh.has_text_frame)
    assert "Image credits" in text and "CC BY 4.0" in text
    assert text.count("Pic") == 1  # the same picture is credited once


def test_notes_charts_tables_are_native(tmp_path):
    deck, prs = _render(tmp_path)
    for s, src in zip(prs.slides, deck.slides):
        assert s.notes_slide.notes_text_frame.text.startswith(f"Notes for {src.title}")
    charts = [sh for s in prs.slides for sh in s.shapes if sh.has_chart]
    tables = [sh for s in prs.slides for sh in s.shapes if sh.has_table]
    assert len(charts) == 2 and len(tables) == 1
    assert charts[0].chart.plots[0].categories[0] == "Jan"


def test_cc_by_image_notes_carry_credit(tmp_path):
    deck, prs = _render(tmp_path)
    notes = prs.slides[0].notes_slide.notes_text_frame.text
    assert "CC BY 4.0" in notes and "https://x.example/p" in notes


def test_urdu_paragraphs_are_rtl_and_english_ones_are_not(tmp_path):
    deck, prs = _render(tmp_path, theme="sabz", lang="ur")
    rtl_urdu, rtl_english = 0, 0
    for s in prs.slides:
        for sh in s.shapes:
            if not sh.has_text_frame:
                continue
            for p in sh.text_frame.paragraphs:
                txt = "".join(r.text for r in p.runs)
                if not txt.strip():
                    continue
                pPr = p._p.find(qn("a:pPr"))
                rtl = pPr is not None and pPr.get("rtl") == "1"
                if any("\u0600" <= c <= "\u06ff" for c in txt):
                    rtl_urdu += rtl
                    cs = p.runs[0]._r.find(qn("a:rPr")).find(qn("a:cs"))
                    assert cs is not None and cs.get("typeface") == "Urdu Typesetting"
                else:
                    rtl_english += rtl
    assert rtl_urdu >= 4 and rtl_english == 0


def test_text_never_overflows_its_box_estimate(tmp_path):
    from app.textfit import fit
    long = ["This is a long bullet point that would overflow if we never shrank the text at all"] * 8
    size = fit(long, "Calibri", 7, 3, 28, 10)
    assert 10 <= size < 20


def test_watermark_and_all_themes(tmp_path):
    for key in THEMES:
        d = tmp_path / key
        d.mkdir()
        deck, prs = _render(d, theme=key, watermark=True)
        texts = [sh.text_frame.text for sh in prs.slides[3].shapes if sh.has_text_frame]
        assert any("Made with Radixyn Slides" in t for t in texts)


def test_icon_aliases_point_at_real_icons():
    from app.icons import ALIASES, _data
    nodes, _ = _data()
    assert {k: v for k, v in ALIASES.items() if v not in nodes} == {}


def test_env_file_comments_and_quotes(tmp_path, monkeypatch):
    from app.config import _load_dotenv
    for k in ("RS_T1", "RS_T2", "RS_T3", "RS_T4"):
        monkeypatch.delenv(k, raising=False)
    f = tmp_path / ".env"
    f.write_text('RS_T1=abc   # a comment\nRS_T2=   # only a comment\nRS_T3="x # y"\nRS_T4=a#b\n', encoding="utf-8")
    _load_dotenv(f)
    import os
    assert (os.environ["RS_T1"], os.environ["RS_T2"], os.environ["RS_T3"], os.environ["RS_T4"]) == ("abc", "", "x # y", "a#b")


def test_icons_work_without_cairo(tmp_path, monkeypatch):
    import builtins
    from app import icons
    real = builtins.__import__

    def no_cairo(name, *a, **k):
        if name == "cairosvg":
            raise OSError("no library called cairo was found")
        return real(name, *a, **k)
    monkeypatch.setattr(builtins, "__import__", no_cairo)
    p = icons.icon_png("shield", "14B8A6", tmp_path)
    from PIL import Image
    assert Image.open(p).size == (256, 256)
