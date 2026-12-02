#!/usr/bin/env bash
# Reproduce the 1931 working files. Run from repo root: bash 1931/code/extract_1931.sh
# Needs python3 + pdftotext/pdftoppm (poppler). No tesseract needed (see handoff.md).
set -e
OUT=/tmp/c31; mkdir -p "$OUT/pages"
python3 -c "import zipfile;zipfile.ZipFile('1931 census.zip').extractall('$OUT')"
PDF="$OUT/1931 census/1931punjabpart1.pdf"      # has an OCR text layer (404 pdf pages)
pdftotext "$PDF" "$OUT/full.txt"
python3 - <<P
t=open('$OUT/full.txt').read().split('\f')
for i,p in enumerate(t): open('$OUT/pages/%03d.txt'%(i+1),'w').write(p)
print(len(t),'pages written to $OUT/pages (file number = PDF page; printed page = PDF page - 20)')
P
# Tables are only reliable as images (text layer scrambles columns):
pdftoppm -r 110 -f 225 -l 226 -png "$PDF" "$OUT/infirm_table"   # Subsidiary Table I (printed pp. 205-206)
