"""Prompts. Kept short on purpose: every token here is paid on every deck."""
from __future__ import annotations

import json

LANG_RULE = {
    "en": "Write everything in clear English.",
    "ur": ("Write every title, bullet, item and speaker note in Urdu, in Urdu script (Nastaliq style, "
           "right to left). Keep brand names, code and numbers as they are. Use Western digits (0-9)."),
    "roman_ur": ("Write everything in Roman Urdu (Urdu in Latin letters, the way people text in Pakistan, "
                 "for example 'Is ka faida yeh hai'). Keep English technical terms in English."),
}

TONE_RULE = {
    "professional": "Tone: professional and confident.",
    "friendly": "Tone: warm, friendly and simple.",
    "academic": "Tone: academic and precise; define key terms.",
    "persuasive": "Tone: persuasive; lead with benefits and a clear ask.",
    "simple": "Tone: very simple words, short sentences, for beginners or students.",
}

# Urdu script runs about a third longer than English on a slide, so it gets fewer words.
URDU_DETAIL_RULE = {
    "brief": "Bullets: 2-3 per slide, at most 7 words each. Card and step text: at most 8 words.",
    "normal": "Bullets: 3-4 per slide, at most 9 words each. Card and step text: at most 10 words. "
              "At most 4 cards or steps on a slide.",
    "detailed": "Bullets: 4-5 per slide, at most 12 words each. Card and step text: at most 12 words.",
}

NO_SOURCE_RULE = ("There is no source document. Do not invent real statistics, survey results, studies, sources "
                  "or names of real people. If a slide's layout needs numbers (stats, chart, pricing, table), give "
                  "clearly marked example values (start each label with 'e.g.' or its equivalent in the deck's "
                  "language) and leave chart.source empty. On a team slide use roles only, with the name "
                  "written as [Name].")

TITLE_RULE = ("Slide titles: at most 10 words (Urdu at most 9), also in Roman Urdu. The first slide's title is the "
              "deck title. A subtitle is one short line of at most 14 words.")

DETAIL_RULE = {
    "brief": "Bullets: 2-3 per slide, at most 8 words each.",
    "normal": "Bullets: 3-5 per slide, at most 12 words each.",
    "detailed": "Bullets: 4-6 per slide, at most 16 words each.",
}

LAYOUT_GUIDE = """Layouts you may use (pick what fits the content, vary them, never 3 identical in a row):
title (first slide only), agenda, section, bullets, bullets_image, image_full, two_column, comparison,
icon_grid (3-6 short items), stats (2-4 big numbers), process (3-6 steps), timeline (3-6 dated events),
quote, statement (one big key message), team (people), pricing (2-4 price tiers), table, chart,
closing (last slide only)."""

SYSTEM = """You are a senior presentation designer and writer. You build decks that people can present
without editing: one idea per slide, slide titles that state the point (not just a label), short parallel
bullets, no filler, no repeated slides. Never invent statistics, quotes, dates or names. Use a number,
quote or chart only if it is in the provided source text or is a widely known, stable fact; otherwise
choose another layout. Reply with JSON only."""


def outline_prompt(topic: str, source: str, n: int, language: str, tone: str, audience: str,
                   detail: str, structure: list[tuple[str, str]] | None = None) -> str:
    parts = [
        f"Make an outline for a {n}-slide presentation.",
        f"Topic: {topic or '(use the source text)'}",
    ]
    if audience:
        parts.append(f"Audience: {audience}")
    parts += [LANG_RULE[language], TONE_RULE.get(tone, TONE_RULE["professional"]), LAYOUT_GUIDE]
    if source:
        parts.append("Base the deck on this source text. Cover its main points in its order of importance.\n"
                     f"<source>\n{source}\n</source>")
    if structure:
        lines = "\n".join(f"{i + 1}. {t} ({lay})" for i, (t, lay) in enumerate(structure))
        parts.append("Follow this proven structure slide by slide. Keep each layout; adapt each title to the "
                     f"topic and fill it with real content for it:\n{lines}")
        if not source:
            parts.append("Where a layout needs facts you don't have (numbers, people), plan example content "
                         "and say so in its points.")
    parts.append(f"""Exactly {n} slides. Slide 1 layout is "title"; the last is "closing".
JSON shape: {{"title": str, "subtitle": str, "slides": [{{"title": str, "layout": str, "points": [str]}}]}}
"points" are 1-5 short notes on what the slide will say.""")
    return "\n".join(parts)


