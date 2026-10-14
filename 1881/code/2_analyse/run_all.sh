#!/usr/bin/env bash
# Run the whole analysis for one census year.
#   ./run_all.sh <exports/data folder> <exports/tables_v2_tidy folder> <year>
# e.g. ./run_all.sh "../census_corpus (2)/exports/data" "../census_corpus (2)/exports/tables_v2_tidy" 1881
set -euo pipefail
cd "$(dirname "$0")"
DATA=${1:-../census_corpus/exports/data}
TABLES=${2:-../census_corpus/exports/tables_v2_tidy}
YEAR=${3:-1881}
for s in 01_passages 02_frequencies 03_kwic 04_cooccurrence 05_tables 06_place_profiles 07_evidence 08_coverage 09_infirmities 10_key_tables 11_chapters; do
  echo "== $s"
  python3 "$s.py" --data "$DATA" --tables "$TABLES" --year "$YEAR"
done
echo "Outputs in outputs/$YEAR/  (start with outputs/$YEAR/place_profiles.md and evidence_*.md)"
