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
    # signature-theme design: cover layout, display face for covers and sections, caps, motif on content slides
    cover: str = ""           # split | overlay | bleed | editorial | geometric ("" = classic)
    display_font: str = ""
    caps: bool = False
    motif: str = ""           # meta | rules | tiles ("" = none)
    field: str = ""           # colour of the cover's colour field (default: primary)
    meta_font: str = "Consolas"
    # showcase themes: artwork drawn in the theme colours (orb | network | waves | neon | slant | frame)
    art: str = ""
    art_colors: tuple = ()    # colours for the artwork (default: primary, accent, accent2)
    italic: bool = False      # display type set in italic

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
def _sig(key, name, dark, bg, surface, text, muted, primary, accent, accent2, head, body, *, cover, display,
         caps=False, motif="", field="", style="clean", cards="soft", bg2="", bg_style="solid", charts=(),
         art="", art_colors=(), italic=False):
    return Theme(key, name, dark, bg, surface, text, muted, primary, accent, accent2, heading_font=head,
                 body_font=body, style=style, cards=cards, bg2=bg2, bg_style=bg_style, cover=cover,
                 display_font=display, caps=caps, motif=motif, field=field, art=art, art_colors=art_colors,
                 italic=italic,
                 chart_colors=charts or (primary if not dark else accent, accent, accent2, muted))


