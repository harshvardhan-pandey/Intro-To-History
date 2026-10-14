#!/usr/bin/env python3
"""
06 - Place profiles: join what the TEXT says about a place with what the
TABLES say about it.

    python 06_place_profiles.py --year 1881      (run 01, 04, 05 first)

For every hill and foothill place (and each region as a whole) this joins:
  text    how often the place is discussed (sections, sentences) and which
          diseases, healers, deities, foods, environments, castes and
          occupations are named in the same sentences (from 04)
  tables  area, persons, density (Table A, verified rows only) and the median
          registered death-rate 1868-81 (Table L)
  meta    region, altitude zone, approximate altitude, what the unit became
          by 1961 (config/places.csv), so the 1931 and 1961 profiles can be
          lined up against this one

The study villages (Tandi, Chaupal) are not named in 1881; their profile
points to the 1881 unit they belonged to (Lahul; the Simla Hill States).

Outputs (outputs/<year>/):
  place_profiles.csv    one row per place (machine-readable, joinable across years)
  place_profiles.md     readable profiles with citations
"""

from __future__ import annotations

from collections import Counter, defaultdict

from common import base_args, load_places, out_dir, read_csv, write_csv

CATS = ["disease", "infirmity", "vital", "shock", "state_medicine", "healer", "deity", "belief",
        "diet", "environment", "connectivity", "caste", "occupation"]


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    places = load_places()
    men = read_csv(out / "mentions.csv")
    links = read_csv(out / "cooc_place_concept.csv")
    tA = read_csv(out / "tableA_tahsils.csv")
    tL = {r["place"]: r for r in read_csv(out / "tableL_death_rates.csv")}

    n_sec = defaultdict(set)
    first_cite = {}
    for m in men:
        if m["kind"] == "place":
            n_sec[m["id"]].add(m["section_id"])
            first_cite.setdefault(m["id"], f"{m['doc']} p.{m['page']}")
    link_by = defaultdict(lambda: defaultdict(list))
    for l in links:
        link_by[l["place"]][l["category"]].append((int(l["n_sentences"]), l["concept"], l["first_example"]))

    # Table A: prefer the district total, else the tahsil row matched to the place
    a_by = {}
    for r in tA:
        if not r["density_final"]:
            continue
        if r["is_district_total"] == "1" and r["district"]:
            pid = next((p["place_id"] for p in places if p["name"] == r["district"]), None)
            if pid:
                a_by[pid] = r
        elif r["place_match"] and r["place_match"] not in a_by:
            a_by[r["place_match"]] = r

    rows = []
    for p in places:
        if p["region"] not in ("hill", "foothill"):
            continue
        pid = p["place_id"]
        a, l = a_by.get(pid, {}), tL.get(pid, {})
        row = {"year": args.year, "place": pid, "name": p["name"], "level": p["level"],
               "parent_1881": p["parent_1881"], "region": p["region"], "zone": p["zone"],
               "approx_alt_m": p["approx_alt_m"], "successor_1961": p["successor_1961"],
               "n_sections": len(n_sec[pid]), "first_mention": first_cite.get(pid, ""),
               "area_sq_miles": a.get("area_sq_miles", ""), "persons": a.get("persons", ""),
               "density_per_sq_mile": a.get("density_final", ""),
               "density_source": a.get("density_source", ""),
               "median_death_rate_1868_81": l.get("median_death_rate_per_mille", ""),
               "death_rate_n_values": l.get("n_values", "")}
        for c in CATS:
            top = sorted(link_by[pid][c], reverse=True)[:4]
            row[f"text_{c}"] = "; ".join(f"{cid} ({n})" for n, cid, _ in top)
        rows.append(row)
    write_csv(out / "place_profiles.csv", rows)

    # --- readable version -----------------------------------------------------------
    with open(out / "place_profiles.md", "w", encoding="utf-8") as fh:
        fh.write(f"# Census {args.year}: place profiles (hill and foothill units)\n\n"
                 "Text links = concepts named in the same sentence as the place (number of "
                 "sentences). Figures from Table A (verified rows only) and Table L.\n")
        for zone in ("high_himalaya", "mid_high_himalaya", "mid_himalaya", "mid_hills", "outer_mid_hills",
                     "outer_hills", "generic_hill", "sub_montane"):
            zrows = [r for r in rows if r["zone"] == zone]
            if not zrows:
                continue
            fh.write(f"\n## Zone: {zone}\n")
            for r in sorted(zrows, key=lambda r: -r["n_sections"]):
                if not r["n_sections"] and not r["density_per_sq_mile"] and not r["median_death_rate_1868_81"]:
                    continue
                alt = f", ~{int(float(r['approx_alt_m']))} m" if r["approx_alt_m"] else ""
                fh.write(f"\n### {r['name']} ({r['level']}{alt}; 1881: {r['parent_1881']}; "
                         f"1961: {r['successor_1961']})\n\n")
                fh.write(f"- discussed in **{r['n_sections']}** sections (first: {r['first_mention']})\n")
                if r["density_per_sq_mile"]:
                    fh.write(f"- Table A: {r['persons']} persons on {r['area_sq_miles']} sq. miles = "
                             f"**{r['density_per_sq_mile']} per sq. mile** ({r['density_source']})\n")
                if r["median_death_rate_1868_81"]:
                    fh.write(f"- Table L: median registered death-rate 1868-81 **{r['median_death_rate_1868_81']} "
                             f"per 1,000** (n={r['death_rate_n_values']})\n")
                for c in CATS:
                    if r[f"text_{c}"]:
                        fh.write(f"- {c}: {r['text_' + c]}\n")
        fh.write("\n## Study villages\n\n"
                 "- **Tandi** (Lahul): not named in the 1881 report; see the Lahul and Kulu profiles "
                 "(Kulu tahsil row in Table A includes Lahul and Spiti).\n"
                 "- **Chaupal** (Simla hills): not named in 1881; see Simla Hill States / Jubbal.\n")
    print(f"{len(rows)} hill/foothill place profiles; "
          f"{sum(1 for r in rows if r['density_per_sq_mile'])} with verified density, "
          f"{sum(1 for r in rows if r['median_death_rate_1868_81'])} with death-rates")


if __name__ == "__main__":
    main()
