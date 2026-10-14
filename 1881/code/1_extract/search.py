#!/usr/bin/env python3
"""
Search the census corpus (built by build_corpus.py). All queries hit SQLite
full-text indexes, so they return in milliseconds even over thousands of pages.

Commands
--------
text    keyword search over paragraphs (default command)
tables  search table rows, show them as a grid, export to CSV
freq    term frequencies per topic / document (for frequency analysis)
open    open a PDF at a page in your PDF viewer
sql     run any SQL against the database

Examples
--------
  python search.py text cholera
  python search.py text "small-pox OR vaccination" --topic health --doc Results
  python search.py text "goitre NEAR/10 water"              # within 10 words
  python search.py text "infanticid*"                        # prefix match
  python search.py text holera --fuzzy                       # substring / OCR-damaged
  python search.py text dispensary --topic hill_region --full
  python search.py text "Kanet" --csv kanet_hits.csv
  python search.py text leprosy --open 1                     # open hit #1's page

  python search.py tables Kangra                             # rows mentioning Kangra
  python search.py tables --topic health                     # rows/captions on health
  python search.py tables --page 5 --doc Supplementary --grid --csv tahsils.csv
  python search.py tables Kulu --data-only                   # skip heading/text lines
  python search.py text Kangra --pages --full --raw          # untouched OCR text

  python search.py freq --topic health                       # top health terms
  python search.py freq --topic caste_tribe --by-doc

  python search.py sql "SELECT doc, page, raw FROM v_table_rows WHERE raw LIKE '%Kulu%'"

Query syntax (text)
-------------------
Plain words are ANDed. Use OR, NOT, "exact phrases", prefix*, NEAR/n.
Hyphenated words ("small-pox", "death-rate") are handled automatically.
Stemming is on: "fevers" also finds "fever", "cultivators" finds "cultivator".
"""

from __future__ import annotations

import argparse
import csv
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import textwrap
import unicodedata

USE_COLOR = sys.stdout.isatty() and os.name != "nt"
HL_ON, HL_OFF = ("\033[1;33m", "\033[0m") if USE_COLOR else ("[", "]")
DIM, RST = ("\033[2m", "\033[0m") if USE_COLOR else ("", "")


def connect(path: str) -> sqlite3.Connection:
    if not os.path.exists(path):
        sys.exit(f"database not found: {path}  (run build_corpus.py first)")
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    # fold(x): lower-case + strip diacritics, so "Kangra" matches OCR'd "Kángra"
    # and Ibbetson's "Jálandhar". (FTS text search already does this itself.)
    con.create_function("fold", 1, fold, deterministic=True)
    return con


def fold(s):
    if s is None:
        return None
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).lower()


_OPS = {"AND", "OR", "NOT"}


def fts_query(q: str) -> str:
    """Make user input safe for FTS5: quote tokens containing punctuation."""
    out = []
    for tok in re.findall(r'"[^"]*"|\(|\)|[^\s()]+', q):
        if tok.startswith('"') or tok in ("(", ")") or tok in _OPS or tok.startswith("NEAR"):
            out.append(tok)
        elif tok.endswith("*") and re.fullmatch(r"\w+\*", tok):
            out.append(tok)
        elif re.fullmatch(r"\w+", tok):
            out.append(tok)
        else:
            out.append('"' + tok.replace('"', "") + '"')
    return " ".join(out)


def doc_filter(args, alias="d"):
    sql, params = "", []
    if args.doc:
        sql += f" AND {alias}.short LIKE ?"
        params.append(f"%{args.doc}%")
    return sql, params


def topic_filter(args, col):
    sql, params = "", []
    for t in args.topic or []:
        sql += f" AND {col} LIKE ?"
        params.append(f"%{t}%")
    return sql, params


# ---------------------------------------------------------------------------
# text
# ---------------------------------------------------------------------------

