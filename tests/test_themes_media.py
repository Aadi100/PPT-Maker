"""Theme engine (thousands of themes), more picture libraries and short video clips."""
import itertools

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation

from app import images as img_mod
from app import themegen
from app import videos as vid_mod
from app.models import Deck, GenerateRequest, Slide
from app.render_pptx import render_pptx
from app.themes import get_theme, is_theme

from .conftest import jpeg_bytes
from .test_render import _render

MP4 = b"\x00\x00\x00\x18ftypmp42\x00\x00\x00\x00mp42isom" + b"\x00" * 4000


class Resp:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_more_than_a_thousand_readable_themes():
    p = themegen.presets()
    assert len(p) >= 1000
    assert len({d["key"] for d in p}) == len(p)
    for d in p:
        assert themegen.contrast(d["text"], d["bg"]) >= 7
        assert themegen.contrast(d["muted"], d["bg"]) >= 4.5
        assert themegen.contrast(d["primary"], d["bg"]) >= 3
        assert is_theme(d["key"])
    assert themegen.options()["combinations"] > 100_000


def test_keys_parse_and_bad_keys_fall_back():
    t = get_theme("g-sabz-d-classic-frame-gradient-shadow")
    assert t.dark and t.heading_font == "Cambria" and t.style == "frame" and t.bg_style == "gradient"
    c = themegen.from_brand("#E11D48")
    key = themegen.custom_key(c, "swiss", "edge", "glow", "outline")
    t2 = get_theme(key)
    assert t2.body_font == "Arial" and t2.cards == "outline" and t2.primary == c.primary
    for bad in ["g-nope-l-clean-bar", "g-sabz-l-clean-wobble", "x-ZZZZZZ-l-clean-bar-solid-soft", "", "radix"]:
        assert not is_theme(bad)
        assert get_theme(bad).key == "radixyn"


def test_describe_finds_matching_colours_including_urdu_words():
    hits = themegen.describe("dark green luxury")
    assert hits and all(h["dark"] for h in hits)
    assert hits[0]["family"] == "green"
    assert themegen.describe("سبز")[0]["family"] == "green"
    assert themegen.describe("pink pastel kids")[0]["family"] == "pink"


def test_colours_from_a_logo():
    import io

    from PIL import Image
    im = Image.new("RGB", (120, 120), "white")
    im.paste((200, 30, 60), (0, 0, 70, 70))
    im.paste((20, 100, 200), (70, 70, 120, 120))
    b = io.BytesIO()
    im.save(b, "PNG")
    cols = themegen.colors_from_image(b.getvalue())
    assert len(cols) == 2 and cols[0].startswith(("C", "D", "B"))


@pytest.mark.parametrize("style,bg,cards", list(zip(themegen.STYLES, itertools.cycle(themegen.BACKGROUNDS),
                                                    itertools.cycle(themegen.CARDS))))
def test_every_style_background_and_card_renders(tmp_path, style, bg, cards):
    for mode in ("l", "d"):
        d = tmp_path / mode
        d.mkdir()
        deck, prs = _render(d, theme=f"g-ocean-{mode}-geometric-{style}-{bg}-{cards}")
        assert len(prs.slides) == len(deck.slides) + 1


def test_wikimedia_keeps_only_free_licences(monkeypatch):
    def page(i, lic, w=2000, h=1200, mime="image/jpeg"):
        return {"index": i, "title": f"File:Pic {i}.jpg", "imageinfo": [{
            "mime": mime, "width": w, "height": h, "thumburl": f"https://upload.example/{i}.jpg",
            "descriptionurl": f"https://commons.example/{i}",
            "extmetadata": {"LicenseShortName": {"value": lic}, "Artist": {"value": "<a href='x'>Ayesha</a>"}}}]}
    data = {"query": {"pages": {"1": page(1, "CC BY-SA 4.0"), "2": page(2, "CC BY 4.0"), "3": page(3, "CC0"),
                                "4": page(4, "Public domain"), "5": page(5, "CC BY 2.0", w=600),
                                "6": page(6, "CC BY-NC 2.0")}}}
    monkeypatch.setattr(img_mod.httpx, "get", lambda *a, **k: Resp(data))
    got = img_mod.WikimediaSource().search("water", 10)
    assert [r.license for r in got] == ["CC BY 4.0", "CC0", "Public Domain"]
    assert got[0].creator == "Ayesha" and got[0].credit


def test_auto_source_skips_a_failing_library():
    class Broken(img_mod.ImageSource):
        name = "broken"

        def search(self, q, n=5):
            raise RuntimeError("down")

    class Good(img_mod.ImageSource):
        name = "good"

        def search(self, q, n=5):
            return [img_mod.ImageRef(url=f"https://x/{i}.jpg") for i in range(n)]

    m = img_mod.MultiSource([Broken(), Good()])
    assert len(m.search("q", 3)) == 3 and m.name == "broken+good"


