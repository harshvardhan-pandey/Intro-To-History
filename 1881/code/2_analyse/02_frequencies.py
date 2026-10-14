#!/usr/bin/env python3
"""
02 - Frequency analysis of health-related vocabulary, and hill vs plains keyness.

    python 02_frequencies.py --year 1881        (run 01 first)

Two comparisons, both normalised so long and short texts can be compared:

1. Concept rates per 10,000 words
   * by chapter (where in the report does Ibbetson talk about disease,
     healers, diet ...?)
   * by context: HILL sections (at least half of their place mentions are
     hill places) vs PLAINS sections (places mentioned, none in the hills);
     "mixed" sections (e.g. lists of all districts) are reported separately
     and left out of the hill-vs-plains contrast.
   Also the share of sections that mention each concept at least once
   ("document frequency"), which is less distorted by one long section.

2. Keyness (log-likelihood, G2)
   Which individual words are statistically over- (or under-) represented
   in hill sections compared with plains sections? G2 > 3.84 is significant
   at p < 0.05, > 10.83 at p < 0.001 (Rayson & Garside 2000; the measure
   AntConc uses).

Outputs (outputs/<year>/):
  freq_concepts_by_chapter.csv, freq_concepts_by_context.csv,
  freq_categories_by_context.csv, keyness_hill_vs_plains.csv,
  fig_categories_hill_vs_plains.png, fig_keyness.png
"""

from __future__ import annotations

import csv
from collections import Counter, defaultdict

