"""
Grid-based table extraction ("v2" tables), CPU only, no GPU or ML models.

Why
---
The first-pass table OCR (tables.py) runs Tesseract over the whole page and
guesses columns from word positions. On these dense 1881 tables that mixes
columns and rows together. This module uses the *printed ruling lines*:

1. Binarise the upright page image; find long vertical rules (morphological
   opening with a tall thin kernel). Horizontal rules are found the same way.
   These rules are the column boundaries. Many of these tables only rule off
   *groups* of columns, so a ruled strip that holds two or more figures per
   line is split further at its blank vertical gutters (x positions with no
   ink in almost every printed line). Pages with no rules use gutters only.
2. Erase all ruling lines, so they are not read as "1", "|" or "l".
3. OCR each column strip separately. If a strip is mostly figures, it is
   re-OCR'd with Tesseract restricted to ``0123456789,.-``, which removes most
   letter/digit confusions (O/0, S/5, l/1).
4. Rows come from the image itself: a horizontal ink profile gives one band
   per printed line; bands that are clearly two lines tall are split.
5. Every word is placed in the (row band, column) cell it falls in.

Cleaning is non-destructive: each cell keeps its ``raw`` OCR text; ``clean``
strips stray symbols; ``value`` is the parsed number; ``suggested`` is a
*possible* repair for a known OCR pattern: a missing comma, where either
the comma was dropped or read as a digit ("4315435" -> "4,315,435 or
431,435"). It is only offered, never applied. ``flag`` says
which case applies.

Pages where no column structure is found return None, and the first-pass
result is kept for them.

Speed: ~10-15 s per page per CPU core (one Tesseract call per column).
"""

from __future__ import annotations

import csv
import io
import os
import re
import subprocess
import tempfile

import cv2
import numpy as np

_ENV = {**os.environ, "OMP_THREAD_LIMIT": "1"}
_NUMERIC_TOKEN = re.compile(r"^[\d,.\-]+$")
DIGITS = "0123456789,.-"


# ---------------------------------------------------------------------------
# OCR helpers
# ---------------------------------------------------------------------------

def _ocr_words(img: np.ndarray, whitelist: str | None = None) -> list[dict]:
    """OCR an image strip; return words with centre-y, left, text, conf."""
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as t:
        cv2.imwrite(t.name, img)
    cmd = ["tesseract", t.name, "-", "--psm", "6", "-c", "preserve_interword_spaces=1"]
    if whitelist:
        cmd += ["-c", f"tessedit_char_whitelist={whitelist}"]
    try:
        out = subprocess.run(cmd + ["tsv"], capture_output=True, text=True, env=_ENV, timeout=300).stdout
    finally:
        os.unlink(t.name)
    words = []
    for r in csv.DictReader(io.StringIO(out), delimiter="\t", quoting=csv.QUOTE_NONE):
        txt = (r.get("text") or "").strip()
        if r.get("level") == "5" and txt:
            words.append({"y": int(r["top"]) + int(r["height"]) / 2, "x": int(r["left"]),
                          "h": int(r["height"]), "text": txt, "conf": float(r["conf"])})
    return words


def _runs(mask: np.ndarray, gap: int) -> list[list[int]]:
    """Group indices where mask is True into runs (allowing small gaps)."""
    groups: list[list[int]] = []
    for i in np.where(mask)[0]:
        if groups and i - groups[-1][-1] <= gap:
            groups[-1].append(int(i))
        else:
            groups.append([int(i)])
    return groups


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def _line_height(clean: np.ndarray) -> float:
    """Typical character height, from connected components of the ink."""
    n, _, stats, _ = cv2.connectedComponentsWithStats(clean, connectivity=8)
    hs = stats[1:, cv2.CC_STAT_HEIGHT]
    hs = hs[(hs >= 8) & (hs <= 80)]
    return float(np.median(hs)) if len(hs) else 25.0


