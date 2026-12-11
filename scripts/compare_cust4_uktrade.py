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

Matching never uses figures (scripts/cust4_uktrade_labels.py):

  - every raw row of the per-engine tables is repaired on its own, so each engine's reading of each volume stays a
    separate witness (uk-trade-db's voted country_year_final is not used: it folds the witnesses into one);
  - a repaired printed label (group, article, unit) reaches a concept through curated_uktrade_label_crosswalk.tsv.
    A printed line and a ledger line are compared when both are the concept itself (relation exact), or when the
    crosswalk names the ledger line's own heading as the line the printed label is. No printed lines are summed;
  - a printed unit that measures something else than the ledger line's unit sets the reading aside;
  - the origin is the same origin by curated_uktrade_origin_crosswalk.tsv and this layer's origin crosswalk. Where
    the print gives one line for an origin the ledger keeps in parts (the United States, Russia, ...), the printed
    line is compared with the sum of the named ledger accounts, and those comparisons are reported apart;
  - only a ledger line that is the only one for its year, origin and line, and one line per printed reading, are
    compared.

Inputs: layer2_llm/cust4/cust4_observations.tsv.gz and the uk-trade-db DuckDB (OE_UKTRADE_DB, default
~/uk_trade_db/db/uk_trade.duckdb: the raw per-engine tables country_obs, country_obs_inf, country_obs_tn,
country_obs_tn_inf) with its reference/ directory. Outputs (layer2_llm/cust4/): cust4_vs_uktrade.tsv and
CUST4_VS_UKTRADE_REPORT.md.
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
import cust4_uktrade_labels as U  # noqa: E402
from compare_cust4_printed import (CHECK_ANSWERS, CHECK_SHEET, check_sheet_rows, classify, ledger_amount,  # noqa: E402,F401
                                   ledger_value)

OUT = ROOT / "layer2_llm" / "cust4"
OBS = OUT / "cust4_observations.tsv.gz"
AGREE = {"agree", "agree, rounded", "other unit"}
OUTCOMES = ["a printed reading agrees",
            "printed readings agree with each other, not with the ledger",
            "printed readings disagree, none with the ledger",
            "one printed reading, differing"]
# the comparison before the label repair and the crosswalks (commit 50978bb): ledger lines with a printed reading,
# of the ledger lines with a unique year, origin and concept; quantities and values compared
BEFORE = {"lines": 8765, "of": 52673, "quantities": 7295, "values": 8754}
# and before the wider matching of 2026-12-10 (headings the ledger words differently, headings with no concept yet)
BEFORE_WIDER = {"lines": 14881, "quantities": 10333, "values": 12233}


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
            if r["row_kind"] == "entry" and "1868" <= r["year"] <= "1900":
                ledger_rows.append(r)
    years = sorted({int(r["year"]) for r in ledger_rows})
    origins = U.Origins()
    stats = Counter()
    ledger = defaultdict(list)  # (year, origin id, line) -> ledger rows
    for r in ledger_rows:
        o = origins.origin_id(r["origin_as_printed"])
        if o:
            for line in set(U.ledger_lines(r)):
                ledger[(int(r["year"]), o, line)].append(r)

    printed = U.read_printed(years)
    stats["rows read (every year these volumes print)"] = len(printed)
    stats.update(U.repair(printed, origins.stands_alone))
    crosswalk = U.load_label_crosswalk()
    printed_origins = set()
    unmapped = Counter()
    # ledger record ids (one, or the parts of a summed origin) -> witness -> [(quantity, value, unit, label)]
    readings = defaultdict(lambda: defaultdict(list))
    sums = {}
    for p in printed:
        if p["year"] not in years or U.lkey(p["country"]) == "total":
            continue
        stats["printed lines in the ledger years"] += 1
        if p["skip"]:
            stats[f"printed lines set aside: {p['skip']}"] += 1
            continue
        o = origins.origin_id(p["country"] or "")
        if o:
            printed_origins.add((p["year"], o))
        unit = U.unit_key(p["unit"])
        row = U.crosswalk_row(crosswalk, p["group"], p["article"], unit)
        lines = U.printed_lines(row)
        if not lines:
            unmapped[(U.lkey(p["group"]), U.lkey(p["article"]))] += 1
            continue
        stats["printed lines mapped to a concept"] += 1
        if not o:
            stats["printed lines mapped, without a single origin (totals, 'Other Countries')"] += 1
            continue
        whole = origins.sums.get((o, p["year"]))
        targets = []
        for part in (whole[0] if whole else (o,)):
            found = {r["record_id"]: r for line in lines for r in ledger.get((p["year"], part, line), [])}
            if len(found) > 1:
                targets = None  # more than one ledger line could be this printed line
                break
            targets += list(found.values())
        if not targets:
            stats["printed lines mapped, no single ledger line for the origin and year"] += 1
            continue
        if any(U.units_conflict(unit, U.unit_key(t["unit_norm"])) for t in targets):
            stats["printed lines set aside: unit measures something else than the ledger line's"] += 1
            continue
        # a whole set against its parts is a comparison of its own, even where the ledger has one part only
        key = (whole[1] if whole else "",) + tuple(sorted(t["record_id"] for t in targets))
        sums[key] = (targets, whole[1] if whole else "")
        qty = None if unit == "value" else p["quantity"]
        readings[key][(p["engine"], p["volume"])].append(
            (qty, p["value"], p["unit"], f'{p["group"] or ""} / {p["article"] or ""}'.strip(" /")))

    rows = []
    for key in sorted(readings):
        targets, rule = sums[key]
        wit = {w: v[0] for w, v in readings[key].items() if len(v) == 1}  # a witness with two lines is ambiguous
        if not wit:
            continue
        l = targets[0]
        for field, fi in (("amount", 0), ("value", 1)):
            xs, shown = [], []
            for t in targets:
                ls = (t["amount_as_printed"] if field == "amount" else
                      t["real_value_as_printed"] or t["value_as_printed"]).strip()  # values after 1854 are real values
                xs.append(ledger_amount(ls, t["unit_norm"]) if field == "amount" else ledger_value(ls))
                shown.append(ls)
            if any(x is None for x in xs) or (field == "amount" and len({t["unit_norm"] for t in targets}) > 1):
                continue
            x = sum(xs)
            if x == 0:
                continue
            got = [(w, printed_number(v[fi])) for w, v in sorted(wit.items())]
            got = [(w, n) for w, n in got if n is not None]
            if not got:
                continue
            parts = sum(1 for v in xs if v.denominator != 1)

            def cls_of(n):
                c = classify(x, n)
                # each account is rounded before the print adds them up: allow one unit for each rounded part
                if c not in AGREE and parts > 1 and abs(float(x) - n) < parts:
                    return "agree, rounded"
                return c
            cls = {w: cls_of(n) for w, n in got}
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
            # (the line's value over the larger of the two quantities, so it never counts for more than the line)
            vs = [ledger_value((t["real_value_as_printed"] or t["value_as_printed"]).strip()) for t in targets]
            v_line = sum(vs) if all(v is not None for v in vs) else None
            stake = ""
            if outcome != OUTCOMES[0]:
                if field == "value":
                    stake = f"{abs(float(x) - top):.0f}"
                elif v_line and top > 0 and cls_of(top) not in AGREE:
                    stake = f"{abs(float(x) - top) * float(v_line) / max(float(x), top):.0f}"
            rows.append({"year": int(l["year"]), "origin": " + ".join(t["origin_as_printed"] for t in targets),
                         "concept_id": l["concept_id"], "heading": l["heading_full"], "field": field,
                         "unit": l["unit_norm"], "ledger_reading": " + ".join(shown),
                         "printed_readings": "; ".join(f"{w[0]} {w[1]}: {n}" for w, n in got),
                         "n_readings": len(got), "n_agreeing": len(agreeing), "outcome": outcome,
                         "printed_modal": top, "modal_engines": "+".join(sorted(engines)),
                         "modal_class": cls_of(top),
                         "rel_diff": f"{abs(float(x) - top) / max(float(x), top, 1e-9):.4f}",
                         "line_value": f"{float(v_line):.0f}" if v_line else "", "pounds_at_stake": stake,
                         "printed_label": min(Counter(v[3] for v in wit.values()).items(),
                                              key=lambda t: (-t[1], t[0]))[0],
                         "origin_rule": rule, "ledger_lines": len(targets),
                         "record_id": ";".join(t["record_id"] for t in targets), "tna_ref": l["tna_ref"],
                         "ledger_page": l["ledger_page"]})
    with open(OUT / "cust4_vs_uktrade.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, list(rows[0].keys()), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    # what the print could carry: ledger lines whose origin the print names that year (itself or within a whole)
    named = set(printed_origins)
    for (whole, y), (parts, _) in origins.sums.items():
        if (y, whole) in printed_origins:
            named |= {(y, p) for p in parts}
    reach = sum(1 for r in ledger_rows if (int(r["year"]), origins.origin_id(r["origin_as_printed"])) in named)
    report(rows, ledger_rows, reach, unmapped, stats)


def report(rows, ledger_rows, reach, unmapped, stats):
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

    one = [r for r in rows if not r["origin_rule"]]
    summed = [r for r in rows if r["origin_rule"]]
    amt = [r for r in one if r["field"] == "amount"]
    val = [r for r in one if r["field"] == "value"]
    ids_one = {r["record_id"] for r in one}
    ids_sum = {i for r in summed for i in r["record_id"].split(";")}
    n_all = len(ledger_rows)
    found = len(ids_one | ids_sum)
    sha, dirty = U.uktrade_commit()
    lines = ["# CUST 4 ledgers (this layer) against the printed Annual Statements as read by two open models\n",
             "Generated by `scripts/compare_cust4_uktrade.py`; every figure is in `cust4_vs_uktrade.tsv`. The "
             "printed readings are the raw per-engine tables of uk-trade-db (Chandra and Infinity-Parser over the "
             "Annual Statements and the Accounts of Trade and Navigation): a trade year printed in several volumes "
             "has a reading per engine per printing. Rounding and units are set aside as in "
             "`compare_cust4_printed.py`. Matching is by label, unit and origin only, never by figures "
             "(`scripts/cust4_uktrade_labels.py`, `curated_uktrade_label_crosswalk.tsv`, "
             "`curated_uktrade_article_groups.tsv`, `curated_uktrade_group_names.tsv`, "
             "`curated_uktrade_origin_crosswalk.tsv`).\n",
             f"uk-trade-db commit `{sha}`{' (reference/ with uncommitted changes)' if dirty else ''}"
             f"{': its own label repair (scripts/repair_labels.py) is read, and this layer repairs on top of it' if U.UPSTREAM_REPAIRED else ''}"
             ".\n",
             "## How many ledger lines find their printed line\n",
             f"Ledger years compared: {', '.join(map(str, sorted({r['year'] for r in rows})))}. The print gives a "
             "line of its own only to the main commodities and the main origins of each; the rest it gathers under "
             "'Other Countries' and unenumerated headings, so most ledger lines have no printed line to find.\n",
             "| | Ledger lines |", "|---|---|",
             f"| Entries, {min(r['year'] for r in ledger_rows)}–{max(r['year'] for r in ledger_rows)} "
             f"({sum(1 for r in ledger_rows if r['concept_id']):,} with a concept; one without is reached by its "
             f"heading's words alone) | {n_all:,} |",
             f"| of them, from an origin the print names that year (by itself or within a whole) | {reach:,} |",
             f"| with at least one printed reading | {found:,} ({100 * found / n_all:.1f}% of all, "
             f"{100 * found / reach:.1f}% of those from a named origin) |",
             f"| – compared line for line | {len(ids_one):,} |",
             f"| – compared as parts of an origin the print gives whole | {len(ids_sum - ids_one):,} |",
             f"| Before the label repair and the crosswalks | {BEFORE['lines']:,} (of {BEFORE['of']:,} with a unique "
             f"year, origin and concept; {BEFORE['quantities']:,} quantities and {BEFORE['values']:,} values) |",
             f"| Before the wider matching of headings (2026-12-10) | {BEFORE_WIDER['lines']:,} "
             f"({BEFORE_WIDER['quantities']:,} quantities and {BEFORE_WIDER['values']:,} values line for line) |", "",
             "| The printed side, in the ledger years | Lines |", "|---|---|"]
    lines += [f"| {k} | {v:,} |" for k, v in sorted(stats.items(), key=lambda t: -t[1]) if k.startswith("printed")]
    lines += ["", "The label repair runs over every row of the volumes read, in reading order, before any year is "
              "picked out. A row may be touched by more than one repair; a row 'given the ledger's group' had a "
              "stale heading or only a differently worded one.\n",
              "| Label repair | Rows |", "|---|---|"]
    lines += [f"| {k} | {v:,} |" for k, v in sorted(stats.items(), key=lambda t: -t[1]) if k.startswith("rows")]
    lines += ["",
              "## Quantities, line for line\n", *table(amt), "", *flagged_section(amt),
              *money_section(amt, "Quantities"),
              "## Values, line for line\n",
              "The ledgers and the print may value goods differently in some years, so a year where most values differ "
              "is a difference of method, not of reading.\n", *table(val), "", *flagged_section(val),
              *money_section([r for r in val if r["year"] != 1870], "Values (1870 left out: valued differently)"),
              "## Origins the print gives whole\n",
              "Where the print has one line for an origin that the ledger keeps as several accounts "
              "(`curated_uktrade_origin_crosswalk.tsv`, kind sum_of), the printed line is set against the sum of the "
              "ledger's accounts. An agreement bears out every account in the sum; a difference may also be an "
              "account this layer lacks or files under another heading, so these are kept apart from the tables "
              "above.\n",
              "### Quantities\n", *table([r for r in summed if r["field"] == "amount"]), "",
              "### Values\n", *table([r for r in summed if r["field"] == "value"]), ""]
    by_rule = Counter(r["origin_rule"] for r in summed if r["field"] == "value")
    lines += ["| Whole and its parts | Values compared |", "|---|---|"] + \
             [f"| {k} | {v:,} |" for k, v in by_rule.most_common()] + [""]
    lines += line_slip_section(one, ledger_rows)
    lines += answers_section(one)
    lines += ["## Printed labels not mapped to a concept\n",
              f"{len(unmapped):,} repaired printed labels ({sum(unmapped.values()):,} lines) reach no concept "
              "(`cust4_uktrade_labels_unmapped.tsv` lists them with the nearest ledger headings); the most "
              "frequent:\n", "| Printed label (group / article, as keys) | Lines |", "|---|---|"]
    lines += [f"| {g} / {a} | {n:,} |" for (g, a), n in unmapped.most_common(25)]
    (OUT / "CUST4_VS_UKTRADE_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"ledger lines {n_all:,}; from a named origin {reach:,}; with a printed reading {found:,} "
          f"(line for line {len(ids_one):,}, in sums {len(ids_sum - ids_one):,})")
    for name, sel in (("quantities", amt), ("values", val), ("summed quantities", [r for r in summed if r["field"] == "amount"]),
                      ("summed values", [r for r in summed if r["field"] == "value"])):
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
