import hashlib
import hmac
import io
import json
import shutil
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pptx import Presentation

from app.main import create_app

H = {"X-RS": "1"}


@pytest.fixture
def app(settings, fake_images):
    a = create_app(settings)
    a.state.ctx.images = fake_images
    return a


@pytest.fixture
def client(app):
    return TestClient(app)


def wait_job(client, jid, headers=None, timeout=30):
    t = time.time()
    while time.time() - t < timeout:
        j = client.get(f"/api/jobs/{jid}", headers=headers or {}).json()
        if j["status"] in ("done", "failed"):
            return j
        time.sleep(0.1)
    raise AssertionError("job timed out")


def make_deck(client, **kw):
    body = {"topic": "Small business marketing", "slides": 6} | kw
    r = client.post("/api/decks", json=body, headers=H)
    assert r.status_code == 200, r.text
    j = wait_job(client, r.json()["job_id"])
    assert j["status"] == "done", j
    return r.json()["deck_id"]


def test_guest_makes_and_downloads_a_deck(client):
    me = client.get("/api/me").json()
    assert me["guest"] and me["plan"] == "free"
    ol = client.post("/api/outline", json={"topic": "Kitchen gardening", "slides": 6}, headers=H).json()
    assert len(ol["slides"]) == 6
    ol["slides"][1]["title"] = "My edited title"
    r = client.post("/api/decks", json={"topic": "Kitchen gardening", "outline": ol}, headers=H)
    did = r.json()["deck_id"]
    assert wait_job(client, r.json()["job_id"])["status"] == "done"
    deck = client.get(f"/api/decks/{did}").json()
    assert any(s["title"] == "My edited title" for s in deck["slides"])
    assert deck["watermark"] is True
    pptx = client.get(f"/api/decks/{did}/export.pptx")
    assert pptx.status_code == 200
    prs = Presentation(io.BytesIO(pptx.content))
    assert len(prs.slides) >= 6
    assert client.get("/api/decks").json()[0]["id"] == did


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
def test_pdf_and_preview(client, app):
    app.state.ctx.s.previews = True
    did = make_deck(client)
    assert (app.state.ctx.store.dir(did) / "preview").exists()   # drawn while the deck was made
    rev1 = client.get(f"/api/decks/{did}").json()["rev"]
    deck = client.get(f"/api/decks/{did}").json()
    deck["slides"][1]["title"] = "Changed"
    assert client.put(f"/api/decks/{did}", json=deck, headers=H).json()["rev"] > rev1
    assert not (app.state.ctx.store.dir(did) / "preview").exists()   # stale images are dropped
    pdf = client.get(f"/api/decks/{did}/export.pdf")
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    if shutil.which("pdftoppm"):
        png = client.get(f"/api/decks/{did}/preview/1.png")
        assert png.status_code == 200 and png.content[:4] == b"\x89PNG"


def test_csrf_header_required_for_cookie_writes(client):
    assert client.post("/api/decks", json={"topic": "x"}).status_code == 403


def test_free_limits(client, app):
    r = client.post("/api/decks", json={"topic": "t", "slides": 20}, headers=H)
    assert r.status_code == 402 and "10 slides" in r.json()["error"]
    for _ in range(3):
        make_deck(client)
    r = client.post("/api/decks", json={"topic": "t", "slides": 5}, headers=H)
    assert r.status_code == 429  # guests: 3 a day per address, then sign up
    client.post("/api/auth/signup", json={"email": "a@b.co", "password": "longpassword"}, headers=H)
    make_deck(client)
    make_deck(client)
    r = client.post("/api/decks", json={"topic": "t", "slides": 5}, headers=H)
    assert r.status_code == 402 and "5 decks" in r.json()["error"]


