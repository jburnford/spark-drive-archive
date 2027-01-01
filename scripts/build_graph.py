#!/usr/bin/env python3
"""Build the Global Ghost Acres working graph: CSV files for `neo4j-admin database import`.

The graph is a working store for questions that cross layers ("where did the inputs of calico printing come from in
1870 and 1899?"). It is rebuilt from scratch from the repository's tables every time and never edited by hand: fixes
go into the curated tables, as everywhere else. The published RDF remains the public form of the data.

Slice 1 (this script): the vocabulary, the end-use network, the CUST 4 ledgers, Urquhart's port lists (1869, 1875,
1892, 1910) and the text-mined claims (first pass).

Nodes                                   Relationships
  Commodity  {id: htc:…}                  (Commodity)-[:SAME_GOODS_AS]->(Commodity)   same_commodity_as
  Substance  {id: htc:sub_…}              (Commodity)-[:INCLUDES]->(Commodity)        narrower kinds, combined parts
  Industry   {id: oe:ind_…}               (Commodity)-[:FORM_OF]->(Substance)         the vocabulary's substance group
  Place      {id: QID or minted id}       (Commodity)-[:USED_IN {role, quote, citation}]->(Industry)
                                            (Commodity)-[:PRODUCT_OF {same}]->(Industry)   made, not an input
  Port       {id: oep:port_…}             (Port)-[:IS_PLACE]->(Place)
  Source     {id: src:…}                  (Flow|Listing|Claim)-[:OF]->(Commodity)
  Flow       CUST 4: value of one          (Flow)-[:FROM {relation}]->(Place)
             commodity from one origin     (Listing)-[:AT]->(Port)
             in one year                   (Claim)-[:NAMES_PLACE {role, as_printed, grounded_by}]->(Place)
  Listing    one item of a port's          (Flow|Listing|Claim)-[:IN]->(Source)
             Urquhart import/export list
  Claim      one text-mined claim, with     (Claim)-[:OF_SUBSTANCE]->(Substance)     when no single heading fits
             its verbatim quote
  GraphMeta  the commit, date and ledger years this graph was built from (one node)

Flow.quantity is in Flow.quantity_unit (lb for weights: 112 to the cwt), and Flow.unit_value is pounds sterling per that
unit; both are empty when any line lacks a figure or the lines use different kinds of measure (unit_mixed).

How a claim reaches a commodity: its printed commodity, normalised (accents folded), is a form in the commodity
gazetteer (not one flagged ambiguous when alone) that names one concept. Failing that it reaches a substance group
(only those labelled "(substance group)", less the broad ones in BROAD_SUBSTANCES): when the form names several
concepts that all belong to that one group ("rubber"), or when the printed name is the group's own name ("tin",
"silk", "iron ore"). Before either, a name that means something else at a place is read by curated_claim_commodity_by_place.tsv
("camphor" from Borneo: `commodity_basis` curated_by_place). How it reaches a place: (1) a name the project has already decided (archive places,
CUST 4 origins, the handbook grounding, the port gazetteer and its variants); (2) a reviewed decision in
curated_calico_text_place_links.tsv whose context (a US state, or a place already placed in the same section, or a
colony named by the page heading) is found in the claim's section. Names reached neither way stay on the claim as
printed (`places_unplaced`).

Volume titles and printing years: layer2_llm/text/text_volumes.tsv.

Slice 2 (scripts/graph_slice2.py, which describes it): the v5 industry ontology (Trade, Process, Material, with their
sourced links), the London map (Works, Firm, MapIndustry) and three more evidence layers (Timber Trades Journal,
archive page counts, Ceylon fertilisers).

Inputs outside the repository (untracked review folders; override with --reviews):
  reviews/2026-12-11/text_pilot/   claims, sections, curated_calico_text_place_links.tsv
  reviews/2026-12-08/handbook_place_pilot/full_run/      handbook place grounding

Usage: python3 scripts/build_graph.py [--out build/graph] [--reviews /home/jic823/spark-drive-archive/reviews]
"""
import argparse
import csv
import glob
import gzip
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_cust4_layer import norm_key as cust4_key  # noqa: E402  the ledger's own origin key
import cust4_units  # noqa: E402  the one reader of ledger quantities

GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
TIERS = ["commodities_concepts.jsonl", "ledger_attested_concepts.jsonl", "document_attested_concepts.jsonl",
         "journal_attested_concepts.jsonl"]
