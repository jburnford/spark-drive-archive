#!/usr/bin/env python3
"""Link the CUST 4 import ledger of one year (1899 by default) to the ports Urquhart (1910) says export the same goods.

The ledger says where the United Kingdom's imports came from, country by country and commodity by commodity. It
does not say from which port. Urquhart's *Dues and Charges on Shipping* (1910) lists for each port the goods it
exports. Put together, they give one piece of evidence on which ports supplied each flow: the ports of the
ledger's country of origin that Urquhart names as exporting that commodity, or goods of its kind.

Input : layer2_llm/cust4/cust4_observations.tsv.gz               ledger lines, mapped to the vocabulary
        layer2_llm/urquhart_1910/urquhart_trade_items.tsv         Urquhart's lists, mapped to the vocabulary
        ports/urquhart_1910_ports.jsonl, ports/port_gazetteer.tsv  Urquhart's ports, their country and position
        layer2_llm/urquhart_1910/curated_cust4_regions.tsv        ledger origin -> Urquhart's chapters
        layer2_llm/urquhart_1910/curated_cust4_port_fixes.tsv     ports the transcription files in the wrong chapter
Output: layer2_llm/urquhart_1910/
          cust4_<year>_supplying_ports.tsv   one row per ledger flow (origin, commodity) and Urquhart port that
                                             exports it, with how close the goods match
          cust4_<year>_flows.tsv             one row per ledger flow, with its value and the evidence found for it
          CUST4_<year>_PORTS_REPORT.md

How the goods match (`match_level`, strongest first). The ledger's commodity is a concept of the vocabulary;
Urquhart's term reaches a concept, a group or a sector:
  same_concept       Urquhart's term reaches the ledger's concept.
  same_commodity     Urquhart's term reaches a concept curated as the same goods (curated_concept_relations.tsv,
                     same_commodity_as: "Oil Coco-nut" and "Cocoa-nut Oil").
  includes_kind      Urquhart's term reaches goods the ledger's heading includes (a narrower kind, or a part of a
                     joint heading: Urquhart "tallow" for the ledger's "Tallow and Stearine").
  term_covers_group  Urquhart's term reaches the commodity group the ledger's concept is in ("grain").
  same_group         Urquhart's term reaches another concept of the same group (ledger "Wheat Meal and Flour",
                     Urquhart "wheat").
  term_covers_sector Urquhart's term reaches the sector the ledger's concept is in ("timber"). Weak evidence.
  residual_heading_in_group
                     The ledger line's own heading is a customs catch-all ("Goods Unenumerated Manufactured") and
                     Urquhart's term is in its group. Weak evidence: the catch-all does not say which goods. A line
                     filed under its class's catch-all by the CUST 4 layer ("Animals, living: Oxen" under
                     "Animals Unenumerated", `ledger_filing` = class_of_heading) is a kind of that class, and its
                     group-level matches keep their strength.

This is evidence of capacity, not a record of shipment: Urquhart is eleven years later than the 1899 ledger, its
lists are summaries without quantities, and a port that exports wheat need not have sent wheat to Britain.
"""
import csv
import gzip
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_urquhart_trade_layer import load_vocabulary, norm_key, read_tsv, write_tsv  # noqa: E402
import concept_series  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
UQ = ROOT / "layer2_llm" / "urquhart_1910"
CUST4 = ROOT / "layer2_llm" / "cust4" / "cust4_observations.tsv.gz"
YEAR = os.environ.get("OE_CUST4_LINK_YEAR", "1899")
# same_commodity: Urquhart's term is linked to a concept curated as the same goods as the ledger's heading;
# includes_kind: to goods the ledger heading includes (tallow under 'Tallow and Stearine'). Both read the curated
# relations through concept_series.py, the resolver every join shares.
LEVELS = ["same_concept", "same_commodity", "includes_kind", "term_covers_group", "same_group", "term_covers_sector",
          "residual_heading_in_group"]
