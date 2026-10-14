"""
SQLite schema. One file (default ``census.db``) holds everything; open it with
the ``sqlite3`` CLI, DB Browser for SQLite, pandas (``pd.read_sql``), or the
bundled ``search.py``.

Tables
------
docs          one row per PDF
pages         every page's text, BOTH cleaned (text) and untouched (raw_text),
              from the embedded OCR layer or Tesseract, + how it was obtained
build_info    provenance: build date, tool versions, settings
paras         prose paragraphs with page, numbered section, chapter, and topic tags
para_topics   long format (para_id, topic, term, n) — for frequency analysis
table_rows    every OCR'd table line, with the raw text and the page caption
table_cells   every cell: row/column position, raw text, parsed numeric value,
              quality flag, OCR confidence  ("CSV-like" store for tables)

Full-text indexes (SQLite FTS5)
-------------------------------
paras_fts     word search over paragraphs (Porter stemming: "fevers" ~ "fever")
pages_fts     word search over whole pages (includes table pages; matches
              cleaned OR raw text, so cleaning can never hide a hit)
paras_tri     trigram index over paragraphs: substring / OCR-damaged spellings,
              e.g. "holera" still finds "Cholera" and "Ch0lera"
"""

import sqlite3

SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS docs (
    doc_id    INTEGER PRIMARY KEY,
    filename  TEXT UNIQUE,
    short     TEXT,           -- short label used in search output
    path      TEXT,
    n_pages   INTEGER,
    file_key  TEXT            -- size+mtime hash; unchanged files are skipped
);

CREATE TABLE IF NOT EXISTS pages (
    doc_id    INTEGER,
    page      INTEGER,        -- 1-based PDF page number
    kind      TEXT,           -- 'prose' | 'table' | 'cover'
    source    TEXT,           -- 'pdf-layer' | 'tesseract'
    rotation  INTEGER,        -- degrees rotated before OCR (tesseract pages)
    text      TEXT,           -- cleaned text (preprocessing.fix_text etc.)
    raw_text  TEXT,           -- UNTOUCHED text exactly as extracted/OCR'd
    PRIMARY KEY (doc_id, page)
);

CREATE TABLE IF NOT EXISTS paras (
    para_id    INTEGER PRIMARY KEY,
    doc_id     INTEGER,
    page       INTEGER,
    section_no INTEGER,       -- report paragraph number, if printed
    chapter    TEXT,
    topics     TEXT,          -- ';'-joined topic names
    text       TEXT
);
CREATE INDEX IF NOT EXISTS paras_doc_page ON paras(doc_id, page);

CREATE TABLE IF NOT EXISTS para_topics (
    para_id INTEGER,
    topic   TEXT,
    term    TEXT,
    n       INTEGER
);
CREATE INDEX IF NOT EXISTS para_topics_topic ON para_topics(topic, term);

CREATE TABLE IF NOT EXISTS table_rows (
    doc_id   INTEGER,
    page     INTEGER,
    row_no   INTEGER,
    title    TEXT,            -- best-effort page caption
    topics   TEXT,            -- topics matched in caption + row text
    n_cells  INTEGER,
    n_numeric INTEGER,        -- how many cells parsed as numbers
    flag     TEXT,            -- '' | 'watermark' (archive stamp) | 'text_line'
                              -- (no numbers: heading/prose line). Nothing is dropped;
                              -- filter with WHERE flag='' for data rows only.
    raw      TEXT,            -- cells joined with ' | '
    PRIMARY KEY (doc_id, page, row_no)
);

CREATE TABLE IF NOT EXISTS table_cells (
    doc_id   INTEGER,
    page     INTEGER,
    row_no   INTEGER,
    col_no   INTEGER,
    raw      TEXT,
    value    REAL,            -- NULL if not numeric
    quality  TEXT,            -- ok | corrected | suspect | text
    conf     REAL             -- mean Tesseract word confidence (0-100)
);
CREATE INDEX IF NOT EXISTS cells_pos ON table_cells(doc_id, page, row_no, col_no);

CREATE VIRTUAL TABLE IF NOT EXISTS paras_fts USING fts5(
    text, content='paras', content_rowid='para_id', tokenize='porter unicode61');
CREATE VIRTUAL TABLE IF NOT EXISTS paras_tri USING fts5(
    text, content='paras', content_rowid='para_id', tokenize='trigram');
CREATE VIRTUAL TABLE IF NOT EXISTS pages_fts USING fts5(
    text, raw_text, doc_id UNINDEXED, page UNINDEXED, tokenize='porter unicode61');

-- Provenance: how and when the database was built (tool versions, settings).
CREATE TABLE IF NOT EXISTS build_info (
    built_at  TEXT,
    key       TEXT,
    value     TEXT
);

-- Handy view: table rows with document name, for spreadsheet-style browsing.
CREATE VIEW IF NOT EXISTS v_table_rows AS
    SELECT d.short AS doc, r.page, r.row_no, r.title, r.flag, r.n_numeric, r.raw
    FROM table_rows r JOIN docs d USING (doc_id);

CREATE VIEW IF NOT EXISTS v_paras AS
    SELECT p.para_id, d.short AS doc, p.page, p.section_no, p.chapter, p.topics, p.text
    FROM paras p JOIN docs d USING (doc_id);
"""


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def delete_doc(con: sqlite3.Connection, doc_id: int) -> None:
    """Remove a document's derived rows (used when a PDF changed)."""
    for t in ("pages", "table_rows", "table_cells"):
        con.execute(f"DELETE FROM {t} WHERE doc_id=?", (doc_id,))
    con.execute("DELETE FROM para_topics WHERE para_id IN (SELECT para_id FROM paras WHERE doc_id=?)", (doc_id,))
    con.execute("DELETE FROM paras WHERE doc_id=?", (doc_id,))
    con.execute("DELETE FROM pages_fts WHERE doc_id=?", (doc_id,))


def rebuild_fts(con: sqlite3.Connection) -> None:
    con.execute("INSERT INTO paras_fts(paras_fts) VALUES('rebuild')")
    con.execute("INSERT INTO paras_tri(paras_tri) VALUES('rebuild')")
    con.execute("DELETE FROM pages_fts")
    con.execute("INSERT INTO pages_fts(text, raw_text, doc_id, page) "
                "SELECT text, raw_text, doc_id, page FROM pages")
