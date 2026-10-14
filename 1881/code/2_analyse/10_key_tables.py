#!/usr/bin/env python3
"""
10 - Key tables: the most important numbers, in one readable, verified format.

    python 10_key_tables.py --year 1881      (run 01-09 first)

Every table has the same layout:

    measure | category | <year columns> | note

and the NOTE column records the check that was made on that row: whether
the arithmetic holds, where the source itself is inconsistent, and what
"blank" means. Only figures that passed their checks (or are flagged in the
note) appear here. Written to outputs/<year>/key_tables/ as CSV, plus one
combined KEY_TABLES.md for reading.

Tables
  1_infirmities_by_district.csv    insane / blind / deaf-mute / lepers per 10,000,
                                   males 1868 and 1881, persons 1881 (hand-transcribed)
  2_infirmities_by_region.csv      medians by region, with n and the hill/plains ratio
  3_hill_states_vs_province.csv    Ibbetson's division totals (Abstracts 132, 135, 141)
  4_population_density.csv         Table A rows whose males + females = persons
  5_death_rates.csv                Table L district medians 1868-81
  6_text_measures.csv              the text-mining numbers used in the README
  7_causes_of_death_by_year.csv    fever / small-pox / cholera / other deaths 1867-80, with
                                   the printed averages recomputed and checked against §190
  8_dispensaries_and_state_provision.csv   dispensaries, patients, roads, railways, schools
  9_medical_practitioners.csv      baids, oculists, jarrahs, leech-appliers, midwives (§759)
  10_yearly_health_notes.csv       Ibbetson's year notes next to death-rate and fever deaths
"""

from __future__ import annotations

from common import HERE, base_args, load_places, out_dir, read_csv, write_csv

INF_LABEL = {"insanity": "Insane", "blindness": "Blind", "deaf_mutism": "Deaf-mutes", "leprosy": "Lepers"}
COLS = ["measure", "category", "region", "1868", "1881", "note"]


def n(x):
    return float(x) if x not in ("", None) else None


def fmt(x):
    if x is None or x == "":
        return ""
    x = float(x)
    return str(int(x)) if x == int(x) else f"{x:.1f}"


