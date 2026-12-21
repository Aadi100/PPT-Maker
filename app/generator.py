"""The two-step pipeline: outline first (cheap, editable), then full slides, then images and rendering."""
from __future__ import annotations

import concurrent.futures as cf
import uuid
from pathlib import Path
from typing import Callable

from . import images as img_mod
from . import prompts, templates
from .designer import coerce_slide, normalize
from .llm import Provider, Usage
from .models import Deck, GenerateRequest, Outline, OutlineItem, Slide
from .sources import condense

Progress = Callable[[str, float], None]


def _noop(msg: str, frac: float) -> None:
    pass


def source_for_ai(text: str, detail: str) -> str:
    budget = {"brief": 8000, "normal": 12000, "detailed": 20000}[detail]
    return condense(text, budget) if text else ""


def make_outline(req: GenerateRequest, provider: Provider) -> tuple[Outline, Usage]:
    src = source_for_ai(req.source_text, req.detail)
    structure = templates.structure_for(req.template, req.slides, req.language, req.topic.strip()[:80])
    prompt = prompts.outline_prompt(req.topic, src, req.slides, req.language, req.tone, req.audience, req.detail,
                                    structure)
    ctx = {"topic": req.topic, "source": src, "n": req.slides, "language": req.language, "structure": structure}
    data, usage = provider.json(prompts.SYSTEM, prompt, max_tokens=2048, task="outline", context=ctx)
    raw = data.get("slides") or []
    items = []
    for r in raw[: req.slides + 2]:
        if isinstance(r, dict) and (r.get("title") or "").strip():
            lay = coerce_slide({"layout": r.get("layout")}).layout
            pts = r.get("points") or []
            items.append(OutlineItem(title=str(r["title"])[:200], layout=lay,
                                     points=[str(p)[:200] for p in pts if p][:6] if isinstance(pts, list) else []))
    if not items:
        items = [OutlineItem(title=req.topic or "Presentation", layout="title")]
    deck_title = str(data.get("title") or req.topic or items[0].title)[:200]
    if items[0].layout != "title":          # the plan must open on a cover; keep the slide count asked for
        items.insert(0, OutlineItem(title=deck_title, layout="title"))
        if len(items) > req.slides:
            drop = next((i for i in range(len(items) - 2, 0, -1) if items[i].layout != "closing"), None)
            if drop:
                items.pop(drop)
    for it in items[1:]:                     # an agenda titled like the cover reads as a repeat
        if it.layout == "agenda" and it.title.strip().lower() == deck_title.strip().lower():
            it.title = {"ur": "ایجنڈا", "roman_ur": "Aaj ka agenda"}.get(req.language, "Agenda")
    return Outline(title=deck_title,
                   subtitle=str(data.get("subtitle") or "")[:300], language=req.language, slides=items), usage


def write_slides(req: GenerateRequest, outline: Outline, provider: Provider, progress: Progress = _noop,
                 batch: int = 6) -> tuple[list[Slide], Usage]:
    src = source_for_ai(req.source_text, req.detail)
    od = outline.model_dump()
    n = len(outline.slides)
    groups = [list(range(i, min(n, i + batch))) for i in range(0, n, batch)]
    usage = Usage()
    results: dict[int, list[Slide]] = {}

    def run(idx: list[int]):
        prompt = prompts.slides_prompt(od, idx, req.language, req.tone, req.detail, src, req.audience)
        ctx = {"outline": od, "indices": idx, "language": req.language, "source": src}
        data, u = provider.json(prompts.SYSTEM, prompt, max_tokens=min(8000, 900 * len(idx) + 500),
                                task="slides", context=ctx)
        raw = data.get("slides") if isinstance(data, dict) else data
        raw = raw if isinstance(raw, list) else []
        out = []
        for k, i in enumerate(idx):
            r = raw[k] if k < len(raw) else {"title": outline.slides[i].title, "layout": outline.slides[i].layout,
                                               "bullets": outline.slides[i].points}
            s = coerce_slide(r)
            if not s.title:
                s.title = outline.slides[i].title
            out.append(s)
        return idx[0], out, u

    done = 0
    with cf.ThreadPoolExecutor(max_workers=3) as ex:
        for start, out, u in ex.map(run, groups):
            results[start] = out
            usage.add(u)
            done += 1
            progress("Writing slides", 0.2 + 0.5 * done / len(groups))
    slides = [s for k in sorted(results) for s in results[k]]
    if slides and slides[0].layout == "title" and not slides[0].subtitle:
        slides[0].subtitle = outline.subtitle
    return slides, usage


def add_images(deck: Deck, source: img_mod.ImageSource, deck_dir: Path, progress: Progress = _noop) -> int:
    used: set[str] = set()
    wanted = [s for s in deck.slides if s.layout in ("bullets_image", "image_full", "title") and not s.image]
    count = 0
    for k, s in enumerate(wanted):
        q = s.image_query or (deck.title if s.layout == "title" else s.title)
        aspect = {"bullets_image": 0.42 * 13.333 / 7.5, "image_full": 13.333 / 7.5,
                  "title": 0.45 * 13.333 / 7.5}[s.layout]
        ref = img_mod.fetch_for(q, source, deck_dir, aspect, used)
        if ref:
            s.image = ref
            count += 1
        progress("Finding images", 0.7 + 0.15 * (k + 1) / max(1, len(wanted)))
    return count


