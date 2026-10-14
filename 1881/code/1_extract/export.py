#!/usr/bin/env python3
"""
Export the corpus to plain files for reading, coding, and spreadsheets.

    python export.py [--db census.db] [--out exports]

Produces
--------
exports/
  topics/<topic>.md        every paragraph tagged with that topic, grouped by
                           volume and page, matched terms listed — for close
                           reading (health.md, climate_environment.md,
                           occupation.md, caste_tribe.md, diet_food.md, ...)
  topics/<topic>.csv       same, one row per paragraph (doc, page, section,
                           chapter, matched terms, text) + empty 'code' and
                           'notes' columns for systematic coding
                           (e.g. traditional vs state-introduced practice)
  tables/<doc>_p<page>.csv one CSV per OCR'd table page (row x column grid,
                           raw OCR text, caption in the first line)
  tables/_all_cells.csv    every table cell in long format with parsed number,
                           quality flag and OCR confidence
  frequencies.csv          topic, term, document, occurrences, paragraphs, pages
  full_text/<doc>.txt      cleaned text of every page, with page markers
  raw_text/<doc>.txt       UNTOUCHED extracted/OCR text of every page
  data/<table>.csv         plain CSV copy of every database table (docs, pages,
                           paras, table_rows, table_cells, build_info, ...):
                           an open, software-independent archival copy

Topic bundles (prose + tables together)
---------------------------------------
    python export.py --topic health [--topic caste_tribe ...]

writes exports/topic_<name>/ containing
  all_in_one.md            every matching paragraph AND every matching table
                           page, interleaved in volume/page order
  paragraphs.csv / .md     the prose (with empty code/notes columns)
  table_rows.csv           every row of every matching table page, with a
                           'row_matches' flag for rows that mention the topic
  tables/<doc>_pNNNN.csv   each matching table page as a row x column grid
A table page matches if its caption, any of its rows, or its page text
mentions the topic.
"""

from __future__ import annotations

import argparse
import csv
import re
import sqlite3
from pathlib import Path

from corpus.topics import TOPICS, tag


def slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_")[:80]