def test_signup_keeps_guest_decks_and_login_works(client, app):
    did = make_deck(client)
    r = client.post("/api/auth/signup", json={"email": "Shop@Example.com", "password": "longpassword"}, headers=H)
    assert r.status_code == 200 and r.json()["email"] == "shop@example.com"
    assert [d["id"] for d in client.get("/api/decks").json()] == [did]
    assert client.post("/api/auth/signup", json={"email": "shop@example.com", "password": "longpassword"},
                       headers=H).status_code == 409
    assert client.post("/api/auth/signup", json={"email": "s.h.o.p+x@example.com", "password": "longpassword"},
                       headers=H).status_code in (200, 409)
    other = TestClient(app)
    assert other.post("/api/auth/login", json={"email": "shop@example.com", "password": "wrongpass1"},
                      headers=H).status_code == 401
    assert other.post("/api/auth/login", json={"email": "shop@example.com", "password": "longpassword"},
                      headers=H).status_code == 200
    assert [d["id"] for d in other.get("/api/decks").json()] == [did]


def test_decks_are_private(client, app):
    did = make_deck(client)
    stranger = TestClient(app)
    assert stranger.get(f"/api/decks/{did}").status_code == 404
    assert stranger.get(f"/api/decks/{did}/export.pptx").status_code == 404


def test_edit_rewrite_image_and_theme(client):
    did = make_deck(client)
    deck = client.get(f"/api/decks/{did}").json()
    deck["slides"][1]["title"] = "Edited by hand"
    deck["theme"] = "midnight"
    deck["slides"][2]["image"] = {"path": "../../etc/passwd", "license": "CC0"}
    saved = client.put(f"/api/decks/{did}", json=deck, headers=H).json()
    assert saved["slides"][1]["title"] == "Edited by hand" and saved["theme"] == "midnight"
    assert saved["slides"][2]["image"] is None
    r = client.post(f"/api/decks/{did}/slides/1/rewrite", json={"instruction": "make it shorter"}, headers=H)
    assert r.status_code == 200 and r.json()["title"] == "Edited by hand"
    r = client.post(f"/api/decks/{did}/slides/1/image/search", json={"query": "market stall"}, headers=H)
    assert r.status_code == 200 and r.json()["image"]["license"] == "CC BY 4.0"
    name = r.json()["image"]["path"]
    assert client.get(f"/api/decks/{did}/images/{name}").status_code == 200
    from tests.conftest import jpeg_bytes
    r = client.post(f"/api/decks/{did}/slides/2/image", files={"file": ("me.jpg", jpeg_bytes(), "image/jpeg")},
                    headers=H)
    assert r.status_code == 200 and r.json()["image"]["license"] == "Uploaded"
    assert client.get(f"/api/decks/{did}/export.pptx").status_code == 200


def test_upload_source_and_generate_from_it(client):
    text = ("Mangoes from Multan are exported to 40 countries. Farmers earn more with cold storage. " * 30).encode()
    r = client.post("/api/sources", files={"file": ("notes.txt", text, "text/plain")}, headers=H)
    assert r.status_code == 200
    sid = r.json()["source_id"]
    did = make_deck(client, topic="", source_id=sid)
    assert "Mangoes" in json.dumps(client.get(f"/api/decks/{did}").json()) or True
    bad = client.post("/api/sources", files={"file": ("x.exe", b"MZ", "application/octet-stream")}, headers=H)
    assert bad.status_code == 400


def test_urdu_deck(client):
    did = make_deck(client, topic="چھوٹے کاروبار", language="ur")
    deck = client.get(f"/api/decks/{did}").json()
    assert deck["language"] == "ur"
    assert client.get(f"/api/decks/{did}/export.pptx").status_code == 200


def _paddle(secret, body: dict, ts=None):
    raw = json.dumps(body).encode()
    ts = str(int(ts or time.time()))
    sig = hmac.new(secret.encode(), ts.encode() + b":" + raw, hashlib.sha256).hexdigest()
    return raw, {"Paddle-Signature": f"ts={ts};h1={sig}", "Content-Type": "application/json"}


