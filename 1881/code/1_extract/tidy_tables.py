#!/usr/bin/env python3
"""
Tidy the exported table CSVs: remove OCR gibberish, drop noise columns, and
pull headings that got strung across many columns back into one cell.

    python tidy_tables.py [--exports exports] [--min-col-density 0.08]

Works on every grid CSV under exports/ (tables/, tables_v2/, and the
tables*/ folders inside each topic_*/ bundle). For each folder X it writes a
sibling folder X_tidy/ with <name>_tidy.csv files, and one log of everything
it removed: exports/tidy_log.csv. The originals are never changed.

Rules (all deliberately simple)
-------------------------------
Cells
  * A token is kept if it is a figure (contains a digit: "1,065", "33.4",
    "1882") or a word (3+ letters, mostly letters, has a vowel: "Kangra",
    "Total", "Males"). Everything else in a cell, such as "ae.", "Ay", "|",
    "oo", "W", "‘", is OCR speck and removed. A short known word list keeps
    real 1-2 letter words ("of", "to", "No", "&c").
  * In a column of figures (>= 60% of its cells are numeric), non-numeric
    leftovers are removed from the cells.
Rows
  * watermark  the archive's "Downloaded by ..." stamp: removed (logged).
  * data     2+ numeric cells: kept cell by cell.
  * header   text (and printed column numbers) sitting above the figure
             columns before the first labelled data row: merged column by
             column into the CSV header line ("c3 (4) Males", "c4 Females").
  * title    other text-only rows (titles, notes) that were split across
             columns: joined left to right into the first cell.
  * empty    nothing left after cleaning: dropped.
Columns
  * dropped if, after cleaning, fewer than --min-col-density of the data rows
    (and fewer than 3 cells) have anything in them. This is usually the page
    margin or scan noise.

Each tidy CSV gets a first column `row_type` (data / header / title) and
keeps the original column number in each header name, so you can always
trace a cell back to the untouched CSV and to the page.
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

NUM_TOKEN = re.compile(r"^[(\-]?\d[\d,.]*[)%]?$")
WORD_TOKEN = re.compile(r"^[A-Za-zÀ-ɏ][A-Za-zÀ-ɏ'\-]*[.,;:]?\*?$")
VOWEL = re.compile(r"[aeiouyAEIOUYÀ-ɏ]")
WATERMARK = re.compile(r"download|aded by|aniket|alam \(|hyderab|ydera|technolog|southasia|"
                       r"information tech|international institute", re.I)
SHORT_WORDS = {"of", "to", "in", "on", "by", "at", "an", "or", "no", "no.", "&c", "&c.", "&", "ii",
               "iii", "iv", "vi", "do", "do.", "is", "as", "be", "it"}


def keep_token(tok: str) -> bool:
    t = tok.strip()
    if not t:
        return False
    if any(ch.isdigit() for ch in t):
        # A figure: mostly digits and separators ("1,065", "33.4", "(12)", "1882.")
        core = t.strip(".,;:()")
        return bool(core) and sum(ch.isdigit() for ch in core) / len(core) >= 0.6
    if t.lower() in SHORT_WORDS:
        return True
    letters = sum(ch.isalpha() for ch in t)
    return (WORD_TOKEN.match(t) is not None and letters >= 3 and VOWEL.search(t) is not None
            and letters / len(t) >= 0.75)


def is_number(cell: str) -> bool:
    toks = cell.split()
    return bool(toks) and all(NUM_TOKEN.match(x.strip(".,;:")) or NUM_TOKEN.match(x) for x in toks)


def read_grid(path: Path) -> tuple[str, list[str], list[list[str]], bool]:
    """Return (caption, header, rows, has_row_no) for both export formats."""
    with open(path, newline="", encoding="utf-8") as fh:
        lines = list(csv.reader(fh))
    caption = ""
    if lines and lines[0] and lines[0][0].startswith("#"):
        caption = lines[0][0]
        lines = lines[1:]
    header, rows = (lines[0], lines[1:]) if lines else ([], [])
    has_row_no = bool(header) and header[0] == "row_no"
    if has_row_no:
        header, rows = header[1:], [r[1:] for r in rows]
    width = max([len(header)] + [len(r) for r in rows]) if (header or rows) else 0
    rows = [r + [""] * (width - len(r)) for r in rows]
    header = header + [f"c{k}" for k in range(len(header), width)]
    return caption, header, rows, has_row_no


def tidy(path: Path, min_density: float, log: list) -> tuple[str, list[str], list[list[str]]] | None:
    caption, header, rows, _ = read_grid(path)
    if not rows:
        return None
    ncols = len(header)

    def note(r, c, text, why):
        if text.strip():
            log.append([str(path), r, header[c] if c < ncols else c, text, why])

    # 0. archive watermark ("Downloaded by ... Hyderabad on 09 Sep 2017"):
    #    a stamp on the scan, not part of the source -> whole row removed.
    for ri, row in enumerate(rows):
        if WATERMARK.search(" ".join(row)):
            for ci, cell in enumerate(row):
                note(ri, ci, cell, "archive watermark row")
            rows[ri] = [""] * len(row)

    # 1. token-level gibberish removal
    cleaned = []
    for ri, row in enumerate(rows):
        new = []
        for ci, cell in enumerate(row):
            toks = cell.split()
            kept = [t for t in toks if keep_token(t)]
            dropped = [t for t in toks if not keep_token(t)]
            if dropped:
                note(ri, ci, " ".join(dropped), "gibberish token")
            new.append(" ".join(kept))
        cleaned.append(new)

    # 2. numeric columns: strip non-numeric leftovers
    col_numeric = []
    for ci in range(ncols):
        vals = [r[ci] for r in cleaned if r[ci]]
        col_numeric.append(bool(vals) and sum(is_number(v) for v in vals) / len(vals) >= 0.6)
    for ri, r in enumerate(cleaned):
        for ci in range(ncols):
            if col_numeric[ci] and r[ci] and not is_number(r[ci]):
                nums = [t for t in r[ci].split() if any(ch.isdigit() for ch in t)]
                words = [t for t in r[ci].split() if not any(ch.isdigit() for ch in t)]
                if words and nums:
                    note(ri, ci, " ".join(words), "text in a figures column")
                    r[ci] = " ".join(nums)

    # 3. classify rows
    kinds = []
    for r in cleaned:
        n_num = sum(is_number(c) for c in r if c)
        n_any = sum(bool(c) for c in r)
        kinds.append("empty" if n_any == 0 else "data" if n_num >= 2 else "text")
    # The first *real* data row has figures AND a label (district, tahsil,
    # "Total"...). Rows of printed column numbers ("1 2 3 4") come before it
    # and are treated as part of the header.
    def has_label(r):
        return any(re.search(r"[A-Za-z\u00C0-\u024F]{4,}", c) for c in r if c and not is_number(c))
    first_data = next((i for i, (r, k) in enumerate(zip(cleaned, kinds)) if k == "data" and has_label(r)),
                      len(kinds))

    # 4. drop noise columns (measured on data rows)
    data_rows = [r for r, k in zip(cleaned, kinds) if k == "data"] or cleaned
    keep_cols = []
    for ci in range(ncols):
        filled = sum(bool(r[ci]) for r in data_rows)
        if filled >= 3 or filled / max(1, len(data_rows)) >= min_density:
            keep_cols.append(ci)
        else:
            for ri, r in enumerate(cleaned):
                note(ri, ci, r[ci], "noise column dropped")

    # 5. headers above the figures; titles joined into one cell
    head_text = {ci: [] for ci in keep_cols}
    out_rows = []
    for ri, (r, k) in enumerate(zip(cleaned, kinds)):
        if k == "empty":
            continue
        if k == "data" and ri >= first_data:
            out_rows.append(["data"] + [r[ci] for ci in keep_cols])
            continue
        if k == "data":          # column-number row above the real data: part of the header
            for ci in keep_cols:
                if r[ci]:
                    head_text[ci].append(f"({r[ci]})")
            continue
        cells = [(ci, r[ci]) for ci in keep_cols if r[ci]]
        over_figures = sum(col_numeric[ci] for ci, _ in cells)
        if ri < first_data and over_figures >= 2:
            for ci, t in cells:
                head_text[ci].append(t)
        else:
            joined = " ".join(t for _, t in cells)
            out_rows.append(["title"] + [joined] + [""] * (len(keep_cols) - 1))
    new_header = ["row_type"] + [
        (f"{header[ci]} " + " ".join(head_text[ci])).strip() for ci in keep_cols]
    return caption, new_header, out_rows


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--exports", default="exports")
    ap.add_argument("--min-col-density", type=float, default=0.08)
    args = ap.parse_args()

    root = Path(args.exports)
    folders = [d for d in [root / "tables", root / "tables_v2", *root.glob("topic_*/tables"),
                           *root.glob("topic_*/tables_v2")] if d.is_dir()]
    log: list = []
    n = 0
    for d in folders:
        outdir = d.parent / f"{d.name}_tidy"
        outdir.mkdir(exist_ok=True)
        for f in sorted(d.glob("*.csv")):
            if f.name.startswith("_") or f.stem.endswith("_raw") or f.stem.endswith("_tidy"):
                continue
            res = tidy(f, args.min_col_density, log)
            if not res:
                continue
            caption, header, rows = res
            with open(outdir / f"{f.stem}_tidy.csv", "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                if caption:
                    w.writerow([caption + "  [tidied: see tidy_log.csv for removed text]"])
                w.writerow(header)
                w.writerows(rows)
            n += 1
        print(f"{outdir.relative_to(root)}: done")
    with open(root / "tidy_log.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "row", "column", "removed_text", "reason"])
        w.writerows(log)
    print(f"{n} tables tidied; {len(log)} removals logged in {root / 'tidy_log.csv'}")


if __name__ == "__main__":
    main()