URQUHART = {1869: "1st ed. (1869)", 1875: "3rd ed. (1875)", 1892: "7th ed. (1892)", 1910: "14th ed. (1910)"}
CLAIM_RUNS = ["runs/full_v8_nibi", "runs/inc_*"]  # the full first pass and the Chandra increments; not test runs
# Substance groups whose name is too broad, or names a use rather than a material, for a claim's printed word to be
# taken as that group: "wood" is the cooperage group, "seed", "ore", "metal", "dye" and "textile" cover many goods.
BROAD_SUBSTANCES = {"seed", "ore", "metal", "machine", "ship", "match", "mat", "wood", "dye", "textile", "liquor",
                    "painters colours", "painters colours and pigments", "medication", "vegetable", "fruit"}

csv.field_size_limit(10 ** 9)


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        lines = [l for l in fh if not l.startswith("#")]
    return list(csv.DictReader(lines, delimiter="\t"))


def nk(s):
    """Name key for place names (as the calico grounding used it)."""
    s = re.sub(r"[*_.]", "", (s or "").lower()).strip()
    s = re.sub(r"^the ", "", s)
    return re.sub(r"\s+", " ", s)


def ck(s, fold=False):
    """Commodity key: lower case, letters and digits, single spaces; the gazetteer's surface_norm. With fold,
    accents are dropped first (bêche-de-mer -> beche de mer) instead of splitting the word."""
    s = (s or "").lower().replace("&", " and ")
    if fold:
        s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[‐-―-]", " ", s)
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def singular(k):
    w = k.split()
    if not w:
        return k
    t = w[-1]
    if len(t) > 4 and t.endswith("ies"):
        t = t[:-3] + "y"
    elif len(t) > 3 and t.endswith("es") and t[-3] in "sxz":
        t = t[:-2]
    elif len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
        t = t[:-1]
    return " ".join(w[:-1] + [t])


def ledger_line(cols):
    """The rows that make up one printed ledger line's total, from {destination: row}. Ledgers of 1809-1827 print
    London, Out Ports, England, Scotland and Great Britain side by side on one line; those are parts and sums of one
    figure, so adding them all counts the goods two or three times. The widest total printed is taken; only where no
    total has a value are its parts added."""
    val = lambda d: d in cols and bool(cols[d]["value_pounds"] or cols[d]["real_value_pounds"])
    for d in ("United Kingdom", "Great Britain"):
        if val(d):
            return [cols[d]]
    parts = [["England"] if val("England") else [d for d in ("London", "Out Ports") if val(d)],
             [d for d in ("Scotland",) if val(d)]]
    got = [cols[d] for p in parts for d in p]
    if got:
        return got
    rest = [d for d in cols if val(d)]
    first = rest or [d for d in ("United Kingdom", "Great Britain", "England") if d in cols] or list(cols)
    return [cols[first[0]]]


def git(*args):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


