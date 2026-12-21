"""Slide themes. Fonts are ones Office has on Windows and Mac (or as Office cloud fonts), so the .pptx
looks the same on the presenter's laptop. The server renders PDFs with metric-matched free fonts
(Calibri -> Carlito, Cambria -> Caladea, Arial -> Liberation Sans, Urdu Typesetting -> Noto Nastaliq Urdu)."""
from __future__ import annotations

from dataclasses import dataclass, replace

from . import themegen


@dataclass(frozen=True)
class Theme:
    key: str
    name: str
    dark: bool
    bg: str
    surface: str     # cards and panels
    text: str
    muted: str
    primary: str     # titles, big shapes
    accent: str      # icons, highlights
    accent2: str
    heading_font: str = "Calibri"
    body_font: str = "Calibri"
    urdu_font: str = "Urdu Typesetting"
    style: str = "bar"   # bar | band | corner | minimal | frame | underline | blob | dots | edge | stripe
    chart_colors: tuple = ()
    bg2: str = ""        # second background colour for gradient or glow backgrounds
    bg_style: str = "solid"   # solid | gradient | glow
    cards: str = "soft"       # soft | outline | shadow | tint

    def palette(self) -> list[str]:
        return list(self.chart_colors or (self.primary, self.accent, self.accent2, self.muted))


THEMES: dict[str, Theme] = {t.key: t for t in [
    Theme("radixyn", "Radixyn", False, "FFFFFF", "F2F4FB", "1B1F3B", "5B6280", "2B3A8C", "14B8A6", "F59E0B",
          style="bar", chart_colors=("2B3A8C", "14B8A6", "F59E0B", "E11D48")),
    Theme("midnight", "Midnight", True, "0F172A", "1E293B", "E2E8F0", "94A3B8", "F8FAFC", "38BDF8", "A78BFA",
          style="minimal", chart_colors=("38BDF8", "A78BFA", "F472B6", "FBBF24")),
    Theme("sabz", "Sabz (green)", True, "0B3D2E", "12503D", "F4F1E8", "B9C9BF", "FFFFFF", "F2C14E", "7BD389",
          style="corner", chart_colors=("F2C14E", "7BD389", "F4F1E8", "E07A5F")),
    Theme("sunrise", "Sunrise", False, "FFF8F0", "FDEBD8", "3B2A1E", "7A6250", "C2410C", "F59E0B", "0E7490",
          heading_font="Cambria", style="band"),
    Theme("ocean", "Ocean", False, "F4FAFD", "E0F0F8", "0B2533", "4A6572", "0C4A6E", "06B6D4", "F97316",
          style="bar"),
    Theme("forest", "Forest", False, "F6F8F3", "E4ECDD", "1D2A1A", "56664F", "166534", "65A30D", "B45309",
          heading_font="Cambria", style="corner"),
    Theme("mono", "Mono", False, "FFFFFF", "F3F4F6", "111111", "6B7280", "111111", "E11D48", "2563EB",
          heading_font="Arial", body_font="Arial", style="minimal"),
    Theme("royal", "Royal", True, "1E1B3A", "2B2752", "F5F3FF", "B8B2DB", "F5C542", "F5C542", "8B7CF6",
          heading_font="Cambria", style="frame", chart_colors=("F5C542", "8B7CF6", "F472B6", "5EEAD4")),
    Theme("classroom", "Classroom", False, "FBFAFF", "EFEAFE", "2E1065", "6B5B95", "6D28D9", "EC4899", "10B981",
          style="band"),
]}


def is_theme(key: str) -> bool:
    return key in THEMES or themegen.parse(key) is not None


def get_theme(key: str, brand=None) -> Theme:
    t = THEMES.get(key)
    if t is None:
        f = themegen.parse(key)
        t = Theme(key=key, **f) if f else THEMES["radixyn"]
    if brand is not None:
        changes = {}
        if getattr(brand, "primary", ""):
            changes["primary"] = brand.primary.lstrip("#").upper()
        if getattr(brand, "accent", ""):
            changes["accent"] = brand.accent.lstrip("#").upper()
        if getattr(brand, "font_heading", ""):
            changes["heading_font"] = brand.font_heading
        if getattr(brand, "font_body", ""):
            changes["body_font"] = brand.font_body
        if changes:
            changes["chart_colors"] = ()
            t = replace(t, **changes)
    return t


def list_themes() -> list[dict]:
    return [{"key": t.key, "name": t.name, "dark": t.dark, "bg": t.bg, "surface": t.surface, "text": t.text,
             "muted": t.muted, "primary": t.primary, "accent": t.accent, "accent2": t.accent2,
             "heading_font": t.heading_font, "body_font": t.body_font, "style": t.style, "bg2": t.bg2,
             "cards": t.cards, "family": "featured", "tags": ["featured", "dark" if t.dark else "light"]}
            for t in THEMES.values()]


def theme_info(key: str) -> dict:
    t = get_theme(key)
    return {"key": key, "name": t.name, "dark": t.dark, "bg": t.bg, "bg2": t.bg2, "surface": t.surface,
            "text": t.text, "muted": t.muted, "primary": t.primary, "accent": t.accent, "accent2": t.accent2,
            "heading_font": t.heading_font, "body_font": t.body_font, "style": t.style, "cards": t.cards, "bg_style": t.bg_style}
