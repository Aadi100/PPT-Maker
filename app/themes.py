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
    style: str = "bar"   # clean | rule | bar | band | corner | minimal | frame | underline | blob | dots | edge | stripe
    chart_colors: tuple = ()
    bg2: str = ""        # second background colour for gradient or glow backgrounds
    bg_style: str = "solid"   # solid | gradient | glow
    cards: str = "soft"       # soft | outline | shadow | tint

    def palette(self) -> list[str]:
        return list(self.chart_colors or (self.primary, self.accent, self.accent2, self.muted))


LEGACY: dict[str, Theme] = {t.key: t for t in [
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



# Signature themes: complete looks modelled on the styles professional decks use most today (clean minimal,
# editorial, corporate, dark tech, soft pastel, bold startup, luxury, academic, classroom, health, nature).
# Fonts: Aptos ships with Microsoft 365 on Windows and Mac (and downloads by itself in older Office 365),
# Segoe UI and Bahnschrift with Windows, Georgia and Cambria everywhere.
def _sig(key, name, dark, bg, surface, text, muted, primary, accent, accent2, head, body, style="clean",
         cards="soft", bg2="", bg_style="solid", charts=()):
    return Theme(key, name, dark, bg, surface, text, muted, primary, accent, accent2, heading_font=head,
                 body_font=body, style=style, cards=cards, bg2=bg2, bg_style=bg_style,
                 chart_colors=charts or (primary if not dark else accent, accent, accent2, muted))


SIGNATURE: list[Theme] = [
    _sig("studio", "Studio", False, "FFFFFF", "F4F4F5", "18181B", "52525B", "18181B", "2563EB", "F97316",
         "Aptos Display", "Aptos"),
    _sig("editorial", "Editorial", False, "FAF7F2", "F1EBE1", "231F1A", "665D53", "231F1A", "B8400F", "2F6F62",
         "Georgia", "Aptos", style="rule", cards="outline"),
    _sig("corporate", "Corporate", False, "FFFFFF", "EEF3FA", "0F1E33", "4B5B70", "0B3B75", "1D6FE0", "0E9F9B",
         "Segoe UI Semibold", "Segoe UI", cards="tint"),
    _sig("neon", "Midnight Neon", True, "0B0D17", "161B2E", "EDEFF7", "A3A9C2", "F5F7FF", "8B6CFF", "22D3EE",
         "Aptos Display", "Aptos", bg2="1B1440", bg_style="gradient"),
    _sig("pastel", "Pastel", False, "F7F3FF", "FFFFFF", "2A2140", "655D7E", "4C33C9", "DB2777", "059669",
         "Aptos Display", "Aptos", cards="shadow"),
    _sig("launch", "Launch", False, "FFFFFF", "FFF1E8", "111111", "555555", "111111", "E8480C", "1E40AF",
         "Bahnschrift", "Aptos", cards="tint"),
    _sig("noir", "Noir & Gold", True, "0E0E0E", "1A1A1A", "F2EEE6", "B3AC9F", "E8D3A2", "C9A227", "8FA3B8",
         "Georgia", "Aptos", style="rule", cards="outline"),
    _sig("scholar", "Scholar", False, "FCFBF8", "F1EFE8", "1C2333", "596174", "1E3A6E", "9B2C2C", "3C6E47",
         "Cambria", "Calibri", style="rule"),
    _sig("sage", "Sage", False, "F4F6F1", "E6ECE0", "1F2A22", "56665A", "2F5D46", "A86A2C", "5E8A6A",
         "Georgia", "Aptos"),
    _sig("ocean", "Deep Ocean", True, "0A1628", "13243F", "E6EEF8", "9FB0C8", "FFFFFF", "38BDF8", "FBBF24",
         "Aptos Display", "Aptos", bg2="0F2D52", bg_style="gradient"),
    _sig("playground", "Playground", False, "FFFBEB", "FFFFFF", "1F2937", "4B5563", "1D4ED8", "D97706", "DC2626",
         "Trebuchet MS", "Trebuchet MS", cards="shadow"),
    _sig("clinic", "Clinic", False, "F5FBFB", "E3F2F1", "0F2A2E", "4A6366", "0B6E6D", "2563EB", "D97706",
         "Segoe UI Semibold", "Segoe UI", cards="tint"),
    _sig("terracotta", "Terracotta", False, "FBF5EF", "F3E6DA", "2E1F17", "6E5B4E", "9A3412", "B86A0B", "3F6C51",
         "Georgia", "Aptos"),
    _sig("swiss", "Swiss", False, "F2F2F0", "FFFFFF", "0A0A0A", "595959", "0A0A0A", "D90A00", "0A0A0A",
         "Arial", "Arial", style="rule", cards="outline"),
    _sig("sabz", "Sabz", True, "0B3D2E", "124D3B", "F4F1E8", "BCD0C4", "FFFFFF", "F2C14E", "7BD389",
         "Aptos Display", "Aptos"),
    _sig("radixyn", "Radixyn", False, "FFFFFF", "F2F4FB", "1B1F3B", "596080", "2B3A8C", "0F9D8F", "E08A00",
         "Aptos Display", "Aptos"),
]

THEMES: dict[str, Theme] = {t.key: t for t in SIGNATURE}

def is_theme(key: str) -> bool:
    return key in THEMES or key in LEGACY or themegen.parse(key) is not None


def get_theme(key: str, brand=None) -> Theme:
    t = THEMES.get(key) or LEGACY.get(key)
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
