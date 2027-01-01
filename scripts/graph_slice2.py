"""Slice 2 of the working graph: the v5 industry ontology, the London map, and three more evidence layers.

Called by build_graph.py after slice 1, with its writer and its commodity, port and place tables.

Nodes                                         Relationships
  Trade        {id: trade:…}  Cd. 6320 trade     (Process)-[:IN_TRADE {placement}]->(Trade)
  Process      {id: proc:…}                      (Process|Trade)-[:TAKES|YIELDS {link_id, counts, …, quote}]->(Material)  (from the Trade when the quote names no process)
  Material     {id: mat:…}                       (Material)-[:MAPS_TO {relation, basis}]->(Commodity)
  MapIndustry  {id: draft:…}  the map's list     (MapIndustry)-[:MAY_BE_TRADE {relation, basis, processes}]->(Trade)
  Change       {id: CH001}  a dated claim that   (Change)-[:IN_PROCESS]->(Process), (Change)-[:OLDER|NEWER {as_stated}]->(Material|Process)
               something changed                (Change)-[:FELT_AT|OLDER_SOURCE|NEWER_SOURCE {relation, as_stated}]->(Place)
  Works        {id: os1893_0565}  one OS label   (MapIndustry)-[:WITHIN {relation}]->(Industry)   the 18 of slice 1
  Firm         {id: firm:…}                      (Works)-[:CLASSED_AS {basis}]->(MapIndustry)
  TtjRoute     shipments between two ports       (Firm)-[:NAMED_AT {check, how, note}]->(Works)
  TtjCargo     shipments of a product at a port  (TtjRoute)-[:FROM_PORT|TO_PORT]->(Port)
  ArchivePages pages naming a good and a place   (TtjCargo)-[:AT]->(Port), (TtjCargo)-[:OF]->(Commodity)
  CeylonImport Blue Book fertiliser import       (ArchivePages)-[:OF]->(Commodity), -[:NAMES_PLACE]->(Place)
  TaMentions   Tropical Agriculturist, by year   (CeylonImport|TaMentions)-[:OF]->(Commodity)

What a path means, and does not:
  * A works reaches a material only through MAY_BE_TRADE and the trade's processes: what works of that kind could have
    used, never what this works bought. `relation` on MAY_BE_TRADE (same, part, one_of) and `basis` (proposed) say how
    far to trust the step, and CLASSED_AS.basis says how the works was classed (map label, hand reading, a directory's trade, the coder's type).
  * TAKES and YIELDS carry `counts` (industry_ontology/eligibility.py): false for foreign practice, text carried over
    from an earlier printing, and former or failed practice. Filter on it before treating a link as practice in its
    slice. `grade` is the reviewed grade where a review is logged.
  * A Change is one source's claim, with `check_result`. Most were partial: `joined` and `gained_on` leave the older thing in
    use, and `older_after` says what is known of it. TAKES with practice = declining counts, as reduced use.
  * MAPS_TO.relation keeps the crosswalk's own word. `joint_heading` and `aggregate` mean a value under the heading is
    not all this material's (Tallow and Stearine): never add such a Flow to the material in full.
  * TtjRoute has no product and TtjCargo has no destination. They are separate node types and share only a port and
    a year, which is not a shipment: "boards from Quebec to London" is in neither table.
  * ArchivePages are page counts in a finding aid; CeylonImport and TaMentions belong to Ceylon, 1881-1943, and to
    no other place or period.

"""
import csv
import gzip
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ECONOMIST_MIN = 10
# ... and in the year itself: rows resting on one weekly issue were 9% wrong when read (4 of 45), rows with two or more about
# 2% (9 of 400, two independent readings, 2026-12-30). The single-issue rows stay in the table as finding aids.
ECONOMIST_MIN_YEAR = 2


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader([l for l in fh if not l.startswith("#")], delimiter="\t"))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")