def _row_bands(clean: np.ndarray, lh: float) -> list[tuple[float, float]]:
    """One band per printed line, from the horizontal ink profile."""
    den = cv2.morphologyEx(clean, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))  # drop specks
    proj = (den > 0).sum(1).astype(float)
    proj = np.convolve(proj, np.ones(3) / 3, mode="same")
    ink = proj > 0.15 * np.percentile(proj, 90)
    bands = [(g[0], g[-1] + 1) for g in _runs(ink, gap=int(lh * 0.15)) if g[-1] - g[0] >= lh * 0.35]
    if not bands:
        return []
    # Line pitch (baseline-to-baseline) ~ 1.5 character heights. Only bands
    # clearly taller than two characters are treated as touching lines and
    # split; splitting too eagerly separates a name from its figures.
    pitch = 1.5 * lh
    out = []
    for a, b in bands:
        k = int(round((b - a) / pitch)) if (b - a) > 2.0 * lh else 1
        k = max(k, 1)
        out += [(a + (b - a) * i / k, a + (b - a) * (i + 1) / k) for i in range(k)]
    return out


def _gutters(clean: np.ndarray, bands, lh: float, max_frac: float = 0.06) -> list[int]:
    """x positions of blank vertical gutters running down (almost) every row.

    For each printed line we note which x positions carry ink; a gutter is a
    stretch at least ~0.7 character-heights wide that is blank in all but a
    few lines (a few headings may span it).
    """
    if not bands:
        return []
    den = cv2.morphologyEx(clean, cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
    presence = np.zeros(clean.shape[1])
    for a, b in bands:
        presence += den[int(a):int(b)].any(axis=0)
    frac = presence / len(bands)
    runs = _runs(frac < max_frac, gap=2)
    w = clean.shape[1]
    return [int(np.mean(g)) for g in runs
            if len(g) >= 0.7 * lh and g[0] > 5 and g[-1] < w - 5]


def extract_grid(gray: np.ndarray, min_seps: int = 3) -> dict | None:
    """Extract a table grid from an *upright* grayscale page image.

    Column boundaries = printed vertical rules; a ruled strip that holds
    several figures per line is split further at its blank gutters; pages with
    no rules use gutters throughout.
    Returns {'columns': [{'x0','x1','kind'}], 'rows': [[cell text, ...], ...],
             'conf': [[mean conf, ...], ...], 'n_rules': int, 'n_gutters': int}
    or None if no column structure is found.
    """
    h, w = gray.shape
    bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU)[1]
    vert = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, h // 25)))
    hor = cv2.morphologyEx(bw, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (w // 25, 1)))
    rules = [int(np.mean(g)) for g in _runs(vert.sum(0) / 255 > h * 0.25, gap=8)]

    # Erase ruling lines; keep only the printed characters.
    clean = cv2.bitwise_and(bw, cv2.bitwise_not(cv2.bitwise_or(vert, hor)))
    page = 255 - clean
    lh = _line_height(clean)
    # Rows are measured from the first rule rightwards, so margin labels
    # (often printed sideways) don't disturb the line bands.
    x0 = rules[0] if len(rules) >= min_seps else 0
    rows_y = _row_bands(clean[:, x0:], lh)
    gutters = _gutters(clean, rows_y, lh)

    if not rows_y:
        return None
    # Column boundaries: printed rules first. Pages with (almost) no rules
    # fall back to blank gutters across the whole page.
    seps = rules if len(rules) >= min_seps else gutters
    if len(seps) < min_seps:
        return None

    def ocr_strip(a: int, b: int) -> tuple[str, list[dict]]:
        strip = page[:, a:b]
        words = _ocr_words(strip)
        n_num = sum(bool(_NUMERIC_TOKEN.match(x["text"])) for x in words)
        if words and n_num / len(words) > 0.6:
            return "number", _ocr_words(strip, DIGITS)
        return "text", words

    def multi_number_share(words: list[dict]) -> float:
        """Share of printed lines in which this strip holds 2+ separate figures."""
        per_line: dict[int, int] = {}
        for wd in words:
            if _NUMERIC_TOKEN.match(wd["text"]) and any(ch.isdigit() for ch in wd["text"]):
                ri = int(np.argmin([abs((ya + yb) / 2 - wd["y"]) for ya, yb in rows_y]))
                per_line[ri] = per_line.get(ri, 0) + 1
        return sum(v >= 2 for v in per_line.values()) / len(per_line) if per_line else 0.0

    # --- columns: OCR each strip; split a ruled strip at its gutters only if
    # it clearly holds several columns of figures --------------------------
    bounds = [0] + seps + [w]
    columns = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        a, b = a + 3, b - 3
        if b - a < 20 or not clean[:, a:b].any():
            continue
        kind, words = ocr_strip(a, b)
        inner = [g for g in gutters if a + lh < g < b - lh]
        if inner and seps is rules and multi_number_share(words) >= 0.3:
            subs = [a] + inner + [b]
            for sa, sb in zip(subs[:-1], subs[1:]):
                sa, sb = sa + 2, sb - 2
                if sb - sa < 15 or not clean[:, sa:sb].any():
                    continue
                k2, w2 = ocr_strip(sa, sb)
                if w2:
                    columns.append({"x0": sa, "x1": sb, "kind": k2, "words": w2})
            continue
        if words:
            columns.append({"x0": a, "x1": b, "kind": kind, "words": words})
    if not columns:
        return None

    centers = np.array([(a + b) / 2 for a, b in rows_y])
    grid = [[""] * len(columns) for _ in centers]
    confs = [[[] for _ in columns] for _ in centers]
    for ci, col in enumerate(columns):
        for wd in sorted(col["words"], key=lambda x: x["x"]):
            ri = int(np.argmin(np.abs(centers - wd["y"])))
            grid[ri][ci] = (grid[ri][ci] + " " + wd["text"]).strip()
            confs[ri][ci].append(wd["conf"])
    # Drop rows that are completely empty (blank bands): nothing is lost.
    keep = [i for i, r in enumerate(grid) if any(r)]
    return {
        "columns": [{"x0": c["x0"], "x1": c["x1"], "kind": c["kind"]} for c in columns],
        "rows": [grid[i] for i in keep],
        "conf": [[round(float(np.mean(c)), 1) if c else None for c in confs[i]] for i in keep],
        "n_rules": len(rules),
        "n_gutters": len(gutters),
    }


# ---------------------------------------------------------------------------
# Light, non-destructive cell cleaning
# ---------------------------------------------------------------------------

_EDGE_JUNK = re.compile(r"^[^\w*]+|[^\w*.]+$")
_TEXT_JUNK = re.compile(r"[^A-Za-zÀ-ɏ0-9 .,'&*()\-/]")


def clean_cell(raw: str, kind: str, column_uses_commas: bool = True) -> dict:
    """Return {'clean', 'value', 'suggested', 'flag'} for one cell.

    flag: 'ok' | 'empty' | 'text' | 'repaired_format' | 'suspect'
      ok               parsed as a number as printed
      repaired_format  only stray symbols / a misplaced '.' for ',' were fixed
      suspect          digits may be wrong (e.g. comma read as a digit);
                       see 'suggested', check the page image
    """
    s = (raw or "").strip()
    if not s:
        return {"clean": "", "value": None, "suggested": "", "flag": "empty"}
    if kind != "number":
        t = _TEXT_JUNK.sub("", s)
        t = re.sub(r"(\s*\.){2,}", " ", t)               # dot leaders ". . ."
        t = re.sub(r"\s{2,}", " ", t).strip(" .,:;-")
        return {"clean": t, "value": None, "suggested": "", "flag": "text"}

    out = []
    for tok in s.split():
        t = _EDGE_JUNK.sub("", tok).strip(",.-")
        if t:
            out.append(t)
    if not out:
        return {"clean": "", "value": None, "suggested": "", "flag": "empty"}
    t = " ".join(out)
    if " " in t:   # two figures in one cell (merged lines): keep, don't guess
        return {"clean": t, "value": None, "suggested": "", "flag": "suspect"}

    changed = t != s
    # "49.296" in a comma column: the '.' is almost certainly a misread ','.
    if column_uses_commas and re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
        t, changed = t.replace(".", ","), True
    if re.fullmatch(r"\d{1,3}(,\d{3})*|\d+", t):
        digits = t.replace(",", "")
        if column_uses_commas and "," not in t and len(digits) >= 5:
            # Either the comma was dropped ("54546" = 54,546) or read as a
            # digit ("4315435" = 431,435). Offer both readings; never pick one.
            dropped = f"{int(digits):,}"
            misread = digits[:-4] + "," + digits[-3:]
            sug = f"{dropped} or {misread}"
            return {"clean": t, "value": float(digits), "suggested": sug, "flag": "suspect"}
        return {"clean": t, "value": float(digits),
                "suggested": "", "flag": "repaired_format" if changed else "ok"}
    if re.fullmatch(r"\d+\.\d+", t):                     # decimals (rates, ratios)
        return {"clean": t, "value": float(t), "suggested": "",
                "flag": "repaired_format" if changed else "ok"}
    return {"clean": t, "value": None, "suggested": "", "flag": "suspect"}
