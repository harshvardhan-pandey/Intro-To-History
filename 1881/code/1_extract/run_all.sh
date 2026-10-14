#!/usr/bin/env bash
# One command: build everything (all prose + all tables) and export it.
#
#   ./run_all.sh "/path/to/Punjab 1881, Denzil Ibbetson" [more folders...]
#
# Produces census.db (searchable) and exports/ (topic files, table CSVs,
# full text, plus prose+tables bundles for every topic in exports/topic_*/).
# Re-running is fast: unchanged PDFs are skipped and OCR is cached.
set -euo pipefail
cd "$(dirname "$0")"

if [ $# -eq 0 ]; then
  echo "usage: $0 PDF_FOLDER [PDF_FOLDER ...]" >&2
  exit 1
fi

for tool in pdftotext pdftoppm tesseract; do
  command -v "$tool" >/dev/null || { echo "missing $tool: sudo apt install poppler-utils tesseract-ocr" >&2; exit 1; }
done
python3 -c "import PIL, cv2, numpy" 2>/dev/null || pip install -r requirements.txt

python3 build_corpus.py "$@"                 # all prose + all tables, every CPU core
python3 export.py                            # per-topic files, all table CSVs, full text
TOPICS=$(python3 -c "from corpus.topics import TOPICS; print(' '.join('--topic '+t for t in TOPICS))")
python3 export.py $TOPICS                    # prose+tables bundle per topic
python3 retable.py                           # better tables: ruling-line grid OCR -> exports/tables_v2, topic_*/tables_v2
python3 clean_text.py                        # cleaned / lowercased paragraphs -> *_clean.md, *_clean.csv
python3 tidy_tables.py                       # tidy table CSVs: gibberish, noise columns, split headings -> *_tidy/

echo
echo "Done. Try:  python3 search.py cholera"
echo "Health prose (cleaned):  exports/topic_health/paragraphs_clean.md"
echo "Health tables (tidied):  exports/topic_health/tables_v2_tidy/"
