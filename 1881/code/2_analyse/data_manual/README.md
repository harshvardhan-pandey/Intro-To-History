# Hand-recovered and hand-transcribed data

The files here were not produced by the OCR pipeline. Each row records its
source, and every figure can be checked against the page.

## 1881_recovered_pages.csv

Seven pages of the Results volume (PDF pp. 410, 412, 414, 415, 417, 419, 420:
the infirmities chapter) were missing from the corpus. The archive's PDF has
a damaged cross-reference table (`pdfseparate` reports "Couldn't find trailer
dictionary … Invalid XRef entry"), so the OCR build skipped them.

**How they were recovered:** the pages were cut out with
`pdfseparate -f 410 -l 421` + `pdfunite`, which rebuilds the cross-reference
table. Their text layers were then extracted with `pdftotext`. `common.load_corpus()`
adds them to the corpus automatically. Page 421 is the blank end page of the
volume.

## 1881_infirmities_by_district.csv

Abstracts No. 131 (insane), 134 (blind), 137 (deaf and dumb) and 140
(lepers): number per 10,000 of total population for every district and
state, 1881, with 1868 for comparison. Columns: persons 1881, males
1881/1868, females 1881/1868 (and "deaf only" 1868 for Abstract 137).

**How they were transcribed:** by hand from 300-dpi renders of the page
images. These pages' text layer interleaves the two halves of each table, so
it could not be parsed reliably. The printed "…" is left **blank**. Ibbetson
uses it for "nil / under 0.5", and for 1868 it means the unit was not
enumerated (the Native States).

**Checks** (`09_infirmities.py` re-runs them every time; all pass):
1. the same 58 units appear in all four abstracts;
2. the persons rate lies between the male and female rates (±1 for rounding);
3. each abstract is printed "arranged in order of magnitude", and the
   transcribed persons column never increases down the list.

## 1881_infirmities_by_division_religion.csv

Abstracts No. 132 (insanity), 135 (blindness) and 141 (leprosy): per 10,000
of each religion, by division. These give the **Total Hill States** line.

## Health and treatment series (transcribed from the Results volume)

- `1881_vital_statistics_1862_1880.csv`: Abstract 21. Deaths in thousands from fever, small-pox and cholera, plus the total, for 1867–80. Also death and birth rates, rainfall, wheat and gram prices, and the printed 5-year averages. "…" is left blank. `10_key_tables.py` recomputes every printed average.
- `1881_progress_statistics_1863_1880.csv`: Abstract 20. Dispensaries, patients, roads, railways, schools and scholars, with the printed indices (1868 = 100) recomputed.
- `1881_medical_occupations.csv`: medical occupations as quoted in §759 (baids, oculists, leech-appliers).
- `1881_yearly_health_notes.csv`: the year-by-year health remarks for 1856–80 (epidemics, scarcity), with the page for each.

## What is still missing

The full tables (Tables XIV–XVII, by religion, age and sex for every
district) are in **Appendices A and B** of the 1881 Census. These volumes are
not in the downloaded collection. The abstracts above are Ibbetson's
district-level summaries of those tables.
