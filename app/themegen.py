"""Theme engine: thousands of original themes from colour palettes, font pairings and slide styles.

A theme key describes the theme fully, so any key can be rebuilt anywhere without a database:

    g-<palette>-<l|d>-<font>-<style>[-<background>-<cards>]    a gallery theme
    x-<bg>.<surface>.<text>.<muted>.<primary>.<accent>.<accent2>-<l|d>-<font>-<style>-<background>-<cards>
                                                                a custom theme (hex colours)

Every palette is checked for contrast (WCAG): body text at least 7:1 on the background, muted text 4.5:1,
titles and icons 3:1, so no generated theme is hard to read.

Counts: 60 palettes x light/dark = 120 colour sets; 12 font pairings; 10 slide styles; 3 backgrounds;
4 card styles. That is 172,800 combinations; the gallery shows 1,080 curated ones (9 per colour set).
"""
from __future__ import annotations

import colorsys
import hashlib
import re
from dataclasses import dataclass

# ---------------------------------------------------------------- colour maths


def _rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


def _hex(r: float, g: float, b: float) -> str:
    return "".join(f"{max(0, min(255, round(c * 255))):02X}" for c in (r, g, b))


def hls(h: str) -> tuple[float, float, float]:
    return colorsys.rgb_to_hls(*_rgb(h))


def from_hls(h: float, l: float, s: float) -> str:
    return _hex(*colorsys.hls_to_rgb(h % 1.0, max(0.0, min(1.0, l)), max(0.0, min(1.0, s))))


def luminance(h: str) -> float:
    def ch(c: float) -> float:
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = (ch(c) for c in _rgb(h))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def ensure_contrast(color: str, bg: str, ratio: float) -> str:
    """Move the colour's lightness away from the background until it reaches the ratio."""
    if contrast(color, bg) >= ratio:
        return color
    h, l, s = hls(color)
    darker = luminance(bg) > 0.18
    for _ in range(60):
        l = l - 0.02 if darker else l + 0.02
        c = from_hls(h, l, s)
        if contrast(c, bg) >= ratio or l <= 0 or l >= 1:
            return c
    return "111111" if darker else "FFFFFF"


def mix(a: str, b: str, t: float) -> str:
    ra, rb = _rgb(a), _rgb(b)
    return _hex(*(x + (y - x) * t for x, y in zip(ra, rb)))


HEX = re.compile(r"^[0-9A-Fa-f]{6}$")

# ---------------------------------------------------------------- building blocks

