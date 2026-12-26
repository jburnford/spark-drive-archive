#!/usr/bin/env python3
"""Build the v5 industry ontology from its curated tables (PLAN_v5 step 4).

    python3 industry_ontology/build_v5.py

Reads industry_ontology/curated/curated_v5_*.tsv (the only source of truth), checks them, and writes to
industry_ontology/build/:
  v5_trades.tsv, v5_processes.tsv   the two schemes, with derived counts
  v5_coverage.tsv                   per process and slice: attested inputs and outputs, sources, reading-list rows
  v5_census_headings.tsv            census occupation headings related to each process
  v4_to_v5_crosswalk.tsv            every v4 process and industry id, and where it went
  v5_states.tsv                     per process, material and slice: attested, declining, said ended, or not known
  graph.json                        for the industry network page
  hubs.json                         materials with their links by slice
  v5_counts.json                    summary counts
The build stops if a check fails. Fix the curated table, never the outputs.
"""
import csv
import gzip
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from eligibility import why_not, PRACTICE, ROLE_BASIS, SLICE_TO
CUR = Path(os.environ.get("V5_CURATED", HERE / "curated"))   # override only to test the checks
OUT = HERE / "build"
GROUND = REPO / "human_trade/layer1_human/grounding"
CUST4 = REPO / "layer2_llm/cust4/cust4_observations.tsv.gz"

SLICES = {"s1797": "c. 1797", "s1840": "c. 1840–60", "s1890": "c. 1890", "s1907": "1907"}
FUNCTIONS = {"extraction", "cultivation_husbandry", "processing", "assembly", "utility_service"}
DEVELOPMENTS = {"established", "mechanized", "expanded", "newly_introduced", "undetermined"}
TRADE_STATUS = {"in_cop", "merged", "outside_cop"}
PROC_STATUS = {"historical", "overseas", "to_place"}
DIRECTIONS = {"input", "output"}
RELATIONS = {"transforms", "uses_as_auxiliary", "yields"}
XW_RELATIONS = {"same_goods", "narrower", "aggregate", "joint_heading", "related"}  # see migration/mapping_direction.py
CD6320_MAX_WORDS = 60   # quotes, never whole pages: the user lifted the 15-word cap on 2026-12-16


def rd(name):
    return list(csv.DictReader(open(CUR / name, encoding="utf-8"), delimiter="\t"))