def cmd_text(con, args):
    q = " ".join(args.query)
    if args.pages:
        index, join, idcol = "pages_fts", "JOIN pages p ON p.doc_id=f.doc_id AND p.page=f.page", None
    else:
        index = "paras_tri" if args.fuzzy else "paras_fts"
    match = q.replace('"', "") if args.fuzzy else fts_query(q)
    if args.fuzzy and len(match) < 3:
        sys.exit("--fuzzy needs at least 3 characters")
    if args.fuzzy:
        match = '"' + match + '"'

    dsql, dpar = doc_filter(args)
    if args.pages:
        sql = f"""SELECT d.short, f.page, NULL AS section_no, NULL AS chapter, p.kind AS topics,
                         snippet(pages_fts, -1, ?, ?, ' … ', ?) AS snip,
                         CASE WHEN ? THEN f.raw_text ELSE f.text END AS text, d.path
                  FROM pages_fts f JOIN docs d ON d.doc_id=f.doc_id
                  JOIN pages p ON p.doc_id=f.doc_id AND p.page=f.page
                  WHERE pages_fts MATCH ? {dsql}
                  ORDER BY bm25(pages_fts) LIMIT ?"""
        params = [HL_ON, HL_OFF, args.words, int(args.raw), match, *dpar, args.limit]
    else:
        tsql, tpar = topic_filter(args, "p.topics")
        order = "p.doc_id, p.page" if args.in_order else f"bm25({index})"
        sql = f"""SELECT d.short, p.page, p.section_no, p.chapter, p.topics,
                         snippet({index}, 0, ?, ?, ' … ', ?) AS snip, p.text, d.path
                  FROM {index} JOIN paras p ON p.para_id={index}.rowid
                  JOIN docs d ON d.doc_id=p.doc_id
                  WHERE {index} MATCH ? {dsql} {tsql}
                  ORDER BY {order} LIMIT ?"""
        params = [HL_ON, HL_OFF, args.words, match, *dpar, *tpar, args.limit]

    try:
        rows = con.execute(sql, params).fetchall()
    except sqlite3.OperationalError as e:
        sys.exit(f"query error: {e}\n(FTS query was: {match})")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["doc", "page", "section_no", "chapter", "topics", "text"])
            for r in rows:
                w.writerow([r["short"], r["page"], r["section_no"], r["chapter"], r["topics"], r["text"]])
        print(f"{len(rows)} hits written to {args.csv}")

    if args.open:
        r = rows[args.open - 1]
        return open_pdf(r["path"], r["page"])

    width = min(shutil.get_terminal_size((110, 20)).columns, 140)
    for i, r in enumerate(rows, 1):
        loc = f"p.{r['page']}" + (f" §{r['section_no']}" if r["section_no"] else "")
        print(f"{HL_ON if USE_COLOR else ''}#{i}{RST if USE_COLOR else ''} {r['short']} · {loc}"
              f"  {DIM}{r['chapter'] or ''}  [{r['topics'] or ''}]{RST}")
        body = r["text"] if args.full else r["snip"]
        if args.full and USE_COLOR:
            for term in re.findall(r"\w+", q):
                if term.upper() not in _OPS:
                    body = re.sub(rf"(?i)\b({re.escape(term)}\w*)", HL_ON + r"\1" + HL_OFF, body)
        print(textwrap.indent(textwrap.fill(" ".join(body.split()), width - 4), "    "))
        print()
    print(f"{DIM}{len(rows)} hit(s){' (limit reached — use --limit)' if len(rows) == args.limit else ''}{RST}")


# ---------------------------------------------------------------------------
# tables
# ---------------------------------------------------------------------------

