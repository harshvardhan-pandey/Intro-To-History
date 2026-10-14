"""
Small, conservative OCR fix-ups applied before anything is indexed.

Two entry points
----------------
``fix_text(text)``     cleans OCR'd *text* (used for every page, both the
                       embedded PDF layer and fresh Tesseract output).
``prepare_image(im)``  light *image* cleanup before Tesseract (used in ocr.py).

Nothing is ever lost: the untouched text of every page is stored next to the
cleaned text (``pages.raw_text``) and page search matches both, so a wrong
fix here can never hide a passage.

Design rule: only fix things that are unambiguous. Every change here is
applied to the whole corpus, so a "clever" fix that is wrong 5% of the time
does more harm than good. Historical spellings (Panjab, Kanet, &c.) are left
alone on purpose — they are part of the source. The original page is always
one click away via ``search.py --open``.

What it fixes
-------------
* typographic ligatures (ﬁ, ﬂ, ...) and curly quotes -> plain ASCII
* letter-spaced words from scanned display type: "T h e" -> "The",
  "C e n s u s" -> "Census"
* a short list of very common, unambiguous OCR misreadings of English words
  ("tbe" -> "the", "aud" -> "and", "wbich" -> "which", ...)
* "I'anjab" / "Paujab" style misreadings of Panjab
* the digit "1" or "l" misread inside ordinary words ("vil1age" -> "village")
  — only when the result is a word in the corpus vocabulary list below
* stray scan-noise symbols (•, ■, ^, ~, ¦) and runs of punctuation
* repeated spaces; spaces before punctuation
"""

from __future__ import annotations

import re
import unicodedata

from PIL import Image, ImageFilter, ImageOps

# ---------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------

_LIGATURES = {
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
    "‘": "'", "’": "'", "“": '"', "”": '"', "„": '"',
    "—": " - ", "–": "-", "…": "...", " ": " ",
}

# word -> correction; matched as whole words, case preserved for first letter.
_COMMON_FIXES = {
    "tbe": "the", "tlie": "the", "thc": "the", "aud": "and", "wbich": "which", "whicli": "which", "wliich": "which",
    "tbat": "that", "tliat": "that", "witb": "with", "witli": "with",
    "bave": "have", "liave": "have", "tbey": "they", "tliey": "they",
    "tbeir": "their", "tlieir": "their", "wbo": "who", "wlio": "who",
    "tbis": "this", "tliis": "this", "Tbe": "The", "Tlie": "The",
}
# Only misreadings that can never be real words are listed. Short ones that
# could be genuine (e.g. "bis", "iu", "bo") are deliberately NOT corrected.

_PANJAB = re.compile(r"\b(?:I'anjab|l'anjab|Paujab|Panjnb|Pnnjab|Punjnb|Panjah)\b")
_SPACED = re.compile(r"\b(?:[A-Za-z] ){2,}[A-Za-z]\b")   # "T h e", "C e n s u s"
_NOISE = re.compile(r"[•■□▪◆¦^~«»™®©†‡§¤]+")
_PUNCT_RUN = re.compile(r"([.,;:'\"\-_*])\1{3,}")
_COMMON_RX = re.compile(r"\b(" + "|".join(map(re.escape, _COMMON_FIXES)) + r")\b")

# Small vocabulary used to validate 1/l -> l/i repairs inside words.
_VOCAB = set("""
village villages vaccination hill hills hospital hospitals illness ill mill
mills fill well wells small smallpox people population cultivator cultivators
blacksmith blind lunatic lunatics leprosy leper lepers infirmities infirm
labour labourer labourers fall rainfall soil oil oilmen family families milk
millet children child female females male males climate altitude kulu kangra
simla lahul spiti tahsil tahsils district districts dispensary dispensaries
medical medicine physical liable likely little all also will still until
""".split())
_DIGIT_IN_WORD = re.compile(r"\b[A-Za-z]*[1l|][A-Za-z]*\b")


def _fix_spaced(m: re.Match) -> str:
    joined = m.group(0).replace(" ", "")
    # Only join when the result is plausibly one word (not "a I b" initials).
    return joined if len(joined) >= 3 and joined[1:].islower() or joined.isupper() else m.group(0)


def _fix_digit_in_word(m: re.Match) -> str:
    w = m.group(0)
    if "1" not in w and "|" not in w:
        return w
    for cand in (w.replace("1", "l").replace("|", "l"), w.replace("1", "i").replace("|", "i")):
        if cand.lower() in _VOCAB:
            return cand
    return w


def fix_text(text: str) -> str:
    """Apply all conservative OCR text fixes. Safe to call more than once."""
    if not text:
        return text
    text = unicodedata.normalize("NFC", text)
    for k, v in _LIGATURES.items():
        text = text.replace(k, v)
    text = _NOISE.sub(" ", text)
    text = _PUNCT_RUN.sub(r"\1\1\1", text)
    text = _SPACED.sub(_fix_spaced, text)
    text = _PANJAB.sub("Panjab", text)
    text = _COMMON_RX.sub(lambda m: _COMMON_FIXES[m.group(1)], text)
    text = _DIGIT_IN_WORD.sub(_fix_digit_in_word, text)
    text = re.sub(r"[ \t]+([,;:.!?])", r"\1", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text


# ---------------------------------------------------------------------------
# Images
# ---------------------------------------------------------------------------

def prepare_image(im: Image.Image) -> Image.Image:
    """Light cleanup of a page image before Tesseract.

    grayscale -> stretch contrast -> remove salt-and-pepper speckle with a
    3x3 median filter. The archive scans are already clean 1-bit 300-dpi
    images, so this mostly helps faint or speckled pages and is near-neutral
    on good ones. Binarisation is left to Tesseract, which does it well.
    """
    im = ImageOps.grayscale(im)
    im = ImageOps.autocontrast(im, cutoff=1)
    return im.filter(ImageFilter.MedianFilter(3))