def wr(name, fields, rows):
    with open(OUT / name, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def multi(v):
    return [x for x in v.split(";") if x]


def short(name):
    s = re.sub(r"\s*\([^)]*\)", "", name)
    s = re.sub(r",?\s+Trades?$", "", s).strip()
    s = re.sub(r"^Manufacture of ", "", s)
    if len(s) > 34:
        s = (s.split(",")[0] if "," in s else s.split(" and ")[0]) + " etc."
    return s


CHANGE_KINDS = {"introduced", "joined", "gained_on", "replaced", "declined", "ended", "supply_shift", "function_changed", "persisted"}
CHECKS = ("agrees", "conflict", "unclear", "not checked")


def check_changes(check, changes, meanings, P, M):
    """The change model's rules. Most changes were partial, so overlap is the default."""
    known = set(P) | set(M)
    check(len({c["change_id"] for c in changes}) == len(changes), "duplicate change ids")
    for c in changes:
        cid = c["change_id"]
        check(c["kind"] in CHANGE_KINDS, f"{cid}: kind {c['kind']!r}")
        check(not c["process_id"] or c["process_id"] in P, f"{cid}: process {c['process_id']!r}")
        for side in ("older", "newer"):
            check(not c[side + "_id"] or c[side + "_id"] in known, f"{cid}: {side}_id {c[side + '_id']!r}")
        check(c["older_label"] or c["newer_label"], f"{cid}: nothing changed")
        check(c["quote"].strip() and c["source_citation"].strip() and c["source_year"].isdigit(), f"{cid}: quote, citation or year missing")
        check(c["date_basis"] in ("stated", "printing"), f"{cid}: date_basis {c['date_basis']!r}")
        check(c["check_result"].startswith(CHECKS), f"{cid}: check_result {c['check_result']!r}")
        check(c["kind"] != "replaced" or (c["extent"] == "wholly" and "ended" in c["older_after"]),
              f"{cid}: 'replaced' needs a source saying the older thing ended; use joined or gained_on")
        check(not c["older_label"] or c["older_after"].strip(), f"{cid}: say what is known of the older thing afterwards")
    for m in meanings:
        for x in multi(m["stands_for"]):
            check(x in known, f"{m['meaning_id']}: stands for unknown {x}")


def main():
    changes = rd("curated_v5_changes.tsv")
    meanings = rd("curated_v5_meanings.tsv")
    trades = rd("curated_v5_trades.tsv")
    procs = rd("curated_v5_processes.tsv")
    places = rd("curated_v5_process_trades.tsv")
    heads = rd("curated_v5_census_headings.tsv")
    links = rd("curated_v5_links.tsv")
    reading = rd("curated_v5_reading_list.tsv")
    retired = rd("curated_v5_retired_ids.tsv")
    mats = rd("curated_v5_materials.tsv")
    xwalk = rd("curated_v5_material_commodity_crosswalk.tsv")
    sectors = rd("curated_v5_sectors.tsv")

    T = {t["trade_id"]: t for t in trades}
    P = {p["process_id"]: p for p in procs}
    M = {m["material_id"]: m for m in mats}
    S = {s["sector_id"] for s in sectors}
    gone = {r["old_id"] for r in retired}
    err = []

    def check(ok, msg):
        if not ok:
            err.append(msg)

    # ---------------------------------------------------------------- checks
    check(len(T) == len(trades), "duplicate trade ids")
    check(len(P) == len(procs), "duplicate process ids")
    check(len({l["link_id"] for l in links}) == len(links), "duplicate link ids")
    check(not ({l["link_id"] for l in links} & {r["reading_id"] for r in reading}), "id both a link and a reading row")
    withdrawn = rd("curated_v5_withdrawn_links.tsv")
    check(not ({l["link_id"] for l in links} & {w["link_id"] for w in withdrawn}), "a withdrawn link id is in use")
    check(all(w["reason"].strip() for w in withdrawn), "withdrawn link without a reason")
    # Definitions (pilot 2026-12-17): one row per concept, every id named in a note must exist.
    defs = rd("curated_v5_definitions.tsv")
    known = set(P) | set(M) | set(T)
    check(len({d["concept_id"] for d in defs}) == len(defs), "a concept has two definitions")
    for d in defs:
        check(d["concept_id"] in known, f"definition of unknown concept {d['concept_id']}")
        check(d["definition"].strip() and d["definition_basis"].strip(), f"{d['concept_id']}: definition or basis missing")
        for ref in re.findall(r"\b(?:proc|mat|trade):[a-z0-9_]+", d["scope_note"] + " " + d["exclusion_note"]):
            check(ref in known, f"{d['concept_id']}: note names unknown {ref}")
    reviews = rd("curated_v5_link_reviews.tsv")
    ids = {l["link_id"] for l in links}
    for r in reviews:
        check(r["link_id"] in ids, f"review of unknown link {r['link_id']}")
        check(r["grade"] in ("B", "C", "T", "U", "E"), f"{r['link_id']}: review grade {r['grade']!r}")
    for t in trades:
        check(t["census_status"] in TRADE_STATUS, f"{t['trade_id']}: census_status {t['census_status']!r}")
        check(t["sector_id"] in S, f"{t['trade_id']}: sector {t['sector_id']!r}")
        for m in re.split(r";\s*", t["merge_into"]):
            check(not m or m in T, f"{t['trade_id']}: merge_into {m!r}")
        check((t["census_status"] == "merged") == bool(t["merge_into"]), f"{t['trade_id']}: merged without target")
    for p in procs:
        pid = p["process_id"]
        check(pid not in gone, f"{pid}: retired id in use")
        check(all(v in FUNCTIONS for v in multi(p["production_function"])) and p["production_function"],
              f"{pid}: production_function {p['production_function']!r}")
        check(all(v in DEVELOPMENTS for v in multi(p["historical_development"])) and p["historical_development"],
              f"{pid}: historical_development {p['historical_development']!r}")
        check(p["function_basis"] and p["development_basis"], f"{pid}: classification without basis")
        for v in ("mechanized", "expanded"):   # never set without a dated quote
            check(v not in multi(p["historical_development"]) or re.search(r"\b1[89]\d\d\b", p["development_basis"]),
                  f"{pid}: {v} without a dated source")
        check(all(v in PROC_STATUS for v in multi(p["census_status"])), f"{pid}: census_status {p['census_status']!r}")
        if p["home_trade_id"]:
            check(p["home_trade_id"] in T, f"{pid}: home trade {p['home_trade_id']!r}")
        else:
            check("to_place" in p["census_status"], f"{pid}: no home trade and not to_place")
    placed = defaultdict(set)
    for pl in places:
        check(pl["trade_id"] in T, f"placement trade {pl['trade_id']!r}")
        check(pl["process_id"] in P, f"placement process {pl['process_id']!r}")
        check(pl["placement"] in ("in", "merged_establishment"), f"placement kind {pl['placement']!r}")
        placed[pl["process_id"]].add(pl["trade_id"])
    for p in procs:
        check(not p["home_trade_id"] or p["home_trade_id"] in placed[p["process_id"]],
              f"{p['process_id']}: home trade without a placement")
    for h in heads:
        check(h["process_id"] in P, f"heading on unknown process {h['process_id']!r}")
    for l in links:
        lid = l["link_id"]
        check(l["process_id"] or l["trade_id"], f"{lid}: neither process nor trade")
        if l["process_id"]:
            check(l["process_id"] in P, f"{lid}: process {l['process_id']!r}")
        if l["trade_id"]:
            check(l["trade_id"] in T, f"{lid}: trade {l['trade_id']!r}")
        if l["process_id"] and l["trade_id"]:
            check(l["trade_id"] in placed[l["process_id"]], f"{lid}: {l['process_id']} is not placed in {l['trade_id']}")
        check(l["direction"] in DIRECTIONS and l["relation"] in RELATIONS, f"{lid}: direction/relation")
        check(l["yield_kind"] in ("", "main", "by_product") and (l["relation"] == "yields" or not l["yield_kind"]),
              f"{lid}: yield_kind {l['yield_kind']!r}")
        check(l.get("role_basis", "") in ROLE_BASIS, f"{lid}: role_basis {l.get('role_basis')!r}")
        check(l.get("practice", "") in PRACTICE, f"{lid}: practice {l.get('practice')!r}")
        if l["year_scope"].startswith("text carried over"):
            check("Earlier printing:" in l["notes"], f"{lid}: carried-over text without a pointer to the earlier printing")
        check((l["direction"] == "output") == (l["relation"] == "yields"), f"{lid}: direction disagrees with relation")
        mids = [m for m in l["material_ids"].split("; ") if m]
        check(mids and all(m in M for m in mids), f"{lid}: materials {l['material_ids']!r}")
        check(l["quote"].strip(), f"{lid}: no quote")
        check(l["source_citation"].strip(), f"{lid}: no citation")
        check(l["slice"] in SLICES, f"{lid}: slice {l['slice']!r}")
        if "6320" in l["source_citation"]:
            check(len(l["quote"].split()) <= CD6320_MAX_WORDS, f"{lid}: Cd. 6320 quote over {CD6320_MAX_WORDS} words")
    for r in reading:
        for c in multi(r["process_candidates"]):
            check(c in P, f"reading {r['reading_id']}: process {c!r}")
        check(not r["trade_id"] or r["trade_id"] in T, f"reading {r['reading_id']}: trade {r['trade_id']!r}")
    for x in xwalk:
        check(x["material_id"] in M, f"crosswalk material {x['material_id']!r}")
        check(x["relation"] in XW_RELATIONS, f"crosswalk relation {x['relation']!r} ({x['material_id']} {x['concept_id']})")
    check_changes(check, changes, meanings, P, M)
    if err:
        print(f"{len(err)} check(s) failed:", file=sys.stderr)
        for e in err[:60]:
            print("  " + e, file=sys.stderr)
        sys.exit(1)

    # ---------------------------------------------------------------- commodity labels and CUST 4 years
    label = {}
    for f in ["commodities_concepts.jsonl", "ledger_attested_concepts.jsonl", "document_attested_concepts.jsonl",
              "journal_attested_concepts.jsonl"]:
        for line in open(GROUND / f, encoding="utf-8"):
            c = json.loads(line)
            label.setdefault(c["concept_id"], c.get("skos_prefLabel", ""))
    want = {x["concept_id"] for x in xwalk}
    years = defaultdict(set)
    with gzip.open(CUST4, "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["concept_id"] in want and r["year"].isdigit():
                years[r["concept_id"]].add(int(r["year"]))
    X = defaultdict(list)
    for x in xwalk:
        y = years.get(x["concept_id"])
        X[x["material_id"]].append({"c": x["concept_id"], "l": label.get(x["concept_id"], ""), "r": x["relation"],
                                    "y": f"{min(y)}-{max(y)}" if y else ""})

    # ---------------------------------------------------------------- coverage
    # only links that count for their slice (eligibility.py: no foreign practice, carried-over text, former or failed
    # practice, or passage describing an earlier time); the rest are tallied in <slice>_not_counted
    by_proc = defaultdict(lambda: defaultdict(list))
    not_counted = defaultdict(Counter)
    for l in links:
        key = l["process_id"] or ("trade-level " + l["trade_id"])
        if why_not(l):
            not_counted[key][l["slice"]] += 1
        else:
            by_proc[key][l["slice"]].append(l)
    reading_by = Counter()
    for r in reading:
        for c in multi(r["process_candidates"]) or ["trade-level " + r["trade_id"]]:
            reading_by[c] += 1
    cov = []
    for p in sorted(procs, key=lambda p: (T.get(p["home_trade_id"], {}).get("section", "~"), p["home_trade_id"],
                                           p["process_id"])):
        pid = p["process_id"]
        dev = multi(p["historical_development"])
        row = {"trade_id": p["home_trade_id"], "process_id": pid, "process_label": p["process_label"],
               "census_status": p["census_status"], "historical_development": p["historical_development"],
               "reading_list_rows": reading_by[pid]}
        gaps = []
        for s in SLICES:
            ls = by_proc[pid][s]
            ins = {m for l in ls if l["direction"] == "input" for m in l["material_ids"].split("; ")}
            outs = {m for l in ls if l["direction"] == "output" for m in l["material_ids"].split("; ")}
            expected = "yes"
            if s == "s1797":
                expected = "check"      # one source, and many processes had not begun: silence is not a gap
            if s == "s1840" and "newly_introduced" in dev:
                expected = "check"      # may not have existed yet: a finding, not a gap, once a source says so
            if s == "s1907" and "historical" in p["census_status"]:
                expected = "no"
            row[f"{s}_inputs"] = len(ins)
            row[f"{s}_outputs"] = len(outs)
            row[f"{s}_sources"] = len({l["source_citation"].split(",")[0] for l in ls})
            row[f"{s}_not_counted"] = not_counted[pid][s]
            row[f"{s}_expected"] = expected
            if expected == "yes" and (not ins or not outs):
                gaps.append(f"{s}:{'no inputs' if not ins else ''}{'; ' if not ins and not outs else ''}{'no outputs' if not outs else ''}")
        row["covered"] = "yes" if not gaps else "no"
        row["gaps"] = " | ".join(gaps)
        cov.append(row)
    for key in sorted(k for k in by_proc if k.startswith("trade-level")):
        tid = key.split(" ", 1)[1]
        row = {"trade_id": tid, "process_id": "", "process_label": "(trade-level links: the quote names no process)",
               "reading_list_rows": reading_by[key]}
        for s in SLICES:
            ls = by_proc[key][s]
            row[f"{s}_inputs"] = len({m for l in ls if l["direction"] == "input" for m in l["material_ids"].split("; ")})
            row[f"{s}_outputs"] = len({m for l in ls if l["direction"] == "output" for m in l["material_ids"].split("; ")})
            row[f"{s}_sources"] = len({l["source_citation"].split(",")[0] for l in ls})
        cov.append(row)

    # ---------------------------------------------------------------- tables
    OUT.mkdir(exist_ok=True)
    n_links_p = Counter(l["process_id"] for l in links if l["process_id"])
    n_links_t = Counter(l["trade_id"] for l in links if l["trade_id"])
    n_heads = Counter(h["process_id"] for h in heads)
    n_procs_t = Counter(pl["trade_id"] for pl in places)
    wr("v5_trades.tsv", list(trades[0].keys()) + ["n_processes", "n_links"],
       [dict(t, n_processes=n_procs_t[t["trade_id"]], n_links=n_links_t[t["trade_id"]]) for t in trades])
    wr("v5_processes.tsv", list(procs[0].keys()) + ["trades", "n_links", "n_census_headings"],
       [dict(p, trades=";".join(sorted(placed[p["process_id"]])), n_links=n_links_p[p["process_id"]],
             n_census_headings=n_heads[p["process_id"]]) for p in procs])
    cov_fields = ["trade_id", "process_id", "process_label", "census_status", "historical_development"]
    for s in SLICES:
        cov_fields += [f"{s}_expected", f"{s}_inputs", f"{s}_outputs", f"{s}_sources", f"{s}_not_counted"]
    cov_fields += ["reading_list_rows", "covered", "gaps"]
    wr("v5_coverage.tsv", cov_fields, cov)
    wr("v5_census_headings.tsv", list(heads[0].keys()), heads)

    # states: what is known of each input in each slice. No evidence is "not known", never "gone".
    att, dec = defaultdict(list), defaultdict(list)
    for l in links:
        if l["process_id"] and l["direction"] == "input" and not why_not(l):
            for m in l["material_ids"].split("; "):
                (dec if l["practice"] == "declining" else att)[l["process_id"], m, l["slice"]].append(l["link_id"])
    ended = {}
    for c in changes:
        if c["kind"] in ("ended", "replaced") and c["extent"] == "wholly" and c["older_id"] in M and not c["check_result"].startswith("conflict"):
            ended[c["process_id"], c["older_id"]] = c
    st = []
    for pid, m in sorted({(k[0], k[1]) for k in [*att, *dec]} | set(ended)):
        row = {"process_id": pid, "material_id": m, "changes": "; ".join(c["change_id"] for c in changes
               if c["process_id"] == pid and m in (c["older_id"], c["newer_id"]))}
        for s in SLICES:
            c = ended.get((pid, m))
            row[s] = ("attested: " + ", ".join(att[pid, m, s]) if att[pid, m, s] else "declining: " + ", ".join(dec[pid, m, s]) if dec[pid, m, s]
                      else ("said ended, unchecked: " if c["check_result"].startswith("not checked") else "said ended: ") + c["change_id"] if c and int(c["to_year"] or c["source_year"]) <= SLICE_TO[s] else "not known")
        st.append(row)
    wr("v5_states.tsv", ["process_id", "material_id", *SLICES, "changes"], st)

    # v4 -> v5 crosswalk
    xw = []
    v4p = defaultdict(set)
    for p in procs:
        for v in multi(p["v4_process_ids"]):
            v4p[v].add(p["process_id"])
    for v, new in sorted(v4p.items()):
        xw.append({"v4_id": v, "kind": "process", "v5_ids": ";".join(sorted(new)),
                   "how": "same id" if new == {v} else ("split" if len(new) > 1 else "renamed or folded")})
    for t in trades:
        for v in re.split(r"[;,]\s*", t["v4_industry_id"]):
            if v.strip():
                xw.append({"v4_id": v.strip(), "kind": "industry", "v5_ids": t["trade_id"], "how": "1907 trade"})
    wr("v4_to_v5_crosswalk.tsv", ["v4_id", "kind", "v5_ids", "how"], xw)

    # ---------------------------------------------------------------- graph.json (network page)
    sec_label = {s["sector_id"]: s for s in sectors}
    g_trades = []
    homes = {p["home_trade_id"] for p in procs}
    for t in trades:
        if t["census_status"] == "merged" and t["trade_id"] not in homes:   # keep a merged body that is home to a process
            continue
        ps = [pl["process_id"] for pl in places if pl["trade_id"] == t["trade_id"]]
        g_trades.append({"id": t["trade_id"], "label": short(t["trade_label"]), "census": t["trade_label"],
                         "page": t["report_page"], "sector": t["sector_id"], "status": t["census_status"],
                         "procs": [{"id": pid, "label": P[pid]["process_label"], "fn": P[pid]["production_function"],
                                    "dev": P[pid]["historical_development"], "st": P[pid]["census_status"],
                                    "home": P[pid]["home_trade_id"] == t["trade_id"]} for pid in dict.fromkeys(ps)]})
    unplaced = [p for p in procs if not p["home_trade_id"]]
    for p in unplaced:
        g_trades.append({"id": p["process_id"], "label": p["process_label"], "census": "", "page": "", "sector": "",
                         "status": p["census_status"], "unassigned": True,
                         "procs": [{"id": p["process_id"], "label": p["process_label"], "fn": p["production_function"],
                                    "dev": p["historical_development"], "st": p["census_status"], "home": True}]})
    REL = {("transforms", ""): "in", ("uses_as_auxiliary", ""): "aux", ("yields", "main"): "out",
           ("yields", "by_product"): "by", ("yields", ""): "out"}
    g_links = []
    for l in links:
        tid = l["trade_id"] or l["process_id"]
        for m in l["material_ids"].split("; "):
            g_links.append({"e": l["link_id"], "p": l["process_id"], "i": tid, "m": m,
                            "r": REL[(l["relation"], l["yield_kind"])], "s": "attested", "sl": l["slice"],
                            "k": l["evidence_kind"], "c": l["source_citation"], "y": l["source_year"], "q": l["quote"],
                            **({"ys": l["year_scope"]} if l["year_scope"].startswith("text carried over") else {}),
                            **({"nc": why_not(l)} if why_not(l) else {}),
                            **({"rb": "draft"} if l.get("role_basis") == "draft" else {}),
                            **({"pr": l["practice"]} if l.get("practice") else {})})
    # reading-list leads: drawn faint and dashed on the page, never counted as evidence
    for r in reading:
        cands = [c.strip() for c in r["process_candidates"].split(";") if c.strip()]
        tid = r["trade_id"] or (P[cands[0]]["home_trade_id"] if cands else "")
        if not tid:
            continue
        for m in r["material_ids"].split("; "):
            if m not in M:
                continue
            g_links.append({"e": r["reading_id"], "p": cands[0] if len(cands) == 1 else "", "i": tid, "m": m,
                            "r": REL[(r["relation"], "")], "s": "lead", "sl": "", "k": r["v4_status"],
                            "c": r["where_to_look"], "y": "", "q": r["lead"]})
    used = {gl["m"] for gl in g_links}
    g_mats = [{"id": m["material_id"], "label": m["material_label"], "family": m["family"], "kind": m["kind"],
               "x": X.get(m["material_id"], [])} for m in mats if m["material_id"] in used]
    g_secs = [{"id": s["sector_id"], "label": s["sector_label"], "section": s["section"]} for s in sectors]
    g_cov = [{k: r.get(k, "") for k in cov_fields} for r in cov]
    graph = {"version": "v5", "slices": [{"id": k, "label": v} for k, v in SLICES.items()], "sectors": g_secs,
             "industries": g_trades, "materials": g_mats, "links": g_links, "coverage": g_cov,
             "changes": changes, "meanings": meanings}
    json.dump(graph, open(OUT / "graph.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

    # ---------------------------------------------------------------- hubs.json (materials by slice)
    mlinks = defaultdict(lambda: defaultdict(list))
    for l in links:
        for m in l["material_ids"].split("; "):
            mlinks[m][l["slice"]].append(l["link_id"])
    hubs = [{"id": m["material_id"], "label": m["material_label"], "family": m["family"], "kind": m["kind"],
             "x": X.get(m["material_id"], []), "links": {s: mlinks[m["material_id"]][s] for s in SLICES},
             "n_processes": len({l["process_id"] for l in links if m["material_id"] in l["material_ids"].split("; ")
                                 and l["process_id"]})} for m in mats]
    json.dump({"version": "v5", "materials": hubs}, open(OUT / "hubs.json", "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))

    # ---------------------------------------------------------------- counts
    counts = {
        "trades": Counter(t["census_status"] for t in trades),
        "processes": len(procs),
        "process_function": Counter(v for p in procs for v in multi(p["production_function"])),
        "process_development": Counter(v for p in procs for v in multi(p["historical_development"])),
        "placements": len(places),
        "census_headings": len(heads),
        "links": len(links),
        "links_by_slice": Counter(l["slice"] for l in links),
        "links_trade_level": sum(1 for l in links if not l["process_id"]),
        "links_not_counted": Counter(why_not(l).split(",")[0] for l in links if why_not(l)),
        "links_role_not_stated": sum(1 for l in links if l.get("role_basis") == "draft"),
        "outputs_unranked": sum(1 for l in links if l["relation"] == "yields" and not l["yield_kind"]),
        "changes": Counter(c["kind"] for c in changes),
        "reading_list": len(reading),
        "processes_covered": sum(1 for r in cov if r.get("covered") == "yes"),
        "processes_with_any_link": sum(1 for p in procs if n_links_p[p["process_id"]]),
        "materials_used": len({gl["m"] for gl in g_links if gl["s"] == "attested"}),
        "materials_in_leads_only": len(used - {gl["m"] for gl in g_links if gl["s"] == "attested"}),
    }
    json.dump(counts, open(OUT / "v5_counts.json", "w"), indent=1, default=dict)
    print(json.dumps(counts, default=dict))


if __name__ == "__main__":
    main()
