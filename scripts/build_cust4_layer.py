#!/usr/bin/env python3
"""Build the Layer-2 (`llm_extracted`) CUST 4 ledger layer (TNA CUST 4, Ledgers of Imports under Countries).

Layer 2 is kept apart from Layer 1 (`human_transcribed`): its own directory, its own observations file.

Input : <root>/<vol_id>/<vol_id>_rows.csv, one file per ledger volume (root: $OE_CUST4_ROOT).
Output: layer2_llm/cust4/
          cust4_observations.tsv.gz   one row per ledger line and division of the kingdom
          cust4_headings.tsv          every distinct heading, how it was read, which concept it maps to and why
          cust4_units.tsv             every unit spelling and its normalised key
          cust4_repeated_images.tsv   page images transcribed twice, and the copy left out of the layer
          cust4_values_partly_read.tsv  values with unread digits that were used all the same, the witness that
                                      allowed it and the range they can lie in (qa flag value_partly_read)
          cust4_values_withheld.tsv   commodity-years whose value total is known to be short or wrong, left out of
                                      charts and maps (qa flag value_withheld or year_withheld); see
                                      mark_values_withheld and curated_cust4_withheld.tsv
  (row_kind: entry; country_total, the ledger's own total of a country; origin_total, a combined account whose
   parts are also entered that year, see curated_cust4_origin_totals.tsv; other_account,
   a section that is a different account, see curated_cust4_other_accounts.tsv; repeated_line, a line
   entered twice, see cust4_figure_corrections.tsv; facing_page, the right-hand page of an opening (1815, 1820b)
   that repeats the lines of the left-hand page; abstract_total, a line entered under an origin that is the
   ledger's own sum over countries (the abstract at the end of a volume, "United Kingdom", "All Countries",
   "Total"), see action 'total' in curated_cust4_origin_crosswalk.tsv; listed_no_entry. amount_corrected: a quantity corrected
   against a hand transcription or the ledger's abstract, the figure as read staying in amount_as_printed)
          cust4_origins.tsv           every printed country or place of origin and the place it is linked to
          cust4_review_queue.tsv      headings with no concept, largest first, with candidate concepts
          CUST4_INGEST_REPORT.md

Principles (same as the rest of the vocabulary):
  * The ledger wording is kept verbatim (`commodity_as_printed`, `commodity_group_as_printed`). Everything
    else is derived and says how.
  * Status wording (warehoused, free, British / foreign plantation) is read into `status_qualifiers`, so that
    "Wheat" and "Wheat, Warehoused" reach one concept without losing the distinction.
  * A heading reaches a concept by a recorded basis: a curated crosswalk row, an exact match to an existing
    customs heading, a rule, or matching figures in the hand transcription of the same ledger. Nothing is
    guessed: a heading with no basis stays unmapped and goes to the review queue.
  * Curated tables are guarded: a row whose concept label no longer matches the registry stops the build.
  * This layer never changes the vocabulary. New concepts are a separate, reviewed step.
"""
import csv
import gzip
import os
import re
import statistics
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cust4_units  # noqa: E402  one quantity reader shared with the site

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "layer2_llm" / "cust4"
GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
HUMAN_OBS = ROOT / "human_trade" / "layer1_human" / "human_trade_observations.tsv.gz"
SRC_ROOT = Path(os.environ.get("OE_CUST4_ROOT", "/mnt/data/jic823/tna_cust_ledgers/ocr_output"))
SERIES = "KEW_CUST 4"

# Column layout by ledger era. An unknown era or an unexpected column stops the build.
ERA_COLUMNS = {
    "era1": {
        "meta": ["vol_id", "era", "seq_num", "source_file", "year", "tna_ref", "ledger_page_num", "commodity",
                 "commodity_group", "country", "is_total_row", "row_idx", "unit"],
        # division -> (british bottoms qty, foreign bottoms qty, total qty, value, duty)
        "divisions": {
            "London": ("london_brit_qty", "london_for_qty", "london_total_qty", "london_value", None),
            "Out Ports": ("outports_brit_qty", "outports_for_qty", "outports_total_qty", "outports_value", None),
            "England": (None, None, "england_qty", "england_value", "england_duty"),
            "Scotland": (None, None, "scotland_qty", "scotland_value", "scotland_duty"),
            "Great Britain": (None, None, "gb_qty", "gb_value", "gb_duty"),
        },
        "ignored_if_empty": ["outports_total_qty_end"],
    },
    # 1820s layout: England, Scotland and Great Britain only; no London and Out Ports columns and no
    # British and foreign split.
    "era2": {
        "meta": ["vol_id", "era", "seq_num", "source_file", "year", "tna_ref", "ledger_page_num", "commodity",
                 "commodity_group", "country", "is_total_row", "row_idx", "unit"],
        "divisions": {
            "England": (None, None, "england_qty", "england_value", "england_duty"),
            "Scotland": (None, None, "scotland_qty", "scotland_value", "scotland_duty"),
            "Great Britain": (None, None, "gb_qty", "gb_value", "gb_duty"),
        },
        "ignored_if_empty": [],
    },
    # 1840s and 1850s layout: one set of columns for the whole United Kingdom, quantity by British and foreign ships,
    # official value and gross duty. The source file does not name the division; "United Kingdom" is the
    # ledger's scope at this date.
    "era3": {
        "meta": ["vol_id", "era", "seq_num", "source_file", "year", "tna_ref", "ledger_page_num", "commodity",
                 "commodity_group", "country", "is_total_row", "row_idx", "unit"],
        "divisions": {
            "United Kingdom": ("british_ships_qty", "foreign_ships_qty", "total_qty", "official_value",
                               "gross_duty"),
        },
        "ignored_if_empty": [],
    },
    # 1855 and 1860 layout: as era3, with a second value column. "Official value" is the old fixed-rate
    # valuation; "real value" is the computed real value the ledgers carry from 1854. The two are different
    # measures and are kept in separate columns. Values are written in whole pounds.
    "era4": {
        "meta": ["vol_id", "era", "seq_num", "source_file", "year", "tna_ref", "ledger_page_num", "commodity",
                 "commodity_group", "country", "is_total_row", "row_idx", "unit"],
        "divisions": {
            "United Kingdom": ("british_ships_qty", "foreign_ships_qty", "total_qty", "official_value",
                               "gross_duty", "real_value"),
        },
        "ignored_if_empty": [],
        "whole_pound_values": True,
    },
    # 1870 layout: one value column for the whole United Kingdom, the computed real value, in whole pounds;
    # no quantity, no split by flag, no official value and no duty. It is the same measure as the real value
    # of 1855 to 1865 (computed, not declared), so it goes in the real-value columns without a flag.
    "era5": {
        "meta": ["vol_id", "era", "seq_num", "source_file", "year", "tna_ref", "ledger_page_num", "commodity",
                 "commodity_group", "country", "is_total_row", "row_idx", "unit"],
        "divisions": {
            "United Kingdom": (None, None, None, None, None, "computed_real_value"),
        },
        "ignored_if_empty": [],
        "whole_pound_values": True,
    },
    # 1880s and 1890s layout: one quantity and one value for the United Kingdom, with no split by flag and
    # no official value. The value is the one declared by the importer, which replaced the computed real
    # value in 1871. It is written in the real-value columns, since both are current-price values and the
    # official value column must stay empty; each row is flagged `value_is_declared` so the change of
    # measure is never hidden. The 1890s volumes also say which part of a country's account a line stands in
    # (`duty_section`: free of duty, liable to duty); that is added to the line's status qualifiers.
    "era6": {
        "meta": ["vol_id", "era", "seq_num", "source_file", "year", "tna_ref", "ledger_page_num", "commodity",
                 "commodity_group", "country", "is_total_row", "row_idx", "unit"],
        "divisions": {
            "United Kingdom": (None, None, "quantity", None, None, "declared_value"),
        },
        "ignored_if_empty": [],
        "optional": ["duty_section"],
        "whole_pound_values": True,
        "value_flag": "value_is_declared",
    },
}

# Quantities are read by the reader shared with the site (cust4_units.py), from the curated unit tables.
UNIT_SCALES = cust4_units.load_scales()
UNIT_LEFT_OUT = cust4_units.load_left_out(scales=UNIT_SCALES)
SINGLE = [("unit", 1)]


def quantity_in_smallest_part(s, unit):
    """A quantity as an exact count of its family's base unit, or None when it cannot be read with certainty.
    Units in curated_cust4_unit_scales.tsv are read down their chain of parts; money written in the quantity column
    is read in pence; any other unit only as a single plain number (enough to check British + foreign = total)."""
    if UNIT_LEFT_OUT.get(unit) == "value_in_quantity_column":
        return cust4_units.read_parts(s, cust4_units.MONEY)
    q = cust4_units.read_quantity(s, unit, UNIT_SCALES)
    return q[1] if q else cust4_units.read_parts(s, SINGLE) if unit not in UNIT_SCALES else None

OBS_COLUMNS = [
    "record_id", "extraction_layer", "source_file", "vol_id", "tna_ref", "image_seq", "ledger_page", "row_idx",
    "series_name", "year", "commodity_group_as_printed", "commodity_as_printed", "heading_full", "heading_core",
    "status_qualifiers", "origin_as_printed", "destination", "row_kind", "qty_british_bottoms",
    "qty_foreign_bottoms", "qty_total_as_printed", "amount_as_printed", "amount_basis", "amount_numeric", "amount_corrected",
    "unit_as_printed", "unit_norm", "value_as_printed", "value_pounds", "real_value_as_printed",
    "real_value_pounds", "duty_as_printed", "duty_pounds",
    "concept_id", "concept_label", "mapping_basis", "mapping_relation", "qa_flags",
]

# Words that only ever head a class of goods in the ledger. A heading "Corn, Wheat" is the grain itself.
CLASS_ONLY_GROUPS = {"corn", "animals living"}


def norm_key(s):
    s = (s or "").strip().lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def singular(tok):
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith("ss"):
        return tok[:-1]
    return tok


def loose_key(s):
    """Order-free, number-free key: used only to propose candidates and for rule matching on full token sets."""
    return " ".join(sorted({singular(t) for t in norm_key(s).split() if t not in {"and", "or", "of", "the"}}))


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def load_abbreviations():
    rows = read_tsv(OUT / "curated_cust4_abbreviations.tsv")
    quals, words = [], []
    for r in rows:
        rx = re.compile(r["pattern"], re.I)
        (quals if r["kind"] == "qualifier" else words).append((rx, r["replacement"]))
    return quals, words


def clean_group(g):
    # "Wood and Timber, continued" is the same class heading carried over a page
    g = re.sub(r"[\s,(\-—–]*\bcontinued\b\.?\)?\s*$", "", (g or "").strip(), flags=re.I)
    g = re.sub(r"\s*[—–;]\s*", ", ", g)
    return re.sub(r"\s+", " ", g).strip(" ,")


def full_heading(group, commodity):
    """Join the class heading written in the margin with the line beneath it, unless the line repeats it."""
    c = re.sub(r"\s+", " ", (commodity or "").strip())
    g = clean_group(group)
    if not g:
        return c
    segs = [x.strip() for x in g.split(",") if x.strip()]
    if norm_key(c).startswith(norm_key(segs[0])):
        return c
    # margin heading "Wood - Masts" over the line "Masts, Yards & Bowsprits ...": do not repeat "Masts"
    if len(segs) > 1 and norm_key(c).startswith(norm_key(segs[-1])):
        segs = segs[:-1]
    return f"{', '.join(segs)}, {c}"


def read_heading(heading, quals, words):
    """-> (core heading for matching, sorted status qualifiers). The verbatim heading is kept elsewhere."""
    s = heading.replace("*", " ")
    found = []
    for rx, name in quals:
        if rx.search(s):
            found.append(name)
            s = rx.sub(" ", s)
    for rx, rep in words:
        s = rx.sub(rep, s)
    s = re.sub(r"\(\s*\)", " ", s)
    s = re.sub(r"\s+,", ",", s)
    s = re.sub(r",(\s*,)+", ",", s)
    s = re.sub(r"\s+", " ", s).strip(" ,.;")
    return s, sorted(set(found))


def lsd_to_pounds(s, whole_pounds=False, tenths=False):
    """'117.1.8' (pounds.shillings.pence) -> decimal pounds, or ('', flag). With whole_pounds (ledgers that
    write values in pounds only), a plain number is that many pounds; with tenths (the official values of 1854),
    114.7 is pounds and tenths of a pound."""
    s = (s or "").strip()
    if not s or s.lower() == "nil":
        return "", ""
    if whole_pounds and re.fullmatch(r"\d+", s):
        return s, ""
    if tenths and re.fullmatch(r"\d+\.\d", s):
        return s, ""
    m = re.fullmatch(r"(\d+)\.(\d{1,2})\.(\d{1,2})(?: (1/4|1/2|3/4))?", s)
    if not m:
        return "", "value_not_lsd"
    l, sh, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    d += {"1/4": 0.25, "1/2": 0.5, "3/4": 0.75}.get(m.group(4), 0)
    if sh >= 20 or d >= 12:
        return "", "value_lsd_out_of_range"
    return f"{l + sh / 20 + d / 240:.5f}".rstrip("0").rstrip("."), ""


def plain_number(s):
    s = (s or "").strip()
    return s if re.fullmatch(r"\d+", s) else ""


