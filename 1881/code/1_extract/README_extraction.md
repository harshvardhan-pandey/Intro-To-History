# Census corpus: searchable text, topic extracts, and tables

Turns scanned census volumes (e.g. *Census of the Punjab, 1881*, Denzil
Ibbetson) into one **SQLite database** you can search in milliseconds:

* **every page's text**, cleaned, with page numbers
* **paragraphs tagged by topic**: health, climate/environment, occupation,
  caste/tribe, diet/food, belief/healing, family/birth, state infrastructure,
  hill region (Kangra, Kulu, Lahul, Spiti, Simla, Chamba, Mandi, …)
* **statistical tables** re-OCR'd into rows and cells with parsed numbers
  (best effort, see "Tables" below)
* **exports**: one Markdown and one CSV file per topic for close reading and
  coding, CSVs per table page, term-frequency CSV, full text per volume

Built for the project *How was the health of the population of the
North-Western Himalayas affected during the late colonial and early
post-colonial periods?* It works on any folder of scanned PDFs, so the 1961
village survey monographs and other census years can go into the same database.

---

## 1. Install (once)

Ubuntu / Debian:

```bash
sudo apt install poppler-utils tesseract-ocr     # pdftotext, pdftoppm, tesseract
pip install -r requirements.txt                  # just Pillow
```

macOS: `brew install poppler tesseract && pip install -r requirements.txt`

Python 3.9+ is required. SQLite comes with Python.

## 2. Quickest route: one command

```bash
./run_all.sh "/path/to/Punjab 1881, Denzil Ibbetson"
```

This stores **all prose and all tables** in `census.db`, then writes
`exports/`. That includes a prose + tables bundle for every topic, e.g.
`exports/topic_health/all_in_one.md`. Steps 3–5 below explain the parts.

**What gets stored:**

| page type | prose stored as paragraphs? | table stored as rows/cells? |
|---|---|---|
| prose page | yes | — |
| prose page with an embedded table (`kind = prose+table`) | yes | yes (rows with ≥ 2 numbers) |
| table page (`kind = table`) | captions, headings and footnotes: yes | yes |

Every page's full text is also stored in `pages` and searchable with `--pages`.

## 3. Build the database

```bash
cd census_corpus
python build_corpus.py "/path/to/Punjab 1881, Denzil Ibbetson"
```

To leave the Supplementary Tables volume out (its OCR is the slowest and
noisiest part):

```bash
python build_corpus.py "/path/to/Punjab 1881, Denzil Ibbetson" --skip Supplementary
```

To add more volumes later, run the same command with their folders. Unchanged
PDFs are skipped, and OCR results are cached in `ocr_cache/`:

```bash
python build_corpus.py "/path/to/Village Surveys 1961" "/path/to/Punjab 1891"
```

**Speed.** Prose pages already carry an OCR text layer, so they are read with
`pdftotext`, at about 1 second per 400-page volume. Only pages whose text layer
is unusable (mainly sideways tables) are re-OCR'd with Tesseract, in parallel
across all CPU cores, at roughly 5–8 s per page per core.

| option | effect |
|---|---|
| `--no-ocr` | no Tesseract at all. The whole Punjab set builds in seconds; tables are not parsed. |
| `--skip TEXT` | leave out PDFs whose filename contains TEXT (repeatable) |
| `--workers N` | number of parallel OCR processes (default: all cores) |
| `--ocr-all` | re-OCR every page (use only for a volume with bad OCR throughout) |
| `--force` | rebuild volumes even if they haven't changed |
| `--retag` | recompute topic tags after editing `corpus/topics.py` (takes seconds) |
| `--db FILE` | database path (default `census.db`) |

## 4. Search

```bash
python search.py cholera                                   # = search.py text cholera
python search.py "small-pox OR vaccination" --topic health
python search.py "goitre NEAR/10 water"                    # within 10 words
python search.py "infanticid*" --doc Results               # prefix; one volume only
python search.py dispensary --topic hill_region --full     # whole paragraphs
python search.py holera --fuzzy                            # substring, survives OCR damage
python search.py Kanet --csv kanet.csv                     # save hits
python search.py leprosy --open 1                          # open hit #1's PDF page
python search.py "death-rate" --pages                      # search whole pages, incl. tables
python search.py fever --in-order                          # page order, not relevance
```

