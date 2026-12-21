"""Artwork for the showcase themes, drawn in the theme's own colours.

Each function draws one picture with Pillow and keeps it in the cache folder, named by its settings, so the
same deck always gets the same art and nothing is drawn twice. Pictures are PNG; the ones meant to sit on top
of a slide have a transparent background.

Kinds:
  orb      a glass sphere with a soft shadow and a shine, like a 3D render
  trails   neon light trails with a glow, on black
  waves    flowing ribbons of thin translucent lines, like holographic film
  network  points joined by thin lines, like a constellation
  blobs    a soft background of large blurred colour shapes
  ring     a thin orbit ring around a sphere
"""
from __future__ import annotations

import hashlib
import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter


def _rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def _path(cache: Path, kind: str, *args) -> Path:
    key = hashlib.sha1(repr((kind, args)).encode()).hexdigest()[:16]
    d = cache / "art"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{kind}-{key}.png"


def orb(cache: Path, c1: str, c2: str, size: int = 900, halo: bool = False) -> Path:
    """A glossy sphere: light from the top left, the deep colour at the bottom right, a soft rim glow."""
    out = _path(cache, "orb", c1, c2, size, halo, 3)
    if out.exists():
        return out
    a, b = _rgb(c1), _rgb(c2)
    hi = _mix(b, (255, 255, 255), 0.55)
    pad = int(size * 0.12)
    S = size + 2 * pad
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # soft shadow under the sphere
    sh = Image.new("L", (S, S), 0)
    ImageDraw.Draw(sh).ellipse((pad + size * 0.12, pad + size * 0.86, pad + size * 0.88, pad + size * 1.02),
                               fill=90)
    sh = sh.filter(ImageFilter.GaussianBlur(size * 0.05))
    img.paste(Image.new("RGBA", (S, S), _mix(a, (0, 0, 0), 0.5) + (255,)), (0, 0), sh)
    # the sphere: a radial gradient centred up and to the left
    body = Image.new("RGBA", (size, size))
    px = body.load()
    cx, cy, r = size * 0.36, size * 0.32, size * 0.5
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - cx, y - cy) / (size * 0.78)
            d = min(1.0, d)
            if d < 0.35:
                col = _mix(hi, b, d / 0.35)
            else:
                col = _mix(b, a, min(1.0, (d - 0.35) / 0.55))
            px[x, y] = col + (255,)
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    # rim light: a bright crescent on the lower right edge
    rim = Image.new("L", (size, size), 0)
    rd = ImageDraw.Draw(rim)
    rd.ellipse((0, 0, size - 1, size - 1), fill=120)
    rd.ellipse((-size * 0.06, -size * 0.06, size * 0.95, size * 0.95), fill=0)
    rim = ImageChops.multiply(rim.filter(ImageFilter.GaussianBlur(size * 0.03)), mask)
    body.paste(Image.new("RGBA", (size, size), _mix(b, (255, 255, 255), 0.6) + (255,)), (0, 0), rim)
    # specular highlight
    spec = Image.new("L", (size, size), 0)
    ImageDraw.Draw(spec).ellipse((size * 0.18, size * 0.12, size * 0.46, size * 0.34), fill=170)
    spec = spec.filter(ImageFilter.GaussianBlur(size * 0.045))
    body.paste(Image.new("RGBA", (size, size), (255, 255, 255, 255)), (0, 0), spec)
    img.paste(body, (pad, pad), mask)
    if halo:    # a pale ring a little larger than the sphere, like a glass disc behind it
        ring = Image.new("L", (S, S), 0)
        rd = ImageDraw.Draw(ring)
        rd.ellipse((pad * 0.2, pad * 0.2, S - pad * 0.2, S - pad * 0.2), outline=150, width=max(2, size // 60))
        ring = ring.filter(ImageFilter.GaussianBlur(2))
        under = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        under.paste(Image.new("RGBA", (S, S), _mix(b, (255, 255, 255), 0.5) + (255,)), (0, 0), ring)
        img = Image.alpha_composite(under, img)
    img.save(out)
    return out


def trails(cache: Path, colors: list[str], w: int = 1600, h: int = 900, bg: str = "050507", seed: int = 1,
           clear: float = 0.0) -> Path:
    """Bright light trails sweeping across a dark field, each with a wide soft glow. clear (0 to 1) dims a soft
    band across the middle, so a title set there stays easy to read."""
    out = _path(cache, "trails", tuple(colors), w, h, bg, seed, clear, 2)
    if out.exists():
        return out
    rnd = random.Random(seed)
    base = Image.new("RGB", (w, h), _rgb(bg))
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    core = Image.new("RGB", (w, h), (0, 0, 0))
    gd, cd = ImageDraw.Draw(glow), ImageDraw.Draw(core)
    n = 7
    for i in range(n):
        col = _rgb(colors[i % len(colors)])
        y0 = h * (0.15 + 0.7 * rnd.random())
        amp = h * (0.18 + 0.25 * rnd.random())
        ph = rnd.random() * math.tau
        k = 0.8 + rnd.random() * 1.4
        pts = [(x, y0 + amp * math.sin(k * x / w * math.pi + ph) - (x / w - 0.5) * h * 0.5)
               for x in range(-40, w + 41, 8)]
        gd.line(pts, fill=col, width=int(h * 0.05))
        cd.line(pts, fill=_mix(col, (255, 255, 255), 0.55), width=max(3, int(h * 0.006)))
    glow = glow.filter(ImageFilter.GaussianBlur(h * 0.05))
    halo = core.filter(ImageFilter.GaussianBlur(h * 0.008))
    img = ImageChops.add(base, glow)
    img = ImageChops.add(img, halo)
    img = ImageChops.add(img, core)
    if clear:
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rectangle((0, h * 0.3, w, h * 0.7), fill=int(255 * clear))
        m = m.filter(ImageFilter.GaussianBlur(h * 0.08))
        img = Image.composite(Image.new("RGB", (w, h), _rgb(bg)), img, m)
    img.save(out)
    return out


def waves(cache: Path, colors: list[str], bg: str, w: int = 1600, h: int = 900, seed: int = 1,
          low: float = 0.0) -> Path:
    """Ribbons of many thin lines that fan out and cross, fading in and out: holographic film."""
    out = _path(cache, "waves", tuple(colors), bg, w, h, seed, low, 2)
    if out.exists():
        return out
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, h), _rgb(bg) + (255,))
    for band in range(3):
        col_a = _rgb(colors[band % len(colors)])
        col_b = _rgb(colors[(band + 1) % len(colors)])
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        y0 = h * (0.55 + low + (0.15 - low * 0.5) * band)
        amp = h * (0.12 + 0.06 * rnd.random()) * (1 - low)
        ph = rnd.random() * math.tau
        for j in range(26):
            t = j / 25
            col = _mix(col_a, col_b, t)
            off = (t - 0.5) * h * 0.22
            pts = [(x, y0 + off * math.sin(x / w * math.pi) + amp * math.sin(x / w * math.tau * 0.8 + ph + t))
                   for x in range(0, w + 1, 8)]
            ld.line(pts, fill=col + (int(110 + 140 * math.sin(t * math.pi)),), width=3)
        layer = layer.filter(ImageFilter.GaussianBlur(0.8))
        img = Image.alpha_composite(img, layer)
    soft = img.filter(ImageFilter.GaussianBlur(12))
    img = Image.blend(img, soft, 0.25)
    img.convert("RGB").save(out)
    return out


