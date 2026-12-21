"""Builds the web page's static assets: the UI icon sprite (from the bundled Lucide icons) and one cover
and one content preview per theme (drawn by the real renderer and LibreOffice, so they match the .pptx).

Run after changing themes:  python3 scripts/make_ui_assets.py
"""
from __future__ import annotations

import io
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.icons import _data  # noqa: E402
from app.models import Deck, ImageRef, Item, Slide  # noqa: E402
from app.themes import get_theme  # noqa: E402
from app.render_pptx import render_pptx  # noqa: E402
from app.themes import THEMES  # noqa: E402

UI_ICONS = ["sparkles", "file-up", "clipboard-paste", "type", "presentation", "layout-grid", "languages",
            "image", "images", "wand-sparkles", "download", "file-text", "save", "undo-2", "redo-2",
            "play", "x", "plus", "trash", "copy", "arrow-up", "arrow-down", "chevron-down", "chevron-left",
            "chevron-right", "check", "circle-check", "log-in", "log-out", "user",
            "crown", "key-round", "palette", "settings-2", "list-ordered", "grip-vertical", "search", "upload",
            "moon", "sun", "folder-open", "loader-circle", "maximize", "message-square-text", "code",
            "zap", "globe", "shield-check", "circle-question-mark", "ellipsis", "pencil", "eye", "refresh-cw", "menu",
            "rocket", "briefcase-business", "graduation-cap", "clipboard-list", "megaphone", "book-open",
            "table", "layout-template", "chart-column",
            "notebook-text", "monitor-up", "eye-off", "pause", "rotate-ccw", "a-arrow-up", "a-arrow-down", "clock",
            "heart", "film", "pipette"]


def sprite() -> str:
    nodes, _ = _data()
    out = ['<svg xmlns="http://www.w3.org/2000/svg" style="display:none">']
    for name in UI_ICONS:
        parts = nodes.get(name)
        if not parts:
            print("missing icon", name)
            continue
        body = "".join(f"<{t} " + " ".join(f'{k}="{v}"' for k, v in a.items() if k != "key") + "/>" for t, a in parts)
        out.append(f'<symbol id="i-{name}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                   f'stroke-linecap="round" stroke-linejoin="round">{body}</symbol>')
    out.append("</svg>")
    return "\n".join(out)


def _abstract(key: str, out: Path) -> None:
    """A soft, blurred colour study in the theme's own colours: stands in for a photo on the preview cover."""
    import random
    from PIL import Image, ImageDraw, ImageFilter
    t = get_theme(key)
    hx = lambda c: tuple(int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    random.seed(key)
    im = Image.new("RGB", (1600, 1100), hx(t.bg2 or t.bg))
    d = ImageDraw.Draw(im)
    for c in [t.primary, t.accent, t.accent2, t.primary, t.accent]:
        x, y, r = random.randint(0, 1600), random.randint(0, 1100), random.randint(380, 640)
        d.ellipse((x - r, y - r, x + r, y + r), fill=hx(c))
    im.filter(ImageFilter.GaussianBlur(170)).save(out, "JPEG", quality=90)


def theme_previews(dest: Path) -> None:
    if not shutil.which("soffice") or not shutil.which("pdftoppm"):
        print("soffice/pdftoppm missing: skipping theme previews")
        return
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        files = []
        for key in THEMES:
            _abstract(key, t / f"{key}.jpg")
            deck = Deck(id="t", title="Your presentation", author="Radixyn", theme=key, slides=[
                Slide(layout="title", title="Your presentation title", subtitle="A clear subtitle goes here",
                      # art templates show their own drawn art; the others get a soft colour study
                      image=None if get_theme(key).art else ImageRef(path=f"{key}.jpg", license="Uploaded")),
                Slide(layout="icon_grid", title="Three ideas that matter", items=[
                    Item(title="Faster", text="Ready in a minute", icon="zap"),
                    Item(title="Clearer", text="One idea per slide", icon="lightbulb"),
                    Item(title="Editable", text="Real PowerPoint", icon="pencil")])])
            p = t / f"{key}.pptx"
            render_pptx(deck, t, t / "cache", p)
            files.append(str(p))
        subprocess.run(["soffice", f"-env:UserInstallation=file://{t}/profile", "--headless", "--convert-to", "pdf",
                        "--outdir", str(t), *files], capture_output=True, timeout=300)
        for key in THEMES:
            subprocess.run(["pdftoppm", "-png", "-scale-to-x", "480", "-scale-to-y", "-1", str(t / f"{key}.pdf"),
                            str(t / key)], capture_output=True, timeout=60)
            pngs = sorted(t.glob(f"{key}-*.png"))
            for i, png in enumerate(pngs[:2]):
                from PIL import Image
                Image.open(png).convert("RGB").save(dest / f"{key}-{i + 1}.jpg", "JPEG", quality=86, optimize=True)
        print("theme previews:", len(list(dest.glob("*.jpg"))))


if __name__ == "__main__":
    (ROOT / "web" / "icons.svg").write_text(sprite(), encoding="utf-8")
    if "--icons-only" not in sys.argv:
        theme_previews(ROOT / "web" / "themes")
