#!/usr/bin/env python3
"""
01 - Build analysis units and find every place / concept mention.

    python 01_passages.py --data <exports/data> --year 1881

Unit of analysis: the SECTION. Ibbetson numbers his paragraphs ("820. One
cause at least of this distribution of insanity ..."); a section is
everything from one number to the next, i.e. one argument or topic. That is
a better unit than a printed page (which cuts arguments in half) or an OCR
paragraph (which is often a fragment). Where no section number can be read,
the page is used. A unit is also split where pages are missing from the
corpus or after 3 pages, so a lost section number cannot merge unrelated text.

Front matter (the Preface volume = title page + table of contents) and the
Rough Vernacular Index are excluded by default (--exclude-docs), because a
contents page names every topic and place without saying anything about them.

Only prose goes in: paragraphs that are mostly figures (numeric share > 0.3)
or tiny fragments are left out of the text analysis (they stay in the tables
analysis, see 05).

Outputs (outputs/<year>/):
  sections.csv   one row per section: doc, chapter, pages, words, regions
                 mentioned, hill_share (share of place mentions that are hill
                 places), context (hill / mixed / plains / no_place),
                 places, concepts, text
  mentions.csv   one row per mention: section, page, kind (place/concept),
                 id, matched text, category, code, region
"""

from __future__ import annotations

from collections import OrderedDict

from common import base_args, find_all, load_concepts, load_corpus, load_places, numeric_share, out_dir, tokens, write_csv


def main():
    ap = base_args(__doc__)
    ap.add_argument("--exclude-docs", default="Preface,Vernacular Index",
                    help="comma-separated volume labels to leave out of the TEXT analysis "
                         "(default: front matter / contents pages and the vernacular word index, "
                         "which only repeat chapter titles)")
    args = ap.parse_args()
    excluded = {x.strip() for x in args.exclude_docs.split(",") if x.strip()}
    out = out_dir(args)
    docs, pages, paras = load_corpus(args.data, args.year)
    places = {p["place_id"]: p for p in load_places()}
    concepts = {c["concept_id"]: c for c in load_concepts()}

    # --- group prose paragraphs into sections --------------------------------
    sections: "OrderedDict[tuple, dict]" = OrderedDict()
    skipped = 0
    chunk, last = 0, None          # split a section at page gaps / after 3 pages
    for r in paras:
        if r["doc_label"] in excluded:
            continue
        txt = r["text"].strip()
        if len(txt) < 40 or numeric_share(txt) > 0.3:
            skipped += 1
            continue
        base = (r["doc_id"], r["section"]) if r["section"] is not None else (r["doc_id"], f"p{r['page']}")
        if last and last[0] == base and (r["page"] - last[1] > 1 or r["page"] - last[2] >= 3):
            chunk += 1             # missing page(s) in between, or very long: new unit
        if not last or last[0] != base:
            last = (base, r["page"], r["page"])
        else:
            last = (base, r["page"], last[2] if r["page"] - last[1] <= 1 and r["page"] - last[2] < 3 else r["page"])
        key = base + (chunk,)
        s = sections.setdefault(key, {"doc_id": r["doc_id"], "doc": r["doc_label"],
                                      "section": r["section"] or "", "chapter": r["chapter_std"],
                                      "page_first": r["page"], "page_last": r["page"], "parts": []})
        s["page_last"] = max(s["page_last"], r["page"])
        s["parts"].append((r["page"], txt))

    sec_rows, men_rows = [], []
    for i, (key, s) in enumerate(sections.items()):
        sid = f"{args.year}-{s['doc']}-{s['section'] or key[1]}-{i}"
        text = " ".join(t for _, t in s["parts"])
        p_hits, c_hits = set(), set()
        region_n = {"hill": 0, "foothill": 0, "plains": 0, "frontier": 0}
        for page, part in s["parts"]:
            for pid, m, off in find_all(list(places.values()), part, "place_id"):
                p_hits.add(pid)
                pl = places[pid]
                region_n[pl["region"]] += 1
                men_rows.append({"section_id": sid, "year": args.year, "doc": s["doc"], "page": page,
                                 "chapter": s["chapter"], "kind": "place", "id": pid, "matched": m,
                                 "category": pl["level"], "code": "", "region": pl["region"]})
            for cid, m, off in find_all(list(concepts.values()), part, "concept_id"):
                c_hits.add(cid)
                c = concepts[cid]
                men_rows.append({"section_id": sid, "year": args.year, "doc": s["doc"], "page": page,
                                 "chapter": s["chapter"], "kind": "concept", "id": cid, "matched": m,
                                 "category": c["category"], "code": c["code"], "region": ""})
        regions = sorted({places[p]["region"] for p in p_hits})
        n_place = sum(region_n.values())
        hill_share = region_n["hill"] / n_place if n_place else 0.0
        sec_rows.append({
            "section_id": sid, "year": args.year, "doc": s["doc"], "section": s["section"],
            "chapter": s["chapter"], "page_first": s["page_first"], "page_last": s["page_last"],
            "n_words": len(text.split()), "n_tokens": len(tokens(text)),
            "regions": ";".join(regions),
            "is_hill": int("hill" in regions),
            "hill_share": round(hill_share, 2),
            # hill      : at least half of the place mentions are hill places
            # mixed     : some hill places, but mostly others (e.g. district lists)
            # plains    : places mentioned, none in the hills
            # no_place  : no place mentioned
            "context": ("no_place" if not n_place else
                        "hill" if hill_share >= 0.5 else
                        "mixed" if hill_share > 0 else "plains"),
            "places": ";".join(sorted(p_hits)), "concepts": ";".join(sorted(c_hits)), "text": text,
        })

    write_csv(out / "sections.csv", sec_rows)
    write_csv(out / "mentions.csv", men_rows)
    from collections import Counter
    ctx = Counter(r["context"] for r in sec_rows)
    print(f"{len(sec_rows)} sections {dict(ctx)}; {len(men_rows)} mentions; "
          f"{skipped} non-prose paragraphs skipped")


if __name__ == "__main__":
    main()