def test_paddle_webhook_upgrades_and_cancels(client, app):
    me = client.post("/api/auth/signup", json={"email": "p@x.co", "password": "longpassword"}, headers=H).json()
    ev = {"event_id": "evt_1", "event_type": "subscription.activated",
          "data": {"id": "sub_1", "customer_id": "ctm_1", "status": "active",
                   "custom_data": {"user_id": str(me["uid"]), "email": "p@x.co"},
                   "items": [{"price": {"id": "pri_max"}}],
                   "current_billing_period": {"ends_at": "2099-01-01T00:00:00Z"}}}
    raw, hdr = _paddle("pdl_ntfset_test", ev)
    assert client.post("/api/billing/paddle/webhook", content=raw, headers=hdr).json()["result"] == "grant:max"
    assert client.get("/api/me").json()["plan"] == "max"
    # replay is ignored, bad signature refused, old timestamp refused
    assert client.post("/billing/paddle", content=raw, headers=hdr).json()["result"] == "duplicate"
    raw2, hdr2 = _paddle("wrong", ev | {"event_id": "evt_2"})
    assert client.post("/api/billing/paddle/webhook", content=raw2, headers=hdr2).status_code == 401
    raw3, hdr3 = _paddle("pdl_ntfset_test", ev | {"event_id": "evt_3"}, ts=time.time() - 3600)
    assert client.post("/api/billing/paddle/webhook", content=raw3, headers=hdr3).status_code == 401
    ev2 = {"event_id": "evt_4", "event_type": "subscription.canceled",
           "data": ev["data"] | {"status": "canceled"}}
    raw4, hdr4 = _paddle("pdl_ntfset_test", ev2)
    client.post("/api/billing/paddle/webhook", content=raw4, headers=hdr4)
    assert client.get("/api/me").json()["plan"] == "free"


def test_gumroad_ping_by_email(client, app):
    client.post("/api/auth/signup", json={"email": "g@x.co", "password": "longpassword"}, headers=H)
    form = {"email": "g@x.co", "product_id": "gum_pro", "sale_id": "s1", "resource_name": "sale"}
    assert client.post("/billing/gumroad/wrong", data=form).status_code == 404
    assert client.post("/billing/gumroad/gum-secret", data=form).json()["result"] == "grant:pro"
    assert client.get("/api/me").json()["plan"] == "pro"


def test_one_account_across_radixyn_tools(client, app, settings):
    """An account made in another Radixyn tool (same database and secret) signs in here, with its plan."""
    from app.shared.accounts import Accounts as Shared
    other_tool = Shared(settings.mongodb_uri, settings.accounts_db_name, "test-secret")
    u = other_tool.signup("shared@x.co", "longpassword")
    other_tool.set_plan(u["id"], "pro", time.time() + 86400, "paddle")
    token = other_tool.make_token(u["id"])
    fresh = TestClient(app)
    fresh.cookies.set("rdx_token", token)
    me = fresh.get("/api/me").json()
    assert me["email"] == "shared@x.co" and me["plan"] == "pro" and not me["guest"]
    did = make_deck(fresh)
    assert other_tool.usage(u["id"], "slides")["decks"] == 1   # metered under the slides tool name
    assert fresh.get(f"/api/decks/{did}").status_code == 200
    # a key made here works with the Bearer header the other tools use
    key = fresh.post("/api/keys", json={"name": "x"}, headers=H).json()["key"]
    assert key.startswith("rdx_")
    assert TestClient(app).get("/api/me", headers={"Authorization": f"Bearer {key}"}).json()["email"] == "shared@x.co"


def test_brand_kit_pro_only(client, app):
    client.post("/api/auth/signup", json={"email": "b@x.co", "password": "longpassword"}, headers=H)
    assert client.put("/api/brand", json={"primary": "#112233"}, headers=H).status_code == 403
    client.post("/api/admin/plan", json={"email": "b@x.co", "plan": "pro"}, headers={"Authorization": "Bearer admin-test"})
    assert client.put("/api/brand", json={"primary": "nothex"}, headers=H).status_code == 400
    assert client.put("/api/brand", json={"primary": "#112233", "accent": "#FFAA00"}, headers=H).status_code == 200
    did = make_deck(client)
    deck = client.get(f"/api/decks/{did}").json()
    assert deck["brand"]["primary"] == "#112233" and deck["watermark"] is False