def unit_norm(u):
    u = (u or "").strip().lower()
    u = re.sub(r"[.,;:]+", " ", u)
    toks = []
    for t in u.split():
        t = {"lbs": "lb", "qrs": "qr", "galls": "gal", "gall": "gal", "gallons": "gal", "gallon": "gal",
             "gals": "gal", "hhds": "hhd", "tuns": "tun", "bus": "bush", "bu": "bush", "bushels": "bush",
             "bushel": "bush", "bush": "bush", "nos": "no", "yds": "yd", "yards": "yd", "ins": "in",
             "doz": "doz", "dozen": "doz", "lds": "load", "loads": "load", "load": "load", "feet": "ft",
             "vessels": "ves", "vessel": "ves"}.get(t, t)
        toks.append(t)
    return " ".join(toks)


def load_registry():
    reg = {}
    for r in read_tsv(GROUND / "htc_id_registry.tsv"):
        reg[r["concept_id"]] = r["commodity_as_printed"]
    return reg


def load_vocabulary_labels(reg):
    """Labels of every concept a ledger heading may be mapped to: the customs registry, the document-attested
    tier and the ledger-attested tier (concepts minted from ledger headings)."""
    import json
    labels = dict(reg)
    for name in ("document_attested_concepts.jsonl", "ledger_attested_concepts.jsonl", "journal_attested_concepts.jsonl"):
        path = GROUND / name
        if path.exists():
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip():
                        c = json.loads(line)
                        labels[c["concept_id"]] = c["skos_prefLabel"]
    return labels


