#!/usr/bin/env python3
"""
Re-extract every table page with the grid method (corpus/table_grid.py).

    python retable.py [--db census.db] [--workers N] [--doc TEXT] [--page N]

Run after build_corpus.py. For every page stored as 'table' or 'prose+table':
render it, rotate it upright (using the rotation found during the build),
detect the printed ruling lines, OCR column by column, and store the result in
the database table ``grid_cells``. The first-pass tables (``table_rows`` /
``table_cells``) are left untouched, so you can compare the two.

Then writes, under exports/tables_v2/:
  <doc>_pNNNN.csv       clean grid, one CSV per page (row x column)
  <doc>_pNNNN_raw.csv   same grid with the untouched OCR text
  _all_cells.csv        long format: raw, clean, value, suggested, flag, conf

and adds tables_v2/ to every existing exports/topic_*/ folder.

CPU only. About 10-15 s per page per core; results are cached in
ocr_cache/, so re-runs are instant. Pages without ruling lines are skipped
(their first-pass table stays as it is).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

from corpus import table_grid
from corpus.ocr import file_key

GRID_VERSION = 2

SCHEMA = """
CREATE TABLE IF NOT EXISTS grid_cells (
    doc_id    INTEGER,
    page      INTEGER,
    row_no    INTEGER,
    col_no    INTEGER,
    col_kind  TEXT,     -- 'number' | 'text' (decided per column)
    raw       TEXT,     -- untouched OCR text of the cell
    clean     TEXT,     -- stray symbols / dot leaders removed
    value     REAL,     -- parsed number (NULL if not a clean number)
    suggested TEXT,     -- possible repair, e.g. '4,315,435 or 431,435' (never applied)
    flag      TEXT,     -- ok | repaired_format | suspect | text | empty
    conf      REAL      -- mean Tesseract confidence of the words in the cell
);
CREATE INDEX IF NOT EXISTS grid_pos ON grid_cells(doc_id, page, row_no, col_no);
CREATE TABLE IF NOT EXISTS grid_pages (
    doc_id INTEGER, page INTEGER, status TEXT, n_rows INTEGER, n_cols INTEGER,
    n_rules INTEGER, PRIMARY KEY (doc_id, page)
);
"""


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:80]


def render(pdf: str, page: int, rotation: int) -> np.ndarray:
    with tempfile.TemporaryDirectory() as td:
        subprocess.run(["pdftoppm", "-f", str(page), "-l", str(page), "-r", "300", "-gray",
                        "-png", "-singlefile", pdf, os.path.join(td, "p")], check=True, capture_output=True)
        img = cv2.imread(os.path.join(td, "p.png"), cv2.IMREAD_GRAYSCALE)
    if rotation:
        img = np.rot90(img, k=-(rotation // 90)).copy()   # clockwise
    return img


def work(job):
    pdf, page, rotation, cache_dir = job
    cache = Path(cache_dir) / f"{file_key(pdf)}_grid{GRID_VERSION}_p{page:04d}.json"
    if cache.exists():
        return pdf, page, json.loads(cache.read_text())
    try:
        res = table_grid.extract_grid(render(pdf, page, rotation))
    except Exception as e:
        return pdf, page, {"error": str(e)}
    res = res or {"none": True}
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(res))
    return pdf, page, res


def store(con, doc_id: int, page: int, res: dict) -> tuple[int, int]:
    con.execute("DELETE FROM grid_cells WHERE doc_id=? AND page=?", (doc_id, page))
    if "error" in res or "none" in res:
        status = "error: " + res["error"] if "error" in res else "no ruling lines (first-pass table kept)"
        con.execute("INSERT OR REPLACE INTO grid_pages VALUES (?,?,?,?,?,?)", (doc_id, page, status, 0, 0, 0))
        return 0, 0
    cols = res["columns"]
    # Does each numeric column print thousands with commas?
    commas = []
    for ci in range(len(cols)):
        vals = [r[ci] for r in res["rows"] if r[ci]]
        commas.append(sum("," in v for v in vals) > 0.3 * max(1, len(vals)))
    for ri, (row, conf) in enumerate(zip(res["rows"], res["conf"])):
        for ci, raw in enumerate(row):
            if not raw:
                continue
            c = table_grid.clean_cell(raw, cols[ci]["kind"], commas[ci])
            con.execute("INSERT INTO grid_cells VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (doc_id, page, ri, ci, cols[ci]["kind"], raw, c["clean"], c["value"],
                         c["suggested"], c["flag"], conf[ci]))
    con.execute("INSERT OR REPLACE INTO grid_pages VALUES (?,?,?,?,?,?)",
                (doc_id, page, "ok", len(res["rows"]), len(cols), res["n_rules"]))
    return len(res["rows"]), len(cols)


def write_page_csvs(con, doc_id: int, short: str, page: int, title: str, folder: Path) -> bool:
    cells = con.execute("SELECT row_no, col_no, raw, clean FROM grid_cells WHERE doc_id=? AND page=?",
                        (doc_id, page)).fetchall()
    if not cells:
        return False
    folder.mkdir(parents=True, exist_ok=True)
    nr = max(c[0] for c in cells) + 1
    nc = max(c[1] for c in cells) + 1
    for suffix, idx in (("", 3), ("_raw", 2)):
        grid = [[""] * nc for _ in range(nr)]
        for c in cells:
            grid[c[0]][c[1]] = c[idx]
        with open(folder / f"{slug(short)}_p{page:04d}{suffix}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow([f"# {short} p.{page}: {title or ''}  ({'untouched OCR' if suffix else 'cleaned'}; "
                        f"check flagged cells in _all_cells.csv)"])
            w.writerow([f"c{k}" for k in range(nc)])
            w.writerows(grid)
    return True


def export(con, out: Path) -> None:
    pages = con.execute("""SELECT DISTINCT g.doc_id, d.short, g.page,
                                  (SELECT title FROM table_rows r WHERE r.doc_id=g.doc_id AND r.page=g.page LIMIT 1)
                           FROM grid_cells g JOIN docs d USING (doc_id) ORDER BY 1, 3""").fetchall()
    folder = out / "tables_v2"
    for doc_id, short, page, title in pages:
        write_page_csvs(con, doc_id, short, page, title, folder)
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "_all_cells.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["doc", "page", "row_no", "col_no", "col_kind", "raw", "clean", "value",
                    "suggested", "flag", "conf"])
        w.writerows(con.execute("""SELECT d.short, g.page, g.row_no, g.col_no, g.col_kind, g.raw, g.clean,
                                          g.value, g.suggested, g.flag, g.conf
                                   FROM grid_cells g JOIN docs d USING (doc_id)
                                   ORDER BY g.doc_id, g.page, g.row_no, g.col_no"""))
    print(f"exports/tables_v2: {len(pages)} pages")

    # Add v2 grids to each existing topic bundle (pages listed in its table_rows.csv).
    for tdir in sorted(out.glob("topic_*")):
        f = tdir / "table_rows.csv"
        if not f.exists():
            continue
        wanted = set()
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                wanted.add((r["doc"], int(r["page"])))
        n = 0
        for doc_id, short, page, title in pages:
            if (short, page) in wanted:
                n += write_page_csvs(con, doc_id, short, page, title, tdir / "tables_v2")
        print(f"{tdir.name}/tables_v2: {n} pages")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="census.db")
    ap.add_argument("--out", default="exports")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--doc", help="only documents whose name contains this")
    ap.add_argument("--page", type=int, help="only this page (for testing)")
    args = ap.parse_args()

    con = sqlite3.connect(args.db)
    con.executescript(SCHEMA)
    q = """SELECT p.doc_id, d.short, d.path, p.page, p.rotation FROM pages p JOIN docs d USING (doc_id)
           WHERE p.kind IN ('table', 'prose+table')"""
    params: list = []
    if args.doc:
        q += " AND d.short LIKE ?"
        params.append(f"%{args.doc}%")
    if args.page:
        q += " AND p.page = ?"
        params.append(args.page)
    todo = con.execute(q + " ORDER BY p.doc_id, p.page", params).fetchall()
    if not todo:
        sys.exit("no table pages found (run build_corpus.py first)")
    missing = {r[2] for r in todo if not os.path.exists(r[2])}
    if missing:
        sys.exit(f"PDF not found (moved?): {missing}")

    cache = os.path.join(os.path.dirname(os.path.abspath(args.db)), "ocr_cache")
    jobs = [(path, page, rot or 0, cache) for _, _, path, page, rot in todo]
    meta = {(r[2], r[3]): r for r in todo}
    print(f"{len(jobs)} table pages, {args.workers} workers (~10-15 s/page/core) ...")
    t0 = time.time()
    with Pool(args.workers) as pool:
        for i, (path, page, res) in enumerate(pool.imap_unordered(work, jobs), 1):
            doc_id, short = meta[(path, page)][0], meta[(path, page)][1]
            nr, nc = store(con, doc_id, page, res)
            status = (f"{nr} rows x {nc} cols" if nr else
                      "no ruling lines, first-pass table kept" if "none" in res else res.get("error", "?"))
            el = time.time() - t0
            print(f"  [{i}/{len(jobs)} ~{el/i*(len(jobs)-i):.0f}s left] {short[-40:]} p.{page}: {status}")
            con.commit()
    con.commit()
    print(f"done in {time.time()-t0:.0f}s")
    export(con, Path(args.out))


if __name__ == "__main__":
    main()
