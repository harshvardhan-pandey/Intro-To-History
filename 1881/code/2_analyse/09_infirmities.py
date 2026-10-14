#!/usr/bin/env python3
"""
09 - Infirmities by district: the hand-transcribed Census abstracts, linked to
the gazetteer and compared across regions, altitude and time.

    python 09_infirmities.py --year 1881

Input (hand-transcribed from the page images, see data_manual/README):
  data_manual/<year>_infirmities_by_district.csv
      insane, blind, deaf-mute and lepers per 10,000 for every district and
      state (Abstracts 131, 134, 137, 140; 1881 with 1868 for comparison)
  data_manual/<year>_infirmities_by_division_religion.csv
      the same by division x religion (Abstracts 132, 135, 141), which give a
      'Total Hill States' line

Transcription checks (run every time; failures are printed):
  * every unit appears in all four abstracts
  * persons rate lies between the male and female rates (+-1 for rounding)
  * each abstract is in non-increasing order (they are printed "arranged in
    order of magnitude"), which catches mis-keyed digits

Analysis:
  * units joined to config/places.csv (region, altitude zone, approx. altitude)
  * median rate per region (hill / foothill / plains / frontier) and the
    hill-to-plains ratio
  * Spearman rank correlation of each infirmity with approximate altitude,
    and between infirmities (do insanity, deaf-mutism and leprosy co-vary,
    as Ibbetson's goitre/cretinism explanation implies?)
  * change 1868 -> 1881 (males, British districts only; 1868 has no states)

Outputs (outputs/<year>/):
  infirmity_by_unit.csv, infirmity_by_region.csv, infirmity_correlations.csv,
  infirmity_hill_states_vs_province.csv, fig_infirmities_by_region.png,
  fig_infirmities_vs_altitude.png
"""

from __future__ import annotations

from collections import defaultdict

from common import HERE, base_args, fuzzy_place, load_places, median, out_dir, read_csv, try_matplotlib, write_csv

INF = ["insanity", "blindness", "deaf_mutism", "leprosy"]
REGIONS = ["hill", "foothill", "plains", "frontier"]