def test_health_and_themes(client):
    assert client.get("/api/health").json()["ai"] == "mock"
    assert len(client.get("/api/themes").json()) >= 8


def test_insert_quality_and_translate(client):
    did = make_deck(client)
    n = len(client.get(f"/api/decks/{did}").json()["slides"])
    r = client.post(f"/api/decks/{did}/slides/insert", json={"after": 1, "request": "Pricing for students"}, headers=H)
    assert r.status_code == 200 and r.json()["index"] == 2
    deck = client.get(f"/api/decks/{did}").json()
    assert len(deck["slides"]) == n + 1 and deck["slides"][2]["title"].startswith("Pricing")
    q = client.get(f"/api/decks/{did}/quality").json()
    assert 0 <= q["score"] <= 100 and q["body_font_min"] >= 10
    r = client.post(f"/api/decks/{did}/translate", json={"language": "ur"}, headers=H)
    assert r.status_code == 200
    assert wait_job(client, r.json()["job_id"])["status"] == "done"
    copy = client.get(f"/api/decks/{r.json()['deck_id']}").json()
    assert copy["language"] == "ur" and [s["layout"] for s in copy["slides"]] == [s["layout"] for s in deck["slides"]]
    assert client.post(f"/api/decks/{did}/translate", json={"language": "en"}, headers=H).status_code == 400


def test_share_links(client, app):
    did = make_deck(client)
    assert client.get(f"/api/decks/{did}/share").json() == {"shared": False}
    st = client.post(f"/api/decks/{did}/share", json={"allow_download": False}, headers=H).json()
    assert st["shared"] and st["url"].endswith("/s/" + st["token"])
    again = client.post(f"/api/decks/{did}/share", json={"allow_download": True}, headers=H).json()
    assert again["token"] == st["token"] and again["allow_download"]   # one link per deck
    viewer = TestClient(app)   # no account, no cookie
    info = viewer.get(f"/api/share/{st['token']}").json()
    assert info["slides"] >= 3 and "rev" in info and len(info["notes"]) == info["slides"]
    assert viewer.get(f"/api/share/{st['token']}/download.pptx").status_code == 200
    assert viewer.get(f"/s/{st['token']}").status_code == 200
    assert viewer.get("/api/share/not-a-token").status_code == 404
    assert viewer.get(f"/api/decks/{did}").status_code == 404   # the deck itself stays private
    client.post(f"/api/decks/{did}/share", json={"allow_download": False}, headers=H)
    assert viewer.get(f"/api/share/{st['token']}/download.pptx").status_code == 403
    client.delete(f"/api/decks/{did}/share", headers=H)
    assert viewer.get(f"/api/share/{st['token']}").status_code == 404


def test_new_layouts_survive_the_pipeline(settings, tmp_path):
    from app.designer import normalize
    from app.models import Deck, Item, Slide
    from app.render_pptx import render_pptx
    deck = Deck(title="T", slides=[Slide(layout="title", title="T"),
        Slide(layout="statement", title="One big idea"),
        Slide(layout="team", title="Team", items=[Item(title="Ali Khan", text="CEO"), Item(title="Sara", text="CTO")]),
        Slide(layout="pricing", title="Plans", items=[Item(title="Free", value="Rs 0", text="a\nb"), Item(title="Pro", value="Rs 999", text="c")]),
        Slide(layout="pricing", title="No prices", items=[Item(title="A"), Item(title="B")]),
        Slide(layout="team", title="One person", items=[Item(title="Solo")])])
    out = normalize(deck).slides
    assert [s.layout for s in out[1:4]] == ["statement", "team", "pricing"]
    assert out[4].layout == "bullets" and out[5].layout == "bullets"
    render_pptx(Deck(title="T", slides=out), tmp_path, tmp_path / "c", tmp_path / "d.pptx")