def add(W, root, concepts, gaz, place):
    """Write slice 2 with writer W. `concepts` and `gaz` are slice 1's commodity and port tables; `place` registers a
    place node and returns its id."""
    ont = root / "industry_ontology"
    cur = ont / "curated"
    ldn = root / "industry_sites" / "london"
    sys.path.insert(0, str(ont))
    import eligibility  # noqa: E402  the one rule for which links count
    stats = Counter()
    R3 = [":START_ID", ":END_ID", ":TYPE"]

    # ------------------------------------------------------------------ trades, processes, materials
    sectors = {r["sector_id"]: r["sector_label"] for r in read_tsv(cur / "curated_v5_sectors.tsv")}
    trades = {}
    for r in read_tsv(cur / "curated_v5_trades.tsv"):
        trades[r["trade_id"]] = r
        W.write("trade", ["id:ID", "label", "section", "sector", "report_page", "census_status", "merge_into", ":LABEL"],
                [r["trade_id"], r["trade_label"], r["section"], sectors.get(r["sector_id"], r["sector_id"]),
                 r["report_page"], r["census_status"], r["merge_into"], "Trade"])
    procs = {}
    for r in read_tsv(cur / "curated_v5_processes.tsv"):
        procs[r["process_id"]] = r
        W.write("process", ["id:ID", "label", "production_function", "function_basis", "historical_development",
                            "development_basis", "note", ":LABEL"],
                [r["process_id"], r["process_label"], r["production_function"], r["function_basis"],
                 r["historical_development"], r["development_basis"], r["note"], "Process"])
    placed = set()
    for r in read_tsv(cur / "curated_v5_process_trades.tsv"):
        if r["process_id"] in procs and r["trade_id"] in trades:
            placed.add((r["process_id"], r["trade_id"]))
            W.write("rel_in_trade", R3 + ["placement", "printed_products", "printed_page"],
                    [r["process_id"], r["trade_id"], "IN_TRADE", r["placement"], r["printed_products"], r["printed_page"]])
    for pid, r in procs.items():   # a home trade with no placement row
        if r["home_trade_id"] in trades and (pid, r["home_trade_id"]) not in placed:
            W.write("rel_in_trade", R3 + ["placement", "printed_products", "printed_page"],
                    [pid, r["home_trade_id"], "IN_TRADE", "home", "", ""])
            placed.add((pid, r["home_trade_id"]))
    mats = {}
    for r in read_tsv(cur / "curated_v5_materials.tsv"):
        mats[r["material_id"]] = r
        W.write("material", ["id:ID", "label", "kind", "family", "note", ":LABEL"],
                [r["material_id"], r["material_label"], r["kind"], r["family"], r["note"], "Material"])
    mapped = set()
    for r in read_tsv(cur / "curated_v5_material_commodity_crosswalk.tsv"):
        if r["material_id"] in mats and r["concept_id"] in concepts:
            mapped.add(r["material_id"])
            W.write("rel_maps_to", R3 + ["relation", "basis"],
                    [r["material_id"], r["concept_id"], "MAPS_TO", r["relation"], r["basis"]])
            stats["maps_to_" + r["relation"]] += 1

    # ------------------------------------------------------------------ sourced links
    grade = {}
    for r in read_tsv(cur / "curated_v5_link_reviews.tsv"):   # the latest logged grade of each link
        if r["grade"]:
            grade[r["link_id"]] = r["grade"]
    inputs, outputs = set(), set()
    for l in read_tsv(cur / "curated_v5_links.tsv"):
        src = l["process_id"]
        if src not in procs:   # the quote names no process: the link hangs on the trade itself
            stats["link_at_trade_level_only"] += 1
            src = l["trade_id"]
            if src not in trades:
                continue
        why = eligibility.why_not(l) or ""
        out = l["direction"] == "output"
        for mid in [m.strip() for m in l["material_ids"].split(";") if m.strip()]:
            if mid not in mats:
                stats["link_material_unknown"] += 1
                continue
            (outputs if out else inputs).add(mid)
            W.write("rel_yields" if out else "rel_takes",
                    R3 + ["link_id", "relation", "yield_kind", "role_basis", "slice", "source_year", "counts:boolean",
                          "why_not", "grade", "evidence_kind", "place_scope", "year_scope", "practice",
                          "material_as_printed", "citation", "quote"],
                    [src, mid, "YIELDS" if out else "TAKES", l["link_id"], l["relation"], l["yield_kind"],
                     l["role_basis"], l["slice"], l["source_year"] or None, str(not why).lower(), why,
                     grade.get(l["link_id"], ""), l["evidence_kind"], l["place_scope"], l["year_scope"], l["practice"],
                     l["material_label"], l["source_citation"], l["quote"]])
            stats["link_" + ("yields" if out else "takes") + ("" if not why else "_not_counted")] += 1
    # ------------------------------------------------------------------ change statements
    cf = ["case", "kind", "extent", "when_stated", "from_year", "to_year", "date_basis", "place", "reason", "older_after",
          "source_year", "first_printed", "source_citation", "quote", "check_result", "check_note"]
    for r in read_tsv(cur / "curated_v5_changes.tsv"):
        W.write("change", ["id:ID"] + cf + [":LABEL"], [r["change_id"]] + [r[k] for k in cf] + ["Change"])
        stats["changes"] += 1
        if r["process_id"] in procs:
            W.write("rel_change_process", R3, [r["change_id"], r["process_id"], "IN_PROCESS"])
        for side in ("older", "newer"):
            if r[side + "_id"] in mats or r[side + "_id"] in procs:
                W.write("rel_change_" + side, R3 + ["as_stated"],
                        [r["change_id"], r[side + "_id"], side.upper(), r[side + "_label"]])
    # where a change was felt, and where the goods came from before and after it
    for r in read_tsv(cur / "curated_v5_change_places.tsv"):
        place(r["place_id"], r["place_label"], r["lat"], r["lon"], r["place_id"])
        W.write("rel_change_place", R3 + ["relation", "as_stated"],
                [r["change_id"], r["place_id"], r["role"].upper(), r["relation"], r["as_stated"]])
        stats["change_" + r["role"]] += 1
    # why an input has no customs heading: made by another process here, or not yet decided
    for mid in sorted(inputs - mapped):
        stats["input_unmapped_" + ("made_by_a_process" if mid in outputs else "no_route")] += 1

    # ------------------------------------------------------------------ the London map
    sys.path.insert(0, str(root / "scripts" / "london_os_works"))
    drafts = read_tsv(ldn / "draft_industry_list.tsv")
    rules = [(r["industry_id"], re.compile(r["pattern"]), re.compile(r["exclude"]) if r["exclude"] else None)
             for r in drafts]

    def match(text):   # the map's own matcher (scripts/test_draft_industry_list.py)
        text = re.sub(r"\bmanufactor(y|ies)\b", "works", text)
        return [i for i, pat, exc in rules if pat.search(text) and not (exc and exc.search(text))]

    try:
        from os_label_text import os_text
    except Exception:   # pandas or another of the map scripts' needs is missing: the plain label still classes most
        def os_text(name, products):
            return f"{name} {products}".lower()
    for r in drafts:
        W.write("mapindustry", ["id:ID", "label", "sector", "scope_note", ":LABEL"],
                [r["industry_id"], r["label"], r["sector"], r["scope_note"], "MapIndustry"])
        if r["oe18"] != "none":
            for i in [x.strip() for x in r["oe18"].split(";")]:
                W.write("rel_within", R3 + ["relation"], [r["industry_id"], i, "WITHIN", r["oe18_relation"]])
    draft_ids = {r["industry_id"] for r in drafts}
    for r in read_tsv(ldn / "curated_draft_industry_v5_trades.tsv"):
        if r["draft_industry_id"] in draft_ids and r["trade_id"] in trades:
            named = [x.strip() for x in (r.get("processes") or "").split(";") if x.strip()]
            stray = [x for x in named if (x, r["trade_id"]) not in placed]
            if stray:
                raise SystemExit(f"curated_draft_industry_v5_trades.tsv: {r['draft_industry_id']} names "
                                 f"{', '.join(stray)}, not a process of {r['trade_id']}")
            W.write("rel_may_be_trade", R3 + ["relation", "basis", "note", "processes"],
                    [r["draft_industry_id"], r["trade_id"], "MAY_BE_TRADE", r["relation"], r["basis"], r["note"],
                     ";".join(named)])
    hand = {r["record_id"]: r for r in read_tsv(ldn / "curated_os_works_readings.tsv")}
    directory = {r["record_id"]: r for r in read_tsv(ldn / "curated_os_works_directory_classes.tsv")}
    recs = read_tsv(ldn / "london_industry_records.tsv")
    stray = set(directory) - {r["record_id"] for r in recs} | {r["industry"] for r in directory.values()} - draft_ids
    if stray:
        raise SystemExit(f"curated_os_works_directory_classes.tsv: unknown {', '.join(sorted(stray))}")
    by_type = defaultdict(Counter)
    found = {}
    for r in recs:
        found[r["record_id"]] = match(os_text(r["map_name"], r["products_field"]))
        for i in found[r["record_id"]]:
            by_type[r["map_type"]][i] += 1
    default = {t: c.most_common(1)[0][0] for t, c in by_type.items()
               if c.most_common(1)[0][1] >= 0.6 * sum(c.values())}
    for r in recs:
        rid = r["record_id"]
        W.write("works", ["id:ID", "name", "edition:int", "edition_label", "map_type", "products", "site_id",
                          "lon:float", "lat:float", "area_m2:float", ":LABEL"],
                [rid, r["map_name"], r["edition"], r["edition_label"], r["map_type"], r["products_field"], r["site_id"],
                 r["lon"] or None, r["lat"] or None, r["area_m2"] or None, "Works"])
        if found[rid]:
            cls, basis = found[rid], "map_label"
        elif rid in hand and hand[rid]["industry"] in draft_ids:
            cls, basis = [hand[rid]["industry"]], "hand_reading"
        elif rid in directory:   # the label names only the firm or the premises; a directory gives the trade
            cls, basis = [directory[rid]["industry"]], "directory"
        elif default.get(r["map_type"]):
            cls, basis = [default[r["map_type"]]], "coder_type"
        else:
            cls, basis = [], ""
        stats["works_classed_" + (basis or "not")] += 1
        for i in cls:
            W.write("rel_classed_as", R3 + ["basis"], [rid, i, "CLASSED_AS", basis])
    rec_ids = {r["record_id"] for r in recs}
    firms = {}
    for r in read_tsv(ldn / "curated_os_works_firms.tsv"):
        if r["record_id"] not in rec_ids or not r["firm"]:
            continue
        fid = "firm:" + slug(r["firm"])
        firms.setdefault(fid, r)
        W.write("rel_named_at", R3 + ["check", "how", "note"], [fid, r["record_id"], "NAMED_AT", r["check"], r["how"], r["note"]])
    for fid, r in firms.items():
        W.write("firm", ["id:ID", "name", "graces_page", "qid", "qid_is", ":LABEL"],
                [fid, r["firm"], r["graces_page"], r["qid"], r["qid_is"], "Firm"])

    # ------------------------------------------------------------------ Timber Trades Journal
    for r in read_tsv(root / "layer2_llm" / "ttj" / "ttj_routes.tsv"):
        a, b = r["origin_port_id"], r["arrival_port_id"]
        if a in gaz and b in gaz:
            nid = f"ttjroute:{r['year']}:{a}:{b}"
            W.write("ttjroute", ["id:ID", "year:int", "origin_port", "arrival_port", "shipments:int", ":LABEL"],
                    [nid, r["year"], r["origin_port"], r["arrival_port"], r["shipments"], "TtjRoute"])
            W.write("rel_from_port", R3, [nid, a, "FROM_PORT"])
            W.write("rel_to_port", R3, [nid, b, "TO_PORT"])
    seen = set()
    for r in read_tsv(root / "layer2_llm" / "ttj" / "ttj_port_commodity.tsv"):
        nid = f"ttjcargo:{r['year']}:{r['port_id']}:{r['direction']}:{slug(r['product_form'])}:{r['concept_id']}"
        if r["port_id"] not in gaz or nid in seen:
            continue
        seen.add(nid)
        W.write("ttjcargo", ["id:ID", "year:int", "port", "direction", "product_form", "mapping_relation",
                             "shipments:int", ":LABEL"],
                [nid, r["year"], r["port"], r["direction"], r["product_form"], r["mapping_relation"], r["shipments"],
                 "TtjCargo"])
        W.write("rel_at", R3, [nid, r["port_id"], "AT"])
        if r["concept_id"] in concepts:
            W.write("rel_of", R3, [nid, r["concept_id"], "OF"])

    # ------------------------------------------------------------------ archive page counts
    arch_place = {}
    for r in read_tsv(root / "layer2_llm" / "archive" / "archive_places.tsv"):
        if r["place_id"]:
            arch_place[r["place_id"]] = r
    n = 0
    for r in read_tsv(root / "layer2_llm" / "archive" / "archive_commodity_places.tsv"):
        if r["concept_id"] not in concepts or not r["place_id"]:
            continue
        n += 1
        nid = f"archive:{n}"
        W.write("archivepages", ["id:ID", "collection_id", "year:int", "place_role", "pages:int", ":LABEL"],
                [nid, r["collection_id"], r["year"] or None, r["place_role"], r["pages"], "ArchivePages"])
        W.write("rel_of", R3, [nid, r["concept_id"], "OF"])
        p = arch_place.get(r["place_id"], {})
        pid = r["place_id"] if r["place_id"] in gaz else place(r["wikidata_qid"] or r["place_id"], r["place_label"],
                                                               p.get("lat", ""), p.get("lon", ""), r["wikidata_qid"])
        W.write("rel_names_place", R3 + ["role", "as_printed", "grounded_by", "relation"],
                [nid, pid, "NAMES_PLACE", r["place_role"], r["place_label"], "archive_layer", ""])

    # ------------------------------------------------------------------ Ceylon: Tropical Agriculturist and Blue Books
    ta = root / "layer2_llm" / "ta"
    for i, r in enumerate(read_tsv(ta / "ta_fertiliser_years.tsv")):
        if r["concept"] in concepts:
            nid = f"ta:{r['year']}:{r['concept']}:{r['class']}"
            W.write("tamentions", ["id:ID", "year:int", "class", "source_basis", "articles:int",
                                   "articles_that_year:int", ":LABEL"],
                    [nid, r["year"], r["class"], r["source_basis"], r["articles"], r["articles_that_year"], "TaMentions"])
            W.write("rel_of", R3, [nid, r["concept"], "OF"])
    for i, r in enumerate(read_tsv(ta / "bluebook_fertiliser_imports.tsv")):
        if r["concept"] in concepts:
            nid = f"ceylonimport:{i}"
            W.write("ceylonimport", ["id:ID", "year:int", "direction", "bluebook_label", "country_as_printed",
                                     "quantity:float", "unit", "value_rs:float", "table", "table_confidence", ":LABEL"],
                    [nid, r["year"], r["direction"], r["bluebook_label"], r["country_as_printed"], r["quantity"] or None,
                     r["unit"], r["value_rs"] or None, r["table"], r["table_confidence"], "CeylonImport"])
            W.write("rel_of", R3, [nid, r["concept"], "OF"])

    # ------------------------------------------------------------------ The Economist's weekly market reports
    # one node per commodity, place, role and year; pairs printed in fewer than ECONOMIST_MIN issues in all are left out
    # (most are a place in the news, or a good the parser took from a neighbouring line)
    eco = root / "layer2_llm" / "economist"
    point = {r["qid"]: r for r in read_tsv(eco / "economist_place_coordinates.tsv")}
    read = {(r["concept_id"], r["year"]): r for r in read_tsv(eco / "economist_market_years.tsv")}
    W.write("source", ["id:ID", "title", "year:int", "kind", ":LABEL"],
            ["src:economist", "The Economist, London, weekly market reports (ocr_13)", None, "weekly newspaper", "Source"])
    with gzip.open(eco / "economist_market_reports.tsv.gz", "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            if int(r["pair_issues"]) < ECONOMIST_MIN or int(r["issues"]) < ECONOMIST_MIN_YEAR or r["concept_id"] not in concepts:
                stats["economist_rows_left_out"] += 1
                continue
            nid = f"economist:{r['concept_id']}:{r['qid']}:{r['port_id']}:{r['role']}:{r['year']}"
            y = read[r["concept_id"], r["year"]]
            W.write("marketreport", ["id:ID", "year:int", "role", "issues:int", "issues_produce:int", "issues_on_commodity:int", "issues_read:int",
                                     "names_as_printed", "example", "example_date", "example_scan_page:int", ":LABEL"],
                    [nid, r["year"], r["role"], r["issues"], r["issues_produce"], y["issues"], y["issues_read"], r["names_as_printed"],
                     r["example"], r["example_date"], r["example_scan_page"], "MarketReport"])
            W.write("rel_of", R3, [nid, r["concept_id"], "OF"])
            W.write("rel_in", R3, [nid, "src:economist", "IN"])
            p = point.get(r["qid"], {})
            pid = place(r["qid"], r["wd_label"], p.get("lat", ""), p.get("lon", ""), r["qid"])
            W.write("rel_names_place", R3 + ["role", "as_printed", "grounded_by", "relation"],
                    [nid, pid, "NAMES_PLACE", r["role"], r["names_as_printed"], "curated_economist_places", r["relation"]])
            if r["port_id"] in gaz:
                W.write("rel_at", R3, [nid, r["port_id"], "AT"])
            stats["economist_rows"] += 1
    return stats