def num(x):
    return float(x) if x not in ("", None) else None


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def spearman(a, b):
    pairs = [(x, y) for x, y in zip(a, b) if x is not None and y is not None]
    if len(pairs) < 5:
        return None, len(pairs)
    ra, rb = ranks([p[0] for p in pairs]), ranks([p[1] for p in pairs])
    n = len(pairs)
    ma, mb = sum(ra) / n, sum(rb) / n
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = sum((x - ma) ** 2 for x in ra) ** 0.5
    vb = sum((y - mb) ** 2 for y in rb) ** 0.5
    return round(cov / (va * vb), 2), n


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    src = HERE / "data_manual" / f"{args.year}_infirmities_by_district.csv"
    if not src.exists():
        print(f"no {src.name}: skipped")
        return
    rows = read_csv(src)
    places = load_places()

    # ---- transcription checks ------------------------------------------------
    units = defaultdict(set)
    problems = []
    for r in rows:
        units[r["infirmity"]].add(r["unit"])
        p, m, f = num(r["persons_1881"]), num(r["males_1881"]), num(r["females_1881"])
        if None not in (p, m, f) and not (min(m, f) - 1 <= p <= max(m, f) + 1):
            problems.append(f"{r['infirmity']} {r['unit']}: persons {p} not between M {m} / F {f}")
    allu = set().union(*units.values())
    for k, s in units.items():
        if s != allu:
            problems.append(f"{k}: units missing {sorted(allu - s)}")
    for k in INF:
        prev = 1e9
        for r in [r for r in rows if r["infirmity"] == k and r["persons_1881"]]:
            if num(r["persons_1881"]) > prev:
                problems.append(f"{k}: order broken at {r['unit']}")
            prev = num(r["persons_1881"])
    print(f"transcription checks: {len(problems)} problem(s)" + "".join(f"\n  ! {p}" for p in problems))

    # ---- link to gazetteer -----------------------------------------------------
    named = [p for p in places if p["level"] != "generic"]
    link = {}
    for u in sorted(allu):
        if u.lower().startswith("total"):
            link[u] = {"place_id": "", "region": "total", "zone": "", "approx_alt_m": None}
        else:
            pl = fuzzy_place(u, named)
            link[u] = pl or {"place_id": "", "region": "unmatched", "zone": "", "approx_alt_m": None}
    wide = {}
    for r in rows:
        w = wide.setdefault(r["unit"], {"unit": r["unit"], "place_id": link[r["unit"]]["place_id"],
                                         "region": link[r["unit"]]["region"], "zone": link[r["unit"]]["zone"],
                                         "approx_alt_m": link[r["unit"]]["approx_alt_m"]})
        k = r["infirmity"]
        w[f"{k}_1881"] = num(r["persons_1881"])
        w[f"{k}_males_1881"] = num(r["males_1881"])
        w[f"{k}_males_1868"] = num(r["males_1868"])
        m81, m68 = num(r["males_1881"]), num(r["males_1868"])
        w[f"{k}_males_change_1868_81"] = round(m81 - m68, 1) if (m81 is not None and m68 is not None) else None
    units_rows = sorted(wide.values(), key=lambda w: (REGIONS + ["total", "unmatched"]).index(w["region"]))
    write_csv(out / "infirmity_by_unit.csv", units_rows)
    unmatched = [w["unit"] for w in units_rows if w["region"] == "unmatched"]
    if unmatched:
        print(f"  unmatched units (add to config/places.csv): {unmatched}")

    # ---- by region -------------------------------------------------------------
    reg_rows = []
    for k in INF:
        r = {"infirmity": k}
        for reg in REGIONS:
            vals = [w[f"{k}_1881"] for w in units_rows if w["region"] == reg and w.get(f"{k}_1881") is not None]
            r[f"{reg}_median_per_10000"] = median(vals)
            r[f"{reg}_n_units"] = len(vals)
        h, p = r["hill_median_per_10000"], r["plains_median_per_10000"]
        r["hill_to_plains_ratio"] = round(h / p, 2) if (h and p) else ""
        alt = [w["approx_alt_m"] for w in units_rows if w["region"] in REGIONS]
        val = [w.get(f"{k}_1881") for w in units_rows if w["region"] in REGIONS]
        r["spearman_vs_altitude"], r["n_altitude"] = spearman(alt, val)
        ch = [w[f"{k}_males_change_1868_81"] for w in units_rows
              if w["region"] in REGIONS and w.get(f"{k}_males_change_1868_81") is not None]
        r["median_change_males_1868_81"] = median(ch)
        r["n_change"] = len(ch)
        reg_rows.append(r)
    write_csv(out / "infirmity_by_region.csv", reg_rows)

    # ---- correlations between infirmities ------------------------------------------
    corr = []
    base = [w for w in units_rows if w["region"] in REGIONS]
    for i, a in enumerate(INF):
        for b in INF[i + 1:]:
            rho, n = spearman([w.get(f"{a}_1881") for w in base], [w.get(f"{b}_1881") for w in base])
            corr.append({"a": a, "b": b, "spearman_rho": rho, "n_units": n})
    write_csv(out / "infirmity_correlations.csv", corr)

    # ---- Hill States vs province (division x religion abstracts) ---------------------------
    dsrc = HERE / "data_manual" / f"{args.year}_infirmities_by_division_religion.csv"
    if dsrc.exists():
        d = read_csv(dsrc)
        hs = []
        for k in ("insanity", "blindness", "leprosy"):
            get = {(x["division"], x["religion"]): x for x in d if x["infirmity"] == k}
            for rel in ("all", "hindu"):
                h = get.get(("Total Hill States", rel), {})
                bt = get.get(("Total British Territory", rel), {})
                ep = get.get(("Total Eastern Plains", rel), {})
                hs.append({"infirmity": k, "religion": rel,
                           "hill_states_M": h.get("males_per_10000"), "hill_states_F": h.get("females_per_10000"),
                           "hill_states_P": h.get("persons_per_10000"),
                           "eastern_plains_P": ep.get("persons_per_10000"),
                           "british_territory_P": bt.get("persons_per_10000"), "source": h.get("source")})
        write_csv(out / "infirmity_hill_states_vs_province.csv", hs)

    # ---- charts -----------------------------------------------------------------------
    plt = try_matplotlib()
    if plt:
        colors = {"hill": "#2f6f4e", "foothill": "#7fae6e", "plains": "#c9a227", "frontier": "#9a6b4f"}
        fig, axes = plt.subplots(1, 4, figsize=(13, 4.2), sharey=False)
        for ax, k in zip(axes, INF):
            for xi, reg in enumerate(REGIONS):
                vals = [w[f"{k}_1881"] for w in units_rows if w["region"] == reg and w.get(f"{k}_1881") is not None]
                ax.scatter([xi + (j % 5 - 2) * 0.06 for j in range(len(vals))], vals, s=18,
                           color=colors[reg], alpha=0.85)
                m = median(vals)
                if m is not None:
                    ax.hlines(m, xi - 0.3, xi + 0.3, color="#222", lw=1.5)
            ax.set_xticks(range(4), REGIONS, fontsize=8)
            ax.set_title(k.replace("_", "-"), fontsize=10)
            ax.set_ylabel("per 10,000 (1881)" if k == "insanity" else "")
        fig.suptitle(f"Census {args.year}: infirmities by district/state and region (bar = median)", fontsize=10)
        fig.tight_layout()
        fig.savefig(out / "fig_infirmities_by_region.png", dpi=150)
        plt.close(fig)

        fig, axes = plt.subplots(1, 4, figsize=(13, 4.2))
        for ax, k in zip(axes, INF):
            pts = [w for w in units_rows if w["region"] in REGIONS and w["approx_alt_m"] and w.get(f"{k}_1881") is not None]
            ax.scatter([float(w["approx_alt_m"]) for w in pts], [w[f"{k}_1881"] for w in pts],
                       c=[colors[w["region"]] for w in pts], s=20)
            for w in pts:
                if w["region"] == "hill":
                    ax.annotate(w["unit"][:10], (float(w["approx_alt_m"]), w[f"{k}_1881"]), fontsize=5.5)
            rho = next(r["spearman_vs_altitude"] for r in reg_rows if r["infirmity"] == k)
            ax.set_title(f"{k.replace('_', '-')}  (Spearman rho = {rho})", fontsize=9)
            ax.set_xlabel("approx. altitude (m)", fontsize=8)
        fig.suptitle(f"Census {args.year}: infirmity rate vs altitude", fontsize=10)
        fig.tight_layout()
        fig.savefig(out / "fig_infirmities_vs_altitude.png", dpi=150)
        plt.close(fig)

    for r in reg_rows:
        print(f"  {r['infirmity']:<12} hill {r['hill_median_per_10000']} (n={r['hill_n_units']})  "
              f"foothill {r['foothill_median_per_10000']}  plains {r['plains_median_per_10000']}  "
              f"frontier {r['frontier_median_per_10000']}  ratio {r['hill_to_plains_ratio']}  "
              f"rho_alt {r['spearman_vs_altitude']}  male change 68-81 {r['median_change_males_1868_81']}")
    for c in corr:
        print(f"  rho({c['a']}, {c['b']}) = {c['spearman_rho']} (n={c['n_units']})")


if __name__ == "__main__":
    main()