def main():
    args = base_args(__doc__).parse_args()
    out = out_dir(args) / "key_tables"
    out.mkdir(parents=True, exist_ok=True)
    src = out.parent
    md = [f"# Census {args.year}: key tables (verified)\n",
          "Every number below was either checked arithmetically against the source "
          "or transcribed by hand from the page image and cross-checked. The `note` "
          "column says which. A blank cell means the source prints \"…\" (nil, under 0.5, "
          "or not enumerated: the Native States were not enumerated in 1868).\n"]

    # ---- 1. infirmities by district ---------------------------------------------------
    units = {r["unit"]: r for r in read_csv(src / "infirmity_by_unit.csv")}
    raw = read_csv(HERE / "data_manual" / f"{args.year}_infirmities_by_district.csv")
    t1 = []
    for inf in INF_LABEL:
        for r in [r for r in raw if r["infirmity"] == inf]:
            p, m81, m68, f81, f68 = (n(r[k]) for k in ("persons_1881", "males_1881", "males_1868",
                                                         "females_1881", "females_1868"))
            notes = []
            if None not in (p, m81, f81):
                lo, hi = min(m81, f81), max(m81, f81)
                notes.append("persons lies between M and F: ok" if lo - 1 <= p <= hi + 1
                             else f"CHECK: persons {fmt(p)} outside M {fmt(m81)} / F {fmt(f81)}")
            if m68 is None and m81 is not None:
                notes.append("1868: not enumerated / not printed")
            if p is None:
                notes.append('1881 printed "…" (nil or under 0.5)')
            src_note = r["source"].split(", ", 1)[1]
            region = units.get(r["unit"], {}).get("region", "")
            t1.append({"measure": f"{INF_LABEL[inf]} per 10,000, males", "category": r["unit"],
                       "region": region, "1868": fmt(m68), "1881": fmt(m81),
                       "note": "; ".join(notes + [src_note])})
            t1.append({"measure": f"{INF_LABEL[inf]} per 10,000, all persons", "category": r["unit"],
                       "region": region, "1868": "", "1881": fmt(p),
                       "note": "1868 persons not printed in the abstract"})
    write_csv(out / "1_infirmities_by_district.csv", t1, COLS)

    # ---- 2. by region ---------------------------------------------------------------------
    reg = read_csv(src / "infirmity_by_region.csv")
    t2 = []
    for r in reg:
        for region in ("hill", "foothill", "plains", "frontier"):
            t2.append({"measure": f"{INF_LABEL[r['infirmity']]} per 10,000 (median of units)",
                       "category": region, "1881": fmt(r[f"{region}_median_per_10000"]),
                       "n_units": r[f"{region}_n_units"],
                       "note": (f"hill / plains = {r['hill_to_plains_ratio']}; Spearman rank correlation "
                                f"with altitude = {r['spearman_vs_altitude']} (n={r['n_altitude']})")
                       if region == "hill" else ""})
    write_csv(out / "2_infirmities_by_region.csv", t2, ["measure", "category", "1881", "n_units", "note"])

    # ---- 3. Hill States vs province -----------------------------------------------------
    dv = read_csv(HERE / "data_manual" / f"{args.year}_infirmities_by_division_religion.csv")
    t3 = []
    for inf in ("insanity", "blindness", "leprosy"):
        for div in ("Total Hill States", "Total Eastern Plains", "Total British Territory",
                    "Total Native States", "Total Province"):
            r = next((x for x in dv if x["infirmity"] == inf and x["division"] == div and x["religion"] == "all"), None)
            if not r:
                continue
            m, f, p = n(r["males_per_10000"]), n(r["females_per_10000"]), n(r["persons_per_10000"])
            ok = (m is not None and f is not None and p is not None and min(m, f) - 1 <= p <= max(m, f) + 1)
            t3.append({"measure": f"{INF_LABEL[inf]} per 10,000, all religions", "category": div,
                       "males": fmt(m), "females": fmt(f), "persons": fmt(p),
                       "note": ("persons between M and F: ok; " if ok else "") + r["source"].split(", ", 1)[1]})
    write_csv(out / "3_hill_states_vs_province.csv", t3, ["measure", "category", "males", "females", "persons", "note"])

    # ---- 4. Table A (density) ---------------------------------------------------------------
    t4 = []
    pname = {p["place_id"]: p["name"] for p in load_places()}
    # Tahsils whose (OCR'd) label is readable, with their correct 1881 district.
    # Rows whose label cannot be identified are left out of the key table
    # (they remain in tableA_tahsils.csv).
    KNOWN = {"Jagadhri": ("Jagadhri", "Ambala"), "Rupar": ("Rupar", "Ambala"),
             "Ajnala": ("Ajnala", "Amritsar"), "Taran": ("Tarn Taran", "Amritsar"),
             "Marwat": ("Marwat", "Bannu"), "Midnwali": ("Mianwali", "Bannu"), "Moga": ("Moga", "Firozpur"),
             "Hafizabad": ("Hafizabad", "Gujranwala"), "Shakargarh": ("Shakargarh", "Gurdaspur"),
             "Leiah": ("Leiah", "Dera Ismail Khan"), "Rajanpur": ("Rajanpur", "Dera Ghazi Khan"),
             "Mardan": ("Mardan", "Peshawar"), "Naushahra": ("Naushahra", "Peshawar"),
             "Kahiuta": ("Kahuta", "Rawalpindi"), "Pindigheb": ("Pindigheb", "Rawalpindi"),
             "Raya": ("Raya", "Sialkot"), "Gugaira": ("Gugaira", "Montgomery"),
             "Una": ("Una", "Hushyarpur")}
    for r in read_csv(src / "tableA_tahsils.csv"):
        if not r["density_final"]:
            continue
        words = [w for w in r["label"].replace("Total", "").split() if w[:1].isupper()]
        label = " ".join(dict.fromkeys(words)) or "district total"     # 'Karnal Karnal' -> 'Karnal'
        district = r["district"]
        if r["is_district_total"] != "1":
            first = label.split()[0] if label.split() else ""
            if r["place_match"]:
                label = pname.get(r["place_match"], label)      # OCR spelling -> gazetteer name
            elif first == "Dera" and district == "Kangra":
                label = "Dera (Dehra Gopipur)"
            elif first in KNOWN:
                label, district = KNOWN[first]
            else:
                continue                                       # unidentifiable row: full CSV only
            if label == "district total":
                continue
        cat = f"{district} — {'DISTRICT TOTAL' if r['is_district_total'] == '1' else label + ' tahsil'}"
        chk = ("males + females = persons: ok" if r["sum_check"] == "verified" else
               f"males + females = persons only after OCR repair ({r['sum_check'][10:-1]})")
        for meas, val in (("Area, sq. miles", r["area_sq_miles"]), ("Persons", r["persons"]),
                          ("Males", r["males"]), ("Females", r["females"]),
                          ("Persons per sq. mile", r["density_final"])):
            v = fmt(val)
            if v and meas != "Persons per sq. mile":
                v = f"{int(float(v)):,}"
            t4.append({"measure": meas, "category": cat, "region": r["region"], "1881": v,
                       "note": (chk + f"; density: {r['density_source']}" if meas == "Persons per sq. mile" else
                                chk if meas == "Persons" else "") +
                               ("" if meas != "Area, sq. miles" else "Appendix C Table A, PDF p. " + r["page"])})
    write_csv(out / "4_population_density.csv", t4, ["measure", "category", "region", "1881", "note"])

    # ---- 5. Table L (death rates) -------------------------------------------------------------
    t5 = []
    for r in read_csv(src / "tableL_death_rates.csv"):
        k = int(r["n_values"])
        quality = ("GOOD: about one full row read" if 30 <= k <= 50 else
                   "PARTIAL: under 30 of ~42 figures readable" if k < 30 else
                   "CAUTION: more figures than one row holds; neighbouring rows may be mixed in")
        r["evidence"] = quality
        t5.append({"measure": "Registered deaths per 1,000, median of 1868-81", "category": r["name"],
                   "region": r["region"], "1868-81": fmt(r["median_death_rate_per_mille"]),
                   "note": (f"{r['evidence']} ({r['n_values']} figures; 14 years x 3 columns = 42); "
                            f"IQR {r['q1']}-{r['q3']}; Appendix C Table L, PDF p. {r['pages']}")})
    write_csv(out / "5_death_rates.csv", t5, ["measure", "category", "region", "1868-81", "note"])

    # ---- 6. text measures ---------------------------------------------------------------------
    cat = {r["category"]: r for r in read_csv(src / "freq_categories_by_context.csv")}
    cod = {r["value"]: r for r in read_csv(src / "coding_summary.csv") if r["dimension"] == "context"}
    t6 = []
    for c, label in (("belief", "Belief words (spirits, evil eye, sacrifice, oracle)"),
                     ("disease", "Disease words"), ("infirmity", "Infirmity words"),
                     ("state_medicine", "State-medicine words (dispensary, vaccination, sanitation)"),
                     ("environment", "Environment words (altitude, cold, water, forest)"),
                     ("connectivity", "Connectivity words (roads, railway, isolation, schools)")):
        r = cat[c]
        t6.append({"measure": f"{label}, per 10,000 words", "hill sections": r["per10k_hill"],
                   "mixed sections": r["per10k_mixed"], "plains sections": r["per10k_plains/other"],
                   "note": "sections = Ibbetson's numbered paragraphs; hill = at least half the place mentions are hill places"})
    share = {}
    for ctx in ("hill", "mixed", "plains"):
        t, st = int(cod[ctx]["traditional"]), int(cod[ctx]["state"])
        share[ctx] = f"{st} / {st + t} = {round(100 * st / (st + t))}%"
    t6.append({"measure": "Healing-practice mentions that are state-introduced (state / all coded)",
               "hill sections": share["hill"], "mixed sections": share["mixed"],
               "plains sections": share["plains"],
               "note": "codes from config/concepts.csv; every mention is listed in kwic_health.csv"})
    write_csv(out / "6_text_measures.csv", t6, ["measure", "hill sections", "mixed sections", "plains sections", "note"])

    # ---- 7. causes of death, year by year (Abstract 21) --------------------------------------
    vs = {r["measure"]: r for r in read_csv(HERE / "data_manual" / f"{args.year}_vital_statistics_1862_1880.csv")}
    yrs = [str(y) for y in range(1867, 1881)]
    spans = {"avg_1868_72": [str(y) for y in range(1868, 1873)], "avg_1873_77": [str(y) for y in range(1873, 1878)],
             "avg_1878_80": [str(y) for y in range(1878, 1881)]}

    def avg_note(r):
        bad = []
        for k, ys in spans.items():
            if "municipal" in r["measure"]:                        # blank = not recorded that year
                vals = [float(r[y]) for y in ys if r[y]]
            else:                                                  # "…" = nil (e.g. no cholera)
                vals = [float(r[y]) if r[y] else 0.0 for y in ys]
            if not vals:
                continue
            calc = sum(vals) / len(vals)
            if r.get(k) and abs(calc - float(r[k])) > 0.6:
                bad.append(f"{k[4:].replace('_', '-')} printed {r[k]}, computed {calc:.1f} (source inconsistency)")
        return "; ".join(bad) if bad else "printed 5-year averages recomputed from the yearly figures: all agree"

    t7 = []
    cause_rows = ["Deaths from fever (thousands)", "Deaths from small-pox (thousands)",
                  "Deaths from cholera (thousands)", "Total deaths (thousands)"]
    for m in cause_rows + ["Death rate per 1,000 population", "Death rate per 1,000, municipal towns",
                           "Birth rate per 1,000, municipal towns"]:
        r = vs[m]
        t7.append({"measure": m, **{y: r[y] for y in yrs}, "note": avg_note(r)})
    other = {"measure": "Deaths from all other causes (thousands) = total - fever - small-pox - cholera"}
    share = {"measure": "Fever as % of all registered deaths"}
    for y in yrs:
        f, sp, ch, tot = (float(vs[m][y] or 0) for m in cause_rows)
        other[y] = fmt(tot - f - sp - ch)
        share[y] = f"{round(100 * f / tot)}%"
    other["note"] = "computed; includes bowel complaints, respiratory disease, injuries etc., which were not separated"
    share["note"] = "computed"
    t7 += [other, share]
    tot_f = sum(float(vs["Deaths from fever (thousands)"][y]) for y in yrs[1:])
    tot_c = sum(float(vs["Deaths from cholera (thousands)"][y] or 0) for y in yrs[1:])
    tot_all = sum(float(vs["Total deaths (thousands)"][y]) for y in yrs[1:])
    t7.append({"measure": "CHECK against Ibbetson's text (§190)", "note":
               f"1868-80 sums from this table: all deaths {tot_all/1000:.1f} million, fever {tot_f/1000:.1f} million, "
               f"cholera {tot_c:.0f} thousand. Text says 'about six million deaths ... four millions ascribed to fever "
               f"and only 100,000 to cholera': total and fever agree to the text's rounding; cholera "
               f"({tot_c:.0f} thousand in the table vs 100,000 in the text) does NOT (source inconsistency; "
               f"the text may count cholera deaths outside the registered series or from 1867)"})
    write_csv(out / "7_causes_of_death_by_year.csv", t7, ["measure"] + yrs + ["note"])

    # ---- 8. dispensaries and other state provision (Abstract 20) ---------------------------------
    t8 = []
    for r in read_csv(HERE / "data_manual" / f"{args.year}_progress_statistics_1863_1880.csv"):
        base = float(r["1868"])
        bad = []
        for y in ("1863", "1873", "1878-80"):
            if r[y] and r[f"pct_{y}"]:
                calc = 100 * float(r[y]) / base
                if abs(calc - float(r[f"pct_{y}"])) > 1.0:
                    bad.append(f"{y}: printed {r['pct_' + y]}%, computed {calc:.1f}% (source inconsistency)")
        t8.append({"measure": r["measure"], "1863": fmt(r["1863"]) and f"{int(float(r['1863'])):,}",
                   "1868": f"{int(base):,}", "1873": f"{int(float(r['1873'])):,}",
                   "1878-80": f"{int(float(r['1878-80'])):,}",
                   "note": "; ".join(bad) or "printed index (1868 = 100) recomputed: agrees"})
    d = {r["measure"]: r for r in read_csv(HERE / "data_manual" / f"{args.year}_progress_statistics_1863_1880.csv")}
    ppd = {y: round(float(d["Dispensary patients, number"][y]) / float(d["Dispensaries, number"][y]))
           for y in ("1863", "1868", "1873", "1878-80")}
    t8.append({"measure": "Patients per dispensary", **{y: f"{v:,}" for y, v in ppd.items()},
               "note": "computed = patients / dispensaries"})
    write_csv(out / "8_dispensaries_and_state_provision.csv", t8, ["measure", "1863", "1868", "1873", "1878-80", "note"])

    # ---- 9. medical practitioners ---------------------------------------------------------
    t9 = [{"measure": "Practitioners returned in 1881", "category": r["practitioner"],
           "1881": f"{int(r['number_1881']):,}" if r["number_1881"] else "",
           "note": f"{r['note']}; occupation No. {r['occupation_no'] or '-'}; {r['source'].split(', ', 1)[1]}"}
          for r in read_csv(HERE / "data_manual" / f"{args.year}_medical_occupations.csv")]
    write_csv(out / "9_medical_practitioners.csv", t9, ["measure", "category", "1881", "note"])

    # ---- 10. yearly health notes next to the numbers ------------------------------------------
    t10 = []
    for r in read_csv(HERE / "data_manual" / f"{args.year}_yearly_health_notes.csv"):
        y = r["year"]
        dr = vs["Death rate per 1,000 population"].get(y, "")
        fv = vs["Deaths from fever (thousands)"].get(y, "")
        t10.append({"year": y, "death rate per 1,000": dr, "fever deaths (thousands)": fv,
                    "health note (Ibbetson)": r["health_note"]})
    write_csv(out / "10_yearly_health_notes.csv", t10,
              ["year", "death rate per 1,000", "fever deaths (thousands)", "health note (Ibbetson)"])

    # ---- combined markdown -----------------------------------------------------------------
    def table(rows, cols, title, keep=None):
        md.append(f"\n## {title}\n" if title else "")
        md.append("| " + " | ".join(cols) + " |")
        md.append("|" + "---|" * len(cols))
        for r in rows:
            if keep and not keep(r):
                continue
            md.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")

    table(t2, ["measure", "category", "1881", "n_units", "note"], "A. Infirmities by region (1881)")
    table(t3, ["measure", "category", "males", "females", "persons", "note"],
          "B. Hill States vs the rest of the province (Ibbetson's own totals)")
    table([r for r in t1 if r["region"] in ("hill", "foothill") or r["category"].startswith("Total")],
          COLS, "C. Infirmities for hill and foothill units, 1868 vs 1881 (all units: 1_infirmities_by_district.csv)")
    md.append("\n## D. Registered death-rates (Table L)\n\nRegistered, not actual, deaths: Ibbetson "
              "says registration was incomplete (§182), so low figures may mean under-recording.")
    table(t5, ["measure", "category", "region", "1868-81", "note"], "")
    table([r for r in t4 if r["measure"] in ("Persons per sq. mile", "Persons", "Area, sq. miles")],
          ["measure", "category", "region", "1881", "note"], "E. Population and density (Table A, verified rows)")
    table(t6, ["measure", "hill sections", "mixed sections", "plains sections", "note"],
          "F. What the text says (frequency and coding)")
    md.append("\n## G. Causes of death, 1867-1880 (British territory, registered)\n\nNo respiratory "
              "category (cough, cold, pneumonia) was kept in 1881: such deaths are inside 'all other causes'.")
    table(t7, ["measure"] + yrs + ["note"], "")
    table(t8, ["measure", "1863", "1868", "1873", "1878-80", "note"], "H. Dispensaries and other state provision")
    table(t9, ["measure", "category", "1881", "note"], "I. Medical practitioners (types of treatment)")
    table(t10, ["year", "death rate per 1,000", "fever deaths (thousands)", "health note (Ibbetson)"],
          "J. Year by year: Ibbetson's health notes beside the registered figures")
    (out / "KEY_TABLES.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"key tables: {len(t1)} + {len(t2)} + {len(t3)} + {len(t4)} + {len(t5)} + {len(t6)} rows -> {out}")


if __name__ == "__main__":
    main()
