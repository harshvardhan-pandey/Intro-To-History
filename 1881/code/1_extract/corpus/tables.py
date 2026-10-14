"""
Rebuild table rows and columns from Tesseract TSV word boxes.

Approach
--------
* **Rows** – Tesseract already groups words into lines; each OCR line is a
  table row (``row_no`` counts from the top of the page).
* **Cells** – within a row, a horizontal gap wider than ~1.2x the typical word
  height starts a new cell; vertical-rule characters (``|``) also split cells.
* **Columns** – the right edges of all cells on the page are clustered
  (census figures are right-aligned), and each cell is assigned to the nearest
  column cluster. This puts e.g. "Total population" figures in the same
  ``col_no`` on every row, even when some rows have blank cells.
* **Numbers** – each cell gets a numeric ``value`` when it parses as a figure.
  Common OCR confusions (O→0, l/I→1, S→5, g→9, B→8, Z→2) are repaired, and the
  cell is flagged so you can check it against the page image.

Quality flags (``table_cells.quality``)
---------------------------------------
``ok``         parsed cleanly as a number
``corrected``  parsed after character repair — verify if the figure matters
``suspect``    long digit run without thousands-commas where the table uses
               them (a comma probably OCR'd as a digit) — verify
``text``       not a number (labels, district names, headings)

Every row also keeps its full ``raw`` OCR line, so nothing is lost if column
assignment goes wrong on a messy page.
"""

from __future__ import annotations

import csv
import io
import re
import statistics
from dataclasses import dataclass, field


@dataclass
class Word:
    left: int
    top: int
    width: int
    height: int
    conf: float
    text: str

    @property
    def right(self) -> int:
        return self.left + self.width


@dataclass
class Cell:
    words: list[Word]
    col_no: int = -1

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def left(self) -> int:
        return self.words[0].left

    @property
    def right(self) -> int:
        return self.words[-1].right

    @property
    def conf(self) -> float:
        return round(sum(w.conf for w in self.words) / len(self.words), 1)


@dataclass
class Row:
    row_no: int
    top: int
    cells: list[Cell] = field(default_factory=list)

    @property
    def raw(self) -> str:
        return " | ".join(c.text for c in self.cells)


def parse_tsv(tsv: str) -> list[list[Word]]:
    """Group Tesseract TSV words into lines (top-to-bottom)."""
    lines: dict[tuple, list[Word]] = {}
    for rec in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if rec.get("level") != "5":
            continue
        txt = (rec.get("text") or "").strip()
        if not txt:
            continue
        key = (int(rec["block_num"]), int(rec["par_num"]), int(rec["line_num"]))
        lines.setdefault(key, []).append(Word(
            int(rec["left"]), int(rec["top"]), int(rec["width"]), int(rec["height"]),
            float(rec["conf"]), txt))
    out = [sorted(ws, key=lambda w: w.left) for ws in lines.values()]
    out.sort(key=lambda ws: statistics.median(w.top for w in ws))
    return out


def _split_cells(words: list[Word], gap: float) -> list[Cell]:
    cells: list[Cell] = []
    cur: list[Word] = []
    prev: Word | None = None
    for w in words:
        is_rule = set(w.text) <= set("|[]{}!")
        if is_rule or (prev and w.left - prev.right > gap):
            if cur:
                cells.append(Cell(cur))
            cur = []
        if not is_rule:
            cur.append(w)
        prev = w
    if cur:
        cells.append(Cell(cur))
    return cells


def _cluster(xs: list[int], tol: int) -> list[float]:
    """1-D clustering: sorted values closer than ``tol`` share a cluster."""
    if not xs:
        return []
    xs = sorted(xs)
    groups = [[xs[0]]]
    for x in xs[1:]:
        if x - groups[-1][-1] <= tol:
            groups[-1].append(x)
        else:
            groups.append([x])
    return [statistics.median(g) for g in groups if len(g) >= 2] or [statistics.median(xs)]


def build_rows(tsv: str) -> list[Row]:
    lines = parse_tsv(tsv)
    if not lines:
        return []
    heights = [w.height for ws in lines for w in ws if w.text.isalnum()]
    h = statistics.median(heights) if heights else 30
    gap = 1.2 * h

    rows = []
    for i, ws in enumerate(lines):
        cells = _split_cells(ws, gap)
        if cells:
            rows.append(Row(i, int(statistics.median(w.top for w in ws)), cells))

    centers = _cluster([c.right for r in rows for c in r.cells], tol=int(1.3 * h))
    for r in rows:
        for c in r.cells:
            c.col_no = min(range(len(centers)), key=lambda k: abs(centers[k] - c.right))
    return rows


# --------------------------------------------------------------------------
# Numeric parsing
# --------------------------------------------------------------------------

_REPAIR = str.maketrans({"O": "0", "o": "0", "D": "0", "Q": "0", "l": "1", "I": "1",
                         "i": "1", "|": "1", "S": "5", "s": "5", "$": "5", "g": "9",
                         "B": "8", "Z": "2", "z": "2", "?": "7"})
_NUM = re.compile(r"^-?(\d{1,3}(,\d{3})+|\d+)(\.\d+)?$")


def parse_number(raw: str, table_uses_commas: bool = True) -> tuple[float | None, str]:
    s = raw.strip().strip(".:;'\"`*‘’“”°•-—_ ")
    s = s.replace(";", ",").replace("'", ",").replace("‘", ",").replace(" ", "")
    if not s:
        return None, "text"
    if _NUM.match(s):
        q = "ok"
    else:
        rep = s.translate(_REPAIR)
        # Only accept a repair if the token was mostly digits to begin with.
        if not _NUM.match(rep) or sum(ch.isdigit() for ch in s) < max(1, len(s) // 2):
            return None, "text"
        s, q = rep, "corrected"
    digits = s.replace(",", "").split(".")[0].lstrip("-")
    if table_uses_commas and "," not in s and len(digits) >= 5:
        q = "suspect"
    try:
        return float(s.replace(",", "")), q
    except ValueError:
        return None, "text"


def table_title(ocr_text: str, layer_text: str = "", max_lines: int = 3) -> str:
    """Best-effort caption: the first few mostly-alphabetic lines on the page."""
    picks = []
    for src in (layer_text, ocr_text):
        for line in src.splitlines():
            t = " ".join(line.split())
            if len(t) < 8 or "download" in t.lower() or "archive" in t.lower():
                continue
            alpha = sum(ch.isalpha() for ch in t) / len(t)
            if alpha > 0.7 and any(w[:1].isupper() for w in t.split()):
                picks.append(t)
            if len(picks) >= max_lines:
                break
        if picks:
            break
    return " / ".join(picks)[:300]
