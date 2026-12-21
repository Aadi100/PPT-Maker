"""Starter templates: a proven slide structure for common decks. The AI keeps the structure and writes the
content for the person's topic. Titles are hints; the AI may adapt them to the topic."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Template:
    key: str
    name: str
    name_ur: str
    blurb: str
    blurb_ur: str
    icon: str
    tone: str
    ask: str          # placeholder for the topic box
    ask_ur: str
    structure: tuple = field(default_factory=tuple)   # (title_en, title_ur, layout)


TEMPLATES: tuple[Template, ...] = (
    Template("pitch", "Startup pitch", "اسٹارٹ اپ پِچ", "Problem, solution, market, money and team for investors.",
             "سرمایہ کاروں کے لیے مسئلہ، حل، مارکیٹ، آمدنی اور ٹیم۔", "rocket", "persuasive",
             "Your startup: what it does and for whom", "آپ کا اسٹارٹ اپ: یہ کیا کرتا ہے اور کس کے لیے",
             (("{t}", "{t}", "title"), ("The problem", "مسئلہ", "statement"), ("Our solution", "ہمارا حل", "bullets_image"),
              ("How it works", "یہ کیسے کام کرتا ہے", "process"), ("Market size", "مارکیٹ کا حجم", "stats"),
              ("Business model", "کاروباری ماڈل", "pricing"), ("Traction so far", "اب تک کی ترقی", "chart"),
              ("Competition", "مقابلہ", "comparison"), ("Our team", "ہماری ٹیم", "team"),
              ("Our ask", "ہماری درخواست", "closing"))),
    Template("business_plan", "Business plan", "کاروباری منصوبہ", "Customers, products, marketing, money and risks.",
             "گاہک، مصنوعات، مارکیٹنگ، آمدنی اور خطرات۔", "briefcase-business", "professional",
             "Your business and where it is", "آپ کا کاروبار اور اس کی جگہ",
             (("{t}", "{t}", "title"), ("Agenda", "ایجنڈا", "agenda"), ("Summary", "خلاصہ", "bullets"),
              ("Our customers", "ہمارے گاہک", "icon_grid"), ("Products and prices", "مصنوعات اور قیمتیں", "pricing"),
              ("Marketing plan", "مارکیٹنگ کا منصوبہ", "process"), ("Costs and income", "اخراجات اور آمدنی", "table"),
              ("First year plan", "پہلے سال کا منصوبہ", "timeline"), ("Risks and how we handle them", "خطرات اور ان کا حل", "comparison"),
              ("Thank you", "شکریہ", "closing"))),
    Template("lesson", "Class lesson", "کلاس کا سبق", "One idea, explained step by step, with an example and a quiz.",
             "ایک خیال، قدم بہ قدم، مثال اور کوئز کے ساتھ۔", "graduation-cap", "simple",
             "Lesson topic and class, e.g. photosynthesis for class 7", "سبق کا موضوع اور جماعت، مثلاً ساتویں جماعت کے لیے ضیائی تالیف",
             (("{t}", "{t}", "title"), ("What we'll learn", "ہم کیا سیکھیں گے", "agenda"), ("The big idea", "بنیادی خیال", "statement"),
              ("Step by step", "قدم بہ قدم", "process"), ("An example", "ایک مثال", "bullets_image"),
              ("Key facts", "اہم حقائق", "stats"), ("Quick quiz", "مختصر کوئز", "bullets"), ("Summary", "خلاصہ", "bullets"),
              ("Questions?", "سوالات؟", "closing"))),
    Template("report", "Project report", "پروجیکٹ رپورٹ", "Goals, what was done, results and next steps.",
             "اہداف، کیا کیا گیا، نتائج اور اگلے اقدامات۔", "clipboard-list", "professional",
             "Project name and what it was for", "پروجیکٹ کا نام اور اس کا مقصد",
             (("{t}", "{t}", "title"), ("Agenda", "ایجنڈا", "agenda"), ("Our goals", "ہمارے اہداف", "icon_grid"),
              ("What we did", "ہم نے کیا کیا", "timeline"), ("Results", "نتائج", "stats"), ("Results over time", "وقت کے ساتھ نتائج", "chart"),
              ("What went well and what to fix", "کیا اچھا رہا اور کیا بہتر کرنا ہے", "comparison"),
              ("Next steps", "اگلے اقدامات", "process"), ("Thank you", "شکریہ", "closing"))),
    Template("marketing", "Marketing plan", "مارکیٹنگ پلان", "Goals, audience, channels, calendar and budget.",
             "اہداف، سامعین، ذرائع، کیلنڈر اور بجٹ۔", "megaphone", "persuasive",
             "Your brand and what you want to sell", "آپ کا برانڈ اور آپ کیا بیچنا چاہتے ہیں",
             (("{t}", "{t}", "title"), ("Our goals", "ہمارے اہداف", "stats"), ("Who we want to reach", "ہم کن تک پہنچنا چاہتے ہیں", "icon_grid"),
              ("Channels", "ذرائع", "two_column"), ("Content calendar", "مواد کا کیلنڈر", "timeline"),
              ("Budget", "بجٹ", "chart"), ("How we measure success", "کامیابی کیسے ناپیں گے", "bullets"),
              ("Thank you", "شکریہ", "closing"))),
    Template("thesis", "Thesis or research", "تحقیق یا مقالہ", "Background, question, method, findings and conclusion.",
             "پس منظر، سوال، طریقہ، نتائج اور حاصلِ بحث۔", "book-open", "academic",
             "Your research title and field", "آپ کی تحقیق کا عنوان اور شعبہ",
             (("{t}", "{t}", "title"), ("Agenda", "ایجنڈا", "agenda"), ("Background", "پس منظر", "bullets"),
              ("Research question", "تحقیقی سوال", "statement"), ("Method", "طریقۂ کار", "process"),
              ("Findings", "نتائج", "chart"), ("Discussion", "بحث", "bullets"), ("Conclusion", "حاصلِ بحث", "bullets"),
              ("Questions?", "سوالات؟", "closing"))),
)
BY_KEY = {t.key: t for t in TEMPLATES}


def structure_for(key: str, n: int, language: str, topic: str) -> list[tuple[str, str]]:
    """The template's (title, layout) list fitted to n slides: keeps the cover and the closing slide."""
    t = BY_KEY.get(key or "")
    if not t:
        return []
    rows = [((ur if language == "ur" else en).replace("{t}", topic or "{t}"), lay) for en, ur, lay in t.structure]
    if n >= len(rows):
        return rows
    n = max(3, n)
    return rows[: n - 1] + [rows[-1]]


def public_list() -> list[dict]:
    return [{"key": t.key, "name": t.name, "name_ur": t.name_ur, "blurb": t.blurb, "blurb_ur": t.blurb_ur,
             "icon": t.icon, "tone": t.tone, "slides": len(t.structure), "ask": t.ask, "ask_ur": t.ask_ur,
             "layouts": [s[2] for s in t.structure],
             "titles": ["Cover" if s[0] == "{t}" else s[0] for s in t.structure],
             "titles_ur": ["سرورق" if s[1] == "{t}" else s[1] for s in t.structure]} for t in TEMPLATES]