# (slug, name, family, moods, primary, accent, accent2). Original palettes, named after places and things.
SEEDS: list[tuple[str, str, str, str, str, str, str]] = [
    ("indigo", "Indigo Ink", "blue", "business tech", "2B3A8C", "14B8A6", "F59E0B"),
    ("navy", "Harbour Navy", "blue", "business", "1E3A5F", "E8A33D", "4FA3A5"),
    ("cobalt", "Cobalt", "blue", "tech bold", "1F4ED8", "F43F5E", "FACC15"),
    ("sky", "Karakoram Sky", "blue", "calm education", "0369A1", "38BDF8", "F97316"),
    ("arctic", "Arctic", "blue", "calm minimal", "1E6091", "76C7C0", "E9C46A"),
    ("denim", "Denim", "blue", "creative", "3B5B92", "E76F51", "F4A261"),
    ("teal", "Indus Teal", "teal", "calm nature", "0F766E", "F59E0B", "E11D48"),
    ("lagoon", "Lagoon", "teal", "fresh", "0E7490", "22C55E", "F472B6"),
    ("mint", "Mint Leaf", "teal", "fresh pastel", "0D9488", "A78BFA", "FB923C"),
    ("jade", "Jade", "green", "nature luxury", "047857", "D4A017", "7C3AED"),
    ("sabz", "Sabz", "green", "nature pakistan", "166534", "F2C14E", "E07A5F"),
    ("forest", "Margalla Forest", "green", "nature calm", "14532D", "A3B18A", "DDA15E"),
    ("olive", "Olive Grove", "green", "nature earthy", "556B2F", "C08552", "8E9AAF"),
    ("lime", "Lime Spark", "green", "bold creative", "3F6212", "84CC16", "06B6D4"),
    ("sage", "Sage", "green", "calm minimal", "4D6A5A", "C9A66B", "7B9EA8"),
    ("saffron", "Saffron", "yellow", "warm bold", "B45309", "0E7490", "DC2626"),
    ("mustard", "Mustard Field", "yellow", "warm earthy", "8A6A00", "2A9D8F", "E76F51"),
    ("honey", "Honey", "yellow", "warm pastel", "A16207", "F472B6", "0EA5E9"),
    ("sunrise", "Sunrise", "orange", "warm creative", "C2410C", "F59E0B", "0E7490"),
    ("tangerine", "Tangerine", "orange", "bold creative", "EA580C", "1D4ED8", "16A34A"),
    ("terracotta", "Terracotta", "orange", "earthy warm", "9A3412", "D6A35C", "3F6C51"),
    ("desert", "Thar Sand", "orange", "earthy calm", "8C5A3C", "C9A227", "457B9D"),
    ("coral", "Coral Reef", "red", "fresh creative", "E4572E", "17BEBB", "FFC914"),
    ("crimson", "Crimson", "red", "bold business", "B91C1C", "1F2937", "F59E0B"),
    ("ruby", "Ruby", "red", "luxury bold", "9F1239", "F5C542", "0F766E"),
    ("rose", "Lahore Rose", "pink", "warm creative", "BE185D", "F59E0B", "6366F1"),
    ("blush", "Blush", "pink", "pastel calm", "B4547A", "7FB3A5", "E9B44C"),
    ("magenta", "Magenta Pop", "pink", "bold creative", "C026D3", "22D3EE", "FACC15"),
    ("violet", "Violet", "purple", "creative tech", "6D28D9", "EC4899", "10B981"),
    ("plum", "Plum", "purple", "luxury calm", "6B2D5C", "E0A458", "4E8098"),
    ("lavender", "Lavender", "purple", "pastel calm", "6D5BA8", "F2A65A", "5FB49C"),
    ("royal", "Royal Court", "purple", "luxury", "3B2A7A", "F5C542", "8B7CF6"),
    ("mughal", "Mughal Gold", "yellow", "luxury pakistan", "7A5C1E", "1F6F5C", "A23B3B"),
    ("lapis", "Lapis", "blue", "luxury", "1D3F8C", "D4AF37", "C2410C"),
    ("ink", "Ink & Paper", "neutral", "minimal academic", "111827", "DC2626", "2563EB"),
    ("graphite", "Graphite", "neutral", "minimal tech", "374151", "10B981", "F59E0B"),
    ("slate", "Slate", "neutral", "business minimal", "334155", "0EA5E9", "F97316"),
    ("stone", "Stone", "neutral", "earthy minimal", "57534E", "B45309", "0F766E"),
    ("mono", "Monochrome", "neutral", "minimal bold", "111111", "E11D48", "2563EB"),
    ("charcoal", "Charcoal Lime", "neutral", "tech bold", "1F2937", "A3E635", "22D3EE"),
    ("espresso", "Espresso", "brown", "earthy warm", "4A2C2A", "C68B59", "7A9E7E"),
    ("cocoa", "Cocoa", "brown", "warm luxury", "5C3D2E", "E0A96D", "2F6690"),
    ("chai", "Chai", "brown", "warm calm", "7C5A43", "D9A05B", "5B8E7D"),
    ("ocean", "Arabian Sea", "blue", "calm fresh", "0C4A6E", "06B6D4", "F97316"),
    ("glacier", "Glacier", "blue", "minimal calm", "2C5D7C", "9AD1D4", "E8A87C"),
    ("electric", "Electric", "blue", "tech bold", "4338CA", "06B6D4", "F43F5E"),
    ("neon", "Neon Night", "purple", "tech bold", "7C3AED", "22D3EE", "F472B6"),
    ("aurora", "Aurora", "teal", "creative tech", "0F766E", "8B5CF6", "F59E0B"),
    ("classroom", "Classroom", "purple", "education fresh", "6D28D9", "EC4899", "10B981"),
    ("chalk", "Chalkboard", "green", "education", "1F4E3D", "F2E8CF", "E76F51"),
    ("crayon", "Crayon Box", "red", "education creative", "D62828", "003049", "FCBF49"),
    ("notebook", "Notebook", "blue", "education academic", "1D4E89", "E63946", "F4A261"),
    ("clinic", "Clinic", "teal", "health calm", "0E7C86", "4C9F70", "F2A541"),
    ("finance", "Ledger", "green", "business finance", "14532D", "1E3A8A", "B45309"),
    ("startup", "Launchpad", "blue", "tech bold", "2563EB", "F97316", "10B981"),
    ("pastel", "Pastel Garden", "pink", "pastel creative", "A5577D", "6FA8A1", "E3B23C"),
    ("nordic", "Nordic", "neutral", "minimal calm", "3D5A6C", "C97C5D", "8AA399"),
    ("bazaar", "Bazaar", "orange", "creative pakistan", "C1440E", "0B6E4F", "E9B000"),
    ("truck", "Truck Art", "red", "creative bold pakistan", "C1121F", "0077B6", "FFB703"),
    ("pine", "Pine & Peach", "green", "fresh warm", "1B4332", "F4A261", "457B9D"),
]
SEED = {s[0]: s for s in SEEDS}

