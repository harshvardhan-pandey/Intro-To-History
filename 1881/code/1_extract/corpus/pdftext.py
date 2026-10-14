"""
Fast text extraction from the PDFs' *existing* OCR layer, page classification,
cleaning, and paragraph splitting.

Why this is fast
----------------
The South Asia Archive scans already carry an OCR text layer. ``pdftotext``
(poppler) dumps an entire 400-page volume in about a second, so prose pages
never need to be re-OCR'd. Only pages whose text layer is unusable — mainly the
sideways-printed statistical tables — are sent to Tesseract (see ``ocr.py``).
"""

from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass

from .preprocessing import fix_text

# --------------------------------------------------------------------------
# Raw extraction
# --------------------------------------------------------------------------


def page_count(pdf: str) -> int:
    out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, check=True).stdout
    m = re.search(r"^Pages:\s+(\d+)", out, re.M)
    return int(m.group(1)) if m else 0


def extract_pages(pdf: str) -> list[str]:
    """Return the text layer of every page (index 0 = page 1).

    One ``pdftotext`` call for the whole file; pages are separated by form
    feeds (``\\f``) in its output.
    """
    out = subprocess.run(
        ["pdftotext", "-enc", "UTF-8", pdf, "-"],
        capture_output=True, text=True, check=True,
    ).stdout
    pages = out.split("\f")
    n = page_count(pdf)
    pages = pages[:n] + [""] * max(0, n - len(pages))
    return pages


# --------------------------------------------------------------------------
# Cleaning
# --------------------------------------------------------------------------

# Archive watermark / cover-sheet boilerplate that appears on page 1 and is
# sometimes stamped into page images (and hence OCR) elsewhere.
_BOILERPLATE = re.compile(
    r"(This document was downloaded by.*|.*southasiaarchive\.com.*|"
    r"^On: \d\d \w+ \d{4} at .*|^Publisher: Taylor.*|^Informa Ltd.*|"
    r"^Registered (Number|Office).*|^Full terms and conditions.*|"
    r"Downloaded by .*Hyderabad.*)$",
    re.M | re.I,
)
COVER_SHEET = re.compile(r"This document was downloaded by:", re.I)
_DISCLAIMER = re.compile(r"Taylor & Francis make every effort.*?use of the Content\.", re.S)


def is_cover_sheet(text: str) -> bool:
    """Page 1 of each archive PDF is a licence sheet, not part of the source."""
    return bool(COVER_SHEET.search(text)) and "make every effort" in text


def clean(text: str) -> str:
    text = _DISCLAIMER.sub("", text)
    text = _BOILERPLATE.sub("", text)
    text = text.replace("­", "")                     # soft hyphens
    text = re.sub(r"(\w)-\n\s*(\w)", r"\1\2", text)       # de-hyphenate line breaks
    text = fix_text(text)                                 # OCR fix-ups (preprocessing.py)
    return text.strip()


# --------------------------------------------------------------------------
# Page classification: is the existing text layer usable prose?
# --------------------------------------------------------------------------

_WORD = re.compile(r"^(?:[A-Za-z][a-z]{1,}|[A-Z]{2,})[,.;:'\")]*$")


@dataclass
class PageQuality:
    tokens: int
    clean_word_ratio: float   # share of tokens that look like real words
    digit_ratio: float        # share of characters that are digits

    @property
    def needs_ocr(self) -> bool:
        """Heuristic: send to Tesseract when the layer is mostly junk or numbers.

        * near-empty pages (scans with no text layer)
        * numeric pages (tables) — they are often printed sideways, and the
          archive OCR mangles rotated text
        * pages where fewer than ~55% of tokens look like words
        """
        if self.tokens < 40:
            return True
        if self.digit_ratio > 0.20:
            return True
        return self.clean_word_ratio < 0.55


def quality(text: str) -> PageQuality:
    toks = text.split()
    if not toks:
        return PageQuality(0, 0.0, 0.0)
    words = sum(1 for t in toks if _WORD.match(t))
    chars = sum(len(t) for t in toks)
    digits = sum(c.isdigit() for c in text)
    return PageQuality(len(toks), words / len(toks), digits / max(chars, 1))


# --------------------------------------------------------------------------
# Paragraphs
# --------------------------------------------------------------------------

# Ibbetson's report numbers its paragraphs ("929. The Native States ...") and
# groups them into chapters / parts. We carry these labels onto every paragraph
# so a hit can be cited as "Results, ch. VI, para 412, p. 213".
_SECTION_NO = re.compile(r"^\s*(\d{1,4})\s*[.,]\s+[A-Z]")
_CHAPTER = re.compile(r"^\s*(CHAPTER|PART|ABSTRACT|APPENDIX|SECTION)\s+[A-Z0-9IVXL]+\b.*$", re.M)


@dataclass
class Paragraph:
    page: int
    text: str
    section_no: int | None
    chapter: str | None


def split_paragraphs(page_text: str, page_no: int, chapter: str | None,
                     min_chars: int = 1) -> tuple[list[Paragraph], str | None]:
    """Split one cleaned page into paragraphs.

    Every non-empty block is kept (min_chars=1), including short headings and
    fragments: better noisy than missing.

    Returns the paragraphs and the chapter heading in force at the end of the
    page (so the caller can carry it to the next page).
    """
    paras: list[Paragraph] = []
    buf: list[str] = []

    def flush():
        if buf:
            txt = " ".join(" ".join(buf).split())
            if len(txt) >= min_chars:
                m = _SECTION_NO.match(txt)
                paras.append(Paragraph(page_no, txt, int(m.group(1)) if m else None, chapter))
            buf.clear()

    for line in page_text.splitlines():
        cm = _CHAPTER.match(line)
        if cm:
            flush()
            chapter = " ".join(line.split())[:120]
            continue
        if not line.strip():
            flush()
            continue
        # A new numbered paragraph also starts a new block even without a blank line.
        if _SECTION_NO.match(line) and buf:
            flush()
        buf.append(line.strip())
    flush()
    return paras, chapter


# --------------------------------------------------------------------------
# Mixed pages: prose with an embedded table, and prose on table pages
# --------------------------------------------------------------------------

_NUMERIC_LINE = re.compile(r"^[\d,.\s\-–—:;()]+$")


def has_table_block(text: str, min_lines: int = 12) -> bool:
    """True if a mostly-prose page also carries a block of figures.

    ``pdftotext`` emits table figures as short, purely numeric lines; a dozen
    or more of those means there is a table worth OCR-ing into cells.
    """
    n = sum(1 for ln in text.splitlines() if ln.strip() and any(c.isdigit() for c in ln)
            and _NUMERIC_LINE.match(ln.strip()))
    return n >= min_lines


def prose_lines(text: str) -> str:
    """Keep only the word-like lines of a table page (captions, headings,
    footnotes, explanatory notes), so they are stored as paragraphs too."""
    keep = []
    for ln in text.splitlines():
        t = ln.strip()
        if not t:
            keep.append("")
            continue
        toks = t.split()
        words = sum(1 for w in toks if _WORD.match(w))
        digits = sum(c.isdigit() for c in t) / len(t)
        keep.append(t if len(toks) >= 4 and words / len(toks) >= 0.6 and digits < 0.2 else "")
    return "\n".join(keep)
