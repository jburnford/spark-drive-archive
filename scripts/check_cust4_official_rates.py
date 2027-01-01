#!/usr/bin/env python3
"""Find CUST 4 figures that look misread, from the fixed official rates of the years before 1856.

Until 1855 the ledgers' official value is the quantity times a rate that hardly ever changed, worked to the penny. So a
line whose value is not its quantity times the rate of its neighbours, but would be if one digit of the value or of the
quantity were another, was probably misread at that digit.

This is a list of lines to look at on the page, not of corrections. Of 24 such lines of £1,000 or more read on the page
(2027-01-01) the proposal was right for 18 and wrong for 6: the clerks sometimes priced a line wrongly themselves. A figure
is corrected only in curated_cust4_hand_checked_figures.tsv, on the page or where the country's written total agrees too
(`country_total` below says "closes").

A rate is taken from the lines of the same commodity and unit in the same year or the years next to it, and must fit at
least four of them to the penny.

Input : layer2_llm/cust4/cust4_observations.tsv.gz
Output: layer2_llm/cust4/cust4_official_rate_leads.tsv
"""
import csv
import gzip
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cust4_units  # noqa: E402

C4 = Path(__file__).resolve().parent.parent / "layer2_llm" / "cust4"
MIN_CHANGE, MIN_VALUE, MIN_LINES = 20, 100, 4          # a smaller change is as often a chance fit as a misreading
LSD = re.compile(r"^\s*£?\s*([\d,]+)(?:\.(\d{1,2}))?(?:\.(\d{1,2}))?\s*$")
COLUMNS = ["change_pounds", "year", "record_id", "origin_as_printed", "heading_full", "amount_read", "unit_norm", "value_read",
           "field", "figure_at_the_rate", "rate_pounds_per_unit", "lines_at_the_rate", "country_total", "source_file", "ledger_page"]


def pounds(s):
    m = LSD.match(s or "")
    return int(m[1].replace(",", "")) + int(m[2] or 0) / 20 + int(m[3] or 0) / 240 if m else None


def fits(q, v, rate):
    return abs(v - q * rate) <= 0.016 + abs(q * rate) * 1e-6


def rates(lines):
    """[(pounds per unit, lines it fits)], tried from the sixty largest lines."""
    out = []
    for b in sorted(lines, key=lambda x: -x["v"])[:60]:
        m = b["v"] / b["q"]
        if any(abs(m / r - 1) < 2e-4 for r, _ in out):
            continue
        at = [x for x in lines if x["v"] >= 5 and fits(x["q"], x["v"], m)]
        if len(at) >= MIN_LINES:
            out.append((sum(x["v"] for x in at) / sum(x["q"] for x in at), len(at)))
    return out


def one_digit(digits):
    for i, old in enumerate(digits):
        for new in "0123456789":
            if new != old and not (i == 0 and new == "0" and len(digits) > 1):
                yield digits[:i] + new + digits[i + 1:]


def proposals(x, known, scales):
    got = {}
    whole = str(int(x["v"] + 1e-6)); rest = x["v"] - int(whole)
    m = re.match(r"^([\d,]+)(.*)$", x["a"])
    for rate, n in known:
        for d in one_digit(whole):
            if fits(x["q"], int(d) + rest, rate):
                got["value", d + "".join("." + p for p in x["vp"].split(".")[1:])] = (int(d) + rest - x["v"], rate, n)
        for d in one_digit(m[1].replace(",", "")) if m else ():
            q = cust4_units.read_quantity(d + m[2], x["u"], scales)
            if q and q[1] and fits(float(q[1]), x["v"], rate):
                got["amount", d + m[2]] = ((float(q[1]) - x["q"]) * rate, rate, n)
    return got


def main():
    csv.field_size_limit(10**9)
    scales = cust4_units.load_scales()
    by_goods, run, shortfall = defaultdict(list), defaultdict(list), {}
    with gzip.open(C4 / "cust4_observations.tsv.gz", "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            y = int(r["year"])
            if y > 1855 or y == 1854:                                  # 1854's values are in pounds and tenths
                continue
            key = r["vol_id"], r["destination"]
            v = float(r["value_pounds"] or 0)
            if r["row_kind"] == "country_total":
                if v:
                    short = v - sum(w for _, w in run[key])
                    shortfall.update((i, short) for i, _ in run[key])
                run[key] = []
            if r["row_kind"] != "entry" or r["mapping_basis"] == "not_commodity":
                continue
            run[key].append((r["record_id"], v))
            a = r["amount_corrected"] or r["amount_as_printed"]
            if pounds(r["value_as_printed"]) is None or not v or not a or "[" in a:
                continue
            q = cust4_units.read_quantity(a, r["unit_norm"], scales)
            if not (q and q[1]) or q[0] in ("pound_sterling", "value"):
                continue
            by_goods[r["concept_id"] or re.sub(r"\W+", "", r["heading_core"].lower()), q[0]].append(
                dict(y=y, q=float(q[1]), v=v, a=a, u=r["unit_norm"], vp=r["value_as_printed"], r=r))
    out, st = [], Counter()
    for lines in by_goods.values():
        years = defaultdict(list)
        for x in lines:
            years[x["y"]].append(x)
        for y, here in years.items():
            known = rates([x for n in (y - 1, y, y + 1) for x in years.get(n, [])])
            for x in here:
                st["lines with a quantity and an official value"] += 1
                if not known:
                    st["no rate known"] += 1; continue
                if any(fits(x["q"], x["v"], m) for m, _ in known):
                    st["at the rate to the penny"] += 1; continue
                st["not at the rate"] += 1
                r = x["r"]
                if "figure_corrected_hand_checked" in r["qa_flags"] or x["v"] < MIN_VALUE:
                    continue
                got = proposals(x, known, scales)
                if len(got) != 1:
                    continue
                (field, new), (change, rate, n) = next(iter(got.items()))
                if abs(change) < MIN_CHANGE:
                    continue
                short = shortfall.get(r["record_id"])
                says = ("no total read" if short is None else "closes as read" if abs(short) <= 2.5 else
                        "closes" if field == "value" and abs(short - change) <= 2.5 else "does not close")
                out.append([round(abs(change)), y, r["record_id"], r["origin_as_printed"], r["heading_full"], x["a"], x["u"],
                            x["vp"], field, new, f"{rate:.5f}", n, says, r["source_file"], r["ledger_page"]])
                st[f"leads: {field}"] += 1; st[f"country total {says}"] += 1
    out.sort(key=lambda t: (-t[0], t[2]))
    with open(C4 / "cust4_official_rate_leads.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(COLUMNS)
        w.writerows(out)
    for k, n in st.items():
        print(f"{n:8,}  {k}")


if __name__ == "__main__":
    main()
