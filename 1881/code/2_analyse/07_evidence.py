#!/usr/bin/env python3
"""
07 - Evidence summaries per research theme: the passages to read first.

    python 07_evidence.py --year 1881      (run 01 first)

For each theme of the research proposal, sections are scored by how many
DIFFERENT theme concepts they contain, with a bonus when they are about the
hills (hill_share from 01), and the top passages are written out with full
citations and the matching sentences, keywords in bold. This turns 400+ pages
into a ranked reading list per theme; the ranking is a pointer, not a
judgement, so read around each passage.

Themes (concept categories / ids from config/concepts.csv):
  epidemiology      diseases, infirmities, mortality, famine
  medical_care      state medicine and healers
  mentalites        deities, beliefs, oracles, charms, sacrifice
  diet              foods and intoxicants
  caste_health      castes and polluting / exposing occupations together with
                    health, diet or medicine
  environment       altitude, cold, water, rain, forest + disease
  connectivity      roads, railways, isolation, begar, schools

Outputs (outputs/<year>/): evidence_<theme>.md, evidence_index.csv
"""

from __future__ import annotations

import re

from common import base_args, find_all, load_concepts, out_dir, read_csv, write_csv
from importlib import import_module

sentences = import_module("03_kwic").sentences

THEMES = {
    "epidemiology": ({"disease", "infirmity", "vital", "shock"}, set()),
    "medical_care": ({"state_medicine", "healer"}, {"sitala"}),
    "mentalites": ({"deity", "belief"}, {"oracle", "charm", "ascetic", "midwife"}),
    "diet": ({"diet"}, set()),
    "caste_health": ({"caste"}, {"leatherwork", "scavenging", "smithwork", "meat"}),
    "environment": ({"environment"}, set()),
    "connectivity": ({"connectivity"}, {"begar", "isolation"}),
}
# caste_health and environment require a health/diet concept as well
NEEDS_HEALTH = {"caste_health", "environment", "connectivity"}
HEALTH_CATS = {"disease", "infirmity", "vital", "shock", "state_medicine", "healer", "deity", "belief", "diet"}


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    secs = read_csv(out / "sections.csv")
    concepts = load_concepts()
    cmap = {c["concept_id"]: c for c in concepts}
    index = []
    for theme, (cats, extra) in THEMES.items():
        ids = {c["concept_id"] for c in concepts if c["category"] in cats} | extra
        scored = []
        for s in secs:
            have = set(s["concepts"].split(";")) - {""}
            hit = have & ids
            if not hit:
                continue
            health = {c for c in have if cmap.get(c, {}).get("category") in HEALTH_CATS}
            if theme in NEEDS_HEALTH and not (health - ids):
                continue
            score = len(hit) + (0.5 * len(health - ids) if theme in NEEDS_HEALTH else 0)
            score *= 1 + float(s["hill_share"] or 0)
            scored.append((score, s, hit, health))
        scored.sort(key=lambda x: -x[0])
        with open(out / f"evidence_{theme}.md", "w", encoding="utf-8") as fh:
            fh.write(f"# Census {args.year}: evidence for '{theme}'\n\n"
                     f"{len(scored)} sections touch this theme; the top 20 are listed, ranked by number of "
                     "distinct theme concepts x (1 + share of place mentions that are hill places).\n")
            for rank, (score, s, hit, health) in enumerate(scored[:20], 1):
                sec = f" §{s['section']}" if s["section"] else ""
                pages = s["page_first"] if s["page_first"] == s["page_last"] else f"{s['page_first']}-{s['page_last']}"
                fh.write(f"\n## {rank}. {s['doc']} p.{pages}{sec} ({s['chapter']})\n\n"
                         f"context: **{s['context']}** (hill share {s['hill_share']}); places: "
                         f"{s['places'] or '-'}; concepts: {', '.join(sorted(hit | (health if theme in NEEDS_HEALTH else set())))}\n\n")
                want = [cmap[c] for c in (hit | health) if c in cmap]
                shown = 0
                for sent in sentences(s["text"]):
                    ms = find_all(want, sent, "concept_id")
                    if not ms:
                        continue
                    words = sorted({m for _, m, _ in ms}, key=len, reverse=True)
                    rx = re.compile(r"(?i)\b(" + "|".join(re.escape(w) for w in words) + r")")
                    txt = rx.sub(r"**\1**", sent)
                    fh.write(f"> {txt[:600]}\n>\n")
                    shown += 1
                    if shown >= 5:
                        break
                index.append({"theme": theme, "rank": rank, "doc": s["doc"], "pages": pages,
                              "section": s["section"], "chapter": s["chapter"], "context": s["context"],
                              "hill_share": s["hill_share"], "score": round(score, 2),
                              "concepts": ";".join(sorted(hit)), "places": s["places"]})
        print(f"{theme}: {len(scored)} sections")
    write_csv(out / "evidence_index.csv", index)


if __name__ == "__main__":
    main()
