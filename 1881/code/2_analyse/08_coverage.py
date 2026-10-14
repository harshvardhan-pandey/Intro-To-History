#!/usr/bin/env python3
"""
08 - Coverage audit: which pages of each volume are missing from the corpus,
and which chapters that affects.

    python 08_coverage.py --data <exports/data> --year 1881

Pages can be missing when OCR failed during the build (see the build log), so
every conclusion should be read against this list: an absence of evidence in
a chapter with many missing pages is not evidence of absence.

Outputs (outputs/<year>/): coverage.csv (per volume), coverage_missing_pages.csv
"""

from __future__ import annotations

from collections import Counter

from common import base_args, load_corpus, out_dir, page_chapter, write_csv


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    docs, pages, paras = load_corpus(args.data, args.year)
    rows, miss_rows = [], []
    for doc_id, d in docs.items():
        n = int(d["n_pages"])
        have = {int(p["page"]): p for p in pages if p["doc_id"] == doc_id}
        missing = sorted(set(range(1, n + 1)) - set(have))
        # chapter of a missing page = chapter of the nearest earlier page we have
        chap = {}
        current = d["label"]
        for i in range(1, n + 1):
            if i in have:
                current = page_chapter(have[i]["text"]) or current
            chap[i] = current
        by_chap = Counter(chap[m] for m in missing)
        kinds = Counter(p["kind"] for p in have.values())
        rows.append({"volume": d["label"], "pages_in_pdf": n, "pages_in_corpus": len(have),
                     "missing": len(missing), "pct_complete": round(100 * len(have) / n, 1),
                     "kinds": "; ".join(f"{k} {v}" for k, v in sorted(kinds.items())),
                     "missing_by_chapter": "; ".join(f"{k}: {v}" for k, v in by_chap.most_common())})
        for m in missing:
            miss_rows.append({"volume": d["label"], "page": m, "chapter (approx.)": chap[m]})
    write_csv(out / "coverage.csv", rows)
    write_csv(out / "coverage_missing_pages.csv", miss_rows)
    for r in rows:
        print(f"{r['volume']:<22} {r['pages_in_corpus']}/{r['pages_in_pdf']} pages ({r['pct_complete']}%)"
              + (f"  missing by chapter: {r['missing_by_chapter']}" if r["missing"] else ""))


if __name__ == "__main__":
    main()