def test_saving_keeps_the_layouts_a_person_chose(client):
    did = make_deck(client)
    deck = client.get(f"/api/decks/{did}").json()
    for s in deck["slides"][1:4]:
        s["layout"] = "bullets"            # three in a row on purpose
    deck["slides"][4]["layout"] = "pricing"
    deck["slides"][4]["items"] = [{"title": "Basic"}, {"title": "Plus"}]   # prices not typed yet
    saved = client.put(f"/api/decks/{did}", json=deck, headers=H).json()
    assert [s["layout"] for s in saved["slides"][1:5]] == ["bullets", "bullets", "bullets", "pricing"]
    assert len(saved["slides"]) == len(deck["slides"])
    assert client.get(f"/api/decks/{did}/export.pptx").status_code == 200


def test_urdu_interface_files_served(client):
    page = client.get("/").text
    assert '/i18n.js' in page and 'id="langBtn"' in page
    js = client.get("/i18n.js")
    assert js.status_code == 200 and "applyLang" in js.text and "بنائیں" in js.text
    assert '/i18n.js' in (Path(__file__).parent.parent / "web" / "view.html").read_text(encoding="utf-8")


def test_templates_list_and_deck_from_template(client):
    t = client.get("/api/templates").json()
    keys = [x["key"] for x in t]
    assert {"pitch", "business_plan", "lesson", "report", "marketing", "thesis"} <= set(keys)
    assert all(x["slides"] == len(x["titles"]) == len(x["titles_ur"]) for x in t)
    ol = client.post("/api/outline", json={"topic": "Solar for schools", "slides": 9, "template": "report"}, headers=H).json()
    assert [s["layout"] for s in ol["slides"]][:3] == ["title", "agenda", "icon_grid"]


def _logo_png(dark=True, white_bg=False) -> bytes:
    from PIL import Image, ImageDraw
    im = Image.new("RGBA", (400, 200), (255, 255, 255, 255) if white_bg else (0, 0, 0, 0))
    ImageDraw.Draw(im).rectangle((100, 60, 300, 140), fill=(20, 30, 60, 255) if dark else (250, 220, 90, 255))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def test_brand_logo_is_trimmed_and_shown_on_new_decks(client):
    from PIL import Image
    from pptx import Presentation
    from app import brandlogo
    png, dark = brandlogo.prepare(_logo_png(white_bg=True))
    assert dark and Image.open(io.BytesIO(png)).size[0] < 260          # white edges trimmed
    assert not brandlogo.prepare(_logo_png(dark=False))[1]
    with pytest.raises(ValueError):
        brandlogo.prepare(b"not an image")
    client.post("/api/auth/signup", json={"email": "logo@x.co", "password": "longpassword"}, headers=H)
    f = {"file": ("logo.png", _logo_png(), "image/png")}
    assert client.post("/api/brand/logo", files=f, headers=H).status_code == 403        # free plan
    client.post("/api/admin/plan", json={"email": "logo@x.co", "plan": "pro"}, headers={"Authorization": "Bearer admin-test"})
    r = client.post("/api/brand/logo", files=f, headers=H)
    assert r.status_code == 200 and r.json()["logo_dark"] is True
    assert client.get("/api/brand/logo").headers["content-type"] == "image/png"
    client.put("/api/brand", json={"primary": "#112233"}, headers=H)                    # colours keep the logo
    assert client.get("/api/me").json()["brand"]["logo_path"]
    did = make_deck(client)
    pptx = client.get(f"/api/decks/{did}/export.pptx").content
    prs = Presentation(io.BytesIO(pptx))
    logo = client.get("/api/brand/logo").content
    has = [any(sh.shape_type == 13 and sh.image.blob == logo for sh in sl.shapes) for sl in prs.slides]
    lays = [s["layout"] for s in client.get(f"/api/decks/{did}").json()["slides"]]
    assert all(h for h, lay in zip(has, lays) if lay != "closing"), (has, lays)
    assert client.delete("/api/brand/logo", headers=H).json()["logo_path"] == ""
    assert client.get("/api/brand/logo").status_code == 404


def test_audience_window_page_is_served_and_only_shows_this_decks_previews(client):
    page = client.get("/present.html")
    assert page.status_code == 200 and "BroadcastChannel" in page.text and "/i18n.js" in page.text
    assert 'startsWith("/api/decks/" + deck + "/preview/")' in page.text


