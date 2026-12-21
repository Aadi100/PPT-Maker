"""Lucide icons (ISC license, bundled in assets/icons). Finds an icon for a keyword and renders it to PNG."""
from __future__ import annotations

import functools
import hashlib
import json
import re
from pathlib import Path

ASSETS = Path(__file__).parent / "assets" / "icons"

# words models often use that don't match Lucide names directly
ALIASES = {
    "money": "banknote", "cash": "banknote", "cost": "coins", "price": "tag", "profit": "trending-up",
    "growth": "trending-up", "decline": "trending-down", "people": "users", "team": "users", "customer": "user",
    "security": "shield", "safety": "shield-check", "privacy": "lock", "speed": "zap", "fast": "zap",
    "idea": "lightbulb", "innovation": "lightbulb", "goal": "target", "time": "clock", "world": "globe",
    "global": "globe", "data": "database", "ai": "brain", "learning": "graduation-cap", "education": "graduation-cap",
    "student": "graduation-cap", "teacher": "school", "teach": "school", "health": "heart-pulse", "medicine": "pill", "doctor": "stethoscope",
    "phone": "smartphone", "mobile": "smartphone", "email": "mail", "chat": "message-circle", "law": "scale",
    "legal": "scale", "build": "hammer", "tools": "wrench", "settings": "settings", "process": "workflow",
    "energy": "zap", "solar": "sun", "climate": "thermometer", "water": "droplet", "food": "utensils",
    "farm": "tractor", "agriculture": "wheat", "travel": "plane", "car": "car", "shop": "store", "sales": "shopping-cart",
    "market": "store", "home": "house", "city": "building-complex", "company": "building", "check": "circle-check",
    "warning": "triangle-exclamation-point", "risk": "triangle-exclamation-point", "question": "circle-question-mark", "search": "search",
    "chart": "chart-column", "analytics": "chart-line", "report": "file-text", "document": "file-text",
    "book": "book-open", "research": "microscope", "science": "flask-conical", "quality": "badge-check",
    "award": "award", "success": "trophy", "star": "star", "love": "heart", "community": "users-round",
    "network": "network", "cloud": "cloud", "code": "code", "software": "code", "computer": "laptop",
    "internet": "wifi", "mosque": "landmark", "government": "landmark", "bank": "landmark", "payment": "credit-card",
    "delivery": "truck", "order": "package", "location": "map-pin", "map": "map", "calendar": "calendar",
    "start": "rocket", "launch": "rocket", "plan": "clipboard-list", "strategy": "compass", "focus": "crosshair",
}


@functools.lru_cache(maxsize=1)
def _data() -> tuple[dict, dict]:
    nodes = json.loads((ASSETS / "icon-nodes.json").read_text(encoding="utf-8"))
    tags = json.loads((ASSETS / "tags.json").read_text(encoding="utf-8"))
    return nodes, tags


@functools.lru_cache(maxsize=4096)
def find_icon(keyword: str) -> str:
    """Best Lucide icon name for a keyword or short phrase. Always returns something."""
    nodes, tags = _data()
    raw = [w for w in re.findall(r"[a-z0-9]+", (keyword or "").lower()) if w]
    words = []
    for w in raw:
        words.append(w)
        for suf in ("ies", "es", "s", "ers", "er", "ing"):
            if w.endswith(suf) and len(w) - len(suf) >= 3:
                stem = w[: -len(suf)] + ("y" if suf == "ies" else "")
                if stem not in words:
                    words.append(stem)
                break
    if not words:
        return "circle-dot"
    slug = "-".join(words)
    if slug in nodes:
        return slug
    for w in words:
        if w in nodes:
            return w
        if w in ALIASES and ALIASES[w] in nodes:
            return ALIASES[w]
        if w.endswith("s") and w[:-1] in nodes:
            return w[:-1]
    best, best_score = "circle-dot", 0
    for name, tlist in tags.items():
        if name not in nodes:
            continue
        score = 0
        for w in words:
            if w in tlist:
                score += 3
            elif any(t.startswith(w) for t in tlist):
                score += 1
            if w in name.split("-"):
                score += 2
        if score > best_score or (score == best_score and score and len(name) < len(best)):
            best, best_score = name, score
    return best


def svg_for(name: str, color: str = "000000", stroke: float = 2.0) -> str:
    nodes, _ = _data()
    parts = nodes.get(name) or nodes["circle-dot"]
    body = []
    for tag, attrs in parts:
        a = " ".join(f'{k}="{v}"' for k, v in attrs.items() if k != "key")
        body.append(f"<{tag} {a}/>")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" '
            f'stroke="#{color}" stroke-width="{stroke}" stroke-linecap="round" stroke-linejoin="round">'
            + "".join(body) + "</svg>")


def icon_png(keyword_or_name: str, color: str, cache_dir: Path, size: int = 256) -> Path:
    name = find_icon(keyword_or_name)
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha1(f"{name}:{color}:{size}".encode()).hexdigest()[:16]
    out = cache_dir / f"icon-{name}-{key}.png"
    if not out.exists():
        try:
            import cairosvg
            cairosvg.svg2png(bytestring=svg_for(name, color).encode(), write_to=str(out),
                             output_width=size, output_height=size)
        except (ImportError, OSError):
            _simple_png(color, out, size)   # no Cairo library (common on Windows): a plain ring instead
    return out


def _simple_png(color: str, out: Path, size: int) -> None:
    from PIL import Image, ImageDraw
    rgb = tuple(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(4, size // 12)
    d.ellipse((size * 0.12, size * 0.12, size * 0.88, size * 0.88), outline=rgb + (255,), width=w)
    d.ellipse((size * 0.42, size * 0.42, size * 0.58, size * 0.58), fill=rgb + (255,))
    im.save(out, "PNG")
