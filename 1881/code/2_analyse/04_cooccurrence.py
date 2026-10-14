#!/usr/bin/env python3
"""
04 - Co-occurrence: which places, diseases, castes, healers, foods and
environments are written about TOGETHER?

    python 04_cooccurrence.py --year 1881        (run 01 first)

Two window sizes:
  * SENTENCE  precise ("goitre is specially prevalent in the hills ...").
              Used for place <-> concept links, because Ibbetson's health
              discussion is comparative: one section names many districts,
              but a sentence usually ties a disease to particular ones.
  * SECTION   one numbered paragraph, i.e. one argument. Used for
              concept <-> concept links (disease <-> caste, healer <-> deity,
              disease <-> environment), which are often made across sentences.

For each pair: number of windows containing both, and PMI (pointwise mutual
information, log2 of observed / expected co-occurrence). PMI > 0 means the two
appear together more often than chance; it is unstable for rare pairs, so
look at n as well (pairs with n < 2 are dropped).

Places are also rolled up to REGION (hill / foothill / plains / frontier)
so you can ask "which concepts are linked to the hills as a whole?".

Outputs (outputs/<year>/):
  cooc_place_concept.csv      place x concept (sentence windows)
  cooc_region_concept.csv     region x concept (sentence windows), with the
                              share of each concept's sentences that name a
                              hill place
  cooc_concept_concept.csv    concept x concept (section windows)
  network_nodes.csv, network_edges.csv   for Gephi (Data Laboratory > Import)
  fig_network_health.png      health-centred network (if networkx + matplotlib)
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations

from common import base_args, find_all, load_concepts, load_places, out_dir, pmi, read_csv, try_matplotlib, write_csv
from importlib import import_module

sentences = import_module("03_kwic").sentences

HEALTH = {"disease", "infirmity", "vital", "shock", "state_medicine", "healer", "deity", "belief"}
LINKED = HEALTH | {"diet", "caste", "occupation", "environment", "connectivity"}


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    secs = read_csv(out / "sections.csv")
    concepts = [c for c in load_concepts() if c["category"] in LINKED]
    cmap = {c["concept_id"]: c for c in concepts}
    places = load_places()
    pmap = {p["place_id"]: p for p in places}

    # ---- sentence windows: place x concept, region x concept ----------------------
    n_sent = 0
    c_sent, p_sent, r_sent = Counter(), Counter(), Counter()
    pc, rc = Counter(), Counter()
    examples = {}
    for s in secs:
        for sent in sentences(s["text"]):
            cs = {cid for cid, _, _ in find_all(concepts, sent, "concept_id")}
            ps = {pid for pid, _, _ in find_all(places, sent, "place_id")}
            if not cs and not ps:
                continue
            n_sent += 1
            rs = {pmap[p]["region"] for p in ps}
            c_sent.update(cs)
            p_sent.update(ps)
            r_sent.update(rs)
            for p in ps:
                for c in cs:
                    pc[(p, c)] += 1
                    examples.setdefault((p, c), f"{s['doc']} p.{s['page_first']}"
                                        + (f" §{s['section']}" if s["section"] else ""))
            for r in rs:
                for c in cs:
                    rc[(r, c)] += 1

    rows = []
    for (p, c), n in pc.items():
        if n < 2:
            continue
        rows.append({"place": p, "place_name": pmap[p]["name"], "region": pmap[p]["region"],
                     "zone": pmap[p]["zone"], "concept": c, "category": cmap[c]["category"],
                     "code": cmap[c]["code"], "n_sentences": n,
                     "pmi": round(pmi(n, p_sent[p], c_sent[c], n_sent), 2),
                     "first_example": examples[(p, c)]})
    rows.sort(key=lambda r: (r["region"] != "hill", r["category"], -r["n_sentences"]))
    write_csv(out / "cooc_place_concept.csv", rows)

    rrows = []
    for c in sorted(c_sent, key=lambda c: (cmap[c]["category"], c)):
        r = {"concept": c, "category": cmap[c]["category"], "code": cmap[c]["code"],
             "sentences_with_concept": c_sent[c]}
        for reg in ("hill", "foothill", "plains", "frontier"):
            r[f"with_{reg}_place"] = rc[(reg, c)]
        r["share_naming_hill"] = round(rc[("hill", c)] / c_sent[c], 3) if c_sent[c] else ""
        r["pmi_hill"] = round(pmi(rc[("hill", c)], r_sent["hill"], c_sent[c], n_sent), 2)
        rrows.append(r)
    write_csv(out / "cooc_region_concept.csv", rrows)

    # ---- section windows: concept x concept ------------------------------------------
    sec_sets = [set(s["concepts"].split(";")) & set(cmap) for s in secs if s["concepts"]]
    N = len(secs)
    single = Counter(c for ss in sec_sets for c in ss)
    pair = Counter()
    for ss in sec_sets:
        for a, b in combinations(sorted(ss), 2):
            pair[(a, b)] += 1
    crow = []
    for (a, b), n in pair.items():
        if n < 2:
            continue
        ca, cb = cmap[a]["category"], cmap[b]["category"]
        if ca not in HEALTH and cb not in HEALTH:
            continue                         # keep pairs that involve health
        crow.append({"concept_a": a, "category_a": ca, "concept_b": b, "category_b": cb,
                     "n_sections": n, "pmi": round(pmi(n, single[a], single[b], N), 2)})
    crow.sort(key=lambda r: (-r["pmi"] if r["n_sections"] >= 3 else 0, -r["n_sections"]))
    write_csv(out / "cooc_concept_concept.csv", crow)

    # ---- Gephi network --------------------------------------------------------------
    nodes = {}
    edges = []
    for r in rows:
        if r["category"] in HEALTH or r["category"] in ("diet", "environment"):
            nodes[r["place"]] = {"Id": r["place"], "Label": r["place_name"], "type": "place",
                                 "group": r["region"]}
            nodes[r["concept"]] = {"Id": r["concept"], "Label": cmap[r["concept"]]["label"],
                                   "type": "concept", "group": r["category"]}
            edges.append({"Source": r["place"], "Target": r["concept"], "Type": "Undirected",
                          "Weight": r["n_sentences"], "pmi": r["pmi"], "window": "sentence"})
    for r in crow:
        if r["n_sections"] >= 3 and r["pmi"] > 0.5:
            for x in ("concept_a", "concept_b"):
                c = r[x]
                nodes[c] = {"Id": c, "Label": cmap[c]["label"], "type": "concept", "group": cmap[c]["category"]}
            edges.append({"Source": r["concept_a"], "Target": r["concept_b"], "Type": "Undirected",
                          "Weight": r["n_sections"], "pmi": r["pmi"], "window": "section"})
    write_csv(out / "network_nodes.csv", list(nodes.values()))
    write_csv(out / "network_edges.csv", edges)

    plt = try_matplotlib()
    try:
        import networkx as nx
    except Exception:
        nx = None
        print("  (networkx not installed: network figure skipped; use network_*.csv in Gephi)")
    if plt and nx:
        G = nx.Graph()
        for e in edges:
            a, b = e["Source"], e["Target"]
            if e["window"] == "sentence" and nodes[a]["type"] == "place" and nodes[a]["group"] not in ("hill",):
                continue                     # figure: hill places only, to stay readable
            G.add_edge(a, b, weight=e["Weight"])
        G.remove_nodes_from([n for n in list(G) if G.degree(n) == 0])
        colors = {"hill": "#2f6f4e", "disease": "#b23a48", "infirmity": "#b23a48", "vital": "#d97a4a",
                  "shock": "#d97a4a", "state_medicine": "#2b5d8a", "healer": "#7a4ea3", "deity": "#7a4ea3",
                  "belief": "#7a4ea3", "diet": "#c9a227", "environment": "#5b8c8c", "caste": "#888888",
                  "occupation": "#888888", "connectivity": "#2b5d8a"}
        pos = nx.spring_layout(G, k=0.9, seed=7, weight="weight")
        fig, ax = plt.subplots(figsize=(13, 10))
        nx.draw_networkx_edges(G, pos, ax=ax, alpha=0.25,
                               width=[0.4 + 0.25 * G[u][v]["weight"] for u, v in G.edges()])
        nx.draw_networkx_nodes(G, pos, ax=ax, node_size=[120 + 25 * G.degree(n) for n in G],
                               node_color=[colors.get(nodes[n]["group"], "#999999") for n in G])
        nx.draw_networkx_labels(G, pos, ax=ax, labels={n: nodes[n]["Label"][:22] for n in G}, font_size=7)
        ax.set_title(f"Census {args.year}: hill places, health concepts and their links\n"
                     "(green = hill place, red = disease/infirmity, purple = healer/deity/belief, "
                     "blue = state medicine/connectivity, yellow = diet, grey = caste/occupation)", fontsize=9)
        ax.axis("off")
        fig.tight_layout()
        fig.savefig(out / "fig_network_health.png", dpi=150)
        plt.close(fig)
    print(f"{n_sent} sentences with a place or concept; {len(rows)} place-concept links; "
          f"{len(crow)} concept-concept links; network {len(nodes)} nodes / {len(edges)} edges")


if __name__ == "__main__":
    main()
