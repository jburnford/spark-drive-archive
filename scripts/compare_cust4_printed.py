"""This layer's CUST 4 ledger figures (Gemini) against the printed Annual Statements of Trade (House of Commons
Parliamentary Papers), as transcribed by hand in Layer 1's series "HCPP_Annual Statement of Trade".

The printed statements were compiled from the ledgers, so for the same year, place and commodity the two should
agree, except where the printed figure is rounded or the two are kept in different units. A difference is not
put down to either reader: it may be this layer's misreading of the ledger, the hand transcriber's of the print,
or the compilers' own. The aim is a measure of how often the ledger reading and the print agree, with rounding
and units set aside, and a list of the differences to check on the ledger page.

Matching: year, the destination United Kingdom, the origin (its printed name without small words, first two words)
and the commodity concept (Layer 1's registry for the print, this layer's concept for the ledger). Only keys with
one line on each side are compared; figures are never used to match.

Rounding: the printed statements give whole units (825 cwt where the ledger has 824 cwt 2 qr 13 lb; £24,346 where
it has £24,345 17s 6d). A printed whole number agrees with a ledger figure when it is the ledger figure rounded
down or up to a whole unit, whichever way the compilers rounded. A ledger figure with no parts below the whole
unit must agree exactly.

Checking: the quantities that differ in one digit go to cust4_vs_printed_to_check.csv, in the same form as the
two-readings check sheet (the ledger reading and the printed figure in an order fixed by a hash, so the checker does
not know which is which), for answering on the ledger page image with scripts/check_two_readings_app.py
(--sheet layer2_llm/cust4/cust4_vs_printed_to_check.csv, OE_CHECK_ANSWERS=<the printed answers log>). An answer
that the ledger page bears out this layer's reading puts the difference in the print, its transcription or the
compiling; one that bears out the printed figure is this layer's misreading.

Outputs (layer2_llm/cust4/): cust4_vs_printed.tsv (every compared figure, with its class),
cust4_vs_printed_to_check.csv and CUST4_VS_PRINTED_REPORT.md. Run by hand on spark (for the image paths):
OE_CUST4_ROOT=... python3 scripts/compare_cust4_printed.py
"""
import csv
import gzip
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from compare_cust4_two_readings import image_path, pence, radices, readings  # noqa: E402

OUT = ROOT / "layer2_llm" / "cust4"
OBS = OUT / "cust4_observations.tsv.gz"
HUMAN_OBS = ROOT / "human_trade" / "layer1_human" / "human_trade_observations.tsv.gz"
REGISTRY = ROOT / "human_trade" / "layer1_human" / "grounding" / "htc_id_registry.tsv"
SERIES = "HCPP_Annual Statement of Trade"
CHECK_SHEET = OUT / "cust4_vs_printed_to_check.csv"
CHECK_ANSWERS = Path(os.environ.get("OE_PRINTED_ANSWERS",
                                   "/mnt/data/jic823/oe_trial/check_answers/printed_answers.jsonl"))
SHEET_COLS = ["check_no", "year", "tna_ref", "ledger_page", "image_on_spark", "line_on_image", "line_above",
              "line_below", "origin", "heading", "division", "field", "unit", "pounds_at_stake", "stake_note",
              "reading_1", "reading_2", "which_is_right", "unsure", "figure_on_page", "notes", "record_id"]
SMALL_WORDS = {"vizt", "viz", "the", "of", "and", "including", "proper"}
# a printed figure that is the ledger figure times one of these is the same quantity in another unit
# (dozens of pairs and pairs, cwt and lb, quarters and bushels, scores, loads and feet)
UNIT_MULTIPLES = (4, 8, 12, 20, 50, 112)
CLASSES = ["agree", "agree, rounded", "other unit", "one digit differs", "differs by under 1%",
           "differs by 1% or more"]


def origin_key(name):
    words = [w for w in re.sub(r"[^a-z ]", "", name.lower().replace("&", "and")).split() if w not in SMALL_WORDS]
    return " ".join(words[:2])


def ledger_amount(s, unit):
    """The ledger quantity in whole units of its largest part, as a Fraction, and whether it has any smaller parts;
    None when the figure cannot be read as a number."""
    s = (s or "").split(";")[0].strip()
    r = readings(s, unit)
    if not r:
        return None
    rad = radices(unit)
    big = math.prod(rad) if rad else 1
    core = re.sub(r"\s+\d+/\d+$", "", s.replace(",", ""))
    if rad and len(core.split(".")) == len(rad) + 1:
        x = min(r) / big  # written in all its parts: the compound reading
    elif not rad and len(r) == 1:
        x = next(iter(r))
    else:
        return None
    return x


def ledger_value(s):
    p = pence(s)
    if p is not None:
        return Fraction(p, 960)
    s = (s or "").replace(",", "").strip()
    return Fraction(s) if re.fullmatch(r"\d+(\.\d+)?", s) else None