def write_grid(con, doc_id: int, short: str, page: int, title: str, folder: Path) -> bool:
    """Write one table page as a row x column CSV grid."""
    cells = con.execute("SELECT row_no, col_no, raw FROM table_cells WHERE doc_id=? AND page=?",
                        (doc_id, page)).fetchall()
    if not cells:
        return False
    ncols = max(c["col_no"] for c in cells) + 1
    grid: dict[int, list[str]] = {}
    for c in cells:
        row = grid.setdefault(c["row_no"], [""] * ncols)
        row[c["col_no"]] = (row[c["col_no"]] + " " + c["raw"]).strip()
    with open(folder / f"{slug(short)}_p{page:04d}.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow([f"# {short} p.{page}: {title or ''}"])
        w.writerow(["row_no"] + [f"c{k}" for k in range(ncols)])
        for rn in sorted(grid):
            w.writerow([rn] + grid[rn])
    return True


def export_topic(con, topic: str, out: Path) -> None:
    """Prose + tables for one topic, in one folder."""
    d = out / f"topic_{topic}"
    (d / "tables").mkdir(parents=True, exist_ok=True)
    like = f"%;{topic};%"
    paras = con.execute(
        """SELECT p.doc_id, d.short, p.page, p.section_no, p.chapter, p.text
           FROM paras p JOIN docs d USING (doc_id)
           WHERE ';' || p.topics || ';' LIKE ? ORDER BY p.doc_id, p.page, p.para_id""", (like,)).fetchall()
    # A table page matches if its caption, any row, or its full page text
    # mentions the topic (captions are sometimes garbled by OCR).
    tpages = []
    for t in con.execute("""SELECT DISTINCT r.doc_id, d.short, r.page, r.title, pg.text
                            FROM table_rows r JOIN docs d USING (doc_id)
                            JOIN pages pg ON pg.doc_id=r.doc_id AND pg.page=r.page
                            ORDER BY r.doc_id, r.page""").fetchall():
        rows_hit = con.execute("SELECT 1 FROM table_rows WHERE doc_id=? AND page=? AND ';' || topics || ';' LIKE ? "
                               "LIMIT 1", (t["doc_id"], t["page"], like)).fetchone()
        if rows_hit or topic in tag((t["title"] or "") + " " + (t["text"] or "")):
            tpages.append(t)
    with open(d / "paragraphs.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["doc", "page", "section_no", "chapter", "terms", "text", "code", "notes"])
        for r in paras:
            w.writerow([r["short"], r["page"], r["section_no"], r["chapter"],
                        ", ".join(tag(r["text"]).get(topic, [])), r["text"], "", ""])

    with open(d / "table_rows.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["doc", "page", "row_no", "title", "row_matches", "flag", "n_numeric", "raw"])
        for t in tpages:
            for r in con.execute("SELECT row_no, title, topics, flag, n_numeric, raw FROM table_rows "
                                 "WHERE doc_id=? AND page=? ORDER BY row_no", (t["doc_id"], t["page"])):
                w.writerow([t["short"], t["page"], r["row_no"], r["title"],
                            int(topic in (r["topics"] or "").split(";")), r["flag"], r["n_numeric"], r["raw"]])
            write_grid(con, t["doc_id"], t["short"], t["page"], t["title"], d / "tables")

    # Interleave prose and tables in reading order.
    items = [((r["doc_id"], r["page"], 0), "para", r) for r in paras] + \
            [((t["doc_id"], t["page"], 1), "table", t) for t in tpages]
    items.sort(key=lambda x: x[0])
    with open(d / "paragraphs.md", "w", encoding="utf-8") as pm, \
         open(d / "all_in_one.md", "w", encoding="utf-8") as fh:
        hdr = f"# {topic}: {len(paras)} paragraphs, {len(tpages)} table pages\n"
        fh.write(hdr)
        pm.write(f"# {topic}: {len(paras)} paragraphs\n")
        last = None
        for _, kind, r in items:
            if r["short"] != last:
                last = r["short"]
                fh.write(f"\n## {last}\n")
                pm.write(f"\n## {last}\n")
            if kind == "para":
                terms = ", ".join(tag(r["text"]).get(topic, []))
                sec = f" §{r['section_no']}" if r["section_no"] else ""
                block = f"\n**p.{r['page']}{sec}** (_{terms}_)\n\n{r['text']}\n"
                fh.write(block)
                pm.write(block)
            else:
                fh.write(f"\n**p.{r['page']} [TABLE]** {r['title'] or ''}  "
                         f"(grid: tables/{slug(r['short'])}_p{r['page']:04d}.csv)\n\n```\n")
                for row in con.execute("SELECT raw FROM table_rows WHERE doc_id=? AND page=? ORDER BY row_no",
                                       (r["doc_id"], r["page"])):
                    fh.write(row["raw"] + "\n")
                fh.write("```\n")
    print(f"topic_{topic}/: {len(paras)} paragraphs, {len(tpages)} table pages")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="census.db")
    ap.add_argument("--out", default="exports")
    ap.add_argument("--topic", action="append", choices=list(TOPICS),
                    help="export a prose+tables bundle for this topic only (repeatable)")
    args = ap.parse_args()

    con = sqlite3.connect(args.db)
    con.row_factory = sqlite3.Row
    out = Path(args.out)
    if args.topic:
        for t in args.topic:
            export_topic(con, t, out)
        return
    for sub in ("topics", "tables", "full_text", "raw_text", "data"):
        (out / sub).mkdir(parents=True, exist_ok=True)

    # ---- topic files ------------------------------------------------------
    for topic in TOPICS:
        rows = con.execute(
            """SELECT d.short, p.page, p.section_no, p.chapter, p.text
               FROM paras p JOIN docs d USING (doc_id)
               WHERE ';' || p.topics || ';' LIKE ?
               ORDER BY p.doc_id, p.page, p.para_id""", (f"%;{topic};%",)).fetchall()
        with open(out / "topics" / f"{topic}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["doc", "page", "section_no", "chapter", "terms", "text", "code", "notes"])
            for r in rows:
                w.writerow([r["short"], r["page"], r["section_no"], r["chapter"],
                            ", ".join(tag(r["text"]).get(topic, [])), r["text"], "", ""])
        with open(out / "topics" / f"{topic}.md", "w", encoding="utf-8") as fh:
            fh.write(f"# {topic} — {len(rows)} paragraphs\n")
            last_doc = None
            for r in rows:
                if r["short"] != last_doc:
                    last_doc = r["short"]
                    fh.write(f"\n## {last_doc}\n")
                terms = ", ".join(tag(r["text"]).get(topic, []))
                sec = f" §{r['section_no']}" if r["section_no"] else ""
                fh.write(f"\n**p.{r['page']}{sec}** — _{terms}_\n\n{r['text']}\n")
        print(f"topics/{topic}: {len(rows)} paragraphs")

    # ---- tables -----------------------------------------------------------
    pages = con.execute("""SELECT DISTINCT r.doc_id, d.short, r.page, r.title
                           FROM table_rows r JOIN docs d USING (doc_id)
                           ORDER BY r.doc_id, r.page""").fetchall()
    for pg in pages:
        write_grid(con, pg["doc_id"], pg["short"], pg["page"], pg["title"], out / "tables")
    with open(out / "tables" / "_all_cells.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["doc", "page", "row_no", "col_no", "raw", "value", "quality", "conf"])
        for r in con.execute("""SELECT d.short, c.page, c.row_no, c.col_no, c.raw, c.value, c.quality, c.conf
                                FROM table_cells c JOIN docs d USING (doc_id)
                                ORDER BY c.doc_id, c.page, c.row_no, c.col_no"""):
            w.writerow(tuple(r))
    print(f"tables: {len(pages)} pages")

    # ---- frequencies ------------------------------------------------------
    with open(out / "frequencies.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["topic", "term", "doc", "occurrences", "paragraphs", "pages"])
        for r in con.execute("""SELECT t.topic, t.term, d.short, SUM(t.n), COUNT(DISTINCT p.para_id),
                                       COUNT(DISTINCT p.page)
                                FROM para_topics t JOIN paras p USING (para_id) JOIN docs d USING (doc_id)
                                GROUP BY t.topic, t.term, d.short ORDER BY t.topic, SUM(t.n) DESC"""):
            w.writerow(tuple(r))

    # ---- full text --------------------------------------------------------
    for d in con.execute("SELECT doc_id, short FROM docs").fetchall():
        with open(out / "full_text" / f"{slug(d['short'])}.txt", "w", encoding="utf-8") as fh:
            for p in con.execute("SELECT page, kind, source, text FROM pages WHERE doc_id=? ORDER BY page",
                                 (d["doc_id"],)):
                fh.write(f"\n\n===== page {p['page']} [{p['kind']}, {p['source']}] =====\n{p['text']}")
        with open(out / "raw_text" / f"{slug(d['short'])}.txt", "w", encoding="utf-8") as fh:
            for p in con.execute("SELECT page, source, raw_text FROM pages WHERE doc_id=? ORDER BY page",
                                 (d["doc_id"],)):
                fh.write(f"\n\n===== page {p['page']} [{p['source']}, untouched] =====\n{p['raw_text'] or ''}")

    # ---- plain-CSV archival copy of every table -----------------------------
    for (name,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' "
                               "AND name NOT LIKE '%fts%' AND name NOT LIKE '%tri%' "
                               "AND name NOT LIKE 'sqlite_%'").fetchall():
        cur = con.execute(f"SELECT * FROM {name}")
        with open(out / "data" / f"{name}.csv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow([c[0] for c in cur.description])
            w.writerows(cur)
    print(f"done -> {out}/")


if __name__ == "__main__":
    main()