# Display faces: Bahnschrift (Windows 10 and later) has a condensed bold cut; Arial Black, Georgia and
# Franklin Gothic come with Office; Aptos with Microsoft 365. Other systems fall back to a similar face.
COND = "Bahnschrift SemiBold Condensed"
# Showcase themes: rich artwork on the cover, on section slides and as a small echo on every slide, the way
# the most-downloaded template libraries look: glass spheres, light trails, holographic ribbons, line networks,
# photos cut on a slant and framed titles. All artwork is drawn here in the theme's colours.
HEAVY = "Arial Black"
SHOWCASE: list[Theme] = [
    _sig("orbit", "Orbit", False, "F5F7FF", "FFFFFF", "0E1433", "4A5378", "1530B8", "2F5BFF", "F59E0B",
         "Arial Black", "Aptos", cover="art", art="orb", display=HEAVY, caps=True, cards="shadow",
         art_colors=("1230C8", "8FB8FF", "C7D6FF")),
    _sig("blush", "Blush", False, "FFF6F6", "FFFFFF", "2B1418", "6E4F55", "B4123A", "E11D48", "F59E0B",
         "Georgia", "Aptos", cover="art", art="orb", display="Georgia", caps=True, cards="shadow",
         art_colors=("D3123F", "FFB4C2", "FFE1E7")),
    _sig("eclipse", "Eclipse", True, "0B0F24", "151B38", "EEF0FF", "A5ABD0", "FFFFFF", "A78BFA", "22D3EE",
         "Arial Black", "Aptos", cover="art", art="orb", display=HEAVY, caps=True,
         art_colors=("4C1D95", "C4B5FD", "312E81")),
    _sig("constellation", "Constellation", False, "FFFFFF", "F4F5F7", "111318", "585D69", "111318", "2563EB",
         "F59E0B", "Arial Black", "Aptos", cover="art", art="network", display=HEAVY, cards="outline",
         art_colors=("1B1D23",)),
    _sig("starlight", "Starlight", True, "0A1430", "13204A", "E8EEFF", "9EACD3", "FFFFFF", "60A5FA", "FBBF24",
         "Arial Black", "Aptos", cover="art", art="network", display=HEAVY, art_colors=("8EC5FF",)),
    _sig("aurora", "Aurora", False, "F4F2FF", "FFFFFF", "1E1B4B", "5B5787", "4338CA", "7C3AED", "EC4899",
         "Arial Black", "Aptos", cover="art", art="waves", display=HEAVY, caps=True, cards="shadow",
         art_colors=("6D5BFF", "47B8F5", "F072B6")),
    _sig("seaglass", "Seaglass", False, "EFFAF6", "FFFFFF", "0F2A26", "4D6B66", "0F766E", "10B981", "0EA5E9",
         "Arial Black", "Aptos", cover="art", art="waves", display=HEAVY, cards="shadow",
         art_colors=("14B8A6", "38BDF8", "34D399")),
    _sig("neonnight", "Neon Night", True, "050507", "121218", "F4F4F8", "A1A1B3", "FFFFFF", "FF2D95", "00E5FF",
         "Arial Black", "Aptos", cover="art", art="neon", display=HEAVY, caps=True, italic=True,
         art_colors=("FF2D95", "00E5FF", "FFD400", "7C4DFF")),
    _sig("afterglow", "Afterglow", True, "12081F", "1F1233", "F7F0FF", "B9A9D1", "FFFFFF", "FB923C", "F472B6",
         "Arial Black", "Aptos", cover="art", art="neon", display=HEAVY, caps=True, italic=True,
         art_colors=("FB923C", "F472B6", "A855F7", "FACC15")),
    _sig("evergreen", "Evergreen", False, "FFFFFF", "EEF6F1", "12261E", "4F665B", "1F5E4A", "22C55E", "0EA5E9",
         "Arial Black", "Aptos", cover="art", art="slant", display=HEAVY, field="1D5A47", cards="tint",
         art_colors=("1D5A47", "22C55E", "A7F3D0")),
    _sig("skyline", "Skyline", False, "FFFFFF", "EEF3FF", "0F1A33", "4E5B78", "1E40AF", "3B82F6", "F59E0B",
         "Arial Black", "Aptos", cover="art", art="slant", display=HEAVY, field="1E3A9E", cards="tint",
         art_colors=("1E3A9E", "60A5FA", "DBEAFE")),
    _sig("ember", "Ember", True, "2B2B2E", "38383C", "F5F5F4", "B5B5B0", "FFFFFF", "F97316", "FBBF24",
         "Arial Black", "Aptos", cover="art", art="slant", display=HEAVY, field="2B2B2E",
         art_colors=("F97316", "FDBA74", "3F3F46")),
    _sig("frame", "Frame", False, "FFF5F8", "FFFFFF", "2A1220", "6E5563", "BE185D", "EC4899", "F59E0B",
         "Arial Black", "Aptos", cover="art", art="frame", display=HEAVY, caps=True, cards="shadow",
         art_colors=("F9A8D4", "FBCFE8", "FDE68A")),
    _sig("confetti", "Confetti", True, "141633", "1F2247", "F4F2FF", "AEB0D6", "F5B83D", "F5B83D", "EF5A3C",
         "Arial Black", "Aptos", cover="art", art="confetti", display=HEAVY,
         art_colors=("F5B83D", "EF5A3C", "4FB6E8", "7B5CF0", "EC4899")),
    _sig("mesh", "Mesh", False, "FBF8F6", "FFFFFF", "1E1A1D", "62585E", "1E1A1D", "D9468C", "F08A4B",
         "Georgia", "Aptos", cover="art", art="mesh", display="Georgia", cards="shadow",
         art_colors=("F3A3C7", "F7B58A", "C9B6F2")),
    _sig("dune", "Dune", False, "FFF6EC", "FFFFFF", "3A1F12", "7A5A48", "9A3B1E", "E4704A", "2F6F62",
         "Arial Black", "Aptos", cover="art", art="layers", display=HEAVY, cards="shadow",
         art_colors=("F7C59F", "F29E6C", "E4704A", "B84A35")),
    _sig("lagoon", "Lagoon", False, "EEF7FC", "FFFFFF", "0B2238", "4B6175", "0B4F8A", "0EA5E9", "F59E0B",
         "Arial Black", "Aptos", cover="art", art="layers", display=HEAVY, caps=True, cards="shadow",
         art_colors=("BFE3F7", "7CC4EC", "3B93D1", "1D5FA0")),
    _sig("meadow", "Meadow", True, "0F2A20", "173A2D", "EEF5EF", "A8C2B2", "FFFFFF", "A3E635", "FBBF24",
         "Arial Black", "Aptos", cover="art", art="layers", display=HEAVY,
         art_colors=("2E6B4E", "3F8A5F", "5FAE6E", "A3E635")),
    _sig("halo", "Halo", True, "0B1633", "13224A", "F1F4FB", "A9B4CF", "FFFFFF", "D4A017", "93C5FD",
         "Georgia", "Aptos", cover="art", art="rings", display="Georgia", caps=True,
         art_colors=("D4A017", "3B5BA9", "93C5FD")),
    _sig("bloom", "Bloom", False, "FFF7F3", "FFFFFF", "2E1712", "765A52", "C2410C", "F43F5E", "0D9488",
         "Georgia", "Aptos", cover="art", art="rings", display="Georgia", cards="shadow",
         art_colors=("F43F5E", "FDBA74", "C2410C", "FECDD3")),
    _sig("pixel", "Pixel", False, "FFD400", "FFFFFF", "111111", "3D3A2A", "111111", "111111", "E11D48",
         "Arial Black", "Aptos", cover="art", art="halftone", display=HEAVY, caps=True, cards="outline",
         art_colors=("111111",)),
    _sig("press", "Press", False, "FFFFFF", "F5F5F5", "111111", "555555", "D7261E", "D7261E", "1D4ED8",
         "Arial Black", "Aptos", cover="art", art="halftone", display=HEAVY, caps=True, cards="outline",
         art_colors=("D7261E",)),
    _sig("frost", "Frost", False, "EEF1FF", "FFFFFF", "151A3D", "545C85", "3B3FD8", "7C3AED", "06B6D4",
         "Arial Black", "Aptos", cover="art", art="glass", display=HEAVY, cards="shadow",
         art_colors=("8B9CFF", "C084FC", "67E8F9")),
    _sig("prism", "Prism", True, "0C0A1F", "1A1636", "F3F1FF", "B1AACF", "FFFFFF", "A78BFA", "F472B6",
         "Arial Black", "Aptos", cover="art", art="glass", display=HEAVY, caps=True,
         art_colors=("6D28D9", "DB2777", "0891B2")),
    _sig("vector", "Vector", False, "FFFFFF", "EEF4FB", "0E1C2F", "4B5B70", "0A3D7A", "14B8A6", "F59E0B",
         "Arial Black", "Aptos", cover="art", art="bands", display=HEAVY, caps=True, field="0A3D7A",
         cards="tint", art_colors=("0A3D7A", "14B8A6", "9CC6EE")),
    _sig("sprint", "Sprint", False, "FFFFFF", "FFF3EA", "151515", "555555", "151515", "F97316", "151515",
         "Arial Black", "Aptos", cover="art", art="bands", display=HEAVY, caps=True, field="151515",
         cards="tint", art_colors=("151515", "F97316", "FDBA74")),
    _sig("launchpad", "Launchpad", True, "05060F", "10122A", "EEF2FF", "A0A8CC", "FFFFFF", "22D3EE", "A78BFA",
         "Arial Black", "Aptos", cover="art", art="grid", display=HEAVY, caps=True,
         art_colors=("22D3EE", "7C3AED")),
    _sig("synth", "Synth", True, "0D0618", "1C1030", "FFF1FA", "C4A8CF", "FFFFFF", "F472B6", "FB923C",
         "Arial Black", "Aptos", cover="art", art="grid", display=HEAVY, caps=True, italic=True,
         art_colors=("F472B6", "FB923C")),
    _sig("gallery", "Gallery", False, "F6F5F2", "FFFFFF", "1A1A18", "5C5B55", "1A1A18", "CA8A04", "2563EB",
         "Georgia", "Aptos", cover="art", art="frame", display="Georgia", caps=True, cards="outline",
         art_colors=("E7E5DF", "F3E8C8", "DDE3EE")),
]

