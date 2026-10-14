#!/usr/bin/env python3
"""
11 - One text file per chapter, raw and cleaned.

    python 11_chapters.py --data <exports/data> --year 1881

Writes outputs/<year>/chapters/raw/ and outputs/<year>/chapters/cleaned/,
one file per volume + chapter (e.g. Results_ch10_Infirmities.txt), with a
'===== page N =====' marker before each PDF page.

raw      the untouched text of each page (pages.raw_text: the PDF's text layer,
         or Tesseract output + original layer for re-OCR'd pages)
cleaned  the corpus text with light, conservative cleaning: dot leaders,
         table rules '|', stray symbols and symbol-only tokens removed,
         quotes normalised, hyphenated line breaks joined, spacing tidied.
         Words and numbers are never changed.
"""

from __future__ import annotations

import re
import unicodedata

from common import base_args, load_corpus, out_dir, page_chapter

QUOTES = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "—": "-", "–": "-"})
DOT_LEADERS = re.compile(r"(?:\s*[.:;,'\"`*]\s*){3,}")
STRAY = re.compile(r"[|{}\[\]<>~^_=+#@$%«»■□▪•¦°§¤†‡\\]")


def clean_block(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).translate(QUOTES)
    t = re.sub(r"(\w)-\n\s*(\w)", r"\1\2", t)
    out = []
    for para in re.split(r"\n\s*\n", t):
        p = DOT_LEADERS.sub(" ", " ".join(para.split()))
        p = STRAY.sub(" ", p)
        p = " ".join(tok for tok in p.split() if any(ch.isalnum() for ch in tok))
        p = re.sub(r"\s+([,.;:!?)])", r"\1", p)
        if p:
            out.append(p)
    return "\n\n".join(out)


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")


ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args) / "chapters"
    (out / "raw").mkdir(parents=True, exist_ok=True)
    (out / "cleaned").mkdir(parents=True, exist_ok=True)
    docs, pages, _ = load_corpus(args.data, args.year)
    n = 0
    for doc_id, d in docs.items():
        ps = sorted((p for p in pages if p["doc_id"] == doc_id), key=lambda p: int(p["page"]))
        current = d["label"]
        groups: dict[str, list] = {}
        for p in ps:
            if d["label"] == "Results":            # only Ibbetson's report has chapters
                current = page_chapter(p["text"]) or current
            groups.setdefault(current, []).append(p)
        for chap, plist in groups.items():
            if chap == d["label"]:
                name = slug(d["label"]) + ("_ch00_title_pages" if d["label"] == "Results" else "")
            else:
                num, title = chap.split(" ", 1)
                name = f"{slug(d['label'])}_ch{ROMAN.get(num, 0):02d}_{slug(title)}"
            for kind in ("raw", "cleaned"):
                with open(out / kind / f"{name}.txt", "w", encoding="utf-8") as fh:
                    fh.write(f"Census of the Punjab {args.year}, {d['label']}: {chap} ({kind})\n")
                    for p in plist:
                        body = p.get("raw_text") or p["text"] if kind == "raw" else clean_block(p["text"])
                        fh.write(f"\n\n===== page {p['page']} ({p['kind']}, {p['source']}) =====\n{body}")
            n += 1
    print(f"{n} chapter files x 2 (raw, cleaned) -> {out}")


if __name__ == "__main__":
    main()