# (slug, name, heading font, body font). Fonts that ship with Microsoft Office on Windows and Mac, so a
# downloaded deck looks right without installing anything.
FONT_PAIRS: list[tuple[str, str, str, str]] = [
    ("clean", "Clean", "Calibri", "Calibri"),
    ("classic", "Classic", "Cambria", "Calibri"),
    ("editorial", "Editorial", "Georgia", "Calibri"),
    ("swiss", "Swiss", "Arial", "Arial"),
    ("geometric", "Geometric", "Century Gothic", "Calibri"),
    ("friendly", "Friendly", "Trebuchet MS", "Trebuchet MS"),
    ("literary", "Literary", "Constantia", "Corbel"),
    ("soft", "Soft", "Candara", "Candara"),
    ("news", "Headline", "Franklin Gothic Medium", "Arial"),
    ("readable", "Readable", "Verdana", "Verdana"),
    ("slab", "Slab", "Rockwell", "Calibri"),
    ("modern", "Modern", "Aptos Display", "Aptos"),
]
FONT = {f[0]: f for f in FONT_PAIRS}

STYLES = ["bar", "band", "corner", "minimal", "frame", "underline", "blob", "dots", "edge", "stripe"]
STYLE_NAMES = {"bar": "Side bar", "band": "Top band", "corner": "Corner", "minimal": "Minimal", "frame": "Frame",
               "underline": "Underline", "blob": "Soft shapes", "dots": "Dots", "edge": "Edge panel",
               "stripe": "Stripes"}
BACKGROUNDS = ["solid", "gradient", "glow"]
CARDS = ["soft", "outline", "shadow", "tint"]


@dataclass(frozen=True)
class Colors:
    bg: str
    surface: str
    text: str
    muted: str
    primary: str
    accent: str
    accent2: str
    dark: bool


def palette(seed_slug: str, mode: str) -> Colors:
    _, _, _, _, p, a, a2 = SEED[seed_slug]
    h, _, s = hls(p)
    if mode == "d":
        bg = from_hls(h, 0.085, min(0.55, s * 0.6 + 0.1))
        surface = from_hls(h, 0.14, min(0.45, s * 0.5 + 0.08))
        text = from_hls(h, 0.95, 0.25)
        muted = ensure_contrast(from_hls(h, 0.72, 0.15), bg, 4.5)
        primary = ensure_contrast(_lift(p), bg, 4.5)       # titles and big shapes
        accent = ensure_contrast(_lift(a), surface, 3.0)
        accent2 = ensure_contrast(_lift(a2), surface, 3.0)
        dark = True
    else:
        bg = from_hls(h, 0.985, min(0.5, s * 0.5))
        surface = from_hls(h, 0.955, min(0.55, s * 0.6))
        text = from_hls(h, 0.12, min(0.45, s * 0.5))
        muted = ensure_contrast(from_hls(h, 0.38, 0.14), bg, 4.5)
        primary = ensure_contrast(p, bg, 4.5)
        accent = ensure_contrast(a, surface, 3.0)
        accent2 = ensure_contrast(a2, surface, 3.0)
        dark = False
    text = ensure_contrast(text, bg, 7.0)
    return Colors(bg, surface, text, muted, primary, accent, accent2, dark)