def add_videos(deck: Deck, source, deck_dir: Path, limit: int = 2, progress: Progress = _noop) -> int:
    """Short clips on the strongest picture slides: full-picture slides first, then picture-and-text ones."""
    from . import videos as vid_mod
    if limit <= 0 or getattr(source, "name", "none") == "none":
        return 0
    order = [s for s in deck.slides if s.layout == "image_full"] + \
            [s for s in deck.slides if s.layout == "bullets_image"]
    used: set[str] = set()
    count = 0
    for s in order:
        if count >= limit:
            break
        aspect = 13.333 / 7.5 if s.layout == "image_full" else 0.42 * 13.333 / 7.5
        ref = vid_mod.fetch_video(s.image_query or s.title, source, deck_dir, aspect, used)
        if ref:
            s.video = ref
            count += 1
        progress("Finding video clips", 0.85 + 0.05 * (count / max(1, limit)))
    return count


def build_deck(req: GenerateRequest, provider: Provider, image_source: img_mod.ImageSource, deck_dir: Path,
               progress: Progress = _noop, deck_id: str | None = None, video_source=None,
               max_videos: int = 0) -> tuple[Deck, Usage]:
    usage = Usage()
    outline = req.outline
    if outline is None:
        progress("Planning the outline", 0.05)
        outline, u = make_outline(req, provider)
        usage.add(u)
    progress("Writing slides", 0.2)
    slides, u = write_slides(req, outline, provider, progress)
    usage.add(u)
    deck = Deck(id=deck_id or uuid.uuid4().hex[:12], title=outline.title, subtitle=outline.subtitle,
                language=req.language, theme=req.theme, tone=req.tone, audience=req.audience, slides=slides)
    deck = normalize(deck, images=req.images and image_source.name != "none")
    guard_facts(deck, req)
    if req.images:
        progress("Finding images", 0.7)
        add_images(deck, image_source, deck_dir, progress)
    if req.videos and video_source is not None and max_videos > 0:
        progress("Finding video clips", 0.85)
        add_videos(deck, video_source, deck_dir, max_videos, progress)
    return deck, usage


def guard_facts(deck: Deck, req: GenerateRequest) -> Deck:
    """Keep made-up facts off topic-only decks: no invented chart sources, no invented people's names.
    The cover slide always carries the deck title."""
    if deck.slides and deck.slides[0].layout == "title" and deck.title:
        deck.slides[0].title = deck.title
    if req.source_text.strip():
        deck.from_source = True
        return deck
    deck.from_source = False
    topic = req.topic.lower()
    placeholder = "[نام]" if req.language == "ur" else "[Name]"
    for s in deck.slides:
        if s.chart:
            s.chart.source = ""
        if s.layout == "team":
            for it in s.items:
                if it.title and it.title.lower() not in topic:
                    it.title = placeholder
    return deck


def rewrite_slide(deck: Deck, index: int, instruction: str, provider: Provider) -> tuple[Slide, Usage]:
    s = deck.slides[index]
    sd = s.model_dump(exclude={"image", "video"})
    prompt = prompts.rewrite_prompt(sd, instruction, deck.language)
    data, usage = provider.json(prompts.SYSTEM, prompt, max_tokens=1500, task="rewrite",
                                context={"slide": sd, "instruction": instruction, "language": deck.language})
    new = coerce_slide(data.get("slide") if isinstance(data, dict) and "slide" in data else data)
    if not new.title:
        new.title = s.title
    new.image = s.image if new.layout in ("bullets_image", "image_full", "title") else None
    fixed = normalize(Deck(title=deck.title, slides=[Slide(layout="title", title=deck.title), new]),
                      images=True).slides[1]
    return fixed, usage


def insert_slide(deck: Deck, after: int, request: str, provider: Provider) -> tuple[Slide, Usage]:
    titles = [s.title for s in deck.slides]
    prompt = prompts.insert_prompt(deck.title, titles, after, request, deck.language, deck.tone)
    data, usage = provider.json(prompts.SYSTEM, prompt, max_tokens=1500, task="insert",
                                context={"request": request, "language": deck.language, "deck_title": deck.title})
    new = coerce_slide(data.get("slide") if isinstance(data, dict) and "slide" in data else data)
    if new.layout in ("title", "closing"):
        new.layout = "bullets"
    fixed = normalize(Deck(title=deck.title, slides=[Slide(layout="title", title=deck.title), new]),
                      images=True).slides[1:]
    return fixed[0], usage


def translate_deck(deck: Deck, language: str, provider: Provider, progress: Progress = _noop,
                   batch: int = 6) -> tuple[Deck, Usage]:
    """A copy of the deck in another language. Layouts, numbers and pictures stay; words change."""
    usage = Usage()
    out_slides: list[Slide] = []
    n = len(deck.slides)
    for k in range(0, n, batch):
        part = [s.model_dump(exclude={"image"}) for s in deck.slides[k:k + batch]]
        prompt = prompts.translate_prompt(part, language)
        data, u = provider.json(prompts.SYSTEM, prompt, max_tokens=min(8000, 900 * len(part) + 500),
                                task="translate", context={"slides": part, "language": language})
        usage.add(u)
        raw = data.get("slides") if isinstance(data, dict) else data
        raw = raw if isinstance(raw, list) else []
        for j, orig in enumerate(deck.slides[k:k + batch]):
            new = coerce_slide(raw[j]) if j < len(raw) else orig.model_copy(deep=True)
            new.layout = orig.layout          # translation never changes the design
            new.image = orig.image
            new.image_query = orig.image_query
            if new.chart and orig.chart:      # numbers come from the original, never from the model
                for se_new, se_old in zip(new.chart.series, orig.chart.series):
                    se_new.values = list(se_old.values)
            out_slides.append(new)
        progress("Translating", (k + batch) / max(1, n))
    copy = deck.model_copy(deep=True)
    copy.slides, copy.language = out_slides, language
    copy.title = out_slides[0].title if out_slides and out_slides[0].layout == "title" else deck.title
    return normalize(copy, images=True), usage