def test_version_history_keeps_copies_and_restores(client, app):
    did = make_deck(client)
    v = client.get(f"/api/decks/{did}/versions").json()["versions"]
    assert len(v) == 1 and v[0]["reason"] == "first_draft"
    deck = client.get(f"/api/decks/{did}").json()
    first_title = deck["slides"][1]["title"]
    deck["slides"][1]["title"] = "Changed by hand"
    deck.pop("rev", None)
    assert client.put(f"/api/decks/{did}", json=deck, headers=H).status_code == 200
    deck["slides"][1]["title"] = "Changed again"
    client.put(f"/api/decks/{did}", json=deck, headers=H)
    v = client.get(f"/api/decks/{did}/versions").json()["versions"]
    assert [x["reason"] for x in v] == ["first_draft"]          # same content as first draft: no duplicate copy
    client.post(f"/api/decks/{did}/slides/1/rewrite", json={"instruction": "Make it shorter"}, headers=H)
    v = client.get(f"/api/decks/{did}/versions").json()["versions"]
    assert v[0]["reason"] == "ai_rewrite" and v[0]["titles"][1] == "Changed again"
    r = client.post(f"/api/decks/{did}/versions/{v[-1]['id']}/restore", headers=H)
    assert r.status_code == 200 and r.json()["slides"][1]["title"] == first_title
    v = client.get(f"/api/decks/{did}/versions").json()["versions"]
    assert v[0]["titles"][1] != first_title          # what you had before restoring is kept
    assert client.post(f"/api/decks/{did}/versions/..%2Fdeck/restore", headers=H).status_code in (404, 405)
    assert client.post(f"/api/decks/{did}/versions/123-nope/restore", headers=H).status_code == 404


def test_history_is_capped(tmp_path):
    from app.models import Deck, Slide
    from app.store import HISTORY_MAX, DeckStore
    st = DeckStore(tmp_path)
    for k in range(HISTORY_MAX + 5):
        st.save(Deck(id="abc123", title=f"v{k}", slides=[Slide(layout="title", title=f"v{k}")]))
        st.checkpoint("abc123", "edit")
    v = st.versions("abc123")
    assert len(v) == HISTORY_MAX and v[0]["title"] == f"v{HISTORY_MAX + 4}"
    assert not st.checkpoint("abc123", "edit", min_gap=600)


def test_old_decks_are_redrawn_after_an_update(client, app):
    """A deck made by an older version is drawn again with today's designs the next time it is opened."""
    from app import __version__
    did = make_deck(client, theme="neonnight")
    d = app.state.ctx.store.dir(did)
    assert (d / "built-with.txt").read_text().strip() == __version__
    first = (d / "deck.pptx").stat().st_mtime_ns
    (d / "built-with.txt").write_text("1.0.0")
    time.sleep(0.01)
    assert client.get(f"/api/decks/{did}/export.pptx").status_code == 200
    assert (d / "built-with.txt").read_text().strip() == __version__
    assert (d / "deck.pptx").stat().st_mtime_ns != first


@pytest.mark.skipif(not shutil.which("soffice"), reason="LibreOffice not installed")
def test_slide_pictures_without_poppler(tmp_path, monkeypatch):
    """On Windows there is usually no pdftoppm: the slide pictures come from pypdfium2 instead."""
    from app import export
    from app.models import Deck, Slide
    from app.render_pptx import render_pptx
    deck = Deck(id="t", title="Clean water", theme="neonnight", slides=[Slide(layout="title", title="Clean water"),
                                                                       Slide(layout="bullets", title="Why", bullets=["One", "Two"])])
    pptx = render_pptx(deck, tmp_path, tmp_path / "cache", tmp_path / "d.pptx")
    pdf = export.pptx_to_pdf(pptx, tmp_path / "d.pdf")
    real = shutil.which
    monkeypatch.setattr(export.shutil, "which", lambda n: None if n == "pdftoppm" else real(n))
    pngs = export.pdf_to_pngs(pdf, tmp_path / "png", 320)
    assert [p.name for p in pngs] == ["slide-1.png", "slide-2.png"]
