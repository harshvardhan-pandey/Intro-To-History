# Village Survey of Chergaon (Rohru Tehsil, Mahasu District, Himachal Pradesh), Census of India 1961 - extraction for health, births, deaths, weather, jobs, migration, lifestyle

Source: Census of India 1961, Village Survey Monograph Part VI No. 16 (Vol. XX), "Chergaon" (139-page scan with a hidden OCR text layer). A study of a Chuhara-valley village on the route to Dodra-Kawar: 68 households, 352 persons (July 1962 survey). This replaces the earlier automatic extraction of this file.

## How it was done
- **Full text read.** Every body page (pages 13-92 and the conclusion on page 123) was read in full. The pages are two-column; each page was split at its column gutter using word coordinates, and tables are separated from the prose.
- **Tables read from page images** and checked against printed totals and the text.
- Printed page = PDF page minus 12. Pages 93-122 are photographs.

## Folders
- `chapters/` - 6 markdown files (the conclusion is split in two because the photograph pages sit in between). Raw OCR, so recognition errors remain; Devanagari songs have no readable OCR and are dropped or garbled. Tables not converted stay verbatim in `text` blocks.
- `tables/` - 23 CSV files.
- `source_pages/` - original scanned pages as PDFs for tables not converted and for pages behind the CSVs (see `INDEX.csv`). Page numbers are PDF page numbers of the scan.

## Chapters selected, and why
| Chapter | PDF pages | Topics matched |
|---|---|---|
| 1 The Village | 13-20 | weather (snowfall, rainfall at Rohru 1953-62), physical aspects, flora/fauna, houses and households, water sources, health centre, market |
| 2 The People, their Culture and Material Equipment | 21-38 | castes and migration, houses, goods, utensils, dress, ornaments, food and drink, birth, marriage and death customs |
| 3 Economy | 39-71 | jobs: land, workers, agriculture, tenancy, livestock, crafts, shops and trade, prices, indebtedness, income and expenditure |
| 4 Social and Cultural Life | 72-91 | population, births and deaths, marital status, education, medical care and diseases, migration, family, women, leisure, songs, festivals, beliefs, panchayat, co-operative, development |
| 5-6 Conclusion | 92, 123 | summary of village life |

Not selected: appendices (kinship terms, Ramayana pieces, shikar and fishing notes, travel-journal extracts, pages 124 onward) and the photograph pages.

## Tables extracted (CSV)
Rainfall at Rohru 1953-62; village area and population; household size; caste-wise population; age and sex; census years and sex ratio; marital status; births and deaths 1957-62; settlement history and origin of migrant households; workers and non-workers by age, by type of activity and by occupation; non-workers by activity; land classification 1951-62; livestock by caste; crafts; indebtedness by income group and by cause; income by caste; literacy and education by age group; households by belief in treatment.

## Flags and source inconsistencies (also in each CSV's `note` column)
- Rainfall: inches up to March 1958 and millimetres from April 1958 (the `unit` column says which); July to December 1962 are not printed. The last digit of June 1962 is blurred.
- The 35-59 population is printed as 97 where males 47 + females 40 = 87.
- Workers by type: the 15-34 household-cultivation males cell reads 24 on the image; 22 makes the row and column add up and agrees with the occupation table, so 22 is used.
- Non-workers: one female cell and the household-duties column are off by one.
- Land classification: two rows are inconsistent (1956-57, 1958-59) and the nehri/barani columns appear swapped from 1957-58.
- Settlement history: one Koli cell is unclear (4 makes the row add up) and the Lohar row adds to 3 against 2 households.
- Education: the matric, graduate, diploma, oriental and other-qualification cells were placed using the age-row totals.
- The income table was read from OCR text and not fully checked on the image; the Sud income per household is computed.

## NOT extracted
Household rooms, furniture and utensil prices; food-habit tables; the full land-utilisation statement (Table 12); land possession; kharif and rabi crop-area statements; implements, pests, calendar, reciprocal aid, land price, nautor and mortgage tables; jewellery and craft cost tables; occupational mobility; income by occupation, caste-wise expenditure and case studies; family structure; panchayat and block development tables. Original pages are in `source_pages/`.
