# Village Survey of Kalath (Kandaghat Tahsil, Simla District), Census of India 1961 - extraction for health, births, deaths, weather, jobs, migration, lifestyle

Source: Census of India 1961, Village Survey Monographs of Punjab, Part VI No. 43, Vol. XIII, "Kalath" (129-page scan with a hidden OCR text layer). Kalath was in Punjab's Simla District in 1961 and is now in Himachal Pradesh. A very small village: 8 households (4 Rajput, 3 Ramdasi, 1 Brahman), 51 persons at the January 1963 survey. This replaces the earlier automatic extraction of this file.

## How it was done
- **Full text read.** Every body page (16-94) was read in full. The pages are two-column; each page was split at its column gutter using word coordinates.
- **Tables read from page images.** The survey's statistical tables (1-21) sit in an appendix on pages 106-116, and bar charts of the same data on pages 96-103.
- This survey has no chapter on the village by chapters of the Himachal type; its five chapters are The Village, The People and Their Material Equipment, Economy, Social and Cultural Life, and Conclusion.

## Folders
- `chapters/` - 5 markdown files. Raw OCR, so recognition errors remain. Photograph, house-plan and ornament-drawing pages (listed in each chapter's header) have no readable text and are left out. Tables not converted stay verbatim in `text` blocks.
- `tables/` - 23 CSV files.
- `source_pages/` - original scanned pages as PDFs (tables, charts and in-text statements not converted, and the pages behind the CSVs); see `INDEX.csv`. Page numbers are PDF page numbers of the scan.

## Chapters selected, and why
| Chapter | PDF pages | Topics matched |
|---|---|---|
| 1 The Village | 16-23 | weather (climate, rainfall 1953-62), physical aspects, flora/fauna, size, houses, communications, markets |
| 2 The People and Their Material Equipment | 24-53 | ethnic composition, houses and building cost, dress, ornaments, household goods, food, birth, marriage and death customs |
| 3 Economy | 54-78 | jobs: land, agriculture, labour, livestock, marketing, indebtedness, co-operation, change in livelihood |
| 4 Social and Cultural Life | 80-93 | age and sex, births and deaths, migration, marital status, diseases, education, family, leisure, fairs, religion, panchayat, family planning |
| 5 Conclusion | 94 | summary |

Not selected: front matter, the survey photographs and charts (data from the charts is in the tables), the glossary (pages 118-126).

## Tables extracted (CSV)
Rainfall summary 1953-62; caste and gotra; households by size and caste; settlement history; use of ornaments; toilet and washing soap; furniture; consumer goods; staple food; share-croppers; workers and non-workers by age; workers by occupation (main and subsidiary); non-workers by activity; change in land ownership; livestock by caste and 1961-63; indebtedness by cause, source and caste; marital status; literacy; Ayurvedic dispensary cases 1961-62 and outpatients 1959-62; births and deaths 1958-62 (from the text).

Every table with totals was checked against them; all rows add up as printed.

## Flags
- The text says five males are literate; the literacy table (Table 17) shows 4 males and 1 female (a girl aged 5-9). The CSV follows the table.
- Births and deaths come from the text (five years, 1958-62) and are not matched to individual causes.
- The 1951-census population (16) and households (5) are in the text only.

## NOT extracted
Land utilisation statements (bighas, 1904-62) and shamlat ownership, crop-area and produce statements, family-planning attitude tables 18-21, and the bar charts. Original pages are in `source_pages/`. Rainfall by month is not tabulated in this survey.