Each hit shows the volume, PDF page, Ibbetson's paragraph number (§) where
printed, the chapter, and the topics of that paragraph.

**Query syntax:** words are ANDed; you can also use `OR`, `NOT`, `"exact phrase"`,
`prefix*` and `NEAR/n`. Hyphenated words work as typed. Stemming is on, so
`fevers` also finds `fever`. Accents are ignored, so `Kangra` also finds `Kángra`.

**Topics** (`--topic`, repeatable, ANDed): `health`, `climate_environment`,
`occupation`, `caste_tribe`, `diet_food`, `belief_healing`, `family_birth`,
`state_infrastructure`, `hill_region`.

```bash
python search.py text blind --topic health --topic hill_region   # both topics
```

### Tables

```bash
python search.py tables Kangra                       # rows mentioning Kangra
python search.py tables Kulu "death"                 # row or caption contains both
python search.py tables --topic health               # rows/captions tagged health
python search.py tables --doc Supplementary --page 4 --grid               # as columns
python search.py tables --doc Supplementary --page 4 --csv p4.csv --numeric
python search.py tables Kulu --data-only             # hide heading/text lines & watermark
python search.py text Kangra --pages --full --raw    # see the untouched OCR text
```

### Frequency analysis

```bash
python search.py freq --topic health                 # top terms, with paragraph/page counts
python search.py freq --topic caste_tribe --by-doc
python search.py freq --csv freq.csv
```

### Raw SQL

```bash
python search.py sql "SELECT doc, page, section_no, text FROM v_paras
                      WHERE topics LIKE '%health%' AND topics LIKE '%hill_region%'"
```

Or from Python or pandas:

```python
import sqlite3, pandas as pd
con = sqlite3.connect("census.db")
df = pd.read_sql("SELECT * FROM v_paras WHERE topics LIKE '%caste_tribe%'", con)
cells = pd.read_sql("SELECT * FROM table_cells WHERE quality='ok'", con)
```

You can also open `census.db` in **DB Browser for SQLite** (a free GUI) to
browse it like a spreadsheet.

## 5. Export for reading and coding

```bash
python export.py            # writes ./exports/
```

```
exports/
  topics/health.md            every health paragraph, grouped by volume and page
  topics/health.csv           same, with empty `code` and `notes` columns for coding
  topics/…                    one pair per topic
  tables/<volume>_p0004.csv   one grid CSV per OCR'd table page
  tables/_all_cells.csv       every cell: raw text, parsed value, quality flag
  frequencies.csv             topic × term × volume counts
  full_text/<volume>.txt      cleaned text with page markers
  raw_text/<volume>.txt       untouched text with page markers
  data/*.csv                  plain-CSV copy of every database table
```

**Everything on one topic, prose and tables together:**

```bash
python export.py --topic health                     # -> exports/topic_health/
python export.py --topic health --topic caste_tribe
```

```
exports/topic_health/
  all_in_one.md        health paragraphs + health table pages, in page order
  paragraphs.csv/.md   the prose, with code/notes columns
  table_rows.csv       all rows of matching table pages (row_matches = 1 if the row itself mentions health)
  tables/*.csv         each matching table page as a grid
```

A table page counts as a health table if its caption or any row mentions a
health term (death-rates, infirmities, blind, leprosy, …).

For systematic coding (for example *traditional* vs *state-introduced*
practices), open `topics/health.csv` or `topics/belief_healing.csv` in a
spreadsheet and fill in the `code` column.

## 6. How it works

```
run_all.sh             one command: build + exports + topic bundles + retable + clean_text
retable.py             CLI: grid-based table re-extraction (ruling lines + per-column OCR)
clean_text.py          CLI: light paragraph cleanup (clean / lowercase / quality bins)
tidy_tables.py         CLI: tidy table CSVs (gibberish, noise columns, headings) -> *_tidy/
build_corpus.py        CLI: builds/updates the database
search.py              CLI: text / tables / freq / open / sql
export.py              CLI: topic Markdown+CSV, table CSVs, frequencies, full text
corpus/
  pdftext.py           pdftotext extraction, page classification, cleaning, paragraphs
  preprocessing.py     OCR fix-ups for text (ligatures, "T h e"→"The", "tbe"→"the",
                       Panjab misreads, scan noise) and light image cleanup before OCR
  ocr.py               page rendering, orientation detection, parallel Tesseract, cache
  tables.py            first-pass tables: Tesseract word boxes → rows, cells; number parsing
  table_grid.py        better tables: ruling lines + gutters → per-column OCR → grid; cell cleaning
  topics.py            topic lexicons (edit these!) and the tagger
  db.py                SQLite schema, full-text indexes, views
```

