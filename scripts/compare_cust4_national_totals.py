#!/usr/bin/env python3
"""Check each year of the CUST 4 layer against the United Kingdom's printed total of imports.

The ledgers list every country's goods, so their lines for a year should add up to the total of imports published for
that year. The published totals are in layer2_llm/cust4/curated_printed_import_totals.tsv, each with the page set it was
taken from. They are independent of this layer's reading, and no figure is changed here.

Adds the lines the graph and the charts use: entries, without the lines that are not goods (shipping, the ledger's own
totals); of the divisions on a line the widest that has a value. Goods from Ireland (1809-1825) are left out, since
they are not imports into the United Kingdom.

Input : layer2_llm/cust4/cust4_observations.tsv.gz, curated_printed_import_totals.tsv, curated_cust4_withheld.tsv
Output: layer2_llm/cust4/cust4_year_coverage.tsv, CUST4_VS_NATIONAL_TOTALS_REPORT.md
"""
import csv
import gzip
from collections import Counter, defaultdict
from pathlib import Path

C4 = Path(__file__).resolve().parent.parent / "layer2_llm" / "cust4"
FIELD = {"official_value": "value_pounds", "real_value": "real_value_pounds"}
UNREAD = ("value_not_lsd", "value_lsd_out_of_range", "real_value_not_lsd", "real_value_lsd_out_of_range")
COLUMNS = ["year", "measure", "printed_total", "ledger_total", "difference", "percent_of_printed", "lines",
           "lines_value_unread", "lines_value_partly_read", "year_withheld", "source"]


def read_tsv(p):
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def line_total(divs):
    """The value of a printed line from {division: pounds}: the widest division, else its parts."""
    for d in ("United Kingdom", "Great Britain"):
        if divs.get(d):
            return divs[d]
    england = divs.get("England") or divs.get("London", 0.0) + divs.get("Out Ports", 0.0)
    return england + divs.get("Scotland", 0.0) or sum(divs.values())


def main():
    lines = {m: defaultdict(dict) for m in FIELD}
    seen, state = defaultdict(set), {"unread": defaultdict(set), "partly": defaultdict(set)}
    with gzip.open(C4 / "cust4_observations.tsv.gz", "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if (r["row_kind"] != "entry" or r["mapping_basis"] == "not_commodity"
                    or r["origin_as_printed"].strip().lower().startswith("ireland")):
                continue
            k = (r["vol_id"], r["image_seq"], r["row_idx"])
            seen[r["year"]].add(k)
            for m, f in FIELD.items():
                if r[f]:
                    lines[m][r["year"], k][r["destination"]] = float(r[f])
            flags = r["qa_flags"].split(";")
            if "value_partly_read" in flags:
                state["partly"][r["year"]].add(k)
            elif not (r["value_pounds"] or r["real_value_pounds"]) and any(f in flags for f in UNREAD):
                state["unread"][r["year"]].add(k)
    total = {m: Counter() for m in FIELD}
    for m in FIELD:
        for (year, _), divs in lines[m].items():
            total[m][year] += line_total(divs)
    withheld = {r["year"] for r in read_tsv(C4 / "curated_cust4_withheld.tsv") if not r["concept_id"]}
    printed = read_tsv(C4 / "curated_printed_import_totals.tsv")
    for i, p in enumerate(printed, 2):
        if p["measure"] not in FIELD or not p["source"].strip():
            raise SystemExit(f"curated_printed_import_totals.tsv line {i}: unknown measure or no source")
    out = []
    for p in printed:
        y, m = p["year"], p["measure"]
        if y not in seen or not total[m][y]:
            continue
        t, g = int(p["total_pounds"]), total[m][y]
        out.append({"year": y, "measure": m, "printed_total": t, "ledger_total": round(g), "difference": round(g - t),
                    "percent_of_printed": f"{100 * g / t:.1f}", "lines": len(seen[y]),
                    "lines_value_unread": len(state["unread"][y]), "lines_value_partly_read": len(state["partly"][y]),
                    "year_withheld": "yes" if y in withheld else "", "source": p["source"]})
    with open(C4 / "cust4_year_coverage.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    off = lambda r: abs(float(r["percent_of_printed"]) - 100)
    late = [r for r in out if int(r["year"]) >= 1827 and not r["year_withheld"]]
    n = lambda lo, hi: sum(lo < off(r) <= hi for r in late)
    md = ["# CUST 4 against the printed totals of imports", "",
          "Written by `scripts/compare_cust4_national_totals.py`. Each year's ledger lines are added up and set against the",
          "total of United Kingdom imports published for that year (`curated_printed_import_totals.tsv`, taken from tables in",
          "*The Economist*). The published totals played no part in reading or correcting the ledgers.", "",
          f"From 1827, leaving out the years withheld, {len(late)} comparisons: {n(-1, 1)} within 1%, {n(1, 2.5)} between "
          f"1% and 2.5%, {n(2.5, 1000)} further off.", "",
          "Before 1827 the comparison is looser: the ledgers cover Great Britain and the published totals the United",
          "Kingdom, so goods landed in Ireland from abroad are missing from the ledgers.", "",
          "The ledger of 1854 (CUST 4/49) is arranged by article and ends at *Oil, Hemp Seed* (folio 206, \"END\"): everything",
          "after it in the alphabet (sugar, tea, timber, tobacco, wine, wool, and cotton under *Wool, Cotton*) is not in it.",
          "Its totals per article are whole; its totals for the year and the shares of countries are not.", "",
          "A total that agrees does not show that each line is right, since errors can cancel. A total that does not agree",
          "shows that lines are missing, unread or misread.", "",
          "| Year | Value | Printed total (£) | Ledger lines (£) | Share of printed | Lines unread | Partly read | |",
          "|---|---|---:|---:|---:|---:|---:|---|"]
    for r in out:
        md.append(f"| {r['year']} | {r['measure'].split('_')[0]} | {r['printed_total']:,} | {r['ledger_total']:,} | "
                  f"{r['percent_of_printed']}% | {r['lines_value_unread']} | {r['lines_value_partly_read']} | "
                  f"{'withheld' if r['year_withheld'] else ''} |")
    (C4 / "CUST4_VS_NATIONAL_TOTALS_REPORT.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[6:8]))
    for r in late:
        if off(r) > 1:
            print(r["year"], r["measure"], r["percent_of_printed"] + "%", f"{r['difference']:,}", "unread", r["lines_value_unread"])


if __name__ == "__main__":
    main()