SIGNATURE: list[Theme] = [
    _sig("corporate", "Harbor", False, "FFFFFF", "EEF3FA", "0F1E33", "4B5B70", "0B3B75", "1D6FE0", "0E9F9B",
         "Aptos Display", "Aptos", cover="split", display=COND, caps=True, motif="meta", field="1E3FA8",
         cards="tint"),
    _sig("editorial", "Ledger", False, "F3F0E8", "E9E4D8", "17150F", "5E594F", "17150F", "C2410C", "2F6F62",
         "Arial Black", "Aptos", cover="editorial", display="Arial Black", caps=True, motif="meta",
         style="rule", cards="outline"),
    _sig("swiss", "Crossline", True, "12303F", "183D50", "EEF3F5", "A9BCC6", "FFFFFF", "F2795A", "7FC8C0",
         "Aptos Display", "Aptos", cover="editorial", display="Aptos Display", motif="rules", style="rule",
         cards="outline"),
    _sig("ocean", "Glasswater", True, "0A1628", "13243F", "E6EEF8", "9FB0C8", "FFFFFF", "38BDF8", "F2795A",
         "Aptos Display", "Aptos", cover="bleed", display="Aptos Display", motif="tiles", field="0E2A4A"),
    _sig("radixyn", "Bauhaus", False, "FFFFFF", "F2F4FB", "1B1F3B", "596080", "1B2A6B", "F2795A", "33B6B0",
         "Aptos Display", "Aptos", cover="geometric", display="Aptos Display", motif="tiles", field="13204F"),
    _sig("neon", "Signal", True, "0A0A0C", "16161B", "EDEDF2", "A1A1AA", "F5F5F7", "C6F432", "8B6CFF",
         "Aptos Display", "Aptos", cover="bleed", display=COND, caps=True, motif="meta", field="0A0A0C"),
    _sig("pastel", "Postcard", False, "F7F3FF", "FFFFFF", "2A2140", "655D7E", "4C33C9", "DB2777", "059669",
         "Georgia", "Aptos", cover="overlay", display="Georgia", cards="shadow"),
    _sig("sage", "Fieldnote", False, "F3F6F1", "E4EDE6", "1F2A22", "56665A", "2F5D46", "A86A2C", "5E8A6A",
         "Georgia", "Aptos", cover="overlay", display="Georgia", motif="meta"),
    _sig("terracotta", "Grove", False, "FBF5EF", "F3E6DA", "2E1F17", "6E5B4E", "17382B", "B8571E", "3F6C51",
         "Georgia", "Aptos", cover="split", display="Georgia", caps=True, field="17382B"),
    _sig("noir", "Noir & Gold", True, "0E0E0E", "1A1A1A", "F2EEE6", "B3AC9F", "E8D3A2", "C9A227", "8FA3B8",
         "Georgia", "Aptos", cover="editorial", display="Georgia", caps=True, motif="rules", style="rule",
         cards="outline"),
    _sig("scholar", "Whitepaper", False, "FFFFFF", "F4F3EF", "1C2333", "596174", "1E3A6E", "9B2C2C", "3C6E47",
         "Georgia", "Georgia", cover="editorial", display="Georgia", motif="meta", style="rule"),
    _sig("launch", "Launch", False, "FFFFFF", "FFF1E8", "111111", "555555", "111111", "E8480C", "1E40AF",
         "Arial Black", "Aptos", cover="split", display="Arial Black", caps=True, motif="meta", field="E8480C",
         cards="tint"),
    _sig("studio", "Studio", False, "FFFFFF", "F4F4F5", "18181B", "52525B", "18181B", "2563EB", "F97316",
         "Aptos Display", "Aptos", cover="editorial", display="Aptos Display", motif="meta"),
    _sig("playground", "Playground", False, "FFF8E7", "FFFFFF", "1F2937", "4B5563", "1D4ED8", "F59E0B", "EF4444",
         "Trebuchet MS", "Trebuchet MS", cover="geometric", display="Trebuchet MS", motif="tiles",
         field="1D4ED8", cards="shadow"),
    _sig("clinic", "Clinic", False, "F5FBFB", "E3F2F1", "0F2A2E", "4A6366", "0B6E6D", "2563EB", "D97706",
         "Aptos Display", "Aptos", cover="overlay", display="Aptos Display", field="0B6E6D", cards="tint"),
    _sig("sabz", "Sabz", True, "0B3D2E", "124D3B", "F4F1E8", "BCD0C4", "FFFFFF", "F2C14E", "7BD389",
         "Aptos Display", "Aptos", cover="geometric", display="Georgia", caps=True, motif="tiles", field="0B3D2E"),
]

