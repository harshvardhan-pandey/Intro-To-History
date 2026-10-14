# Village Survey of Chaupal (Chaupal Tehsil, Mahasu District, Himachal Pradesh), Census of India 1961 - extraction for health, births, deaths, weather, jobs, migration, lifestyle

Source: Census of India 1961, Village Survey Monograph Part VI No. 25 (Vol. XX), "Chaupal" (134-page scan with a hidden OCR text layer). A study of the tehsil headquarters village of Chaupal: 80 households, 310 persons (August 1964). This replaces the earlier automatic extraction of this file.

## How it was done
- **Full text read.** Every body page (pages 11-89) was read in full. The pages are two-column; each page was split at its column gutter using word coordinates, and tables are separated from the prose.
- **Tables read from page images** (including the landscape pages, rotated upright) and checked against printed totals and the text.
- Chapter boundaries follow the survey's own chapters. Printed page = PDF page minus 10.

## Folders
- `chapters/` - 5 markdown files. Raw OCR, so recognition errors remain; tables not converted stay verbatim in `text` blocks. Landscape table pages have no readable OCR and are left out of the text (listed in each chapter's header).
- `tables/` - 19 CSV files.
- `source_pages/` - original scanned pages as PDFs for tables not converted and for the pages behind the weather and education CSVs (see `INDEX.csv`). Page numbers are PDF page numbers of the scan.

## Chapters selected, and why
| Chapter | PDF pages | Topics matched |
|---|---|---|
| 1 The Village | 11-17 | weather (climate, snowfall, rainfall and temperature tables), physical aspects, water sources, flora/fauna, history, temples and public institutions |
| 2 The People and Their Material Equipment | 19-37 | castes, migration of families, houses, furniture, dress, ornaments, fuel, utensils, food and drink, birth, marriage and death customs |
| 3 Economy | 39-64 | jobs: workers, land, agriculture, horticulture, livestock, crafts, trade, prices, indebtedness, income and expenditure |
| 4 Social and Cultural Life | 65-87 | population, births and deaths, marital status, education, immigration, leisure and beliefs, family structure, panchayat, co-operatives, health and family planning, local remedies, festivals and fairs, community development |
| 5 Conclusion | 89 | tehsil headquarters without a motor road; apple growing |

Not selected: the appendices (pages 91 onward: extracts from a travel journal, a dialect study, publication list), blank and photograph pages.

## Tables extracted (CSV)
Temperature 1955-62 (maximum and minimum by month); monthly rainfall (rainy days and amount, nine yearly columns); caste-wise households and population; population 1951/1961/1964; age groups and sex ratio; household size; marital status; births 1959-63; deaths 1959-63 (12 entries with age and cause); workers and non-workers by age; workers by occupation (11 groups); non-workers by activity; land utilisation 1951-64; livestock by caste; crafts; debts by cause and caste; households by monthly income and caste; literacy and education by age group; high-school students by caste group.

## Flags and source inconsistencies (also in each CSV's `note` column)
- Rainfall: the table prints no year labels and no units, so the nine columns are numbered in printed order. Temperature units are not printed either.
- Temperature: July 1959 is blank in the source; the December row was read from OCR only.
- 1951 and 1961 census counts: the 1951 female count is 87 in one table and 85 in the sex-ratio table; 1961 persons is 384 (412 in the other table).
- Workers table prints 175 males / 135 females, against 176 / 134 in the caste and household tables.
- Land utilisation: three years (1951-52, 1952-53, 1954-55) do not add up as printed.
- Livestock: Koli oxen (4 households owning, 1 animal) is inconsistent; one column heading is blank in the source.
- Education: the 60-and-over population is printed 10 although the male and female cells add to 15.
- One death entry's sex (20-7-1959, a 3-year-old) was set from the register totals (4 males, 8 females).

## NOT extracted
Household rooms and furniture, food-habit tables (sugar, tea, meals, individual family diets), the land-possession table, kharif and rabi crop-area statements, reciprocal-aid, price-of-land and nautor tables, the caste-wise expenditure tables, the co-operative society accounts, family-planning attitude tables, and the community-development block statistics. Original pages are in `source_pages/`.
