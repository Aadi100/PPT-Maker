"""Find photos with licenses that allow commercial use and changes (cropping), and keep the credit.

Sources:
- openverse (default, no key): only CC0, Public Domain Mark and CC BY images. We skip BY-SA (share-alike
  would follow into the edited picture) and every NC/ND license. CC BY needs a credit, which we add.
- wikimedia (no key): Wikimedia Commons, only CC0, public domain and CC BY files, credited.
- pexels (free key): Pexels License, no credit needed, but we still keep it in the notes.
- unsplash (free key): Unsplash License, no credit needed; we still keep it and tell Unsplash about the download.
- pixabay (free key): Pixabay Content License, no credit needed.
- auto (default): every source above that is set up, keyed ones first, until enough photos are found.
- none: no photos; layouts fall back to icons and shapes.
"""
from __future__ import annotations

import hashlib
import html
import io
import re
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


class WikimediaSource(ImageSource):
    name = "wikimedia"
    OK = re.compile(r"^(cc0|public domain|pd\b|pdm|cc by \d(\.\d)?$|cc-by-\d(\.\d)?$|cc by$)", re.I)

    def __init__(self, timeout: float = 15.0):
        self.timeout = timeout

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        params = {"action": "query", "format": "json", "generator": "search", "gsrnamespace": "6",
                  "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": str(min(30, n * 4)), "prop": "imageinfo",
                  "iiprop": "url|extmetadata|size|mime", "iiurlwidth": "1600"}
        r = httpx.get("https://commons.wikimedia.org/w/api.php", params=params, timeout=self.timeout,
                      headers={"User-Agent": UA})
        r.raise_for_status()
        pages = sorted((r.json().get("query") or {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
        out = []
        for p in pages:
            info = (p.get("imageinfo") or [{}])[0]
            if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
                continue
            if (info.get("width") or 0) < 800 or (info.get("width") or 0) < (info.get("height") or 0):
                continue          # landscape only, big enough for a slide
            meta = info.get("extmetadata") or {}
            lic = (meta.get("LicenseShortName") or {}).get("value", "").strip()
            if not self.OK.match(lic):
                continue          # no share-alike, non-commercial or no-derivatives files
            artist = html.unescape(re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))).strip()
            title = re.sub(r"^File:|\.[a-z]+$", "", p.get("title", ""), flags=re.I)
            name = "CC0" if lic.lower().startswith("cc0") else "Public Domain" if "public" in lic.lower() or \
                lic.lower().startswith("pd") else lic.upper().replace("CC-BY-", "CC BY ").replace("CC BY", "CC BY")
            out.append(ImageRef(url=info.get("thumburl") or info.get("url", ""), title=title[:120],
                                creator=artist[:80], license=name,
                                license_url=(meta.get("LicenseUrl") or {}).get("value", ""),
                                landing_url=info.get("descriptionurl", "")))
        return out[:n]


class UnsplashSource(ImageSource):
    name = "unsplash"

    def __init__(self, key: str, timeout: float = 15.0):
        self.key, self.timeout = key, timeout

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        r = httpx.get("https://api.unsplash.com/search/photos",
                      params={"query": query, "orientation": "landscape", "per_page": n, "content_filter": "high"},
                      headers={"Authorization": f"Client-ID {self.key}", "Accept-Version": "v1", "User-Agent": UA},
                      timeout=self.timeout)
        r.raise_for_status()
        out = []
        for p in r.json().get("results", []):
            ref = ImageRef(url=(p.get("urls") or {}).get("regular", ""), title=(p.get("alt_description") or "")[:120],
                           creator=((p.get("user") or {}).get("name") or "")[:80], license="Unsplash License",
                           license_url="https://unsplash.com/license",
                           landing_url=(p.get("links") or {}).get("html", ""))
            ref._ping = (p.get("links") or {}).get("download_location", "")  # type: ignore[attr-defined]
            out.append(ref)
        return out

    def used(self, ref: ImageRef) -> None:
        """Unsplash asks apps to report each photo they use."""
        ping = getattr(ref, "_ping", "")
        if ping.startswith("https://api.unsplash.com/"):
            try:
                httpx.get(ping, headers={"Authorization": f"Client-ID {self.key}", "User-Agent": UA}, timeout=5)
            except Exception:
                pass


class PixabaySource(ImageSource):
    name = "pixabay"

    def __init__(self, key: str, timeout: float = 15.0):
        self.key, self.timeout = key, timeout

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        r = httpx.get("https://pixabay.com/api/", params={"key": self.key, "q": query[:100], "image_type": "photo",
                                                          "orientation": "horizontal", "safesearch": "true",
                                                          "per_page": max(3, min(n, 20))},
                      headers={"User-Agent": UA}, timeout=self.timeout)
        r.raise_for_status()
        return [ImageRef(url=h.get("largeImageURL", ""), title=(h.get("tags") or "")[:120],
                         creator=(h.get("user") or "")[:80], license="Pixabay License",
                         license_url="https://pixabay.com/service/license-summary/",
                         landing_url=h.get("pageURL", "")) for h in r.json().get("hits", [])][:n]


class MultiSource(ImageSource):
    """Ask each source in turn until there are enough results; a source that fails is skipped."""
    name = "auto"

    def __init__(self, sources: list[ImageSource]):
        self.sources = sources
        self.name = "+".join(x.name for x in sources) or "none"

    def search(self, query: str, n: int = 5) -> list[ImageRef]:
        out: list[ImageRef] = []
        for src in self.sources:
            try:
                got = src.search(query, n)
            except Exception:
                continue
            for ref in got:
                ref._src = src  # type: ignore[attr-defined]
            out.extend(got)
            if len(out) >= n:
                break
        return out


def get_source(settings: Settings) -> ImageSource:
    if not settings.images_enabled:
        return ImageSource()
    keyed = {"pexels": (PexelsSource, settings.pexels_api_key), "unsplash": (UnsplashSource, settings.unsplash_key),
             "pixabay": (PixabaySource, settings.pixabay_key)}
    choice = settings.image_source
    if choice in keyed:
        cls, key = keyed[choice]
        return cls(key) if key else MultiSource([OpenverseSource(), WikimediaSource()])
    if choice == "openverse":
        return OpenverseSource()
    if choice == "wikimedia":
        return WikimediaSource()
    if choice == "auto":
        srcs: list[ImageSource] = [cls(key) for cls, key in keyed.values() if key]
        return MultiSource(srcs + [OpenverseSource(), WikimediaSource()])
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
            src = getattr(ref, "_src", source)
            if hasattr(src, "used"):
                src.used(ref)
            return ref
    return None
