"""This layer's CUST 4 ledger figures (Gemini) against the printed Annual Statements of Trade as read by two open
vision-language models in the uk-trade-db project (github.com/jburnford/uk-trade-db): Chandra and Infinity-Parser,
each run over every volume. A trade year is printed in its own volume and again in the comparative columns of later
volumes (and in the Accounts of Trade and Navigation), so one ledger line can have several printed readings: two
engines times the printings of that year.

The printed statements were compiled from the ledgers, so for the same year, origin and commodity the figures should
agree, rounding and units aside (as in compare_cust4_printed.py, whose rules this uses). The printed readings are
machine readings of print, not truth: each engine misreads too. What counts is how the readings line up:

  - a printed reading agrees with the ledger reading: the ledger reading is borne out by an independent reading of
    an independent document (two readers would have to make the same slip);
  - two or more printed readings agree with each other and none with the ledger: the print is read the same way twice
    and the ledger reading differs; either this layer misread the ledger or the compilers changed the figure;
  - the printed readings disagree among themselves and none agrees with the ledger, or there is only one: undecided.

Matching never uses figures. A printed line belongs to a concept when its label (group and article) is the label of
that concept in Layer 1's registry or a ledger heading this layer mapped to it (labels that point to two concepts are
dropped); the origin is matched on its first two words without small words. Only keys with one ledger line, and one
line per printed reading, are compared.

Inputs: layer2_llm/cust4/cust4_observations.tsv.gz and the uk-trade-db DuckDB (OE_UKTRADE_DB, default
~/uk_trade_db/db/uk_trade.duckdb: the raw per-engine tables country_obs, country_obs_inf, country_obs_tn,
country_obs_tn_inf). Outputs (layer2_llm/cust4/): cust4_vs_uktrade.tsv and CUST4_VS_UKTRADE_REPORT.md.
"""
import csv
import gzip
import os
import re
import sys
from collections import Counter, defaultdict
from math import sqrt
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from compare_cust4_printed import (CHECK_ANSWERS, CHECK_SHEET, check_sheet_rows, classify, ledger_amount,  # noqa: E402,F401
                                   ledger_value, origin_key)

OUT = ROOT / "layer2_llm" / "cust4"
OBS = OUT / "cust4_observations.tsv.gz"
REGISTRY = ROOT / "human_trade" / "layer1_human" / "grounding" / "htc_id_registry.tsv"
DB = Path(os.environ.get("OE_UKTRADE_DB", str(Path.home() / "uk_trade_db" / "db" / "uk_trade.duckdb")))
TABLES = {"country_obs": "Chandra", "country_obs_inf": "Infinity", "country_obs_tn": "Chandra",
          "country_obs_tn_inf": "Infinity"}
LABEL_SMALL = {"of", "and", "the", "or", "a", "in", "for", "to", "including", "all", "sorts"}
AGREE = {"agree", "agree, rounded", "other unit"}
OUTCOMES = ["a printed reading agrees",
            "printed readings agree with each other, not with the ledger",
            "printed readings disagree, none with the ledger",
            "one printed reading, differing"]


def norm_label(s):
    s = re.sub(r"(\w)-\s+(\w)", r"\1\2", (s or "").lower().replace("&", " and "))
    words = [re.sub(r"[^a-z]", "", w) for w in s.split()]
    return "".join(w for w in words if w and w not in LABEL_SMALL)


def label_keys(group, article):
    g, a = (group or "").strip(), (article or "").strip()
    keys = [norm_label(f"{g} {a}"), norm_label(f"{a} {g}")] if a else [norm_label(g)]
    if a:
        keys.append(norm_label(a))
    return [k for k in keys if k]


def concept_lookup(ledger_rows):
    seen = defaultdict(set)
    for r in csv.DictReader(open(REGISTRY, encoding="utf-8"), delimiter="\t"):
        seen[norm_label(r["commodity_as_printed"])].add(r["concept_id"])
    for r in ledger_rows:
        for lab in (r["heading_full"], r["heading_core"], f'{r["commodity_group_as_printed"]} {r["heading_full"]}'):
            if norm_label(lab):
                seen[norm_label(lab)].add(r["concept_id"])
    return {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}


