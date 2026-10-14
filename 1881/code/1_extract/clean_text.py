#!/usr/bin/env python3
"""
Light post-processing of the prose (paragraphs): readable and lowercased
versions, plus a quality score so OCR junk can be set aside without being
deleted.

    python clean_text.py [--db census.db] [--out exports] [--min-quality 0.6]

Nothing is overwritten. It adds a ``paras_clean`` table to the database and
writes NEW files next to the existing exports:

  exports/topics/<topic>_clean.md               readable prose paragraphs
  exports/topics/<topic>_clean_lists.md         contents pages / lists / figure-heavy fragments
  exports/topics/<topic>_clean_lowquality.md    garbled OCR; kept for checking, not deleted
  exports/topics/<topic>_clean.csv              all paragraphs: original, clean, lower, bin, scores
  exports/topic_<t>/paragraphs_clean.md/.csv    the same, inside each topic bundle
  exports/full_text_lower/<doc>.txt             lowercased, punctuation-stripped text (for counting / NLP)

Three versions of each paragraph
--------------------------------
text      as stored by the build (already conservatively fixed)
clean     for reading: dot leaders ("....", ": : :"), table rules ("|"),
          stray symbols (« » ~ ^ _ = + # @ ■ • ...), tokens with no letters or
          digits, and repeated punctuation removed; quotes normalised;
          spacing tidied. Words and numbers are kept as they are.
lower     for counting / NLP: `clean`, lowercased, punctuation removed
          (except hyphens and apostrophes inside words), accents removed
          ("Kángra" -> "kangra").

Quality score (0-1)
-------------------
Share of a paragraph's tokens that look like real words: alphabetic, with a
vowel, and occurring at least 3 times across the whole corpus (OCR garbage
rarely repeats itself), or a well-formed number. Contents pages and garbled
OCR score low. Numbers don't count towards it; instead a separate "numeric
share" sends contents pages and lists to *_lists.md. These scores only decide
which file a paragraph goes into.
"""

from __future__ import annotations

import argparse
import csv
import re
import sqlite3
import unicodedata
from collections import Counter
from pathlib import Path

QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "„": '"',
                        "—": "-", "–": "-", " ": " "})
DOT_LEADERS = re.compile(r"(?:\s*[.:;,'\"`*]\s*){3,}")          # ". . . .", "..:..", ":::"
STRAY = re.compile(r"[|{}\[\]<>~^_=+#@$%«»■□▪•¦°§¤†‡\\]")
REPEAT_PUNCT = re.compile(r"([,.;:!?'\"-])\1+")
NUMBER = re.compile(r"^\d{1,3}(,\d{3})+$|^\d+([.,]\d+)?$")
WORD = re.compile(r"^[A-Za-z][a-z]+$|^[A-Z]{2,}$")
VOWEL = re.compile(r"[aeiouyAEIOUY]")


def fold(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def clean_readable(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).translate(QUOTES)
    t = DOT_LEADERS.sub(" ", t)
    t = STRAY.sub(" ", t)
    t = REPEAT_PUNCT.sub(r"\1", t)
    toks = [tok for tok in t.split() if any(ch.isalnum() for ch in tok)]   # drop pure-symbol tokens
    t = " ".join(toks)
    t = re.sub(r"\s+([,.;:!?)])", r"\1", t)
    t = re.sub(r"([(])\s+", r"\1", t)
    return t.strip()


def lower_norm(clean: str) -> str:
    t = fold(clean).lower()
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)          # "1,065" -> "1065" (thousands commas)
    t = re.sub(r"(?<!\w)['-]|['-](?!\w)", " ", t)      # keep hyphens/apostrophes inside words only
    t = re.sub(r"[^\w\s'-]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def quality(clean: str, vocab: Counter) -> tuple[float, float]:
    """Return (word quality, numeric share).

    word quality: share of non-numeric tokens that look like real words
    numeric share: share of tokens that are numbers (high = contents page / list / table)
    """
    toks = [x.strip(".,;:!?()'\"") for x in clean.split()]
    toks = [x for x in toks if x]
    if not toks:
        return 0.0, 0.0
    nums = sum(bool(NUMBER.match(x)) for x in toks)
    words = [x for x in toks if not NUMBER.match(x)]
    if not words:
        return 0.0, 1.0
    good = sum(1 for x in words
               if (WORD.match(x) and VOWEL.search(x) and vocab[x.lower()] >= 3)
               or (len(x) == 1 and x.lower() in ("a", "i")))
    return round(good / len(words), 2), round(nums / len(toks), 2)


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:80]


