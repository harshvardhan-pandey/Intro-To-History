#!/usr/bin/env python3
"""
03 - Keyword-in-context (KWIC) concordance for close reading and coding.

    python 03_kwic.py --year 1881        (run 01 first)

For every mention of a health-related concept (diseases, infirmities, vital
events, famine, state medicine, healers, deities, beliefs, diet), writes the
sentence it occurs in, with the keyword separated out (left | KEYWORD | right),
the citation (volume, page, Ibbetson's section number, chapter), the places
named in the same sentence and section, and a code:

  code_auto    from config/concepts.csv: 'traditional' (hakim, vaid, dai,
               deota, Sitala, charms, exorcism ...), 'state' (dispensary,
               vaccination, sanitation, registration ...), or 'neutral'
               (diseases, diet: things to describe, not practices)
  code_manual  EMPTY: fill this in while reading (e.g. correct a wrong
               auto-code, or code a 'neutral' line as a practice)

Outputs (outputs/<year>/):
  kwic_health.csv          one row per mention (open in a spreadsheet, sort, code)
  kwic_health.md           the same as readable concordance lines, by category
  coding_summary.csv       traditional vs state mentions by context (hill /
                           mixed / plains / no place) and by chapter
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from common import base_args, find_all, fold, load_concepts, load_places, out_dir, read_csv, write_csv

HEALTH_CATS = {"disease", "infirmity", "vital", "shock", "state_medicine", "healer", "deity", "belief", "diet"}
SENT_SPLIT = re.compile(r"(?<=[.;!?])\s+(?=[A-Z\"'(])")


def sentences(text: str) -> list[str]:
    return [s.strip() for s in SENT_SPLIT.split(text) if s.strip()]


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    secs = read_csv(out / "sections.csv")
    concepts = [c for c in load_concepts() if c["category"] in HEALTH_CATS]
    cmap = {c["concept_id"]: c for c in concepts}
    places = load_places()
    pmap = {p["place_id"]: p for p in places}

    rows = []
    for s in secs:
        for si, sent in enumerate(sentences(s["text"])):
            hits = find_all(concepts, sent, "concept_id")
            if not hits:
                continue
            sent_places = sorted({pid for pid, _, _ in find_all(places, sent, "place_id")})
            folded = fold(sent)
            for cid, matched, off in hits:
                c = cmap[cid]
                left = sent[max(0, off - 90):off]
                kw = sent[off:off + len(matched)]
                right = sent[off + len(matched):off + len(matched) + 90]
                rows.append({
                    "year": args.year, "doc": s["doc"], "page": s["page_first"]
                    if s["page_first"] == s["page_last"] else f"{s['page_first']}-{s['page_last']}",
                    "section": s["section"], "chapter": s["chapter"], "context": s["context"],
                    "concept": cid, "category": c["category"], "code_auto": c["code"], "code_manual": "",
                    "left": left, "keyword": kw, "right": right,
                    "places_in_sentence": ";".join(sent_places),
                    "hill_in_sentence": int(any(pmap[p]["region"] == "hill" for p in sent_places)),
                    "places_in_section": s["places"], "sentence": sent, "section_id": s["section_id"],
                    "sentence_no": si,
                })
    write_csv(out / "kwic_health.csv", rows)

    # readable concordance, grouped by category -> concept
    by = defaultdict(list)
    for r in rows:
        by[(r["category"], r["concept"])].append(r)
    with open(out / "kwic_health.md", "w", encoding="utf-8") as fh:
        fh.write(f"# Census {args.year}: health-related concordance ({len(rows)} lines)\n\n"
                 "Format: `left context **KEYWORD** right context` (volume p. page §section) "
                 "[places named in the sentence]\n")
        for (cat, cid) in sorted(by):
            rs = by[(cat, cid)]
            fh.write(f"\n## {cat} / {cmap[cid]['label']} ({len(rs)}; code: {cmap[cid]['code']})\n\n")
            for r in rs:
                sec = f" §{r['section']}" if r["section"] else ""
                pl = f" [{r['places_in_sentence']}]" if r["places_in_sentence"] else ""
                fh.write(f"- …{r['left'][-70:]} **{r['keyword']}** {r['right'][:70]}… "
                         f"({r['doc']} p.{r['page']}{sec}){pl}\n")

    # coding summary: traditional vs state, by context and by chapter
    summ = []
    for dim in ("context", "chapter"):
        cnt = Counter((r[dim], r["code_auto"]) for r in rows)
        for key in sorted({r[dim] for r in rows}):
            t, st, n = cnt[(key, "traditional")], cnt[(key, "state")], cnt[(key, "neutral")]
            summ.append({"dimension": dim, "value": key, "traditional": t, "state": st,
                         "neutral (disease/diet)": n,
                         "state_share_of_practices": round(st / (t + st), 2) if (t + st) else ""})
    # sentence-level hill flag (more precise than section context)
    cnt = Counter((r["hill_in_sentence"], r["code_auto"]) for r in rows)
    for h in (1, 0):
        t, st = cnt[(h, "traditional")], cnt[(h, "state")]
        summ.append({"dimension": "hill place in same sentence", "value": "yes" if h else "no",
                     "traditional": t, "state": st, "neutral (disease/diet)": cnt[(h, "neutral")],
                     "state_share_of_practices": round(st / (t + st), 2) if (t + st) else ""})
    write_csv(out / "coding_summary.csv", summ)
    print(f"{len(rows)} KWIC lines; codes: {dict(Counter(r['code_auto'] for r in rows))}")


if __name__ == "__main__":
    main()
