#!/usr/bin/env python3
"""
Build (or update) the searchable census corpus.

    python build_corpus.py PDF_DIR [PDF_DIR ...] [--db census.db] [options]

What it does, per PDF
---------------------
1. Dumps the existing OCR text layer of every page with ``pdftotext`` (≈1 s
   per volume).
2. Classifies each page: readable prose vs. table / unreadable.
3. Prose pages -> cleaned, split into paragraphs, tagged with topics
   (health, climate, occupation, caste, diet, belief, ...; see corpus/topics.py).
4. Table / unreadable pages -> rendered, auto-rotated, re-OCR'd with Tesseract
   in parallel; rows and cells are stored with numeric values and quality flags.
   Captions and footnotes on table pages are ALSO stored as paragraphs, and
   prose pages carrying an embedded table keep their prose AND get the table
   stored as rows/cells (page kind 'prose+table').
6. Nothing is deleted: every page keeps its untouched text (pages.raw_text)
   next to the cleaned text, every paragraph is kept however short, and table
   rows that look like noise are flagged, not dropped.
5. Everything goes into one SQLite file with full-text indexes.

It is incremental: PDFs whose size+mtime haven't changed are skipped, and
Tesseract output is cached in ``<db folder>/ocr_cache``, so re-runs are quick.
Point it at new folders (e.g. other census years, the 1961 village surveys) and
they are added to the same database.

Options
-------
--workers N      parallel Tesseract processes (default: CPU count)
--no-ocr         skip Tesseract entirely (minutes -> seconds; tables not parsed,
                 table pages keep their poor embedded text)
--ocr-all        re-OCR every page, not only the bad ones (slow; use if the
                 embedded OCR of a volume is poor throughout)
--force          rebuild documents even if unchanged
--retag          only recompute topic tags (after editing corpus/topics.py)
--skip TEXT      leave out PDFs whose filename contains TEXT, e.g.
                 --skip Supplementary   (repeatable)
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from corpus import db as dbm
from corpus import ocr, pdftext, tables, topics


def short_name(pdf: Path) -> str:
    """Readable, stable label: the filename without its leading number.

    e.g. 'Census of the Punjab, 1881, Denzil Ibbetson, Results, pp 1-421'.
    Use ``--doc Results`` (any part of this label) to filter searches.
    """
    return re.sub(r"^\d+\.\s*", "", pdf.stem)


def tag_para(con, para_id: int, text: str) -> str:
    pairs = topics.topic_terms(text)
    for (topic, term), n in Counter(pairs).items():
        con.execute("INSERT INTO para_topics VALUES (?,?,?,?)", (para_id, topic, term, n))
    return ";".join(sorted({t for t, _ in pairs}))


def store_table_page(con, doc_id: int, page: int, res: dict, layer_text: str) -> int:
    """Store every OCR'd row and cell of one page. Nothing is dropped.

    Rows are flagged instead: 'watermark' (the archive's download stamp),
    'text_line' (no numbers: a heading, caption or prose line), or '' (a data
    row). Use ``WHERE flag=''`` to get data rows only.
    """
    rows = tables.build_rows(res["tsv"])
    title = tables.table_title(res["text"], layer_text)
    # Does this table print thousands with commas? (drives the 'suspect' flag)
    raws = [c.text for r in rows for c in r.cells]
    uses_commas = sum("," in x for x in raws) > 0.1 * max(1, len(raws))
    for r in rows:
        parsed = [(c, *tables.parse_number(c.text, uses_commas)) for c in r.cells]
        n_num = sum(v is not None for _, v, _ in parsed)
        if re.search(r"downloaded by|southasiaarchive", r.raw, re.I):
            flag = "watermark"
        elif n_num == 0:
            flag = "text_line"
        else:
            flag = ""
        tps = ";".join(sorted(topics.tag(title + " " + r.raw)))
        con.execute("INSERT INTO table_rows VALUES (?,?,?,?,?,?,?,?,?)",
                    (doc_id, page, r.row_no, title, tps, len(r.cells), n_num, flag, r.raw))
        for c, val, q in parsed:
            con.execute("INSERT INTO table_cells VALUES (?,?,?,?,?,?,?,?)",
                        (doc_id, page, r.row_no, c.col_no, c.text, val, q, c.conf))
    return len(rows)


def store_paras(con, doc_id: int, text: str, page: int, chapter=None) -> int:
    paras, _ = pdftext.split_paragraphs(text, page, chapter)
    for para in paras:
        c = con.execute("INSERT INTO paras(doc_id,page,section_no,chapter,text) VALUES (?,?,?,?,?)",
                        (doc_id, para.page, para.section_no, para.chapter, para.text))
        con.execute("UPDATE paras SET topics=? WHERE para_id=?", (tag_para(con, c.lastrowid, para.text), c.lastrowid))
    return len(paras)


def done_report(done: int, total: int, t1: float) -> None:
    if done % 10 == 0 or done == total:
        el = time.time() - t1
        print(f"    OCR {done}/{total} pages  ({el:.0f}s, ~{el/done*(total-done):.0f}s left)")


def build_doc(con, pdf: Path, short: str, args) -> None:
    key = ocr.file_key(str(pdf))
    row = con.execute("SELECT doc_id, file_key FROM docs WHERE filename=?", (pdf.name,)).fetchone()
    if row and row["file_key"] == key and not args.force:
        print(f"  = unchanged, skipped: {short}")
        return
    if row:
        dbm.delete_doc(con, row["doc_id"])
        con.execute("DELETE FROM docs WHERE doc_id=?", (row["doc_id"],))

    t0 = time.time()
    layer = pdftext.extract_pages(str(pdf))
    cur = con.execute("INSERT INTO docs(filename, short, path, n_pages, file_key) VALUES (?,?,?,?,?)",
                      (pdf.name, short, str(pdf), len(layer), key))
    doc_id = cur.lastrowid

    to_ocr, mixed, chapter = [], set(), None
    n_paras = 0
    for i, raw in enumerate(layer, start=1):
        if i == 1 and pdftext.is_cover_sheet(raw):
            con.execute("INSERT INTO pages VALUES (?,?,?,?,?,?,?)", (doc_id, i, "cover", "pdf-layer", 0, "", raw))
            continue
        text = pdftext.clean(raw)
        q = pdftext.quality(text)
        if (q.needs_ocr or args.ocr_all) and not args.no_ocr:
            to_ocr.append(i)
            continue
        kind = "table" if q.digit_ratio > 0.20 else "prose"
        con.execute("INSERT INTO pages VALUES (?,?,?,?,?,?,?)", (doc_id, i, kind, "pdf-layer", 0, text, raw))
        if kind == "prose":
            paras, chapter = pdftext.split_paragraphs(text, i, chapter)
            for p in paras:
                c = con.execute("INSERT INTO paras(doc_id,page,section_no,chapter,text) VALUES (?,?,?,?,?)",
                                (doc_id, p.page, p.section_no, p.chapter, p.text))
                con.execute("UPDATE paras SET topics=? WHERE para_id=?", (tag_para(con, c.lastrowid, p.text), c.lastrowid))
                n_paras += 1
            # Prose page with an embedded table: keep the prose AND OCR the table.
            if not args.no_ocr and pdftext.has_table_block(raw):
                mixed.add(i)
        else:
            n_paras += store_paras(con, doc_id, pdftext.prose_lines(text), i)
    print(f"  text layer: {len(layer)} pages, {n_paras} paragraphs in {time.time()-t0:.1f}s; "
          f"{len(to_ocr)} pages need OCR, {len(mixed)} prose pages with embedded tables")
    to_ocr += sorted(mixed)

    if to_ocr:
        t1 = time.time()
        cache = os.path.join(os.path.dirname(os.path.abspath(args.db)), "ocr_cache")
        done = n_rows = 0
        for res in ocr.ocr_pages(str(pdf), to_ocr, cache, args.workers):
            done += 1
            p = res["page"]
            if "error" in res:
                print(f"    ! page {p}: {res['error']}", file=sys.stderr)
                continue
            if p in mixed:
                # Prose already stored from the text layer; add the table only.
                n = store_table_page(con, doc_id, p, res, pdftext.clean(layer[p - 1]))
                # Keep the Tesseract text too (raw_text gets both versions).
                con.execute("UPDATE pages SET raw_text = raw_text || ? WHERE doc_id=? AND page=?",
                            ("\n\n[tesseract OCR of this page]\n" + res["text"], doc_id, p))
                if n:
                    con.execute("UPDATE pages SET kind='prose+table', rotation=? WHERE doc_id=? AND page=?",
                                (res["rotation"], doc_id, p))
                n_rows += n
                done_report(done, len(to_ocr), t1)
                con.commit()
                continue
            text = pdftext.clean(res["text"])
            kind = "table" if pdftext.quality(text).digit_ratio > 0.20 else "prose"
            page_text = text
            if kind == "table":
                # Headings printed upright above a sideways table are lost when the
                # page is rotated for OCR; the PDF's own text layer still has them.
                layer_words = pdftext.prose_lines(pdftext.clean(layer[p - 1])).strip()
                if layer_words:
                    page_text = text + "\n\n[headings from PDF text layer]\n" + layer_words
            # raw_text keeps BOTH the untouched Tesseract output and the PDF's
            # original text layer, so nothing from either source is lost.
            raw_both = res["text"] + "\n\n[original PDF text layer]\n" + layer[p - 1]
            con.execute("INSERT INTO pages VALUES (?,?,?,?,?,?,?)",
                        (doc_id, p, kind, "tesseract", res["rotation"], page_text, raw_both))
            if kind == "table":
                n_rows += store_table_page(con, doc_id, p, res, pdftext.clean(layer[p - 1]))
                # Captions, headings and footnotes on table pages are kept as prose too.
                store_paras(con, doc_id, pdftext.prose_lines(text), p)
            else:
                store_paras(con, doc_id, text, p)
            done_report(done, len(to_ocr), t1)
            con.commit()
        print(f"  OCR done: {n_rows} table rows in {time.time()-t1:.0f}s")
    con.commit()


def _version(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True)
        return (r.stdout or r.stderr).strip().splitlines()[0]
    except Exception:
        return "not found"


def record_build_info(con, args, pdfs) -> None:
    """Provenance: what built this database, when, from which files, how."""
    now = datetime.now().isoformat(timespec="seconds")
    info = {
        "python": sys.version.split()[0],
        "tesseract": _version(["tesseract", "--version"]),
        "pdftotext": _version(["pdftotext", "-v"]),
        "ocr_version": str(ocr.OCR_VERSION),
        "settings": " ".join(sys.argv[1:]),
        "inputs": " ; ".join(str(p) for p in pdfs),
    }
    con.executemany("INSERT INTO build_info VALUES (?,?,?)", [(now, k, v) for k, v in info.items()])


def retag(con) -> None:
    con.execute("DELETE FROM para_topics")
    for r in con.execute("SELECT para_id, text FROM paras").fetchall():
        con.execute("UPDATE paras SET topics=? WHERE para_id=?", (tag_para(con, r["para_id"], r["text"]), r["para_id"]))
    for r in con.execute("SELECT doc_id, page, row_no, title, raw FROM table_rows").fetchall():
        tps = ";".join(sorted(topics.tag((r["title"] or "") + " " + r["raw"])))
        con.execute("UPDATE table_rows SET topics=? WHERE doc_id=? AND page=? AND row_no=?",
                    (tps, r["doc_id"], r["page"], r["row_no"]))
    con.commit()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf_dirs", nargs="*", help="folders (searched recursively) or individual PDFs")
    ap.add_argument("--db", default="census.db")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--no-ocr", action="store_true")
    ap.add_argument("--ocr-all", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--retag", action="store_true")
    ap.add_argument("--skip", action="append", default=[], metavar="TEXT",
                    help="skip PDFs whose filename contains TEXT (repeatable), e.g. --skip Supplementary")
    args = ap.parse_args()

    con = dbm.connect(args.db)
    if args.retag:
        retag(con)
        dbm.rebuild_fts(con)
        con.commit()
        print("re-tagged.")
        return
    if not args.pdf_dirs:
        ap.error("give at least one PDF folder")

    pdfs: list[Path] = []
    for d in args.pdf_dirs:
        p = Path(d)
        pdfs += [p] if p.suffix.lower() == ".pdf" else sorted(p.rglob("*.pdf"))
    if args.skip:
        pdfs = [p for p in pdfs if not any(k.lower() in p.name.lower() for k in args.skip)]
    names = {p: short_name(p) for p in pdfs}

    record_build_info(con, args, pdfs)
    t0 = time.time()
    for pdf in pdfs:
        print(f"* {names[pdf]}")
        build_doc(con, pdf, names[pdf], args)
    print("building full-text indexes ...")
    dbm.rebuild_fts(con)
    con.commit()
    con.execute("PRAGMA optimize")
    n = {t: con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
         for t in ("docs", "pages", "paras", "table_rows", "table_cells")}
    print(f"done in {time.time()-t0:.0f}s -> {args.db}: {n}")


if __name__ == "__main__":
    main()