def write_md(path: Path, title: str, rows: list) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(f"# {title}: {len(rows)} paragraphs\n")
        last = None
        for r in rows:
            if r["doc"] != last:
                last = r["doc"]
                fh.write(f"\n## {last}\n")
            sec = f" §{r['section_no']}" if r["section_no"] else ""
            fh.write(f"\n**p.{r['page']}{sec}** (quality {r['quality']}, numbers {r['numeric_share']})\n\n{r['clean']}\n")


def write_csv(path: Path, rows: list) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["doc", "page", "section_no", "topics", "bin", "quality", "numeric_share", "text_original", "clean", "lower",
                    "code", "notes"])
        for r in rows:
            w.writerow([r["doc"], r["page"], r["section_no"], r["topics"], r["bin"], r["quality"],
                        r["numeric_share"],
                        r["text"], r["clean"], r["lower"], "", ""])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="census.db")
    ap.add_argument("--out", default="exports")
    ap.add_argument("--min-quality", type=float, default=0.6,
                    help="paragraphs below this go to *_lowquality.md (default 0.6)")
    ap.add_argument("--max-numeric", type=float, default=0.25,
                    help="paragraphs with at least this share of numbers go to *_lists.md (default 0.25)")
    args = ap.parse_args()

    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    paras = con.execute("""SELECT p.para_id, d.short AS doc, p.doc_id, p.page, p.section_no, p.topics, p.text
                           FROM paras p JOIN docs d USING (doc_id)
                           ORDER BY p.doc_id, p.page, p.para_id""").fetchall()

    # Corpus vocabulary for the quality score.
    vocab: Counter = Counter()
    for p in paras:
        vocab.update(w.strip(".,;:!?()'\"").lower() for w in p["text"].split())

    rows = []
    for p in paras:
        c = clean_readable(p["text"])
        q, num = quality(c, vocab)
        rows.append({**dict(p), "clean": c, "lower": lower_norm(c), "quality": q, "numeric_share": num})

    con.executescript("""DROP TABLE IF EXISTS paras_clean;
        CREATE TABLE paras_clean (para_id INTEGER PRIMARY KEY, clean TEXT, lower TEXT,
                                  quality REAL, numeric_share REAL, bin TEXT);""")
    for r in rows:
        r["bin"] = ("lowquality" if r["quality"] < args.min_quality else
                    "list" if r["numeric_share"] >= args.max_numeric else "prose")
    con.executemany("INSERT INTO paras_clean VALUES (?,?,?,?,?,?)",
                    [(r["para_id"], r["clean"], r["lower"], r["quality"], r["numeric_share"], r["bin"])
                     for r in rows])
    con.commit()

    out = Path(args.out)
    (out / "topics").mkdir(parents=True, exist_ok=True)
    topics = sorted({t for r in rows for t in (r["topics"] or "").split(";") if t})
    for t in topics:
        sel = [r for r in rows if t in (r["topics"] or "").split(";")]
        bins = {b: [r for r in sel if r["bin"] == b] for b in ("prose", "list", "lowquality")}
        titles = {"prose": f"{t}: clean prose",
                  "list": f"{t}: contents pages, lists, figures (numeric share >= {args.max_numeric})",
                  "lowquality": f"{t}: low OCR quality (< {args.min_quality}), kept for checking"}
        names = {"prose": "", "list": "_lists", "lowquality": "_lowquality"}
        for folder, stem in ((out / "topics", f"{t}_clean"), (out / f"topic_{t}", "paragraphs_clean")):
            if not folder.exists():
                continue
            for b, rs in bins.items():
                write_md(folder / f"{stem}{names[b]}.md", titles[b], rs)
            write_csv(folder / f"{stem}.csv", sel)
        print(f"{t}: {len(bins['prose'])} prose, {len(bins['list'])} lists/contents, "
              f"{len(bins['lowquality'])} low-quality")

    (out / "full_text_lower").mkdir(exist_ok=True)
    for d in con.execute("SELECT doc_id, short FROM docs").fetchall():
        with open(out / "full_text_lower" / f"{slug(d['short'])}.txt", "w", encoding="utf-8") as fh:
            for r in rows:
                if r["doc_id"] == d["doc_id"]:
                    fh.write(f"[p.{r['page']}] {r['lower']}\n")
    c = Counter(r["bin"] for r in rows)
    print(f"{len(rows)} paragraphs: {c['prose']} prose, {c['list']} lists/contents, "
          f"{c['lowquality']} low-quality (all kept)")


if __name__ == "__main__":
    main()
