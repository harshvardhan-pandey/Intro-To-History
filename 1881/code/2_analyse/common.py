"""
Shared helpers for the analysis scripts.

Everything here works on the plain-CSV export of a census corpus
(``exports/data/pages.csv``, ``paras.csv``, ``docs.csv`` written by
census_corpus/export.py), so the same code runs on the 1881, 1931 and 1961
corpora: point --data at that year's exports/data folder and --year at the
census year. Only the Python standard library is required; matplotlib and
networkx are optional (charts are skipped without them).

Matching rules
--------------
* Places (config/places.csv) and concepts (config/concepts.csv) are matched
  case- and accent-insensitively at word boundaries.
* Variants of 6+ characters also match longer words (stems):
  "cultivat" -> "cultivators", "goitre" -> "goitres". Shorter variants must
  match a whole word ("dai" does not match "daily"). A variant ending in "!"
  is whole-word only ("hospital!" does not match "hospitality").
"""

from __future__ import annotations

import argparse
import csv
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

csv.field_size_limit(sys.maxsize)
HERE = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# CLI / IO
# ---------------------------------------------------------------------------

def base_args(desc: str) -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=desc)
    ap.add_argument("--data", default="../census_corpus/exports/data",
                    help="folder with pages.csv, paras.csv, docs.csv (census_corpus export)")
    ap.add_argument("--tables", default="../census_corpus/exports/tables_v2_tidy",
                    help="folder with tidied table CSVs (tidy_tables.py output)")
    ap.add_argument("--year", default="1881")
    ap.add_argument("--out", default=None, help="output folder (default outputs/<year>)")
    return ap


def out_dir(args) -> Path:
    p = Path(args.out or HERE / "outputs" / str(args.year))
    p.mkdir(parents=True, exist_ok=True)
    return p