def network(cache: Path, color: str, w: int = 1200, h: int = 900, seed: int = 1, points: int = 34) -> Path:
    """Points joined to their nearest neighbours by thin lines, with small dots at the joins."""
    out = _path(cache, "network", color, w, h, seed, points, 2)
    if out.exists():
        return out
    rnd = random.Random(seed)
    col = _rgb(color)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # points crowd toward the top right corner and thin out toward the bottom left
    pts = []
    for _ in range(points):
        u, v = rnd.random() ** 0.7, rnd.random() ** 1.4
        pts.append((w * (1 - u * 0.95), h * v * 0.95 + h * 0.02))
    for i, p in enumerate(pts):
        near = sorted(range(len(pts)), key=lambda j: (pts[j][0] - p[0]) ** 2 + (pts[j][1] - p[1]) ** 2)[1:4]
        for j in near:
            d.line([p, pts[j]], fill=col + (150,), width=2)
    for x, y in pts:
        r = rnd.choice((3, 4, 6))
        d.ellipse((x - r, y - r, x + r, y + r), fill=col + (230,))
    img.save(out)
    return out


def blobs(cache: Path, colors: list[str], bg: str, w: int = 1600, h: int = 900, seed: int = 1,
          strength: float = 0.55) -> Path:
    """A calm background: a few very large blurred colour shapes over the base colour."""
    out = _path(cache, "blobs", tuple(colors), bg, w, h, seed, strength, 2)
    if out.exists():
        return out
    rnd = random.Random(seed)
    base = _rgb(bg)
    img = Image.new("RGB", (w // 4, h // 4), base)
    d = ImageDraw.Draw(img)
    for i, c in enumerate(colors * 2):
        x, y = rnd.uniform(-0.1, 1.1) * w / 4, rnd.uniform(-0.1, 1.1) * h / 4
        r = rnd.uniform(0.18, 0.32) * w / 4
        d.ellipse((x - r, y - r, x + r, y + r), fill=_mix(base, _rgb(c), strength))
    img = img.filter(ImageFilter.GaussianBlur(w / 4 * 0.09)).resize((w, h), Image.BICUBIC)
    img.save(out)
    return out


def ring(cache: Path, color: str, w: int = 1200, h: int = 500, tilt: float = 0.0) -> Path:
    """A thin glowing ellipse, to lay over a sphere like an orbit."""
    out = _path(cache, "ring", color, w, h, tilt, 1)
    if out.exists():
        return out
    col = _rgb(color)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((8, 8, w - 8, h - 8), outline=col + (220,), width=max(3, h // 90))
    glow = img.filter(ImageFilter.GaussianBlur(6))
    img = Image.alpha_composite(glow, img)
    if tilt:
        img = img.rotate(tilt, expand=True, resample=Image.BICUBIC)
    img.save(out)
    return out


def shaped_photo(cache: Path, src: Path, w: int, h: int, shape: str = "rounded", radius: float = 0.12) -> Path:
    """The photo cropped to fill w x h, then cut to a rounded rectangle or a circle, with a clear background."""
    out = _path(cache, "photo", str(src), src.stat().st_mtime if src.exists() else 0, w, h, shape, radius, 1)
    if out.exists():
        return out
    im = Image.open(src).convert("RGB")
    k = max(w / im.width, h / im.height)
    im = im.resize((max(w, int(im.width * k + 0.5)), max(h, int(im.height * k + 0.5))), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    im = im.crop((x, y, x + w, y + h)).convert("RGBA")
    s = 3   # draw the mask larger, then shrink it, for smooth edges
    m = Image.new("L", (w * s, h * s), 0)
    d = ImageDraw.Draw(m)
    if shape == "circle":
        d.ellipse((0, 0, w * s - 1, h * s - 1), fill=255)
    else:
        d.rounded_rectangle((0, 0, w * s - 1, h * s - 1), radius=int(min(w, h) * s * radius), fill=255)
    im.putalpha(m.resize((w, h), Image.LANCZOS))
    im.save(out)
    return out


def layers(cache: Path, colors: list[str], bg: str, w: int = 1600, h: int = 900, seed: int = 1,
           top: float = 0.45) -> Path:
    """Layered paper-cut waves rising from the bottom, each casting a soft shadow on the one behind."""
    out = _path(cache, "layers", tuple(colors), bg, w, h, seed, top, 2)
    if out.exists():
        return out
    rnd = random.Random(seed)
    img = Image.new("RGBA", (w, h), _rgb(bg) + (255,))
    n = len(colors)
    for i, c in enumerate(colors):
        base = h * (top + (1 - top) * i / n)
        amp = h * (0.05 + 0.04 * rnd.random())
        ph, k = rnd.random() * math.tau, 1.0 + rnd.random() * 1.2
        pts = [(x, base + amp * math.sin(x / w * math.tau * k / 2 + ph)) for x in range(0, w + 1, 10)]
        poly = pts + [(w, h), (0, h)]
        sh = Image.new("L", (w, h), 0)
        ImageDraw.Draw(sh).polygon([(x, y - h * 0.01) for x, y in poly], fill=70)
        sh = sh.filter(ImageFilter.GaussianBlur(h * 0.018))
        img.paste(Image.new("RGBA", (w, h), (0, 0, 0, 255)), (0, 0), sh)
        layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        top_c, bot_c = _mix(_rgb(c), (255, 255, 255), 0.12), _mix(_rgb(c), (0, 0, 0), 0.1)
        grad = Image.new("RGBA", (w, h))
        gd = ImageDraw.Draw(grad)
        for y in range(h):
            gd.line([(0, y), (w, y)], fill=_mix(top_c, bot_c, y / h) + (255,))
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon(poly, fill=255)
        img.paste(grad, (0, 0), m)
    img.convert("RGB").save(out)
    return out


def halftone(cache: Path, color: str, bg: str, w: int = 1200, h: int = 900, corner: str = "br") -> Path:
    """A field of dots that grow toward one corner, like print halftone. Transparent background."""
    out = _path(cache, "halftone", color, bg, w, h, corner, 1)
    if out.exists():
        return out
    img = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    col = _rgb(color) + (255,)
    step = 34
    for y in range(0, h * 2, step):
        for x in range(0, w * 2, step):
            ox = x + (step / 2 if (y // step) % 2 else 0)
            fx = ox / (w * 2) if "r" in corner else 1 - ox / (w * 2)
            fy = y / (h * 2) if "b" in corner else 1 - y / (h * 2)
            k = max(0.0, (fx + fy) / 2 - 0.25) / 0.75
            r = step * 0.48 * k ** 1.3
            if r > 1.2:
                d.ellipse((ox - r, y - r, ox + r, y + r), fill=col)
    img.resize((w, h), Image.LANCZOS).save(out)
    return out


def grid(cache: Path, color: str, glow: str, bg: str, w: int = 1600, h: int = 900) -> Path:
    """A glowing floor grid running to the horizon, with a soft light above it: a tech launch stage."""
    out = _path(cache, "grid", color, glow, bg, w, h, 1)
    if out.exists():
        return out
    base = Image.new("RGB", (w, h), _rgb(bg))
    lines = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(lines)
    hz = int(h * 0.58)
    col = _rgb(color)
    for i in range(-24, 25):          # lines running to the vanishing point
        d.line([(w / 2 + i * w * 0.012, hz), (w / 2 + i * w * 0.16, h)], fill=col, width=2)
    y, gap = hz, 4.0
    while y < h:                      # cross lines, closer together near the horizon
        d.line([(0, int(y)), (w, int(y))], fill=col, width=2)
        gap *= 1.28
        y += gap
    fade = Image.new("L", (w, h), 0)
    fd = ImageDraw.Draw(fade)
    for yy in range(hz, h):
        fd.line([(0, yy), (w, yy)], fill=int(255 * min(1, (yy - hz) / (h - hz) * 1.6)))
    lines = Image.composite(lines, Image.new("RGB", (w, h), (0, 0, 0)), fade)
    halo = Image.new("RGB", (w, h), (0, 0, 0))
    ImageDraw.Draw(halo).ellipse((w * 0.2, hz - h * 0.35, w * 0.8, hz + h * 0.12), fill=_mix(_rgb(glow), (0, 0, 0), 0.35))
    halo = halo.filter(ImageFilter.GaussianBlur(h * 0.12))
    img = ImageChops.add(base, halo)
    img = ImageChops.add(img, lines.filter(ImageFilter.GaussianBlur(3)))
    img = ImageChops.add(img, lines)
    img.save(out)
    return out


def rings(cache: Path, colors: list[str], size: int = 1000, n: int = 6) -> Path:
    """Concentric rings of different weights and colours, some only partly drawn. Transparent background."""
    out = _path(cache, "rings", tuple(colors), size, n, 1)
    if out.exists():
        return out
    s = 2
    img = Image.new("RGBA", (size * s, size * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size * s / 2
    for i in range(n):
        r = c * (0.98 - i * 0.14)
        col = _rgb(colors[i % len(colors)]) + (255,)
        wdt = int(size * s * (0.006 if i % 2 else 0.03))
        box = (c - r, c - r, c + r, c + r)
        if i % 3 == 1:
            d.arc(box, start=200 + i * 25, end=470 + i * 25, fill=col, width=wdt)
        else:
            d.ellipse(box, outline=col, width=wdt)
    img.resize((size, size), Image.LANCZOS).save(out)
    return out
