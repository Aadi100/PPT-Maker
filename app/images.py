"""Find photos with licenses that allow commercial use and changes (cropping), and keep the credit.

Sources:
- openverse (default, no key): only CC0, Public Domain Mark and CC BY images. We skip BY-SA (share-alike
  would follow into the edited picture) and every NC/ND license. CC BY needs a credit, which we add.
- pexels (free key): Pexels License, no credit needed, but we still keep it in the notes.
- none: no photos; layouts fall back to icons and shapes.
"""
from __future__ import annotations

import hashlib
import io
import threading
import time
from pathlib import Path

import httpx
from PIL import Image

from .config import Settings
from .models import ImageRef

UA = "RadixynSlides/1.0 (+https://radixyn.com)"
_openverse_lock = threading.Lock()
_last_openverse = [0.0]
LICENSE_NAMES = {"cc0": "CC0", "pdm": "Public Domain", "by": "CC BY"}
MAX_BYTES = 12 * 1024 * 1024


class ImageSource:
    name = "none"

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        return []


class OpenverseSource(ImageSource):
    name = "openverse"

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        with _openverse_lock:  # anonymous use is limited to about 1 request a second
            wait = 1.1 - (time.time() - _last_openverse[0])
            if wait > 0:
                time.sleep(wait)
            _last_openverse[0] = time.time()
        params = {"q": query, "license": "cc0,pdm,by", "mature": "false", "page_size": min(20, max(n, 5)),
                  "aspect_ratio": "wide"}
        r = httpx.get("https://api.openverse.org/v1/images/", params=params, timeout=self.timeout,
                      headers={"User-Agent": UA})
        r.raise_for_status()
        out = []
        for it in r.json().get("results", []):
            lic = (it.get("license") or "").lower()
            if lic not in LICENSE_NAMES:
                continue
            ver = it.get("license_version") or ""
            name = LICENSE_NAMES[lic] + (f" {ver}" if lic == "by" and ver else "")
            out.append(ImageRef(url=it.get("url", ""), title=(it.get("title") or "")[:120],
                                creator=(it.get("creator") or "")[:80], license=name,
                                license_url=it.get("license_url") or "",
                                landing_url=it.get("foreign_landing_url") or ""))
        return out[:n]


class PexelsSource(ImageSource):
    name = "pexels"

    def __init__(self, key: str, timeout: float = 15.0):
        self.key, self.timeout = key, timeout

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        r = httpx.get("https://api.pexels.com/v1/search",
                      params={"query": query, "orientation": "landscape", "per_page": n},
                      headers={"Authorization": self.key, "User-Agent": UA}, timeout=self.timeout)
        r.raise_for_status()
        return [ImageRef(url=p["src"].get("large2x") or p["src"].get("large"), title=(p.get("alt") or "")[:120],
                         creator=p.get("photographer", ""), license="Pexels License",
                         license_url="https://www.pexels.com/license/", landing_url=p.get("url", ""))
                for p in r.json().get("photos", [])]


def get_source(settings: Settings) -> ImageSource:
    if not settings.images_enabled:
        return ImageSource()
    if settings.image_source == "pexels" and settings.pexels_api_key:
        return PexelsSource(settings.pexels_api_key)
    if settings.image_source == "openverse":
        return OpenverseSource()
    return ImageSource()


def fit_image(data: bytes, out: Path, aspect: float, max_w: int = 1600) -> bool:
    """Center-crop to the target aspect (width/height) and save as JPEG. False if too small or broken."""
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:
        return False
    if im.width < 500 or im.height < 300:
        return False
    im = im.convert("RGB")
    w, h = im.size
    if w / h > aspect:
        nw = int(h * aspect)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:
        nh = int(w / aspect)
        top = max(0, int((h - nh) * 0.35))  # a little above center keeps faces and skylines
        im = im.crop((0, top, w, top + nh))
    if im.width > max_w:
        im = im.resize((max_w, int(max_w / aspect)), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "JPEG", quality=84, optimize=True)
    return True


def download(url: str, timeout: float = 20.0) -> bytes:
    with httpx.stream("GET", url, timeout=timeout, follow_redirects=True, headers={"User-Agent": UA}) as r:
        r.raise_for_status()
        buf = bytearray()
        for chunk in r.iter_bytes():
            buf.extend(chunk)
            if len(buf) > MAX_BYTES:
                raise ValueError("image too large")
        return bytes(buf)


def fetch_for(query: str, source: ImageSource, dest_dir: Path, aspect: float,
              used: set[str] | None = None, downloader=None) -> ImageRef | None:
    """Search, download the first usable result not already used in this deck, crop and save it."""
    if not query or source.name == "none":
        return None
    downloader = downloader or download
    try:
        results = source.search(query, 6)
    except Exception:
        return None
    for ref in results:
        if not ref.url or (used is not None and ref.url in used):
            continue
        try:
            data = downloader(ref.url)
        except Exception:
            continue
        name = hashlib.sha1(f"{ref.url}:{aspect:.2f}".encode()).hexdigest()[:16] + ".jpg"
        out = dest_dir / name
        if fit_image(data, out, aspect):
            ref.path = name
            if used is not None:
                used.add(ref.url)
            return ref
    return None