THEMES: dict[str, Theme] = {t.key: t for t in SHOWCASE + SIGNATURE}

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
             "cards": t.cards, "family": "featured", "art": t.art, "group": "art" if t.art else "clean",
             "preview": True, "tags": ["featured", "dark" if t.dark else "light"] + ([ART_WORDS.get(t.art, t.art)]
                                                                                  if t.art else [])}
            for t in THEMES.values()]


# words people search with, for each kind of artwork
ART_WORDS = {"orb": "sphere 3d glass planet", "network": "network lines tech data", "waves": "waves ribbon holographic",
             "neon": "neon light glow night event", "slant": "photo diagonal corporate", "frame": "frame box minimal",
             "confetti": "shapes fun colourful party", "mesh": "gradient mesh soft photo", "layers": "paper waves nature",
             "rings": "rings circles elegant", "halftone": "dots pop print bold", "glass": "glass frosted gradient",
             "bands": "stripes corporate bold", "grid": "grid tech launch futuristic"}


def theme_info(key: str) -> dict:
    t = get_theme(key)
    return {"key": key, "name": t.name, "dark": t.dark, "bg": t.bg, "bg2": t.bg2, "surface": t.surface,
            "text": t.text, "muted": t.muted, "primary": t.primary, "accent": t.accent, "accent2": t.accent2,
            "heading_font": t.heading_font, "body_font": t.body_font, "style": t.style, "cards": t.cards, "bg_style": t.bg_style}
