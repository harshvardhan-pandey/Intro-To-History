# Handoff — History Project: Interpretation

**Question:** health of the North-Western Himalayas (Simla/Mahasu), late colonial to early post-colonial. Years: 1881, 1931, 1961.
**Report:** `main.tex` at repo root (compiled copy: `History_Project__Interpretation__Copy_.pdf`, older). Keep text dense, no filler. **Current target: ~3,000 words body** (was 1,400); `main.tex` body is ~2,990 words.
**`original.tex` (repo root) must NEVER be edited.** It is the user's baseline; compare with `diff <(tr -d '\r' < original.tex) <(tr -d '\r' < main.tex)`. Keep edits to `main.tex` minimal relative to it.
This file lives in `1931/` (moved from repo root at the user's request); run commands from the repo root.

## Status
- 1881: done (`1881/`, README explains code and findings). 1961: done in report (data in `1961/`).
- 1931: **analysis done** from `1931 census.zip` Report Part I only, and written into `main.tex`: Section 2 paragraphs (disease profile, infrastructure, caste), four 1931 paragraphs in the Mentalités section (concealment and stigma, Guga shrines and water, leprosy campaign, administrators' outlook), one Conclusion sentence.
- Mentalités source passages: printed pp. 195-201, 196 footnote (oil against heat), 372 (leprosy survey), 373 (depressed classes), 198 (polyandry suspicion). The "rats" label for congenital idiots is read from garbled OCR (PDF p. 215); verify on the page image.
- Key data: `1931/analysis/key_table_infirmities_1931.csv`; page evidence: `1931/analysis/evidence_1931.md`.

## Rules from the user
- `main.tex` holds the report's LaTeX. Edit it **only with the edit tool, never with scripts**, and change the old text minimally.
- 1931 text is already in `main.tex`, woven into the existing thematic paragraphs of Section 2 (no per-year sections, since 1881 and 1961 have none), plus an intro clause and a final "Conclusion" section. `1931/report_addition_instructions.md` is the older standalone draft with page cites; page cites are kept out of the report, which has none. It has not been compiled (no LaTeX installed here), so check it in your editor.

## How to reproduce 1931 files
`bash 1931/code/extract_1931.sh` from repo root (needs poppler; unzips to /tmp/c31). Use `1931punjabpart1.pdf` (has text layer). Text layer scrambles tables: read tables from page images. Printed page = PDF page - 20.

## Open items / ideas
- Zip lacks Imperial Tables (Part II): no district caste (Chamar/Lohar) or cause-of-death data for Simla/Kangra. Mention as limitation; do not invent.
- Second zip PDF is a non-OCR scan (duplicate); OCR would need tesseract (not installed).
- Pages 5, 8, 25, 27, 226, 308, 309, 373 only spot-read; verify before final.
- Unused material: village-size arbitrariness (pp. 89, 97), Mandi hydro-electric scheme immigration, 1918 influenza effects.
- If over word budget, trim existing Section 2 (stilt houses, maize sentence) rather than 1931 text.