def cmd_tables(con, args):
    where, params = ["1=1"], []
    if args.query:
        for term in args.query:
            where.append("(fold(r.raw) LIKE ? OR fold(r.title) LIKE ?)")
            params += [f"%{fold(term)}%", f"%{fold(term)}%"]
    dsql, dpar = doc_filter(args)
    tsql, tpar = topic_filter(args, "r.topics")
    if args.data_only:
        where.append("r.flag = ''")
    if args.page:
        where.append("r.page = ?")
        params.append(args.page)
    sql = f"""SELECT d.short, d.doc_id, r.page, r.row_no, r.title, r.raw, d.path
              FROM table_rows r JOIN docs d ON d.doc_id=r.doc_id
              WHERE {' AND '.join(where)} {dsql} {tsql}
              ORDER BY d.doc_id, r.page, r.row_no LIMIT ?"""
    rows = con.execute(sql, [*params, *dpar, *tpar, args.limit]).fetchall()

    if args.grid or args.csv:
        # Pivot cells into a grid (one line per row, one column per col_no).
        grid_rows = []
        for r in rows:
            cells = con.execute("SELECT col_no, raw, value, quality FROM table_cells "
                                "WHERE doc_id=? AND page=? AND row_no=? ORDER BY col_no",
                                (r["doc_id"], r["page"], r["row_no"])).fetchall()
            grid_rows.append((r, {c["col_no"]: c for c in cells}))
        ncols = 1 + max((max(g) for _, g in grid_rows if g), default=0)
        if args.csv:
            with open(args.csv, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(["doc", "page", "row_no", "title"] + [f"c{k}" for k in range(ncols)])
                for r, g in grid_rows:
                    vals = []
                    for k in range(ncols):
                        c = g.get(k)
                        vals.append("" if c is None else
                                    (c["value"] if args.numeric and c["value"] is not None else c["raw"]))
                    w.writerow([r["short"], r["page"], r["row_no"], r["title"]] + vals)
            print(f"{len(grid_rows)} rows x {ncols} cols written to {args.csv}")
        if args.grid:
            for r, g in grid_rows:
                line = " │ ".join((g[k]["raw"] if k in g else "")[:14].rjust(10) for k in range(ncols))
                print(f"p{r['page']:>4} r{r['row_no']:>3} │ {line}")
        return

    last = None
    for r in rows:
        if (r["short"], r["page"]) != last:
            last = (r["short"], r["page"])
            print(f"\n{HL_ON if USE_COLOR else ''}{r['short']} · p.{r['page']}{RST if USE_COLOR else ''}"
                  f"  {DIM}{r['title'] or ''}{RST}")
        print(f"  r{r['row_no']:>3}  {r['raw']}")
    print(f"\n{DIM}{len(rows)} row(s){RST}")


# ---------------------------------------------------------------------------
# freq
# ---------------------------------------------------------------------------

def cmd_freq(con, args):
    tsql, tpar = "", []
    if args.topic:
        tsql = " AND t.topic IN (%s)" % ",".join("?" * len(args.topic))
        tpar = list(args.topic)
    dsql, dpar = doc_filter(args)
    group = "d.short, t.topic, t.term" if args.by_doc else "t.topic, t.term"
    sel = "d.short AS doc, " if args.by_doc else ""
    sql = f"""SELECT {sel} t.topic, t.term, SUM(t.n) AS n, COUNT(DISTINCT p.para_id) AS paras,
                     COUNT(DISTINCT p.doc_id || '-' || p.page) AS pages
              FROM para_topics t JOIN paras p USING (para_id) JOIN docs d ON d.doc_id=p.doc_id
              WHERE 1=1 {tsql} {dsql}
              GROUP BY {group} ORDER BY {'d.short, ' if args.by_doc else ''}t.topic, n DESC"""
    rows = con.execute(sql, [*tpar, *dpar]).fetchall()
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(rows[0].keys() if rows else [])
            w.writerows([tuple(r) for r in rows])
        print(f"{len(rows)} rows written to {args.csv}")
        return
    shown: dict = {}
    for r in rows:
        key = (r["doc"] if args.by_doc else "", r["topic"])
        shown[key] = shown.get(key, 0) + 1
        if shown[key] == 1:
            print(f"\n== {key[0] + ' · ' if key[0] else ''}{r['topic']}")
        if shown[key] <= args.top:
            print(f"  {r['term']:<22} {r['n']:>6} occurrences  {r['paras']:>5} paras  {r['pages']:>4} pages")


# ---------------------------------------------------------------------------
# open / sql
# ---------------------------------------------------------------------------

def open_pdf(path: str, page: int):
    """Open a PDF at a page with whatever viewer is installed."""
    viewers = [
        (["evince", "-p", str(page), path], "evince"),
        (["okular", "-p", str(page), path], "okular"),
        (["zathura", "-P", str(page), path], "zathura"),
        (["xdg-open", path], "xdg-open"),          # can't jump to a page
        (["open", path], "open"),                  # macOS
    ]
    for cmd, name in viewers:
        if shutil.which(name):
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"opened {os.path.basename(path)} at page {page} with {name}")
            return
    print(f"no PDF viewer found; open manually: {path}  (page {page})")


