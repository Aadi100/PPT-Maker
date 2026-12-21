"""Brand logo: checked, trimmed and stored once per account, then copied into each new deck."""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

MAX_BYTES = 2 * 1024 * 1024
DECK_NAME = "brand-logo.png"


def prepare(data: bytes) -> tuple[bytes, bool]:
    """Returns (png bytes, logo_is_dark). Raises ValueError with a message for the person."""
    if len(data) > MAX_BYTES:
        raise ValueError("Logos up to 2 MB.")
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:
        raise ValueError("That file isn't a picture we can use. Use a PNG or JPG.") from None
    if im.format not in ("PNG", "JPEG", "WEBP"):
        raise ValueError("Use a PNG, JPG or WebP logo.")
    im = ImageOps.exif_transpose(im).convert("RGBA")
    if min(im.size) < 32 or im.width * im.height > 40_000_000:
        raise ValueError("The logo is too small. Use one at least 200 px wide.")
    # trim transparent edges, or a plain background colour around an opaque logo
    alpha = im.getchannel("A")
    box = alpha.point(lambda a: 255 if a > 8 else 0).getbbox()
    if box and box != (0, 0, *im.size):
        im = im.crop(box)
    elif alpha.getextrema()[0] > 250:
        rgb = im.convert("RGB")
        bg = Image.new("RGB", rgb.size, rgb.getpixel((0, 0)))
        diff = ImageChops.difference(rgb, bg).convert("L").point(lambda v: 255 if v > 24 else 0)
        box = diff.getbbox()
        if box:
            pad = max(2, int(min(im.size) * 0.02))
            box = (max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))
            im = im.crop(box)
    if not im.getbbox():
        raise ValueError("The logo looks empty.")
    im.thumbnail((900, 900), Image.LANCZOS)
    out = io.BytesIO()
    im.save(out, "PNG", optimize=True)
    return out.getvalue(), is_dark(im)


def is_dark(im: Image.Image) -> bool:
    small = im.copy()
    small.thumbnail((64, 64))
    total = weight = 0.0
    px = small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata()
    for r, g, b, a in px:
        if a > 128:
            total += (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
            weight += 1
    return weight > 0 and total / weight < 0.5


def user_file(data_dir: Path, user_id: str) -> Path:
    return data_dir / "brand" / (hashlib.sha256(str(user_id).encode()).hexdigest()[:20] + ".png")


def aspect(path: Path) -> float:
    with Image.open(path) as im:
        return im.width / max(1, im.height)