def printed_number(v):
    if v is None:
        return None
    return int(v) if float(v).is_integer() else None


def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def main():
    ledger_rows = []
    with gzip.open(OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["row_kind"] == "entry" and r["concept_id"] and "1868" <= r["year"] <= "1900":
                ledger_rows.append(r)
    years = sorted({int(r["year"]) for r in ledger_rows})
    lookup = concept_lookup(ledger_rows)
    ledger = defaultdict(list)
    for r in ledger_rows:
        ledger[(int(r["year"]), origin_key(r["origin_as_printed"]), r["concept_id"])].append(r)

    con = duckdb.connect(str(DB), read_only=True)
    readings = defaultdict(lambda: defaultdict(list))  # key -> (engine, volume) -> [(quantity, value, unit, label)]
    unmapped = Counter()
    for table, engine in TABLES.items():
        q = (f"select volume, article_group, article, country_raw, unit, year, quantity, value from {table} "
             f"where flow = 'import' and year in ({','.join(map(str, years))})")
        for vol, grp, art, country, unit, year, qty, val in con.execute(q).fetchall():
            c = next((lookup[k] for k in label_keys(grp, art) if k in lookup), None)
            if not c:
                unmapped[(grp, art)] += 1
                continue
            if (unit or "").strip().lower() in ("value", "£", "val"):
                qty = None
            readings[(year, origin_key(country or ""), c)][(engine, vol)].append(
                (qty, val, unit, f"{grp or ''} / {art or ''}".strip(" /")))

    rows = []
    for key in sorted(k for k in readings if k in ledger):
        if len(ledger[key]) != 1:
            continue
        l = ledger[key][0]
        wit = {w: v[0] for w, v in readings[key].items() if len(v) == 1}  # a witness with two lines is ambiguous
        if not wit:
            continue
        v_line = ledger_value((l["real_value_as_printed"] or l["value_as_printed"]).strip())  # the line's £ value
        for field, fi in (("amount", 0), ("value", 1)):
            ls = (l["amount_as_printed"] if field == "amount" else
                  l["real_value_as_printed"] or l["value_as_printed"]).strip()  # values after 1854 are real values
            x = ledger_amount(ls, l["unit_norm"]) if field == "amount" else ledger_value(ls)
            if x is None or x == 0:
                continue
            got = [(w, printed_number(v[fi])) for w, v in sorted(wit.items())]
            got = [(w, n) for w, n in got if n is not None]
            if not got:
                continue
            cls = {w: classify(x, n) for w, n in got}
            nums = Counter(n for _, n in got)
            agreeing = [w for w in cls if cls[w] in AGREE]
            if agreeing:
                outcome = OUTCOMES[0]
            elif len(got) == 1:
                outcome = OUTCOMES[3]
            elif len(nums) == 1:
                outcome = OUTCOMES[1]
            else:
                outcome = OUTCOMES[2]
            top, top_n = nums.most_common(1)[0]
            engines = {w[0] for w, n in got if n == top}
            # pounds the difference moves: a value's own difference; a quantity's priced at the line's unit price
            # (the line's value over the larger of the two quantities)
            stake = ""
            if outcome != OUTCOMES[0]:
                if field == "value":
                    stake = f"{abs(float(x) - top):.0f}"
                elif v_line and top > 0 and classify(x, top) not in AGREE:
                    # priced at the lower of the two implied unit prices, so a quantity difference never counts
                    # for more than the line's value however far apart the two figures are
                    stake = f"{abs(float(x) - top) * float(v_line) / max(float(x), top):.0f}"
            rows.append({"year": key[0], "origin": l["origin_as_printed"], "concept_id": key[2],
                         "heading": l["heading_full"], "field": field, "unit": l["unit_norm"],
                         "ledger_reading": ls, "printed_readings": "; ".join(f"{w[0]} {w[1]}: {n}" for w, n in got),
                         "n_readings": len(got), "n_agreeing": len(agreeing), "outcome": outcome,
                         "printed_modal": top, "modal_engines": "+".join(sorted(engines)),
                         "modal_class": classify(x, top),
                         "rel_diff": f"{abs(float(x) - top) / max(float(x), top, 1e-9):.4f}",
                         "line_value": f"{float(v_line):.0f}" if v_line else "", "pounds_at_stake": stake,
                         "record_id": l["record_id"], "tna_ref": l["tna_ref"], "ledger_page": l["ledger_page"]})
    with open(OUT / "cust4_vs_uktrade.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    report(rows, years, ledger, unmapped, ledger_rows)


def report(rows, years, ledger, unmapped, ledger_rows):
    def table(sel):
        out = ["| Year | Figures | " + " | ".join(OUTCOMES) + " | Borne out |", "|---" * (len(OUTCOMES) + 3) + "|"]
        for y in sorted({r["year"] for r in sel}) + ["All"]:
            s = sel if y == "All" else [r for r in sel if r["year"] == y]
            if not s:
                continue
            c = Counter(r["outcome"] for r in s)
            out.append(f"| {y} | {len(s):,} | " + " | ".join(f"{c[k]:,}" for k in OUTCOMES) +
                       f" | {100 * c[OUTCOMES[0]] / len(s):.1f}% |")
        return out

    def flagged_section(sel):
        f = [r for r in sel if r["outcome"] == OUTCOMES[1]]
        n = len(sel)
        if not n:
            return []
        lo, hi = wilson(len(f), n)
        bands = [(0.01, "under 1%"), (0.10, "1–10%"), (1.01, "10% or more")]
        by = Counter(next(b for t, b in bands if float(r["rel_diff"]) < t) for r in f)
        kinds = Counter(r["modal_class"] for r in f)
        two = sum(1 for r in f if "+" in r["modal_engines"])
        return [f"{len(f):,} of {n:,} figures ({100 * len(f) / n:.2f}%, 95% {100 * lo:.2f}–{100 * hi:.2f}%) are read "
                f"the same way in two or more printed readings and differently in the ledger; in {two:,} of them both "
                f"engines agree on the printed figure. By size of the difference: " +
                ", ".join(f"{b} {by[b]:,}" for _, b in bands) + ". By kind: " +
                ", ".join(f"{k} {v:,}" for k, v in kinds.most_common()) + ".\n"]

    def misreading(r):
        """A difference of the kind a misreading makes; larger ones are mostly lines matched to the wrong printed
        line, a matching fault, and are not weighed."""
        return r["modal_class"] in ("one digit differs", "differs by under 1%")

    def money_section(sel, what):
        """The differences weighed in pounds, against the value of the trade compared."""
        bands = [(100, "under £100"), (1_000, "£100–1,000"), (10_000, "£1,000–10,000"),
                 (100_000, "£10,000–100,000"), (float("inf"), "£100,000 or more")]
        band = lambda r: next(b for t, b in bands if float(r["pounds_at_stake"]) < t)
        out = [f"| Year | Trade compared | " + " | ".join(b for _, b in bands) +
               " | £ at stake, agreed print | Share of trade | £ at stake, undecided |", "|---" * (len(bands) + 5) + "|"]
        for y in sorted({r["year"] for r in sel}) + ["All"]:
            s = sel if y == "All" else [r for r in sel if r["year"] == y]
            total = sum(float(r["line_value"] or 0) for r in s)
            f = [r for r in s if r["outcome"] == OUTCOMES[1] and r["pounds_at_stake"] and misreading(r)]
            u = [r for r in s if r["outcome"] in OUTCOMES[2:] and r["pounds_at_stake"] and misreading(r)]
            c = Counter(band(r) for r in f)
            fs, us = sum(float(r["pounds_at_stake"]) for r in f), sum(float(r["pounds_at_stake"]) for r in u)
            out.append(f"| {y} | £{total:,.0f} | " + " | ".join(f"{c[b]:,}" for _, b in bands) +
                       f" | £{fs:,.0f} | {100 * fs / total if total else 0:.2f}% | £{us:,.0f} |")
        skipped = sum(1 for r in sel if r["outcome"] != OUTCOMES[0] and not misreading(r))
        return [f"### {what} weighed in pounds\n",
                "A percentage overstates an error on a small line: 90% of 100 lb is nothing in British trade, 10% "
                "of a million tons is a great deal. Here each difference is put in pounds sterling: a value's own "
                "difference, a quantity's priced at its line's unit price (the line's value over the larger of the "
                "two quantities, so no quantity difference counts for more than the line is worth). Only "
                "differences of the kind a misreading makes are weighed (one digit, or under 1%); the "
                f"{skipped:,} larger ones are mostly lines matched to the wrong printed line and are left out. The bands count the figures where two or more printed readings agree with each other "
                "and not with the ledger; 'Share of trade' is their pounds at stake over the value of all the lines "
                "compared that year (one ledger reading in about three such differences proved right on the page, "
                "so these are upper bounds on this layer's errors). The undecided column adds the figures with "
                "disagreeing or single printed readings.\n", *out, ""]

    amt = [r for r in rows if r["field"] == "amount"]
    val = [r for r in rows if r["field"] == "value"]
    n_keys = sum(1 for k in ledger if len(ledger[k]) == 1)
    lines = ["# CUST 4 ledgers (this layer) against the printed Annual Statements as read by two open models\n",
             "Generated by `scripts/compare_cust4_uktrade.py`; every figure is in `cust4_vs_uktrade.tsv`. The "
             "printed readings are the raw per-engine tables of uk-trade-db (Chandra and Infinity-Parser over the "
             "Annual Statements and the Accounts of Trade and Navigation): a trade year printed in several volumes "
             "has a reading per engine per printing. Rounding and units are set aside as in "
             "`compare_cust4_printed.py`.\n",
             f"Ledger years compared: {', '.join(map(str, sorted({r['year'] for r in rows})))}. Ledger lines with a "
             f"unique year, origin and concept: {n_keys:,}; with at least one printed reading: "
             f"{len({r['record_id'] for r in rows}):,}.\n",
             "## Quantities\n", *table(amt), "", *flagged_section(amt), *money_section(amt, "Quantities"),
             "## Values\n",
             "The ledgers and the print may value goods differently in some years, so a year where most values differ "
             "is a difference of method, not of reading.\n", *table(val), "", *flagged_section(val),
             *money_section([r for r in val if r["year"] != 1870], "Values (1870 left out: valued differently)")]
    lines += line_slip_section(rows, ledger_rows)
    lines += answers_section(rows)
    lines += ["## Printed labels not mapped to a concept\n",
              f"{len(unmapped):,} printed labels ({sum(unmapped.values()):,} lines) found no concept; the most "
              "frequent:\n", "| Printed label | Lines |", "|---|---|"]
    lines += [f"| {g} / {a} | {n:,} |" for (g, a), n in unmapped.most_common(25)]
    (OUT / "CUST4_VS_UKTRADE_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for name, sel in (("quantities", amt), ("values", val)):
        c = Counter(r["outcome"] for r in sel)
        print(f"{name} {len(sel):,}: " + ", ".join(f"{k} {c[k]:,}" for k in OUTCOMES))


def line_slip_section(rows, ledger_rows):
    """Wrong-line errors: a ledger figure that is exactly the printed figure of a line one or two rows away on the
    same ledger page, and not its own line's printed figure. Units are not set aside here (a multiple of 20 pairs
    unrelated figures); 1870 values are left out as valued differently."""
    by_id = {r["record_id"]: r for r in ledger_rows}
    at = {(r["vol_id"], r["image_seq"], int(r["row_idx"] or 0)): r for r in ledger_rows}
    printed = {(r["record_id"], r["field"]): int(r["printed_modal"]) for r in rows}
    exact = {"agree", "agree, rounded"}
    counts, hits = Counter(), []
    for r in rows:
        if r["field"] == "value" and r["year"] == 1870:
            continue
        l = by_id[r["record_id"]]
        x = (ledger_amount(l["amount_as_printed"].strip(), l["unit_norm"]) if r["field"] == "amount" else
             ledger_value((l["real_value_as_printed"] or l["value_as_printed"]).strip()))
        if not x:
            continue
        side = "agrees" if r["outcome"] == OUTCOMES[0] else "differs"
        counts[side] += 1
        own = int(r["printed_modal"])
        if classify(x, own) in exact:
            continue
        for d in (-2, -1, 1, 2):
            nb = at.get((l["vol_id"], l["image_seq"], int(l["row_idx"] or 0) + d))
            p = printed.get((nb["record_id"], r["field"])) if nb else None
            if p is None or p == own or p < 10 or classify(x, p) not in exact:
                continue
            nb_led = nb["amount_as_printed"] if r["field"] == "amount" else (nb["real_value_as_printed"] or
                                                                             nb["value_as_printed"])
            hits.append(f"| {r['year']} | {r['origin']} | {r['heading']} | {r['field']} | {r['ledger_reading']} | "
                        f"{own:,} | {d:+d}: {nb['heading_full']} | {nb_led.strip()} | {p:,} |")
            break
    n = sum(counts.values())
    out = ["## Wrong-line errors\n",
           "Does this layer ever give a line the figure of the line above or below it? A ledger figure is counted "
           "when it is exactly the printed figure of a line one or two rows away on the same ledger page and not "
           "its own line's printed figure. Only neighbours that themselves have a printed reading can be tested, so "
           "this grows with the matching.\n",
           f"Figures tested: {n:,} ({counts['differs']:,} that differ from their own line's print, "
           f"{counts['agrees']:,} that agree). Matching a neighbour's printed figure: {len(hits):,}.\n"]
    if hits:
        out += ["A match is a wrong-line error by this layer only if the neighbour's own ledger figure is not also "
                "the same number; where the neighbour's ledger figure is something else and its printed reading "
                "carries this line's figure, the slip is in the reading of the print.\n",
                "| Year | Origin | Heading | Field | Ledger | Own line's print | Neighbour | Neighbour's ledger | "
                "Neighbour's print |", "|---|---|---|---|---|---|---|---|---|", *hits]
    return out + [""]


def answers_section(rows):
    """How the model readings line up on the printed-statement rows already checked on the ledger page."""
    by_id = {r["record_id"]: r for r in rows if r["field"] == "amount"}
    sheet = [s for s in check_sheet_rows() if s.get("which_is_right") in ("1", "2")]
    if not sheet:
        return []
    out = ["## On the rows checked on the ledger page\n",
           "The one-digit differences against the hand transcription of the print (`cust4_vs_printed_to_check.csv`) "
           "that have a page answer, with how the model readings of the print line up.\n",
           "| Year | Ledger reading | Page answer | Printed readings | Outcome |", "|---|---|---|---|---|"]
    for s in sorted(sheet, key=lambda s: int(s["check_no"])):
        r = by_id.get(s["record_id"])
        chosen = s[f"reading_{s['which_is_right']}"]
        if not r:
            out.append(f"| {s['year']} | | {chosen} | (no model reading matched) | |")
            continue
        verdict = "ledger reading right" if chosen == r["ledger_reading"] else "ledger misread"
        out.append(f"| {r['year']} | {r['ledger_reading']} | {chosen} ({verdict}) | {r['printed_readings']} | "
                   f"{r['outcome']} |")
    return out + [""]


if __name__ == "__main__":
    main()
