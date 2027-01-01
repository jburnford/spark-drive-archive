#!/usr/bin/env python3
"""Check the lines of each country in the CUST 4 ledgers against the total the ledger itself writes under them.

Most ledgers add up each country's goods and write the sum at the foot. Where the lines read here make that sum to the
pound, the value column of that country has been read correctly (a wrong reading would have to be made good by another
of the same size). Where they do not, a value was misread, or a line or page is missing. No figure is changed.

From 1870 a country that does not add up is also tried with the printed Annual Statement's figures for its lines
(cust4_vs_uktrade.tsv): `closes_with` names the line or two that, with the printed figure, make the country add up
when no other choice does. Both witnesses are independent of this layer's reading, and with totals moved by a random
amount almost nothing closes (1 of 1,930), so such figures go into curated_cust4_hand_checked_figures.tsv.

Input : layer2_llm/cust4/cust4_observations.tsv.gz, cust4_vs_uktrade.tsv
Output: layer2_llm/cust4/cust4_country_totals.tsv (one row per written total); prints the share that closes, by decade
"""
import csv
import gzip
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

C4 = Path(__file__).resolve().parent.parent / "layer2_llm" / "cust4"
CLOSES = 2.5                    # pounds: the shillings of each line are dropped or rounded in the total
COLUMNS = ["year", "destination", "origin_as_printed", "source_file", "image_seq", "lines", "lines_value_unread", "sum_of_lines",
           "written_total", "difference", "result", "closes_with"]


def printed_figures():
    out = {}
    with open(C4 / "cust4_vs_uktrade.tsv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["field"] == "value" and ";" not in r["record_id"]:
                out[r["record_id"]] = {float(x.rsplit(": ", 1)[1]) for x in r["printed_readings"].split("; ")}
    return out


def with_print(lines, short, printed):
    """The one choice of one or two lines whose printed figures make up the difference, or None."""
    other = [(i, n, n - v) for i, v in lines for n in printed.get(i, ()) if abs(n - v) > 2]
    for k in (1, 2):
        hits = [c for c in combinations(other, k) if len({x[0] for x in c}) == k and abs(short - sum(x[2] for x in c)) <= 1.5]
        if hits:
            return hits[0] if len(hits) == 1 else None
    return None


def main():
    csv.field_size_limit(10**9)
    printed, rows, run, vol = printed_figures(), [], defaultdict(list), None
    with gzip.open(C4 / "cust4_observations.tsv.gz", "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["vol_id"] != vol:
                run, vol = defaultdict(list), r["vol_id"]
            v, d = float(r["real_value_pounds"] or r["value_pounds"] or 0), r["destination"]
            if r["year"] < "1855":
                v = float(r["value_pounds"] or 0)
            if r["row_kind"] == "country_total":
                lines = run.pop(d, [])
                if v and lines:
                    s = sum(x for _, x in lines)
                    fix = with_print(lines, v - s, printed) if abs(v - s) > CLOSES and r["year"] >= "1870" else None
                    rows.append([r["year"], d, r["origin_as_printed"], r["source_file"], r["image_seq"], len(lines),
                                 sum(1 for _, x in lines if not x), f"{s:.0f}", f"{v:.0f}", f"{s - v:.0f}",
                                 "closes" if abs(v - s) <= CLOSES else "within 1%" if abs(v - s) <= v / 100 else "differs",
                                 "; ".join(f"{i}={n:.0f}" for i, n, _ in fix or ())])
            elif r["row_kind"] in ("entry", "repeated_line") and r["mapping_basis"] != "not_commodity":
                run[d].append((r["record_id"], v))
    with open(C4 / "cust4_country_totals.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(rows)
    by, pounds = defaultdict(Counter), defaultdict(Counter)
    for r in rows:
        for k in (r[0][:3] + "0s", "all"):
            by[k][r[10]] += 1; pounds[k][r[10]] += float(r[8])
    for k in sorted(by):
        n = sum(by[k].values())
        print(f"{k:6} {n:6,} totals  close {by[k]['closes']/n:4.0%}  within 1% {by[k]['within 1%']/n:4.0%}  differ {by[k]['differs']/n:4.0%}"
              f"   by value: close {pounds[k]['closes']/sum(pounds[k].values()):4.0%}, within 1% {pounds[k]['within 1%']/sum(pounds[k].values()):4.0%}")


if __name__ == "__main__":
    main()