def test_default_source_uses_keyed_libraries_first(settings, monkeypatch):
    s = settings.__class__(**{**settings.__dict__, "image_source": "auto", "pixabay_key": "k"})
    src = img_mod.get_source(s)
    assert [x.name for x in src.sources] == ["pixabay", "openverse", "wikimedia"]
    assert vid_mod.get_video_source(s).name == "pixabay"
    assert vid_mod.get_video_source(settings).name == "none"   # no key: photos only


def test_pexels_video_search_picks_a_small_landscape_mp4(monkeypatch):
    data = {"videos": [
        {"duration": 90, "video_files": [{"link": "https://v/long.mp4", "file_type": "video/mp4", "width": 1280,
                                          "height": 720}]},
        {"duration": 12, "image": "https://v/poster.jpg", "url": "https://pexels/v/1", "user": {"name": "Bilal"},
         "video_files": [{"link": "https://v/4k.mp4", "file_type": "video/mp4", "width": 3840, "height": 2160},
                         {"link": "https://v/hd.mp4", "file_type": "video/mp4", "width": 1280, "height": 720},
                         {"link": "https://v/tall.mp4", "file_type": "video/mp4", "width": 720, "height": 1280}]}]}
    monkeypatch.setattr(vid_mod.httpx, "get", lambda *a, **k: Resp(data))
    got = vid_mod.PexelsVideos("k").search("river")
    assert len(got) == 1 and got[0]["file"] == "https://v/hd.mp4" and got[0]["creator"] == "Bilal"


class FakeVideos(vid_mod.VideoSource):
    name = "fakevid"

    def search(self, query, n=4):
        return [{"file": f"https://v/{query.replace(' ', '_')}/{i}.mp4", "poster": "https://v/p.jpg", "duration": 9,
                 "creator": "Sana", "license": "Pexels License", "landing_url": "https://pexels/v"} for i in range(2)]


def test_videos_are_embedded_with_a_poster(tmp_path, monkeypatch, settings):
    monkeypatch.setattr(vid_mod, "download_video", lambda url, timeout=60.0: MP4)
    monkeypatch.setattr(vid_mod, "download", lambda url, timeout=20.0: jpeg_bytes())
    from app.generator import build_deck
    from app.llm import MockProvider
    req = GenerateRequest(topic="Clean water for villages", slides=8, images=False)
    deck, _ = build_deck(req, MockProvider(settings), img_mod.ImageSource(), tmp_path, video_source=FakeVideos(),
                         max_videos=2)
    clips = [s for s in deck.slides if s.video]
    assert 1 <= len(clips) <= 2
    assert len({s.video.url for s in clips}) == len(clips)
    out = render_pptx(deck, tmp_path, tmp_path / "cache", tmp_path / "v.pptx")
    prs = Presentation(str(out))
    xml = "".join(s._element.xml for s in prs.slides)
    assert xml.count("a:videoFile") == len(clips)
    assert any("Sana" in sh.text_frame.text for sh in prs.slides[-1].shapes if sh.has_text_frame)


def test_no_video_when_turned_off(tmp_path, monkeypatch, settings):
    from app.generator import build_deck
    from app.llm import MockProvider
    req = GenerateRequest(topic="Clean water", slides=6, images=False, videos=False)
    deck, _ = build_deck(req, MockProvider(settings), img_mod.ImageSource(), tmp_path, video_source=FakeVideos(),
                         max_videos=2)
    assert not any(s.video for s in deck.slides)


def test_theme_gallery_api(settings):
    from app.main import create_app
    c = TestClient(create_app(settings))
    j = c.get("/api/themes/gallery").json()            # designed templates only, art ones first
    assert j["total"] >= 45 and j["items"][0]["art"] and all(t["preview"] for t in j["items"])
    assert c.get("/api/themes/gallery", params={"q": "neon"}).json()["total"] >= 2
    j = c.get("/api/themes/gallery", params={"kind": "colors"}).json()
    assert j["total"] >= 1000 and len(j["items"]) == 60
    j = c.get("/api/themes/gallery", params={"kind": "colors", "mode": "dark", "family": "green", "limit": 120}).json()
    assert j["total"] > 20 and all(t["dark"] and t["family"] == "green" for t in j["items"])
    assert c.get("/api/themes/gallery", params={"kind": "colors", "q": "neela modern"}).json()["items"][0]["family"] == "blue"
    t = c.post("/api/themes/custom", json={"primary": "#0F766E", "style": "dots"}).json()
    assert t["key"].startswith("x-") and c.get("/api/themes/info", params={"key": t["key"]}).status_code == 200
    assert c.post("/api/themes/custom", json={"primary": "blue"}).status_code == 400


