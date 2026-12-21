"""The deck format. The AI writes this JSON, the editor changes it, and the renderer reads it."""
from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

LAYOUTS = (
    "title",          # cover slide
    "agenda",         # numbered list of sections
    "section",        # section divider
    "bullets",        # title + bullet points
    "bullets_image",  # bullets beside a picture
    "image_full",     # big picture with a caption band
    "two_column",     # two titled columns
    "comparison",     # left vs right (pros/cons, before/after)
    "icon_grid",      # 3 to 6 short items with icons
    "stats",          # 2 to 4 big numbers
    "process",        # 3 to 6 numbered steps
    "timeline",       # 3 to 6 dated events
    "quote",          # one quotation
    "statement",      # one big message, centered
    "team",           # 2 to 6 people: name, role
    "pricing",        # 2 to 4 price tiers with features
    "table",          # native table
    "chart",          # native chart
    "closing",        # thank you / call to action
)
Layout = Literal[LAYOUTS]  # type: ignore[valid-type]
Language = Literal["en", "ur", "roman_ur"]


class Item(BaseModel):
    """A titled item used by icon_grid, process, timeline, two_column, comparison and stats."""
    title: str = ""
    text: str = ""
    icon: str = ""       # a Lucide icon name or a keyword
    value: str = ""      # stats: the big number, timeline: the date


class ChartSeries(BaseModel):
    name: str = "Series 1"
    values: list[float] = Field(default_factory=list)


class Chart(BaseModel):
    type: Literal["bar", "column", "line", "pie", "doughnut"] = "column"
    categories: list[str] = Field(default_factory=list)
    series: list[ChartSeries] = Field(default_factory=list)
    unit: str = ""
    source: str = ""

    @field_validator("categories")
    @classmethod
    def _cats(cls, v: list[str]) -> list[str]:
        return [str(x)[:40] for x in v][:12]


class VideoRef(BaseModel):
    path: str = ""          # .mp4 under the deck folder
    poster: str = ""        # .jpg under the deck folder, shown before it plays and in PDFs
    url: str = ""
    creator: str = ""
    license: str = ""
    license_url: str = ""
    landing_url: str = ""
    duration: float = 0.0


class ImageRef(BaseModel):
    path: str = ""          # local file under the deck folder
    url: str = ""           # where it came from
    title: str = ""
    creator: str = ""
    license: str = ""       # e.g. "CC BY 4.0", "CC0", "Pexels License", "Uploaded"
    license_url: str = ""
    landing_url: str = ""

    @property
    def credit(self) -> str:
        if self.license in ("Uploaded", ""):
            return ""
        bits = [f'"{self.title}"' if self.title else "Image"]
        if self.creator:
            bits.append(f"by {self.creator}")
        bits.append(self.license)
        return " ".join(bits)


class Slide(BaseModel):
    layout: Layout = "bullets"
    title: str = ""
    subtitle: str = ""
    bullets: list[str] = Field(default_factory=list)
    items: list[Item] = Field(default_factory=list)
    left: Optional[Item] = None
    right: Optional[Item] = None
    left_bullets: list[str] = Field(default_factory=list)
    right_bullets: list[str] = Field(default_factory=list)
    quote: str = ""
    quote_author: str = ""
    table: list[list[str]] = Field(default_factory=list)
    chart: Optional[Chart] = None
    image_query: str = ""
    image: Optional[ImageRef] = None
    video: Optional[VideoRef] = None
    variant: int = -1    # which look of the layout; -1 picks one so repeated layouts don't look the same
    icon: str = ""
    notes: str = ""

    @field_validator("bullets", "left_bullets", "right_bullets")
    @classmethod
    def _clean_bullets(cls, v: list[str]) -> list[str]:
        out = []
        for b in v:
            b = str(b).strip().lstrip("-•*·").strip()
            if b:
                out.append(b)
        return out


class BrandKit(BaseModel):
    primary: str = ""      # hex like #1F6FEB
    accent: str = ""
    font_heading: str = ""
    font_body: str = ""
    logo_path: str = ""
    logo_dark: bool = False   # mostly dark pixels: drawn on a light plate over dark slides


class Deck(BaseModel):
    id: str = ""
    title: str = ""
    subtitle: str = ""
    author: str = ""
    language: Language = "en"
    theme: str = "radixyn"
    tone: str = "professional"
    audience: str = ""
    slides: list[Slide] = Field(default_factory=list)
    brand: Optional[BrandKit] = None
    watermark: bool = False
    sources: list[str] = Field(default_factory=list)
    from_source: bool = True    # False: made from a topic only, so any numbers are examples

    @property
    def rtl(self) -> bool:
        return self.language == "ur"


class OutlineItem(BaseModel):
    title: str
    layout: Layout = "bullets"
    points: list[str] = Field(default_factory=list)


class Outline(BaseModel):
    title: str
    subtitle: str = ""
    language: Language = "en"
    slides: list[OutlineItem] = Field(default_factory=list)


class GenerateRequest(BaseModel):
    topic: str = ""
    source_text: str = ""            # filled from an uploaded file
    slides: int = Field(default=8, ge=3, le=40)
    language: Language = "en"
    tone: str = "professional"       # professional | friendly | academic | persuasive | simple
    audience: str = ""
    theme: str = "radixyn"
    images: bool = True
    videos: bool = True              # short clips on up to a few picture slides, when a video library is set up
    detail: Literal["brief", "normal", "detailed"] = "normal"
    template: str = Field(default="", max_length=40)   # starter template key, see app/templates.py
    outline: Optional[Outline] = None  # when given, slides follow it