class Writer:
    def __init__(self, out):
        self.out = out
        self.files = {}
        self.counts = Counter()

    def write(self, name, header, row):
        if name not in self.files:
            fh = open(self.out / f"{name}.csv", "w", encoding="utf-8", newline="")
            w = csv.writer(fh)
            w.writerow(header)
            self.files[name] = (fh, w)
        self.files[name][1].writerow(["" if v is None else v for v in row])
        self.counts[name] += 1

    def close(self):
        for fh, _ in self.files.values():
            fh.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "build" / "graph"))
    ap.add_argument("--reviews", default=os.environ.get("OE_REVIEWS_ROOT", "/home/jic823/spark-drive-archive/reviews"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.csv"):
        f.unlink()
    rev = Path(a.reviews)
    text = rev / "2026-12-11" / "text_pilot"
    W = Writer(out)

    # ------------------------------------------------------------------ commodities
    concepts = {}
    for f in TIERS:
        for line in open(GROUND / f, encoding="utf-8"):
            if line.strip():
                c = json.loads(line)
                concepts[c["concept_id"]] = c
    for cid, c in concepts.items():
        o = c.get("ontology") or {}
        wd = (c.get("wikidata_anchor") or {}).get("qid") or ""
        W.write("commodity", ["id:ID", "label", "tier", "group_id", "group_label", "sector_id", "sector_label",
                              "qid", ":LABEL"],
                [cid, c.get("skos_prefLabel", ""), c.get("attestation_basis") or "customs_enumerated",
                 o.get("group_id", ""), o.get("group_label", ""), o.get("sector_id", ""), o.get("sector_label", ""),
                 wd, "Commodity"])
    # substance groups: the vocabulary's broader_id when it is a htc:sub_… group (labels from the extended scheme)
    sub_label = {}
    ext = json.load(open(GROUND / "commodities_skos_extended.jsonld", encoding="utf-8"))
    for n in ext["@graph"] if isinstance(ext, dict) else ext:
        i = n.get("@id", "")
        if i.startswith("htc:sub/"):
            lab = n.get("skos:prefLabel")
            sub_label["htc:" + i.split("/")[1]] = lab.get("@value") if isinstance(lab, dict) else (lab or "")
    sub_of, sub_members = {}, defaultdict(set)
    for cid, c in concepts.items():
        b = (c.get("ontology") or {}).get("broader_id") or ""
        if b.startswith("htc:sub_"):
            sub_of[cid] = b
            sub_members[b].add(cid)
            W.write("rel_form_of", [":START_ID", ":END_ID", ":TYPE"], [cid, b, "FORM_OF"])
    sub_name = {}  # usable substance groups: normalised name -> id
    for sid_, members in sorted(sub_members.items()):
        full = sub_label.get(sid_, sid_)
        name = re.sub(r"\s*\((substance )?group\)$", "", full)
        tight = full.endswith("(substance group)") and ck(name) not in BROAD_SUBSTANCES
        if tight:
            sub_name.setdefault(ck(name), sid_)
        m = re.search(r"_wd_(q\d+)$", sid_)
        W.write("substance", ["id:ID", "label", "qid", "members:int", "claims_may_link:boolean", ":LABEL"],
                [sid_, name, m.group(1).upper() if m else "", len(members), str(tight).lower(), "Substance"])
    usable_sub = set(sub_name.values())
    sub_name_flat = {k.replace(" ", ""): v for k, v in sub_name.items()}  # "cotton seed oil" = "cottonseed oil"

    rel_seen = set()
    for cid, c in concepts.items():
        for t in c.get("same_commodity_as") or []:
            if t in concepts and (t, cid) not in rel_seen:
                rel_seen.add((cid, t))
                W.write("rel_same_goods", [":START_ID", ":END_ID", ":TYPE"], [cid, t, "SAME_GOODS_AS"])
        down = set((c.get("has_narrower_kinds") or []) + (c.get("combines_concepts") or []))
        for t in sorted(down):
            if t in concepts:
                W.write("rel_includes", [":START_ID", ":END_ID", ":TYPE"], [cid, t, "INCLUDES"])
        for t in c.get("narrower_kind_of") or []:
            if t in concepts and cid not in set((concepts[t].get("has_narrower_kinds") or [])
                                                + (concepts[t].get("combines_concepts") or [])):
                W.write("rel_includes", [":START_ID", ":END_ID", ":TYPE"], [t, cid, "INCLUDES"])

    # ------------------------------------------------------------------ industries and end use
    industries = {}
    review = {}   # reviewed (a decision in curated_end_use_link_decisions.tsv) or mined; the JSONL carries it
    for line in open(GROUND / "end_use_network_links.jsonl", encoding="utf-8"):
        if line.strip():
            j = json.loads(line)
            review[j["industry_id"], j["commodity_id"]] = j["review_status"]
    for r in read_tsv(GROUND / "end_use_network_links.tsv"):
        industries.setdefault(r["industry_id"], (r["industry_label"], r["industry_sector"]))
        if r["commodity_id"] in concepts:
            W.write("rel_used_in", [":START_ID", ":END_ID", ":TYPE", "role", "role_label", "books:int",
                                    "mentions:int", "citation", "uri", "quote", "review_status"],
                    [r["commodity_id"], r["industry_id"],
                     "PRODUCT_OF" if r["production_role"] == "product" else "USED_IN", r["production_role"],
                     r["production_role_label"], r["book_count"] or None, r["mention_count"] or None,
                     r["primary_citation"], r["primary_uri"], r["primary_quote"],
                     review.get((r["industry_id"], r["commodity_id"]), "")])
    for iid, (lab, sec) in industries.items():
        W.write("industry", ["id:ID", "label", "sector", ":LABEL"], [iid, lab, sec, "Industry"])

    # ------------------------------------------------------------------ places
    places = {}  # id -> [label, lat, lon, qid]

    def place(pid, label, lat, lon, qid=""):
        if not pid:
            return None
        p = places.setdefault(pid, [label or pid, None, None, qid])
        if p[1] is None and lat not in ("", None):
            p[1], p[2] = float(lat), float(lon)
        if label and p[0] == pid:
            p[0] = label
        return pid

    # ------------------------------------------------------------------ ports
    gaz = {r["port_id"]: r for r in read_tsv(ROOT / "ports" / "port_gazetteer.tsv")}
    for pid, r in gaz.items():
        if r["wikidata_qid"]:
            place(r["wikidata_qid"], r["wd_label"] or r["port_name"], r["lat"], r["lon"], r["wikidata_qid"])
            W.write("rel_is_place", [":START_ID", ":END_ID", ":TYPE"], [pid, r["wikidata_qid"], "IS_PLACE"])

    sources = {}

    def source(sid, title, year, kind):
        sources.setdefault(sid, (title, year, kind))
        return sid

    # ------------------------------------------------------------------ CUST 4 flows
    stats0 = Counter()
    origins = {r["origin_key"]: r for r in read_tsv(ROOT / "layer2_llm" / "cust4" / "cust4_origins.tsv")}
    agg = {}
    scales = cust4_units.load_scales()
    split_lines = defaultdict(dict)   # printed lines with several destination columns, held until all are read
    years = set()

    def add_line(rows):
        r0 = rows[0]
        k = (int(r0["year"]), r0["concept_id"], cust4_key(r0["origin_as_printed"]))
        g = agg.setdefault(k, {"lines": 0, "valued": 0, "value": 0.0, "printed": Counter(), "headings": Counter(),
                               "withheld": "", "qty": Counter(), "qlines": 0, "both": 0})
        years.add(k[0])
        # a commodity-year whose value is known to be short (cust4_values_withheld.tsv): kept, but marked
        for fl in ("year_withheld", "value_withheld"):
            if any(fl in r["qa_flags"] for r in rows):
                g["withheld"] = fl
        g["lines"] += 1
        g["printed"][r0["origin_as_printed"]] += 1
        g["headings"][r0["heading_full"]] += 1
        vals = [r["value_pounds"] or r["real_value_pounds"] for r in rows]
        if any(vals):
            g["valued"] += 1
            g["value"] += sum(float(v) for v in vals if v)
        # a quantity counts only if every part of the line has one, in one kind of measure
        qs = [None if r["amount_basis"] == "no_total_printed" else
              cust4_units.read_quantity(r["amount_corrected"] or r["amount_as_printed"], r["unit_norm"], scales) for r in rows]
        if all(qs) and len({q[0] for q in qs}) == 1:
            g["qlines"] += 1
            g["qty"][qs[0][0]] += float(sum(q[1] for q in qs))
            g["both"] += all(vals)

    with gzip.open(ROOT / "layer2_llm" / "cust4" / "cust4_observations.tsv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["row_kind"] != "entry" or r["concept_id"] not in concepts:
                continue
            if r["destination"] == "United Kingdom":
                add_line([r])
            else:
                split_lines[r["vol_id"], r["image_seq"], r["row_idx"]][r["destination"]] = r
    for cols in split_lines.values():
        add_line(ledger_line(cols))
    for (year, cid, okey), g in sorted(agg.items()):
        fid = f"flow:{year}:{cid}:{okey}"
        sid = source(f"src:cust4:{year}", f"TNA CUST 4 import ledger, {year}", year, "cust4_ledger")
        # quantity: only when every line has one in the same kind of measure. unit_value is pounds sterling per
        # quantity_unit, and only when every line has both figures and the value is not withheld
        mixed = len(g["qty"]) > 1
        fam = next(iter(g["qty"])) if len(g["qty"]) == 1 else ""
        whole = bool(fam) and g["qlines"] == g["lines"]
        qty = g["qty"][fam] if whole else None
        uv = g["value"] / qty if whole and qty and g["both"] == g["lines"] and not g["withheld"] else None
        W.write("flow", ["id:ID", "year:int", "origin_key", "origin_as_printed", "headings", "lines:int",
                         "valued_lines:int", "value:float", "withheld", "quantity:float", "quantity_unit",
                         "quantity_family", "quantity_lines:int", "unit_mixed:boolean", "unit_value:float", ":LABEL"],
                [fid, year, okey, " | ".join(g["printed"]), " | ".join(g["headings"]), g["lines"], g["valued"],
                 round(g["value"], 2) if g["valued"] else None, g["withheld"] or None,
                 round(qty, 4) if qty is not None else None, cust4_units.base_unit(fam) if whole else None,
                 fam or None, g["qlines"], str(mixed).lower(), float(f"{uv:.6g}") if uv is not None else None, "Flow"])
        stats0["flow_" + ("quantity_whole" if whole else "quantity_mixed" if mixed else "quantity_part_or_none")] += 1
        W.write("rel_of", [":START_ID", ":END_ID", ":TYPE"], [fid, cid, "OF"])
        W.write("rel_in", [":START_ID", ":END_ID", ":TYPE"], [fid, sid, "IN"])
        o = origins.get(okey)
        if o and o["link"] == "place" and o["place_id"]:
            place(o["place_id"], o["place_label"], o["lat"], o["lon"], o["place_id"] if o["place_id"].startswith("Q") else "")
            W.write("rel_from", [":START_ID", ":END_ID", ":TYPE", "relation"], [fid, o["place_id"], "FROM", o["relation"]])

    # ------------------------------------------------------------------ Urquhart listings
    uq_port = {r["urquhart_1910_id"]: pid for pid, r in gaz.items() if r.get("urquhart_1910_id")}
    for year, ed in URQUHART.items():
        sid = source(f"src:urquhart:{year}", f"G. D. Urquhart, Dues and Charges on Shipping, {ed}", year, "urquhart")
        if year == 1910:
            items = read_tsv(ROOT / "layer2_llm" / "urquhart_1910" / "urquhart_trade_items.tsv")
            port_of = uq_port
            now = {r["urquhart_id"]: r["country"] for r in items}
        else:
            items = read_tsv(ROOT / "layer2_llm" / "urquhart_1910" / f"urquhart_{year}_trade_items.tsv")
            ulinks = read_tsv(ROOT / "ports" / f"urquhart_{year}_links.tsv")
            port_of = {r[f"urquhart{year}_id"]: r["port_id"] for r in ulinks if r.get("port_id")}
            # `country` is the chapter the edition prints the port under (Banjarmasin under Holland); country_1910 is
            # the 1910 edition's chapter for the same port, which separates the colonies from the mother country
            now = {r[f"urquhart{year}_id"]: r["country_1910"] for r in ulinks}
        for r in items:
            lid = f"list:{year}:{r['urquhart_id']}:{r['direction']}:{r['item_seq']}"
            W.write("listing", ["id:ID", "edition:int", "urquhart_id", "port_name", "country", "country_1910", "page", "direction",
                                "item_as_printed", "term", "target_id", "target_label", "target_level", "basis",
                                "list_as_printed", ":LABEL"],
                    [lid, year, r["urquhart_id"], r["port_name"], r["country"], now.get(r["urquhart_id"], ""), r["printed_page"], r["direction"],
                     r["item_as_printed"], r["term_as_read"], r["target_id"], r["target_label"], r["target_level"],
                     r["mapping_basis"], r["list_as_printed"], "Listing"])
            W.write("rel_in", [":START_ID", ":END_ID", ":TYPE"], [lid, sid, "IN"])
            if r["target_id"] in concepts:
                W.write("rel_of", [":START_ID", ":END_ID", ":TYPE"], [lid, r["target_id"], "OF"])
            pid = port_of.get(r["urquhart_id"])
            if pid in gaz:
                W.write("rel_at", [":START_ID", ":END_ID", ":TYPE"], [lid, pid, "AT"])

    # ------------------------------------------------------------------ text claims
    look, coords = defaultdict(list), {}

    def add(key, qid, label, lat, lon, how):
        if not qid:
            return
        if lat not in ("", None):
            coords.setdefault(qid, (float(lat), float(lon)))
        look[nk(key)].append((qid, label, how))

    for r in read_tsv(ROOT / "layer2_llm" / "archive" / "archive_places.tsv"):
        add(r["place_as_printed"], r["wikidata_qid"] or r["place_id"], r["place_label"], r["lat"], r["lon"], "archive_places")
    for r in origins.values():
        if r["link"] == "place":
            add(r["origin_as_printed"], r["place_id"], r["place_label"], r["lat"], r["lon"], "cust4_origins")
    hb = rev / "2026-12-08" / "handbook_place_pilot" / "full_run"
    for line in open(hb / "qid_coords.tsv", encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) == 3 and p[1]:
            coords.setdefault(p[0], (float(p[1]), float(p[2])))
    for r in read_tsv(hb / "places_grounded_all.tsv"):
        if r["decision"] == "place" and r["qid"]:
            add(r["place_key"], r["qid"], r["wd_label"], "", None, "handbook_grounding")
    for r in read_tsv(ROOT / "ports" / "port_name_variants.tsv"):
        g = gaz.get(r["port_id"])
        if g and g["place_kind"] == "port" and g["lat"]:
            add(r["name_as_recorded"], g["wikidata_qid"] or g["port_id"], g["port_name"], g["lat"], g["lon"], "port_gazetteer")
    curated = defaultdict(list)
    for r in read_tsv(text / "curated_calico_text_place_links.tsv"):
        curated[nk(r["name_as_printed"])].append(r)

    # words that name a place only in their own passage ("here"): never a lookup key by themselves
    no_key = {nk(r["name_as_printed"]) for r in read_tsv(ROOT / "layer2_llm" / "text" / "curated_text_place_rejects.tsv")}

    def decided(name):
        for key in name:
            if nk(key) in no_key:
                continue
            cands = look.get(nk(key), [])
            pt = next((coords[c[0]] for c in cands if c[0] in coords), None)
            if cands and pt:
                q, lab, how = cands[0]
                return q, lab, pt, how
        return None

    gzf, plant_form = {}, set()
    for r in read_tsv(GROUND / "commodity_gazetteer.tsv"):
        if r["ambiguous_alone"].strip().lower() in ("true", "1", "yes"):
            continue
        gzf.setdefault(r["surface_norm"], set()).add(r["concept_id"])
        if r["form_type"] == "source_plant":
            plant_form.add((r["surface_norm"], r["concept_id"]))
    gz_sing = {}
    for k, v in gzf.items():
        gz_sing.setdefault(singular(k), set()).update(v)
    plant_sing = {(singular(f), c) for f, c in plant_form}

    def commodity_of(printed):
        """(concept, None, basis) or (None, substance, basis) or (None, None, "")."""
        keys = []
        for k in (ck(printed), ck(printed, fold=True)):
            if k and k not in keys:
                keys.append(k)
        for k in keys:
            if k in gzf and len(gzf[k]) == 1:
                c = next(iter(gzf[k]))
                return c, None, "gazetteer_source_plant" if (k, c) in plant_form else "gazetteer_form"
            s = singular(k)
            if s in gz_sing and len(gz_sing[s]) == 1:
                c = next(iter(gz_sing[s]))
                return c, None, "gazetteer_source_plant" if (s, c) in plant_sing else "gazetteer_form_singular"
        for k in keys:
            for cands, how in ((gzf.get(k), "gazetteer_forms_one_substance"),
                               (gz_sing.get(singular(k)), "gazetteer_forms_one_substance")):
                subs = {sub_of.get(c) for c in cands or ()}
                if cands and len(subs) == 1 and next(iter(subs)) in usable_sub:
                    return None, next(iter(subs)), how
            for n in (k, singular(k)):
                if n in sub_name:
                    return None, sub_name[n], "substance_name"
                if n.replace(" ", "") in sub_name_flat:
                    return None, sub_name_flat[n.replace(" ", "")], "substance_name"
        return None, None, ""

    # the year each volume was printed, with its basis (never guessed from the identifier: Cornell and DLI ids
    # contain digits that look like years)
    vols = {r["volume_id"]: (r["title"], int(r["year_printed"]) if r["year_printed"] else None, r["year_basis"])
            for r in read_tsv(ROOT / "layer2_llm" / "text" / "text_volumes.tsv")}

    def vol_year(v):
        return vols[v][1] if v in vols else None

    claim_files = sorted(f for pat in CLAIM_RUNS for f in glob.glob(str(text / pat / "claims.jsonl")))
    section_files = [text / "sections_full_v8.jsonl"] + sorted(Path(p) for p in glob.glob(str(text / "increments/*/sections.jsonl")))
    claims = []
    for f in claim_files:
        run = Path(f).parent.name
        for line in open(f, encoding="utf-8"):
            c = json.loads(line)
            k = c["claim"]
            if k.get("polarity") != "affirmed" or not c["gates"].get("quote_found"):
                continue
            c["_run"] = run
            claims.append(c)
    # context of each section: the places already decided in it, and its headings
    anchors = defaultdict(Counter)
    for c in claims:
        for p in c["claim"].get("places") or []:
            hit = decided((p.get("read_as"), p.get("as_printed")))
            if hit:
                anchors[c["section_id"]][hit[1]] += 1
    need = {c["section_id"] for c in claims}
    heads = {}
    for f in section_files:
        if not f.exists():
            continue
        for line in open(f, encoding="utf-8"):
            d = json.loads(line)
            if d["section_id"] in need and d["section_id"] not in heads:
                h = d.get("headings") or []
                ph = d.get("page_heads") or []
                heads[d["section_id"]] = " | ".join(map(str, (h if isinstance(h, list) else [h]) + (ph if isinstance(ph, list) else [ph])))

    def by_context(name, sec):
        ctx_heads = heads.get(sec, "").lower()
        ctx_anchors = {a.lower() for a, _ in anchors[sec].most_common(3)}
        for key in name:
            for r in curated.get(nk(key), []):
                cx = r["context"].strip().lower()
                # "the coast" decided for one page headed LABUAN says nothing of other books: a vague name (relation
                # within) with no context of its own holds only where its place, or that heading, is in the section
                if not cx and r["relation"] == "within":
                    m = re.search(r"headed ([^;,]+)", r["basis"])
                    own = {r["wd_label"].lower(), re.sub(r" (colony|protectorate|colony and protectorate)$", "", r["wd_label"].lower())}
                    own |= {re.sub(r"^the ", "", m.group(1).strip(" .").lower())} if m else set()
                    if own & ctx_anchors or any(re.search(r"\b" + re.escape(o) + r"\b", ctx_heads) for o in own):
                        return r["qid"], r["wd_label"], (float(r["lat"]), float(r["lon"])), "curated_text_place_links", r["relation"]
                    continue
                if not cx or cx in ctx_anchors or re.search(r"\b" + re.escape(cx) + r"\b", ctx_heads):
                    return r["qid"], r["wd_label"], (float(r["lat"]), float(r["lon"])), "curated_text_place_links", r["relation"]
        return None

    # a name that means something else at a place ("camphor" from Borneo): curated_claim_commodity_by_place.tsv
    by_place = defaultdict(dict)
    for r in read_tsv(GROUND / "curated_claim_commodity_by_place.tsv"):
        if concepts[r["concept_id"]]["skos_prefLabel"] != r["concept_label"]:
            raise SystemExit(f"curated_claim_commodity_by_place.tsv: label guard fails for {r['concept_id']}")
        by_place[r["form"]][r["place_id"]] = r

    def read_by_place(c):
        rows = by_place.get(ck(c["claim"].get("commodity_as_printed")))
        for p in (c["claim"].get("places") or []) if rows else []:
            name = (p.get("read_as"), p.get("as_printed"))
            hit = decided(name) or by_context(name, c["section_id"])
            r = rows.get(hit[0]) if hit else None
            if r and c["volume_id"] not in r["except_volumes"].split("|"):
                return r
        return None

    section_reading = {}
    for c in claims:
        r = read_by_place(c)
        if r and r["section_volumes"] and c["volume_id"].startswith(r["section_volumes"]):
            section_reading[c["section_id"], r["form"]] = r

    stats = Counter(stats0)
    unlinked = Counter()
    for i, c in enumerate(claims):
        k = c["claim"]
        cid = f"claim:{c['_run']}:{c['section_id']}:{c.get('i', i)}"
        vol = c["volume_id"]
        y = vol_year(vol)
        sid = source(f"src:vol:{vol}", (vols.get(vol) or (vol,))[0] or vol, y, "text_volume")
        if y is None:
            stats["claim_volume_undated"] += 1
        concept, substance, basis = commodity_of(k.get("commodity_as_printed"))
        r = read_by_place(c) or section_reading.get((c["section_id"], ck(k.get("commodity_as_printed"))))
        if r:
            concept, substance, basis = r["concept_id"], None, "curated_by_place"
        unplaced = []
        for p in k.get("places") or []:
            name = (p.get("read_as"), p.get("as_printed"))
            hit = decided(name)
            relation = "same"
            if hit:
                q, lab, pt, how = hit
            else:
                hit = by_context(name, c["section_id"])
                if hit:
                    q, lab, pt, how, relation = hit
            if not hit:
                unplaced.append(p.get("as_printed") or p.get("read_as") or "")
                stats["place_unplaced"] += 1
                continue
            stats["place_" + how] += 1
            place(q, lab, pt[0], pt[1], q if q.startswith("Q") else "")
            W.write("rel_names_place", [":START_ID", ":END_ID", ":TYPE", "role", "as_printed", "grounded_by", "relation"],
                    [cid, q, "NAMES_PLACE", p.get("role", ""), p.get("as_printed", ""), how, relation])
        W.write("claim", ["id:ID", "claim_type", "commodity_as_printed", "commodity_basis", "quote", "page",
                          "period", "time_sense", "volume_id", "year_printed:int", "run", "section_id",
                          "review_status", "places_unplaced", ":LABEL"],
                [cid, k["claim_type"], k.get("commodity_as_printed", ""), basis, k["quote"], k.get("page", ""),
                 k.get("period_as_printed", ""), k.get("time_sense", ""), vol, y, c["_run"], c["section_id"],
                 c.get("review_status", ""), " | ".join(unplaced), "Claim;IndexEntry"])   # read by a model: an index to pages, not evidence
        W.write("rel_in", [":START_ID", ":END_ID", ":TYPE"], [cid, sid, "IN"])
        if concept:
            stats["commodity_linked_" + basis] += 1
            W.write("rel_of", [":START_ID", ":END_ID", ":TYPE"], [cid, concept, "OF"])
        elif substance:
            stats["commodity_substance_" + basis] += 1
            W.write("rel_of_substance", [":START_ID", ":END_ID", ":TYPE"], [cid, substance, "OF_SUBSTANCE"])
        else:
            stats["commodity_unlinked"] += 1
            unlinked[ck(k.get("commodity_as_printed"))] += 1

    # ------------------------------------------------------------------ slice 2 (scripts/graph_slice2.py)
    import graph_slice2
    for k, v in graph_slice2.add(W, ROOT, concepts, gaz, place).items():
        stats["slice2_" + k] += v

    # ------------------------------------------------------------------ slice 3 (scripts/graph_events.py): The Economist's events and Qwen's leads
    import graph_events
    changes = {r["change_id"] for r in read_tsv(ROOT / "industry_ontology" / "curated" / "curated_v5_changes.tsv")}
    for k, v in graph_events.add(W, ROOT, set(concepts) | set(sub_members), changes, place).items():
        stats["slice3_" + k] += v

    # ------------------------------------------------------------------ places and sources last (collected above)
    # a port with no Wikidata item is its own place (some origins and printed names are linked to it): one node
    # with both labels
    for pid, r in gaz.items():
        W.write("port", ["id:ID", "name", "place_kind", "lat:float", "lon:float", "qid", ":LABEL"],
                [pid, r["port_name"], r["place_kind"], r["lat"] or None, r["lon"] or None, r["wikidata_qid"],
                 "Port;Place" if pid in places else "Port"])
    for pid, (lab, lat, lon, qid) in places.items():
        if pid in gaz:
            continue
        W.write("place", ["id:ID", "label", "lat:float", "lon:float", "qid", ":LABEL"], [pid, lab, lat, lon, qid, "Place"])
    for sid, (title, year, kind) in sources.items():
        W.write("source", ["id:ID", "title", "year:int", "kind", ":LABEL"], [sid, title, year, kind, "Source"])
    # what this graph was built from: compare with `git rev-parse HEAD` before setting a query against local tables
    man = json.load(open(ROOT / "MANIFEST.json", encoding="utf-8"))
    W.write("graphmeta", ["id:ID", "git_sha", "branch", "uncommitted_changes:boolean", "built_at", "vocabulary_version",
                          "cust4_years:int", "cust4_first:int", "cust4_last:int", ":LABEL"],
            ["graph:meta", git("rev-parse", "HEAD"), git("rev-parse", "--abbrev-ref", "HEAD"),
             str(bool(git("status", "--porcelain", "--untracked-files=no"))).lower(),
             datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), man["vocabulary_version"], len(years), min(years),
             max(years), "GraphMeta"])
    W.close()
    # printed commodity names no claim could link: candidates for curated_gazetteer_forms.tsv (not loaded)
    with open(out / "claim_commodities_unlinked.tsv", "w", encoding="utf-8") as fh:
        fh.write("# Printed commodity names of text claims that reach no concept or substance group.\n"
                 "# Review candidates for human_trade/layer1_human/grounding/curated_gazetteer_forms.tsv.\n"
                 "commodity_norm\tclaims\n")
        for k, n in unlinked.most_common():
            if k:
                fh.write(f"{k}\t{n}\n")

    print(f"claims {len(claims):,} from {len(claim_files)} files; sections with headings {len(heads):,}")
    for k, v in sorted(stats.items()):
        print(f"  {k:32s} {v:8,}")
    for k, v in sorted(W.counts.items()):
        print(f"  {k + '.csv':32s} {v:8,}")


if __name__ == "__main__":
    main()