# A customs catch-all ('Fruit Raw Unenumerated') holds the goods of its group the ledger does not enter by name, so
# a port that exports another named good of the group (oranges) is no evidence for it; a port whose list names the
# class itself (fruit) is. "Other sorts" is not a catch-all: "Sugar Unrefined Cane and Other Sorts" is a heading of
# its own (cane sugar and the other unrefined sorts), and the catch-alls that say "other sorts" also say "unenumerated".
RESIDUAL = re.compile(r"\bunenumerated\b|\bn\.?\s?e\.?\s?s\b|not otherwise", re.I)
STRONG = set(LEVELS[:5])


def coast_ok(rule, lat, lon):
    """'lon>-105', 'lat<50' and the like. A port with no position cannot pass a coast rule."""
    if not rule:
        return True
    m = re.fullmatch(r"(lat|lon)([<>])(-?\d+(?:\.\d+)?)", rule)
    if not m:
        raise SystemExit(f"curated_cust4_regions.tsv: bad coast_rule {rule!r}")
    v = lat if m.group(1) == "lat" else lon
    if v is None:
        return False
    return v > float(m.group(3)) if m.group(2) == ">" else v < float(m.group(3))


def main():
    targets, _, _ = load_vocabulary()
    ports = {json.loads(l)["urquhart_id"]: json.loads(l)
             for l in open(ROOT / "ports" / "urquhart_1910_ports.jsonl", encoding="utf-8") if l.strip()}
    gaz = {r["urquhart_1910_id"]: r for r in read_tsv(ROOT / "ports" / "port_gazetteer.tsv") if r["urquhart_1910_id"]}

    # ---- ledger flows of the year: (origin, concept) -> value ----
    flows = defaultdict(lambda: {"value": 0.0, "lines": 0, "wordings": Counter(), "unvalued": 0})
    with gzip.open(CUST4, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            # the abstract for all countries is row_kind abstract_total, so it is left out here
            if r["year"] != YEAR or r["row_kind"] != "entry" or not r["concept_id"] \
                    or "value_withheld" in r["qa_flags"] or "year_withheld" in r["qa_flags"]:  # cust4_values_withheld.tsv
                continue
            ok = norm_key(r["origin_as_printed"])
            # a line filed under its class's catch-all ('Animals, living: Oxen' -> 'Animals Unenumerated') stands
            # for a kind of that class; a line whose own heading is the catch-all says nothing more
            filing = "class_of_heading" if r["mapping_basis"] == "rule_class_prefix" else "own_heading"
            f = flows[(ok, r["concept_id"], filing)]
            v = r["real_value_pounds"] or r["value_pounds"]
            if v:
                f["value"] += float(v)
            else:
                f["unvalued"] += 1
            f["lines"] += 1
            f["wordings"][r["origin_as_printed"]] += 1
    if not flows:
        raise SystemExit(f"No mapped CUST 4 lines for {YEAR}")
    origin_keys = {k for k, _, _ in flows}
    concept_total = defaultdict(float)
    for (_, c, _), f in flows.items():
        concept_total[c] += f["value"]

    # ---- ledger origin -> Urquhart ports ----
    regions, problems = [], []
    countries = {p["country"] for p in ports.values()}
    sections = {(p["country"], p.get("section") or "") for p in ports.values()}
    for i, r in enumerate(read_tsv(UQ / "curated_cust4_regions.tsv"), 2):
        try:
            r["_rx"] = re.compile(r["origin_pattern"])
        except re.error as e:
            problems.append(f"line {i}: bad origin_pattern: {e}")
            continue
        if r["urquhart_country"] not in countries:
            problems.append(f"line {i}: no Urquhart chapter {r['urquhart_country']!r}")
        sec = r["urquhart_section"]
        if sec not in {"*", "-"} and (r["urquhart_country"], sec) not in sections:
            problems.append(f"line {i}: no section {sec!r} in {r['urquhart_country']!r}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        r["_line"], r["_used"] = i, 0
        regions.append(r)
    fixes = {}
    for i, r in enumerate(read_tsv(UQ / "curated_cust4_port_fixes.tsv"), 2):
        if r["urquhart_id"] not in ports:
            problems.append(f"port fixes line {i}: no port {r['urquhart_id']!r}")
        if not r["rationale"].strip():
            problems.append(f"port fixes line {i}: no rationale")
        fixes[r["urquhart_id"]] = r["origin_key"].strip()
    if problems:
        raise SystemExit("curated_cust4_regions.tsv / curated_cust4_port_fixes.tsv:\n  " + "\n  ".join(problems))

    def region_rows(ok):
        return [r for r in regions if r["_rx"].fullmatch(ok)]

    ports_of = defaultdict(set)   # origin key -> Urquhart ids
    for ok in origin_keys:
        for r in region_rows(ok):
            r["_used"] += 1
            for uid, p in ports.items():
                if uid in fixes or p["country"] != r["urquhart_country"]:
                    continue
                sec = p.get("section") or ""
                if r["urquhart_section"] == "-" and sec or r["urquhart_section"] not in {"*", "-", sec}:
                    continue
                if coast_ok(r["coast_rule"], p.get("lat"), p.get("lon")):
                    ports_of[ok].add(uid)
    for uid, ok in fixes.items():
        if ok and ok in origin_keys:
            ports_of[ok].add(uid)
    bad_fix = [f"{u} -> {ok!r}" for u, ok in fixes.items() if ok and ok not in origin_keys]
    if bad_fix and not os.environ.get("OE_LENIENT_FIXES"):
        raise SystemExit(f"curated_cust4_port_fixes.tsv: origin keys not in the {YEAR} ledger: " + "; ".join(bad_fix))
    stale = [r for r in regions if not r["_used"]]
    if stale and not os.environ.get("OE_LENIENT_FIXES"):
        raise SystemExit(f"curated_cust4_regions.tsv: rows that match no {YEAR} origin (stale?): "
                         + "; ".join(f"line {r['_line']} {r['origin_pattern']!r}" for r in stale[:20]))

    # ---- what each Urquhart port exports, as vocabulary targets ----
    exports = defaultdict(list)   # urquhart id -> [(target id, term as read, relation of term to target)]
    with open(UQ / "urquhart_trade_items.tsv", encoding="utf-8") as fh:
        for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"):
            if r["direction"] == "export" and r["target_id"]:
                exports[r["urquhart_id"]].append((r["target_id"], r["term_as_read"], r["mapping_relation"]))

    def concept_place(cid):
        v = targets.get(cid, {})
        return v.get("group", ""), v.get("sector", "")

    series = concept_series.load()

    def match(cid, tid, rel, filing):
        same = series.relation(cid, tid)
        if same:
            return same
        lv = group_match(cid, tid, rel)
        if (lv == "same_group" and filing == "own_heading"
                and RESIDUAL.search(targets.get(cid, {}).get("label", ""))):
            return "residual_heading_in_group"
        return lv

    def group_match(cid, tid, rel):
        g, s = concept_place(cid)
        t = targets.get(tid, {})
        if t.get("level") == "group" and tid == g:
            # a term linked to the group as narrower names one part of it ("paper" in the group that also holds
            # glass and pottery), so it is another good of the group, not the group itself
            return "same_group" if rel == "narrower" else "term_covers_group"
        if t.get("level") == "concept" and g and t.get("group") == g:
            return "same_group"
        if t.get("level") == "sector" and tid == s:
            return "term_covers_sector"
        return None

    # ---- link ----
    links, flow_rows = [], []
    for (ok, cid, filing), f in sorted(flows.items(), key=lambda x: (-x[1]["value"], x[0])):
        g, s = concept_place(cid)
        best = {}
        for uid in ports_of.get(ok, ()):
            for tid, term, rel in exports.get(uid, ()):
                lv = match(cid, tid, rel, filing)
                if lv and (uid not in best or LEVELS.index(lv) < LEVELS.index(best[uid][0])):
                    best[uid] = (lv, term, tid)
        for uid, (lv, term, tid) in sorted(best.items(), key=lambda x: (LEVELS.index(x[1][0]), ports[x[0]]["port_name"])):
            p, gz = ports[uid], gaz.get(uid, {})
            links.append({
                "year": YEAR, "origin_key": ok, "origin_as_printed": f["wordings"].most_common(1)[0][0],
                "concept_id": cid, "concept_label": targets.get(cid, {}).get("label", ""),
                "ledger_filing": filing, "flow_value_pounds": f"{f['value']:.0f}", "urquhart_id": uid, "port_name": p["port_name"],
                "urquhart_country": p["country"], "port_id": gz.get("port_id", ""),
                "wikidata_qid": gz.get("wikidata_qid", ""), "lat": p.get("lat") if p.get("lat") is not None else "",
                "lon": p.get("lon") if p.get("lon") is not None else "", "match_level": lv,
                "urquhart_term": term, "urquhart_target_id": tid,
                "urquhart_target_label": targets.get(tid, {}).get("label", ""),
            })
        n = Counter(lv for lv, _, _ in best.values())
        strongest = next((lv for lv in LEVELS if n[lv]), "")
        if not ports_of.get(ok):
            status = "no_urquhart_ports" if not region_rows(ok) else "region_without_ports"
        elif not any(exports.get(u) for u in ports_of[ok]):
            status = "ports_without_export_lists"
        else:
            status = "ports_found" if best else "no_port_exports_it"
        strong_ports = sorted((ports[u]["port_name"] for u, (lv, _, _) in best.items() if lv in STRONG))
        flow_rows.append({
            "year": YEAR, "origin_key": ok, "origin_as_printed": f["wordings"].most_common(1)[0][0],
            "concept_id": cid, "concept_label": targets.get(cid, {}).get("label", ""), "ledger_filing": filing,
            "group_id": g,
            "group_label": targets.get(g, {}).get("label", ""), "value_pounds": f"{f['value']:.0f}",
            "share_of_uk_imports_of_concept": f"{f['value'] / concept_total[cid]:.4f}" if concept_total[cid] else "",
            "ledger_lines": f["lines"], "urquhart_ports_in_origin": len(ports_of.get(ok, ())),
            "link_status": status, "strongest_match": strongest,
            **{f"ports_{lv}": n[lv] for lv in LEVELS},
            "strong_ports": " | ".join(strong_ports[:25]) + (" | ..." if len(strong_ports) > 25 else ""),
        })

    link_cols = ["year", "origin_key", "origin_as_printed", "concept_id", "concept_label", "ledger_filing",
                 "flow_value_pounds",
                 "urquhart_id", "port_name", "urquhart_country", "port_id", "wikidata_qid", "lat", "lon",
                 "match_level", "urquhart_term", "urquhart_target_id", "urquhart_target_label"]
    flow_cols = ["year", "origin_key", "origin_as_printed", "concept_id", "concept_label", "ledger_filing",
                 "group_id", "group_label",
                 "value_pounds", "share_of_uk_imports_of_concept", "ledger_lines", "urquhart_ports_in_origin",
                 "link_status", "strongest_match"] + [f"ports_{lv}" for lv in LEVELS] + ["strong_ports"]
    note = (f"CUST 4 import ledger, {YEAR} (Layer 2, llm_extracted), linked to the ports that Urquhart, Dues and "
            "Charges on Shipping (1910), lists as exporting the same goods. Evidence of capacity, not of shipment.")
    write_tsv(UQ / f"cust4_{YEAR}_supplying_ports.tsv", link_cols, links, note)
    write_tsv(UQ / f"cust4_{YEAR}_flows.tsv", flow_cols, flow_rows, note)

    # ---- report ----
    total = sum(float(r["value_pounds"]) for r in flow_rows)
    by_status = defaultdict(float)
    by_best = defaultdict(float)
    for r in flow_rows:
        by_status[r["link_status"]] += float(r["value_pounds"])
        by_best[r["strongest_match"] or "none"] += float(r["value_pounds"])
    pct = lambda x: f"{100 * x / total:.1f}%"
    rep = [f"# CUST 4 ({YEAR}) flows and the ports Urquhart (1910) says export the same goods", "",
           "Made by `scripts/link_cust4_urquhart_ports.py`. See README.md (section *Supplying ports*) for the method.", "",
           f"The {YEAR} ledger, lines mapped to a commodity, without the abstract for all countries: "
           f"{len(flow_rows):,} flows (origin and commodity), £{total:,.0f} declared value, from "
           f"{len(origin_keys)} origins.", "",
           "## Coverage by value", "", "| link_status | value | share |", "|---|---:|---:|"]
    for k in ["ports_found", "no_port_exports_it", "ports_without_export_lists", "region_without_ports", "no_urquhart_ports"]:
        rep.append(f"| {k} | £{by_status[k]:,.0f} | {pct(by_status[k])} |")
    rep += ["", "| strongest match | value | share |", "|---|---:|---:|"]
    for k in LEVELS + ["none"]:
        rep.append(f"| {k} | £{by_best[k]:,.0f} | {pct(by_best[k])} |")
    no_ports = defaultdict(float)
    for r in flow_rows:
        if r["link_status"] in {"no_urquhart_ports", "region_without_ports"}:
            no_ports[r["origin_as_printed"]] += float(r["value_pounds"])
    rep += ["", "Origins with no port in Urquhart: " + "; ".join(f"{o} (£{v:,.0f})" for o, v in
                                                                sorted(no_ports.items(), key=lambda x: -x[1]))]

    rep += ["", "## The largest flows", "",
            "The fifty largest flows by declared value, with the ports Urquhart names as exporting the same concept, "
            "or goods of its group (strong evidence). *Share* is the flow's share of all UK imports of the commodity.",
            "", "| origin | commodity | value | share | match | ports (strong evidence) |", "|---|---|---:|---:|---|---|"]
    for r in flow_rows[:50]:
        rep.append(f"| {r['origin_as_printed']} | {r['concept_label']} | £{float(r['value_pounds']):,.0f} | "
                   f"{100 * float(r['share_of_uk_imports_of_concept'] or 0):.0f}% | {r['strongest_match'] or r['link_status']} | "
                   f"{r['strong_ports'][:160]} |")

    by_c = defaultdict(lambda: [0.0, 0.0])
    for r in flow_rows:
        by_c[r["concept_label"]][0] += float(r["value_pounds"])
        if r["strongest_match"] in STRONG:
            by_c[r["concept_label"]][1] += float(r["value_pounds"])
    rep += ["", "## Commodities", "",
            "The thirty largest commodities, and the share of their value whose origin has at least one port that "
            "Urquhart names as exporting the concept or goods of its group.", "",
            "| commodity | UK imports | with strong evidence |", "|---|---:|---:|"]
    for c, (v, s) in sorted(by_c.items(), key=lambda x: -x[1][0])[:30]:
        rep.append(f"| {c} | £{v:,.0f} | {100 * s / v:.0f}% |")
    (UQ / f"CUST4_{YEAR}_PORTS_REPORT.md").write_text("\n".join(rep) + "\n", encoding="utf-8")

    print(f"{YEAR}: flows {len(flow_rows):,}  value £{total:,.0f}  links {len(links):,}")
    for k in LEVELS + ["none"]:
        print(f"  strongest {k:20s} {pct(by_best[k]):>6}")
    for k, v in sorted(by_status.items(), key=lambda x: -x[1]):
        print(f"  status {k:28s} {pct(v):>6}")


if __name__ == "__main__":
    main()