def read_csv(path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(path, rows: list[dict], fields: list[str] | None = None) -> None:
    fields = fields or (list(rows[0].keys()) if rows else [])
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def fold(s: str) -> str:
    """Lower-case and strip accents: 'Kángra' -> 'kangra'."""
    return "".join(c for c in unicodedata.normalize("NFKD", s or "") if not unicodedata.combining(c)).lower()


# ---------------------------------------------------------------------------
# Lexicons
# ---------------------------------------------------------------------------

def _compile(variants: str) -> re.Pattern:
    parts = []
    for v in variants.split("|"):
        v = fold(v.strip())
        if not v:
            continue
        exact = v.endswith("!")              # 'hospital!' = whole word only, no stem
        v = v.rstrip("!")
        # 'kot ?khai' = optional space; other spaces = any whitespace (OCR line breaks)
        esc = re.escape(v.replace(" ?", "\x00").replace(" ", "\x01"))
        esc = esc.replace("\x00", r"\s?").replace("\x01", r"\s+")
        parts.append(esc + (r"[\w-]*" if len(v) >= 6 and not exact else r"\b"))
    return re.compile(r"\b(?:" + "|".join(parts) + ")", re.I)


def load_places() -> list[dict]:
    rows = read_csv(HERE / "config" / "places.csv")
    for r in rows:
        r["rx"] = _compile(r["variants"])
        r["approx_alt_m"] = float(r["approx_alt_m"]) if r["approx_alt_m"] else None
    return rows


def load_concepts() -> list[dict]:
    rows = read_csv(HERE / "config" / "concepts.csv")
    for r in rows:
        r["rx"] = _compile(r["variants"])
    return rows


def fuzzy_place(label: str, places: list[dict], cutoff: float = 0.8) -> dict | None:
    """Best place for an OCR-garbled table label ('Hushyarper', 'Kiulu*').

    Tries the exact matcher first, then compares each word of 4+ letters with
    every place-name variant using difflib's similarity ratio (Ratcliff/Obershelp).
    """
    import difflib
    hits = find_all(places, label, "place_id")
    if hits:
        return next(p for p in places if p["place_id"] == hits[0][0])
    words = [w for w in re.findall(r"[a-z]{4,}", fold(label))]
    best, score = None, cutoff
    for p in places:
        for v in p["variants"].split("|"):
            v = fold(v).rstrip("!").replace(" ", "")
            if len(v) < 4 or not v.isalpha():
                continue
            for w in words:
                r = difflib.SequenceMatcher(None, w, v).ratio()
                if r > score:
                    best, score = p, r
    return best


def find_all(entries: list[dict], text: str, key: str) -> list[tuple[str, str, int]]:
    """Return (id, matched text, char offset) for every match in folded text."""
    t = fold(text)
    hits = []
    for e in entries:
        for m in e["rx"].finditer(t):
            hits.append((e[key], m.group(0), m.start()))
    return hits


# ---------------------------------------------------------------------------
# Corpus structure: documents, chapters, passages
# ---------------------------------------------------------------------------

# Running heads of Ibbetson's 1881 report -> chapter. Matching on the chapter
# *title* is far more robust to OCR than the roman numeral. Extend this list
# for 1931/1961 volumes (or leave it: unknown chapters fall back to the doc).
CHAPTER_TITLES = [
    ("I Introductory", r"INTRODUCTORY"),
    ("II Distribution of the people", r"DISTRIBUTION\s*(OF)?\s*THE\s*PEOPLE"),
    ("III Fluctuations of population", r"FLUCTUATIONS"),
    ("IV Religions", r"RELI[GC]IONS"),
    ("V Languages", r"LANGUAGES"),
    ("VI Races, castes and tribes", r"RACES|CASTES,?\s*AND\s*TRIBES"),
    ("VII Age, sex and civil condition", r"AGE,?\s*SEX|CIVIL\s*CONDITION"),
    ("VIII Occupations", r"OCCUPATIONS"),
    ("IX Education", r"EDUCATION\s*IN\s*THE"),
    ("X Infirmities", r"INSANITY|BLINDNESS|DEAF-?\s*DUMB|LEPROSY\."),
]
_CHAPTER_RX = [(name, re.compile(rx)) for name, rx in CHAPTER_TITLES]


def page_chapter(text: str) -> str | None:
    head = (text or "")[:250]
    for name, rx in _CHAPTER_RX:
        if rx.search(head):
            return name
    return None


def short_doc(name: str) -> str:
    """'Census of the Punjab, 1881, Denzil Ibbetson, Results, pp 1-421' -> 'Results'."""
    for k in ("Results", "Operations", "Supplementary Tables", "Instructions", "Vernacular Index",
              "Preface"):
        if k.lower() in name.lower():
            return k
    return name[-40:]


def load_corpus(data_dir: str, year: str | None = None) -> tuple[dict, list[dict], list[dict]]:
    """Return docs {doc_id: {...}}, pages, paragraphs (with chapter + section).

    If data_manual/<year>_recovered_pages.csv exists (pages that failed OCR in
    the build and were recovered by hand: columns doc_label, page, text), those
    pages are added, split into paragraphs at blank lines.
    """
    d = Path(data_dir)
    docs = {r["doc_id"]: {**r, "label": short_doc(r["short"])} for r in read_csv(d / "docs.csv")}
    pages = read_csv(d / "pages.csv")
    paras = read_csv(d / "paras.csv")

    extra = HERE / "data_manual" / f"{year}_recovered_pages.csv" if year else None
    if extra and extra.exists():
        by_label = {v["label"]: k for k, v in docs.items()}
        have = {(p["doc_id"], int(p["page"])) for p in pages}
        next_id = max(int(r["para_id"]) for r in paras) + 1
        added = 0
        for r in read_csv(extra):
            doc_id = by_label.get(r["doc_label"])
            if not doc_id or (doc_id, int(r["page"])) in have:
                continue
            pages.append({"doc_id": doc_id, "page": r["page"], "kind": "prose", "source": "recovered",
                          "rotation": "0", "text": r["text"], "raw_text": r["text"]})
            for block in re.split(r"\n\s*\n", r["text"]):
                block = " ".join(block.split())
                if block:
                    m = re.match(r"^\s*(\d{3,4})\s*[.,]\s+[A-Z]", block)
                    paras.append({"para_id": str(next_id), "doc_id": doc_id, "page": r["page"],
                                  "section_no": m.group(1) if m else "", "chapter": "", "topics": "",
                                  "text": block})
                    next_id += 1
            added += 1
        if added:
            print(f"  + {added} recovered pages from {extra.name}")

    # chapter per page (carried forward through pages without a readable head)
    chap: dict[tuple, str] = {}
    for doc_id in docs:
        current = None
        for p in sorted((p for p in pages if p["doc_id"] == doc_id), key=lambda p: int(p["page"])):
            current = page_chapter(p["text"]) or current
            chap[(doc_id, int(p["page"]))] = current or docs[doc_id]["label"]

    # Ibbetson's numbered sections ("820.") carried forward within a document
    paras.sort(key=lambda r: (int(r["doc_id"]), int(r["page"]), int(r["para_id"])))
    sec, last_doc = None, None
    for r in paras:
        if r["doc_id"] != last_doc:
            sec, last_doc = None, r["doc_id"]
        if r["section_no"]:
            try:
                n = int(r["section_no"])
                if sec is None or 0 < n - sec <= 40:       # ignore OCR'd nonsense jumps
                    sec = n
            except ValueError:
                pass
        r["section"] = sec
        r["page"] = int(r["page"])
        r["chapter_std"] = chap.get((r["doc_id"], r["page"]), docs[r["doc_id"]]["label"])
        r["doc_label"] = docs[r["doc_id"]]["label"]
    return docs, pages, paras


WORD_RX = re.compile(r"[a-z][a-z'-]{2,}")
STOPWORDS = set("""
the and of to in a is that it for as are was be by on with this which or not from have
at an but they their all has been were there one other his her its more than also any these
those such them who may some most into only same so would should will can when what where we
our out up very no any each both two three four five per cent about over under after before
between because while being had him she he i you your my than then them these thus however
upon very much many great less made make found given shown said see seems seem number numbers
figures figure table tables abstract column columns total totals case cases part parts district
districts province state states panjab punjab census returns returned return people persons
para chap chapter page pages same like well yet even though although whether either neither
""".split())


def tokens(text: str) -> list[str]:
    return [w.strip("'-") for w in WORD_RX.findall(fold(text)) if w.strip("'-") not in STOPWORDS]


def numeric_share(text: str) -> float:
    toks = text.split()
    if not toks:
        return 0.0
    return sum(any(ch.isdigit() for ch in t) for t in toks) / len(toks)


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------

def log_likelihood(a: int, b: int, c: int, d: int) -> float:
    """Dunning's log-likelihood (G2) for a word with frequency a in corpus 1
    (size c) and b in corpus 2 (size d). Rayson & Garside's formulation, as
    used by AntConc / Wmatrix keyness."""
    e1 = c * (a + b) / (c + d)
    e2 = d * (a + b) / (c + d)
    ll = 0.0
    if a:
        ll += a * math.log(a / e1)
    if b:
        ll += b * math.log(b / e2)
    return 2 * ll


def pmi(n_xy: int, n_x: int, n_y: int, n: int) -> float:
    if not (n_xy and n_x and n_y):
        return 0.0
    return math.log2((n_xy * n) / (n_x * n_y))


def median(xs):
    xs = sorted(xs)
    if not xs:
        return None
    m = len(xs) // 2
    return xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2


def try_matplotlib():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt
    except Exception:
        print("  (matplotlib not installed: charts skipped)")
        return None
