# Village Survey of Basal (Solon Tehsil, Mahasu District, Himachal Pradesh), Census of India 1961 - extraction for health, births, deaths, weather, jobs, migration, lifestyle

Source: Census of India 1961, Village Survey Monograph, Part VI No. 19, Vol. XX, "Basal" (116-page scan with a hidden OCR layer). A narrative study of one village (119 households, 626 persons) with 11 chapters and about 30 small numbered tables. The pages are two-column, so each page was cropped into columns and read left then right. The OCR of the tables is poor, so tables were read from page images and checked arithmetically.

## Folders
- `chapters/` - 10 markdown files (one per selected chapter). Tables not converted to CSV stay verbatim in `text` blocks.
- `tables/` - 8 CSV files.
- `source_pages/` - original scanned pages as PDFs for tables that could not be converted, plus the rainfall table page (see `INDEX.csv`). Page numbers are PDF page numbers of the scan, not printed numbers.

## Chapters selected, and why
| Chapter | PDF pages | Topics matched |
|---|---|---|
| 1 The Village | 13-18 | weather and physical aspects (rainfall, soil, flora/fauna), water, history |
| 2 The People | 19-32 | population, castes, migration/settlement history, lifestyle (houses, fuel, furniture, dress, utensils, food) |
| 3 Birth, Marriage and Death Customs | 33-41 | births, deaths, marriage customs |
| 4 Social and Cultural Life | 42-50 | lifestyle (temples, fairs, festivals, beliefs, games) |
| 5 Kariala and Folk Songs | 51-54 | lifestyle (folk drama and songs) |
| 6 Education | 55-56 | lifestyle/literacy |
| 7 Medical | 57-58 | health (diseases, medical care, hospital, family planning) |
| 8 Economy | 59-65 | jobs (income, expenditure, workers and non-workers, shop keeping, gharats, honey) |
| 9 Agriculture | 66-78 | jobs (holdings, crops, irrigation, tools, forests, animal husbandry) |
| 10 Village Crafts | 79-82 | jobs (spinning, weaving, basketry, carpentry, shoe making, pottery, blacksmithy) |

Not selected: Chapter 11 (Community Development and Panchayat), the appendices (glossary, kinship terms, geology of Mahasu) and the photographs.

## Tables extracted (CSV) and checks
- Normal rainfall and rainy days by month (Table I): the 12 months sum to the printed annual totals (1,614.4 mm; 69.2 rainy days).
- Caste composition (IV), household size (VI), age and marital status (XIII), literacy and education by age group (XIV), workers and non-workers by age (XX), workers by main occupation and age (XXI), non-workers by type and age (XXII): all columns add up to the printed totals.
- Repairs (flagged in the CSVs): Turi in Table IV read as 7 persons / 4 females from the page image so totals add up; Table XIV males with primary education set to 15 (image read 16) so that rows and columns add up. The Table IV household column adds to 118 against a printed 119 (source inconsistency, kept as printed).
- This rainfall table is the Solon station normal. It shows January 165.1 mm; the Mahasu handbook CSV had 65.1 and has been corrected (see that ZIP).

## NOT extracted
- Household furniture and utensils, food, the household-by-household occupation list, expenditure, indebtedness, land holding, crop and calendar tables, jinswar statements, tool lists and cost-of-production forms: OCR scrambled or sparse grids. Original pages are in `source_pages/`; the text remains in the chapter markdown.
