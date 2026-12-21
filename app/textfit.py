"""Pick a font size so text fits its box, by measuring with real font metrics.

PowerPoint does not shrink text on its own until someone edits it, so we size every text box ourselves.
Office fonts map to metric-compatible free fonts here, so widths match what the presenter will see.
"""
from __future__ import annotations

import functools
import os
import re
import shutil
import subprocess
from pathlib import Path

from PIL import ImageFont

ASSET_FONTS = Path(__file__).parent / "assets" / "fonts"
METRIC_TWIN = {"calibri": "Carlito", "cambria": "Caladea", "arial": "Liberation Sans",
               "times new roman": "Liberation Serif", "georgia": "DejaVu Serif", "segoe ui": "DejaVu Sans",
               # no free metric twins for these: use a font at least as wide, so text never overflows
               "verdana": "DejaVu Sans", "trebuchet ms": "DejaVu Sans", "century gothic": "DejaVu Sans",
               "candara": "Carlito", "corbel": "Carlito", "constantia": "Caladea", "rockwell": "DejaVu Serif",
               "franklin gothic medium": "Liberation Sans", "aptos": "Inter", "aptos display": "Inter",
               "segoe ui semibold": "DejaVu Sans", "bahnschrift": "Liberation Sans",
               "arial black": "DejaVu Sans"}
WINDOWS_FONTS = {"calibri": ("calibri.ttf", "calibrib.ttf"), "cambria": ("cambria.ttc", "cambriab.ttf"),
                 "arial": ("arial.ttf", "arialbd.ttf"), "times new roman": ("times.ttf", "timesbd.ttf"),
                 "georgia": ("georgia.ttf", "georgiab.ttf"), "segoe ui": ("segoeui.ttf", "segoeuib.ttf"),
                 "verdana": ("verdana.ttf", "verdanab.ttf"), "trebuchet ms": ("trebuc.ttf", "trebucbd.ttf"),
                 "century gothic": ("GOTHIC.TTF", "GOTHICB.TTF"), "constantia": ("constan.ttf", "constanb.ttf"),
                 "corbel": ("corbel.ttf", "corbelb.ttf"), "candara": ("Candara.ttf", "Candarab.ttf"),
                 "franklin gothic medium": ("framd.ttf", "framd.ttf"), "rockwell": ("ROCK.TTF", "ROCKB.TTF"),
                 "aptos": ("aptos.ttf", "aptos-bold.ttf"), "segoe ui semibold": ("seguisb.ttf", "segoeuib.ttf"),
                 "bahnschrift": ("bahnschrift.ttf", "bahnschrift.ttf"), "aptos display": ("aptos-display.ttf", "aptos-display-bold.ttf"),
                 "arial black": ("ariblk.ttf", "ariblk.ttf")}
URDU_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")


def has_urdu(text: str) -> bool:
    return bool(URDU_RE.search(text or ""))


@functools.lru_cache(maxsize=64)
def font_file(family: str, bold: bool = False, urdu: bool = False) -> str | None:
    if urdu:
        p = ASSET_FONTS / ("NotoNastaliqUrdu-Bold.ttf" if bold else "NotoNastaliqUrdu-Regular.ttf")
        return str(p) if p.exists() else None
    twin = METRIC_TWIN.get(family.lower(), family)
    if shutil.which("fc-match"):
        try:
            style = ":style=Bold" if bold else ""
            out = subprocess.run(["fc-match", "-f", "%{file}", f"{twin}{style}"], capture_output=True,
                                 text=True, encoding="utf-8", errors="replace", timeout=5).stdout.strip()
            if out and Path(out).exists():
                return out
        except Exception:
            pass
    win = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts"
    if win.is_dir():      # Windows has the real Office fonts
        names = WINDOWS_FONTS.get(family.lower(), ("calibri.ttf", "calibrib.ttf"))
        for p in (win / names[1 if bold else 0], win / names[0], win / ("calibrib.ttf" if bold else "calibri.ttf")):
            if p.exists():
                return str(p)
    for cand in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if Path(cand).exists():
            return cand
    return None


@functools.lru_cache(maxsize=512)
def _font(path: str | None, size: int):
    if path is None:
        return None
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return None


def text_width_pt(text: str, family: str, size_pt: float, bold: bool = False) -> float:
    urdu = has_urdu(text)
    path = font_file(family, bold, urdu)
    f = _font(path, 100)
    if f is None:
        return len(text) * size_pt * (0.5 if not urdu else 0.45)
    try:
        w = f.getlength(text)
    except Exception:
        w = len(text) * 50
    return w * size_pt / 100.0


def wrap_lines(text: str, family: str, size_pt: float, width_pt: float, bold: bool = False) -> int:
    lines = 0
    for para in (text or "").split("\n"):
        words = para.split()
        if not words:
            lines += 1
            continue
        cur = ""
        n = 1
        for w in words:
            trial = (cur + " " + w).strip()
            if text_width_pt(trial, family, size_pt, bold) <= width_pt or not cur:
                cur = trial
            else:
                n += 1
                cur = w
        lines += n
    return lines


def fit(paragraphs: list[str], family: str, box_w_in: float, box_h_in: float, max_pt: int, min_pt: int,
        bold: bool = False, line_spacing: float = 1.15, para_gap: float = 0.35, indent_in: float = 0.0) -> int:
    """Largest size in [min_pt, max_pt] whose wrapped text fits the box. Urdu needs taller lines."""
    urdu = any(has_urdu(p) for p in paragraphs)
    ls = line_spacing * (1.75 if urdu else 1.0)
    width_pt = max(10.0, (box_w_in - 0.2 - indent_in) * 72)
    height_pt = (box_h_in - 0.1) * 72
    # a word is never split across lines: the longest word must fit with room to spare, because a
    # viewer that swaps in a slightly wider font would otherwise break it in the middle
    words = [w for p in paragraphs for w in p.split()]
    longest = max(words, key=lambda w: text_width_pt(w, family, 100, bold), default="")
    for size in range(max_pt, min_pt - 1, -1):
        if longest and size > min_pt and text_width_pt(longest, family, size, bold) > width_pt * 0.9:
            continue
        lines = sum(wrap_lines(p, family, size, width_pt, bold) for p in paragraphs)
        h = lines * size * ls + max(0, len(paragraphs) - 1) * size * para_gap
        if h <= height_pt:
            return size
    return min_pt


def overflows(paragraphs: list[str], family: str, box_w_in: float, box_h_in: float, size_pt: int,
              line_spacing: float = 1.15, para_gap: float = 0.35) -> bool:
    return fit(paragraphs, family, box_w_in, box_h_in, size_pt, size_pt, line_spacing=line_spacing,
               para_gap=para_gap) == size_pt and _height(paragraphs, family, box_w_in, size_pt,
                                                         line_spacing, para_gap) > (box_h_in - 0.1) * 72


def _height(paragraphs, family, box_w_in, size, line_spacing, para_gap):
    urdu = any(has_urdu(p) for p in paragraphs)
    ls = line_spacing * (1.75 if urdu else 1.0)
    width_pt = max(10.0, (box_w_in - 0.2) * 72)
    lines = sum(wrap_lines(p, family, size, width_pt) for p in paragraphs)
    return lines * size * ls + max(0, len(paragraphs) - 1) * size * para_gap