**Page classification.** A page is re-OCR'd if its text layer is almost empty,
more than 20% digits (a table), or under 55% real-looking words. After OCR,
pages with more than 20% digits are stored as tables and the rest as prose.

**Orientation.** Many tables are printed sideways, and some have an upright
header above a sideways body. Tesseract's own orientation detector gave
inconsistent answers on these scans, so `ocr.py` test-OCRs a small crop from
the middle of the page at 0°, 90° (and 270° if needed) and keeps the
orientation that gives the most confident words and numbers.

**Paragraphs** carry the PDF page, the printed paragraph number (Ibbetson
numbers his paragraphs, e.g. "§412"), and the current chapter heading.

**Topics** are regular-expression stems in `corpus/topics.py`. They are kept
short and permissive because of OCR noise and colonial spelling variants. Add
terms (for example local deity names, crop names, or caste names from the 1961
surveys), then run `python build_corpus.py --retag`.

### Database tables

| table / view | contents |
|---|---|
| `docs` | one row per PDF (`short` is the label used in output and `--doc`) |
| `pages` | cleaned `text` + untouched `raw_text`, `kind` (prose / prose+table / table / cover), `source`, rotation |
| `build_info` | provenance: build time, tool versions, settings, input files |
| `paras` / `v_paras` | paragraphs with page, section_no, chapter, topics |
| `para_topics` | (para_id, topic, term, n): long format for frequency work |
| `table_rows` / `v_table_rows` | one row per OCR'd table line: caption, topics, `flag`, `n_numeric`, raw text |
| `table_cells` | row_no, col_no, raw, numeric `value`, `quality`, OCR `conf` |
| `paras_fts`, `paras_tri`, `pages_fts` | full-text indexes (word, trigram, whole page) |

## 7. Post-processing: better tables and cleaner text

Both steps run automatically in `run_all.sh`. On an existing build, run them
on their own:

```bash
python3 retable.py        # ~10-15 s per table page per core, CPU only, cached
python3 clean_text.py     # seconds
```

### `retable.py`: grid-based tables (`exports/tables_v2/`, `topic_*/tables_v2/`)

The first-pass tables OCR the whole page at once and guess the columns, which
fails on these dense tables. `retable.py` (code in `corpus/table_grid.py`)
instead:

1. finds the **printed ruling lines** with OpenCV and erases them,
2. OCRs **each column strip separately**, re-reading numeric columns with
   Tesseract restricted to `0123456789,.-`,
3. builds rows from the **printed line bands** in the image,
4. splits a ruled column at its blank gutters when it holds several figures
   per line; pages with no ruling lines use gutters only.

Per page you get `<doc>_pNNNN.csv` (cleaned cells) and `_raw.csv` (untouched
OCR). `_all_cells.csv` lists every cell with `raw`, `clean`, `value`,
`suggested` and `flag`:

| flag | meaning |
|---|---|
| `ok` | a clean number exactly as printed |
| `repaired_format` | only stray symbols or a `.`-for-`,` were fixed |
| `suspect` | check against the page: e.g. a missing comma (`suggested` gives both readings, "4,315,435 or 431,435"), or two figures in one cell |
| `text` / `empty` | labels / nothing |

On the test pages, simple ruled tables (e.g. tahsil areas) come out nearly
row-for-row correct, and the death-rate tables become readable district
rows. Very tightly printed lines can still slip by one row. Pages where no
column structure is found keep only the first-pass table. The original
`table_rows` / `table_cells` are not changed, and the new cells are in the
`grid_cells` table.

### `clean_text.py`: light paragraph cleanup

Writes new files and leaves the originals as they are:

* `clean`: dot leaders, `|` rules, stray symbols and symbol-only tokens
  removed; quotes normalised; spacing tidied.