def _lift(c: str) -> str:
    """Brighter version of a colour for dark backgrounds."""
    h, l, s = hls(c)
    return from_hls(h, max(l, 0.62), min(1.0, s + 0.05))


def _pick(seed_slug: str, mode: str, i: int) -> tuple[str, str, str, str]:
    """Deterministic, varied font/style/background/card choice for the i-th preset of a colour set."""
    d = hashlib.sha1(f"{seed_slug}{mode}{i}".encode()).digest()
    font = FONT_PAIRS[(d[0] + i * 5) % len(FONT_PAIRS)][0]
    style = STYLES[(d[1] + i * 3) % len(STYLES)]
    bg = BACKGROUNDS[d[2] % len(BACKGROUNDS)] if i % 3 else "solid"
    card = CARDS[d[3] % len(CARDS)]
    return font, style, bg, card


PER_SET = 9


def presets() -> list[dict]:
    """The gallery: 9 looks for each of the 120 colour sets, ordered so every page mixes colours and styles."""
    groups = []
    for slug, name, family, moods, *_ in SEEDS:
        for mode in ("l", "d"):
            c = palette(slug, mode)
            seen: set[tuple[str, str]] = set()
            items = []
            i = 0
            while len(items) < PER_SET and i < 60:
                font, style, bg, card = _pick(slug, mode, i)
                i += 1
                if (font, style) in seen:
                    continue
                seen.add((font, style))
                key = f"g-{slug}-{mode}-{font}-{style}-{bg}-{card}"
                items.append(describe_key(key, c, name, family, moods, font, style, bg, card))
            groups.append(items)
    # round-robin: light and dark sets alternate, and the same palette comes back only every 120 tiles
    light, dark = groups[0::2], groups[1::2]
    order = [g for pair in zip(light, dark) for g in pair]
    step = 7     # spread neighbouring palettes apart
    order = [order[(k * step) % len(order)] for k in range(len(order))] if len(order) % step else order
    out = []
    for r in range(PER_SET):
        out.extend(g[r] for g in order if r < len(g))
    return out


def describe_key(key, c: Colors, name, family, moods, font, style, bg, card) -> dict:
    tags = set(moods.split()) | {family, "dark" if c.dark else "light", style, FONT[font][1].lower(), bg}
    return {"key": key, "name": f"{name} · {FONT[font][1]}", "family": family, "dark": c.dark,
            "tags": sorted(tags), "style": style, "font": font, "background": bg, "bg_style": bg, "cards": card,
            "heading_font": FONT[font][2], "body_font": FONT[font][3],
            "bg": c.bg, "bg2": _bg2(c, bg), "surface": c.surface, "text": c.text, "muted": c.muted,
            "primary": c.primary, "accent": c.accent, "accent2": c.accent2}


def _bg2(c: Colors, bg: str) -> str:
    if bg == "gradient":
        return mix(c.bg, c.accent, 0.16 if c.dark else 0.10)
    if bg == "glow":
        return mix(c.bg, c.primary, 0.22 if c.dark else 0.12)
    return ""


# ---------------------------------------------------------------- keys -> theme fields

