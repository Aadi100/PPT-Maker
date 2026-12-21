"""Short stock video clips for picture slides, from libraries whose licence allows free commercial use.

- pexels (free key, Pexels License): MP4 files in several sizes.
- pixabay (free key, Pixabay Content License): MP4 files in several sizes.

Clips are saved with the deck and embedded in the .pptx as real PowerPoint videos (MP4 / H.264, which
PowerPoint on Windows and Mac plays), with a poster picture so the slide looks right before it plays and in
PDF exports. We keep clips short and small: at most 40 seconds, about 1280 px wide and 25 MB.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import httpx

from .config import Settings
from .images import UA, download, fit_image
from .models import VideoRef

MAX_VIDEO_BYTES = 25 * 1024 * 1024
MAX_SECONDS = 40


class VideoSource:
    name = "none"

    def search(self, query: str, n: int = 4) -> list[dict]:
        return []


def _best(files: list[dict]) -> dict | None:
    """The MP4 closest to 1280 px wide without going over 1920."""
    mp4 = [f for f in files if f.get("url") and (f.get("type") or "video/mp4") == "video/mp4"
           and 600 <= (f.get("width") or 0) <= 1920 and (f.get("width") or 0) >= (f.get("height") or 0)]
    if not mp4:
        return None
    return min(mp4, key=lambda f: (abs((f.get("width") or 0) - 1280), f.get("size") or 0))


class PexelsVideos(VideoSource):
    name = "pexels"

    def __init__(self, key: str, timeout: float = 15.0):
        self.key, self.timeout = key, timeout

    def search(self, query: str, n: int = 4) -> list[dict]:
        r = httpx.get("https://api.pexels.com/videos/search",
                      params={"query": query, "orientation": "landscape", "per_page": max(n, 5), "size": "medium"},
                      headers={"Authorization": self.key, "User-Agent": UA}, timeout=self.timeout)
        r.raise_for_status()
        out = []
        for v in r.json().get("videos", []):
            if (v.get("duration") or 0) > MAX_SECONDS:
                continue
            best = _best([{"url": f.get("link"), "type": f.get("file_type"), "width": f.get("width"),
                           "height": f.get("height")} for f in v.get("video_files", [])])
            if best:
                out.append({"file": best["url"], "poster": v.get("image", ""), "duration": v.get("duration") or 0,
                            "creator": ((v.get("user") or {}).get("name") or "")[:80], "license": "Pexels License",
                            "license_url": "https://www.pexels.com/license/", "landing_url": v.get("url", "")})
        return out[:n]


class PixabayVideos(VideoSource):
    name = "pixabay"

    def __init__(self, key: str, timeout: float = 15.0):
        self.key, self.timeout = key, timeout

    def search(self, query: str, n: int = 4) -> list[dict]:
        r = httpx.get("https://pixabay.com/api/videos/",
                      params={"key": self.key, "q": query[:100], "safesearch": "true", "per_page": max(3, n * 2)},
                      headers={"User-Agent": UA}, timeout=self.timeout)
        r.raise_for_status()
        out = []
        for h in r.json().get("hits", []):
            if (h.get("duration") or 0) > MAX_SECONDS:
                continue
            vids = h.get("videos") or {}
            best = _best([{"url": v.get("url"), "width": v.get("width"), "height": v.get("height"),
                           "size": v.get("size"), "thumb": v.get("thumbnail")} for v in vids.values()])
            if best:
                out.append({"file": best["url"], "poster": best.get("thumb") or "", "duration": h.get("duration") or 0,
                            "creator": (h.get("user") or "")[:80], "license": "Pixabay License",
                            "license_url": "https://pixabay.com/service/license-summary/",
                            "landing_url": h.get("pageURL", "")})
        return out[:n]


class MultiVideos(VideoSource):
    def __init__(self, sources: list[VideoSource]):
        self.sources = sources
        self.name = "+".join(s.name for s in sources) or "none"

    def search(self, query: str, n: int = 4) -> list[dict]:
        out: list[dict] = []
        for s in self.sources:
            try:
                out.extend(s.search(query, n))
            except Exception:
                continue
            if len(out) >= n:
                break
        return out


def get_video_source(settings: Settings) -> VideoSource:
    if not settings.videos_enabled:
        return VideoSource()
    srcs: list[VideoSource] = []
    if settings.pexels_api_key:
        srcs.append(PexelsVideos(settings.pexels_api_key))
    if settings.pixabay_key:
        srcs.append(PixabayVideos(settings.pixabay_key))
    return MultiVideos(srcs) if srcs else VideoSource()


def download_video(url: str, timeout: float = 60.0) -> bytes:
    with httpx.stream("GET", url, timeout=timeout, follow_redirects=True, headers={"User-Agent": UA}) as r:
        r.raise_for_status()
        buf = bytearray()
        for chunk in r.iter_bytes():
            buf.extend(chunk)
            if len(buf) > MAX_VIDEO_BYTES:
                raise ValueError("video too large")
        return bytes(buf)


def looks_like_mp4(data: bytes) -> bool:
    return len(data) > 1000 and data[4:8] == b"ftyp"


def fetch_video(query: str, source: VideoSource, dest_dir: Path, aspect: float, used: set[str] | None = None,
                downloader=None, picture_downloader=None) -> VideoRef | None:
    """Find, download and save one clip with its poster picture. None when nothing usable turns up."""
    if not query or source.name == "none":
        return None
    downloader = downloader or download_video
    picture_downloader = picture_downloader or download
    try:
        hits = source.search(query, 4)
    except Exception:
        return None
    for h in hits:
        if used is not None and h["file"] in used:
            continue
        try:
            data = downloader(h["file"])
            poster_data = picture_downloader(h["poster"]) if h.get("poster") else b""
        except Exception:
            continue
        if not looks_like_mp4(data):
            continue
        stem = hashlib.sha1(h["file"].encode()).hexdigest()[:16]
        poster = dest_dir / f"{stem}-poster.jpg"
        if not poster_data or not fit_image(poster_data, poster, aspect):
            continue      # without a poster the slide would show an empty box in PDFs and previews
        (dest_dir / f"{stem}.mp4").write_bytes(data)
        if used is not None:
            used.add(h["file"])
        return VideoRef(path=f"{stem}.mp4", poster=poster.name, url=h["file"], creator=h.get("creator", ""),
                        license=h.get("license", ""), license_url=h.get("license_url", ""),
                        landing_url=h.get("landing_url", ""), duration=float(h.get("duration") or 0))
    return None
