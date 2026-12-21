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
from app.models import Deck, Item, Slide  # noqa: E402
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


def theme_previews(dest: Path) -> None:
    if not shutil.which("soffice") or not shutil.which("pdftoppm"):
        print("soffice/pdftoppm missing: skipping theme previews")
        return
    dest.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        files = []
        for key in THEMES:
            deck = Deck(id="t", title="Your presentation", theme=key, slides=[
                Slide(layout="title", title="Your presentation title", subtitle="A clear subtitle goes here", variant=0),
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
