"""Read uploaded documents and shrink long ones so AI calls stay cheap."""
from __future__ import annotations

import io
import math
import re
from collections import Counter
from dataclasses import dataclass

SUPPORTED = {".pdf", ".txt", ".md", ".docx", ".pptx"}


class SourceError(ValueError):
    pass


@dataclass
class SourceDoc:
    text: str
    pages: int
    kind: str
    headings: list[str]


def extract(filename: str, data: bytes, max_pages: int) -> SourceDoc:
    ext = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in SUPPORTED:
        raise SourceError(f"Unsupported file type {ext or '(none)'}. Use PDF, Word, PowerPoint, TXT or MD.")
    if ext == ".pdf":
        return _pdf(data, max_pages)
    if ext == ".docx":
        return _docx(data)
    if ext == ".pptx":
        return _pptx(data, max_pages)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    heads = [l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")]
    return SourceDoc(_clean(text), 1, ext[1:], heads)


def _pdf(data: bytes, max_pages: int) -> SourceDoc:
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                raise SourceError("This PDF is password protected.")
        pages = reader.pages
    except SourceError:
        raise
    except Exception as e:
        raise SourceError(f"Could not read this PDF ({e.__class__.__name__}).")
    n = len(pages)
    if n > max_pages:
        raise SourceError(f"This PDF has {n} pages; your plan allows {max_pages}.")
    texts = []
    for p in pages:
        try:
            texts.append(p.extract_text() or "")
        except Exception:
            texts.append("")
    text = _clean("\n\n".join(texts))
    if len(text) < 40:
        raise SourceError("No text found in this PDF. It may be a scan; scanned PDFs are not supported yet.")
    return SourceDoc(text, n, "pdf", [])


def _docx(data: bytes) -> SourceDoc:
    import docx
    d = docx.Document(io.BytesIO(data))
    lines, heads = [], []
    for p in d.paragraphs:
        t = p.text.strip()
        if not t:
            continue
        if p.style is not None and p.style.name.lower().startswith(("heading", "title")):
            heads.append(t)
            lines.append("\n# " + t)
        else:
            lines.append(t)
    for table in d.tables:
        for row in table.rows:
            lines.append(" | ".join(c.text.strip() for c in row.cells))
    return SourceDoc(_clean("\n".join(lines)), max(1, len(lines) // 40), "docx", heads)


def _pptx(data: bytes, max_pages: int) -> SourceDoc:
    from pptx import Presentation
    prs = Presentation(io.BytesIO(data))
    if len(prs.slides) > max_pages:
        raise SourceError(f"This deck has {len(prs.slides)} slides; your plan allows {max_pages}.")
    lines, heads = [], []
    for s in prs.slides:
        for sh in s.shapes:
            if sh.has_text_frame and sh.text_frame.text.strip():
                if sh == getattr(s.shapes, "title", None):
                    heads.append(sh.text_frame.text.strip())
                lines.append(sh.text_frame.text.strip())
        if s.has_notes_slide and s.notes_slide.notes_text_frame is not None:
            lines.append(s.notes_slide.notes_text_frame.text)
    return SourceDoc(_clean("\n".join(lines)), len(prs.slides), "pptx", heads)


def _clean(text: str) -> str:
    text = text.replace("\x00", " ").replace("\r", "\n")
    text = re.sub(r"-\n(\w)", r"\1", text)          # re-join hyphenated words
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


_SENT_SPLIT = re.compile(r"(?<=[.!?۔؟])\s+|\n+")
_WORD = re.compile(r"[\w\u0600-\u06FF]+", re.UNICODE)
STOP = set("""a an the and or but if of to in on at by for with from as is are was were be been being this that
these those it its into than then so such not no can will would should could may might has have had do does did
we you they he she i our your their his her them us me my about over under also more most very just which who what
when where how all any each other some""".split())


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT_SPLIT.split(text) if len(s.strip()) > 2]


def condense(text: str, max_chars: int = 12000) -> str:
    """Keep the most informative sentences, in their original order, under max_chars.

    Scores by word frequency (TF with a log damp), with a boost for numbers and headings, so facts survive.
    Cheap and runs on CPU in milliseconds; real AI calls then see ~3k tokens instead of 30k+.
    """
    if len(text) <= max_chars:
        return text
    sents = sentences(text)
    words = [w.lower() for w in _WORD.findall(text) if w.lower() not in STOP and len(w) > 2]
    freq = Counter(words)
    seen_text: set[str] = set()
    cands = []
    for i, s in enumerate(sents):
        key = s.lower()
        if key in seen_text:          # repeated headers/footers and copy-paste add nothing
            continue
        seen_text.add(key)
        toks = {w.lower() for w in _WORD.findall(s) if w.lower() not in STOP and len(w) > 2}
        if not toks:
            continue
        score = sum(math.log(1 + freq[t]) for t in toks) / (len(toks) ** 0.6)
        if re.search(r"\d", s):
            score *= 1.4              # facts with numbers are what slides need most
        if len(s) < 90 and s[:1].isupper() and not s.endswith("."):
            score *= 1.2              # likely a heading
        if i < len(sents) * 0.1:
            score *= 1.15             # introductions carry the thesis
        cands.append([score, i, s, toks])
    keep, total, covered = set(), 0, set()
    while cands:
        # greedy pick with a penalty for words we already have (keeps variety)
        for c in cands:
            overlap = len(c[3] & covered) / len(c[3])
            c.append(c[0] * (1 - 0.75 * overlap))
        cands.sort(key=lambda c: c[-1], reverse=True)
        best = cands.pop(0)
        for c in cands:
            c.pop()
        if total + len(best[2]) + 1 > max_chars:
            if total > max_chars * 0.9:
                break
            continue
        keep.add(best[1])
        total += len(best[2]) + 1
        covered |= best[3]
    return "\n".join(s for i, s in enumerate(sents) if i in keep)


def keywords(text: str, n: int = 8) -> list[str]:
    words = [w.lower() for w in _WORD.findall(text) if w.lower() not in STOP and len(w) > 3 and not w.isdigit()]
    return [w for w, _ in Counter(words).most_common(n)]