def parse(key: str) -> dict | None:
    """Theme fields for a g- or x- key, or None if the key is not valid."""
    parts = (key or "").split("-")
    try:
        if parts[0] == "g" and len(parts) in (5, 7):
            slug, mode, font, style = parts[1:5]
            bg, card = (parts[5], parts[6]) if len(parts) == 7 else ("solid", "soft")
            if slug not in SEED or mode not in ("l", "d"):
                return None
            c = palette(slug, mode)
            name = f"{SEED[slug][1]} · {FONT.get(font, FONT_PAIRS[0])[1]}"
        elif parts[0] == "x" and len(parts) == 7:
            cols = parts[1].split(".")
            mode, font, style, bg, card = parts[2:7]
            if len(cols) != 7 or not all(HEX.match(x) for x in cols) or mode not in ("l", "d"):
                return None
            cols = [x.upper() for x in cols]
            b, sf, tx, mu, pr, ac, a2 = cols
            c = Colors(b, sf, ensure_contrast(tx, b, 7.0), ensure_contrast(mu, b, 4.5), ensure_contrast(pr, b, 3.0),
                       ensure_contrast(ac, sf, 3.0), ensure_contrast(a2, sf, 3.0), mode == "d")
            name = "Custom theme"
        else:
            return None
    except (ValueError, KeyError):
        return None
    if font not in FONT or style not in STYLES or bg not in BACKGROUNDS or card not in CARDS:
        return None
    return {"name": name, "dark": c.dark, "bg": c.bg, "surface": c.surface, "text": c.text, "muted": c.muted,
            "primary": c.primary, "accent": c.accent, "accent2": c.accent2, "heading_font": FONT[font][2],
            "body_font": FONT[font][3], "style": style, "bg2": _bg2(c, bg), "bg_style": bg, "cards": card,
            "chart_colors": (c.primary, c.accent, c.accent2, mix(c.primary, c.accent2, 0.5))}


def custom_key(colors: Colors, font="clean", style="minimal", bg="solid", card="soft") -> str:
    cols = ".".join((colors.bg, colors.surface, colors.text, colors.muted, colors.primary, colors.accent,
                     colors.accent2))
    return f"x-{cols}-{'d' if colors.dark else 'l'}-{font}-{style}-{bg}-{card}"


def from_brand(primary: str, accent: str = "", dark: bool = False) -> Colors:
    """A full colour set from one or two brand colours (for "make a theme from my logo or colours")."""
    primary = primary.lstrip("#").upper()
    if not HEX.match(primary):
        raise ValueError("colour must look like #1F6FEB")
    h, l, s = hls(primary)
    accent = accent.lstrip("#").upper() if accent and HEX.match(accent.lstrip("#")) else from_hls(h + 0.45, 0.5, 0.7)
    accent2 = from_hls(h + 0.15, 0.55, 0.65)
    if dark:
        bg, surface = from_hls(h, 0.085, min(0.5, s * 0.6 + 0.1)), from_hls(h, 0.14, min(0.45, s * 0.5 + 0.08))
        text = ensure_contrast(from_hls(h, 0.95, 0.2), bg, 7.0)
        return Colors(bg, surface, text, ensure_contrast(from_hls(h, 0.72, 0.15), bg, 4.5),
                      ensure_contrast(_lift(primary), bg, 4.5), ensure_contrast(_lift(accent), surface, 3.0),
                      ensure_contrast(_lift(accent2), surface, 3.0), True)
    bg, surface = from_hls(h, 0.985, min(0.5, s * 0.5)), from_hls(h, 0.955, min(0.55, s * 0.6))
    text = ensure_contrast(from_hls(h, 0.12, min(0.45, s * 0.5)), bg, 7.0)
    return Colors(bg, surface, text, ensure_contrast(from_hls(h, 0.38, 0.14), bg, 4.5),
                  ensure_contrast(primary, bg, 4.5), ensure_contrast(accent, surface, 3.0),
                  ensure_contrast(accent2, surface, 3.0), False)


# ---------------------------------------------------------------- "describe your theme"

