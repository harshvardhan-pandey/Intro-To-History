#!/usr/bin/env python3
"""
05 - Turn the census tables into clean, checked data series.

    python 05_tables.py --tables <exports/tables_v2_tidy> --year 1881

The OCR'd tables are noisy, so every figure used here must pass a check that
comes from the data itself, rather than being taken on trust:

TABLE A (Appendix C pp. 3-6): area, population, density of every tahsil
  * Each row's figures are scanned for a triple  males + females = persons.
    Only rows where this sum is exact are accepted ("verified").
  * If a sum fails, the commonest OCR error is tried: a thousands comma read
    as a digit ("3492978" for "349,978"), or a dropped comma. A repair is
    accepted only if it makes the sum exact; the original text is kept and
    the row is flagged "repaired".
  * The number just before the triple is the area (sq. miles); density is
    recomputed as persons / area and compared with the last printed figure
    (persons per sq. mile).
  * Areas have no internal check, so a district's area is cross-checked
    against the sum of its tahsil areas and against persons / printed
    density; density_final is kept only when two sources agree
    (density_source says which).
  * District membership is carried down from the district name rows; 'Total'
    rows give the district totals.

TABLE L (Appendix C pp. 27-28): annual death-rates per mille, 1868-1881
  * For each district, all plausible rates (4-90 per mille) in its row block
    are pooled; the median and inter-quartile range summarise the district.
    Medians are robust to the stray OCR misreadings that remain.
  * n_values says how many figures survived (a full row is 14 years x 3
    columns = 42); low n means weaker evidence.

Outputs (outputs/<year>/):
  tableA_tahsils.csv       every parsed row: district, label, area, males,
                           females, persons, density (computed / printed),
                           check status, region, zone
  tableA_districts.csv     verified district totals with region and zone
  tableL_death_rates.csv   district median death-rate 1868-81, IQR, n
  tables_by_region.csv     density and death-rate summarised by region
  fig_density_vs_altitude.png, fig_death_rates.png
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from common import base_args, find_all, fuzzy_place, load_places, median, out_dir, read_csv, try_matplotlib, write_csv

TABLE_A_PAGES = ("Appendix_C_p0003", "Appendix_C_p0004", "Appendix_C_p0005", "Appendix_C_p0006")
TABLE_L_PAGES = ("Appendix_C_p0027", "Appendix_C_p0028")


def read_grid(path: Path) -> list[list[str]]:
    with open(path, newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    return [r for r in rows if r and r[0] == "data"]


def numbers(cell: str) -> list[str]:
    """Split a cell into figure tokens ("80,351 66,534" -> two)."""
    out = []
    for t in cell.split():
        t = re.sub(r"[^\d,]", "", t).strip(",")
        if t and any(ch.isdigit() for ch in t):
            out.append(t)
    return out


def value(tok: str) -> int | None:
    if re.fullmatch(r"\d{1,3}(,\d{3})+|\d+", tok):
        return int(tok.replace(",", ""))
    return None


def candidates(tok: str) -> list[tuple[int, str]]:
    """The value as read, plus the comma-repair readings (never applied blindly)."""
    out = []
    v = value(tok)
    if v is not None:
        out.append((v, "as read"))
    digits = re.sub(r"\D", "", tok)
    if len(digits) >= 5 and "," not in tok:
        out.append((int(digits[:-4] + digits[-3:]), "comma read as digit"))
    if len(digits) >= 7 and tok.count(",") == 1:
        # e.g. '10,067,263' read as '10,067263'
        out.append((int(digits), "comma dropped"))
    return out


def find_triple(toks: list[str]):
    """First i with tok[i] + tok[i+1] == tok[i+2] (allowing one repaired token)."""
    for i in range(len(toks) - 2):
        for a, ra in candidates(toks[i]):
            for b, rb in candidates(toks[i + 1]):
                for c, rc in candidates(toks[i + 2]):
                    if a and b and a + b == c and min(a, b) > 0.3 * max(a, b):
                        reps = [r for r in (ra, rb, rc) if r != "as read"]
                        if len(reps) <= 1:
                            return i, a, b, c, ("verified" if not reps else f"repaired ({reps[0]})")
    return None


def place_of(text: str, places) -> dict | None:
    """Exact gazetteer match, else fuzzy (OCR-garbled names like 'Kiulu')."""
    return fuzzy_place(text, places) if text else None


def table_a(tables: Path, places, out: Path):
    files = sorted(f for f in tables.glob("*.csv") if any(k in f.name for k in TABLE_A_PAGES))
    named = [p for p in places if p["level"] != "generic"]
    rows, district = [], None
    for f in files:
        page = int(re.search(r"_p(\d{4})", f.name).group(1))
        for r in read_grid(f):
            cells = r[1:]
            label = " ".join(c for c in cells if c and not numbers(c) or (c and re.search(r"[A-Za-z]{3,}", c)))
            label = re.sub(r"[\d,]+", "", label).strip(" .:-")
            pl = place_of(label, named)
            if pl and pl["level"] in ("district", "state", "state_group") and not label.lower().startswith("total"):
                district = pl
            toks = [t for c in cells for t in numbers(c)]
            tri = find_triple(toks)
            if not tri:
                continue
            i, m, fm, ps, status = tri
            area = value(toks[i - 1]) if i >= 1 else None
            dens = round(ps / area, 1) if area else None
            if dens and not (5 <= dens <= 2000):
                dens = None                  # impossible density => area misread
            # printed density: one of the trailing figures (rural, total; a serial
            # number may follow). Take the trailing figure closest to the computed one.
            tail = [v for v in (value(t) for t in toks[i + 3:][-4:]) if v and 5 <= v <= 2000]
            printed = min(tail, key=lambda v: abs(v - dens)) if (tail and dens) else (tail[-1] if tail else None)
            dens_ok = ""
            if dens and printed:
                dens_ok = "ok" if abs(dens - printed) / max(printed, 1) <= 0.06 else "differs"
            is_total = label.lower().startswith("total")
            reg = (pl or district or {}).get("region", "")
            rows.append({
                "page": page, "district": district["name"] if district else "",
                "label": label[:40], "is_district_total": int(is_total),
                "place_match": pl["place_id"] if pl else "",
                "area_sq_miles": area, "males": m, "females": fm, "persons": ps,
                "density_computed": dens, "density_printed_last_col": printed, "density_check": dens_ok,
                "sum_check": status, "region": district["region"] if (district and is_total) else reg,
                "zone": (district or {}).get("zone", "") if is_total else (pl or district or {}).get("zone", ""),
                "approx_alt_m": (district or {}).get("approx_alt_m") if is_total else (pl or district or {}).get("approx_alt_m"),
            })
    # ---- choose a density we can defend --------------------------------------
    # Areas are the most fragile OCR figures (a single number, no internal check),
    # so each district total's area is cross-checked against (a) the sum of its
    # tahsil areas and (b) persons / printed density. The density kept is the
    # one at least two sources agree on; otherwise it is left blank.
    tahsil_area = {}
    for r in rows:
        if not r["is_district_total"] and r["district"] and r["area_sq_miles"]:
            tahsil_area[r["district"]] = tahsil_area.get(r["district"], 0) + r["area_sq_miles"]
    for r in rows:
        r["density_final"], r["density_source"] = "", ""
        area, ps, pr = r["area_sq_miles"], r["persons"], r["density_printed_last_col"]
        if r["density_check"] == "ok":
            r["density_final"], r["density_source"] = r["density_computed"], "computed = printed"
            continue
        alt_area = tahsil_area.get(r["district"]) if r["is_district_total"] else None
        if pr and 5 <= pr <= 3000 and alt_area and abs(ps / pr - alt_area) / alt_area <= 0.1:
            r["density_final"], r["density_source"] = pr, "printed, confirmed by tahsil areas"
        elif alt_area and area and abs(area - alt_area) / alt_area <= 0.05:
            r["density_final"], r["density_source"] = r["density_computed"], "computed, area confirmed by tahsils"
        elif pr and 5 <= pr <= 3000 and area and 0.8 <= (ps / area) / pr <= 1.25:
            r["density_final"], r["density_source"] = r["density_computed"], "computed ~ printed"
        else:
            r["density_source"] = "unverified (area or printed density misread)"
    write_csv(out / "tableA_tahsils.csv", rows)
    dist = [r for r in rows if r["is_district_total"] and r["district"]]
    # keep the first total per district (a district has one 'Total' row)
    seen, dist_rows = set(), []
    for r in dist:
        if r["district"] in seen:
            continue
        seen.add(r["district"])
        dist_rows.append(r)
    write_csv(out / "tableA_districts.csv", dist_rows)
    return rows, dist_rows


def table_l(tables: Path, places, out: Path):
    files = sorted(f for f in tables.glob("*.csv") if any(k in f.name for k in TABLE_L_PAGES))
    named = [p for p in places if p["level"] in ("district", "state", "state_group")]
    blocks, current = {}, None
    for f in files:
        page = int(re.search(r"_p(\d{4})", f.name).group(1))
        for r in read_grid(f):
            cells = r[1:]
            text = " ".join(c for c in cells if re.search(r"[A-Za-z]{3,}", c or ""))
            pl = place_of(text, named) if text else None
            if text.lower().startswith("total") or "total" in text.lower().split():
                current = None
                continue
            if pl:
                current = pl
                blocks.setdefault(pl["place_id"], {"place": pl, "values": [], "pages": set()})
            if current is None:
                continue
            b = blocks[current["place_id"]]
            b["pages"].add(page)
            for c in cells:
                for t in numbers(c):
                    v = value(t)
                    if v is not None and 4 <= v <= 90:
                        b["values"].append(v)
    rows = []
    for pid, b in blocks.items():
        vs = sorted(b["values"])
        if len(vs) < 8:
            continue
        q1, q3 = vs[len(vs) // 4], vs[(3 * len(vs)) // 4]
        rows.append({"place": pid, "name": b["place"]["name"], "region": b["place"]["region"],
                     "zone": b["place"]["zone"], "approx_alt_m": b["place"]["approx_alt_m"],
                     "median_death_rate_per_mille": median(vs), "q1": q1, "q3": q3,
                     "n_values": len(vs), "evidence": "good" if len(vs) >= 30 else "partial",
                     "pages": ";".join(map(str, sorted(b["pages"])))})
    rows.sort(key=lambda r: r["median_death_rate_per_mille"])
    write_csv(out / "tableL_death_rates.csv", rows)
    return rows


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args)
    tables = Path(args.tables)
    places = load_places()
    a_rows, a_dist = table_a(tables, places, out)
    l_rows = table_l(tables, places, out)

    # ---- summary by region -------------------------------------------------------
    summ = []
    for reg in ("hill", "foothill", "plains", "frontier"):
        d = [r for r in a_dist if r["region"] == reg and r["density_final"]]
        l = [r for r in l_rows if r["region"] == reg]
        summ.append({"region": reg,
                     "districts_with_verified_totals": len(d),
                     "median_density_per_sq_mile": median([r["density_final"] for r in d]),
                     "districts_with_death_rates": len(l),
                     "median_of_district_death_rates": median([r["median_death_rate_per_mille"] for r in l]),
                     "districts": "; ".join(sorted({r["district"] for r in d} | {r["name"] for r in l}))})
    write_csv(out / "tables_by_region.csv", summ)

    plt = try_matplotlib()
    if plt and l_rows:
        colors = {"hill": "#2f6f4e", "foothill": "#7fae6e", "plains": "#c9a227", "frontier": "#9a6b4f"}
        fig, ax = plt.subplots(figsize=(8, max(3, 0.32 * len(l_rows))))
        ys = range(len(l_rows))
        ax.barh(list(ys), [r["median_death_rate_per_mille"] for r in l_rows],
                xerr=[[r["median_death_rate_per_mille"] - r["q1"] for r in l_rows],
                      [r["q3"] - r["median_death_rate_per_mille"] for r in l_rows]],
                color=[colors[r["region"]] for r in l_rows], alpha=0.9, ecolor="#555")
        ax.set_yticks(list(ys), [f"{r['name']} (n={r['n_values']})" for r in l_rows], fontsize=8)
        ax.set_xlabel("registered deaths per 1,000 per year, 1868-81 (median, IQR)")
        ax.set_title(f"Census {args.year} Table L: death-rates by district\n"
                     "green = hill, light green = foothill, yellow = plains, brown = frontier", fontsize=9)
        fig.tight_layout()
        fig.savefig(out / "fig_death_rates.png", dpi=150)
        plt.close(fig)
    if plt and a_rows:
        pts = [r for r in a_rows if r["density_final"] and r["approx_alt_m"] and not r["is_district_total"]]
        if pts:
            fig, ax = plt.subplots(figsize=(7, 4.5))
            colors = {"hill": "#2f6f4e", "foothill": "#7fae6e", "plains": "#c9a227", "frontier": "#9a6b4f", "": "#999"}
            ax.scatter([float(r["approx_alt_m"]) for r in pts], [r["density_final"] for r in pts],
                       c=[colors.get(r["region"], "#999") for r in pts], s=22, alpha=0.8)
            for r in pts:
                if r["region"] == "hill":
                    ax.annotate(r["label"][:14], (float(r["approx_alt_m"]), r["density_final"]), fontsize=6)
            ax.set_xlabel("approx. altitude of place (m)")
            ax.set_ylabel("persons per sq. mile (computed)")
            ax.set_title(f"Census {args.year} Table A: density vs altitude (verified rows)", fontsize=9)
            fig.tight_layout()
            fig.savefig(out / "fig_density_vs_altitude.png", dpi=150)
            plt.close(fig)

    nver = sum(1 for r in a_rows if r["sum_check"] == "verified")
    nrep = sum(1 for r in a_rows if r["sum_check"].startswith("repaired"))
    print(f"Table A: {len(a_rows)} rows with males+females=persons ({nver} as read, {nrep} repaired); "
          f"{len(a_dist)} district totals")
    print(f"Table L: {len(l_rows)} districts with death-rates")
    for r in summ:
        print(f"  {r}")


if __name__ == "__main__":
    main()