SLIDE_SHAPE = """Each slide object has "layout", "title" and only the fields its layout needs:
- title: subtitle
- agenda, bullets, bullets_image: bullets [str]; bullets_image and image_full also image_query
- section: subtitle
- image_full: subtitle (one-line caption), image_query
- two_column: items [2 x {title, text}] where text may hold 2-4 lines separated by \\n
- comparison: left {title}, right {title}, left_bullets [str], right_bullets [str]
- icon_grid: items [3-6 x {title, text, icon}]   (icon = one English keyword like "shield", "money", "users")
- stats: items [2-4 x {value, title, text}]       (value like "42%", "3x", "Rs 2,500")
- process: items [3-6 x {title, text}]
- timeline: items [3-6 x {value, title, text}]    (value = date or year)
- quote: quote, quote_author
- statement: title is the one key message (max 14 words), subtitle one supporting line
- team: items [2-6 x {title: name, text: role in a few words}]   (only real people named in the source)
- pricing: items [2-4 x {title: tier name, value: price like "Rs 2,000/mo", text: 3-5 features separated by \n}]
- table: table [[header cells], [row cells], ...] at most 6 rows x 4 columns
- chart: chart {type: column|bar|line|pie|doughnut, categories [str], series [{name, values [number]}], unit, source}
- closing: subtitle (call to action or contact line)
Every slide also has "notes": what the speaker says, 40-90 words, natural spoken language, and "icon": one
English keyword for a simple icon that fits the slide (for example "water", "growth", "shield").
image_query is 2-5 English words describing a real photo (always English, even for Urdu decks)."""


def slides_prompt(outline: dict, indices: list[int], language: str, tone: str, detail: str,
                  source: str, audience: str) -> str:
    want = [dict(n=i + 1, **outline["slides"][i]) for i in indices]
    parts = [
        f'Deck title: {outline.get("title", "")}',
        "Full outline (for context): " + json.dumps(
            [s["title"] for s in outline["slides"]], ensure_ascii=False),
        "Write these slides in full: " + json.dumps(want, ensure_ascii=False),
        LANG_RULE[language], TONE_RULE.get(tone, TONE_RULE["professional"]),
        (URDU_DETAIL_RULE if language == "ur" else DETAIL_RULE)[detail], TITLE_RULE,
        SLIDE_SHAPE,
    ]
    if audience:
        parts.append(f"Audience: {audience}")
    if source:
        parts.append(f"<source>\n{source}\n</source>")
    else:
        parts.append(NO_SOURCE_RULE)
    parts.append('JSON shape: {"slides": [ ...one object per requested slide, same order... ]}')
    return "\n".join(parts)


def rewrite_prompt(slide: dict, instruction: str, language: str) -> str:
    return "\n".join([
        "Rewrite this one slide following the instruction. Keep the same JSON fields and layout unless "
        "the instruction asks for another layout.",
        f"Instruction: {instruction}",
        LANG_RULE[language],
        SLIDE_SHAPE,
        "Slide: " + json.dumps(slide, ensure_ascii=False),
        'JSON shape: {"slide": {...}}',
    ])


def translate_prompt(slides: list[dict], language: str) -> str:
    return "\n".join([
        "Translate these slides. Keep every JSON field, layout, number, date, name and brand as they are; "
        "translate only the words people read (titles, bullets, item text, quotes, notes). Keep it natural, "
        "not word for word.",
        LANG_RULE[language],
        "Slides: " + json.dumps(slides, ensure_ascii=False),
        'JSON shape: {"slides": [ ...same number of slides, same order... ]}',
    ])


def insert_prompt(deck_title: str, titles: list[str], after: int, request: str, language: str, tone: str) -> str:
    return "\n".join([
        f'Deck title: {deck_title}',
        "Current slide titles: " + json.dumps(titles, ensure_ascii=False),
        f"Write ONE new slide to go after slide {after + 1}. What it should cover: {request}",
        LANG_RULE[language], TONE_RULE.get(tone, TONE_RULE["professional"]), LAYOUT_GUIDE, SLIDE_SHAPE,
        'JSON shape: {"slide": {...}}',
    ])