from common import base_args, load_concepts, log_likelihood, out_dir, read_csv, tokens, try_matplotlib, write_csv


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    secs = read_csv(out / "sections.csv")
    men = [m for m in read_csv(out / "mentions.csv") if m["kind"] == "concept"]
    concepts = {c["concept_id"]: c for c in load_concepts()}
    ctx_of = {s["section_id"]: {"hill": "hill", "mixed": "mixed", "plains": "plains/other",
                                "no_place": "no place"}[s["context"]] for s in secs}
    chap_of = {s["section_id"]: s["chapter"] for s in secs}
    tok_ctx, tok_chap = Counter(), Counter()
    for s in secs:
        tok_ctx[ctx_of[s["section_id"]]] += int(s["n_tokens"])
        tok_chap[s["chapter"]] += int(s["n_tokens"])
    sec_ctx = Counter(ctx_of.values())

    # --- concept rates ------------------------------------------------------------
    by_ctx, by_chap = Counter(), Counter()
    sec_has = defaultdict(set)
    for m in men:
        by_ctx[(m["id"], ctx_of[m["section_id"]])] += 1
        by_chap[(m["id"], chap_of[m["section_id"]])] += 1
        sec_has[(m["id"], ctx_of[m["section_id"]])].add(m["section_id"])

    ctxs = ["hill", "mixed", "plains/other", "no place"]
    rows = []
    for cid, c in concepts.items():
        r = {"concept": cid, "label": c["label"], "category": c["category"], "code": c["code"]}
        for x in ctxs:
            n = by_ctx[(cid, x)]
            r[f"n_{x}"] = n
            r[f"per10k_{x}"] = round(1e4 * n / max(1, tok_ctx[x]), 2)
            r[f"pct_sections_{x}"] = round(100 * len(sec_has[(cid, x)]) / max(1, sec_ctx[x]), 1)
        h, p = r["per10k_hill"], r["per10k_plains/other"]
        r["hill_to_plains_ratio"] = round(h / p, 2) if p else ("inf" if h else "")
        rows.append(r)
    write_csv(out / "freq_concepts_by_context.csv", rows)

    chapters = sorted(tok_chap)
    crow = []
    for cid, c in concepts.items():
        r = {"concept": cid, "category": c["category"]}
        tot = 0
        for ch in chapters:
            n = by_chap[(cid, ch)]
            tot += n
            r[ch] = round(1e4 * n / max(1, tok_chap[ch]), 2)
        r["total_mentions"] = tot
        crow.append(r)
    write_csv(out / "freq_concepts_by_chapter.csv", crow, ["concept", "category", "total_mentions"] + chapters)

    # --- category level ---------------------------------------------------------------
    cats = sorted({c["category"] for c in concepts.values()})
    cat_rows = []
    for cat in cats:
        r = {"category": cat}
        for x in ctxs:
            n = sum(by_ctx[(cid, x)] for cid, c in concepts.items() if c["category"] == cat)
            secs_with = set().union(*[sec_has[(cid, x)] for cid, c in concepts.items() if c["category"] == cat])
            r[f"per10k_{x}"] = round(1e4 * n / max(1, tok_ctx[x]), 2)
            r[f"pct_sections_{x}"] = round(100 * len(secs_with) / max(1, sec_ctx[x]), 1)
        cat_rows.append(r)
    write_csv(out / "freq_categories_by_context.csv", cat_rows)

    # --- keyness: hill vs plains sections ------------------------------------------
    hill_tok, plain_tok = Counter(), Counter()
    for s in secs:
        c = ctx_of[s["section_id"]]
        if c == "hill":
            hill_tok.update(tokens(s["text"]))
        elif c == "plains/other":
            plain_tok.update(tokens(s["text"]))
    A, B = sum(hill_tok.values()), sum(plain_tok.values())
    key_rows = []
    for w in set(hill_tok) | set(plain_tok):
        a, b = hill_tok[w], plain_tok[w]
        if a + b < 8:
            continue
        ll = log_likelihood(a, b, A, B)
        direction = "hill" if a / A > b / B else "plains"
        key_rows.append({"word": w, "hill_n": a, "plains_n": b,
                         "hill_per10k": round(1e4 * a / A, 2), "plains_per10k": round(1e4 * b / B, 2),
                         "G2": round(ll, 2), "over_in": direction,
                         "p<0.001": int(ll > 10.83)})
    key_rows.sort(key=lambda r: -r["G2"])
    write_csv(out / "keyness_hill_vs_plains.csv", key_rows)

    # --- charts ---------------------------------------------------------------------
    plt = try_matplotlib()
    if plt:
        show = [r for r in cat_rows if r["category"] not in ("caste",)]
        fig, ax = plt.subplots(figsize=(9, 4.8))
        ys = range(len(show))
        ax.barh([y + 0.2 for y in ys], [r["per10k_hill"] for r in show], height=0.4, label="hill sections", color="#3b6e8f")
        ax.barh([y - 0.2 for y in ys], [r["per10k_plains/other"] for r in show], height=0.4, label="plains/other sections", color="#c9a227")
        ax.set_yticks(list(ys), [r["category"] for r in show])
        ax.set_xlabel("mentions per 10,000 words")
        ax.set_title(f"Census {args.year}: concept categories, hill vs plains passages")
        ax.legend(frameon=False)
        fig.tight_layout()
        fig.savefig(out / "fig_categories_hill_vs_plains.png", dpi=150)
        plt.close(fig)

        top_h = [r for r in key_rows if r["over_in"] == "hill"][:25]
        fig, ax = plt.subplots(figsize=(7, 7))
        ax.barh(range(len(top_h))[::-1], [r["G2"] for r in top_h], color="#3b6e8f")
        ax.set_yticks(range(len(top_h))[::-1], [r["word"] for r in top_h])
        ax.set_xlabel("log-likelihood G2 (over-use in hill passages)")
        ax.set_title(f"Census {args.year}: words most distinctive of hill passages")
        fig.tight_layout()
        fig.savefig(out / "fig_keyness.png", dpi=150)
        plt.close(fig)

    print(f"tokens: hill {tok_ctx['hill']:,}, mixed {tok_ctx['mixed']:,}, "
          f"plains/other {tok_ctx['plains/other']:,}, no place {tok_ctx['no place']:,}")
    for r in cat_rows:
        print(f"  {r['category']:<16} hill {r['per10k_hill']:>7}  plains {r['per10k_plains/other']:>7} per 10k")


if __name__ == "__main__":
    main()