def test_repeated_layouts_get_different_looks(tmp_path):
    from app.models import Item
    b = ["One point here", "Two points here", "Three points here"]
    deck = Deck(id="v", title="Looks", theme="radixyn", slides=[
        Slide(layout="bullets", title="A", bullets=b), Slide(layout="bullets", title="B", bullets=b),
        Slide(layout="bullets", title="C", bullets=b),
        Slide(layout="stats", title="D", items=[Item(value="1", title="x"), Item(value="2", title="y")]),
        Slide(layout="stats", title="E", items=[Item(value="1", title="x"), Item(value="2", title="y")]),
        Slide(layout="icon_grid", title="F", items=[Item(title="a"), Item(title="b"), Item(title="c")]),
        Slide(layout="icon_grid", title="G", items=[Item(title="a"), Item(title="b"), Item(title="c")], variant=0)])
    prs = Presentation(str(render_pptx(deck, tmp_path, tmp_path / "c", tmp_path / "v.pptx")))
    shapes = [len(s.shapes) for s in prs.slides]
    assert len(set(shapes[0:3])) == 3            # three different bullet looks
    assert shapes[3] != shapes[4]                # two stats looks
    assert shapes[5] == shapes[6]                # variant 0 pinned: same look as the first grid


def test_auto_theme_follows_the_topic():
    def family(topic):
        k = themegen.auto_pick(topic, "", "professional")
        return themegen.SIGNATURE_MOODS[k][0] if k in themegen.SIGNATURE_MOODS else themegen.SEED[k.split("-")[1]][2]
    assert family("Starting a home bakery in Lahore") in ("yellow", "orange", "brown", "red", "pink")
    assert family("Clean water for villages in Sindh") in ("green", "teal")
    assert themegen.auto_pick("Same topic") == themegen.auto_pick("Same topic")
    assert is_theme(themegen.auto_pick("anything at all"))


def test_auto_theme_through_the_api(settings):
    from app.main import create_app
    c = TestClient(create_app(settings))
    from .test_api import H
    r = c.post("/api/outline", json={"topic": "Class 8 photosynthesis lesson", "theme": "auto"}, headers=H)
    assert r.status_code == 200


def test_steps_timeline_and_comparison_have_two_looks(tmp_path):
    from app.models import Item
    P = [Item(title=f"Step {i}", text="Do it") for i in range(4)]
    T = [Item(value=str(2024 + i), title=f"Event {i}", text="Note") for i in range(4)]
    cmp = dict(left=Item(title="Before"), right=Item(title="After"), left_bullets=["a", "b"], right_bullets=["c", "d"])
    deck = Deck(id="v", title="Looks", theme="radixyn", slides=[
        Slide(layout="process", title="P", items=P), Slide(layout="process", title="P", items=P),
        Slide(layout="timeline", title="T", items=T), Slide(layout="timeline", title="T", items=T),
        Slide(layout="comparison", title="C", **cmp), Slide(layout="comparison", title="C", **cmp)])
    for lang in ("en", "ur"):
        deck.language = lang
        d = tmp_path / lang
        d.mkdir()
        prs = Presentation(str(render_pptx(deck, d, d / "c", d / "v.pptx")))
        xml = [s._element.xml for s in prs.slides]
        assert 'prst="chevron"' not in xml[0] and 'prst="chevron"' in xml[1]
        assert len(prs.slides[2].shapes) != len(prs.slides[3].shapes)
        assert len(prs.slides[4].shapes) != len(prs.slides[5].shapes)


def test_art_templates_render(tmp_path):
    """Every art template draws its cover, agenda, section and content slides without errors."""
    from app.models import Deck, Item, Slide
    from app.render_pptx import render_pptx
    from app.themes import SHOWCASE
    kinds = set()
    for t in SHOWCASE:
        kinds.add(t.art)
        deck = Deck(id="t", title="Clean water", subtitle="A plan", author="Radixyn", theme=t.key, slides=[
            Slide(layout="title", title="Clean water for every village"),
            Slide(layout="agenda", title="Agenda", bullets=["One", "Two", "Three"]),
            Slide(layout="section", title="Part two"),
            Slide(layout="stats", title="Results", items=[Item(value="63%", title="Less illness")]),
            Slide(layout="title", title="Thank you")])
        out = render_pptx(deck, tmp_path, tmp_path / "cache", tmp_path / f"{t.key}.pptx")
        assert out.exists() and out.stat().st_size > 10_000
    assert {"orb", "network", "waves", "neon", "slant", "frame", "confetti", "mesh", "layers", "rings",
            "halftone", "glass", "bands", "grid"} <= kinds
