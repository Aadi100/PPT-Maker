"""Render a Deck to a native, editable .pptx (16:9).

Everything is real PowerPoint: text boxes with real bullets, native tables and charts that open in Excel,
speaker notes, and right-to-left paragraphs for Urdu. Nothing is a flattened picture of text.
"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

from . import brandlogo
from . import icons as icon_mod
from .models import Deck, Slide
from .textfit import fit, has_urdu
from . import art as art_mod
from .themegen import contrast
from .themes import Theme, get_theme

W, H = 13.333, 7.5
MARGIN = 0.8
TITLE_Y, TITLE_H = 0.45, 1.1
BODY_Y = 1.75
BODY_BOTTOM = 6.75
WATERMARK = "Made with Radixyn Slides"


def rgb(hexstr: str) -> RGBColor:
    return RGBColor.from_string(hexstr.lstrip("#")[:6].upper())


def mix(a: str, b: str, t: float) -> str:
    """Blend hex colour a toward b by t (0..1)."""
    a, b = a.lstrip("#"), b.lstrip("#")
    ca = [int(a[i:i + 2], 16) for i in (0, 2, 4)]
    cb = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(ca, cb))


def readable_on(bg: str) -> str:
    r, g, b = (int(bg.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    return "111111" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "FFFFFF"


# Small fixed words the renderer adds itself, in the deck's language.
WORDS = {
    "en": {"source": "Source: ", "illustrative": "Illustrative figures: check them before presenting.",
           "unit": "Values in {u}. ", "credits": "Image credits", "credits_v": "Image and video credits"},
    "ur": {"source": "ماخذ: ", "illustrative": "مثالی اعداد: پیش کرنے سے پہلے جانچ لیں۔",
           "unit": "اعداد {u} میں۔ ", "credits": "تصاویر کے حقوق", "credits_v": "تصاویر اور ویڈیوز کے حقوق"},
    "roman_ur": {"source": "Source: ", "illustrative": "Misali figures: present karne se pehle check kar lein.",
                 "unit": "Values {u} mein. ", "credits": "Tasaveer ke credits", "credits_v": "Tasaveer aur videos ke credits"},
}

class Renderer:
    def __init__(self, deck: Deck, deck_dir: Path, cache_dir: Path):
        self.deck = deck
        self.dir = deck_dir
        self.cache = cache_dir
        self.t: Theme = get_theme(deck.theme, deck.brand)
        self.rtl = deck.rtl
        self.prs = Presentation()
        self.prs.slide_width = Inches(W)
        self.prs.slide_height = Inches(H)
        self.blank = self.prs.slide_layouts[6]
        self.credits: list[str] = []
        self.n = 0
        self.boxes: list[dict] = []   # every text box drawn: used by the quality report

    # ---------- low-level helpers ----------
    def X(self, x: float, w: float) -> float:
        """Mirror horizontal positions for right-to-left decks."""
        return W - x - w if self.rtl else x

    def rect(self, s, x, y, w, h, color, shape=MSO_SHAPE.RECTANGLE, line=None, alpha=None, mirror=True):
        xx = self.X(x, w) if mirror else x
        sh = s.shapes.add_shape(shape, Inches(xx), Inches(y), Inches(w), Inches(h))
        sh.fill.solid()
        sh.fill.fore_color.rgb = rgb(color)
        if alpha is not None:
            sf = sh.fill._xPr.find(qn("a:solidFill"))
            clr = sf[0]
            a = etree.SubElement(clr, qn("a:alpha"))
            a.set("val", str(int(alpha * 100000)))
        if line:
            sh.line.color.rgb = rgb(line)
            sh.line.width = Pt(1)
        else:
            sh.line.fill.background()
        sh.shadow.inherit = False
        if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
            sh.adjustments[0] = min(0.5, 0.16 / max(0.1, min(w, h)))
        return sh

    def font_for(self, text: str, heading: bool) -> str:
        return self.t.heading_font if heading else self.t.body_font

    def text(self, s, x, y, w, h, paras, *, size=None, max_pt=28, min_pt=12, bold=False, color=None,
             heading=False, align=None, anchor=MSO_ANCHOR.TOP, bullets=False, numbered=False,
             spacing=1.12, gap=0.35, mirror=True, italic=False, bullet_color=None, font=None, caps=False,
             tracking=0):
        if isinstance(paras, str):
            paras = [paras]
        paras = [p for p in paras if p is not None]
        family = font or self.font_for(" ".join(paras), heading)
        if font and any(has_urdu(p) for p in paras):
            family = self.font_for(" ".join(paras), heading)
        mparas = [p.upper() for p in paras] if caps else paras
        indent = 0.35 if (bullets or numbered) else 0.0
        fitted = size is None
        if size is None:
            size = fit(mparas, family, w, h, max_pt, min_pt, bold=bold, line_spacing=spacing, para_gap=gap,
                       indent_in=indent)
        if fitted and any(p.strip() for p in paras):
            from .textfit import _height
            used = _height(mparas, family, w, size, spacing, gap) / 72
            self.boxes.append({"slide": self.n, "w": w, "h": h, "size": size, "min": min_pt, "max": max_pt,
                               "fill": round(min(1.5, used / max(0.1, h)), 3), "heading": heading,
                               "chars": sum(len(p) for p in paras)})
        xx = self.X(x, w) if mirror else x
        tb = s.shapes.add_textbox(Inches(xx), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.vertical_anchor = anchor
        for side in ("margin_left", "margin_right"):
            setattr(tf, side, Inches(0.08))
        tf.margin_top = tf.margin_bottom = Inches(0.04)
        body = tf._txBody.find(qn("a:bodyPr"))
        if fitted or size < 90:    # a huge decorative glyph keeps its size; viewers that autofit shrink it
            etree.SubElement(body, qn("a:normAutofit"))   # PowerPoint shrinks it further if the user adds text
        rtl_any = self.rtl or any(has_urdu(p) for p in paras)
        if align is None:
            align = PP_ALIGN.RIGHT if rtl_any else PP_ALIGN.LEFT
        elif rtl_any and align == PP_ALIGN.LEFT:
            align = PP_ALIGN.RIGHT
        for i, ptxt in enumerate(paras):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = spacing * (1.15 if has_urdu(ptxt) else 1.0)
            if i:
                p.space_before = Pt(size * gap)
            pPr = p._p.get_or_add_pPr()
            if has_urdu(ptxt):   # only Urdu paragraphs run right to left; English stays LTR (keeps "25 yrs")
                pPr.set("rtl", "1")
            if bullets or numbered:
                pPr.set("marL", str(Inches(indent)))
                pPr.set("indent", str(-Inches(indent * 0.8)))
                clr = etree.SubElement(pPr, qn("a:buClr"))
                etree.SubElement(clr, qn("a:srgbClr")).set("val", bullet_color or self.t.accent)
                if numbered:
                    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "+mj-lt")
                    etree.SubElement(pPr, qn("a:buAutoNum")).set("type", "arabicPeriod")
                else:
                    etree.SubElement(pPr, qn("a:buFont")).set("typeface", "Arial")
                    etree.SubElement(pPr, qn("a:buChar")).set("char", "•")
            r = p.add_run()
            r.text = ptxt
            f = r.font
            f.size = Pt(size)
            f.bold = bold
            f.italic = italic
            f.name = family
            f.color.rgb = rgb(color or self.t.text)
            rPr = r._r.get_or_add_rPr()
            if caps and not has_urdu(ptxt):
                rPr.set("cap", "all")
            if tracking:
                rPr.set("spc", str(int(tracking * 100)))
            if has_urdu(ptxt):
                rPr.set("lang", "ur-PK")
                cs = rPr.find(qn("a:cs"))
                if cs is None:
                    cs = etree.SubElement(rPr, qn("a:cs"))
                cs.set("typeface", self.t.urdu_font)
        return tb, size

    def measure(self, paras, w, h, max_pt, min_pt, heading=False, bold=False, spacing=1.12, gap=0.35,
                bullets=False) -> tuple[int, float]:
        """Font size that fits, and the height in inches the text then needs."""
        from .textfit import _height
        paras = [paras] if isinstance(paras, str) else [p for p in paras if p is not None]
        family = self.font_for(" ".join(paras), heading)
        indent = 0.35 if bullets else 0.0
        size = fit(paras, family, w, h, max_pt, min_pt, bold=bold, line_spacing=spacing, para_gap=gap,
                   indent_in=indent)
        return size, _height(paras, family, w - indent, size, spacing, gap) / 72 + 0.15

    def picture_fill(self, s, path: Path, x, y, w, h, mirror=True):
        """A picture that fills the box without stretching: the overflow is cropped, centred."""
        from PIL import Image as _Im
        pic = self.picture(s, path, x, y, w, h, mirror=mirror)
        try:
            iw, ih = _Im.open(path).size
        except Exception:
            return pic
        box, img = w / h, iw / ih
        if img > box:      # too wide: crop the sides
            c = (1 - box / img) / 2
            pic.crop_left = pic.crop_right = c
        elif img < box:    # too tall: crop top and bottom, keeping a little more of the top
            c = 1 - img / box
            pic.crop_top, pic.crop_bottom = c * 0.4, c * 0.6
        return pic

    def picture(self, s, path: Path, x, y, w, h, mirror=True):
        xx = self.X(x, w) if mirror else x
        return s.shapes.add_picture(str(path), Inches(xx), Inches(y), Inches(w), Inches(h))

    def icon(self, s, keyword, x, y, size, color=None, circle=None, mirror=True):
        if circle:
            self.rect(s, x, y, size, size, circle, MSO_SHAPE.OVAL, mirror=mirror)
            pad = size * 0.24
            x, y, size = x + pad, y + pad, size - 2 * pad
        png = icon_mod.icon_png(keyword or "circle-dot", color or self.t.accent, self.cache)
        self.picture(s, png, x, y, size, size, mirror=mirror)

    def video(self, sl: Slide, s, x, y, w, h) -> bool:
        """A real PowerPoint video (plays on click), with its poster showing until then and in PDFs."""
        v = sl.video
        if not v or not v.path or not v.poster:
            return False
        mp4, poster = self.dir / Path(v.path).name, self.dir / Path(v.poster).name
        if not mp4.exists() or not poster.exists():
            return False
        s.shapes.add_movie(str(mp4), Inches(self.X(x, w)), Inches(y), Inches(w), Inches(h),
                           poster_frame_image=str(poster), mime_type="video/mp4")
        link = v.landing_url or v.url
        entry = f"Video: {v.creator or 'unknown'} ({v.license})" + (f" — {link}" if link else "")
        if entry not in self.credits:
            self.credits.append(entry)
        return True

    def image(self, sl: Slide, s, x, y, w, h, caption=True) -> bool:
        if self.video(sl, s, x, y, w, h):
            return True
        if not sl.image or not sl.image.path:
            return False
        p = self.dir / sl.image.path
        if not p.exists():
            return False
        self.picture(s, p, x, y, w, h)
        cr = sl.image.credit
        if cr:
            entry = f"{cr} — {sl.image.landing_url or sl.image.url}"
            if sl.image.license.startswith("CC BY") and entry not in self.credits:
                self.credits.append(f"{cr} — {sl.image.landing_url or sl.image.url}")
            if caption:
                self.text(s, x, y + h - 0.3, w, 0.3, cr, size=8, color="FFFFFF",
                          align=PP_ALIGN.RIGHT if not self.rtl else PP_ALIGN.LEFT)
        return True

    # ---------- layout variants ----------
    VARIANTS = {"bullets": 3, "icon_grid": 2, "stats": 2, "title": 2, "process": 2, "timeline": 2, "comparison": 2}

    def var(self, sl: Slide, layout: str) -> int:
        n = self.VARIANTS.get(layout, 1)
        if sl.variant >= 0:
            return sl.variant % n
        if layout == "title":     # the cover look follows the theme (the editor uses the same rule)
            if self.t.style in ("clean", "rule"):
                return 0          # signature themes: the cover with the colour panel
            return sum(ord(c) for c in self.deck.theme) % n
        # the k-th slide of a layout gets look k: a deck never shows the same look twice in a row
        idx = next((i for i, x in enumerate(self.deck.slides) if x is sl), 0)
        k = sum(1 for x in self.deck.slides[:idx] if x.layout == sl.layout)
        return k % n

    # ---------- frame ----------
    @property
    def strong_bg(self) -> str:
        """Colour for section slides: the primary colour, or the accent on dark themes (primary is light)."""
        t = self.t
        if not t.dark:
            return t.primary
        # dark themes: a deep shade of the accent, so section slides stay calm rather than neon
        return mix(t.accent, t.bg, 0.45) if t.key.startswith(("g-", "x-")) else t.accent

    def new_slide(self, dark_bg=False):
        s = self.prs.slides.add_slide(self.blank)
        t = self.t
        bg = s.background.fill
        base = self.strong_bg if dark_bg else t.bg
        if t.bg_style == "gradient":
            # a gentle diagonal blend; section slides blend the strong colour toward a darker shade
            end = mix(base, "000000", 0.28) if dark_bg else (t.bg2 or mix(t.bg, t.accent, 0.1))
            bg.gradient()
            bg.gradient_angle = 35
            stops = bg.gradient_stops
            stops[0].color.rgb = rgb(base)
            stops[0].position = 0.0
            stops[1].color.rgb = rgb(end)
            stops[1].position = 1.0
        else:
            bg.solid()
            bg.fore_color.rgb = rgb(base)
        self.n += 1
        if t.bg_style == "glow":
            glow = mix(base, "FFFFFF", 0.35) if dark_bg else (t.bg2 or mix(t.bg, t.primary, 0.12))
            self.rect(s, W - 4.6, -3.2, 7.4, 7.4, glow, MSO_SHAPE.OVAL, alpha=0.55, mirror=False)
            self.rect(s, -2.6, H - 2.4, 5.0, 5.0, mix(glow, t.accent, 0.3), MSO_SHAPE.OVAL, alpha=0.35,
                      mirror=False)
        return s

    def decorate(self, s, sl: Slide):
        t = self.t
        st = t.style
        if t.art:
            self.art_echo(s)
            return self.footer(s)
        if t.motif == "meta":
            self.meta_line(s, 0.2, self.deck.title, f"{self.n:02d}", mix(t.muted, t.bg, 0.15))
        elif t.motif == "rules":
            line = mix(t.accent, t.bg, 0.45)
            self.hairline(s, W - 1.15, 0, W - 1.15, H, line)
            self.hairline(s, 0, H - 0.62, W, H - 0.62, line)
        elif t.motif == "tiles":
            pal = [t.field or t.primary, t.accent, t.accent2, mix(t.field or t.primary, "FFFFFF", 0.8)]
            self.tiles(s, W - 0.9, 0, 0.9, 0.9, 2, 2, pal, seed=1)
        if st == "clean" and t.motif:
            pass
        elif st == "clean":     # a short accent bar over the title, nothing else
            self.rect(s, MARGIN + 0.08, TITLE_Y - 0.06, 0.5, 0.06, t.accent)
        elif st == "rule":    # a hairline under the title area, like a printed report
            from pptx.enum.shapes import MSO_CONNECTOR
            ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(MARGIN), Inches(TITLE_Y + TITLE_H + 0.08),
                                        Inches(W - MARGIN), Inches(TITLE_Y + TITLE_H + 0.08))
            ln.line.color.rgb = rgb(mix(t.text, t.bg, 0.75))
            ln.line.width = Pt(0.75)
            stl = ln._element.find(qn("p:style"))
            if stl is not None:
                ln._element.remove(stl)
        elif st == "bar":
            self.rect(s, 0, 0, 0.18, H, t.primary)
        elif st == "band":
            self.rect(s, 0, 0, W, 0.16, t.primary)
            self.rect(s, 0, 0.16, W * 0.35, 0.06, t.accent)
        elif st == "corner":
            self.rect(s, W - 1.6, -1.4, 3.0, 3.0, t.accent, MSO_SHAPE.OVAL, alpha=0.18)
            self.rect(s, W - 0.9, 0.35, 0.5, 0.5, t.accent2, MSO_SHAPE.OVAL, alpha=0.5)
        elif st == "frame":
            sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.25), Inches(0.25), Inches(W - 0.5),
                                    Inches(H - 0.5))
            sh.fill.background()
            sh.line.color.rgb = rgb(t.accent)
            sh.line.width = Pt(1.25)
        elif st == "underline":
            self.rect(s, MARGIN + 0.08, TITLE_Y + TITLE_H + 0.02, 1.3, 0.07, t.accent)
            self.rect(s, MARGIN + 1.46, TITLE_Y + TITLE_H + 0.02, 0.3, 0.07, t.accent2)
        elif st == "blob":
            self.rect(s, W - 1.5, -1.9, 3.3, 3.0, t.accent, MSO_SHAPE.OVAL, alpha=0.13)
            self.rect(s, W - 0.75, 0.55, 0.9, 0.9, t.accent2, MSO_SHAPE.OVAL, alpha=0.22)
            self.rect(s, -1.3, H - 1.0, 2.4, 2.4, t.primary, MSO_SHAPE.OVAL, alpha=0.08)
        elif st == "dots":
            for r in range(3):
                for c in range(7):
                    self.rect(s, W - MARGIN - 0.07 - c * 0.17, 0.1 + r * 0.11, 0.06, 0.06,
                              t.accent if (r + c) % 4 else t.accent2, MSO_SHAPE.OVAL, alpha=0.75)
        elif st == "edge":
            self.rect(s, W - 0.32, 0, 0.32, H, t.primary, alpha=0.9)
            self.rect(s, W - 0.32, 0.9, 0.32, 1.1, t.accent)
        elif st == "stripe":
            for i, c in enumerate((t.primary, t.accent, t.accent2)):
                self.rect(s, 0.12 + i * 0.13, 0, 0.07, H, c, alpha=0.9 - i * 0.15)
        self.footer(s)

    def footer(self, s, on_dark=False):
        color = mix(self.strong_bg, readable_on(self.strong_bg), 0.6) if on_dark else self.t.muted
        left = WATERMARK if self.deck.watermark else self.deck.title
        self.text(s, MARGIN, H - 0.5, 6.0, 0.35, left[:70], size=9, color=color)
        # page number and logo are drawn after the layout, so a side panel or photo never covers them
        self._footer_logo = (s, on_dark or self.t.dark, color, self.n)

    def footer_logo(self):
        if getattr(self, "_footer_logo", None):
            s, dark, color, n = self._footer_logo
            photo = getattr(self, "_photo_slide", False)
            self.text(s, W - MARGIN - 1.0, H - 0.5, 1.0, 0.35, str(n), size=10, color="FFFFFF" if photo else color,
                      align=PP_ALIGN.RIGHT if not self.rtl else PP_ALIGN.LEFT)
            self.logo(s, W - MARGIN - 1.15 - 1.4, H - 0.56, 1.4, 0.3, on_dark=dark, align_end=True,
                      on_photo=getattr(self, "_photo_slide", False))
        self._footer_logo = None

    def logo(self, s, x, y, w, h, on_dark=False, align_end=False, on_photo=False) -> bool:
        """The brand logo fitted inside the box, keeping its shape. Dark logos get a light plate on dark slides."""
        b = self.deck.brand
        if not b or not b.logo_path:
            return False
        p = self.dir / Path(b.logo_path).name
        if not p.exists():
            return False
        try:
            ar = brandlogo.aspect(p)
        except Exception:
            return False
        lw, lh = (w, w / ar) if w / ar <= h else (h * ar, h)
        lx = x + (w - lw) if align_end else x
        ly = y + (h - lh) / 2
        if on_photo or (on_dark and b.logo_dark):
            pad = max(0.06, lh * 0.25)
            self.rect(s, lx - pad, ly - pad, lw + 2 * pad, lh + 2 * pad, "FFFFFF" if b.logo_dark else "1F2433",
                      MSO_SHAPE.ROUNDED_RECTANGLE)
        self.picture(s, p, lx, ly, lw, lh)
        return True

    def title(self, s, sl: Slide, w=None, color=None):
        w = w or (W - 2 * MARGIN)
        t = self.t
        sig = bool(t.cover and t.display_font)   # signature themes carry the cover's type onto every slide
        self.text(s, MARGIN, TITLE_Y, w, TITLE_H, sl.title, max_pt=(36 if t.caps else 40) if sig else 40,
                  min_pt=22, bold=True, heading=True, font=t.display_font if sig else None,
                  caps=t.caps if sig else False,
                  color=color or (t.primary if not t.dark else t.text), anchor=MSO_ANCHOR.MIDDLE,
                  spacing=0.95 if sig else 1.0)

    # ---------- layouts ----------
    def l_title(self, sl: Slide, closing=False):
        t = self.t
        if t.cover and (sl.variant < 0 or closing):
            return self.signature_cover(sl, closing)
        s = self.new_slide()
        has_img = self.image(sl, s, W * 0.55, 0, W * 0.45, H, caption=True) if not closing else False
        tw = (W * 0.55 - MARGIN - 0.4) if has_img else (W - 2 * MARGIN - 1.0)
        split = not has_img and t.style in ("edge", "stripe", "dots")
        if not has_img and not split and not closing and self.var(sl, "title") == 1:
            return self._cover_centered(s, sl)
        if split:   # a colour panel on the cover instead of a photo
            px = W * 0.64
            sb = self.strong_bg
            self.rect(s, px, 0, W - px, H, sb)
            self.rect(s, px + 0.9, 1.1, 3.2, 3.2, mix(sb, readable_on(sb), 0.18), MSO_SHAPE.OVAL, alpha=0.6)
            self.rect(s, px + 2.4, 3.6, 2.2, 2.2, mix(sb, t.accent2, 0.55), MSO_SHAPE.OVAL, alpha=0.7)
            tw = px - MARGIN - 0.5
        modern = t.style in ("clean", "rule")
        if modern and not has_img and not split and not closing:
            # no photo: a colour panel holds the right side, so the cover never looks half empty
            px, pw = W * 0.6, W * 0.4 - MARGIN
            panel = self.rect(s, px, 0.8, pw, H - 1.9, t.accent, MSO_SHAPE.ROUNDED_RECTANGLE)
            panel.fill.gradient()
            panel.fill.gradient_angle = 50
            st = panel.fill.gradient_stops
            st[0].color.rgb, st[0].position = rgb(mix(t.accent, t.bg, 0.15)), 0.0
            st[1].color.rgb, st[1].position = rgb(mix(t.accent2, t.bg, 0.35)), 1.0
            self.rect(s, px + pw - 2.3, H - 1.1 - 2.3 - 0.35, 2.3, 2.3, readable_on(t.accent), MSO_SHAPE.OVAL,
                      alpha=0.14)
            tw = px - MARGIN - 0.5
        self.rect(s, MARGIN, 2.0 if modern else 2.35, 0.7 if modern else 1.2, 0.08, t.accent)
        self.text(s, MARGIN, 2.25 if modern else 2.6, tw, 2.5 if modern else 2.2, sl.title or self.deck.title,
                  max_pt=(60 if modern else 54) if not closing else 64, min_pt=28, bold=True, heading=True,
                  color=t.primary if not t.dark else t.text, anchor=MSO_ANCHOR.TOP, spacing=0.92)
        sub = sl.subtitle or (self.deck.subtitle if not closing else "")
        if sub:
            self.text(s, MARGIN, 4.85, tw, 1.0, sub, max_pt=24, min_pt=14, color=t.muted)
        if not closing:
            self.logo(s, MARGIN, 0.75, min(2.6, tw), 0.75, on_dark=t.dark)
            meta = " · ".join(x for x in [self.deck.author, _dt.date.today().strftime("%B %Y")] if x)
            if modern:
                from pptx.enum.shapes import MSO_CONNECTOR
                rw = tw
                ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(self.X(MARGIN, rw)), Inches(6.05),
                                            Inches(self.X(MARGIN, rw) + rw), Inches(6.05))
                ln.line.color.rgb = rgb(mix(t.text, t.bg, 0.7))
                ln.line.width = Pt(0.75)
                stl = ln._element.find(qn("p:style"))
                if stl is not None:
                    ln._element.remove(stl)
            self.text(s, MARGIN, 6.2, tw, 0.4, meta, size=12, color=t.muted)
        if t.style == "corner" and not split:
            self.rect(s, W - 2.2, H - 2.2, 3.4, 3.4, t.accent, MSO_SHAPE.OVAL, alpha=0.15)
            self.rect(s, W - 3.0, H - 1.2, 0.7, 0.7, t.accent2, MSO_SHAPE.OVAL, alpha=0.45)
        if self.deck.watermark:
            self.text(s, MARGIN, H - 0.5, 6, 0.35, WATERMARK, size=9, color=t.muted)
        return s

    # ---------- signature covers ----------
    def _cover_img(self, sl: Slide):
        v = sl.video
        if v and v.poster and (self.dir / Path(v.poster).name).exists():
            return self.dir / Path(v.poster).name
        if sl.image and sl.image.path and (self.dir / sl.image.path).exists():
            return self.dir / sl.image.path
        return None

    def meta_line(self, s, y, left, right, color, w=None, x=None):
        """Small tracked caps labels, like the running heads of a printed report."""
        t = self.t
        x = MARGIN if x is None else x
        w = (W - 2 * MARGIN) if w is None else w
        if left:
            self.text(s, x, y, w * 0.7, 0.28, left[:70], size=9, color=color, font=t.meta_font, caps=True,
                      tracking=1.5)
        if right:
            self.text(s, x + w * 0.5, y, w * 0.5, 0.28, right[:40], size=9, color=color, font=t.meta_font,
                      caps=True, tracking=1.5, align=PP_ALIGN.RIGHT if not self.rtl else PP_ALIGN.LEFT)

    def hairline(self, s, x1, y1, x2, y2, color, pt=0.75):
        from pptx.enum.shapes import MSO_CONNECTOR
        if self.rtl:
            x1, x2 = W - x1, W - x2
        ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
        ln.line.color.rgb = rgb(color)
        ln.line.width = Pt(pt)
        st = ln._element.find(qn("p:style"))
        if st is not None:
            ln._element.remove(st)
        return ln

    def tiles(self, s, x, y, w, h, cols, rows, colors, seed=0):
        """Geometric art from squares, circles and half-rounds in the theme's colours (no picture files)."""
        cw, ch = w / cols, h / rows
        k = seed
        for r in range(rows):
            for c in range(cols):
                k += 1
                bx, by = x + c * cw, y + r * ch
                base = colors[(r + c + seed) % len(colors)]
                top = colors[(r * 2 + c + 1 + seed) % len(colors)]
                if top == base:
                    top = colors[(r * 2 + c + 2 + seed) % len(colors)]
                self.rect(s, bx, by, cw + 0.005, ch + 0.005, base)
                kind = (k * 7 + r * 3) % 5
                if kind == 0:
                    self.rect(s, bx, by, cw, ch, top, MSO_SHAPE.OVAL)
                elif kind in (1, 3):
                    sh = self.rect(s, bx, by, cw, ch, top, MSO_SHAPE.FLOWCHART_DELAY)
                    sh.rotation = [0, 90, 180, 270][(k + c) % 4]
                elif kind == 2:
                    self.rect(s, bx + cw * 0.25, by + ch * 0.25, cw * 0.5, ch * 0.5, top, MSO_SHAPE.OVAL)
                # kind 4: plain square, gives the eye a rest

    def signature_cover(self, sl: Slide, closing=False):
        t = self.t
        if t.art:
            return self.art_cover(sl, closing)
        img = None if closing else self._cover_img(sl)
        title = sl.title or self.deck.title
        sub = sl.subtitle or (self.deck.subtitle if not closing else "")
        date = _dt.date.today().strftime("%B %Y")
        who = " · ".join(x for x in [self.deck.author, date] if x)
        field = t.field or t.primary
        fg = readable_on(field)
        tiles_pal = [field, t.accent, t.accent2, mix(field, "FFFFFF", 0.82), mix(field, "000000", 0.25)]
        cover = t.cover
        if cover in ("overlay", "bleed") and not img:
            cover = "geometric"
        if cover == "split":
            s = self.new_slide()
            half = W * 0.5
            self.rect(s, 0, 0, half, H, field)
            if img:
                self.picture_fill(s, img, half, 0, W - half, H)
            else:
                self.tiles(s, half, 0, W - half, H, 4, 5, tiles_pal, seed=len(title))
            self.meta_line(s, 0.5, self.deck.title if closing else (self.deck.author or "Radixyn"), "", fg,
                           w=half - 2 * MARGIN)
            self.text(s, MARGIN, 1.6, half - MARGIN - 0.4, 3.4, title, max_pt=60, min_pt=28, bold=True,
                      color=fg, font=t.display_font, caps=t.caps, anchor=MSO_ANCHOR.BOTTOM, spacing=0.9)
            if sub:
                self.text(s, MARGIN, 5.15, half - MARGIN - 0.6, 0.9, sub, max_pt=20, min_pt=12,
                          color=mix(fg, field, 0.2))
            self.meta_line(s, H - 0.75, who, "", mix(fg, field, 0.3), w=half - 2 * MARGIN)
        elif cover == "overlay":
            s = self.new_slide()
            self.picture_fill(s, img, 0, 0, W, H)
            cw, chh = 6.6, 3.3
            cx, cy = MARGIN, H - MARGIN - chh
            card = self.rect(s, cx, cy, cw, chh, t.surface if not t.dark else t.bg, MSO_SHAPE.ROUNDED_RECTANGLE)
            card.adjustments[0] = 0.04
            self.meta_line(s, cy + 0.3, who, "", t.muted, x=cx + 0.45, w=cw - 0.9)
            self.text(s, cx + 0.45, cy + 0.65, cw - 0.9, 1.75, title, max_pt=40, min_pt=22, bold=True,
                      color=t.primary if not t.dark else t.text, font=t.display_font, caps=t.caps,
                      anchor=MSO_ANCHOR.MIDDLE, spacing=0.95)
            if sub:
                self.text(s, cx + 0.45, cy + 2.45, cw - 0.9, 0.65, sub, max_pt=16, min_pt=11, color=t.muted)
        elif cover == "bleed":
            s = self.new_slide()
            self.picture_fill(s, img, 0, 0, W, H)
            shade = self.rect(s, 0, 0, W, H, "000000", mirror=False)
            shade.fill.gradient()
            shade.fill.gradient_angle = 0
            st = shade.fill.gradient_stops
            st[0].color.rgb, st[0].position = rgb(mix(field, "000000", 0.35)), 0.0
            st[1].color.rgb, st[1].position = rgb(mix(field, "000000", 0.35)), 1.0
            for stop, a in ((st[0], 92000), (st[1], 15000)):
                clr = stop._gs.find(qn("a:srgbClr"))
                etree.SubElement(clr, qn("a:alpha")).set("val", str(a))
            if self.rtl:
                shade.rotation = 180
            self.meta_line(s, 0.5, self.deck.author or "Radixyn", date, "FFFFFF")
            self.text(s, MARGIN, 2.0, W * 0.6, 3.2, title, max_pt=64, min_pt=28, bold=True, color="FFFFFF",
                      font=t.display_font, caps=t.caps, anchor=MSO_ANCHOR.BOTTOM, spacing=0.9)
            if sub:
                self.text(s, MARGIN, 5.35, W * 0.55, 0.9, sub, max_pt=20, min_pt=12, color="E5E7EB")
            self.rect(s, MARGIN, H - 0.85, 0.8, 0.07, t.accent)
        elif cover == "editorial":
            s = self.new_slide()
            col = t.muted
            self.hairline(s, MARGIN, 0.82, W - MARGIN, 0.82, mix(t.text, t.bg, 0.6))
            self.meta_line(s, 0.45, self.deck.author or "Radixyn", date, col)
            tw = W - 2 * MARGIN - (3.4 if img else 0.6)
            self.text(s, MARGIN, 1.4, tw, 3.9, title, max_pt=72, min_pt=30, bold=t.display_font != "Georgia",
                      color=t.primary if not t.dark else t.text, font=t.display_font, caps=t.caps,
                      anchor=MSO_ANCHOR.BOTTOM, spacing=0.88)
            if img:
                self.picture_fill(s, img, W - MARGIN - 2.9, 3.3, 2.9, 2.0)
            if sub:
                self.text(s, MARGIN, 5.5, tw * 0.75, 0.8, sub, max_pt=20, min_pt=12, color=t.muted)
            self.hairline(s, MARGIN, H - 0.8, W - MARGIN, H - 0.8, mix(t.text, t.bg, 0.6))
            self.rect(s, MARGIN, H - 0.86, 1.0, 0.12, t.accent)
        else:   # geometric
            s = self.new_slide()
            left = W * 0.58
            self.rect(s, 0, 0, left, H, field)
            self.tiles(s, left, 0, W - left, H, 3, 4, tiles_pal, seed=len(title) % 5)
            self.meta_line(s, 0.5, self.deck.author or "Radixyn", "", mix(fg, field, 0.25), w=left - 2 * MARGIN)
            self.text(s, MARGIN, 1.5, left - MARGIN - 0.7, 3.6, title, max_pt=60, min_pt=28, bold=True,
                      color=fg, font=t.display_font, caps=t.caps, anchor=MSO_ANCHOR.BOTTOM, spacing=0.9)
            if sub:
                self.text(s, MARGIN, 5.25, left - MARGIN - 0.7, 0.9, sub, max_pt=20, min_pt=12,
                          color=mix(fg, field, 0.2))
            self.meta_line(s, H - 0.75, date, "", mix(fg, field, 0.3), w=left - 2 * MARGIN)
        if not closing:
            self.logo(s, W - MARGIN - 2.2, 0.4, 2.2, 0.5, on_dark=True, align_end=True, on_photo=bool(img))
        if self.deck.watermark:
            self.text(s, MARGIN, H - 0.42, 6, 0.3, WATERMARK, size=8, color=t.muted)
        return s

    # ---------- showcase themes: artwork ----------
    def _ac(self, i):
        c = self.t.art_colors or (self.t.primary, self.t.accent, self.t.accent2)
        return c[i % len(c)]

    def pill(self, s, x, y, w, h, text, fill, fg=None, align=PP_ALIGN.CENTER, mirror=True):
        sh = self.rect(s, x, y, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE, mirror=mirror)
        sh.adjustments[0] = 0.5
        self.text(s, x + 0.1, y, w - 0.2, h, text, max_pt=13, min_pt=8, bold=True, color=fg or readable_on(fill),
                  align=align, anchor=MSO_ANCHOR.MIDDLE, mirror=mirror)
        return sh

    def sparkle(self, s, x, y, size, color, mirror=True):
        sh = self.rect(s, x, y, size, size, color, MSO_SHAPE.STAR_4_POINT, mirror=mirror)
        try:
            sh.adjustments[0] = 0.1
        except Exception:
            pass
        return sh

    def dots(self, s, x, y, cols, rows, step, r, color, mirror=True):
        for i in range(cols):
            for j in range(rows):
                self.rect(s, x + i * step, y + j * step, r, r, color, MSO_SHAPE.OVAL, mirror=mirror)

    def confetti(self, s, x, y, w, h, n, seed=1, scale=1.0):
        """Scattered flat shapes in the theme colours: squares, rings, triangles and dots."""
        import random as _r
        rnd = _r.Random(seed)
        kinds = [MSO_SHAPE.RECTANGLE, MSO_SHAPE.OVAL, MSO_SHAPE.ISOSCELES_TRIANGLE, MSO_SHAPE.DIAMOND, "ring"]
        for i in range(n):
            k = kinds[i % len(kinds)]
            sz = rnd.uniform(0.25, 0.7) * scale
            px, py = x + rnd.uniform(0, max(0.01, w - sz)), y + rnd.uniform(0, max(0.01, h - sz))
            col = self._ac(rnd.randrange(8))
            if k == "ring":
                sh = self.rect(s, px, py, sz, sz, col, MSO_SHAPE.OVAL, line=col)
                sh.fill.background()
                sh.line.width = Pt(2.5)
            else:
                sh = self.rect(s, px, py, sz, sz, col, k)
            sh.rotation = rnd.choice((0, 15, 30, 45, -20))

    def glass_card(self, s, x, y, w, h):
        """A frosted panel: a pale see-through fill with a thin light edge, over colourful art."""
        t = self.t
        card = self.rect(s, x, y, w, h, "FFFFFF", MSO_SHAPE.ROUNDED_RECTANGLE, line="FFFFFF",
                         alpha=0.16 if t.dark else 0.5)
        card.adjustments[0] = 0.06
        ln = card.line._get_or_add_ln()
        sf = ln.find(qn("a:solidFill"))
        if sf is not None:
            a = etree.SubElement(sf[0], qn("a:alpha"))
            a.set("val", "55000")
        return card

    def bands(self, s, x, scale=1.0):
        """Three slanted colour bands running from top to bottom, starting at x."""
        t = self.t
        specs = [(x, 3.2, self._ac(0)), (x + 2.25, 0.85, self._ac(1)), (x + 3.05, 3.0, self._ac(2))]
        for bx, bw, col in specs:
            sh = self.rect(s, bx, 0, bw, H, col, MSO_SHAPE.PARALLELOGRAM)
            sh.adjustments[0] = 1.6 / bw     # the same slant for wide and narrow bands
            if self.rtl:
                sh.rotation = 180

    def shaped(self, s, img, x, y, w, h, shape="rounded"):
        p = art_mod.shaped_photo(self.cache, img, int(w * 150), int(h * 150), shape)
        self.picture(s, p, x, y, w, h)

    def art_background(self, s, kind=None, seed=1, cover=False):
        """Full-slide artwork for covers and section slides."""
        t = self.t
        kind = kind or t.art
        cols = [self._ac(i) for i in range(4)]
        if kind == "neon":
            p = art_mod.trails(self.cache, cols, bg=t.bg, seed=seed, clear=0.85 if cover else 0.55)
        elif kind == "waves":
            p = art_mod.waves(self.cache, cols[:3], t.bg, seed=seed, low=0.26 if cover else 0.1)
        elif kind == "mesh":
            p = art_mod.blobs(self.cache, cols[:3], t.bg, seed=seed, strength=0.95 if cover else 0.6)
        elif kind == "glass":
            p = art_mod.blobs(self.cache, cols[:3], t.bg, seed=seed, strength=0.9 if cover else 0.7)
        elif kind == "layers":
            p = art_mod.layers(self.cache, cols, t.bg, seed=seed, top=0.55 if cover else 0.66)
        elif kind == "grid":
            p = art_mod.grid(self.cache, cols[0], cols[1], t.bg)
        else:
            p = art_mod.blobs(self.cache, [mix(t.bg, c, 0.5) for c in cols[:3]], t.bg, seed=seed,
                              strength=0.35 if not t.dark else 0.25)
        self.picture(s, p, 0, 0, W, H, mirror=False)

    def _orb(self, s, x, y, d, ring=True, tilt=-14):
        """The glass sphere with its shadow, an orbit ring across it and two sparkles."""
        t = self.t
        p = art_mod.orb(self.cache, self._ac(0), self._ac(1), 700, halo=not ring)
        k = 1.24     # the picture has room around the sphere for its shadow
        self.picture(s, p, x - d * 0.12, y - d * 0.12, d * k, d * k)
        if ring:
            rp = art_mod.ring(self.cache, mix(self._ac(1), "FFFFFF", 0.3), 1400, 420, tilt)
            rw = d * 1.55
            from PIL import Image as _Im
            iw, ih = _Im.open(rp).size
            rh = rw * ih / iw
            self.picture(s, rp, x + d / 2 - rw / 2, y + d / 2 - rh / 2, rw, rh)
        star = "FFFFFF" if t.dark else self._ac(0)
        self.sparkle(s, x - d * 0.05, y + d * 0.02, d * 0.13, star)
        self.sparkle(s, x + d * 0.98, y + d * 0.7, d * 0.08, star)

    def art_cover(self, sl: Slide, closing=False):
        t = self.t
        kind = t.art
        img = None if closing else self._cover_img(sl)
        title = sl.title or self.deck.title
        sub = sl.subtitle or (self.deck.subtitle if not closing else "")
        date = _dt.date.today().strftime("%B %Y")
        who = self.deck.author or "Radixyn"
        tc = t.text if t.dark else t.primary
        s = self.new_slide()
        heavy = dict(bold=True, heading=True, font=t.display_font, caps=t.caps, italic=t.italic, spacing=0.9)
        if kind == "orb":
            self.art_background(s, seed=2)
            d = 4.3
            self._orb(s, 1.0, 1.45, d)
            ink = mix(t.text, t.bg, 0.75)
            self.dots(s, W - 2.2, 0.5, 8, 3, 0.2, 0.05, ink)
            self.dots(s, W - 2.2, H - 1.0, 8, 3, 0.2, 0.05, ink)
            x = 6.6
            self.rect(s, x + 0.05, 0.62, 0.45, 0.07, t.accent)
            self.text(s, x, 0.75, 4, 0.3, who, size=9, bold=True, color=t.muted, caps=True, tracking=1.5)
            self.text(s, x, 1.55, W - x - MARGIN, 2.7, title, max_pt=54, min_pt=26, color=tc,
                      anchor=MSO_ANCHOR.BOTTOM, **heavy)
            self.rect(s, x + 0.05, 4.4, 2.6, 0.12, t.accent)
            if sub:
                self.text(s, x, 4.7, W - x - MARGIN, 0.8, sub, max_pt=18, min_pt=11, color=t.muted)
            self.pill(s, x, 5.65, 2.9, 0.42, date, mix(t.accent, t.bg, 0.82), fg=t.accent if not t.dark else t.text)
        elif kind == "network":
            p = art_mod.network(self.cache, self._ac(0), seed=len(title) % 7 + 1)
            self.picture(s, p, W - 7.6, -0.2, 7.6, 5.7)
            self.rect(s, MARGIN, 0.55, 0.5, 0.08, t.accent)
            self.text(s, MARGIN, 0.7, 5, 0.3, who, size=9, bold=True, color=t.muted, caps=True, tracking=1.5)
            self.text(s, MARGIN, 1.7, 6.4, 2.8, title, max_pt=50, min_pt=26, color=tc, anchor=MSO_ANCHOR.BOTTOM,
                      **heavy)
            if sub:
                self.text(s, MARGIN, 4.65, 6.4, 0.8, sub, max_pt=18, min_pt=11, color=t.muted)
            chip = t.text if not t.dark else t.accent
            self.pill(s, MARGIN, 5.75, 2.2, 0.38, who, chip, align=PP_ALIGN.CENTER)
            self.pill(s, MARGIN + 2.35, 5.75, 2.0, 0.38, date, chip)
            self.hairline(s, MARGIN, H - 0.55, W - MARGIN, H - 0.55, mix(t.text, t.bg, 0.8))
        elif kind in ("waves", "neon"):
            self.art_background(s, seed=3, cover=True)
            self.text(s, MARGIN, 1.25, W - 2 * MARGIN, 0.35, who, size=11, bold=True, caps=True, tracking=2,
                      color=t.accent if kind == "neon" else t.muted, align=PP_ALIGN.CENTER, mirror=False)
            self.text(s, 1.4, 1.75, W - 2.8, 2.6, title, max_pt=60, min_pt=28, color="FFFFFF" if t.dark else tc,
                      align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, mirror=False, **heavy)
            if sub:
                self.text(s, 2.0, 4.4, W - 4.0, 0.6, sub, max_pt=18, min_pt=11, align=PP_ALIGN.CENTER,
                          color=mix(t.text, t.bg, 0.15), mirror=False)
            pw = 2.8
            self.pill(s, (W - pw) / 2, 5.2, pw, 0.44, date, t.accent if kind == "neon" else tc, mirror=False)
        elif kind == "slant":
            field = t.field or t.primary
            fg = readable_on(field)
            self.rect(s, 0, 0, W, H, field, mirror=False)
            px = W * 0.47
            if img:
                self.picture_fill(s, img, px, 0, W - px, H)
            else:
                p = art_mod.blobs(self.cache, [self._ac(1), self._ac(2), mix(self._ac(1), "FFFFFF", 0.4)],
                                  mix(field, self._ac(1), 0.35), seed=5, strength=0.8)
                self.picture(s, p, px, 0, W - px, H)
                self._orb(s, px + 1.6, 1.6, 3.4, ring=False)
            par = self.rect(s, px - 1.6, 0, 3.0, H, field, MSO_SHAPE.PARALLELOGRAM)
            par.adjustments[0] = 0.45
            stripe = self.rect(s, px + 0.55, 0, 0.7, H, t.accent, MSO_SHAPE.PARALLELOGRAM, alpha=0.9)
            stripe.adjustments[0] = 2.2
            if self.rtl:
                par.rotation = stripe.rotation = 180
            self.text(s, MARGIN, 0.55, 5, 0.3, who, size=9, bold=True, caps=True, tracking=1.5,
                      color=mix(fg, field, 0.25))
            self.text(s, MARGIN, 1.6, px - MARGIN - 0.3, 2.9, title, max_pt=52, min_pt=26, color=fg,
                      anchor=MSO_ANCHOR.BOTTOM, **heavy)
            self.rect(s, MARGIN, 4.65, 1.1, 0.08, t.accent)
            if sub:
                self.text(s, MARGIN, 4.9, px - MARGIN - 0.6, 0.8, sub, max_pt=17, min_pt=11,
                          color=mix(fg, field, 0.18))
            self.pill(s, MARGIN, 5.9, 2.6, 0.4, date, t.accent)
        elif kind == "confetti":
            self.confetti(s, 0.3, 0.3, 3.6, 2.2, 7, seed=3)
            self.confetti(s, W - 4.0, H - 2.6, 3.7, 2.3, 7, seed=4)
            self.confetti(s, W - 2.6, 0.4, 2.2, 1.2, 3, seed=5, scale=0.7)
            self.text(s, MARGIN, 2.0, W - 2 * MARGIN - 2.5, 2.4, title, max_pt=66, min_pt=30, color=t.primary,
                      anchor=MSO_ANCHOR.BOTTOM, **heavy)
            if sub:
                self.text(s, MARGIN, 4.55, W - 2 * MARGIN - 3.5, 0.9, sub, max_pt=26, min_pt=14, italic=True,
                          font="Georgia", color=t.text)
            self.text(s, MARGIN, 5.6, 6, 0.35, f"{who}  ·  {date}", size=11, color=t.muted, caps=True, tracking=1.5)
        elif kind == "mesh":
            self.art_background(s, seed=2, cover=True)
            pw, ph, px, py = 4.6, 5.2, W - MARGIN - 4.6 - 0.6, 1.15
            if img:
                self.shaped(s, img, px, py, pw, ph, "rounded")
            else:
                self._orb(s, px + 0.5, py + 1.0, 3.6, ring=False)
            self.text(s, W - MARGIN - 4.5, 0.6, 4.5, 0.4, who, max_pt=18, min_pt=11, font=t.display_font,
                      color=t.text, align=PP_ALIGN.RIGHT)
            self.text(s, MARGIN, 2.6, px - MARGIN - 0.3, 3.1, title, max_pt=60, min_pt=30, font=t.display_font,
                      color=t.text, anchor=MSO_ANCHOR.BOTTOM, spacing=0.9, heading=True)
            if sub:
                self.text(s, MARGIN, 5.85, px - MARGIN - 0.3, 0.8, sub, max_pt=18, min_pt=11, color=t.muted)
        elif kind in ("layers", "grid"):
            self.art_background(s, seed=2, cover=True)
            col = "FFFFFF" if t.dark else tc
            center = kind == "grid"
            al = PP_ALIGN.CENTER if center else PP_ALIGN.LEFT
            x0, tw = (1.2, W - 2.4) if center else (MARGIN, W * 0.62)
            self.text(s, x0, 0.65, tw, 0.35, who, size=11, bold=True, caps=True, tracking=2, color=t.accent,
                      align=al, mirror=not center)
            self.text(s, x0, 1.05, tw, 2.2, title, max_pt=58, min_pt=28, color=col, align=al,
                      anchor=MSO_ANCHOR.MIDDLE, mirror=not center, **heavy)
            if sub:
                self.text(s, x0, 3.3, tw, 0.6, sub, max_pt=18, min_pt=11, color=mix(t.text, t.bg, 0.2), align=al,
                          mirror=not center)
            pw = 2.8
            self.pill(s, (W - pw) / 2 if center else MARGIN, 4.0, pw, 0.44, date, t.accent, mirror=not center)
        elif kind == "rings":
            d = 7.4
            self.picture(s, art_mod.rings(self.cache, [self._ac(i) for i in range(3)]), W - d * 0.72, -0.4, d, d)
            if img:
                self.shaped(s, img, W - d * 0.72 + d * 0.27, -0.4 + d * 0.27, d * 0.46, d * 0.46, "circle")
            self.rect(s, MARGIN, 1.5, 0.9, 0.08, t.accent)
            self.text(s, MARGIN, 1.7, 6.6, 2.8, title, max_pt=54, min_pt=26, color=tc, anchor=MSO_ANCHOR.TOP,
                      **heavy)
            if sub:
                self.text(s, MARGIN, 4.6, 6.0, 0.8, sub, max_pt=18, min_pt=11, color=t.muted)
            self.text(s, MARGIN, H - 1.0, 6, 0.35, f"{who}  ·  {date}", size=10, color=t.muted, caps=True,
                      tracking=1.5)
        elif kind == "halftone":
            self.picture(s, art_mod.halftone(self.cache, self._ac(0), t.bg), W * 0.38, 0, W * 0.62, H)
            if img:
                self.shaped(s, img, W - 5.4, 1.0, 4.6, 5.0, "rounded")
            self.rect(s, MARGIN, 1.05, 2.6, 0.42, t.text)
            self.text(s, MARGIN, 1.05, 2.6, 0.42, who, size=11, bold=True, caps=True, tracking=1.5,
                      color=t.bg, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, MARGIN, 1.7, 7.0, 3.2, title, max_pt=64, min_pt=28, color=t.primary,
                      anchor=MSO_ANCHOR.TOP, **heavy)
            if sub:
                self.text(s, MARGIN, 5.0, 6.0, 0.8, sub, max_pt=18, min_pt=11, color=t.text)
            self.text(s, MARGIN, H - 0.9, 6, 0.35, date, size=10, bold=True, color=t.text, caps=True, tracking=1.5)
        elif kind == "glass":
            self.art_background(s, seed=2, cover=True)
            if img:
                self.shaped(s, img, W - 5.6, 0.9, 4.8, 5.7, "rounded")
            else:
                self._orb(s, W - 5.0, 1.1, 3.9, ring=False)
            self.glass_card(s, MARGIN - 0.1, 1.5, 7.4, 4.4)
            self.text(s, MARGIN + 0.35, 1.85, 6.5, 0.35, who, size=10, bold=True, caps=True, tracking=2,
                      color=t.accent if not t.dark else t.text)
            self.text(s, MARGIN + 0.35, 2.25, 6.5, 2.3, title, max_pt=50, min_pt=24, color=tc,
                      anchor=MSO_ANCHOR.MIDDLE, **heavy)
            if sub:
                self.text(s, MARGIN + 0.35, 4.6, 6.5, 0.6, sub, max_pt=17, min_pt=11, color=t.text)
            self.pill(s, MARGIN + 0.35, 5.25, 2.6, 0.4, date, t.accent)
        elif kind == "bands":
            if img:
                self.picture_fill(s, img, W * 0.55, 0, W * 0.45, H)
                cut = self.rect(s, W * 0.55 - 1.6, 0, 2.6, H, t.bg, MSO_SHAPE.PARALLELOGRAM)
                cut.adjustments[0] = 0.62
                st = self.rect(s, W * 0.55 + 0.55, 0, 0.5, H, self._ac(1), MSO_SHAPE.PARALLELOGRAM)
                st.adjustments[0] = 3.2
            else:
                self.bands(s, W * 0.6)
            self.rect(s, MARGIN, 1.3, 0.12, 3.4, t.accent)
            self.text(s, MARGIN + 0.4, 1.3, 6.6, 0.35, who, size=10, bold=True, caps=True, tracking=2, color=t.muted)
            self.text(s, MARGIN + 0.4, 1.7, 6.6, 2.4, title, max_pt=54, min_pt=26, color=tc,
                      anchor=MSO_ANCHOR.MIDDLE, **heavy)
            if sub:
                self.text(s, MARGIN + 0.4, 4.15, 6.4, 0.6, sub, max_pt=17, min_pt=11, color=t.muted)
            self.pill(s, MARGIN + 0.4, 5.4, 2.6, 0.42, date, t.field or t.primary)
        else:   # frame
            self.art_background(s, seed=4)
            bw, bh = 8.4, 3.5
            bx, by = (W - bw) / 2, 1.85
            self.rect(s, bx + 0.22, by + 0.22, bw, bh, mix(t.accent, t.bg, 0.55), mirror=False)
            box = self.rect(s, bx, by, bw, bh, t.surface, line=t.primary, mirror=False)
            box.line.width = Pt(2)
            self.rect(s, bx - 0.01, by - 0.42, 1.4, 0.42, t.accent, mirror=False)
            self.text(s, bx, by - 0.42, 1.4, 0.42, str(_dt.date.today().year), size=13, bold=True,
                      color=readable_on(t.accent), align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, mirror=False)
            self.text(s, bx + 0.6, by + 0.35, bw - 1.2, 1.9, title, max_pt=48, min_pt=24, color=tc,
                      align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, mirror=False, **heavy)
            self.hairline(s, bx + bw / 2 - 1.6, by + 2.4, bx + bw / 2 + 1.6, by + 2.4, mix(t.text, t.bg, 0.7))
            if sub:
                self.text(s, bx + 0.8, by + 2.5, bw - 1.6, 0.6, sub, max_pt=16, min_pt=10, color=t.muted,
                          align=PP_ALIGN.CENTER, mirror=False)
            self.text(s, bx + bw - 1.3, by + bh - 0.5, 1.1, 0.4, "›››››", size=16, bold=True, color=t.accent,
                      align=PP_ALIGN.RIGHT, mirror=False)
            self.text(s, MARGIN, H - 0.9, W - 2 * MARGIN, 0.35, f"{who}  ·  {date}", size=10, color=t.muted,
                      caps=True, tracking=1.5, align=PP_ALIGN.CENTER, mirror=False)
        return s

    def art_section(self, sl: Slide):
        t = self.t
        kind = t.art
        n = sum(1 for x in self.deck.slides[:next((i for i, x in enumerate(self.deck.slides) if x is sl), 0) + 1]
                if x.layout == "section")
        s = self.new_slide()
        tc = t.text if t.dark else t.primary
        heavy = dict(bold=kind != "mesh", heading=True, font=t.display_font, caps=t.caps, italic=t.italic,
                     spacing=0.9)
        num = f"{n:02d}"
        if kind == "slant":
            field = t.field or t.primary
            fg = readable_on(field)
            self.rect(s, 0, 0, W, H, field, mirror=False)
            px = W * 0.62
            p = art_mod.blobs(self.cache, [self._ac(1), self._ac(2), mix(self._ac(1), "FFFFFF", 0.4)],
                              mix(field, self._ac(1), 0.35), seed=5 + n, strength=0.8)
            self.picture(s, p, px, 0, W - px, H)
            par = self.rect(s, px - 1.4, 0, 2.6, H, field, MSO_SHAPE.PARALLELOGRAM)
            par.adjustments[0] = 0.45
            stripe = self.rect(s, px + 0.5, 0, 0.6, H, t.accent, MSO_SHAPE.PARALLELOGRAM)
            stripe.adjustments[0] = 2.2
            tc, tw = fg, px - MARGIN - 0.6
        elif kind == "network":
            p = art_mod.network(self.cache, self._ac(0), seed=n + 3)
            self.picture(s, p, W - 6.2, 0.3, 6.2, 4.6)
            tw = W - 2 * MARGIN - 4.5
        elif kind == "orb":
            self.art_background(s, seed=6 + n)
            self._orb(s, W - 4.6, 1.9, 3.3, tilt=12)
            tw = W - 2 * MARGIN - 4.8
        elif kind == "confetti":
            self.confetti(s, W - 4.2, 0.5, 3.8, 6.4, 10, seed=10 + n)
            tw = W - 2 * MARGIN - 4.4
        elif kind == "rings":
            d = 6.0
            self.picture(s, art_mod.rings(self.cache, [self._ac(i) for i in range(3)]), W - d * 0.6, H - d * 0.75,
                         d, d)
            tw = W - 2 * MARGIN - 3.8
        elif kind == "halftone":
            self.picture(s, art_mod.halftone(self.cache, self._ac(0), t.bg), W * 0.45, 0, W * 0.55, H)
            tw = W - 2 * MARGIN - 3.0
        elif kind == "bands":
            self.bands(s, W * 0.66)
            tw = W - 2 * MARGIN - 4.6
        elif kind == "glass":
            self.art_background(s, seed=6 + n, cover=True)
            self.glass_card(s, MARGIN - 0.2, 1.0, W - 2 * MARGIN - 2.0, 5.3)
            tw = W - 2 * MARGIN - 3.0
        elif kind == "mesh":
            self.art_background(s, seed=6 + n, cover=True)
            tw = W - 2 * MARGIN - 1.0
        else:
            self.art_background(s, seed=6 + n, cover=True)
            if kind == "frame":
                box = self.rect(s, MARGIN, 1.2, W - 2 * MARGIN, H - 2.4, t.surface, line=t.primary)
                box.line.width = Pt(2)
            tw = W - 2 * MARGIN - 1.0
        x = MARGIN + (0.5 if kind in ("frame", "glass") else 0)
        self.text(s, x, 1.35, 3.0, 1.3, num, max_pt=72, min_pt=40, bold=True, heading=True, font=t.display_font,
                  italic=t.italic, color=t.accent, anchor=MSO_ANCHOR.BOTTOM)
        self.text(s, x, 2.75, tw, 2.3, sl.title, max_pt=54, min_pt=26, color=tc if kind != "neon" else "FFFFFF",
                  anchor=MSO_ANCHOR.TOP, **heavy)
        if sl.subtitle:
            self.text(s, x, 5.15, tw, 0.8, sl.subtitle, max_pt=20, min_pt=12,
                      color=mix(tc, t.bg if kind != "slant" else (t.field or t.primary), 0.3))
        return s

    def art_echo(self, s):
        """A small piece of the cover's artwork on every content slide, kept clear of the title and body."""
        t = self.t
        kind = t.art
        if kind == "orb":
            p = art_mod.orb(self.cache, self._ac(0), self._ac(1), 700)
            self.picture(s, p, W - 1.05, -0.55, 1.6, 1.6)
            self.sparkle(s, W - 1.45, 0.75, 0.22, "FFFFFF" if t.dark else self._ac(0))
        elif kind == "network":
            p = art_mod.network(self.cache, mix(self._ac(0), t.bg, 0.35), seed=9, points=16)
            self.picture(s, p, W - 2.6, -0.1, 2.6, 1.6)
        elif kind == "waves":
            p = art_mod.waves(self.cache, [self._ac(i) for i in range(3)], t.bg, seed=7)
            self.picture_fill(s, p, 0, H - 0.6, W, 0.6, mirror=False)
        elif kind == "neon":
            p = art_mod.trails(self.cache, [self._ac(i) for i in range(4)], bg=t.bg, seed=8)
            self.picture_fill(s, p, 0, H - 0.5, W, 0.5, mirror=False)
        elif kind == "slant":
            a = self.rect(s, W - 1.6, 0, 1.0, 0.9, t.field or t.primary, MSO_SHAPE.PARALLELOGRAM)
            a.adjustments[0] = 0.5
            b = self.rect(s, W - 0.75, 0, 0.45, 0.9, t.accent, MSO_SHAPE.PARALLELOGRAM)
            b.adjustments[0] = 1.0
        elif kind == "confetti":
            self.confetti(s, W - 2.2, 0.15, 2.0, 1.0, 4, seed=21, scale=0.55)
        elif kind == "layers":
            p = art_mod.layers(self.cache, [self._ac(i) for i in range(4)], t.bg, w=1600, h=240, seed=9, top=0.25)
            self.picture(s, p, 0, H - 0.75, W, 0.75, mirror=False)
        elif kind == "grid":
            p = art_mod.grid(self.cache, self._ac(0), self._ac(1), t.bg)
            self.picture_fill(s, p, 0, H - 0.7, W, 0.7, mirror=False)
        elif kind == "rings":
            self.picture(s, art_mod.rings(self.cache, [self._ac(i) for i in range(3)]), W - 1.2, -0.9, 2.2, 2.2)
        elif kind == "halftone":
            self.picture(s, art_mod.halftone(self.cache, mix(self._ac(0), t.bg, 0.55), t.bg, corner="tr"),
                         W - 3.2, 0, 3.2, 1.6)
        elif kind == "bands":
            for i, (bx, bw) in enumerate(((W - 1.9, 0.9), (W - 0.95, 0.25), (W - 0.6, 0.6))):
                b = self.rect(s, bx, 0, bw, 0.95, self._ac(i), MSO_SHAPE.PARALLELOGRAM)
                b.adjustments[0] = 0.35 / bw
        elif kind == "glass":
            p = art_mod.blobs(self.cache, [self._ac(i) for i in range(3)], t.bg, seed=41,
                              strength=0.22 if not t.dark else 0.3)
            self.picture(s, p, 0, 0, W, H, mirror=False)
        elif kind == "mesh":
            p = art_mod.blobs(self.cache, [self._ac(i) for i in range(3)], t.bg, seed=31, strength=0.9)
            sh = self.picture(s, p, W - MARGIN - 0.55, 0.5, 0.55, 0.55)
        elif kind == "frame":
            f = self.rect(s, 0.25, 0.25, W - 0.5, H - 0.5, t.bg, line=mix(t.primary, t.bg, 0.55), mirror=False)
            f.fill.background()
            self.rect(s, 0.25, 0.25, 0.9, 0.12, t.accent, mirror=False)

    def signature_section(self, sl: Slide):
        t = self.t
        if t.art:
            return self.art_section(sl)
        field = t.field or t.primary
        fg = readable_on(field)
        s = self.new_slide()
        self.rect(s, 0, 0, W, H, field, mirror=False)
        n = sum(1 for x in self.deck.slides[:next((i for i, x in enumerate(self.deck.slides) if x is sl), 0) + 1]
                if x.layout == "section")
        self.meta_line(s, 0.5, self.deck.title, f"{n:02d}", mix(fg, field, 0.3))
        right = 3.6 if t.motif == "tiles" or t.cover == "geometric" else 0
        if right:
            pal = [field, t.accent, t.accent2, mix(field, "FFFFFF", 0.82)]
            self.tiles(s, W - right, 0, right, H, 2, 4, pal, seed=n)
        self.text(s, MARGIN, 1.6, W - 2 * MARGIN - right - 0.4, 3.4, sl.title, max_pt=60, min_pt=28, bold=True,
                  color=fg, font=t.display_font, caps=t.caps, anchor=MSO_ANCHOR.BOTTOM, spacing=0.9)
        if sl.subtitle:
            self.text(s, MARGIN, 5.2, W - 2 * MARGIN - right - 0.4, 1.0, sl.subtitle, max_pt=22, min_pt=13,
                      color=mix(fg, field, 0.2))
        self.rect(s, MARGIN, 1.35, 0.8, 0.07, t.accent if t.accent != field else fg)
        self.footer(s, on_dark=True)
        return s

    def _cover_centered(self, s, sl: Slide):
        t = self.t
        tw = W - 2 * 1.6
        self.rect(s, (W - 1.2) / 2, 2.05, 1.2, 0.09, t.accent, mirror=False)
        self.text(s, 1.6, 2.35, tw, 2.2, sl.title or self.deck.title, max_pt=56, min_pt=28, bold=True, heading=True,
                  color=t.primary if not t.dark else t.text, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
                  spacing=0.95)
        sub = sl.subtitle or self.deck.subtitle
        if sub:
            self.text(s, 1.6, 4.7, tw, 0.9, sub, max_pt=22, min_pt=14, color=t.muted, align=PP_ALIGN.CENTER)
        meta = " · ".join(x for x in [self.deck.author, _dt.date.today().strftime("%B %Y")] if x)
        self.text(s, 1.6, 6.0, tw, 0.4, meta, size=12, color=t.muted, align=PP_ALIGN.CENTER)
        self.logo(s, (W - 2.2) / 2, 0.7, 2.2, 0.7, on_dark=t.dark)
        if t.style not in ("clean", "rule", "minimal"):
            self.rect(s, -1.2, H - 1.6, 3.0, 3.0, t.accent, MSO_SHAPE.OVAL, alpha=0.12, mirror=False)
            self.rect(s, W - 1.6, -1.2, 3.0, 3.0, t.accent2, MSO_SHAPE.OVAL, alpha=0.12, mirror=False)
        if self.deck.watermark:
            self.text(s, MARGIN, H - 0.5, 6, 0.35, WATERMARK, size=9, color=t.muted)
        return s

    def l_section(self, sl: Slide):
        t = self.t
        if t.cover:
            return self.signature_section(sl)
        s = self.new_slide(dark_bg=True)
        sb = self.strong_bg
        fg = readable_on(sb)
        self.text(s, MARGIN, 2.95, W - 2 * MARGIN - 2, 1.6, sl.title, max_pt=48, min_pt=28, bold=True,
                  heading=True, color=fg)
        if sl.subtitle:
            self.text(s, MARGIN, 4.6, W - 2 * MARGIN - 2, 1.0, sl.subtitle, max_pt=22, min_pt=14,
                      color=mix(fg, sb, 0.25))
        self.rect(s, MARGIN, 2.7, 0.9, 0.09, fg if t.dark else t.accent)
        self.rect(s, W - 3.0, -0.8, 4.2, 4.2, mix(sb, fg, 0.3), MSO_SHAPE.OVAL, alpha=0.25)
        self.footer(s, on_dark=True)
        return s

    def l_bullets(self, sl: Slide, numbered=False):
        s = self.new_slide()
        self.decorate(s, sl)
        chars = sum(len(b) for b in sl.bullets)
        v = self.var(sl, "bullets") if sl.layout == "bullets" else 0
        if not numbered and 2 <= len(sl.bullets) <= 6 and chars <= 480 and v == 1:
            return self._bullets_cards(s, sl)
        if not numbered and 1 <= len(sl.bullets) <= 5 and chars <= 420 and v == 2:
            return self._bullets_panel(s, sl)
        if not numbered and 1 <= len(sl.bullets) <= 5 and chars <= 420:
            # side panel with a large icon keeps short slides from looking empty
            pw = W * 0.34
            px = W - pw
            panel = mix(self.t.accent, self.t.bg, 0.86) if not self.t.dark else self.t.surface
            self.rect(s, px, 0, pw, H, panel)
            self.rect(s, px, 0, 0.08, H, self.t.accent)
            ic = 2.2
            self.icon(s, sl.icon or sl.image_query or sl.title, px + (pw - ic) / 2, (H - ic) / 2 - 0.2, ic, color=self.t.accent)
            tw = px - MARGIN - 0.5
            self.title(s, sl, w=tw)
            self.text(s, MARGIN, BODY_Y + 0.1, tw, BODY_BOTTOM - BODY_Y - 0.1, sl.bullets, max_pt=28, min_pt=14,
                      bullets=True, gap=0.6, anchor=MSO_ANCHOR.MIDDLE if self.t.cover else MSO_ANCHOR.TOP)
            return s
        icon_w = 0.0
        if sl.icon:
            self.icon(s, sl.icon, W - MARGIN - 0.9, TITLE_Y + 0.1, 0.9, color=self.t.accent,
                      circle=mix(self.t.accent, self.t.bg, 0.85))
            icon_w = 1.1
        self.title(s, sl, w=W - 2 * MARGIN - icon_w)
        self.text(s, MARGIN, BODY_Y + 0.1, W - 2 * MARGIN - 0.5, BODY_BOTTOM - BODY_Y - 0.1, sl.bullets,
                  max_pt=26, min_pt=14, bullets=not numbered, numbered=numbered, gap=0.55)
        return s

    def _bullets_cards(self, s, sl: Slide):
        """Each point in its own numbered card, two columns."""
        t = self.t
        self.title(s, sl)
        items = sl.bullets[:6]
        n = len(items)
        cols = 2 if n > 3 else 1
        rows = (n + cols - 1) // cols
        gap = 0.3
        cw = (W - 2 * MARGIN - gap * (cols - 1)) / cols
        avail = BODY_BOTTOM - BODY_Y
        ch = min(1.45, (avail - gap * (rows - 1)) / rows)
        y0 = BODY_Y + (avail - (ch * rows + gap * (rows - 1))) * 0.3
        nums = [t.primary, t.accent, t.accent2]
        for i, b in enumerate(items):
            r, c = (i % rows, i // rows) if cols == 2 else (i, 0)
            x, y = MARGIN + c * (cw + gap), y0 + r * (ch + gap)
            self.card(s, x, y, cw, ch)
            col = nums[i % 3] if not t.dark else t.accent
            self.text(s, x + 0.25, y, 0.9, ch, f"{i + 1:02d}", max_pt=30, min_pt=16, bold=True, heading=True,
                      color=col, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x + 1.15, y + 0.12, cw - 1.4, ch - 0.24, b, max_pt=20, min_pt=12,
                      anchor=MSO_ANCHOR.MIDDLE)
        return s

    def _bullets_panel(self, s, sl: Slide):
        """The title on a strong colour panel, the points beside it."""
        t = self.t
        pw = W * 0.36
        sb = self.strong_bg
        fg = readable_on(sb)
        self.rect(s, 0, 0, pw, H, sb)
        self.rect(s, MARGIN, 1.6, 0.9, 0.08, fg if t.dark else t.accent)
        self.text(s, MARGIN, 1.85, pw - MARGIN - 0.45, 3.4, sl.title, max_pt=36, min_pt=20, bold=True,
                  heading=True, color=fg, spacing=1.0)
        if sl.icon:
            self.icon(s, sl.icon, MARGIN, H - 1.9, 0.9, color=fg)
        x = pw + 0.6
        self.text(s, x, 1.0, W - x - MARGIN, BODY_BOTTOM - 1.2, sl.bullets, max_pt=26, min_pt=14,
                  bullets=True, gap=0.75, anchor=MSO_ANCHOR.MIDDLE)
        return s

    def l_agenda(self, sl: Slide):
        if self.t.art and 1 <= len(sl.bullets) <= 8:
            return self._agenda_art(sl)
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.bullets[:10]
        cols = 2 if len(items) > 5 else 1
        per = (len(items) + cols - 1) // cols
        cw = (W - 2 * MARGIN - 0.5 * (cols - 1)) / cols
        rh = min(0.85, (BODY_BOTTOM - BODY_Y) / max(1, per))
        for i, it in enumerate(items):
            c, r = divmod(i, per)
            x = MARGIN + c * (cw + 0.5)
            y = BODY_Y + 0.1 + r * rh
            self.rect(s, x, y + 0.08, 0.55, 0.55, self.t.primary, MSO_SHAPE.OVAL)
            self.text(s, x, y + 0.08, 0.55, 0.55, str(i + 1), size=16, bold=True,
                      color=readable_on(self.t.primary), align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x + 0.75, y, cw - 0.8, rh, it, max_pt=22, min_pt=13, anchor=MSO_ANCHOR.MIDDLE)
        return s

    def _agenda_art(self, sl: Slide):
        """A colour panel with the title set big and turned on its side, the items as numbered rows."""
        t = self.t
        s = self.new_slide()
        pw = 3.6
        field = t.field or (t.surface if t.dark else t.primary)
        fg = readable_on(field)
        self.rect(s, 0, 0, pw, H, field)
        if t.art in ("orb", "glass", "mesh"):
            p = art_mod.orb(self.cache, self._ac(0), self._ac(1), 700)
            self.picture(s, p, pw - 1.3, H - 1.9, 2.3, 2.3)
        elif t.art in ("confetti",):
            self.confetti(s, 0.2, H - 2.0, pw - 0.4, 1.8, 5, seed=13, scale=0.7)
        cx, cy, bw, bh = pw / 2, H / 2, H - 1.2, 1.9
        tb, _ = self.text(s, cx - bw / 2, cy - bh / 2, bw, bh, sl.title or "Agenda", max_pt=72, min_pt=30, bold=True,
                          heading=True, font=t.display_font, caps=True, italic=t.italic, color=fg,
                          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, spacing=0.9)
        tb.rotation = 270
        items = sl.bullets[:8]
        n = len(items)
        x0 = pw + 0.9
        avail = H - 1.6
        rh = min(1.1, avail / n)
        y0 = (H - rh * n) / 2
        rule = mix(t.text, t.bg, 0.8)
        for i, it in enumerate(items):
            y = y0 + i * rh
            self.text(s, x0, y, 1.3, rh, f"{i + 1:02d}", max_pt=40, min_pt=16, bold=True, heading=True,
                      font=t.display_font, italic=t.italic, color=t.accent, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x0 + 1.4, y, W - x0 - 1.4 - MARGIN, rh, it, max_pt=24, min_pt=13, bold=True,
                      color=t.text, anchor=MSO_ANCHOR.MIDDLE)
            if i < n - 1:
                self.hairline(s, x0, y + rh, W - MARGIN, y + rh, rule)
        self.footer(s)
        return s

    def l_bullets_image(self, sl: Slide):
        t = self.t
        img = self.dir / sl.image.path if (sl.image and sl.image.path and not sl.video) else None
        if t.art and img is not None and img.exists():
            s = self.new_slide()
            self.decorate(s, sl)
            shape = "circle" if t.art in ("orb", "rings", "glass") else "rounded"
            if shape == "circle":
                d = 4.9
                x, y = W - MARGIN - d, (H - d) / 2 + 0.15
                self.rect(s, x - 0.35, y + 0.3, d, d, mix(t.accent, t.bg, 0.25), MSO_SHAPE.OVAL)
                self.shaped(s, img, x, y, d, d, "circle")
            else:
                pw, ph = 4.7, 5.3
                x, y = W - MARGIN - pw, (H - ph) / 2 + 0.15
                off = self.rect(s, x + 0.3, y + 0.3, pw, ph, t.accent, MSO_SHAPE.ROUNDED_RECTANGLE)
                off.adjustments[0] = 0.12
                self.shaped(s, img, x, y, pw, ph, "rounded")
            cr = sl.image.credit
            if cr:
                entry = f"{cr} — {sl.image.landing_url or sl.image.url}"
                if sl.image.license.startswith("CC BY") and entry not in self.credits:
                    self.credits.append(entry)
                self.text(s, x, H - 0.75, W - MARGIN - x, 0.3, cr, size=8, color=t.muted,
                          align=PP_ALIGN.RIGHT if not self.rtl else PP_ALIGN.LEFT)
            tw = x - MARGIN - 0.8
            self.title(s, sl, w=tw)
            self.text(s, MARGIN, BODY_Y + 0.1, tw, BODY_BOTTOM - BODY_Y - 0.1, sl.bullets, max_pt=26, min_pt=13,
                      bullets=True, gap=0.6, anchor=MSO_ANCHOR.MIDDLE)
            return s
        s = self.new_slide()
        img_w = W * 0.42
        self.decorate(s, sl)          # first, so the photo sits on top of any band or corner shape
        self.image(sl, s, W - img_w, 0, img_w, H)
        tw = W - img_w - MARGIN - 0.5
        self.title(s, sl, w=tw)
        self.text(s, MARGIN, BODY_Y + 0.1, tw, BODY_BOTTOM - BODY_Y - 0.1, sl.bullets, max_pt=28, min_pt=13,
                  bullets=True, gap=0.6, anchor=MSO_ANCHOR.MIDDLE if self.t.cover else MSO_ANCHOR.TOP)
        return s

    def l_image_full(self, sl: Slide):
        s = self.new_slide()
        if not self.image(sl, s, 0, 0, W, H, caption=False):
            sl.bullets = sl.bullets or ([sl.subtitle] if sl.subtitle else [])
            return self.l_bullets(sl)
        self.rect(s, 0, H - 2.3, W, 2.3, "000000", alpha=0.55, mirror=False)
        self.text(s, MARGIN, H - 2.15, W - 2 * MARGIN, 1.1, sl.title, max_pt=40, min_pt=24, bold=True,
                  heading=True, color="FFFFFF", anchor=MSO_ANCHOR.BOTTOM)
        if sl.subtitle:
            self.text(s, MARGIN, H - 1.0, W - 2 * MARGIN, 0.6, sl.subtitle, max_pt=18, min_pt=12, color="E5E7EB")
        if sl.image and sl.image.credit:
            self.text(s, W - MARGIN - 5, H - 0.4, 5, 0.3, sl.image.credit, size=8, color="D1D5DB",
                      align=PP_ALIGN.RIGHT)
        return s

    def card(self, s, x, y, w, h, fill=None):
        t = self.t
        if fill:
            return self.rect(s, x, y, w, h, fill, MSO_SHAPE.ROUNDED_RECTANGLE)
        if t.cards == "outline":
            return self.rect(s, x, y, w, h, t.bg, MSO_SHAPE.ROUNDED_RECTANGLE,
                             line=mix(t.primary, t.bg, 0.55 if not t.dark else 0.35))
        if t.cards == "tint":
            return self.rect(s, x, y, w, h, mix(t.surface, t.accent, 0.16 if t.dark else 0.08),
                             MSO_SHAPE.ROUNDED_RECTANGLE)
        sh = self.rect(s, x, y, w, h, t.surface if not t.dark or t.cards != "shadow" else mix(t.surface, "FFFFFF", 0.04),
                       MSO_SHAPE.ROUNDED_RECTANGLE)
        if t.cards == "shadow":
            sp = sh._element.spPr
            eff = sp.find(qn("a:effectLst"))
            if eff is None:
                eff = etree.SubElement(sp, qn("a:effectLst"))
            sd = etree.SubElement(eff, qn("a:outerShdw"), blurRad="190500", dist="38100", dir="5400000",
                                  algn="t", rotWithShape="0")
            clr = etree.SubElement(sd, qn("a:srgbClr"), val="000000")
            etree.SubElement(clr, qn("a:alpha"), val="22000" if not t.dark else "45000")
        return sh

    def l_two_column(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = (sl.items + [type(sl.items[0])() if sl.items else None] * 2)[:2] if sl.items else []
        if not items or items[0] is None:
            return self.l_bullets(sl)
        cw = (W - 2 * MARGIN - 0.4) / 2
        avail = BODY_BOTTOM - BODY_Y
        bodies = [[l for l in (it.text if it else "").split("\n") if l.strip()] for it in items]
        need = max(self.measure(b, cw - 0.6, avail - 1.55, 24, 12, bullets=len(b) > 1, gap=0.45)[1]
                   for b in bodies if b) if any(bodies) else 1.0
        ch = min(avail, max(3.0, 1.55 + need + 0.3))
        y0 = BODY_Y + (avail - ch) * 0.35
        for i, it in enumerate(items):
            if it is None:
                continue
            x = MARGIN + i * (cw + 0.4)
            self.card(s, x, y0, cw, ch)
            self.rect(s, x + 0.35, y0 + 0.35, 0.6, 0.07, self.t.accent if i == 0 else self.t.accent2)
            self.text(s, x + 0.3, y0 + 0.5, cw - 0.6, 0.8, it.title, max_pt=24, min_pt=16, bold=True,
                      heading=True, color=self.t.primary if not self.t.dark else self.t.text)
            self.text(s, x + 0.3, y0 + 1.35, cw - 0.6, ch - 1.55, bodies[i], max_pt=24, min_pt=12,
                      bullets=len(bodies[i]) > 1, gap=0.45)
        return s

    def l_comparison(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        if self.var(sl, "comparison") == 1:
            return self._comparison_versus(s, sl)
        cw = (W - 2 * MARGIN - 0.4) / 2
        avail = BODY_BOTTOM - BODY_Y
        need = max([self.measure(b, cw - 0.6, avail - 1.3, 24, 12, bullets=True, gap=0.5)[1]
                    for b in (sl.left_bullets, sl.right_bullets) if b] or [1.0])
        ch = min(avail, max(3.0, 1.1 + need + 0.3))
        y0 = BODY_Y + (avail - ch) * 0.35
        sides = [(sl.left, sl.left_bullets, self.t.accent), (sl.right, sl.right_bullets, self.t.accent2)]
        for i, (head, bl, col) in enumerate(sides):
            x = MARGIN + i * (cw + 0.4)
            self.card(s, x, y0, cw, ch)
            self.rect(s, x, y0, cw, 0.85, col, MSO_SHAPE.ROUNDED_RECTANGLE)
            self.rect(s, x, y0 + 0.5, cw, 0.35, col)
            self.text(s, x + 0.3, y0 + 0.08, cw - 0.6, 0.7, (head.title if head else "") or "",
                      max_pt=22, min_pt=14, bold=True, heading=True, color=readable_on(col),
                      anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x + 0.3, y0 + 1.1, cw - 0.6, ch - 1.3, bl, max_pt=24, min_pt=12, bullets=True,
                      gap=0.5)
        return s

    def l_icon_grid(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.items[:6]
        if not items:
            return self.l_bullets(sl)
        n = len(items)
        if self.var(sl, "icon_grid") == 1 and 2 <= n <= 4:
            return self._icon_rows(s, items)
        cols = 3 if n in (3, 5, 6) else (2 if n in (2, 4) else n)
        rows = (n + cols - 1) // cols
        gap = 0.35
        cw = (W - 2 * MARGIN - gap * (cols - 1)) / cols
        avail = BODY_BOTTOM - BODY_Y
        ch_max = (avail - gap * (rows - 1)) / rows
        horizontal = rows == 2 or n == 4
        if horizontal:
            tw = cw - 0.75 - 0.85
            need = max(self.measure(it.text, tw, ch_max - 1.05, 19, 11)[1] for it in items) if any(
                it.text for it in items) else 0.3
            ch = min(ch_max, max(1.5, 1.05 + need))
        else:
            need = max(self.measure(it.text, cw - 0.6, ch_max - 2.4, 20, 12)[1] for it in items) if any(
                it.text for it in items) else 0.3
            # one row of cards fills most of the slide, like a designed layout, not a strip at the top
            ch = min(ch_max, max(3.3 if rows == 1 else 2.6, 2.5 + need))
        y_start = BODY_Y + (avail - (ch * rows + gap * (rows - 1))) * 0.35
        for i, it in enumerate(items):
            r, c = divmod(i, cols)
            x = MARGIN + c * (cw + gap)
            y = y_start + r * (ch + gap)
            self.card(s, x, y, cw, ch)
            ic = 0.75 if horizontal else 0.95
            if horizontal:
                self.icon(s, it.icon or it.title, x + 0.3, y + 0.3, ic, circle=mix(self.t.accent, self.t.surface, 0.8))
                tx, tw = x + 0.3 + ic + 0.25, cw - ic - 0.85
                self.text(s, tx, y + 0.25, tw, 0.6, it.title, max_pt=22, min_pt=13, bold=True, heading=True,
                          color=self.t.primary if not self.t.dark else self.t.text)
                self.text(s, tx, y + 0.85, tw, ch - 1.05, it.text, max_pt=19, min_pt=11, color=self.t.muted)
            else:
                self.icon(s, it.icon or it.title, x + 0.35, y + 0.4, ic, circle=mix(self.t.accent, self.t.surface, 0.8))
                self.text(s, x + 0.3, y + 1.55, cw - 0.6, 0.7, it.title, max_pt=24, min_pt=14, bold=True,
                          heading=True, color=self.t.primary if not self.t.dark else self.t.text)
                self.text(s, x + 0.3, y + 2.25, cw - 0.6, ch - 2.4, it.text, max_pt=20, min_pt=12,
                          color=self.t.muted)
        return s

    def _icon_rows(self, s, items):
        """Icon list: one row per item with a thin divider, no cards."""
        t = self.t
        n = len(items)
        avail = BODY_BOTTOM - BODY_Y
        rh = min(1.5, avail / n)
        y0 = BODY_Y + (avail - rh * n) * 0.3
        line = mix(t.muted, t.bg, 0.82)
        for i, it in enumerate(items):
            y = y0 + i * rh
            ic = min(0.85, rh - 0.4)
            self.icon(s, it.icon or it.title, MARGIN, y + (rh - ic) / 2, ic, circle=mix(t.accent, t.bg, 0.82))
            self.text(s, MARGIN + ic + 0.35, y + 0.1, 3.6, rh - 0.2, it.title, max_pt=24, min_pt=13, bold=True,
                      heading=True, color=t.primary if not t.dark else t.text, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, MARGIN + ic + 4.2, y + 0.1, W - 2 * MARGIN - ic - 4.2, rh - 0.2, it.text, max_pt=20,
                      min_pt=11, color=t.muted, anchor=MSO_ANCHOR.MIDDLE)
            if i < n - 1:
                from pptx.enum.shapes import MSO_CONNECTOR
                ln = s.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(MARGIN), Inches(y + rh),
                                            Inches(W - MARGIN), Inches(y + rh))
                ln.line.color.rgb = rgb(line)
                ln.line.width = Pt(0.75)
                st = ln._element.find(qn("p:style"))
                if st is not None:          # the default style adds a soft shadow to the line
                    ln._element.remove(st)
        return s

    def l_stats(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.items[:4]
        if not items:
            return self.l_bullets(sl)
        n = len(items)
        if self.var(sl, "stats") == 1:
            return self._stats_band(s, items)
        if self.t.cover:
            return self._stats_rules(s, items)
        gap = 0.35
        cw = (W - 2 * MARGIN - gap * (n - 1)) / n
        ch = 3.6 if any(it.text for it in items) else 3.0
        y = BODY_Y + (BODY_BOTTOM - BODY_Y - ch) / 2 - 0.1
        cols = [self.t.primary, self.t.accent, self.t.accent2, self.t.muted]
        for i, it in enumerate(items):
            x = MARGIN + i * (cw + gap)
            self.card(s, x, y, cw, ch)
            self.rect(s, x, y, 0.12, ch, cols[i % 4])
            self.text(s, x + 0.3, y + 0.35, cw - 0.5, 1.4, it.value or "—", max_pt=54, min_pt=24, bold=True,
                      heading=True, color=cols[i % 4] if not self.t.dark else self.t.accent,
                      anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x + 0.3, y + 1.85, cw - 0.5, 0.7, it.title, max_pt=20, min_pt=12, bold=True)
            if it.text:
                self.text(s, x + 0.3, y + 2.55, cw - 0.5, ch - 2.7, it.text, max_pt=15, min_pt=10,
                          color=self.t.muted)
        return s

    def _stats_rules(self, s, items):
        """Big numbers in the theme's display type, each under a thin rule with a short accent mark."""
        t = self.t
        n = len(items)
        gap = 0.5
        cw = (W - 2 * MARGIN - gap * (n - 1)) / n
        has_text = any(it.text for it in items)
        bh = 3.6 if has_text else 3.0
        y = BODY_Y + (BODY_BOTTOM - BODY_Y - bh) / 2
        rule = mix(t.text, t.bg, 0.7)
        cols = [t.primary if not t.dark else t.text, t.accent, t.accent2, t.muted]
        for i, it in enumerate(items):
            x = MARGIN + i * (cw + gap)
            self.hairline(s, x, y, x + cw, y, rule)
            self.rect(s, x, y - 0.03, 0.7, 0.06, t.accent)
            if t.motif == "meta":
                self.text(s, x, y + 0.18, cw, 0.3, f"{i + 1:02d}", size=9, color=t.muted, font=t.meta_font,
                          tracking=1.5)
            self.text(s, x, y + 0.5, cw, 1.6, it.value or "—", max_pt=72, min_pt=28, bold=True, heading=True,
                      font=t.display_font, color=cols[i % 4] if i == 0 or not t.dark else t.text,
                      anchor=MSO_ANCHOR.MIDDLE, spacing=0.9)
            self.text(s, x, y + 2.15, cw, 0.6, it.title, max_pt=20, min_pt=12, bold=True,
                      color=t.primary if not t.dark else t.text)
            if it.text:
                self.text(s, x, y + 2.75, cw, bh - 2.8, it.text, max_pt=15, min_pt=10, color=t.muted)
        return s

    def _stats_band(self, s, items):
        """Big numbers on a full-width colour band, split by thin lines."""
        sb = self.strong_bg
        fg = readable_on(sb)
        n = len(items)
        bh = 3.4 if any(it.text for it in items) else 2.8
        y = BODY_Y + (BODY_BOTTOM - BODY_Y - bh) / 2
        self.rect(s, 0, y, W, bh, sb, mirror=False)
        cw = (W - 2 * MARGIN) / n
        for i, it in enumerate(items):
            x = MARGIN + i * cw
            if i:
                self.rect(s, x, y + 0.45, 0.02, bh - 0.9, mix(fg, sb, 0.6))
            self.text(s, x + 0.3, y + 0.3, cw - 0.6, 1.3, it.value or "—", max_pt=60, min_pt=24, bold=True,
                      heading=True, color=fg, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x + 0.3, y + 1.65, cw - 0.6, 0.6, it.title, max_pt=20, min_pt=12, bold=True, color=fg)
            if it.text:
                self.text(s, x + 0.3, y + 2.25, cw - 0.6, bh - 2.45, it.text, max_pt=15, min_pt=10,
                          color=mix(fg, sb, 0.25))
        return s

    def l_process(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.items[:6]
        if not items:
            return self.l_bullets(sl, numbered=True)
        n = len(items)
        if self.var(sl, "process") == 1 and 2 <= n <= 5:
            return self._process_arrows(s, items)
        if self.t.cover:
            return self._process_signature(s, items)
        gap = 0.25
        cw = (W - 2 * MARGIN - gap * (n - 1)) / n
        block = 3.9
        y = BODY_Y + max(0.2, (BODY_BOTTOM - BODY_Y - block) / 2)
        self.rect(s, MARGIN + cw / 2, y + 0.42, W - 2 * MARGIN - cw, 0.05, mix(self.t.accent, self.t.bg, 0.5))
        order = list(enumerate(items))
        for i, it in order:
            x = MARGIN + i * (cw + gap)
            self.rect(s, x + cw / 2 - 0.45, y, 0.9, 0.9, self.t.primary if i % 2 == 0 else self.t.accent,
                      MSO_SHAPE.OVAL)
            col = self.t.primary if i % 2 == 0 else self.t.accent
            self.text(s, x + cw / 2 - 0.45, y, 0.9, 0.9, str(i + 1), size=24, bold=True, color=readable_on(col),
                      align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x, y + 1.15, cw, 0.9, it.title, max_pt=24, min_pt=13, bold=True, heading=True,
                      align=PP_ALIGN.CENTER, color=self.t.primary if not self.t.dark else self.t.text)
            self.text(s, x, y + 2.05, cw, block - 2.05, it.text, max_pt=19, min_pt=11,
                      align=PP_ALIGN.CENTER, color=self.t.muted)
        return s

    def _process_signature(self, s, items):
        """Steps as open columns: a big step number in the display type over a thin rule, then the words."""
        t = self.t
        n = len(items)
        gap = 0.45
        cw = (W - 2 * MARGIN - gap * (n - 1)) / n
        has_text = any(it.text for it in items)
        bh = 4.2 if has_text else 3.0
        y = BODY_Y + (BODY_BOTTOM - BODY_Y - bh) / 2 + 0.45
        rule = mix(t.text, t.bg, 0.7)
        for i, it in enumerate(items):
            x = MARGIN + i * (cw + gap)
            col = t.accent if i == n - 1 else (t.primary if not t.dark else t.text)
            self.text(s, x, y, cw, 1.4, f"{i + 1:02d}", max_pt=72, min_pt=30, bold=True, heading=True,
                      font=t.display_font or None, color=col, anchor=MSO_ANCHOR.BOTTOM, spacing=0.85)
            self.hairline(s, x, y + 1.6, x + cw, y + 1.6, rule)
            self.rect(s, x, y + 1.57, 0.6, 0.06, t.accent)
            self.text(s, x, y + 1.8, cw, 0.8, it.title, max_pt=24, min_pt=13, bold=True, heading=True,
                      color=t.primary if not t.dark else t.text)
            if it.text:
                self.text(s, x, y + 2.6, cw, bh - 2.6, it.text, max_pt=19, min_pt=11, color=t.muted)
        return s

    def _timeline_signature(self, s, items):
        """Years set big in the display type above one long rule, the event under each."""
        t = self.t
        n = len(items)
        cw = (W - 2 * MARGIN) / n
        ly = BODY_Y + (BODY_BOTTOM - BODY_Y) * 0.5
        self.hairline(s, MARGIN, ly, W - MARGIN, ly, mix(t.text, t.bg, 0.55), pt=1.25)
        for i, it in enumerate(items):
            x = MARGIN + i * cw
            last = i == n - 1
            self.text(s, x, ly - 1.55, cw - 0.25, 1.35, it.value, max_pt=60, min_pt=22, bold=True, heading=True,
                      font=t.display_font or None, color=t.accent if last else (t.primary if not t.dark else t.text),
                      anchor=MSO_ANCHOR.BOTTOM, spacing=0.85)
            self.rect(s, x + 0.02, ly - 0.13, 0.26, 0.26, t.accent if last else t.bg, MSO_SHAPE.OVAL,
                      line=t.accent)
            self.text(s, x, ly + 0.35, cw - 0.3, 0.75, it.title, max_pt=22, min_pt=12, bold=True,
                      color=t.primary if not t.dark else t.text)
            if it.text:
                self.text(s, x, ly + 1.1, cw - 0.3, BODY_BOTTOM - ly - 1.1, it.text, max_pt=18, min_pt=10,
                          color=t.muted)
        return s

    def _team_signature(self, s, items):
        """People as large initial discs in the theme colours, names in the display type."""
        t = self.t
        n = len(items)
        gap = 0.5
        cw = (W - 2 * MARGIN - gap * (n - 1)) / n
        d = min(2.0, cw - 0.6)
        bh = d + 1.6
        y = BODY_Y + (BODY_BOTTOM - BODY_Y - bh) / 2 + 0.1
        pal = [c for c in (t.field or t.primary, t.accent, t.accent2, t.primary, t.muted)
               if contrast(c, t.bg) >= 1.6] or [t.accent]
        for i, it in enumerate(items):
            x = MARGIN + i * (cw + gap)
            col = pal[i % len(pal)]
            self.rect(s, x + (cw - d) / 2, y, d, d, col, MSO_SHAPE.OVAL)
            initials = "".join(w[0] for w in it.title.split()[:2]).upper() or "?"
            self.text(s, x + (cw - d) / 2, y, d, d, initials, size=int(d * 22), bold=True, heading=True,
                      font=t.display_font or None, color=readable_on(col), align=PP_ALIGN.CENTER,
                      anchor=MSO_ANCHOR.MIDDLE)
            self.text(s, x, y + d + 0.3, cw, 0.6, it.title, max_pt=24, min_pt=13, bold=True, heading=True,
                      font=t.display_font or None, align=PP_ALIGN.CENTER,
                      color=t.primary if not t.dark else t.text)
            if it.text:
                self.text(s, x, y + d + 0.95, cw, 0.4, it.text, size=11, color=t.muted, font=t.meta_font,
                          caps=True, tracking=1.5, align=PP_ALIGN.CENTER)
        return s

    def _process_arrows(self, s, items):
        """Steps as a row of arrows in alternating colours, the detail under each."""
        t = self.t
        n = len(items)
        gap = 0.08
        cw = (W - 2 * MARGIN - gap * (n - 1)) / n
        y = BODY_Y + 0.45
        ah = 1.35
        cols = [t.primary, t.accent, t.accent2] if not t.dark else [t.accent, mix(t.accent, t.bg, 0.3), t.accent2]
        for i, it in enumerate(items):
            x = MARGIN + i * (cw + gap)
            col = cols[i % len(cols)]
            shape = MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON
            sh = self.rect(s, x, y, cw + (0.35 if i < n - 1 else 0), ah, col, shape)
            sh.adjustments[0] = 0.3          # a shallow point leaves room for the words
            if self.rtl:
                sh.rotation = 180
            fg = readable_on(col)
            pad = 0.6 if i else 0.25
            self.text(s, x + pad, y + 0.1, cw - pad - 0.3, 0.4, f"{i + 1:02d}", size=13, bold=True, color=fg)
            self.text(s, x + pad, y + 0.45, cw - pad - 0.3, ah - 0.55, it.title, max_pt=20, min_pt=11, bold=True,
                      heading=True, color=fg, anchor=MSO_ANCHOR.TOP)
            self.text(s, x + 0.1, y + ah + 0.35, cw - 0.2, BODY_BOTTOM - y - ah - 0.4, it.text, max_pt=19,
                      min_pt=11, color=t.muted)
        return s

    def l_timeline(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.items[:6]
        if not items:
            return self.l_bullets(sl)
        n = len(items)
        if self.var(sl, "timeline") == 1 and 3 <= n <= 6:
            return self._timeline_zigzag(s, items)
        if self.t.cover:
            return self._timeline_signature(s, items)
        cw = (W - 2 * MARGIN) / n
        ly = BODY_Y + max(1.35, (BODY_BOTTOM - BODY_Y - 3.6) / 2 + 1.1)
        self.rect(s, MARGIN, ly, W - 2 * MARGIN, 0.06, self.t.primary if not self.t.dark else self.t.muted)
        for i, it in enumerate(items):
            x = MARGIN + i * cw
            self.text(s, x, ly - 1.15, cw, 0.8, it.value, max_pt=28, min_pt=14, bold=True, heading=True,
                      color=self.t.accent, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM)
            self.rect(s, x + cw / 2 - 0.16, ly - 0.13, 0.32, 0.32, self.t.accent, MSO_SHAPE.OVAL)
            self.text(s, x + 0.1, ly + 0.45, cw - 0.2, 0.8, it.title, max_pt=22, min_pt=12, bold=True,
                      align=PP_ALIGN.CENTER)
            self.text(s, x + 0.1, ly + 1.25, cw - 0.2, BODY_BOTTOM - ly - 1.3, it.text, max_pt=18, min_pt=10,
                      align=PP_ALIGN.CENTER, color=self.t.muted)
        return s

    def _timeline_zigzag(self, s, items):
        """Events alternate above and below a centre line, each in a small card."""
        t = self.t
        n = len(items)
        cw = (W - 2 * MARGIN) / n
        ly = BODY_Y + (BODY_BOTTOM - BODY_Y) / 2
        self.rect(s, MARGIN, ly - 0.03, W - 2 * MARGIN, 0.06, mix(t.primary, t.bg, 0.4))
        bw = min(cw * 1.6, 3.4)
        bh = min(1.75, (BODY_BOTTOM - BODY_Y) / 2 - 0.45)
        for i, it in enumerate(items):
            cx = MARGIN + i * cw + cw / 2
            up = i % 2 == 0
            col = t.accent if up else t.accent2
            self.rect(s, cx - 0.14, ly - 0.14, 0.28, 0.28, col, MSO_SHAPE.OVAL)
            self.rect(s, cx - 0.01, ly - 0.3 if up else ly + 0.14, 0.02, 0.16, col)
            bx = max(MARGIN, min(W - MARGIN - bw, cx - bw / 2))
            by = ly - 0.3 - bh if up else ly + 0.3
            self.card(s, bx, by, bw, bh)
            self.text(s, bx + 0.2, by + 0.1, bw - 0.4, 0.5, it.value, max_pt=20, min_pt=12, bold=True, heading=True,
                      color=col if not t.dark else t.text)
            self.text(s, bx + 0.2, by + 0.58, bw - 0.4, 0.45, it.title, max_pt=16, min_pt=11, bold=True)
            self.text(s, bx + 0.2, by + 1.0, bw - 0.4, bh - 1.1, it.text, max_pt=14, min_pt=10, color=t.muted)
        return s

    def _comparison_versus(self, s, sl: Slide):
        """Two open columns with a round "vs" badge between them."""
        t = self.t
        cw = (W - 2 * MARGIN - 1.6) / 2
        sides = [(sl.left, sl.left_bullets, t.accent), (sl.right, sl.right_bullets, t.accent2)]
        for i, (head, bl, col) in enumerate(sides):
            x = MARGIN + i * (cw + 1.6)
            self.rect(s, x, BODY_Y + 0.15, cw, 0.08, col)
            self.text(s, x, BODY_Y + 0.35, cw, 0.8, (head.title if head else "") or "", max_pt=28, min_pt=16,
                      bold=True, heading=True, color=col if not t.dark else t.text)
            self.text(s, x, BODY_Y + 1.25, cw, BODY_BOTTOM - BODY_Y - 1.3, bl, max_pt=24, min_pt=12,
                      bullets=True, gap=0.55, bullet_color=col)
        cx = W / 2
        self.rect(s, cx - 0.01, BODY_Y + 0.2, 0.02, BODY_BOTTOM - BODY_Y - 0.3, mix(t.muted, t.bg, 0.7))
        self.rect(s, cx - 0.5, BODY_Y + 1.6, 1.0, 1.0, self.strong_bg, MSO_SHAPE.OVAL)
        self.text(s, cx - 0.5, BODY_Y + 1.6, 1.0, 1.0, "vs" if self.deck.language != "ur" else "بمقابلہ",
                  max_pt=22, min_pt=11, bold=True, color=readable_on(self.strong_bg), align=PP_ALIGN.CENTER,
                  anchor=MSO_ANCHOR.MIDDLE, mirror=False)
        return s

    def l_quote(self, sl: Slide):
        if self.t.cover:
            return self._quote_signature(sl)
        s = self.new_slide()
        self.decorate(s, sl)
        t = self.t
        self.text(s, MARGIN + 0.3, 0.6, 2.4, 2.6, "”" if self.rtl else "“", size=130, bold=True, color=t.accent,
                  heading=True)
        self.text(s, MARGIN + 1.0, 2.2, W - 2 * MARGIN - 2.0, 3.0, sl.quote or sl.title, max_pt=36, min_pt=18,
                  italic=not self.rtl, heading=True, color=t.text, anchor=MSO_ANCHOR.MIDDLE)
        if sl.quote_author:
            self.text(s, MARGIN + 1.0, 5.4, W - 2 * MARGIN - 2.0, 0.6, "— " + sl.quote_author, max_pt=20,
                      min_pt=12, bold=True, color=t.muted)
        return s

    def _quote_signature(self, sl: Slide):
        """A pull quote: a colour field with a large quote mark, the words set big in the display type."""
        t = self.t
        s = self.new_slide()
        field = t.field or (t.surface if t.dark else t.primary)
        fg = readable_on(field)
        fw = W * 0.3
        self.rect(s, 0, 0, fw, H, field)
        self.text(s, 0.5, 0.7, fw - 0.8, 4.2, "”" if self.rtl else "“", size=180, spacing=0.8, bold=True, color=t.accent
                  if contrast(t.accent, field) >= 2.2 else fg, font="Georgia", heading=True)
        if t.motif == "meta":
            self.meta_line(s, H - 0.9, self.deck.title, "", fg, w=fw - 1.0, x=0.6)
        x = fw + 0.8
        quote = sl.quote or sl.title
        self.text(s, x, 1.2, W - x - MARGIN, 4.3, quote, max_pt=44, min_pt=20, bold=not t.display_font.startswith(
            "Georgia"), heading=True, font=t.display_font or None, color=t.text, anchor=MSO_ANCHOR.MIDDLE,
                  spacing=1.0)
        if sl.quote_author:
            self.hairline(s, x, 5.85, x + 0.8, 5.85, t.accent, pt=1.5)
            self.text(s, x, 6.0, W - x - MARGIN, 0.4, sl.quote_author, size=11, color=t.muted,
                      font=t.meta_font, caps=True, tracking=1.5)
        return s

    def l_statement(self, sl: Slide):
        t = self.t
        s = self.new_slide()
        self.decorate(s, sl)
        self.rect(s, W / 2 - 0.6, 2.0, 1.2, 0.09, t.accent)
        self.text(s, 1.4, 2.3, W - 2.8, 2.6, sl.title, max_pt=48, min_pt=26, bold=True, heading=True,
                  color=t.primary if not t.dark else t.text, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
                  spacing=1.0)
        if sl.subtitle:
            self.text(s, 2.2, 5.0, W - 4.4, 1.0, sl.subtitle, max_pt=22, min_pt=14, color=t.muted,
                      align=PP_ALIGN.CENTER)
        return s

    def l_team(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.items[:6]
        n = len(items)
        if self.t.cover and 1 <= n <= 4:
            return self._team_signature(s, items)
        cols = n if n <= 4 else 3
        rows = (n + cols - 1) // cols
        gap = 0.35
        cw = (W - 2 * MARGIN - gap * (cols - 1)) / cols
        avail = BODY_BOTTOM - BODY_Y
        ch = min(3.0, (avail - gap * (rows - 1)) / rows)
        y0 = BODY_Y + (avail - (ch * rows + gap * (rows - 1))) * 0.45
        pal = [self.t.primary, self.t.accent, self.t.accent2, self.t.muted]
        for i, it in enumerate(items):
            r, c = divmod(i, cols)
            x = MARGIN + c * (cw + gap)
            y = y0 + r * (ch + gap)
            self.card(s, x, y, cw, ch)
            d = min(1.3, ch * 0.42)
            col = pal[i % len(pal)] if not self.t.dark else self.t.accent
            self.rect(s, x + (cw - d) / 2, y + 0.3, d, d, col, MSO_SHAPE.OVAL)
            initials = "".join(w[0] for w in it.title.split()[:2]).upper() or "?"
            self.text(s, x + (cw - d) / 2, y + 0.3, d, d, initials, size=int(d * 24), bold=True,
                      color=readable_on(col), align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, heading=True)
            ty = y + 0.45 + d
            self.text(s, x + 0.2, ty, cw - 0.4, 0.55, it.title, max_pt=20, min_pt=12, bold=True, heading=True,
                      align=PP_ALIGN.CENTER, color=self.t.primary if not self.t.dark else self.t.text)
            if it.text:
                self.text(s, x + 0.2, ty + 0.55, cw - 0.4, max(0.4, y + ch - ty - 0.7), it.text, max_pt=15,
                          min_pt=10, align=PP_ALIGN.CENTER, color=self.t.muted)
        return s

    def l_pricing(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        items = sl.items[:4]
        n = len(items)
        gap = 0.35
        cw = min(3.6, (W - 2 * MARGIN - gap * (n - 1)) / n)
        x0 = (W - (cw * n + gap * (n - 1))) / 2
        y = BODY_Y + 0.15
        ch = BODY_BOTTOM - y
        hot = n // 2 if n > 1 else 0
        for i, it in enumerate(items):
            x = x0 + i * (cw + gap)
            is_hot = i == hot and n >= 3
            fill = self.t.primary if (is_hot and not self.t.dark) else (self.t.accent if is_hot else self.t.surface)
            fg = readable_on(fill) if is_hot else self.t.text
            sub = mix(fg, fill, 0.3) if is_hot else self.t.muted
            self.card(s, x, y - (0.15 if is_hot else 0), cw, ch + (0.15 if is_hot else 0), fill)
            self.text(s, x + 0.3, y + 0.25, cw - 0.6, 0.5, it.title, max_pt=18, min_pt=12, bold=True, color=sub)
            self.text(s, x + 0.3, y + 0.75, cw - 0.6, 0.95, it.value, max_pt=34, min_pt=18, bold=True,
                      heading=True, font=self.t.display_font or None, color=fg if is_hot else (self.t.primary if not self.t.dark else self.t.accent))
            self.rect(s, x + 0.3, y + 1.8, cw - 0.6, 0.02, mix(sub, fill, 0.5), mirror=True)
            feats = [l.strip() for l in it.text.split("\n") if l.strip()]
            self.text(s, x + 0.3, y + 1.95, cw - 0.6, ch - 2.15, feats, max_pt=18, min_pt=10, bullets=True,
                      gap=0.45, color=fg, bullet_color=fg if is_hot else None)
        return s

    def l_table(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        rows = [r for r in sl.table if any(str(c).strip() for c in r)][:8]
        if len(rows) < 2:
            return self.l_bullets(sl)
        ncols = min(6, max(len(r) for r in rows))
        rows = [(list(r) + [""] * ncols)[:ncols] for r in rows]
        if self.rtl:
            rows = [list(reversed(r)) for r in rows]
        tw, th = W - 2 * MARGIN, min(BODY_BOTTOM - BODY_Y, 0.62 * len(rows))
        gs = s.shapes.add_table(len(rows), ncols, Inches(MARGIN), Inches(BODY_Y + 0.1), Inches(tw), Inches(th))
        tbl = gs.table
        longest = max(len(str(c)) for r in rows for c in r)
        size = 18 if len(rows) <= 4 and longest < 30 else (15 if len(rows) <= 6 else 13)
        for ri, r in enumerate(rows):
            for ci, val in enumerate(r):
                cell = tbl.cell(ri, ci)
                cell.fill.solid()
                if ri == 0:
                    cell.fill.fore_color.rgb = rgb(self.t.primary if not self.t.dark else self.t.accent)
                    fg = readable_on(self.t.primary if not self.t.dark else self.t.accent)
                else:
                    cell.fill.fore_color.rgb = rgb(self.t.surface if ri % 2 else self.t.bg)
                    fg = self.t.text
                tf = cell.text_frame
                tf.text = str(val)
                for p in tf.paragraphs:
                    p.alignment = PP_ALIGN.RIGHT if (self.rtl or has_urdu(str(val))) else PP_ALIGN.LEFT
                    if has_urdu(str(val)):
                        p._p.get_or_add_pPr().set("rtl", "1")
                    for run in p.runs:
                        run.font.size = Pt(size)
                        run.font.bold = ri == 0
                        run.font.name = self.t.body_font
                        run.font.color.rgb = rgb(fg)
                        if has_urdu(str(val)):
                            rPr = run._r.get_or_add_rPr()
                            rPr.set("lang", "ur-PK")
                            etree.SubElement(rPr, qn("a:cs")).set("typeface", self.t.urdu_font)
                cell.margin_left = cell.margin_right = Inches(0.12)
        return s

    def l_chart(self, sl: Slide):
        s = self.new_slide()
        self.decorate(s, sl)
        self.title(s, sl)
        ch = sl.chart
        if not ch or not ch.categories or not ch.series or not any(se.values for se in ch.series):
            return self.l_bullets(sl)
        data = CategoryChartData()
        cats = ch.categories
        data.categories = cats
        kind = {"column": XL_CHART_TYPE.COLUMN_CLUSTERED, "bar": XL_CHART_TYPE.BAR_CLUSTERED,
                "line": XL_CHART_TYPE.LINE_MARKERS, "pie": XL_CHART_TYPE.PIE,
                "doughnut": XL_CHART_TYPE.DOUGHNUT}[ch.type]
        series = ch.series[:1] if ch.type in ("pie", "doughnut") else ch.series[:4]
        for se in series:
            vals = [(float(v) if v is not None else 0.0) for v in (list(se.values) + [0] * len(cats))[:len(cats)]]
            data.add_series(se.name or "Series", vals)
        cw = W - 2 * MARGIN
        if sl.bullets:
            cw = (W - 2 * MARGIN) * 0.62
        gf = s.shapes.add_chart(kind, Inches(self.X(MARGIN, cw)), Inches(BODY_Y), Inches(cw),
                                Inches(BODY_BOTTOM - BODY_Y - 0.35), data)
        chart = gf.chart
        chart.has_title = False
        pal = self.t.palette()
        chart.font.size = Pt(13)
        chart.font.name = self.t.body_font
        chart.font.color.rgb = rgb(self.t.text)
        if ch.type in ("pie", "doughnut"):
            plot = chart.plots[0]
            for i, pt in enumerate(plot.series[0].points):
                pt.format.fill.solid()
                pt.format.fill.fore_color.rgb = rgb(pal[i % len(pal)] if i < len(pal) else
                                                    mix(pal[i % len(pal)], self.t.bg, 0.4))
            plot.has_data_labels = True
            plot.data_labels.number_format = '0"%"' if ch.unit == "%" else "General"
            plot.data_labels.number_format_is_linked = False
            plot.data_labels.font.size = Pt(14)
            plot.data_labels.font.color.rgb = rgb(self.t.text)
            plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
            chart.has_legend = True
            chart.legend.position = XL_LEGEND_POSITION.RIGHT
            chart.legend.include_in_layout = False
            chart.legend.font.color.rgb = rgb(self.t.text)
            chart.legend.font.size = Pt(15)
        else:
            plot = chart.plots[0]
            for i, se in enumerate(plot.series):
                col = pal[i % len(pal)]
                if ch.type == "line":
                    se.format.line.color.rgb = rgb(col)
                    se.format.line.width = Pt(3)
                    se.smooth = False
                else:
                    se.format.fill.solid()
                    se.format.fill.fore_color.rgb = rgb(col)
            if ch.type != "line":
                plot.gap_width = 70
            plot.has_data_labels = len(cats) * len(series) <= 12
            if plot.has_data_labels:
                plot.data_labels.font.size = Pt(12)
                plot.data_labels.font.color.rgb = rgb(self.t.text)
                if ch.type != "line":
                    plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
            va = chart.value_axis
            va.has_major_gridlines = True
            va.major_gridlines.format.line.color.rgb = rgb(mix(self.t.muted, self.t.bg, 0.7))
            va.format.line.fill.background()
            va.tick_labels.font.color.rgb = rgb(self.t.muted)
            chart.category_axis.tick_labels.font.color.rgb = rgb(self.t.text)
            chart.category_axis.format.line.color.rgb = rgb(mix(self.t.muted, self.t.bg, 0.4))
            chart.has_legend = len(series) > 1
            if chart.has_legend:
                chart.legend.position = XL_LEGEND_POSITION.TOP
                chart.legend.include_in_layout = False
                chart.legend.font.color.rgb = rgb(self.t.text)
                chart.legend.font.size = Pt(14)
        w = WORDS.get(self.deck.language, WORDS["en"])
        note = (w["source"] + ch.source) if ch.source else w["illustrative"]
        if ch.unit and ch.type not in ("pie", "doughnut"):
            note = w["unit"].format(u=ch.unit) + note
        self.text(s, MARGIN, BODY_BOTTOM - 0.3, W - 2 * MARGIN, 0.35, note, size=10, color=self.t.muted)
        if sl.bullets:
            x = MARGIN + cw + 0.4
            self.text(s, x, BODY_Y + 0.2, W - x - MARGIN, BODY_BOTTOM - BODY_Y - 0.8, sl.bullets, max_pt=20,
                      min_pt=12, bullets=True, gap=0.5)
        return s

    def l_credits(self):
        s = self.new_slide()
        words = WORDS.get(self.deck.language, WORDS["en"])
        credits = words["credits_v" if any(c.startswith("Video:") for c in self.credits) else "credits"]
        self.decorate(s, Slide(title=credits))
        self.text(s, MARGIN, TITLE_Y, W - 2 * MARGIN, TITLE_H, credits, max_pt=32, min_pt=20, bold=True,
                  heading=True, color=self.t.primary if not self.t.dark else self.t.text,
                  anchor=MSO_ANCHOR.MIDDLE, mirror=False, align=PP_ALIGN.LEFT)
        self.text(s, MARGIN, BODY_Y, W - 2 * MARGIN, BODY_BOTTOM - BODY_Y, self.credits[:14], max_pt=14,
                  min_pt=8, color=self.t.muted, gap=0.3, mirror=False, align=PP_ALIGN.LEFT)

    # ---------- driver ----------
    def _has_image(self, sl: Slide) -> bool:
        v = sl.video
        if v and v.path and v.poster and (self.dir / Path(v.path).name).exists() and \
                (self.dir / Path(v.poster).name).exists():
            return True
        return bool(sl.image and sl.image.path and (self.dir / sl.image.path).exists())

    def effective_layout(self, sl: Slide) -> str:
        """Pick a fallback before drawing, so a layout never leaves a half-made slide behind."""
        L = sl.layout
        if L == "bullets_image" and not self._has_image(sl):
            return "bullets"
        if L == "image_full" and not self._has_image(sl):
            if not sl.bullets and sl.subtitle:
                sl.bullets = [sl.subtitle]
            return "bullets" if sl.bullets else "section"
        if L in ("icon_grid", "stats", "process", "timeline", "team", "pricing") and not sl.items:
            return "bullets"
        if L == "statement" and not sl.title:
            return "bullets"
        if L == "quote" and not sl.quote:
            return "bullets"
        if L == "comparison" and not (sl.left_bullets or sl.right_bullets):
            return "bullets"
        if L == "two_column" and len(sl.items) < 2:
            return "bullets"
        if L == "table" and len([r for r in sl.table if any(str(c).strip() for c in r)]) < 2:
            return "bullets"
        if L == "chart" and (not sl.chart or not sl.chart.categories or not sl.chart.series
                             or not any(se.values for se in sl.chart.series)):
            return "bullets"
        return L

    def render(self, out: Path) -> Path:
        dispatch = {
            "title": self.l_title, "agenda": self.l_agenda, "section": self.l_section,
            "bullets": self.l_bullets, "bullets_image": self.l_bullets_image, "image_full": self.l_image_full,
            "two_column": self.l_two_column, "comparison": self.l_comparison, "icon_grid": self.l_icon_grid,
            "stats": self.l_stats, "process": self.l_process, "timeline": self.l_timeline,
            "quote": self.l_quote, "table": self.l_table, "chart": self.l_chart,
            "statement": self.l_statement, "team": self.l_team, "pricing": self.l_pricing,
            "closing": lambda sl: self.l_title(sl, closing=True),
        }
        for sl in self.deck.slides:
            self._footer_logo = None
            lay = self.effective_layout(sl)
            self._photo_slide = lay == "bullets_image" and self._has_image(sl)
            s = dispatch.get(lay, self.l_bullets)(sl)
            self.footer_logo()
            notes = sl.notes or ""
            if sl.image and sl.image.credit:
                notes += f"\n\nImage: {sl.image.credit}. {sl.image.landing_url or sl.image.url}"
            if sl.video and sl.video.path:
                notes += f"\n\nVideo: {sl.video.creator} ({sl.video.license}). {sl.video.landing_url or sl.video.url}"
            if notes.strip():
                s.notes_slide.notes_text_frame.text = notes.strip()
        if self.credits:
            self._footer_logo, self._photo_slide = None, False
            self.l_credits()
            self.footer_logo()
        props = self.prs.core_properties
        props.title = self.deck.title[:250]
        props.author = self.deck.author or "Radixyn Slides"
        props.subject = self.deck.subtitle[:250]
        props.language = {"ur": "ur-PK", "roman_ur": "en-PK"}.get(self.deck.language, "en-US")
        out.parent.mkdir(parents=True, exist_ok=True)
        self.prs.save(str(out))
        return out


def render_pptx(deck: Deck, deck_dir: Path, cache_dir: Path, out: Path) -> Path:
    return Renderer(deck, deck_dir, cache_dir).render(out)