def load_class_prefixes(reg):
    """curated_cust4_class_prefixes.tsv: prefix_key, concept_id, concept_label (guard), rationale.
    A ledger line 'Tea, Bohea' that nothing else maps is a kind of the class concept named for 'tea'."""
    path = OUT / "curated_cust4_class_prefixes.tsv"
    out, problems = {}, []
    if not path.exists():
        return out
    for i, r in enumerate(read_tsv(path), 2):
        k = r["prefix_key"].strip()
        if not k or k != norm_key(k) or k in out:
            problems.append(f"line {i}: prefix_key {k!r} is empty, not normalised or repeated")
        if reg.get(r["concept_id"]) != r["concept_label"]:
            problems.append(f"line {i}: label guard {r['concept_label']!r} != registry {reg.get(r['concept_id'])!r}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        r["_line"], r["_used"] = i, 0
        out[k] = r
    if problems:
        raise SystemExit("curated_cust4_class_prefixes.tsv:\n  " + "\n  ".join(problems))
    return out


def load_class_remainders(reg):
    """curated_cust4_class_remainders.tsv: prefix_key, concept_id, concept_label (guard), action, rationale.
    When the words after a class name a concept of their own ('Fruit, Almonds'), the line could go to that concept
    or stay with the class ('Wool, Sheep' is sheep's wool, not sheep). Each such pair is decided here: action
    'remainder' takes the named concept, 'class' keeps the class concept. An undecided pair stops the build."""
    path = OUT / "curated_cust4_class_remainders.tsv"
    out, problems = {}, []
    for i, r in enumerate(read_tsv(path), 2):
        k = (r["prefix_key"].strip(), r["concept_id"].strip())
        if not k[0] or k[0] != norm_key(k[0]) or k in out:
            problems.append(f"line {i}: prefix_key {k[0]!r} is empty, not normalised or repeated with {k[1]}")
        if reg.get(k[1]) != r["concept_label"]:
            problems.append(f"line {i}: label guard {r['concept_label']!r} != registry {reg.get(k[1])!r}")
        if r["action"] not in ("remainder", "class"):
            problems.append(f"line {i}: action {r['action']!r} is not 'remainder' or 'class'")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        r["_line"], r["_used"] = i, 0
        out[k] = r
    if problems:
        raise SystemExit("curated_cust4_class_remainders.tsv:\n  " + "\n  ".join(problems))
    return out


def load_crosswalk(reg):
    """curated_cust4_heading_crosswalk.tsv: match_type, heading_key, heading_example, action, relation,
    concept_id, concept_label (guard), rationale.
      match_type  key      heading_key equals norm_key(heading core)
                  pattern  heading_key is a regular expression that must match the whole normalised core
      action      map | not_commodity | new_concept_needed
      relation    exact | narrower (the ledger heading is narrower than the concept) | broader
    Returns (rows by key, pattern rows in file order)."""
    path = OUT / "curated_cust4_heading_crosswalk.tsv"
    keys, patterns, problems = {}, [], []
    if not path.exists():
        return keys, patterns
    for i, r in enumerate(read_tsv(path), 2):
        k = r["heading_key"].strip()
        r["_line"], r["_used"] = i, 0
        if r["match_type"] == "key":
            if not k or k != norm_key(k):
                problems.append(f"line {i}: heading_key {k!r} is not in normalised form")
            if k in keys:
                problems.append(f"line {i}: duplicate heading_key {k!r}")
            keys[k] = r
        elif r["match_type"] == "pattern":
            try:
                r["_rx"] = re.compile(k)
            except re.error as e:
                problems.append(f"line {i}: bad pattern {k!r}: {e}")
            patterns.append(r)
        else:
            problems.append(f"line {i}: unknown match_type {r['match_type']!r}")
        if r["action"] not in {"map", "not_commodity", "new_concept_needed"}:
            problems.append(f"line {i}: unknown action {r['action']!r}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        if r["action"] == "map":
            if reg.get(r["concept_id"]) != r["concept_label"]:
                problems.append(f"line {i}: label guard {r['concept_label']!r} != registry "
                                f"{reg.get(r['concept_id'])!r} for {r['concept_id']}")
            if r["relation"] not in {"exact", "narrower", "broader"}:
                problems.append(f"line {i}: map needs relation exact|narrower|broader")
        elif r["concept_id"].strip() or r["relation"].strip():
            problems.append(f"line {i}: {r['action']} must not name a concept or relation")
    if problems:
        raise SystemExit("curated_cust4_heading_crosswalk.tsv:\n  " + "\n  ".join(problems))
    return keys, patterns


def apply_concepts_by_origin(obs, labels, origin_xw, flags_count):
    """curated_cust4_concepts_by_origin.tsv: concept_id, concept_label (guard), place_id, place_label (guard),
    new_concept_id, new_concept_label (guard), rationale. A heading can stand for different goods by origin: the
    ledgers enter the timber of Sierra Leone and the West African coast ('African oak' or 'African teak',
    Oldfieldia africana) under the same 'Teake' heading as the teak of India and Burma, since it paid teak's duty.
    A line whose heading reaches concept_id and whose origin is linked to place_id takes new_concept_id instead,
    flagged concept_set_by_origin. The build stops on a bad row or a row that changes no line."""
    path = OUT / "curated_cust4_concepts_by_origin.tsv"
    place_labels = {x["qid"]: x["wd_label"] for x in origin_xw.values() if x.get("action") == "place"}
    rules, problems = {}, []
    for i, r in enumerate(read_tsv(path), 2):
        k = (r["concept_id"], r["place_id"])
        if k in rules or not r["rationale"].strip():
            problems.append(f"line {i}: repeated or unexplained row")
        if labels.get(r["concept_id"]) != r["concept_label"] or labels.get(r["new_concept_id"]) != r["new_concept_label"]:
            problems.append(f"line {i}: concept label guard does not match the vocabulary")
        if place_labels.get(r["place_id"]) != r["place_label"]:
            problems.append(f"line {i}: {r['place_id']} {r['place_label']!r} is not a place of the origin crosswalk")
        rules[k] = r | {"_used": 0}
    for rec in obs:
        if rec["row_kind"] != "entry" or not rec.get("concept_id"):
            continue
        o = origin_xw.get(norm_key(rec["origin_as_printed"]), {})
        r = rules.get((rec["concept_id"], o.get("qid"))) if o.get("action") == "place" else None
        if r:
            r["_used"] += 1
            rec["concept_id"], rec["concept_label"] = r["new_concept_id"], r["new_concept_label"]
            rec["qa_flags"] = ";".join(x for x in (rec["qa_flags"], "concept_set_by_origin") if x)
            flags_count["concept_set_by_origin"] += 1
    problems += [f"row {r['concept_id']} {r['place_id']}: changes no line (stale?)" for r in rules.values() if not r["_used"]]
    if problems:
        raise SystemExit("curated_cust4_concepts_by_origin.tsv:\n  " + "\n  ".join(problems))
    print("concepts set by origin:", {f"{k[0]} {k[1]}": r["_used"] for k, r in rules.items()})


def apply_lines_under_wrong_heading(obs, labels, flags_count):
    """curated_cust4_lines_under_wrong_heading.tsv: record_id, heading_full (guard), concept_id, concept_label (guard),
    new_concept_id, new_concept_label (guard), new_unit_norm, evidence. A line the clerk wrote against the wrong
    printed heading, where the ledger's own abstract shows which heading it belongs to. The wording and unit stay as
    printed; the concept and the normalised unit are set here, on the basis ledger_abstract_heading, and the line is
    flagged entered_under_wrong_heading. The build stops on a row that no longer fits its line."""
    path = OUT / "curated_cust4_lines_under_wrong_heading.tsv"
    by_id = {r["record_id"]: r for r in obs}
    problems = []
    for i, x in enumerate(read_tsv(path), 2):
        r = by_id.get(x["record_id"])
        if r is None or (r["heading_full"], r["concept_id"]) != (x["heading_full"], x["concept_id"]):
            problems.append(f"line {i}: no line {x['record_id']} under {x['heading_full']!r} ({x['concept_id']}) (stale?)")
            continue
        if labels.get(x["concept_id"]) != x["concept_label"] or labels.get(x["new_concept_id"]) != x["new_concept_label"]:
            problems.append(f"line {i}: concept label guard does not match the vocabulary")
        if not x["evidence"].strip() or not x["new_unit_norm"].strip():
            problems.append(f"line {i}: no evidence or unit")
        r["concept_id"], r["concept_label"], r["unit_norm"] = x["new_concept_id"], x["new_concept_label"], x["new_unit_norm"]
        r["mapping_basis"], r["mapping_relation"] = "ledger_abstract_heading", "exact"
        r["qa_flags"] = ";".join(f for f in (r["qa_flags"], "entered_under_wrong_heading") if f)
        flags_count["entered_under_wrong_heading"] += 1
    if problems:
        raise SystemExit("curated_cust4_lines_under_wrong_heading.tsv:\n  " + "\n  ".join(problems))


def load_origin_crosswalk():
    """curated_cust4_origin_crosswalk.tsv: origin_key, origin_example, action, relation, qid, wd_label, lat, lon,
    coord_source, rationale.
      qid          a Wikidata identifier, or a place minted by the project (oep:..., defined with its point and
                   reason in curated_cust4_minted_places.tsv) where Wikidata has no fitting entry
      coord_source wikidata (the entry's own point) | hand_transcription | seat:<QID> (the point of the entry's
                   capital or principal port, where the entry has no point or a misleading one) | minted
      action    place | not_place (a heading, prize goods, seized goods: no geographic origin, but real goods)
                | total (an abstract, total or subtotal of several countries: the ledger's own sum, whose lines
                  are kept as row_kind abstract_total and must not be added to the countries) | unresolved
      relation  exact | part_of (the printed origin is part of the linked place) | wider (it is wider than it)
    The identifier, label and coordinates were copied from the local Wikidata snapshot when the row was curated.
    An origin that Layer 1 already grounds (places_grounding.jsonl) must carry the same identifier, unless the
    rationale names the Layer 1 identifier and says why the ledger origin differs."""
    import json
    path = OUT / "curated_cust4_origin_crosswalk.tsv"
    out, problems = {}, []
    if not path.exists():
        return out
    grounded = {}
    gp = GROUND / "places_grounding.jsonl"
    if gp.exists():
        with open(gp, encoding="utf-8") as fh:
            for line in fh:
                d = json.loads(line)
                if d.get("qid"):
                    grounded[norm_key(d["name_as_printed"])] = d["qid"]
    minted = {}
    mp = OUT / "curated_cust4_minted_places.tsv"
    if mp.exists():
        for m in read_tsv(mp):
            m = {k: (v or "").strip() for k, v in m.items()}
            if not re.fullmatch(r"oep:[a-z0-9_]+", m["place_id"]) or m["place_id"] in minted or not m["rationale"]:
                problems.append(f"curated_cust4_minted_places.tsv: bad, repeated or unexplained place {m['place_id']!r}")
            minted[m["place_id"]] = m
    used_minted = set()
    for i, r in enumerate(read_tsv(path), 2):
        r = {k: (v or "").strip() for k, v in r.items()}
        k = r["origin_key"]
        if not k or k != norm_key(k):
            problems.append(f"line {i}: origin_key {k!r} is not in normalised form")
        if k in out:
            problems.append(f"line {i}: origin_key {k!r} given twice")
        if not r["rationale"]:
            problems.append(f"line {i}: no rationale")
        if r["action"] == "place":
            if r["relation"] not in {"exact", "part_of", "wider"}:
                problems.append(f"line {i}: place needs relation exact|part_of|wider")
            src = r["coord_source"]
            if r["qid"] in minted:
                m = minted[r["qid"]]
                used_minted.add(r["qid"])
                if src != "minted" or (r["wd_label"], r["lat"], r["lon"]) != (m["label"], m["lat"], m["lon"]):
                    problems.append(f"line {i}: {r['qid']} does not agree with curated_cust4_minted_places.tsv")
            elif not re.fullmatch(r"Q[1-9][0-9]*", r["qid"]) or not r["wd_label"]:
                problems.append(f"line {i}: place needs a Wikidata identifier and its label, or a minted place")
            elif not (src in {"wikidata", "hand_transcription"} or re.fullmatch(r"seat:Q[1-9][0-9]*", src)):
                problems.append(f"line {i}: bad coord_source {src!r}")
            try:
                if not (-90 <= float(r["lat"]) <= 90 and -180 <= float(r["lon"]) <= 180):
                    raise ValueError
            except ValueError:
                problems.append(f"line {i}: place needs coordinates")
            if k in grounded and grounded[k] != r["qid"] and grounded[k] not in r["rationale"]:
                problems.append(f"line {i}: {k!r} is grounded as {grounded[k]} in Layer 1, not {r['qid']}")
        elif r["action"] in {"not_place", "total", "unresolved"}:
            if r["relation"] or r["qid"] or r["wd_label"] or r["lat"] or r["lon"] or r["coord_source"]:
                problems.append(f"line {i}: {r['action']} must not name a place")
        else:
            problems.append(f"line {i}: bad action {r['action']!r}")
        out[k] = r
    problems += [f"curated_cust4_minted_places.tsv: {m} is used by no origin" for m in sorted(set(minted) - used_minted)]
    if problems:
        raise SystemExit("curated_cust4_origin_crosswalk.tsv:\n  " + "\n  ".join(problems))
    return out


def load_gazetteer_forms():
    """surface form -> concept, only where the form names exactly one customs concept and is not flagged."""
    by = defaultdict(set)
    amb = set()
    for r in read_tsv(GROUND / "commodity_gazetteer.tsv"):
        if r["attestation_basis"] != "customs_enumerated":
            continue
        by[r["surface_norm"]].add(r["concept_id"])
        if r.get("ambiguous_alone", "").strip():
            amb.add(r["surface_norm"])
    return {k: next(iter(v)) for k, v in by.items() if len(v) == 1 and k not in amb}


def load_hand_transcription():
    """(year, origin) -> list of hand-transcribed CUST 4 lines, for figure matching and validation."""
    by = defaultdict(lambda: defaultdict(dict))
    with gzip.open(HUMAN_OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["series_name"] != SERIES:
                continue
            by[(r["year_start"], r["origin_as_printed"])][r["commodity_as_printed"]][r["destination_as_printed"]] = (
                r["amount_as_printed"].strip(), r["value_as_printed"].strip())
    return by


def read_volume(path):
    with open(path, encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh)
        rows = list(rd)
        cols = rd.fieldnames
    if not rows:
        raise SystemExit(f"{path}: no rows")
    eras = {r["era"] for r in rows}
    if len(eras) != 1 or next(iter(eras)) not in ERA_COLUMNS:
        raise SystemExit(f"{path}: unknown ledger era {sorted(eras)}; add its column layout to ERA_COLUMNS")
    spec = ERA_COLUMNS[next(iter(eras))]
    known = set(spec["meta"]) | set(spec["ignored_if_empty"]) | set(spec.get("optional", []))
    for div in spec["divisions"].values():
        known |= {c for c in div if c}
    extra, missing = set(cols) - known, known - set(cols) - set(spec["ignored_if_empty"]) - set(spec.get("optional", []))
    if extra or missing:
        raise SystemExit(f"{path}: columns changed. unexpected={sorted(extra)} missing={sorted(missing)}")
    for c in spec["ignored_if_empty"]:
        if c in cols and any(r[c].strip() for r in rows):
            raise SystemExit(f"{path}: column {c} is expected to be empty but has values")
    return rows, spec


REPEAT_MIN_SHARE, REPEAT_MIN_LINES, REPEAT_MIN_DIGITS = 0.4, 3, 5


def load_origin_totals(ledger):
    """curated_cust4_origin_totals.tsv: year, origin_key, parts (origin keys, ';'), rationale. In some years an
    account is entered both by its parts and as a combined total under a wider origin (1825: the East Indies). The
    combined lines are kept with row_kind 'origin_total' and not counted. The table is per year because the same
    wording can be the only account in another year. Every row must name an origin and parts present that year."""
    path = OUT / "curated_cust4_origin_totals.tsv"
    present = defaultdict(set)
    for r in ledger:
        present[r["year"]].add(norm_key(r["country"]))
    out, problems = set(), []
    for i, r in enumerate(read_tsv(path), 2):
        y, k = r["year"].strip(), r["origin_key"].strip()
        parts = [p.strip() for p in r["parts"].split(";") if p.strip()]
        if k not in present[y]:
            problems.append(f"line {i}: {k!r} does not occur in {y}")
        missing = [p for p in parts if p not in present[y]]
        if not parts or missing:
            problems.append(f"line {i}: parts missing in {y}: {missing or 'none given'}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        out.add((y, k))
    if problems:
        raise SystemExit("curated_cust4_origin_totals.tsv:\n  " + "\n  ".join(problems))
    return out


def load_other_accounts(ledger):
    """curated_cust4_other_accounts.tsv: year, origin_key, rationale. Sections of a ledger that are a different
    account, not imports from that origin (1870: the imports into Ireland, entered under 'Ireland' headings). Their
    lines are kept with row_kind 'other_account' and not counted. Per year, because plain 'Ireland' is a true origin
    in the earlier ledgers. Every row must name an origin present that year."""
    path = OUT / "curated_cust4_other_accounts.tsv"
    present = defaultdict(set)
    for r in ledger:
        present[r["year"]].add(norm_key(r["country"]))
    out, problems = set(), []
    for i, r in enumerate(read_tsv(path), 2):
        y, k = r["year"].strip(), r["origin_key"].strip()
        if k not in present[y]:
            problems.append(f"line {i}: {k!r} does not occur in {y}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        out.add((y, k))
    if problems:
        raise SystemExit("curated_cust4_other_accounts.tsv:\n  " + "\n  ".join(problems))
    return out


def load_hand_totals(reg):
    """The import totals of each article in Layer 1's hand transcription of the Annual Statements (HCPP), for the
    ledger years 1855-1869, which have no abstract of their own: (year, 'United Kingdom', concept, 'real_value') ->
    pounds. An article with more than one total row in a year is left out (Layer 1 enters some totals twice)."""
    by_name = {}
    for cid, name in reg.items():
        by_name.setdefault(name, cid)
    tot, n = defaultdict(float), Counter()
    with gzip.open(HUMAN_OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if (r["row_kind"] != "import_total" or r["destination_as_printed"] != "United Kingdom"
                    or not r["series_name"].startswith("HCPP") or not ("1855" <= r["year_start"] <= "1869")):
                continue
            cid = by_name.get(r["commodity_as_printed"])
            try:
                v = float(r["value_numeric"])
            except ValueError:
                continue
            if cid:
                k = (r["year_start"], "United Kingdom", cid, "real_value")
                tot[k] += v
                n[k] += 1
    return {k: v for k, v in tot.items() if n[k] == 1}


def pounds_str(x):
    """A figure in pounds as text, in full (no exponent): whole pounds without decimals."""
    return str(int(x)) if x == int(x) else f"{x:.6f}".rstrip("0").rstrip(".")


def one_edit_variants(digits):
    """Every figure one slip away from a printed figure: a digit misread, a digit left out, an extra digit, or two
    neighbouring digits swapped. Figures of fewer than three digits are not used: too many small numbers are one
    slip from a gap by chance."""
    out = {}
    for i in range(len(digits)):
        for ch in "0123456789":
            out.setdefault(digits[:i] + ch + digits[i + 1:], "digit_misread")
            out.setdefault(digits[:i] + ch + digits[i:], "digit_left_out")
        out.setdefault(digits[:i] + digits[i + 1:], "extra_digit")
        if i + 1 < len(digits):
            out.setdefault(digits[:i] + digits[i + 1] + digits[i] + digits[i + 2:], "digits_swapped")
    for ch in "0123456789":
        out.setdefault(digits + ch, "digit_left_out")
    out.pop(digits, None)
    return {t: e for t, e in out.items() if len(t) >= 3 and t[0] != "0"}


def apply_hand_checked_figures(obs, flags_count):
    """curated_cust4_hand_checked_figures.tsv: record_id, field (amount or value), as_read, corrected, hand_source,
    evidence. A figure read from the ledger that a hand transcription of the same page, or a person or model looking
    at the page image again (hand_source "Page image, read <date>"), reads otherwise, where a
    second, independent check agrees with the hand reading: the ledger's own rate on the line (official values
    were a fixed rate per unit), its own sums (England + Scotland = Great Britain), or the countries adding up to
    the ledger's abstract. Two such checks that do not depend on each other (the fixed rate to the penny, and the
    country's written total) may also correct a value without the page (hand_source names both); one alone may not:
    clerks sometimes priced a line wrongly. A disagreement with the hand transcription alone is not enough: where the ledger's own
    sums can be tested they mostly hold for this layer's reading. What the ledger shows as read is kept; an amount
    is corrected in amount_corrected, a value in value_pounds (or real_value_pounds). Every row must name a record
    whose figure is still the one read, so that a change in the layer stops the build rather than a wrong fix."""
    path = OUT / "curated_cust4_hand_checked_figures.tsv"
    by_id = {r["record_id"]: r for r in obs}
    fixes, problems = [], []
    for i, x in enumerate(read_tsv(path), 2):
        r = by_id.get(x["record_id"].strip())
        field, old, new = x["field"].strip(), x["as_read"].strip(), x["corrected"].strip()
        if r is None:
            problems.append(f"line {i}: no record {x['record_id']!r}")
            continue
        if not x["evidence"].strip() or not x["hand_source"].strip():
            problems.append(f"line {i}: no evidence or hand source")
        if field == "amount":
            if r["amount_as_printed"].strip() != old:
                problems.append(f"line {i}: amount read is {r['amount_as_printed']!r}, not {old!r}")
                continue
            r["amount_corrected"] = new
            before, after = old, new
        elif field in ("value", "real_value"):            # real_value: a line of 1855-1869 that has both
            pf = "value_pounds" if r.get("value_pounds") and field == "value" else "real_value_pounds"
            af = pf.replace("_pounds", "_as_printed")
            p, flag = lsd_to_pounds(new, "." not in old and "." not in new)  # 1855 and the real values: whole pounds
            if r[af].strip() != old or flag or not p:
                problems.append(f"line {i}: {af} read is {r[af]!r}, not {old!r} (or {new!r} is not a sum of money)")
                continue
            before, after = r[pf], p
            r[pf] = p
            field = pf
        else:
            problems.append(f"line {i}: field must be amount, value or real_value, not {field!r}")
            continue
        r["qa_flags"] = ";".join(f for f in (r["qa_flags"], "figure_corrected_hand_checked") if f)
        flags_count["figure_corrected_hand_checked"] += 1
        fixes.append({"year": r["year"], "record_id": r["record_id"], "source_file": r["source_file"],
                      "image_seq": r["image_seq"], "row_idx": r["row_idx"], "destination": r["destination"],
                      "origin_as_printed": r["origin_as_printed"], "heading_full": r["heading_full"],
                      "concept_id": r["concept_id"], "field": field, "as_printed": old, "figure_before": before,
                      "figure_after": after, "rule": "hand_checked", "slip": "", "countries_minus_total": "",
                      "total": "", "total_source": x["hand_source"].strip()})
    if problems:
        raise SystemExit("curated_cust4_hand_checked_figures.tsv:\n  " + "\n  ".join(problems))
    return fixes


QTY_RATE_FACTOR = 1.5  # a corrected quantity must bring the line's value per unit within this factor of the others


def reconcile_quantities_with_abstracts(obs, origin_xw, flags_count):
    """The abstracts give each article's quantity as well as its value (1870 on). Checked against the hand
    transcription of timber (1875-1899), the abstracts' quantities agree with it in 61 of 63 figures, so they are a
    sound total. Where the countries of an article, in one unit, add up to more or less than the abstract's
    quantity, another figure is proposed for one line when (1) one figure, one slip away from the printed one (see
    one_edit_variants), makes the countries add up to the abstract to within one unit, and no other line or slip
    does; and (2) the line's own value supports the new figure: with it, the line's value per unit is within
    QTY_RATE_FACTOR of the median of the other countries' (at least three of them) and nearer to it than before.
    The second test is needed for quantities: without it a digit added to a small line too often makes up a gap
    left by lines missing or mapped elsewhere, giving a line a price one tenth of every other country's.
    Only plain whole-number quantities are tested. The proposals are leads and change nothing: see
    reconcile_with_abstracts. Read on the page, 19 of 35 were wrong, 4 right and the rest not settled."""
    def unit_key(u):
        return re.sub(r"s$", "", (u or "").strip())

    def qty(r):
        return float(r.get("amount_corrected") or r["amount_numeric"])

    def pounds(r):
        v = r.get("value_pounds") or r.get("real_value_pounds")
        return float(v) if v else None

    cty, ab = defaultdict(list), defaultdict(float)
    for rec in obs:
        if (rec["row_kind"] != "entry" or not rec.get("concept_id") or rec.get("mapping_basis") == "not_commodity"
                or int(rec["year"]) < 1870 or not re.fullmatch(r"\d+", rec.get("amount_corrected") or rec["amount_numeric"] or "")):
            continue
        ok = norm_key(rec["origin_as_printed"])
        is_ab = (origin_xw.get(ok, {}).get("action") == "total"
                 and re.search(r"\b(united kingdom|abstract|all countries)\b", ok) is not None)
        k = (rec["year"], rec["destination"], rec["concept_id"], unit_key(rec["unit_norm"]))
        if is_ab:
            ab[k] += qty(rec)
        else:
            cty[k].append(rec)
    fixes = []
    for k, a in sorted(ab.items()):
        lines = cty.get(k, [])
        if not lines or a <= 0:
            continue
        d = sum(qty(r) for r in lines) - a
        if abs(d) <= 1.0:
            continue
        exact = []
        for r in lines:
            if r.get("amount_corrected"):
                continue
            digits, v = r["amount_numeric"], qty(r)
            if len(digits) < 3:
                continue
            for t, how in one_edit_variants(digits).items():
                if abs(d - (v - float(t))) <= 1.0:
                    exact.append((r, t, how))
        if len(exact) != 1:
            continue
        r, t, how = exact[0]
        p, q0, q1 = pounds(r), qty(r), float(t)
        rates = [pounds(x) / qty(x) for x in lines if x is not r and pounds(x) and qty(x) > 0]
        if not p or len(rates) < 3:
            continue
        rates.sort()
        med = rates[len(rates) // 2] if len(rates) % 2 else (rates[len(rates) // 2 - 1] + rates[len(rates) // 2]) / 2
        far0, far1 = max(p / q0 / med, med * q0 / p), max(p / q1 / med, med * q1 / p)
        if not (far1 <= QTY_RATE_FACTOR and far1 < far0):
            continue
        flags_count["lead: quantity against the abstract (not applied)"] += 1
        fixes.append({"year": r["year"], "record_id": r["record_id"], "source_file": r["source_file"],
                      "image_seq": r["image_seq"], "row_idx": r["row_idx"], "destination": r["destination"],
                      "origin_as_printed": r["origin_as_printed"], "heading_full": r["heading_full"],
                      "concept_id": r["concept_id"], "field": "amount", "as_printed": r["amount_as_printed"],
                      "figure_before": r["amount_numeric"], "figure_after": t, "rule": "exact_quantity",
                      "slip": how, "countries_minus_total": f"{d:.0f}", "total": f"{a:.0f}",
                      "total_source": "abstract"})
    return fixes


def reconcile_with_abstracts(obs, origin_xw, flags_count, hand_totals):
    """The later ledgers (and a few earlier pages) give, beside the countries, the ledger's own total of each article
    (an abstract, entered under "United Kingdom", "Abstract" or "All Countries", from 1870; other origins marked
    total, such as "Total of Gold and Silver", are not used as an article's total). Where the countries of an article add up to more or less
    than that total, one line may have been misread. Another figure is proposed when the evidence points to one line alone:
      exact    one figure, one slip away from the printed one (see one_edit_variants), makes the countries add up
               to the abstract to within a pound, and no other line or slip does;
      near     the countries exceed the abstract by at least 10,000 pounds and 2% of it, and one slip that lowers one
               line (and no other) removes 98% of the excess (other small slips remain);
      doubled  the excess is one line entered twice (same origin and figure): the second is kept as repeated_line.
    Only `doubled` changes a line. The other two are leads, written to cust4_total_leads.tsv. Until 2027-01-01 they were
    applied, and most were wrong: where the printed Annual Statement or the country's own written total could decide, the
    figure as read was right in 87 and the proposal in 30. An article rarely misses its total by one digit alone, and
    among many lines some digit somewhere often fits the gap. A proposal is applied only through
    curated_cust4_hand_checked_figures.tsv, once the page, the print or a second written total supports it. For 1855-1869, which have no abstracts, the totals of
    Layer 1's hand transcription of the Annual Statements stand in for them (load_hand_totals). The countries falling short of the abstract is not taken
    as evidence by itself: lines that are missing or mapped to another article do that."""
    cty, ab = defaultdict(list), defaultdict(float)
    for rec in obs:
        if rec["row_kind"] != "entry" or not rec.get("concept_id") or rec.get("mapping_basis") == "not_commodity":
            continue
        ok = norm_key(rec["origin_as_printed"])
        is_ab = (origin_xw.get(ok, {}).get("action") == "total" and int(rec["year"]) >= 1870
                 and re.search(r"\b(united kingdom|abstract|all countries)\b", ok) is not None)
        for f in ("value", "real_value"):
            v = rec.get(f + "_pounds")
            if not v:
                continue
            k = (rec["year"], rec["destination"], rec["concept_id"], f)
            if is_ab:
                ab[k] += float(v)
            else:
                cty[k].append(rec)
    targets = {k: (a, "abstract") for k, a in ab.items()}
    for k, a in hand_totals.items():  # 1855-1869: the hand-transcribed Annual Statement total, where it can be used
        if k not in targets and k in cty:
            targets[k] = (a, "hand_total")
    fixes = []
    for k, (a, source) in sorted(targets.items()):
        f = k[3] + "_pounds"
        lines = cty.get(k, [])
        d = sum(float(r[f]) for r in lines) - a
        if not lines or abs(d) <= 1.0 or a <= 0:
            continue
        exact, near = [], []
        for r in lines:
            v = float(r[f])
            digits = (r.get(k[3] + "_as_printed") or "").split(".")[0].replace(",", "")
            if not digits.isdigit() or len(digits) < 3 or int(digits) != int(v):
                continue
            for t, how in one_edit_variants(digits).items():
                nv = float(t) + (v - int(v))
                resid = d - (v - nv)
                if abs(resid) <= 1.0:
                    exact.append((r, nv, how))
                elif d >= 10000 and d >= 0.02 * a and nv < v and abs(resid) <= 0.02 * d:
                    near.append((r, nv, how))
        twins = defaultdict(list)
        for r in lines:
            twins[norm_key(r["origin_as_printed"]), float(r[f])].append(r)
        dup = [g for (o, v), g in twins.items() if len(g) == 2 and v >= 100 and d > 0
               and abs(v - d) <= (max(1.0, 0.02 * d) if d >= 10000 else 1.0)]
        pick = None
        if len(exact) == 1 and not dup:
            pick = ("exact",) + exact[0]
        elif len(dup) == 1 and not exact:
            pair = sorted(dup[0], key=lambda r: (r["source_file"], int(r["image_seq"] or 0), int(r["row_idx"] or 0)))
            pick = ("doubled", pair[1], 0.0, "line_entered_twice")
        elif not exact and not dup and len(near) == 1:
            pick = ("near",) + near[0]
        if not pick:
            continue
        rule, r, nv, how = pick
        before = float(r[f])
        fixes.append({"year": r["year"], "record_id": r["record_id"], "source_file": r["source_file"],
                      "image_seq": r["image_seq"], "row_idx": r["row_idx"], "destination": r["destination"],
                      "origin_as_printed": r["origin_as_printed"], "heading_full": r["heading_full"],
                      "concept_id": r["concept_id"], "field": f, "as_printed": r.get(k[3] + "_as_printed", ""),
                      "figure_before": pounds_str(before), "figure_after": pounds_str(nv) if rule != "doubled" else "",
                      "rule": rule, "slip": how, "countries_minus_total": f"{d:.0f}", "total": f"{a:.0f}",
                      "total_source": source})
        if rule != "doubled":
            flags_count["lead: value against the article's total (not applied)"] += 1
            continue
        flag = "line_entered_twice" + ("_hand" if source == "hand_total" else "")
        r["row_kind"] = "repeated_line"
        r["qa_flags"] = ";".join(x for x in (r["qa_flags"], flag) if x)
        flags_count[flag] += 1
    return fixes


SUMMARY_MIN_LINES, SUMMARY_DISTINCT_SHARE, SUMMARY_HEADED_SHARE = 4, 0.8, 0.15
FACING_MIN_LINES, FACING_MATCH_SHARE = 5, 0.3


TENTHS_YEARS = ("1854",)  # the ledger of 1854 writes official values in pounds and tenths ("12853.6")
PARTLY_READ_SPREAD = 0.01  # a value with unread digits is used when those digits cannot change it by more than this
PARTLY_READ_STEADY = 2.5   # the rate can choose between readings only where the middle half of the lines span less than this
PARTLY_READ_RATE = 2.5     # and its value per unit is within this factor of the other lines' median (three or more)


def apply_value_columns(obs, flags_count):
    """curated_cust4_value_columns.tsv: page ranges where the transcription put one printed column's figures in
    another's field. CUST 4/46 (1851) has pages rewritten on forms printed for 1858, whose official-value column is
    blank; their "Real or Computed Value" was recorded as the official value. The figures are moved to the column
    they were printed in. A range that matches no value stops the build."""
    path = OUT / "curated_cust4_value_columns.tsv"
    for i, x in enumerate(read_tsv(path), 2):
        if (x["recorded_as"], x["printed_as"]) != ("official_value", "real_value") or not x["rationale"].strip():
            raise SystemExit(f"curated_cust4_value_columns.tsv line {i}: only official_value -> real_value, with a rationale")
        n = 0
        for r in obs:
            if r["vol_id"] != x["vol_id"] or not int(x["image_from"]) <= int(r["image_seq"] or 0) <= int(x["image_to"]):
                continue
            if r.get("real_value_as_printed"):
                raise SystemExit(f"curated_cust4_value_columns.tsv line {i}: {r['record_id']} already has a real value")
            if not r.get("value_as_printed"):
                continue
            r["real_value_as_printed"], r["real_value_pounds"] = r["value_as_printed"], r["value_pounds"]
            r["value_as_printed"] = r["value_pounds"] = ""
            fl = ["real_" + f if f in ("value_not_lsd", "value_lsd_out_of_range") else f
                  for f in r["qa_flags"].split(";") if f]
            r["qa_flags"] = ";".join(fl + ["value_column_corrected"])
            flags_count["value_column_corrected"] += 1
            n += 1
        if not n:
            raise SystemExit(f"curated_cust4_value_columns.tsv line {i}: no value in {x['vol_id']} {x['image_from']}-{x['image_to']}")


def partial_readings(printed):
    """The pounds a value with unread digits can stand for, as [(how, lowest, highest)]. The transcription writes
    [?] both for a digit it could not read (451615[?]: 4,516,150 to 4,516,159) and, less often, after a digit it
    doubts (22080[?]: 22,080), so where it ends the figure both readings are given; they differ tenfold and the
    evidence has to choose. Inside a figure only the first is given: of three such values looked up on the page images
    (2026-12-31), two with a doubted digit inside (1[?]148, 6[?]210) were wrong when the mark was simply dropped. Empty when the pounds are not written in digits and [?] alone."""
    m = re.fullmatch(r"((?:\d|\[\?\])+)(\.[^.]*\.[^.]*)?", (printed or "").strip().replace(",", ""))
    if not m or not re.match(r"\d", m.group(1)):
        return []
    s = m.group(1)
    if "[?]" not in s:
        return [("pounds_read", int(s), int(s))] if m.group(2) else []
    got = [("digit_unread", int(s.replace("[?]", "0")), int(s.replace("[?]", "9")))]
    if re.fullmatch(r"\d+\[\?\]", s):
        got.append(("digit_doubtful", int(s[:-3]), int(s[:-3])))
    return got


def read_partial_values(obs, origin_xw, flags_count):
    """Values printed but not wholly read, used where what is unread hardly matters and a second witness agrees.

    Without this a line of several million pounds counts as nothing because its last digit is lost in the gutter
    (Tea from Bengal, 1889: 451615[?]). Three witnesses are used, all independent of the value's own digits:
      total: the lines since the last total on the page, with this one, add up to the total printed below them. Where
             one line of the group is unread, the total less the others is its value, taken if the digits that are
             read agree with it (pounds_by_total). Where several are, each is taken at its lowest when the total
             falls within what they can be together (within_total).
      abstract: the article's readable lines and these, at their lowest, add up to the ledger's own total of the
             article at the end of the volume, to within a tenth of what is being added (abstract_agrees). It is what
             settles 1870, whose lines have no quantities and lose their last digit in the gutter.
      rate : the value per unit is within PARTLY_READ_RATE of the median of the commodity's other lines in that year
             and unit (three or more), and the unread digits cannot change the value by more than PARTLY_READ_SPREAD
             (rate_agrees). Where the digits leave two readings, the commodity's price must also be steady: the upper
             quartile of the lines no more than PARTLY_READ_STEADY times the lower. (Metal, unenumerated, 1897,
             1[?]148, is 18,148 on the page; its mixed goods have no usual price and "agreed" with 1,148.) The lowest
             value is used, the unread digits as 0.
    What was printed stays in value_as_printed. Returns one row per value for cust4_values_partly_read.tsv."""
    scales = cust4_units.load_scales()

    def pounds(r):
        return r.get("value_pounds") or r.get("real_value_pounds")

    def field(r):
        return "value_pounds" if r.get("value_as_printed") else "real_value_pounds"

    def unread(r):
        return not pounds(r) and any(f in r["qa_flags"].split(";") for f in UNREAD_VALUE)

    rates, groups, run = defaultdict(list), [], defaultdict(list)
    place = None
    for r in obs:
        here = (r["vol_id"], r["image_seq"])
        if here != place:
            place, run = here, defaultdict(list)
        if r["row_kind"] == "country_total":
            if pounds(r):
                groups.append((float(pounds(r)), run[r["destination"]]))
            run[r["destination"]] = []
        elif r["row_kind"] == "entry":
            run[r["destination"]].append(r)
            if pounds(r):
                q = cust4_units.read_quantity(r["amount_corrected"] or r["amount_as_printed"], r["unit_norm"], scales)
                if q and q[1]:
                    rates[r["year"], r["concept_id"], q[0], r["destination"]].append(float(pounds(r)) / float(q[1]))
    done = {}

    def take(r, value, how, rule, low, high, witness):
        done[r["record_id"]] = {
            "year": r["year"], "record_id": r["record_id"], "destination": r["destination"],
            "origin_as_printed": r["origin_as_printed"], "heading_full": r["heading_full"],
            "concept_id": r["concept_id"], "amount_as_printed": r["amount_as_printed"],
            "unit_as_printed": r["unit_as_printed"], "field": field(r),
            "as_printed": r["value_as_printed"] or r["real_value_as_printed"], "value_used": pounds_str(value),
            "reading": how, "rule": rule, "lowest": low, "highest": high, "witness": witness}
        r[field(r)] = pounds_str(value)
        r["qa_flags"] = ";".join(x for x in (r["qa_flags"], "value_partly_read") if x)
        flags_count["value_partly_read"] += 1

    for total, rows in groups:
        missing = [r for r in rows if unread(r)]
        if not missing or len(rows) < 2:
            continue
        rest = total - sum(float(pounds(r)) for r in rows if pounds(r))
        opts = [partial_readings(r["value_as_printed"] or r["real_value_as_printed"]) for r in missing]
        if not all(opts):
            continue
        if len(missing) == 1:
            fits = [(how, lo, hi) for how, lo, hi in opts[0]
                    if lo <= rest < hi + 1 and (how != "digit_unread" or digits_agree(missing[0], int(rest)))]
            if len(fits) == 1:
                how, lo, hi = fits[0]
                take(missing[0], int(rest), how, "pounds_by_total", lo, hi, f"total {pounds_str(total)}")
        else:
            lows = [o[0] for o in opts]
            if (sum(x[1] for x in lows) <= rest < sum(x[2] + 1 for x in lows)
                    and sum(x[2] - x[1] for x in lows) <= max(10 * len(lows), PARTLY_READ_SPREAD * total)):
                for r, (how, lo, hi) in zip(missing, lows):
                    take(r, lo, how, "within_total", lo, hi, f"total {pounds_str(total)}")
    articles = defaultdict(lambda: [0.0, 0.0, []])   # (year, division, concept): abstract, readable lines, unread lines
    for r in obs:
        if r["row_kind"] != "entry" or not r.get("concept_id") or r.get("mapping_basis") == "not_commodity":
            continue
        a = articles[r["year"], r["destination"], r["concept_id"]]
        key = norm_key(r["origin_as_printed"])
        if (origin_xw.get(key, {}).get("action") == "total" and int(r["year"]) >= 1870
                and re.search(r"\b(united kingdom|abstract|all countries)\b", key)):
            a[0] += float(pounds(r) or 0)
        elif pounds(r):
            a[1] += float(pounds(r))
        elif unread(r):
            a[2].append(r)
    for (year, div, cid), (total, read, missing) in articles.items():
        lows = [(partial_readings(r["value_as_printed"] or r["real_value_as_printed"]) or [("", 0, 10 ** 9)])[0]
                for r in missing]
        add = sum(x[1] for x in lows)
        if (total and add and sum(x[2] - x[1] for x in lows) <= 0.1 * add
                and abs(total - read - add) <= 0.1 * add):
            for r, (how, lo, hi) in zip(missing, lows):
                take(r, lo, how, "abstract_agrees", lo, hi, f"abstract {pounds_str(total)}, other lines {pounds_str(round(read))}")
    for r in obs:
        if r["row_kind"] != "entry" or not unread(r):
            continue
        q = cust4_units.read_quantity(r["amount_corrected"] or r["amount_as_printed"], r["unit_norm"], scales)
        others = rates.get((r["year"], r["concept_id"], q[0], r["destination"]), []) if q and q[1] else []
        if len(others) < 3:
            continue
        mid = statistics.median(others)
        quart = statistics.quantiles(others, n=4)
        steady = quart[0] > 0 and quart[2] <= PARTLY_READ_STEADY * quart[0]
        fits = []
        for how, lo, hi in partial_readings(r["value_as_printed"] or r["real_value_as_printed"]):
            if lo <= 0 or hi - lo > PARTLY_READ_SPREAD * lo or mid <= 0 or (how != "pounds_read" and not steady):
                continue
            ratio = lo / float(q[1]) / mid
            if 1 / PARTLY_READ_RATE <= ratio <= PARTLY_READ_RATE:
                fits.append((how, lo, hi, ratio))
        if len(fits) == 1:
            how, lo, hi, ratio = fits[0]
            take(r, lo, how, "rate_agrees", lo, hi, f"{ratio:.2f} of the median of {len(others)} lines")
    return sorted(done.values(), key=lambda x: (x["year"], x["record_id"]))


def digits_agree(rec, pounds):
    """True when the digits read in a printed value stand in the same places in `pounds`."""
    s = re.match(r"(?:\d|\[\?\])+", (rec["value_as_printed"] or rec["real_value_as_printed"]).strip().replace(",", "")).group(0)
    return bool(re.fullmatch(s.replace("[?]", r"\d"), str(pounds)))


WITHHELD_SHARE = 0.10  # a commodity's year is withheld when lines whose value cannot be read hide this share of it
UNREAD_VALUE = ("value_not_lsd", "value_lsd_out_of_range", "real_value_not_lsd", "real_value_lsd_out_of_range")


def legible_pounds(printed):
    """The pounds of a value printed as pounds.shillings.pence whose pounds are read and only the shillings or
    pence are not (324109.1[?].6 -> 324109); None when the pounds themselves are unread."""
    m = re.fullmatch(r"\s*(\d[\d,]*)\s*\.[^.]*\.[^.]*", printed or "")
    return int(m.group(1).replace(",", "")) if m else None


def mark_values_withheld(obs, labels, flags_count):
    """Commodity-years whose value total is known to be wrong, so that charts and maps leave them out.

    Automatic: a ledger line whose value is printed but cannot be read (a digit illegible in the OCR,
    146[?]4[?][?].7.[?]) has no value, and the commodity's total for the year comes out short with nothing to
    show it. For each line its widest division is taken (United Kingdom, Great Britain, England, as the map does);
    the value hidden by an unread line is its pounds when those are legible and only shillings or pence are not
    (2235.7.6[?]: 2,235), else its quantity at the average value per unit of the readable lines of the same
    commodity, year and unit family. The estimate only decides the flag; no figure is
    changed. A commodity-year is withheld when the estimate is WITHHELD_SHARE of its value or more, or when unread
    lines that cannot be estimated (no quantity read) are WITHHELD_SHARE of its lines or more.
    By hand: curated_cust4_withheld.tsv names commodity-years (or whole years, concept left empty) found wrong
    by a person, with the reason.
    Every row of a withheld commodity-year gets the flag value_withheld (whole year: year_withheld). Returns one
    row per withheld commodity-year for cust4_values_withheld.tsv."""
    scales = cust4_units.load_scales()
    order = ("United Kingdom", "Great Britain", "England")
    lines = defaultdict(dict)
    for rec in obs:
        if rec["row_kind"] == "entry" and rec["concept_id"]:
            lines[rec["vol_id"], rec["image_seq"], rec["row_idx"]][rec["destination"]] = rec
    cy = defaultdict(lambda: {"lines": 0, "value": 0.0, "qv": Counter(), "q": Counter(), "unread": 0,
                              "unread_q": Counter(), "unread_qn": Counter(), "unread_noq": 0, "unread_lp": 0,
                              "example": None})
    for divs in lines.values():
        rec = next((divs[d] for d in order if d in divs), None) or max(
            divs.values(), key=lambda r: float(r["value_pounds"] or r["real_value_pounds"] or 0))
        g = cy[rec["year"], rec["concept_id"]]
        g["lines"] += 1
        q = cust4_units.read_quantity(rec["amount_corrected"] or rec["amount_as_printed"], rec["unit_norm"], scales)
        v = rec["value_pounds"] or rec["real_value_pounds"]
        if v:
            g["value"] += float(v)
            if q:
                g["qv"][q[0]] += float(v)
                g["q"][q[0]] += float(q[1])
        elif any(f in rec["qa_flags"].split(";") for f in UNREAD_VALUE):
            g["unread"] += 1
            lp = legible_pounds(rec["value_as_printed"] or rec["real_value_as_printed"])
            if lp is not None:
                g["unread_lp"] += lp
            elif q:
                g["unread_q"][q[0]] += float(q[1])
                g["unread_qn"][q[0]] += 1
            else:
                g["unread_noq"] += 1
            size = float(q[1]) if q else 0.0
            if g["example"] is None or size > g["example"][0]:
                g["example"] = (size, rec)
    out = {}
    for (year, cid), g in cy.items():
        if not g["unread"]:
            continue
        est, noq = float(g["unread_lp"]), g["unread_noq"]
        for fam, qty in g["unread_q"].items():
            if g["q"][fam]:
                est += qty * g["qv"][fam] / g["q"][fam]
            else:
                noq += g["unread_qn"][fam]
        share = est / (g["value"] + est) if g["value"] + est else 1.0
        if share >= WITHHELD_SHARE or noq >= WITHHELD_SHARE * g["lines"]:
            ex = g["example"][1]
            out[year, cid] = {
                "year": year, "concept_id": cid, "concept_label": labels.get(cid, ""), "reason": "value_unread",
                "ledger_lines": g["lines"], "lines_value_unread": g["unread"], "value_read": round(g["value"]),
                "value_unread_estimate": round(est), "share_unread_estimate": f"{share:.2f}",
                "example_record": ex["record_id"], "example_origin": ex["origin_as_printed"],
                "example_value_as_printed": ex["value_as_printed"] or ex["real_value_as_printed"],
                "rationale": "Lines whose value is printed but not read hide an estimated "
                             f"{share:.0%} of the year's value (estimate from their legible pounds, "
                             "or else their quantities)."}
    hand_years = set()
    for i, r in enumerate(read_tsv(OUT / "curated_cust4_withheld.tsv"), 2):
        if not r["year"] or not r["reason"] or not r["rationale"].strip():
            raise SystemExit(f"curated_cust4_withheld.tsv line {i}: year, reason and rationale are required")
        cid = r["concept_id"]
        if cid and labels.get(cid) != r["concept_label"]:
            raise SystemExit(f"curated_cust4_withheld.tsv line {i}: {cid} is labelled {labels.get(cid)!r}, "
                             f"not {r['concept_label']!r}")
        if cid and (r["year"], cid) not in cy:
            raise SystemExit(f"curated_cust4_withheld.tsv line {i}: no {cid} lines in {r['year']} (stale?)")
        if not cid:
            hand_years.add(r["year"])
        row = out.setdefault((r["year"], cid), {"year": r["year"], "concept_id": cid,
                                                "concept_label": r["concept_label"], "reason": r["reason"]})
        if row["reason"] != r["reason"]:
            row["reason"] = f"{row['reason']};{r['reason']}"
        row["rationale"] = (row.get("rationale", "") + " " if row.get("rationale") else "") + r["rationale"].strip()
    for rec in obs:
        flag = ("year_withheld" if rec["year"] in hand_years else
                "value_withheld" if (rec["year"], rec["concept_id"]) in out else "")
        if flag:
            rec["qa_flags"] = ";".join(x for x in (rec["qa_flags"], flag) if x)
            flags_count[flag] += 1
    return sorted(out.values(), key=lambda r: (r["year"], r["concept_id"]))


def mark_abstract_lines(obs, origin_xw, flags_count):
    """Lines entered under an origin that is itself a sum over countries (action 'total' in the origin crosswalk:
    the abstract at the end of a volume, entered as "United Kingdom", "Abstract", "All Countries" and the like, and
    lines such as "Total" or "Europe (Total)") are the ledger's own totals, not imports from a place. Left as
    entries, any sum by or across origins counts them twice (1870 to 1899: 300 to 760 million pounds a year).
    They are kept, with row_kind abstract_total and flag origin_is_abstract_or_total. This runs after the
    figures are checked against the abstracts, which read these lines as the totals."""
    per_year = Counter()
    for rec in obs:
        if rec["row_kind"] != "entry":
            continue
        if origin_xw.get(norm_key(rec["origin_as_printed"]), {}).get("action") != "total":
            continue
        rec["row_kind"] = "abstract_total"
        rec["qa_flags"] = ";".join(x for x in (rec["qa_flags"], "origin_is_abstract_or_total") if x)
        flags_count["origin_is_abstract_or_total"] += 1
        per_year[rec["year"]] += 1
    print("lines under an abstract or total origin:", dict(sorted(per_year.items())))


def mark_unheaded_pages(obs, flags_count):
    """Whole page images with no heading read, of two kinds, which counted as goods would add their value twice.

    Summary of countries: the volume closes with one line per country giving the value of all its goods (1812,
    1823-24, 1840, 1857, 1860, 1862, 1880). Such a page has no heading, no quantity, and a different country on
    almost every line. Its lines are the ledger's totals of countries: row_kind country_total, flag
    summary_of_countries_page. The line-by-line test before this one catches only lines whose country's goods add
    up to the same figure in the same division; the summary pages give the United Kingdom while the goods are
    entered by port, so most of their lines were missed.

    Facing page: in 1815 and 1820b the right-hand page of an opening carries England, Scotland and Great Britain
    for the lines whose headings, London and Out Ports figures are on the left-hand page, the previous image. Its
    England figures are London plus Out Ports of lines on that image. A page where at least FACING_MATCH_SHARE of
    the England figures are found that way is a facing page: its lines are the same ledger lines again, kept with
    row_kind facing_page and not counted. Joining them to the left-hand lines, which would add Scotland, is left
    for later.
    """
    pages = defaultdict(list)
    for rec in obs:
        pages[rec["vol_id"], int(rec["image_seq"])].append(rec)
    left_sums = {}
    for pg, recs in pages.items():
        by_line = defaultdict(dict)
        for rec in recs:
            v = rec.get("value_pounds") or rec.get("real_value_pounds")
            if v:
                by_line[rec["row_idx"]][rec["destination"]] = float(v)
        left_sums[pg] = {round(d.get("London", 0.0) + d.get("Out Ports", 0.0), 2)
                         for d in by_line.values() if "London" in d or "Out Ports" in d}

    def mark(recs, kind, flag):
        n = 0
        for rec in recs:
            if rec["row_kind"] == "entry" and rec["mapping_basis"] != "not_commodity":
                rec["row_kind"] = kind
                rec["qa_flags"] = ";".join(x for x in (rec["qa_flags"], flag) if x)
                flags_count[flag] += 1
                n += 1
        return n

    summary, facing = Counter(), Counter()
    for pg, recs in sorted(pages.items()):
        # A heading that names no commodity (a region of the 1823-24 summary, "Foreign Kingdoms & States") is no
        # heading. A summary page may still carry a few headed lines for small accounts entered whole (1857: the
        # Isle of Man, "Foreign Goods"); those are left as they are and only the unheaded lines are marked.
        unheaded = [r for r in recs if r["row_kind"] in ("entry", "country_total")
                    and (not r["heading_full"] or r["mapping_basis"] == "not_commodity")]
        headed = {r["row_idx"] for r in recs if r["row_kind"] == "entry" and r["heading_full"]
                  and r["mapping_basis"] != "not_commodity"}
        lines = {r["row_idx"]: r for r in unheaded}
        if not any(r["row_kind"] == "entry" for r in unheaded) or len(headed) > SUMMARY_HEADED_SHARE * len(lines):
            continue
        if (len(lines) >= SUMMARY_MIN_LINES and not any(r.get("amount_as_printed") for r in unheaded)
                and len({norm_key(r["origin_as_printed"]) for r in lines.values()}) >= SUMMARY_DISTINCT_SHARE * len(lines)):
            if mark(unheaded, "country_total", "summary_of_countries_page"):
                summary[pg[0]] += 1
            continue
        england = [float(r.get("value_pounds") or r.get("real_value_pounds")) for r in unheaded
                   if r["destination"] == "England" and (r.get("value_pounds") or r.get("real_value_pounds"))]
        prev = left_sums.get((pg[0], pg[1] - 1))
        if len(england) >= FACING_MIN_LINES and prev:
            if sum(round(v, 2) in prev for v in england) >= FACING_MATCH_SHARE * len(england):
                # a line with no England figure (goods entered in Scotland only) repeats nothing: it stays counted
                with_england = {r["row_idx"] for r in unheaded if r["destination"] == "England"
                                and (r.get("value_pounds") or r.get("real_value_pounds"))}
                if mark([r for r in unheaded if r["row_idx"] in with_england], "facing_page",
                        "facing_page_of_previous_image"):
                    facing[pg[0]] += 1
    print("summary-of-countries pages:", dict(sorted(summary.items())), "| facing pages:", dict(sorted(facing.items())))


def drop_repeated_images(ledger):
    """Some ledger pages were photographed twice (the next image or the one after, or the opening images of the
    next part file), and both images were transcribed. Lines are compared by their figures alone, since the two
    readings often word a heading differently or leave out the origin; only lines whose figures carry at least
    REPEAT_MIN_DIGITS digits count, so that small sums such as "1" or "2.0.0" do not match by chance. Two images of
    one volume are the same page when at least REPEAT_MIN_LINES of these lines, and REPEAT_MIN_SHARE of the lines
    on each image, are the same. In the 2026-12 data the shares of true repeats are 0.46 or more and those of
    chance matches 0.16 or less. Of each group of images of one page, the one with most such lines is kept (the
    earlier on a tie: a fuller image is the one that takes in the whole page); the others are dropped.
    Returns the kept lines and one row per dropped image."""
    sigs = defaultdict(Counter)  # (file, seq) -> Counter of line signatures
    vol_of, year_of, lines_of = {}, {}, Counter()
    for r in ledger:
        lines_of[r["_file"], int(r["seq_num"])] += 1
        year_of[r["_file"]] = r["year"]
        sig = []
        for div, cols in r["_spec"]["divisions"].items():
            figs = tuple((r[c].strip() if c else "") for c in cols[:6])
            if any(figs):
                sig.append((div,) + figs)
        sig = tuple(sig)
        if len(re.sub(r"\D", "", "".join("".join(s[1:]) for s in sig))) >= REPEAT_MIN_DIGITS:
            p = (r["_file"], int(r["seq_num"]))
            sigs[p][sig] += 1
            vol_of[p] = r["tna_ref"]
    by_vol = defaultdict(list)
    for p in sigs:
        by_vol[vol_of[p]].append(p)
    parent = {}

    def find(p):
        while parent.get(p, p) != p:
            p = parent[p]
        return p
    pair_info = {}
    for pages in by_vol.values():
        index = defaultdict(set)
        for p in pages:
            for s in sigs[p]:
                index[s].add(p)
        for b in pages:
            shared = Counter()
            for s, k in sigs[b].items():
                for a in index[s]:
                    if a < b:
                        shared[a] += min(k, sigs[a][s])
            nb = sum(sigs[b].values())
            for a, m in shared.items():
                na = sum(sigs[a].values())
                if m >= REPEAT_MIN_LINES and m / nb >= REPEAT_MIN_SHARE and m / na >= REPEAT_MIN_SHARE:
                    pair_info[a, b] = (m, na, nb)
                    ra, rb = find(a), find(b)
                    if ra != rb:
                        parent[max(ra, rb)] = min(ra, rb)
    groups = defaultdict(list)
    for a, b in pair_info:
        for p in (a, b):
            if p not in groups[find(p)]:
                groups[find(p)].append(p)
    dropped = {}
    for members in groups.values():
        keep = min(members, key=lambda p: (-sum(sigs[p].values()), p))
        for p in members:
            if p == keep:
                continue
            m, na, nb = pair_info.get((min(p, keep), max(p, keep)), (0, 0, 0))
            if not m:  # joined to the kept image through a third image of the same page
                m = sum(min(k, sigs[keep][s]) for s, k in sigs[p].items() if s in sigs[keep])
            dropped[p] = {"tna_ref": vol_of[p], "source_file": p[0], "image_seq": p[1], "repeat_of_file": keep[0],
                          "repeat_of_image_seq": keep[1], "lines_compared": sum(sigs[p].values()),
                          "lines_on_kept_image": sum(sigs[keep].values()), "lines_the_same": m}
    kept = [r for r in ledger if (r["_file"], int(r["seq_num"])) not in dropped]
    rows = sorted(dropped.values(), key=lambda d: (d["source_file"], d["image_seq"]))
    for d in rows:
        d["year"] = year_of[d["source_file"]]
        d["ledger_lines_dropped"] = lines_of[d["source_file"], d["image_seq"]]
    print(f"repeated images: {len(rows)} dropped ({len(ledger) - len(kept):,} ledger lines)")
    return kept, rows


def main():
    quals, words = load_abbreviations()
    reg = load_registry()
    reg_by_key = {}
    for cid, lab in reg.items():
        reg_by_key.setdefault(norm_key(lab), cid)
    reg_by_loose = defaultdict(set)
    for cid, lab in reg.items():
        reg_by_loose[loose_key(lab)].add(cid)
    labels = load_vocabulary_labels(reg)
    xw_keys, xw_patterns = load_crosswalk(labels)
    class_prefixes = load_class_prefixes(reg)
    class_remainders = load_class_remainders(reg)
    undecided_remainders = Counter()
    forms = load_gazetteer_forms()
    hand = load_hand_transcription()

    files = sorted(SRC_ROOT.glob("*/*_rows.csv"))
    if not files:
        raise SystemExit(f"No *_rows.csv under {SRC_ROOT} (set OE_CUST4_ROOT)")

    ledger = []  # one dict per ledger line
    # A volume is one year's ledger, and its id begins with that year. Where the transcription's year column
    # disagrees on some pages (1851 part 2: 466 lines on 19 pages read "1858"), the volume's year is used and the
    # lines are counted here; a volume whose pages mostly disagree stops the build, since that is a misfiled part.
    year_fixed = Counter()
    for path in files:
        rows, spec = read_volume(path)
        vol_year = path.parent.name[:4]
        if not vol_year.isdigit():
            raise SystemExit(f"{path}: volume id does not begin with a year")
        wrong = [r for r in rows if r["year"].strip() != vol_year]
        if len(wrong) * 2 > len(rows):
            raise SystemExit(f"{path}: {len(wrong)} of {len(rows)} lines carry a year other than {vol_year}")
        for r in wrong:
            year_fixed[(path.parent.name, r["year"].strip())] += 1
            r["year"] = vol_year
        for r in rows:
            r["_spec"], r["_file"] = spec, path.name
            ledger.append(r)
    for (vol, y), n in sorted(year_fixed.items()):
        print(f"  year column corrected to the volume's year: {vol}: {n} lines read as {y!r}")

    ledger, repeated = drop_repeated_images(ledger)
    origin_totals = load_origin_totals(ledger)
    other_accounts = load_other_accounts(ledger)

    # ---- headings: read once per distinct (group, commodity) ----
    heading_info = {}
    for r in ledger:
        hk = (r["commodity_group"].strip(), r["commodity"].strip())
        if hk in heading_info:
            continue
        full = full_heading(*hk)
        core, q = read_heading(full, quals, words)
        heading_info[hk] = {"full": full, "core": core, "quals": q, "key": norm_key(core)}

    # ---- figure matches against the hand transcription (same year, same country, same division) ----
    # A ledger line and a hand-transcribed line are the same entry when their value is identical in a division,
    # that value occurs once on each side, and either the quantity is identical too or the names share a word.
    figure_votes = defaultdict(Counter)
    div_to_hand = {"London": "London", "Out Ports": "Other English Ports", "England": "England",
                   "Scotland": "Scotland", "Great Britain": "Great Britain"}
    by_page = defaultdict(list)
    for r in ledger:
        if r["is_total_row"] != "True":
            by_page[(r["year"], r["country"])].append(r)
    for (year, country), lines in by_page.items():
        h = hand.get((year, country))
        if not h:
            continue
        for div, hdiv in div_to_hand.items():
            if div not in lines[0]["_spec"]["divisions"]:
                continue
            _, _, qcol, vcol = lines[0]["_spec"]["divisions"][div][:4]
            o_vals = Counter(l[vcol].strip() for l in lines if l[vcol].strip())
            h_vals = Counter(v[hdiv][1] for v in h.values() if hdiv in v and v[hdiv][1])
            h_by_val = {v[hdiv][1]: (name, v[hdiv][0]) for name, v in h.items() if hdiv in v and v[hdiv][1]}
            for l in lines:
                val = l[vcol].strip()
                if not val or re.fullmatch(r"0(\.0)*", val) or o_vals[val] != 1 or h_vals.get(val) != 1:
                    continue
                hname, hqty = h_by_val[val]
                info = heading_info[(l["commodity_group"].strip(), l["commodity"].strip())]
                same_qty = re.sub(r"\.0$", "", l[qcol].strip()) == re.sub(r"\.0$", "", hqty) and hqty != ""
                shared = set(loose_key(info["core"]).split()) & set(loose_key(hname).split())
                if same_qty or shared:
                    figure_votes[info["key"]][hname] += 1

    # ---- map each heading core to a concept ----
    def map_heading(info):
        key, core = info["key"], info["core"]
        x = xw_keys.get(key) or next((r for r in xw_patterns if r["_rx"].fullmatch(key)), None)
        if x:
            x["_used"] += 1
            if x["action"] == "map":
                return x["concept_id"], "curated_crosswalk", x["relation"]
            return "", x["action"], ""
        if key in reg_by_key:
            return reg_by_key[key], "exact_heading", "exact"
        parts = [p.strip() for p in core.split(",") if p.strip()]
        # "Corn, Wheat" -> "Wheat": only for class words that never name a commodity themselves
        if len(parts) >= 2 and norm_key(parts[0]) in CLASS_ONLY_GROUPS:
            k2 = norm_key(" ".join(parts[1:]))
            if k2 in reg_by_key:
                return reg_by_key[k2], "rule_class_word_dropped", "exact"
        # same words in another order, singular/plural ignored: "Skins, Seal" = "Seal Skins"
        # (a single word is never matched this way: "Corks" are not "Cork")
        cands = reg_by_loose.get(loose_key(core), set()) if len(key.split()) > 1 else set()
        if len(cands) == 1:
            return next(iter(cands)), "rule_same_words_reordered", "exact"
        if key in forms:
            return forms[key], "gazetteer_form", "exact"
        votes = figure_votes.get(key)
        if votes:
            (hname, n), *rest = votes.most_common(2)
            if not rest or rest[0][1] < n:
                cid = reg_by_key.get(norm_key(hname))
                if cid:
                    return cid, "hand_transcription_figures", "as_hand_transcribed"
        # "Tea, Bohea": a line under a class heading, with no concept of its own, is a kind of the class concept
        head = re.split(r"\s*(?:,|—|–|:|\s-\s)\s*", core, maxsplit=1)
        if len(head) == 2 and head[1].strip():
            p = class_prefixes.get(norm_key(head[0]))
            if p:
                p["_used"] += 1
                # the words after the class may name a concept of their own: decided pair by pair
                rk = norm_key(head[1])
                named = reg_by_key.get(rk)
                if not named and len(rk.split()) > 1:
                    c = reg_by_loose.get(loose_key(head[1]), set())
                    named = next(iter(c)) if len(c) == 1 else None
                if named and named != p["concept_id"]:
                    d = class_remainders.get((norm_key(head[0]), named))
                    if d is None:
                        undecided_remainders[(norm_key(head[0]), named, core)] += 1
                    else:
                        d["_used"] += 1
                        if d["action"] == "remainder":
                            return named, "rule_class_prefix_remainder", "exact"
                return p["concept_id"], "rule_class_prefix", "narrower"
        return "", "unmapped", ""

    for info in heading_info.values():
        info["concept_id"], info["basis"], info["relation"] = map_heading(info)

    if undecided_remainders:
        raise SystemExit("curated_cust4_class_remainders.tsv: undecided class + named concept pairs (add a row for each): "
                         + "; ".join(f"{k[0]!r} + {k[1]} {reg[k[1]]!r} (e.g. {k[2]!r})" for k in list(undecided_remainders)[:20]))
    stale_rem = [r for r in class_remainders.values() if not r["_used"]]
    if stale_rem and not os.environ.get("OE_LENIENT_FIXES"):
        raise SystemExit("curated_cust4_class_remainders.tsv: rows that match no ledger heading (stale?): "
                         + "; ".join(f"line {r['_line']} {r['prefix_key']!r} {r['concept_id']}" for r in stale_rem[:20]))
    stale_prefixes = [r for r in class_prefixes.values() if not r["_used"]]
    if stale_prefixes and not os.environ.get("OE_LENIENT_FIXES"):
        raise SystemExit("curated_cust4_class_prefixes.tsv: prefixes that match no ledger heading (stale?): "
                         + "; ".join(f"line {r['_line']} {r['prefix_key']!r}" for r in stale_prefixes[:20]))
    unused = [r for r in list(xw_keys.values()) + xw_patterns if not r["_used"]]
    if unused:
        msg = ("curated_cust4_heading_crosswalk.tsv: rows that match no ledger heading (stale?): "
               + "; ".join(f"line {r['_line']} {r['heading_key']!r}" for r in unused[:20]))
        if not os.environ.get("OE_LENIENT_FIXES"):
            raise SystemExit(msg)
        print("WARNING", msg)

    # ---- observations ----
    obs, flags_count = [], Counter()
    heading_rows, heading_first = Counter(), {}
    unit_rows = Counter()
    checks = Counter()
    for r in ledger:
        spec = r["_spec"]
        hk = (r["commodity_group"].strip(), r["commodity"].strip())
        info = heading_info[hk]
        is_total = r["is_total_row"] == "True"
        base_id = f"c4_{r['vol_id']}_{int(r['seq_num']):03d}_{int(r['row_idx']):03d}"
        common = {
            "extraction_layer": "llm_extracted", "source_file": r["_file"], "vol_id": r["vol_id"],
            "tna_ref": r["tna_ref"], "image_seq": r["seq_num"], "ledger_page": r["ledger_page_num"],
            "row_idx": r["row_idx"], "series_name": SERIES, "year": r["year"],
            "commodity_group_as_printed": r["commodity_group"].strip(),
            "commodity_as_printed": r["commodity"].strip(), "origin_as_printed": r["country"].strip(),
            "unit_as_printed": r["unit"].strip(), "unit_norm": unit_norm(r["unit"]),
        }
        if is_total:
            common.update({"heading_full": "", "heading_core": "", "status_qualifiers": "", "concept_id": "",
                           "concept_label": "", "mapping_basis": "country_total", "mapping_relation": ""})
        else:
            common.update({"heading_full": info["full"], "heading_core": info["core"],
                           "status_qualifiers": ";".join(info["quals"]), "concept_id": info["concept_id"],
                           "concept_label": labels.get(info["concept_id"], ""), "mapping_basis": info["basis"],
                           "mapping_relation": info["relation"]})
            # The 1890s ledgers enter each country's goods in two parts, free of duty and liable to duty.
            section = (r.get("duty_section") or "").strip().replace("_", " ")
            if section:
                common["status_qualifiers"] = ";".join(x for x in (common["status_qualifiers"], section) if x)
            heading_rows[hk] += 1
            heading_first.setdefault(hk, (f"{r['tna_ref']} " + (f"p. {r['ledger_page_num']}" if r["ledger_page_num"].strip()
                                                        else f"image {r['seq_num']}")
                                     + f" ({r['country'].strip()})"))
            unit_rows[r["unit"].strip()] += 1

        pounds, emitted = {}, 0
        whole = spec.get("whole_pound_values", False)
        for div, cols in spec["divisions"].items():
            bcol, fcol, tcol, vcol, dcol = cols[:5]
            rcol = cols[5] if len(cols) > 5 else None
            rv = r[rcol].strip() if rcol else ""
            b = r[bcol].strip() if bcol else ""
            f = r[fcol].strip() if fcol else ""
            t = r[tcol].strip() if tcol else ""
            v = r[vcol].strip() if vcol else ""
            d = r[dcol].strip() if dcol else ""
            if not (b or f or t or v or d or rv):
                continue
            qa = [spec["value_flag"]] if spec.get("value_flag") and rv else []
            if t:
                amount, basis = t, "total_as_printed"
            elif b and not f:
                amount, basis = b, "british_bottoms_only"
            elif f and not b:
                amount, basis = f, "foreign_bottoms_only"
            elif b and f:
                amount, basis = "", "no_total_printed"
                qa.append("british_and_foreign_without_total")
            else:
                amount, basis = "", ""
            if b and f and t and not is_total:
                un = unit_norm(r["unit"])
                qb, qf, qt = (quantity_in_smallest_part(x, un) for x in (b, f, t))
                if None not in (qb, qf, qt):
                    ok = qb + qf == qt
                    checks["british+foreign=total", ok] += 1
                    if not ok:
                        qa.append("qty_british_plus_foreign_ne_total")
            vp, vflag = lsd_to_pounds(v, whole, r["year"] in TENTHS_YEARS)
            rp, rflag = lsd_to_pounds(rv, whole)
            dp, dflag = lsd_to_pounds(d)
            if vflag:
                qa.append(vflag)
            if rflag:
                qa.append("real_" + rflag)
            if dflag:
                qa.append("duty_" + dflag.replace("value_", ""))
            if vp:
                pounds[div] = float(vp)
            rec = dict(common)
            rec.update({
                "record_id": f"{base_id}_{norm_key(div).replace(' ', '')}", "destination": div,
                "row_kind": ("country_total" if is_total else "origin_total"
                             if (r["year"], norm_key(r["country"])) in origin_totals else "other_account"
                             if (r["year"], norm_key(r["country"])) in other_accounts else "entry"),
                "qty_british_bottoms": b, "qty_foreign_bottoms": f, "qty_total_as_printed": t if bcol else "",
                "amount_as_printed": amount, "amount_basis": basis, "amount_numeric": plain_number(amount),
                "value_as_printed": v, "value_pounds": vp,
                "real_value_as_printed": rv, "real_value_pounds": rp, "duty_as_printed": d, "duty_pounds": dp,
                "_qa": qa,
            })
            obs.append(rec)
            emitted += 1
        if emitted == 0:
            rec = dict(common)
            rec.update({"record_id": f"{base_id}_none", "destination": "",
                        "row_kind": "country_total" if is_total else "listed_no_entry", "_qa": []})
            obs.append(rec)
            emitted = 1
        # arithmetic the ledger itself should satisfy (to the penny)
        line_flags = []
        if not r["ledger_page_num"].strip():
            # the page number was not read from this image; the row is cited by TNA reference and image number
            line_flags.append("ledger_page_not_read")
        if not is_total and hk == ("", ""):
            # no heading was read for this line: a summary of countries at the end of a volume (1840), or the
            # facing page of an opening whose headings were not carried across (1815). Left unmapped.
            line_flags.append("heading_not_read")
        if not is_total:
            if "London" in pounds and "Out Ports" in pounds and "England" in pounds:
                ok = abs(pounds["London"] + pounds["Out Ports"] - pounds["England"]) < 0.0045
                checks["london+outports=england", ok] += 1
                if not ok:
                    line_flags.append("value_london_plus_outports_ne_england")
            if "England" in pounds and "Scotland" in pounds and "Great Britain" in pounds:
                ok = abs(pounds["England"] + pounds["Scotland"] - pounds["Great Britain"]) < 0.0045
                checks["england+scotland=gb", ok] += 1
                if not ok:
                    line_flags.append("value_england_plus_scotland_ne_gb")
        for rec in obs[-emitted:]:
            fl = rec.pop("_qa") + line_flags
            rec["qa_flags"] = ";".join(fl)
            for x in fl:
                flags_count[x] += 1

    # ---- unheaded totals: a line with no heading and no quantity whose value equals the sum of the other lines of
    # its country (same year and division; the total can fall in the next part file) is the ledger's own total of that country, read as a line.
    # Counted, it would double the country (1812: £42M; 1857: £52M).
    acct = defaultdict(float)
    for rec in obs:
        if (rec["row_kind"] == "entry" and rec.get("mapping_basis") != "not_commodity"
                and (rec["heading_full"] or rec["amount_as_printed"])):
            acct[rec["year"], norm_key(rec["origin_as_printed"]), rec["destination"]] += float(
                rec.get("value_pounds") or rec.get("real_value_pounds") or 0)
    unheaded = Counter()
    for rec in obs:
        if rec["row_kind"] != "entry" or rec["heading_full"] or rec["amount_as_printed"]:
            continue
        v = float(rec.get("value_pounds") or rec.get("real_value_pounds") or 0)
        rest = acct[rec["year"], norm_key(rec["origin_as_printed"]), rec["destination"]]
        if v > 0 and rest > 0 and abs(v - rest) <= max(2.0, 0.02 * rest):
            rec["row_kind"] = "country_total"
            rec["qa_flags"] = ";".join(x for x in (rec["qa_flags"], "unheaded_line_equals_country_sum") if x)
            flags_count["unheaded_line_equals_country_sum"] += 1
            unheaded[rec["year"]] += 1
    print("unheaded lines read as country totals:", dict(sorted(unheaded.items())))
    mark_unheaded_pages(obs, flags_count)

    apply_concepts_by_origin(obs, labels, load_origin_crosswalk(), flags_count)
    apply_lines_under_wrong_heading(obs, labels, flags_count)
    for rec in obs:
        rec.setdefault("amount_corrected", "")
    apply_value_columns(obs, flags_count)
    fixes = apply_hand_checked_figures(obs, flags_count)
    partly = read_partial_values(obs, load_origin_crosswalk(), flags_count)
    print("values partly read and used:", dict(Counter(x["rule"] for x in partly)))
    fixes += reconcile_with_abstracts(obs, load_origin_crosswalk(), flags_count, load_hand_totals(reg))
    fixes += reconcile_quantities_with_abstracts(obs, load_origin_crosswalk(), flags_count)
    leads = [x for x in fixes if x["rule"] in ("exact", "near", "exact_quantity")]
    fixes = [x for x in fixes if x["rule"] not in ("exact", "near", "exact_quantity")]
    print("figures corrected:", dict(Counter((x["field"].split("_")[0], x["rule"]) for x in fixes)))
    mark_abstract_lines(obs, load_origin_crosswalk(), flags_count)
    withheld = mark_values_withheld(obs, labels, flags_count)
    print("commodity-years withheld from charts:", len(withheld))

    OUT.mkdir(parents=True, exist_ok=True)
    with gzip.GzipFile(OUT / "cust4_observations.tsv.gz", "wb", mtime=0) as gz:
        import io
        tw = io.TextIOWrapper(gz, encoding="utf-8", newline="")
        w = csv.DictWriter(tw, fieldnames=OBS_COLUMNS, delimiter="\t", lineterminator="\n", extrasaction="ignore",
                           restval="")
        w.writeheader()
        w.writerows(obs)
        tw.flush()

    # ---- headings table ----
    hrows = []
    for hk, n in heading_rows.items():
        i = heading_info[hk]
        hrows.append({"ledger_rows": n, "commodity_group_as_printed": hk[0], "commodity_as_printed": hk[1],
                      "heading_core": i["core"], "heading_key": i["key"],
                      "status_qualifiers": ";".join(i["quals"]), "concept_id": i["concept_id"],
                      "concept_label": labels.get(i["concept_id"], ""), "mapping_basis": i["basis"],
                      "mapping_relation": i["relation"], "first_seen": heading_first[hk]})
    hrows.sort(key=lambda x: (x["heading_key"], x["commodity_group_as_printed"], x["commodity_as_printed"]))
    with open(OUT / "cust4_headings.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(hrows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(hrows)

    rep_cols = ["year", "tna_ref", "source_file", "image_seq", "repeat_of_file", "repeat_of_image_seq",
                "ledger_lines_dropped", "lines_compared", "lines_on_kept_image", "lines_the_same"]
    with open(OUT / "cust4_repeated_images.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=rep_cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(repeated)

    fix_cols = ["year", "record_id", "source_file", "image_seq", "row_idx", "destination", "origin_as_printed",
                "heading_full", "concept_id", "field", "as_printed", "figure_before", "figure_after", "rule", "slip",
                "countries_minus_total", "total", "total_source"]
    for name, rows_ in (("cust4_figure_corrections.tsv", fixes), ("cust4_total_leads.tsv", leads)):
        with open(OUT / name, "w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fix_cols, delimiter="\t", lineterminator="\n")
            w.writeheader()
            w.writerows(rows_)

    pr_cols = ["year", "record_id", "destination", "origin_as_printed", "heading_full", "concept_id",
               "amount_as_printed", "unit_as_printed", "field", "as_printed", "value_used", "reading", "rule", "lowest",
               "highest", "witness"]
    with open(OUT / "cust4_values_partly_read.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=pr_cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(partly)

    wh_cols = ["year", "concept_id", "concept_label", "reason", "ledger_lines", "lines_value_unread", "value_read",
               "value_unread_estimate", "share_unread_estimate", "example_record", "example_origin",
               "example_value_as_printed", "rationale"]
    with open(OUT / "cust4_values_withheld.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=wh_cols, delimiter="\t", lineterminator="\n", restval="")
        w.writeheader()
        w.writerows(withheld)

    with open(OUT / "cust4_units.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["unit_as_printed", "unit_norm", "ledger_rows"])
        for u, n in sorted(unit_rows.items(), key=lambda x: (unit_norm(x[0]), x[0])):
            w.writerow([u, unit_norm(u), n])

    # ---- origins: every country or place the ledgers enter goods under, and the place it is linked to ----
    origin_xw = load_origin_crosswalk()
    o_lines, o_years, o_forms = Counter(), defaultdict(set), defaultdict(Counter)
    for r in ledger:
        if r["is_total_row"] == "True":
            continue
        k = norm_key(r["country"])
        o_lines[k] += 1
        o_years[k].add(r["year"])
        o_forms[k][r["country"].strip()] += 1
    in_ledger = {norm_key(r["country"]) for r in ledger}  # total rows included
    stale = sorted(k for k in origin_xw if k not in in_ledger)
    if stale:
        msg = "curated_cust4_origin_crosswalk.tsv: rows that match no ledger origin (stale?): " + "; ".join(stale[:20])
        if not os.environ.get("OE_LENIENT_FIXES"):
            raise SystemExit(msg)
        print("WARNING", msg)
    with open(OUT / "cust4_origins.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["origin_key", "origin_as_printed", "ledger_lines", "years", "link", "relation", "place_id",
                    "place_label", "lat", "lon", "coord_source"])
        for k in sorted(o_lines, key=lambda k: (-o_lines[k], k)):
            x = origin_xw.get(k, {})
            w.writerow([k, o_forms[k].most_common(1)[0][0], o_lines[k], " ".join(sorted(o_years[k])),
                        x.get("action", "not_yet_linked"), x.get("relation", ""), x.get("qid", ""),
                        x.get("wd_label", ""), x.get("lat", ""), x.get("lon", ""), x.get("coord_source", "")])
    linked_lines = sum(n for k, n in o_lines.items() if origin_xw.get(k, {}).get("action") == "place")
    print(f"origins {len(o_lines):,} | linked to a place {sum(1 for k in o_lines if origin_xw.get(k, {}).get('action') == 'place'):,} "
          f"({linked_lines:,} of {sum(o_lines.values()):,} lines)")

    # ---- review queue: one row per unmapped heading key, with candidate concepts sharing its rarest words ----
    by_key = defaultdict(lambda: {"rows": 0, "examples": Counter(), "first": ""})
    for h in hrows:
        if h["mapping_basis"] != "unmapped":
            continue
        e = by_key[h["heading_key"]]
        e["rows"] += h["ledger_rows"]
        e["examples"][h["heading_core"]] += h["ledger_rows"]
        e["first"] = e["first"] or h["first_seen"]
    tok_index = defaultdict(set)
    for cid, lab in reg.items():
        for t in loose_key(lab).split():
            tok_index[t].add(cid)

    def candidates(key):
        toks = [t for t in loose_key(key).split() if t in tok_index and not t.isdigit()]
        score = Counter()
        for t in toks:
            for cid in tok_index[t]:
                score[cid] += 1.0 / len(tok_index[t])
        best = sorted(score.items(), key=lambda x: (-x[1], x[0]))[:3]
        return " | ".join(f"{cid} {reg[cid]}" for cid, _ in best)

    queue = sorted(by_key.items(), key=lambda x: (-x[1]["rows"], x[0]))
    with open(OUT / "cust4_review_queue.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["ledger_rows", "heading_key", "heading_example", "first_seen", "candidate_concepts"])
        for key, e in queue:
            w.writerow([e["rows"], key, e["examples"].most_common(1)[0][0], e["first"], candidates(key)])

    def line_arithmetic(l, div):
        """Does this layer's figure for `div` satisfy the ledger's own sums on that line?"""
        d = l["_spec"]["divisions"]
        v = {k: lsd_to_pounds(l[d[k][3]])[0] for k in d}
        v = {k: float(x) for k, x in v.items() if x}
        out = []
        if div in ("London", "Out Ports", "England") and {"London", "Out Ports", "England"} <= set(v):
            out.append(abs(v["London"] + v["Out Ports"] - v["England"]) < 0.0045)
        if div in ("England", "Scotland", "Great Britain") and {"England", "Scotland", "Great Britain"} <= set(v):
            out.append(abs(v["England"] + v["Scotland"] - v["Great Britain"]) < 0.0045)
        if not out:
            return "not testable"
        return "holds" if all(out) else "fails"

    # ---- validation against the hand transcription ----
    val = Counter()
    disagreements = []
    core_to_cid = {}
    for (year, country), lines in sorted(by_page.items()):
        h = hand.get((year, country))
        if not h:
            continue
        h_by_cid = defaultdict(list)
        for name in h:
            cid = reg_by_key.get(norm_key(name))
            if cid:
                h_by_cid[cid].append(name)
        o_by_cid = defaultdict(list)
        for l in lines:
            info = heading_info[(l["commodity_group"].strip(), l["commodity"].strip())]
            if info["concept_id"]:
                o_by_cid[info["concept_id"]].append(l)
        for cid, ls in o_by_cid.items():
            if len(ls) != 1 or len(h_by_cid.get(cid, [])) != 1:
                continue  # summed or split lines cannot be compared one to one
            l, hv = ls[0], h[h_by_cid[cid][0]]
            for div, hdiv in div_to_hand.items():
                if div not in l["_spec"]["divisions"]:
                    continue
                vcol = l["_spec"]["divisions"][div][3]
                if hdiv in hv and hv[hdiv][1] and l[vcol].strip():
                    same = hv[hdiv][1] == l[vcol].strip()
                    val["value_same" if same else "value_differs"] += 1
                    if not same:
                        disagreements.append((year, country, l["commodity"].strip(), div, l[vcol].strip(),
                                              hv[hdiv][1], line_arithmetic(l, div)))

    # ---- report ----
    n_lines = sum(heading_rows.values())
    basis_rows, basis_names = Counter(), Counter()
    for h in hrows:
        basis_rows[h["mapping_basis"]] += h["ledger_rows"]
        basis_names[h["mapping_basis"]] += 1
    vols = Counter((r["vol_id"], r["tna_ref"], r["year"]) for r in ledger)
    rep = ["# CUST 4 ledger layer: ingest report\n",
           "Layer-2 (`llm_extracted`) rows from the TNA CUST 4 import ledgers, built by "
           "`scripts/build_cust4_layer.py`. This file is regenerated on every build.\n",
           "## Volumes\n", "| Volume | TNA reference | Year | Ledger lines |", "|---|---|---|---|"]
    for (vid, ref, year), n in sorted(vols.items()):
        rep.append(f"| {vid} | {ref} | {year} | {n:,} |")
    rep += ["", f"Ledger lines with a commodity: **{n_lines:,}** under **{len(hrows):,}** distinct headings "
            f"({len({h['heading_key'] for h in hrows}):,} after status wording and abbreviations are read). "
            f"Observation rows written: **{len(obs):,}**.\n",
            "## How headings reached a concept\n", "| Basis | Headings | Ledger lines | Share of lines |",
            "|---|---|---|---|"]
    order = ["curated_crosswalk", "exact_heading", "rule_class_word_dropped", "rule_same_words_reordered",
             "gazetteer_form", "hand_transcription_figures", "rule_class_prefix_remainder", "rule_class_prefix", "not_commodity", "new_concept_needed", "unmapped"]
    for b in order:
        if basis_names[b]:
            rep.append(f"| {b} | {basis_names[b]:,} | {basis_rows[b]:,} | {100 * basis_rows[b] / n_lines:.1f}% |")
    year_basis = defaultdict(Counter)
    for r in ledger:
        if r["is_total_row"] != "True":
            b = heading_info[(r["commodity_group"].strip(), r["commodity"].strip())]["basis"]
            kind = ("mapped" if b not in ("unmapped", "not_commodity", "new_concept_needed") else b)
            year_basis[r["year"]][kind] += 1
    rep += ["", "## Coverage by year\n", "| Year | Ledger lines | Mapped | Not a commodity | New concept needed | "
            "Unmapped |", "|---|---|---|---|---|---|"]
    for y, c in sorted(year_basis.items()):
        n = sum(c.values())
        rep.append(f"| {y} | {n:,} | {c['mapped']:,} ({100 * c['mapped'] / n:.1f}%) | {c['not_commodity']:,} | "
                   f"{c['new_concept_needed']:,} | {c['unmapped']:,} ({100 * c['unmapped'] / n:.1f}%) |")
    qc = Counter()
    for h in hrows:
        for q in h["status_qualifiers"].split(";"):
            if q:
                qc[q] += h["ledger_rows"]
    rep_by_year = defaultdict(lambda: [0, 0])
    for d in repeated:
        rep_by_year[d["year"]][0] += 1
        rep_by_year[d["year"]][1] += d["ledger_lines_dropped"]
    rep += ["", "## Page images transcribed twice\n",
            "Some pages were photographed twice and both images transcribed. Images are compared by the figures "
            f"on their lines; where at least {REPEAT_MIN_SHARE:.0%} of the lines on each of two images of a volume are "
            "the same, they are one page, and only the image with more lines is kept (see `drop_repeated_images` "
            "and `cust4_repeated_images.tsv`). The ledger lines above are counted after this.\n",
            "| Year | Images left out | Ledger lines left out |", "|---|---|---|"]
    rep += [f"| {y} | {a:,} | {b:,} |" for y, (a, b) in sorted(rep_by_year.items())] or ["| none | | |"]
    rep += ["", "## Status wording read out of headings\n", "| Qualifier | Ledger lines |", "|---|---|"]
    rep += [f"| {q} | {n:,} |" for q, n in sorted(qc.items())]
    rep += ["", "## Arithmetic the ledger should satisfy\n",
            "Values are tested to the penny. Quantities by British and foreign ships are tested against the "
            "printed total wherever the unit can be added exactly (whole numbers, cwt. qr. lb., tons cwt. qr. lb., "
            "qr. bush., and goods entered by value).\n",
            "| Check | Holds | Fails |", "|---|---|---|"]
    for name in ("london+outports=england", "england+scotland=gb", "british+foreign=total"):
        rep.append(f"| {name} | {checks[name, True]:,} | {checks[name, False]:,} |")
    rep += ["", "## Agreement with the hand transcription\n",
            "Compared only where one ledger line and one hand-transcribed line reach the same concept for the "
            "same year and country (the hand transcription renamed headings and summed duty lines, so other "
            "lines cannot be compared one to one).\n",
            f"- Values identical: **{val['value_same']:,}**; different: **{val['value_differs']:,}**\n"]
    if disagreements:
        rep += ["The last column tests this layer's figure against the ledger's own sums on that line "
                "(London + Out Ports = England; England + Scotland = Great Britain).\n",
                "| Year | Country | Ledger heading | Division | This layer | Hand transcription | Ledger sum |",
                "|---|---|---|---|---|---|---|"]
        rep += [f"| {' | '.join(d)} |" for d in disagreements[:40]]
    rep += ["", "## Flags on observation rows\n"]
    rep += [f"- `{k}`: {n:,}" for k, n in sorted(flags_count.items())] or ["- none"]
    rep += ["", f"## Review queue\n\n{len(queue):,} heading keys ({basis_rows['unmapped']:,} ledger lines) have no "
            "concept yet; see `cust4_review_queue.tsv`, largest first.\n"]
    (OUT / "CUST4_INGEST_REPORT.md").write_text("\n".join(rep), encoding="utf-8")

    print(f"volumes {len(vols)}  ledger lines {n_lines:,}  observation rows {len(obs):,}")
    for b in order:
        if basis_names[b]:
            print(f"  {b:28s} headings {basis_names[b]:5,}  lines {basis_rows[b]:6,}  {100*basis_rows[b]/n_lines:5.1f}%")
    print("checks", dict(checks), "| hand transcription", dict(val), "| flags", dict(flags_count))


if __name__ == "__main__":
    sys.exit(main())