def printed_number(s):
    s = (s or "").replace(",", "").strip()
    if re.fullmatch(r"\d+", s):
        return int(s)
    if re.fullmatch(r"\d+\.\d+", s):
        return Fraction(s)
    return None


def classify(x, p):
    """x: the ledger figure in whole units (Fraction); p: the printed figure."""
    if x == p:
        return "agree"
    if isinstance(p, int) and x.denominator != 1 and p in (math.floor(x), math.ceil(x)):
        return "agree, rounded"
    a, b = float(x), float(p)
    lo, hi = min(a, b), max(a, b)
    if lo > 0 and any(abs(hi / lo - m) <= m * 0.005 for m in UNIT_MULTIPLES):
        return "other unit"
    sa, sb = str(math.floor(a)), str(math.floor(b))
    if len(sa) == len(sb) and sum(c != d for c, d in zip(sa, sb)) == 1:
        return "one digit differs"
    return "differs by under 1%" if (hi - lo) / hi < 0.01 else "differs by 1% or more"


def main():
    concept = {}
    for r in csv.DictReader(open(REGISTRY, encoding="utf-8"), delimiter="\t"):
        concept.setdefault(r["commodity_as_printed"].strip(), r["concept_id"])
    printed = defaultdict(list)
    with gzip.open(HUMAN_OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["series_name"] == SERIES and r["destination_as_printed"] == "United Kingdom":
                c = concept.get(r["commodity_as_printed"].strip())
                if c:
                    printed[(r["year_start"], origin_key(r["origin_as_printed"]), c)].append(r)
    years = {k[0] for k in printed}
    ledger = defaultdict(list)
    page = defaultdict(dict)  # (vol, image) -> row -> "origin: heading", to place a line on its image
    with gzip.open(OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["year"] not in years:
                continue
            page[(r["vol_id"], r["image_seq"])].setdefault(int(r["row_idx"] or 0),
                                                           f'{r["origin_as_printed"]}: {r["heading_full"]}'.strip(": "))
            if r["row_kind"] == "entry" and r["concept_id"]:
                ledger[(r["year"], origin_key(r["origin_as_printed"]), r["concept_id"])].append(r)
    rows = []
    for key in sorted(k for k in printed if k in ledger):
        if len(printed[key]) != 1 or len(ledger[key]) != 1:
            continue
        p, l = printed[key][0], ledger[key][0]
        for field in ("amount", "value"):
            ls, ps = l[f"{field}_as_printed"].strip(), p[f"{field}_as_printed"].strip()
            x = ledger_amount(ls, l["unit_norm"]) if field == "amount" else ledger_value(ls)
            n = printed_number(ps)
            if x is None or n is None:
                continue
            rows.append({"year": key[0], "origin": l["origin_as_printed"], "printed_origin": p["origin_as_printed"],
                         "concept_id": key[2], "heading": l["heading_full"], "printed_commodity": p["commodity_as_printed"],
                         "field": field, "unit": l["unit_norm"], "ledger_reading": ls, "printed": ps,
                         "class": classify(x, n), "record_id": l["record_id"], "printed_record_id": p["record_id"],
                         "tna_ref": l["tna_ref"], "ledger_page": l["ledger_page"],
                         "rel_diff": f"{abs(float(x) - float(n)) / max(float(x), float(n), 1e-9):.4f}",
                         "_l": (l["vol_id"], l["image_seq"], int(l["row_idx"] or 0))})
    cols = list(rows[0].keys())
    with open(OUT / "cust4_vs_printed.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, [c for c in cols if not c.startswith("_")], delimiter="\t", lineterminator="\n",
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    write_check_sheet([r for r in rows if r["field"] == "amount" and r["class"] == "one digit differs"], page)
    report(rows)


def check_sheet_rows():
    """The check sheet's rows with the logged answers laid over them."""
    if not CHECK_SHEET.exists():
        return []
    with open(CHECK_SHEET, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if CHECK_ANSWERS.is_file():
        log = {}
        for line in CHECK_ANSWERS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                a = json.loads(line)
                log[a["key"]] = a
        for r in rows:
            a = log.get("|".join((r["record_id"], r["field"], r["reading_1"], r["reading_2"])))
            if a:
                for f in ("which_is_right", "unsure", "figure_on_page", "notes"):
                    r[f] = a.get(f, "")
    return rows


def write_check_sheet(rows, page):
    old = {(r["record_id"], r["field"], frozenset((r["reading_1"], r["reading_2"]))): r for r in check_sheet_rows()}
    out = []
    for r in rows:
        vol, seq, row = r["_l"]
        flip = hashlib.sha256((r["record_id"] + r["field"] + "printed").encode()).digest()[0] % 2
        r1, r2 = (r["printed"], r["ledger_reading"]) if flip else (r["ledger_reading"], r["printed"])
        on = sorted(page.get((vol, seq), {}))
        i = on.index(row) if row in on else -1
        prev = old.get((r["record_id"], r["field"], frozenset((r1, r2))), {})
        out.append({"year": r["year"], "tna_ref": r["tna_ref"], "ledger_page": r["ledger_page"],
                    "image_on_spark": image_path(vol, seq) or prev.get("image_on_spark", ""),
                    "line_on_image": f"{i + 1} of {len(on)}" if i >= 0 else "",
                    "line_above": page[(vol, seq)].get(on[i - 1], "") if i > 0 else "",
                    "line_below": page[(vol, seq)].get(on[i + 1], "") if 0 <= i < len(on) - 1 else "",
                    "origin": r["origin"], "heading": r["heading"], "division": "United Kingdom", "field": r["field"],
                    "unit": r["unit"], "pounds_at_stake": "",
                    "stake_note": f"the two differ by {100 * float(r['rel_diff']):.1f}% of the figure",
                    "reading_1": r1, "reading_2": r2,
                    "which_is_right": prev.get("which_is_right", ""), "unsure": prev.get("unsure", ""),
                    "figure_on_page": prev.get("figure_on_page", ""), "notes": prev.get("notes", ""),
                    "record_id": r["record_id"], "_rel": float(r["rel_diff"])})
    out.sort(key=lambda x: (-x["_rel"], x["year"], x["record_id"]))  # largest difference first
    for n, x in enumerate(out, 1):
        x["check_no"] = n
    with open(CHECK_SHEET, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, SHEET_COLS, lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(out)


def report(rows):
    def table(sel, by):
        groups = sorted({by(r) for r in sel})
        c = {g: Counter(r["class"] for r in sel if by(r) == g) for g in groups}
        out = ["| | Figures | " + " | ".join(CLASSES) + " | Agree |", "|---" * (len(CLASSES) + 3) + "|"]
        for g in groups + ["All"]:
            cc = Counter(r["class"] for r in sel) if g == "All" else c[g]
            n = sum(cc.values())
            ok = cc["agree"] + cc["agree, rounded"] + cc["other unit"]
            out.append(f"| {g} | {n:,} | " + " | ".join(f"{cc[k]:,}" for k in CLASSES) +
                       f" | {100 * ok / n:.1f}% |")
        return out

    amt = [r for r in rows if r["field"] == "amount"]
    val = [r for r in rows if r["field"] == "value"]
    lines = ["# CUST 4 ledgers (this layer) against the printed Annual Statements of Trade\n",
             "Generated by `scripts/compare_cust4_printed.py`; every figure is in `cust4_vs_printed.tsv`.\n",
             "The printed statements (House of Commons Parliamentary Papers, transcribed by hand in Layer 1) were "
             "compiled from the ledgers. A difference is not put down to either side: it may be this layer's "
             "misreading of the ledger, the hand transcriber's of the print, or the compilers'. Rounding is set "
             "aside: a printed whole number agrees when it is the ledger figure rounded down or up to a whole unit. "
             "A printed figure that is the ledger's times 4, 8, 12, 20, 50 or 112 is the same quantity in another "
             "unit and counts as agreeing.\n",
             f"## Quantities\n", *table(amt, lambda r: r["year"]), "",
             f"## Values\n",
             "The ledgers and the print value goods differently in some years (the print's computed real values "
             "against the ledger's own column), so a year where most values differ is a difference of method, not "
             "of reading.\n", *table(val, lambda r: r["year"]), ""]
    lines += page_section(rows)
    (OUT / "CUST4_VS_PRINTED_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    c = Counter(r["class"] for r in amt)
    print(f"quantities {len(amt):,}: " + ", ".join(f"{k} {c[k]:,}" for k in CLASSES))


def page_section(rows):
    """What the ledger page says where the ledger reading and the print differ in one digit."""
    by_id = {(r["record_id"], r["field"]): r for r in rows}
    sheet = check_sheet_rows()
    c, done = Counter(), 0
    for s in sheet:
        a = s.get("which_is_right", "")
        if not a:
            continue
        done += 1
        r = by_id.get((s["record_id"], s["field"]))
        if not r:
            continue
        chosen = {"1": s["reading_1"], "2": s["reading_2"]}.get(a)
        if chosen == r["ledger_reading"]:
            c["the page bears out this layer's reading: the difference is in the print, its transcription or the "
              "compiling"] += 1
        elif chosen == r["printed"]:
            c["the page bears out the printed figure: this layer misread the ledger"] += 1
        elif a == "neither":
            c["the page has a third figure: this layer misread the ledger, and the print differs from it"] += 1
        elif a == "both":
            c["the page bears out both (a notation the comparison missed)"] += 1
        else:
            c[f"{a}"] += 1
    out = ["## Checked on the ledger page\n",
           f"The {len(sheet):,} quantities that differ in one digit are in `cust4_vs_printed_to_check.csv` for "
           f"checking on the ledger page image; {done:,} answered so far.\n"]
    if done:
        out += ["| On the ledger page | Figures |", "|---|---|"]
        out += [f"| {k} | {n:,} |" for k, n in c.most_common()]
        out.append("")
    return out


if __name__ == "__main__":
    main()