* `lower`: `clean` lowercased, accents and punctuation removed (for word
  counts and NLP). Also in `exports/full_text_lower/`.
* Each paragraph is sorted into **prose** (`*_clean.md`), **lists/contents
  pages** (`*_clean_lists.md`: a high share of numbers) or **low OCR
  quality** (`*_clean_lowquality.md`). All three are kept.
  `paragraphs_clean.csv` has every paragraph with original, clean, lower,
  bin and scores, plus `code` and `notes` columns.
* Tune with `--min-quality` (default 0.6) and `--max-numeric` (default 0.25).

### `tidy_tables.py`: tidy the table CSVs (`*_tidy/` folders)

```bash
python3 tidy_tables.py          # seconds
```

For every table folder (`tables/`, `tables_v2/`, and those inside `topic_*/`)
this writes a `<folder>_tidy/` copy where:

* OCR specks (`ae.`, `Ay`, `|`, `oo`, …) are removed from cells, and stray
  text is removed from columns of figures;
* noise columns (page margin, scan dirt) are dropped;
* column headings above the figures are merged into the CSV header
  (`c6 Females. Both sexes Males`), with printed column numbers in brackets;
* titles and notes that were strung across many columns are joined into one
  cell (`row_type = title`);
* the archive's "Downloaded by …" stamp and empty rows are removed.

Every removal is logged in `exports/tidy_log.csv` (file, row, column, text,
reason), and the original CSVs are untouched. Original column numbers are kept
in the header names, so each cell can be traced back. Use
`--min-col-density` to make column dropping stricter or looser.

## 8. Data cleaning and storage principles

The rule is **more data, even if noisy, rather than less data through a wrong
deletion.**

* **The original is never overwritten.** `pages.raw_text` holds the untouched
  text of every page. For re-OCR'd pages that means *both* the Tesseract output
  and the PDF's original text layer. Cleaned text sits next to it in
  `pages.text`. Page search (`--pages`) matches either, so a bad cleaning step
  can't hide a hit. `exports/raw_text/` has the untouched text as plain files.
* **Cleaning is conservative** (`corpus/preprocessing.py`). It only fixes
  things that are unambiguous: ligatures and curly quotes, letter-spaced
  display type ("T h e" → "The"), a short list of misreadings that can never
  be real words ("tbe", "wbich"), and Panjab misreads. Historical spellings are
  never "modernised". Image cleanup before OCR is a light contrast stretch and
  despeckle.
* **Nothing is filtered out; it is flagged.** Every paragraph is kept however
  short. Table rows that look like headings or prose get `flag = 'text_line'`,
  and the archive's download stamp gets `flag = 'watermark'`. They stay in the
  database. Use `--data-only` or `WHERE flag = ''` when you want data rows only.
  Number repairs are recorded in `table_cells.quality`, and the raw cell text
  is always kept.
* **Provenance.** Every row carries its source PDF and page. `build_info`
  records when the database was built, with which Tesseract/pdftotext/Python
  versions and settings, from which files.
* **Open formats.** The database is SQLite, a single file readable for
  decades. `python export.py` also writes `exports/data/*.csv`, a plain-CSV
  copy of every table, so the data doesn't depend on this code.
* **Re-runnable.** Results are a deterministic function of the PDFs + code. If
  you change cleaning rules or topic lists, rebuild (`--force`; cached OCR
  makes this take seconds) rather than hand-editing the database. Keep your
  own coding (the `code`/`notes` columns) in the exported CSVs, outside the
  database, so a rebuild never touches it.

## 9. Caveats

* **The OCR is imperfect.** Always cite from the page image. `search.py … --open N`
  opens the PDF at the right page (evince, okular, or zathura; otherwise it
  prints the page number).
* **Tables are best effort.** Dense tables with many columns (birthplace,
  migration) come out noisy, and column alignment can drift. Check every cell's
  `quality` flag before using a number:
  `ok` parsed cleanly · `corrected` OCR characters were repaired (O→0, S→5 …) ·
  `suspect` a long digit run where a comma was probably read as a digit ·
  `text` not a number. The full `raw` line of each row is always kept. For
  figures you will quote, check them against the page.
* Page numbers are **PDF page numbers**, not the printed page numbers.
* Page 1 of each archive PDF is the South Asia Archive licence sheet and is
  skipped.