COLOR_WORDS = {
    "blue": "blue", "navy": "blue", "sky": "blue", "نیلا": "blue", "neela": "blue", "aasmani": "blue",
    "teal": "teal", "turquoise": "teal", "firozi": "teal", "فیروزی": "teal",
    "green": "green", "emerald": "green", "olive": "green", "sabz": "green", "سبز": "green", "hara": "green",
    "yellow": "yellow", "gold": "yellow", "golden": "yellow", "peela": "yellow", "پیلا": "yellow", "sunehra": "yellow",
    "orange": "orange", "saffron": "orange", "narangi": "orange", "نارنجی": "orange",
    "red": "red", "maroon": "red", "crimson": "red", "laal": "red", "لال": "red", "سرخ": "red",
    "pink": "pink", "rose": "pink", "gulabi": "pink", "گلابی": "pink",
    "purple": "purple", "violet": "purple", "lavender": "purple", "jamni": "purple", "جامنی": "purple",
    "brown": "brown", "coffee": "brown", "chocolate": "brown", "bhoora": "brown",
    "black": "neutral", "grey": "neutral", "gray": "neutral", "white": "neutral", "monochrome": "neutral",
}
MOOD_WORDS = {
    "business": "business", "corporate": "business", "professional": "business", "finance": "finance",
    "bank": "finance", "tech": "tech", "startup": "tech", "ai": "tech", "software": "tech", "futuristic": "tech",
    "school": "education", "class": "education", "kids": "education", "teacher": "education",
    "education": "education", "lesson": "education", "university": "academic", "thesis": "academic",
    "research": "academic", "academic": "academic", "nature": "nature", "eco": "nature", "green energy": "nature",
    "luxury": "luxury", "premium": "luxury", "elegant": "luxury", "wedding": "luxury", "fashion": "creative",
    "creative": "creative", "fun": "creative", "playful": "creative", "bold": "bold", "vibrant": "bold",
    "calm": "calm", "soft": "pastel", "pastel": "pastel", "minimal": "minimal", "simple": "minimal",
    "clean": "minimal", "warm": "warm", "earthy": "earthy", "health": "health", "medical": "health",
    "pakistan": "pakistan", "desi": "pakistan", "eid": "pakistan", "ramadan": "pakistan", "food": "warm",
    # topic words, so a theme can be picked from what the deck is about
    "bakery": "warm", "restaurant": "warm", "cooking": "warm", "recipe": "warm", "cafe": "warm", "coffee": "warm",
    "marketing": "bold", "sales": "bold", "brand": "bold", "launch": "bold", "sports": "bold", "fitness": "bold",
    "climate": "nature", "water": "nature", "environment": "nature", "agriculture": "nature", "farm": "nature",
    "farming": "nature", "solar": "nature", "energy": "nature", "garden": "nature", "village": "nature",
    "medicine": "health", "hospital": "health", "doctor": "health", "nursing": "health", "mental": "health",
    "investment": "finance", "budget": "finance", "accounting": "finance", "banking": "finance", "tax": "finance",
    "economy": "finance", "coding": "tech", "programming": "tech", "data": "tech", "cyber": "tech",
    "security": "tech", "app": "tech", "robot": "tech", "robotics": "tech", "blockchain": "tech", "crypto": "tech",
    "history": "academic", "literature": "academic", "science": "academic", "physics": "academic",
    "chemistry": "academic", "biology": "academic", "islamic": "academic", "law": "academic",
    "students": "education", "lesson": "education", "students'": "education", "children": "education",
    "beauty": "pastel", "jewellery": "luxury", "jewelry": "luxury", "hotel": "luxury", "real": "business",
    "estate": "business", "strategy": "business", "report": "business", "pitch": "bold", "investors": "business",
    "travel": "fresh", "tourism": "fresh", "ocean": "fresh", "summer": "fresh", "art": "creative",
    "design": "creative", "music": "creative", "film": "creative", "photography": "creative",
}
FONT_WORDS = {"serif": "classic", "elegant": "editorial", "modern": "modern", "friendly": "friendly",
              "playful": "soft", "kids": "soft", "classic": "classic", "news": "news", "bold": "news",
              "geometric": "geometric", "academic": "literary", "readable": "readable", "slab": "slab"}