def cmd_open(con, args):
    r = con.execute("SELECT path FROM docs WHERE short LIKE ?", (f"%{args.doc}%",)).fetchone()
    if not r:
        sys.exit("no such document")
    open_pdf(r["path"], args.page)


def cmd_sql(con, args):
    cur = con.execute(" ".join(args.query))
    rows = cur.fetchall()
    cols = [c[0] for c in cur.description] if cur.description else []
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows([tuple(r) for r in rows])
        print(f"{len(rows)} rows written to {args.csv}")
        return
    print("\t".join(cols))
    for r in rows:
        print("\t".join("" if v is None else str(v) for v in r))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="census.db")
    sub = ap.add_subparsers(dest="cmd")

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--doc", help="filter documents by (part of) their name, e.g. Results")
    common.add_argument("--topic", action="append",
                        help="filter by topic (repeatable = AND): health, climate_environment, occupation, "
                             "caste_tribe, diet_food, belief_healing, family_birth, state_infrastructure, hill_region")
    common.add_argument("--limit", type=int, default=50)
    common.add_argument("--csv", help="write results to this CSV file")

    t = sub.add_parser("text", parents=[common], help="keyword search over paragraphs")
    t.add_argument("query", nargs="+")
    t.add_argument("--fuzzy", action="store_true", help="substring match (OCR-tolerant), via trigram index")
    t.add_argument("--pages", action="store_true", help="search whole pages incl. tables, not paragraphs")
    t.add_argument("--full", action="store_true", help="print the whole paragraph, not a snippet")
    t.add_argument("--in-order", action="store_true", help="sort by document/page instead of relevance")
    t.add_argument("--words", type=int, default=40, help="snippet length in words")
    t.add_argument("--open", type=int, metavar="N", help="open the PDF page of hit N")
    t.add_argument("--raw", action="store_true",
                   help="with --pages --full: print the untouched OCR text instead of the cleaned text")

    tb = sub.add_parser("tables", parents=[common], help="search table rows")
    tb.add_argument("query", nargs="*", help="substrings that must appear in the row or caption")
    tb.add_argument("--page", type=int)
    tb.add_argument("--grid", action="store_true", help="show as aligned columns")
    tb.add_argument("--data-only", action="store_true",
                    help="hide rows flagged as headings/text lines or archive watermark")
    tb.add_argument("--numeric", action="store_true", help="CSV: write parsed numbers instead of raw text")

    f = sub.add_parser("freq", parents=[common], help="term frequencies by topic")
    f.add_argument("--by-doc", action="store_true")
    f.add_argument("--top", type=int, default=25)

    o = sub.add_parser("open", help="open a document at a page")
    o.add_argument("doc")
    o.add_argument("page", type=int)

    s = sub.add_parser("sql", help="run raw SQL")
    s.add_argument("query", nargs="+")
    s.add_argument("--csv")

    argv = sys.argv[1:]
    # `search.py cholera` == `search.py text cholera`
    known = {"text", "tables", "freq", "open", "sql", "-h", "--help"}
    first = next((a for i, a in enumerate(argv) if not a.startswith("-")
                  and (i == 0 or argv[i - 1] != "--db")), None)
    if first and first not in known:
        argv.insert(argv.index(first), "text")
    args = ap.parse_args(argv)
    if not args.cmd:
        ap.print_help()
        return
    con = connect(args.db)
    {"text": cmd_text, "tables": cmd_tables, "freq": cmd_freq,
     "open": cmd_open, "sql": cmd_sql}[args.cmd](con, args)


if __name__ == "__main__":
    main()