STYLE_WORDS = {"minimal": "minimal", "simple": "minimal", "clean": "minimal", "frame": "frame",
               "elegant": "frame", "playful": "blob", "fun": "blob", "soft": "blob", "bold": "edge",
               "dots": "dots", "pattern": "stripe", "stripes": "stripe", "corporate": "bar", "tech": "dots"}


def describe(text: str, limit: int = 24) -> list[dict]:
    """Themes that match a description such as "dark blue, modern tech startup" or "سبز اور سنہرا"."""
    t = (text or "").lower()
    words = set(re.findall(r"[\w\u0600-\u06FF]+", t))
    phrases = {p for p in MOOD_WORDS if " " in p and p in t}
    colors = {COLOR_WORDS[w] for w in words if w in COLOR_WORDS}
    moods = {MOOD_WORDS[w] for w in words | phrases if w in MOOD_WORDS}
    fonts = [FONT_WORDS[w] for w in words if w in FONT_WORDS]
    styles = [STYLE_WORDS[w] for w in words if w in STYLE_WORDS]
    want_dark = bool(words & {"dark", "night", "black", "گہرا", "kala", "kaala"})
    want_light = bool(words & {"light", "white", "bright", "روشن", "safed"})
    scored = []
    for slug, name, family, mood_str, *_ in SEEDS:
        m = set(mood_str.split())
        score = 3 * (family in colors) + 2 * len(m & moods) + (name.lower() in t) * 5
        if colors and family not in colors:
            score -= 2
        scored.append((score, slug))
    scored.sort(key=lambda x: (-x[0], x[1]))
    modes = ["d"] if want_dark else ["l"] if want_light else ["l", "d"]
    out = []
    for score, slug in scored[: max(4, limit // len(modes) // 2)]:
        for mode in modes:
            for i in range(3):
                font, style, bg, card = _pick(slug, mode, i)
                font = fonts[i % len(fonts)] if fonts else font
                style = styles[i % len(styles)] if styles else style
                s = SEED[slug]
                out.append(describe_key(f"g-{slug}-{mode}-{font}-{style}-{bg}-{card}", palette(slug, mode),
                                        s[1], s[2], s[3], font, style, bg, card))
    seen, uniq = set(), []
    for d in out:
        sig = d["key"].rsplit("-", 2)[0]
        if sig not in seen:
            seen.add(sig)
            uniq.append(d)
    return uniq[:limit]


AUTO_SKIP = {"clean", "simple", "soft", "minimal", "bold", "fun", "calm", "warm", "real"}
TONE_MOODS = {"professional": "business", "friendly": "creative", "academic": "academic",
              "persuasive": "bold", "simple": "minimal"}


# the hand-made signature themes (app/themes.py) and what each suits; Auto prefers them
SIGNATURE_MOODS = {
    "studio": ("neutral", "minimal tech business"), "editorial": ("orange", "academic creative warm"),
    "corporate": ("blue", "business finance"), "neon": ("purple", "tech bold"),
    "pastel": ("purple", "pastel creative education"), "launch": ("orange", "bold tech business"),
    "noir": ("yellow", "luxury"), "scholar": ("blue", "academic education"), "sage": ("green", "nature calm health"),
    "ocean": ("blue", "fresh tech"), "playground": ("yellow", "education creative"),
    "clinic": ("teal", "health calm"), "terracotta": ("brown", "warm earthy"), "swiss": ("red", "minimal bold"),
    "sabz": ("green", "pakistan nature"),
    # showcase themes with artwork
    "orbit": ("blue", "business tech report"), "blush": ("pink", "creative education warm"),
    "eclipse": ("purple", "tech bold"), "constellation": ("neutral", "business minimal report"),
    "starlight": ("blue", "tech science"), "aurora": ("purple", "creative tech fresh"),
    "seaglass": ("teal", "fresh health calm"), "neonnight": ("purple", "bold tech event"),
    "afterglow": ("orange", "bold creative event"), "evergreen": ("green", "nature business"),
    "skyline": ("blue", "business finance"), "ember": ("orange", "bold business"),
    "frame": ("pink", "education creative"), "gallery": ("neutral", "luxury creative academic"),
}


def auto_pick(topic: str, audience: str = "", tone: str = "") -> str:
    """A gallery theme that suits the deck's topic, audience and tone. Topic words count double, the tone
    once; among the best matches the topic itself decides, so the same topic always gets the same theme."""
    words = set(re.findall(r"[\w\u0600-\u06FF']+", f"{topic} {audience}".lower()))
    # words that describe a look ("clean", "simple") say little about the subject, and "business" fits most
    moods = [MOOD_WORDS[w] for w in words if w in MOOD_WORDS and w not in AUTO_SKIP]
    colors = {COLOR_WORDS[w] for w in words if w in COLOR_WORDS}
    tone_mood = TONE_MOODS.get(tone, "")
    h = int(hashlib.sha1((topic or "").strip().lower().encode()).hexdigest(), 16)

    def score_of(family, mood_str):
        m = set(mood_str.split())
        return sum((1 if x == "business" else 2) for x in moods if x in m) + 3 * (family in colors) \
            + 0.5 * (tone_mood in m)
    sig = [(score_of(f, ms), k) for k, (f, ms) in SIGNATURE_MOODS.items()]
    top = max(sc for sc, _ in sig)
    # designed templates always win: among the best matches, or among all of them when nothing matches
    pool = sorted(k for sc, k in sig if sc == top) if top > 0 else sorted(SIGNATURE_MOODS)
    return pool[h % len(pool)]
    scored = []
    for slug, _, family, mood_str, *_ in SEEDS:
        m = set(mood_str.split())
        score = sum((1 if x == "business" else 2) for x in moods if x in m) + 3 * (family in colors) \
            + 0.5 * (tone_mood in m)
        scored.append((score, slug))
    best = max(sc for sc, _ in scored)
    pool = sorted(slug for sc, slug in scored if sc == best and sc > 0) or ["indigo", "navy", "slate", "teal"]
    slug = pool[h % len(pool)]
    mode = "d" if (h // 7) % 3 == 0 else "l"      # two in three decks are light: easier to print and project
    font, style, bg, card = _pick(slug, mode, (h // 21) % PER_SET)
    return f"g-{slug}-{mode}-{font}-{style}-{bg}-{card}"


def options() -> dict:
    """What the theme builder offers."""
    return {"fonts": [{"key": k, "name": n, "heading": h, "body": b} for k, n, h, b in FONT_PAIRS],
            "styles": [{"key": k, "name": STYLE_NAMES[k]} for k in STYLES],
            "backgrounds": BACKGROUNDS, "cards": CARDS,
            "palettes": [{"key": s[0], "name": s[1], "family": s[2], "colors": [s[4], s[5], s[6]]} for s in SEEDS],
            "combinations": len(SEEDS) * 2 * len(FONT_PAIRS) * len(STYLES) * len(BACKGROUNDS) * len(CARDS)}


def colors_from_image(data: bytes) -> list[str]:
    """The two most useful brand colours in a logo or picture: vivid, not near white or black."""
    import io

    from PIL import Image
    im = Image.open(io.BytesIO(data)).convert("RGBA")
    im.thumbnail((160, 160))
    bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    im = Image.alpha_composite(bg, im).convert("RGB")
    q = im.quantize(colors=12, method=Image.Quantize.MEDIANCUT)
    pal = q.getpalette()
    counts = sorted(q.getcolors(), reverse=True)
    scored = []
    for n, idx in counts:
        r, g, b = pal[idx * 3: idx * 3 + 3]
        hx = f"{r:02X}{g:02X}{b:02X}"
        h, l, s = hls(hx)
        if l > 0.93 or l < 0.06:
            continue
        scored.append((n * (0.3 + s), hx, h))
    scored.sort(reverse=True)
    out: list[str] = []
    for _, hx, h in scored:
        if all(min(abs(h - hls(o)[0]), 1 - abs(h - hls(o)[0])) > 0.06 for o in out):
            out.append(hx)
        if len(out) == 2:
            break
    return out or ["2B3A8C"]
