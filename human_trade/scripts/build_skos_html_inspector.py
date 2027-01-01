#!/usr/bin/env python3
"""
Build a standalone, self-contained interactive HTML SKOS Vocabulary Inspector
for Layer-1 (`human_transcribed`) archival commodities (v4 — 4-tier ontology +
6 19th-century commercial dictionaries) + Places summary.

Zero external JS/CSS dependencies — opens offline in any browser or from Google Drive.
"""

import csv
import re
import gzip
import json
from collections import Counter, defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path

from public_rdf import SITE, VOCAB_VERSION, public_id

import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import cust4_units  # noqa: E402  one quantity reader shared with the Layer 2 build

BASE = Path(__file__).resolve().parents[2] / "human_trade"
REPO_ROOT = Path(__file__).resolve().parents[2]
REPO_URL = "https://github.com/jburnford/spark-drive-archive"
# Dark mode as on jimclifford.ca (same origin): the stored choice "tube-mode", applied before the page paints,
# and a button or the "d" key to switch it. docs/site.js does the same for the record pages.
MODE_HEAD_JS = ("(function(){var s=null;try{s=localStorage.getItem('tube-mode')}catch(e){}"
                "if(s==='dark'||(!s&&matchMedia('(prefers-color-scheme: dark)').matches))"
                "document.documentElement.classList.add('dark')})();")
MODE_JS = ("(function(){var r=document.documentElement,b=document.getElementById('mode');"
           "function sync(){var d=r.classList.contains('dark');b.textContent=d?'Light mode':'Dark mode';b.setAttribute('aria-pressed',d?'true':'false')}"
           "function set(d){r.classList.toggle('dark',d);try{localStorage.setItem('tube-mode',d?'dark':'light')}catch(e){}sync()}"
           "sync();b.onclick=function(){set(!r.classList.contains('dark'))};"
           "addEventListener('keydown',function(e){if(e.key==='d'&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))set(!r.classList.contains('dark'))})})();")
RAW_URL = REPO_URL + "/raw/main/human_trade/layer1_human/grounding"
GROUND = BASE / "layer1_human" / "grounding"
CUST4 = BASE.parent / "layer2_llm" / "cust4"
CUST4_URL = REPO_URL + "/raw/main/layer2_llm/cust4"
UQ_DIR = BASE.parent / "layer2_llm" / "urquhart_1910"
UQ_URL = REPO_URL + "/raw/main/layer2_llm/urquhart_1910"
OUT_HTML = GROUND / "open_empire_layer1_skos_v4.html"
DOCS_HTML = REPO_ROOT / "docs" / "index.html"


def main():
    concepts = [json.loads(l) for l in open(GROUND / "commodities_concepts.jsonl", encoding="utf-8") if l.strip()]
    doc_path = GROUND / "document_attested_concepts.jsonl"
    doc_concepts = [json.loads(l) for l in open(doc_path, encoding="utf-8") if l.strip()] if doc_path.exists() else []
    led_path = GROUND / "ledger_attested_concepts.jsonl"
    led_concepts = [json.loads(l) for l in open(led_path, encoding="utf-8") if l.strip()] if led_path.exists() else []
    jnl_path = GROUND / "journal_attested_concepts.jsonl"
    jnl_concepts = [json.loads(l) for l in open(jnl_path, encoding="utf-8") if l.strip()] if jnl_path.exists() else []
    gaz_path = GROUND / "commodity_gazetteer.tsv"
    gaz_cnt = (sum(1 for _ in open(gaz_path, encoding="utf-8")) - 1) if gaz_path.exists() else 0
    end_use_path = GROUND / "end_use_network_links.jsonl"
    if not end_use_path.exists():
        end_use_path = GROUND / "end_use_pilot_links.jsonl"
    end_use_links = [json.loads(l) for l in open(end_use_path, encoding="utf-8") if l.strip()] if end_use_path.exists() else []
    ind_meta_path = GROUND / "end_use_industries.json"
    ind_meta = json.loads(ind_meta_path.read_text(encoding="utf-8")) if ind_meta_path.exists() else {}
    places = [json.loads(l) for l in open(GROUND / "places_grounding.jsonl", encoding="utf-8") if l.strip()]
    polity_cnt = sum(1 for _ in open(GROUND / "place_year_polities.tsv", encoding="utf-8")) - 1

    compact = []
    sec_stats = defaultdict(lambda: {"rows": 0, "cnt": 0, "doc_cnt": 0, "label": ""})
    grp_stats = defaultdict(lambda: {"rows": 0, "cnt": 0, "doc_cnt": 0, "label": "", "sector": ""})
    land_stats = Counter()
    rel_stats = Counter()
    rel_rows = Counter()
    state_stats = Counter()

    ag_cnt = stw_cnt = aat_cnt = tax_cnt = mat_cnt = 0
    def_cnt = alt_cnt = relc_cnt = comb_cnt = 0
    sub_ids = set()

    for c in concepts:
        f = c["facets"]
        ont = c["ontology"]
        a = c.get("wikidata_anchor") or {}
        ext = c.get("external_lod_anchors") or {}
        prov = c.get("provenance") or {}
        br = c.get("skos_1866_bridge") or {}
        rows = c["total_rows"]

        sec_id, sec_lbl = ont["sector_id"], ont["sector_label"]
        grp_id, grp_lbl = ont["group_id"], ont["group_label"]
        sec_stats[sec_id]["rows"] += rows
        sec_stats[sec_id]["cnt"] += 1
        sec_stats[sec_id]["label"] = sec_lbl
        grp_stats[grp_id]["rows"] += rows
        grp_stats[grp_id]["cnt"] += 1
        grp_stats[grp_id]["label"] = grp_lbl
        grp_stats[grp_id]["sector"] = sec_id

        land_stats[f["land_basis"]] += rows
        state_stats[f["processing_state"]] += 1

        rel = a.get("mapping_relation") or ("residual" if c["status"] == "customs_residual_category" else "ungrounded")
        rel_stats[rel] += 1
        rel_rows[rel] += rows

        if ext.get("agrovoc_ids"): ag_cnt += 1
        if ext.get("stw_ids"): stw_cnt += 1
        if ext.get("getty_aat_ids"): aat_cnt += 1
        if c.get("source_taxa"): tax_cnt += 1
        if c.get("made_of_material"): mat_cnt += 1
        if c.get("skos_definition"): def_cnt += 1
        if c.get("skos_altLabels"): alt_cnt += 1
        if c.get("related_concepts"): relc_cnt += 1
        if c.get("combines_concepts"): comb_cnt += 1
        br_id = ont.get("broader_id", grp_id)
        if br_id != grp_id:
            sub_ids.add(br_id)

        comps = []
        if a.get("component_substances"):
            comps = [[x["qid"], x["wd_label"]] for x in a["component_substances"]]
        elif a.get("qid"):
            comps = [[a["qid"], a.get("wd_label", "")]]

        compact.append({
            "id": c["concept_id"],
            "basis": "customs",
            "sub": "",
            "subl": "",
            "roles": [],
            "l": c["skos_prefLabel"],
            "alts": c.get("skos_altLabels") or [],
            "def": c.get("skos_definition") or "",
            "sn": c.get("skos_scopeNote") or "",
            "dsrc": [[d["citation"], d["uri"]] for d in (c.get("dictionary_sources") or [])],
            "r": rows,
            "sec": sec_id,
            "secl": sec_lbl,
            "grp": grp_id,
            "grpl": grp_lbl,
            "br": ont.get("broader_id", grp_id),
            "h": f["substance_head"],
            "s": f["processing_state"],
            "d": f["ghost_acres_domain"],
            "lb": f["land_basis"],
            "th": f["theodoridis_category"],
            "si": f["sitc_code"],
            "agg": bool(f["is_aggregate"]),
            "rel": rel,
            "wd": comps,
            "wdesc": a.get("wd_description", ""),
            "rule": a.get("match_rule", ""),
            "via": a.get("matched_via_term", ""),
            "ag": ext.get("agrovoc_ids", []),
            "agrel": ext.get("agrovoc_relation", ""),
            "stw": ext.get("stw_ids", []),
            "stwrel": ext.get("stw_relation", ""),
            "aat": ext.get("getty_aat_ids", []),
            "aatrel": ext.get("getty_aat_relation", ""),
            "tx": [[t["qid"], t.get("taxon_name", ""), t.get("col_id", ""), t.get("relation", "")] for t in (c.get("source_taxa") or [])],
            "mat": [[m["qid"], m.get("label", "")] for m in (c.get("made_of_material") or [])],
            "matc": c.get("material_concepts") or [],
            "relc": c.get("related_concepts") or [],
            "comb": c.get("combines_concepts") or [],
            "same": c.get("same_commodity_as") or [],
            "kindof": c.get("narrower_kind_of") or [],
            "kinds": c.get("has_narrower_kinds") or [],
            "y0": prov.get("first_attested"),
            "y1": prov.get("last_attested"),
            "ser": prov.get("series", []) + [f"{x} (inferred: series not printed)" for x in prov.get("inferred_series", [])],
            "b1866": br.get("broaderConcept", ""),
        })

    # Append Document-Attested Text-Mining Tier (`htc:doc_*`) — zero quantity rows, linked via oe:subsumedInCustomsHeading
    doc_wd_cnt = doc_tx_cnt = 0
    for c in doc_concepts:
        f = c["facets"]
        ont = c["ontology"]
        a = c.get("wikidata_anchor") or {}
        prov = c.get("provenance") or {}
        sec_id, sec_lbl = ont["sector_id"], ont["sector_label"]
        grp_id, grp_lbl = ont["group_id"], ont["group_label"]
        sec_stats[sec_id]["doc_cnt"] += 1
        if not sec_stats[sec_id]["label"]:
            sec_stats[sec_id]["label"] = sec_lbl
        grp_stats[grp_id]["doc_cnt"] += 1
        if not grp_stats[grp_id]["label"]:
            grp_stats[grp_id]["label"] = grp_lbl
            grp_stats[grp_id]["sector"] = sec_id
        rel = a.get("mapping_relation") or "doc_local"
        if a.get("qid"):
            doc_wd_cnt += 1
        if c.get("source_taxa"):
            doc_tx_cnt += 1
        comps = [[a["qid"], a.get("wd_label", "")]] if a.get("qid") else []
        compact.append({
            "id": c["concept_id"],
            "basis": "doc",
            "sub": c.get("subsumed_in_customs_id", ""),
            "subl": c.get("subsumed_in_customs_label", ""),
            "roles": c.get("multi_use_roles") or [],
            "l": c["skos_prefLabel"],
            "alts": c.get("skos_altLabels") or [],
            "def": c.get("skos_definition") or "",
            "sn": c.get("skos_scopeNote") or "",
            "dsrc": [[d["citation"], d["uri"]] for d in (c.get("dictionary_sources") or [])],
            "r": 0,
            "sec": sec_id,
            "secl": sec_lbl,
            "grp": grp_id,
            "grpl": grp_lbl,
            "br": ont.get("broader_id", grp_id),
            "h": f["substance_head"],
            "s": f["processing_state"],
            "d": f["ghost_acres_domain"],
            "lb": f["land_basis"],
            "th": f["theodoridis_category"],
            "si": f["sitc_code"],
            "agg": False,
            "rel": rel,
            "wd": comps,
            "wdesc": a.get("wd_description", ""),
            "rule": a.get("match_rule", ""),
            "via": a.get("matched_via_term", ""),
            "ag": [], "agrel": "", "stw": [], "stwrel": "", "aat": [], "aatrel": "",
            "tx": [[t["qid"], t.get("taxon_name", ""), t.get("col_id", ""), t.get("relation", "")] for t in (c.get("source_taxa") or [])],
            "mat": [], "matc": [], "relc": [], "comb": [],
            "y0": None, "y1": None,
            "ser": prov.get("series", []) + [f"{x} (inferred: series not printed)" for x in prov.get("inferred_series", [])],
            "b1866": "",
        })

    # Ledger-attested tier (`htc:led_*`, minted from CUST 4 and Ceylon Blue Book ledger headings) and journal-attested
    # tier (`htc:jnl_*`, goods named only in the Tropical Agriculturist, The Economist or the Board of Trade Journal); no Layer-1 rows.
    for c in led_concepts + jnl_concepts:
        f, ont, prov = c["facets"], c["ontology"], c.get("provenance") or {}
        sec_stats[ont["sector_id"]]["doc_cnt"] += 1
        grp_stats[ont["group_id"]]["doc_cnt"] += 1
        if not grp_stats[ont["group_id"]]["label"]:
            grp_stats[ont["group_id"]]["label"] = ont["group_label"]
            grp_stats[ont["group_id"]]["sector"] = ont["sector_id"]
        compact.append({
            "id": c["concept_id"], "basis": "jnl" if c.get("attestation_basis") == "journal_attested" else "led",
            "sub": "", "subl": "", "roles": [],
            "l": c["skos_prefLabel"], "alts": c.get("skos_altLabels") or [], "def": "",
            "sn": c.get("skos_scopeNote") or "", "dsrc": [], "r": 0,
            "sec": ont["sector_id"], "secl": ont["sector_label"], "grp": ont["group_id"], "grpl": ont["group_label"],
            "br": ont.get("broader_id", ont["group_id"]),
            "h": f["substance_head"], "s": f["processing_state"], "d": f["ghost_acres_domain"], "lb": f["land_basis"],
            "th": f["theodoridis_category"], "si": f["sitc_code"], "agg": False, "rel": "doc_local",
            "wd": [], "wdesc": "", "rule": "", "via": "",
            "ag": [], "agrel": "", "stw": [], "stwrel": "", "aat": [], "aatrel": "", "tx": [],
            "mat": [], "matc": [], "relc": [], "comb": [], "y0": None, "y1": None,
            "ser": prov.get("series", []), "b1866": "",
        })

    # Compact places summary
    p_stats = Counter()
    p_men = Counter()
    compact_places = []
    for p in places:
        st = p["status"]
        if st == "matched" and p.get("match_method") in ("canada_kg_port", "wikidata_slim_canadian_port"):
            k = "canadian_port"
        elif st == "matched":
            k = "global_place"
        elif st == "matched_compound":
            k = "compound"
        elif st == "aggregate_category":
            k = "aggregate"
        else:
            k = "unmatched"
        p_stats[k] += 1
        p_men[k] += p["total_rows"]
        compact_places.append({
            "n": p["name_as_printed"],
            "r": p["total_rows"],
            "k": k,
            "q": p.get("qid", "") or ("+".join(x["qid"] for x in p.get("component_places", []))),
            "lbl": p.get("wd_label", "") or (" & ".join(x["label"] for x in p.get("component_places", []))),
            "rel": p.get("match_relation", ""),
            "src": p.get("source_authority", ""),
            "ys": p.get("year_span", []),
        })

    tot_rows = sum(c["total_rows"] for c in concepts)
    g_cnt = sum(rel_stats[x] for x in ("skos:exactMatch", "skos:closeMatch", "skos:broadMatch", "skos:relatedMatch"))
    g_rows = sum(rel_rows[x] for x in ("skos:exactMatch", "skos:closeMatch", "skos:broadMatch", "skos:relatedMatch"))
    tot_p_men = sum(p_men.values())
    p_qid_men = p_men["global_place"] + p_men["canadian_port"] + p_men["compound"]

    meta_payload = {
        "generated": date.today().isoformat(),
        "total_concepts": len(concepts),
        "doc_concepts": len(doc_concepts),
        "led_concepts": len(led_concepts) + len(jnl_concepts),
        "doc_wd_cnt": doc_wd_cnt,
        "doc_tx_cnt": doc_tx_cnt,
        "gazetteer_forms": gaz_cnt,
        "total_subgroups": len(sub_ids),
        "total_comm_rows": tot_rows,
        "total_obs": 153579,
        "grounded_concepts": g_cnt,
        "grounded_rows": g_rows,
        "residual_concepts": rel_stats["residual"],
        "residual_rows": rel_rows["residual"],
        "ag_cnt": ag_cnt,
        "stw_cnt": stw_cnt,
        "aat_cnt": aat_cnt,
        "tax_cnt": tax_cnt,
        "mat_cnt": mat_cnt,
        "def_cnt": def_cnt,
        "alt_cnt": alt_cnt,
        "relc_cnt": relc_cnt,
        "comb_cnt": comb_cnt,
        "sec_stats": {k: v for k, v in sorted(sec_stats.items(), key=lambda x: -x[1]["rows"])},
        "grp_stats": {k: v for k, v in sorted(grp_stats.items(), key=lambda x: -x[1]["rows"])},
        "land_stats": dict(land_stats.most_common()),
        "rel_stats": dict(rel_stats),
        "rel_rows": dict(rel_rows),
        "state_stats": dict(state_stats.most_common()),
        "place_stats": dict(p_stats),
        "place_mentions": dict(p_men),
        "place_total_mentions": tot_p_men,
        "place_qid_mentions": p_qid_men,
        "polity_pairs": polity_cnt,
    }

    concept_ids = {item[key] for item in compact for key in ("id", "br") if item[key]}
    record_paths = {cid: public_id(cid, "concept").split(":", 1)[1] for cid in sorted(concept_ids)}
    # ---- Layer 2: CUST 4 ledgers (LLM-extracted). One ledger line has one row per division; count lines once.
    led_years, led_series, led_tot = [], [], {"lines": 0, "mapped": 0, "parts": 0}
    obs_path = CUST4 / "cust4_observations.tsv.gz"
    if obs_path.exists():
        seen, per_year, per_concept, parts = set(), defaultdict(Counter), defaultdict(Counter), defaultdict(set)
        refs = defaultdict(set)
        with gzip.open(obs_path, "rt", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                key = (r["vol_id"], r["image_seq"], r["row_idx"])
                if r["row_kind"] in ("country_total", "origin_total", "abstract_total", "other_account", "repeated_line", "facing_page"):  # the ledger's own totals are not commodity lines
                    continue
                if key in seen:
                    continue
                seen.add(key)
                y = r["year"]
                parts[y].add(r["vol_id"])
                refs[y].add(r["tna_ref"])
                basis = r["mapping_basis"]
                kind = ("unmapped" if basis == "unmapped" else "new" if basis == "new_concept_needed"
                        else "notc" if basis == "not_commodity" else "mapped")
                per_year[y][kind] += 1
                if r["concept_id"]:
                    per_concept[r["concept_id"]][y] += 1
        years = sorted(per_year)
        for y in years:
            c = per_year[y]
            led_years.append([y, "; ".join(sorted(refs[y])), len(parts[y]), sum(c.values()), c["mapped"], c["notc"], c["new"], c["unmapped"]])
        led_series = sorted(([cid, [n.get(y, 0) for y in years]] for cid, n in per_concept.items()),
                              key=lambda x: (-sum(x[1]), x[0]))
        led_tot = {"lines": sum(r[3] for r in led_years), "mapped": sum(r[4] for r in led_years),
                   "parts": sum(r[2] for r in led_years)}
    led_span = f"{led_years[0][0]}–{led_years[-1][0]}" if led_years else ""
    # Years only partly transcribed: the ledgers go country by country, so a missing file means missing countries.
    led_partial = {}
    if led_years:
        held = {r["year"]: int(r["files_held"]) for r in csv.DictReader(
            open(CUST4 / "curated_cust4_ledger_files.tsv", encoding="utf-8", newline=""), delimiter="\t")}
        for y in years:
            if y not in held:
                raise SystemExit(f"curated_cust4_ledger_files.tsv: no row for the {y} ledger")
            if len(parts[y]) > held[y]:
                raise SystemExit(f"curated_cust4_ledger_files.tsv: {y} has {len(parts[y])} parts in the build "
                                 f"but {held[y]} files held (stale row?)")
            if len(parts[y]) < held[y]:
                led_partial[y] = [len(parts[y]), held[y]]

    # ---- Map of ledger origins: commodities entered under each linked place, by year (written beside the page)
    map_places, map_years, map_stats = [], [], {"lines": 0, "placed": 0}
    sp_stats = {"year": ""}
    origins_path = CUST4 / "cust4_origins.tsv"
    if obs_path.exists() and origins_path.exists():
        def okey(x):
            x = re.sub(r"[^a-z0-9\s]", " ", (x or "").strip().lower().replace("&", " and "))
            return re.sub(r"\s+", " ", x).strip()
        with open(origins_path, encoding="utf-8", newline="") as fh:
            origin = {r["origin_key"]: r for r in csv.DictReader(fh, delimiter="\t")}
        # Quantities on one scale per family of units (curated_cust4_unit_scales.tsv), read by the reader the Layer 2
        # build shares (scripts/cust4_units.py): a compound figure such as 12.3.14 (cwt, qr, lb) is read down the
        # family's chain of parts from the unit the ledger names. Units left out on purpose are listed with a reason
        # in curated_cust4_units_left_out.tsv; a unit in neither table stops the build.
        unit_scale = cust4_units.load_scales()
        unit_left_out = cust4_units.load_left_out(scales=unit_scale)
        unit_seen, unit_with_figures, unit_unread_lines = set(), set(), Counter()

        def line_qty(amount, unit):
            """(family, quantity in base units) for a printed amount, or None when it cannot be read with certainty."""
            q = cust4_units.read_quantity(amount, unit, unit_scale)
            return None if q is None else (q[0], float(q[1]))

        lines, measures = {}, defaultdict(Counter)
        withheld_cy = {}
        with gzip.open(obs_path, "rt", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                if r["row_kind"] == "entry":  # every ledger line's unit is checked, in partial years too
                    unit_seen.add(r["unit_norm"])
                    if cust4_units.has_figure(r["amount_as_printed"]):
                        unit_with_figures.add(r["unit_norm"])
                        if r["unit_norm"] not in unit_scale:
                            unit_unread_lines[unit_left_out.get(r["unit_norm"], "new")] += 1
                # the ledger's own totals, shipping returns and abstracts are not goods: they would count twice
                if r["row_kind"] != "entry" or r["mapping_basis"] == "not_commodity":
                    continue
                # years only partly transcribed are kept out of the map and the chart for now: missing countries
                # would make their shares and totals mislead
                if r["year"] in led_partial:
                    continue
                # commodity-years whose value is known to be short (cust4_values_withheld.tsv): left out, so a chart
                # shows a gap rather than a wrong figure
                if "value_withheld" in r["qa_flags"] or "year_withheld" in r["qa_flags"]:
                    withheld_cy.setdefault(r["year"], set()).add(r["concept_id"])
                    continue
                key = (r["vol_id"], r["image_seq"], r["row_idx"])
                l = lines.setdefault(key, {"o": okey(r["origin_as_printed"]), "y": r["year"], "c": r["concept_id"], "v": {},
                                           "q": {}})
                # a quantity corrected against a hand transcription or the ledger's abstract (cust4_figure_corrections.tsv)
                q = line_qty(r.get("amount_corrected") or r["amount_as_printed"], r["unit_norm"])
                if q:
                    l["q"][r["destination"]] = q
                val = r["value_pounds"] or r["real_value_pounds"]
                if val:
                    l["v"][r["destination"]] = float(val)
                    # which value the map uses for this year: official (fixed rates), real (computed) or declared
                    measures[r["year"]]["official" if r["value_pounds"] else
                                        "declared" if "value_is_declared" in r["qa_flags"] else "real"] += 1

        def line_value(v):  # the widest division the ledger gives for the line
            for d in ("United Kingdom", "Great Britain"):
                if d in v:
                    return v[d]
            if "England" in v:
                return v["England"] + v.get("Scotland", 0.0)
            return v.get("London", 0.0) + v.get("Out Ports", 0.0) + v.get("Scotland", 0.0)

        stale_units = sorted(set(unit_scale) - unit_seen)
        if stale_units:
            raise SystemExit(f"curated_cust4_unit_scales.tsv: units that match no ledger line (stale?): {stale_units}")
        new_units = cust4_units.unread_units(unit_with_figures, unit_scale, unit_left_out)
        if new_units:
            raise SystemExit(f"CUST 4 units with figures in neither curated_cust4_unit_scales.tsv nor "
                             f"curated_cust4_units_left_out.tsv: {new_units[:40]} ({len(new_units)})")
        print("CUST 4 entry lines with figures not read as quantities, by reason:", dict(unit_unread_lines.most_common()))

        def line_quantity(q):  # the widest division, as for values; divisions in different units are not added
            for d in ("United Kingdom", "Great Britain"):
                if d in q:
                    return q[d]
            parts = [q[d] for d in (("England", "Scotland") if "England" in q else ("London", "Out Ports", "Scotland")) if d in q]
            if not parts or len({f for f, _ in parts}) > 1:
                return None
            return parts[0][0], sum(x for _, x in parts)

        places = {}
        # lines whose printed origin is not (yet) linked to a place: kept for the chart over time, so that the shares
        # of the places are shares of the whole year; headings (not_place), totals and abstracts (total) are left out
        unplaced = {"q": "", "l": "Not yet placed", "y": {}}
        for l in lines.values():
            map_stats["lines"] += 1
            o = origin.get(l["o"])
            if o and o["link"] in ("not_place", "total"):
                continue
            if not o or o["link"] != "place":
                pl = unplaced
            else:
                map_stats["placed"] += 1
                pl = places.setdefault((o["place_id"], o["lat"], o["lon"]), {  # one entry can have two points
                    "q": o["place_id"], "l": o["place_label"], "lat": float(o["lat"]),
                    "lon": float(o["lon"]), "src": o["coord_source"].split(":")[0],
                    "names": Counter(), "y": {}})
                pl["names"][o["origin_as_printed"]] += 1
            yr = pl["y"].setdefault(l["y"], {"n": 0, "u": 0, "c": {}})
            yr["n"] += 1
            if l["c"]:
                c = yr["c"].setdefault(l["c"], [0, 0.0, {}])
                c[0] += 1
                c[1] += line_value(l["v"])
                lq = line_quantity(l["q"])
                if lq:
                    fq = c[2].setdefault(lq[0], [0, 0.0])
                    fq[0] += 1
                    fq[1] += lq[1]
            else:
                yr["u"] += 1
                yr["uv"] = yr.get("uv", 0.0) + line_value(l["v"])
        for pl in sorted(places.values(), key=lambda x: (x["q"], x["lat"], x["lon"])) + [unplaced]:
            if "names" in pl:
                pl["names"] = [n for n, _ in pl["names"].most_common(6)]
            for yr in pl["y"].values():
                yr["uv"] = round(yr.get("uv", 0.0))
                # [concept, lines, value, {unit family: [lines with a quantity read, quantity in the family's base unit]}]
                yr["c"] = sorted(([cid, n, round(v)] + ([{f: [k, round(x, 2)] for f, (k, x) in sorted(fq.items())}] if fq else [])
                                  for cid, (n, v, fq) in yr["c"].items()), key=lambda x: (-x[2], -x[1], x[0]))
            pl["y"] = dict(sorted(pl["y"].items()))
            if pl is not unplaced:
                map_places.append(pl)
        # Places joined by present-day country (curated_cust4_place_groups.tsv), for the chart over time: one country
        # entered under several historical places (Hanover, the Hanseatic Towns, Germany) becomes one series. The map
        # keeps the places as printed. A row with no group documents a place left as printed, and why.
        place_ids = {pl["q"] for pl in map_places}
        groups = {}
        for i, r in enumerate(csv.DictReader(open(CUST4 / "curated_cust4_place_groups.tsv", encoding="utf-8", newline=""),
                                             delimiter="\t"), 2):
            if r["place_id"] not in place_ids or r["place_id"] in groups or not r["rationale"].strip() \
                    or bool(r["group_qid"]) != bool(r["group_label"]):
                raise SystemExit(f"curated_cust4_place_groups.tsv line {i}: unknown or repeated place, "
                                 "no rationale, or a group without its label")
            groups[r["place_id"]] = (r["group_qid"], r["group_label"])
        labels = {}
        for gq, gl in groups.values():
            if gq and labels.setdefault(gq, gl) != gl:
                raise SystemExit(f"curated_cust4_place_groups.tsv: {gq} has two labels")
        for q in place_ids:  # a place that is itself the group's entity (Canada) belongs to it without a row
            if q in labels and q not in groups:
                groups[q] = (q, labels[q])
        members = Counter(gq for gq, _ in groups.values() if gq)
        if lonely := [q for q, n in members.items() if n < 2]:
            raise SystemExit(f"curated_cust4_place_groups.tsv: groups with one place only: {lonely}")
        for pl in map_places:
            if groups.get(pl["q"], ("",))[0]:
                pl["g"] = list(groups[pl["q"]])
        map_years = sorted({y for pl in map_places for y in pl["y"]})
        # substance-group labels, so the chart over time can follow a commodity across ledgers that word it differently
        sub_labels = {f"htc:{m.group(1)}": m.group(2).removesuffix(" (substance group)") for m in re.finditer(
            r'^<id/sub/(sub_[^/]+)/#concept> a [^;]*;\n\s+rdfs:label "([^"]+)"@en',
            (GROUND / "commodities_skos_extended.ttl").read_text(encoding="utf-8"), re.M)}
        if not sub_labels:
            raise SystemExit("commodities_skos_extended.ttl: no substance groups read")
        (DOCS_HTML.parent / "data").mkdir(exist_ok=True)
        (DOCS_HTML.parent / "data" / "cust4-map.json").write_text(
            json.dumps({"years": map_years, "places": map_places, "unplaced": unplaced["y"], "subs": sub_labels,
                        "withheld": led_partial,
                        "withheld_values": {y: sorted(c) for y, c in sorted(withheld_cy.items())},
                        "measures": {y: measures[y].most_common(1)[0][0] for y in map_years if measures[y]}},
                       ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

        # ---- Supplying ports: for one ledger year, the ports of each origin that Urquhart (1910) lists as exporting
        # the same goods (layer2_llm/urquhart_1910, scripts/link_cust4_urquhart_ports.py). Evidence of capacity, not
        # of shipment. Fetched by the page only when that year and a commodity are chosen.
        sp_flows, sp_links = UQ_DIR / "cust4_1899_flows.tsv", UQ_DIR / "cust4_1899_supplying_ports.tsv"
        if sp_flows.exists() and sp_links.exists():
            def read_uq(p):
                with open(p, encoding="utf-8", newline="") as fh:
                    next(fh)  # the first line is a comment on what the table is
                    return list(csv.DictReader(fh, delimiter="\t"))
            levels = ["same_concept", "same_commodity", "includes_kind", "term_covers_group", "same_group", "term_covers_sector",
                      "residual_heading_in_group"]
            statuses = ["ports_found", "no_port_exports_it", "ports_without_export_lists", "no_urquhart_ports",
                        "region_without_ports"]
            s_orig, s_oidx, s_ports, s_pidx = [], {}, [], {}
            flow_rows, link_rows = read_uq(sp_flows), read_uq(sp_links)
            wordings = defaultdict(Counter)   # an origin is printed in several ways ("Australasia : Victoria")
            for r in flow_rows + link_rows:
                wordings[r["origin_key"]][r["origin_as_printed"]] += 1

            def oi(r):  # one entry per ledger origin: its commonest wording and the map place it is drawn at, if placed
                k = r["origin_key"]
                if k not in s_oidx:
                    placed = [o for w in wordings[k] if (o := origin.get(okey(w))) and o["link"] == "place"]
                    s_oidx[k] = len(s_orig)
                    s_orig.append([wordings[k].most_common(1)[0][0], placed[0]["place_id"] if placed else ""])
                return s_oidx[k]
            s_flow = defaultdict(lambda: [0.0, 9, 9])   # (concept, origin) -> [value, best status, best match]
            for r in flow_rows:
                sp_stats["year"] = r["year"]
                f = s_flow[(r["concept_id"], oi(r))]
                f[0] += float(r["value_pounds"] or 0)
                f[1] = min(f[1], statuses.index(r["link_status"]))
                if r["strongest_match"] in levels:
                    f[2] = min(f[2], levels.index(r["strongest_match"]))
            s_link = {}                                  # (concept, origin, port) -> [level, Urquhart's term]
            for r in link_rows:
                if r["urquhart_id"] not in s_pidx:   # a port with no printed position is listed but not drawn
                    s_pidx[r["urquhart_id"]] = len(s_ports)
                    s_ports.append([r["urquhart_id"].replace("urquhart1910:", ""), r["port_name"],
                                    round(float(r["lat"]), 3) if r["lat"] else None, round(float(r["lon"]), 3) if r["lon"] else None])
                k, lv = (r["concept_id"], oi(r), s_pidx[r["urquhart_id"]]), levels.index(r["match_level"])
                if k not in s_link or lv < s_link[k][0]:
                    s_link[k] = [lv, r["urquhart_term"]]
            sp_c, sp_f = defaultdict(list), defaultdict(list)
            for (cid, o, p), (lv, term) in sorted(s_link.items()):
                sp_c[cid].append([o, p, lv, term])
            for (cid, o), (v, stt, lv) in sorted(s_flow.items()):
                sp_f[cid].append([o, round(v), stt, lv if lv < 9 else -1])
            sp_stats.update(flows=len(s_flow), links=len(s_link), ports=len(s_ports))
            (DOCS_HTML.parent / "data" / "cust4-supplying-ports.json").write_text(
                json.dumps({"year": sp_stats["year"], "levels": levels, "statuses": statuses, "origins": s_orig,
                            "ports": s_ports, "links": sp_c, "flows": sp_f}, ensure_ascii=False, separators=(",", ":")),
                encoding="utf-8")

    # ---- Timber Trades Journal layer: ports, routes and product forms (written beside the page)
    TTJ = BASE.parent / "layer2_llm" / "ttj"
    ttj_stats = {"shipments": 0, "ports": 0}
    if (TTJ / "ttj_routes.tsv").exists():
        with open(BASE.parent / "ports" / "port_gazetteer.tsv", encoding="utf-8", newline="") as fh:
            gaz = {r["port_id"]: r for r in csv.DictReader(fh, delimiter="\t")}
        pidx, tports = {}, []

        def pi(pid):
            if pid not in pidx:
                g = gaz[pid]
                if not g["lat"]:
                    return None
                pidx[pid] = len(tports)
                tports.append({"n": g["port_name"], "lat": float(g["lat"]), "lon": float(g["lon"]), "q": g["wikidata_qid"],
                               "w": g["wd_label"]})
            return pidx[pid]
        t_routes, t_pc, forms, fidx, unplaced = [], [], [], {}, 0
        with open(TTJ / "ttj_routes.tsv", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                o, d, n = pi(r["origin_port_id"]), pi(r["arrival_port_id"]), int(r["shipments"])
                ttj_stats["shipments"] += n
                if o is None or d is None:
                    unplaced += n
                    continue
                t_routes.append([o, d, int(r["year"]), n])
        with open(TTJ / "ttj_port_commodity.tsv", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                i = pi(r["port_id"])
                if i is None:
                    continue
                if r["product_form"] not in fidx:
                    fidx[r["product_form"]] = len(forms)
                    forms.append({"f": r["product_form"], "c": r["concept_id"], "l": r["concept_label"]})
                t_pc.append([i, 0 if r["direction"] == "shipped_from" else 1, fidx[r["product_form"]], int(r["year"]), int(r["shipments"])])
        ttj_stats["ports"], ttj_stats["unplaced"] = len(tports), unplaced
        (DOCS_HTML.parent / "data").mkdir(exist_ok=True)
        (DOCS_HTML.parent / "data" / "ttj-timber.json").write_text(
            json.dumps({"ports": tports, "forms": forms, "routes": t_routes, "pc": t_pc}, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8")

    # ---- Archive layer: pages naming a commodity, and the places standing near it (written beside the page)
    ARCH = BASE.parent / "layer2_llm" / "archive"
    arch_stats = {"pages": 0, "collections": 0, "places": 0}
    if (ARCH / "archive_commodity_years.tsv").exists():
        dec = lambda y: (int(y) // 10 * 10) if y else 0          # 0 = undated
        with open(ARCH / "archive_places.tsv", encoding="utf-8", newline="") as fh:
            pinfo = {}
            for r in csv.DictReader(fh, delimiter="\t"):
                if r["lat"] and r["place_id"] not in pinfo:
                    pinfo[r["place_id"]] = {"l": r["place_label"], "lat": float(r["lat"]), "lon": float(r["lon"]), "q": r["wikidata_qid"]}
        a_colls, cidx, a_places, aidx = [], {}, [], {}
        cy, cp = Counter(), Counter()
        with open(ARCH / "archive_commodity_years.tsv", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                if r["collection_id"] not in cidx:
                    cidx[r["collection_id"]] = len(a_colls)
                    a_colls.append({"id": r["collection_id"], "h": r["holder"]})
                cy[(cidx[r["collection_id"]], dec(r["year"]), r["concept_id"])] += int(r["pages"])
                arch_stats["pages"] += int(r["pages"])
        with open(ARCH / "archive_commodity_places.tsv", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                if r["place_id"] not in pinfo:
                    continue
                if r["place_id"] not in aidx:
                    aidx[r["place_id"]] = len(a_places)
                    a_places.append(pinfo[r["place_id"]])
                cp[(cidx[r["collection_id"]], dec(r["year"]), r["concept_id"], aidx[r["place_id"]])] += int(r["pages"])
        a_labels = {}
        with open(ARCH / "archive_terms.tsv", encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                if r["concept_id"]:
                    a_labels[r["concept_id"]] = r["concept_label"]
        arch_stats["collections"], arch_stats["places"] = len(a_colls), len(a_places)
        (DOCS_HTML.parent / "data").mkdir(exist_ok=True)
        (DOCS_HTML.parent / "data" / "archive-pages.json").write_text(
            json.dumps({"collections": a_colls, "places": a_places, "labels": a_labels,
                        "cy": [[*k, n] for k, n in sorted(cy.items())], "cp": [[*k, n] for k, n in sorted(cp.items())]},
                       ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    # ---- Port gazetteer: every port with a point, its sources and the years each source attests it
    port_stats = {"ports": 0, "mapped": 0}
    pg_path = BASE.parent / "ports" / "port_gazetteer.tsv"
    if pg_path.exists():
        num = lambda v: int(v) if v else 0
        p_rows = []
        with open(pg_path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                if r.get("place_kind", "port") != "port":
                    continue      # a continent, country, region or sea a source names as a voyage's end: not a port
                port_stats["ports"] += 1
                if not r["lat"]:
                    continue
                src = r["sources"].split()
                p_rows.append([r["port_name"], round(float(r["lat"]), 3), round(float(r["lon"]), 3), r["wikidata_qid"],
                               (1 if "timber_trades_journal" in src else 0) + (2 if "cliwoc_logbooks" in src else 0)
                               + (4 if "enslaved_org" in src else 0) + (8 if "canadian_trade_tables" in src else 0)
                               + (16 if "urquhart_1910" in src else 0) + (32 if "lloyds_register_1889_90" in src else 0) + (64 if "lloyds_register_1830s" in src else 0),
                               num(r["ttj_shipments_out"]) + num(r["ttj_shipments_in"]),
                               num(r["cliwoc_first_year"]), num(r["cliwoc_last_year"]), num(r["cliwoc_years_attested"]),
                               num(r.get("enslaved_org_first_year")), num(r.get("enslaved_org_last_year")),
                               num(r.get("enslaved_org_shipping_events")),
                               num(r.get("canada_first_year")), num(r.get("canada_last_year")),
                               num(r.get("urquhart_1910_page")), num(r.get("lloyds_1889_90_ships")),
                               1 if r["link_basis"].startswith("lloyds_") else 0, 1 if r.get("thin_evidence") else 0,
                               (r.get("urquhart_1910_id") or "").replace("urquhart1910:", ""),
                               num(r.get("lloyds_1830s_home_port_entries")), num(r.get("lloyds_1830s_destination_entries")),
                               num(r.get("lloyds_1830s_built_entries"))])
        port_stats["mapped"] = len(p_rows)
        (DOCS_HTML.parent / "data").mkdir(exist_ok=True)
        (DOCS_HTML.parent / "data" / "ports.json").write_text(json.dumps(p_rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        # what Urquhart (1910) prints about each port on the map, fetched by the page when a port is first clicked
        uq_path, wanted, uq = pg_path.parent / "urquhart_1910_ports.jsonl", {row[18] for row in p_rows if row[18]}, {}
        if uq_path.exists():
            for line in open(uq_path, encoding="utf-8"):
                u = json.loads(line)
                uid = u["urquhart_id"].replace("urquhart1910:", "")
                if uid in wanted:
                    uq[uid] = [u["name_as_printed"], u["country"], u["printed_page"], u["scan_page"], u.get("coord_as_printed") or "",
                               u.get("population_as_printed") or "", u.get("other_names") or [], u.get("description") or "",
                               [[a["label"], a["text"]] for a in u.get("attributes") or []]]
        (DOCS_HTML.parent / "data" / "urquhart-ports.json").write_text(json.dumps(uq, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Global Ghost Acres — Layer-1 Archival Commodity SKOS Vocabulary Inspector</title>
<meta name="description" content="Global Ghost Acres: a linked-data vocabulary of nineteenth-century traded commodities, with the places, ports, ledgers and books that record where the inputs of production came from.">
<link rel="preload" href="fonts/AtkinsonHyperlegibleNext-Regular.woff" as="font" type="font/woff" crossorigin>
<link rel="preload" href="fonts/AtkinsonHyperlegibleNext-Bold.woff" as="font" type="font/woff" crossorigin>
<style>
@font-face {{ font-family: "Atkinson Next"; src: url("fonts/AtkinsonHyperlegibleNext-Regular.woff") format("woff"); font-weight: 400; font-display: swap; }}
@font-face {{ font-family: "Atkinson Next"; src: url("fonts/AtkinsonHyperlegibleNext-Bold.woff") format("woff"); font-weight: 700; font-display: swap; }}
/* The design language of jimclifford.ca: its palette, type and dark mode. On that site's map of
   research lines this project is the Ghost Acres line, so its line here is the Ghost Acres green. */
:root {{
  --bg: #FDFCF9; --surface: #FFFFFF; --raised: #F6F4EE; --title: #22272B; --ink: #404040; --muted: #5C6166;
  --border: #D9D5CB; --soft: #EFECE4; --field-edge: #BDB8AC; --accent: #1F5F96; --accent-soft: #E6EEF6;
  --line: #2F8F4A; --station: #FDFCF9; --ring: #22272B;
  --grid: #E7E4DC; --axis: #C2BEB4; --quote: #F6F1E4; --quote-rule: #C99700;
  --exact: #22753A; --exact-bg: #E1F1E4;
  --close: #1F5F96; --close-bg: #E2ECF6;
  --broad: #7D6000; --broad-bg: #FBF0CC;
  --rel: #6B3FB0; --rel-bg: #EEE7FA;
  --res: #5C6166; --res-bg: #EEECE6;
  --un: #A8462A; --un-bg: #FBE6DF;
  --doc: #0C6356; --doc-bg: #DDF2EE;
  --sans: "Atkinson Next", "Atkinson Hyperlegible", Arial, sans-serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, monospace;
  color-scheme: light;
}}
html.dark {{
  --bg: #1C1B19; --surface: #24231F; --raised: #2A2925; --title: #E8DFCB; --ink: #C4C3C0; --muted: #9A9790;
  --border: #3A3935; --soft: #2F2E2A; --field-edge: #55534D; --accent: #6699D3; --accent-soft: #233140;
  --line: #6DBF7B; --station: #1C1B19; --ring: #E8DFCB;
  --grid: #34332F; --axis: #4A4944; --quote: #2A2822; --quote-rule: #E0B93A;
  --exact: #8FD19B; --exact-bg: #1F3324;
  --close: #8DB6E3; --close-bg: #1E2C3B;
  --broad: #E0B93A; --broad-bg: #3A3220;
  --rel: #C2A8F2; --rel-bg: #2E2640;
  --res: #B5B2AB; --res-bg: #302F2B;
  --un: #E89A85; --un-bg: #3D2621;
  --doc: #7FD3C4; --doc-bg: #1C3330;
  color-scheme: dark;
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 16px/1.5 var(--sans); background: var(--bg); color: var(--ink); }}
b, strong {{ color: var(--title); font-weight: 700; }}
code {{ font-family: var(--mono); font-size: .86em; }}
a {{ color: var(--accent); text-decoration: none; }}
a:hover {{ text-decoration: underline; text-underline-offset: 3px; }}
input, select, button {{ font-family: var(--sans); color: var(--ink); }}

/* site header: a station on the Ghost Acres line */
header.site {{ position: relative; z-index: 1100; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 24px;
  padding: 12px max(28px, env(safe-area-inset-right, 0px)) 11px max(28px, env(safe-area-inset-left, 0px));
  background: var(--bg); border-bottom: 5px solid var(--line); }}
header.site .brand {{ display: flex; align-items: center; gap: 12px; margin-right: auto; color: var(--title); font-size: 19px; font-weight: 700; line-height: 1.15; }}
header.site .brand:hover {{ text-decoration: none; }}
header.site .brand i {{ width: 19px; height: 19px; flex: none; border-radius: 50%; background: var(--station); border: 3px solid var(--ring); }}
header.site .brand small {{ display: block; font-size: 12px; letter-spacing: .12em; text-transform: uppercase; color: var(--muted); }}
header.site nav {{ display: flex; flex-wrap: wrap; align-items: center; gap: 4px 20px; font-size: 15px; }}
header.site nav a {{ color: var(--muted); font-weight: 700; }}
header.site nav a:hover {{ color: var(--title); text-decoration: none; }}
header.site nav a.home {{ color: var(--title); }}
.mode {{ font: 700 12px var(--sans); letter-spacing: .1em; text-transform: uppercase; color: var(--muted); background: none;
  border: 2px solid var(--border); border-radius: 20px; padding: 5px 13px; cursor: pointer; }}
.mode:hover {{ color: var(--title); border-color: var(--title); }}

/* introduction */
.intro {{ max-width: 1500px; margin: 0 auto; padding: 40px 28px 10px; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 360px); gap: 16px 56px; }}
.label {{ margin: 0 0 6px; font-size: 13px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: var(--muted); }}
.intro h1 {{ margin: 0 0 12px; font-size: clamp(38px, 5vw, 58px); line-height: 1.03; letter-spacing: -.015em; color: var(--title); }}
.intro .sub {{ margin: 0 0 20px; font-size: clamp(19px, 2vw, 23px); line-height: 1.3; color: var(--title); max-width: 44ch; }}
.intro .lede {{ margin: 0 0 14px; max-width: 80ch; font-size: 15px; }}
.intro .meta {{ margin: 0 0 10px; font-size: 14px; color: var(--muted); max-width: 80ch; }}
.intro aside {{ border-left: 5px solid var(--line); padding: 4px 0 4px 22px; font-size: 14px; align-self: start; }}
.intro aside ul {{ list-style: none; margin: 0 0 12px; padding: 0; }}
.intro aside li {{ padding: 2px 0; }}
.intro aside p {{ margin: 0; color: var(--muted); }}
footer.site {{ max-width: 1500px; margin: 0 auto; padding: 18px 28px 40px; display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 24px;
  font-size: 14px; color: var(--muted); }}
footer.site::before {{ content: ""; flex-basis: 100%; height: 1px; background: var(--border); margin-bottom: 12px; }}

.container {{ max-width: 1500px; margin: 0 auto; padding: 20px 28px 48px; }}
.kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 14px; margin-bottom: 26px; }}
.kpi {{ background: var(--raised); border-radius: 4px; padding: 16px 18px 14px; }}
.kpi .val {{ font-size: 1.6rem; font-weight: 700; color: var(--accent); line-height: 1.15; font-variant-numeric: tabular-nums; }}
.kpi .lbl {{ font-size: 12px; font-weight: 700; color: var(--muted); text-transform: uppercase; letter-spacing: .1em; margin-top: 5px; }}
.kpi .sub {{ font-size: 13px; color: var(--muted); margin-top: 4px; }}
.tabs {{ display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 22px; padding-bottom: 18px; border-bottom: 1px solid var(--border); }}
.tab {{ font: 700 14px var(--sans); color: var(--title); background: none; border: 2px solid var(--border); border-radius: 22px; padding: 6px 14px; cursor: pointer; }}
.tab:hover {{ border-color: var(--title); }}
.tab.active {{ background: var(--title); border-color: var(--title); color: var(--bg); }}
.panel {{ display: none; }}
.panel.active {{ display: block; }}
.charts-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(380px, 100%), 1fr)); gap: 16px; margin-bottom: 20px; }}
.card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 16px 18px; }}
.card h3 {{ margin: 0 0 12px 0; font-size: 15px; color: var(--title); }}
.bar-row {{ display: grid; grid-template-columns: 200px 1fr 95px; gap: 8px; align-items: center;
  margin-bottom: 6px; font-size: 0.81rem; cursor: pointer; padding: 2px 4px; border-radius: 4px; }}
.bar-row:hover {{ background: var(--accent-soft); }}
.bar-track {{ background: var(--soft); height: 12px; border-radius: 6px; overflow: hidden; }}
.bar-fill {{ background: var(--line); height: 100%; border-radius: 6px; }}
.bar-val {{ text-align: right; font-variant-numeric: tabular-nums; color: var(--muted); }}
.controls {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px;
  padding: 14px 16px; margin-bottom: 14px; display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }}
.controls input[type=text], .controls select {{ padding: 7px 10px; border: 1px solid var(--field-edge); border-radius: 6px; font-size: 0.88rem;
  background: var(--surface); max-width: 260px; }}
.controls input[type=text] {{ flex: 1 1 280px; max-width: none; }}
.controls button {{ padding: 6px 13px; border: 2px solid var(--border); border-radius: 20px; background: none;
  cursor: pointer; font-size: 0.84rem; font-weight: 700; color: var(--title); }}
.controls button:hover {{ border-color: var(--title); }}
.meta-line {{ font-size: 0.84rem; color: var(--muted); margin-bottom: 8px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }}
table {{ width: 100%; border-collapse: collapse; background: var(--surface); border: 1px solid var(--border); border-radius: 4px; overflow: hidden; font-size: 0.83rem; }}
th {{ background: var(--raised); text-align: left; padding: 9px 10px; font-weight: 700; color: var(--title); border-bottom: 2px solid var(--border); position: sticky; top: 0; }}
td {{ padding: 8px 10px; border-bottom: 1px solid var(--grid); vertical-align: top; }}
tr.data-row:hover {{ background: var(--raised); cursor: pointer; }}
.mono {{ font-family: var(--mono); font-size: 0.78rem; }}
.badge {{ display: inline-block; padding: 2px 7px; border-radius: 12px; font-size: 0.73rem; font-weight: 700; white-space: nowrap; }}
.b-exact {{ background: var(--exact-bg); color: var(--exact); }}
.b-close {{ background: var(--close-bg); color: var(--close); }}
.b-broad {{ background: var(--broad-bg); color: var(--broad); }}
.b-rel {{ background: var(--rel-bg); color: var(--rel); }}
.b-res {{ background: var(--res-bg); color: var(--res); }}
.b-un {{ background: var(--un-bg); color: var(--un); }}
.b-tag {{ background: var(--soft); color: var(--ink); font-weight: 400; margin: 1px 2px 1px 0; }}
.b-alt {{ background: var(--exact-bg); color: var(--exact); font-weight: 400; margin: 1px 3px 1px 0; }}
.b-link {{ background: var(--rel-bg); color: var(--rel); cursor: pointer; border: 1px solid color-mix(in srgb, var(--rel) 30%, transparent); margin: 2px 4px 2px 0; }}
.b-comb {{ background: var(--broad-bg); color: var(--broad); cursor: pointer; border: 1px solid color-mix(in srgb, var(--broad) 30%, transparent); margin: 2px 4px 2px 0; }}
.b-agg {{ background: var(--broad-bg); color: var(--broad); }}
.b-doc {{ background: var(--doc-bg); color: var(--doc); border: 1px solid color-mix(in srgb, var(--doc) 30%, transparent); }}
.b-sub {{ background: var(--close-bg); color: var(--close); border: 1px solid color-mix(in srgb, var(--close) 30%, transparent); cursor: pointer; margin: 2px 3px 2px 0; }}
.b-link:hover, .b-comb:hover, .b-sub:hover {{ border-color: currentColor; }}
.detail-row td {{ background: var(--raised); padding: 14px 18px; border-bottom: 2px solid var(--border); }}
.detail-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(290px, 100%), 1fr)); gap: 12px; font-size: 0.83rem; }}
.detail-box {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 10px 12px; }}
.detail-box h4 {{ margin: 0 0 6px 0; font-size: 12px; text-transform: uppercase; color: var(--muted); letter-spacing: .1em; }}
.def-quote {{ background: var(--quote); border-left: 4px solid var(--quote-rule); padding: 8px 12px; margin-bottom: 10px;
  font-size: 0.87rem; color: var(--title); border-radius: 0 4px 4px 0; }}
pre.ttl {{ background: #1e242b; color: #e9eef3; padding: 10px 12px; border-radius: 4px; font-size: 0.76rem; overflow-x: auto; margin: 10px 0 0 0; }}
html.dark pre.ttl {{ background: #141311; }}
.pager {{ display: flex; gap: 6px; align-items: center; margin-top: 12px; justify-content: center; }}
.pager button {{ padding: 5px 13px; border: 2px solid var(--border); background: none; color: var(--title); border-radius: 20px; cursor: pointer; font-weight: 700; }}
.pager button:disabled {{ opacity: 0.45; cursor: default; }}
details.tree-sec {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px; padding: 10px 14px; margin-bottom: 10px; }}
details.tree-sec > summary {{ cursor: pointer; font-weight: 700; font-size: 0.98rem; color: var(--title); }}
details.tree-grp {{ margin: 8px 0 6px 16px; border-left: 4px solid var(--line); padding-left: 12px; }}
details.tree-grp > summary {{ cursor: pointer; font-weight: 700; font-size: 0.89rem; color: var(--title); }}
details.tree-sub {{ margin: 5px 0 5px 16px; border-left: 2px solid var(--border); padding-left: 10px; }}
details.tree-sub > summary {{ cursor: pointer; font-weight: 700; font-size: 0.83rem; color: var(--muted); }}
.leaf-list {{ margin: 5px 0 8px 10px; font-size: 0.81rem; display: flex; flex-wrap: wrap; gap: 6px; }}
.leaf-chip {{ background: var(--raised); border: 1px solid var(--border); border-radius: 5px; padding: 2px 7px; cursor: pointer; }}
.leaf-chip:hover {{ background: var(--accent-soft); border-color: var(--accent); }}
/* Visual SVG Tree */
.vtree-layout {{ display: grid; grid-template-columns: minmax(0, 1fr) 350px; gap: 14px; align-items: start; }}
@media (max-width: 1080px) {{ .vtree-layout {{ grid-template-columns: minmax(0, 1fr); }} }}
.vtree-stage {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px;
  height: 740px; position: relative; overflow: hidden; cursor: grab; user-select: none; }}
.vtree-stage.dragging {{ cursor: grabbing; }}
.vtree-stage svg {{ width: 100%; height: 100%; display: block; }}
.vtree-side {{ background: var(--surface); border: 1px solid var(--border); border-radius: 4px;
  padding: 14px 16px; max-height: 740px; overflow-y: auto; font-size: 0.83rem; }}
.vtree-side h3 {{ margin: 0 0 6px 0; font-size: 1.02rem; color: var(--title); }}
.vtree-legend {{ position: absolute; bottom: 10px; left: 12px; background: color-mix(in srgb, var(--surface) 92%, transparent);
  border: 1px solid var(--border); border-radius: 4px; padding: 6px 10px;
  font-size: 0.74rem; color: var(--muted); pointer-events: none; display: flex; gap: 10px; flex-wrap: wrap; }}
.lm-grid {{ display: grid; grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr); gap: 14px; align-items: start; }}
@media (max-width: 1000px) {{ .lm-grid {{ grid-template-columns: minmax(0, 1fr); }} }}
.vtree-node {{ cursor: pointer; }}
.vtree-node text {{ font-family: var(--sans); fill: var(--title); }}
.vtree-node:hover text {{ fill: var(--accent); font-weight: 700; }}
.vtree-link {{ fill: none; stroke: var(--axis); stroke-width: 1.3; }}
.vtree-link.hi {{ stroke: var(--line); stroke-width: 2.6; }}
.vtree-rel-arc {{ fill: none; stroke: #6f42c1; stroke-width: 1.5; stroke-dasharray: 4 3; opacity: 0.75; }}
.vtree-comb-arc {{ fill: none; stroke: #c96a00; stroke-width: 1.8; opacity: 0.85; }}
.leaflet-container {{ font-family: var(--sans); }}
html.dark .leaflet-tooltip, html.dark .leaflet-popup-content-wrapper, html.dark .leaflet-popup-tip {{ background: var(--surface); color: var(--ink); border-color: var(--border); }}
html.dark .leaflet-tooltip-top::before {{ border-top-color: var(--surface); }}
html.dark .leaflet-tooltip-bottom::before {{ border-bottom-color: var(--surface); }}
html.dark .leaflet-tooltip-left::before {{ border-left-color: var(--surface); }}
html.dark .leaflet-tooltip-right::before {{ border-right-color: var(--surface); }}
@media (max-width: 900px) {{
  .intro {{ grid-template-columns: minmax(0, 1fr); padding: 28px 16px 4px; }}
  .container {{ padding: 16px 16px 40px; }}
  header.site {{ padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }}
  footer.site {{ padding: 16px 16px 32px; }}
  .bar-row {{ grid-template-columns: minmax(0, 120px) 1fr 70px; }}
}}
@media (max-width: 600px) {{ header.site nav {{ gap: 4px 14px; font-size: 14px; }} }}
</style>
<script>{MODE_HEAD_JS}</script>
<script data-goatcounter="https://jimclifford.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>
</head>
<body>
<header class="site">
  <a class="brand" href="{SITE}"><i aria-hidden="true"></i><span>Global Ghost Acres<small>Linked open data</small></span></a>
  <nav aria-label="Site">
    <a href="#downloads">Downloads</a>
    <a href="{SITE}london_industry/">London industry map</a>
    <a href="{REPO_URL}">GitHub</a>
    <a class="home" href="https://jimclifford.ca/">jimclifford.ca</a>
    <button class="mode" id="mode" type="button" aria-pressed="false">Dark mode</button>
  </nav>
</header>

<section class="intro">
  <div>
    <p class="label">Commodity vocabulary and gazetteer · version {VOCAB_VERSION}</p>
    <h1>Global Ghost Acres</h1>
    <p class="sub">Where the British world's inputs of production came from, and how that changed: nineteenth-century commodities, the places that grew, mined or shipped them, and the sources that say so.</p>
    <p class="lede">4-tier historical commodity SKOS vocabulary (9 Macro-Sectors → 44 Commodity Groups → {len(sub_ids)} Substance Groups → <strong>2,066 Layer-1 customs-enumerated</strong> + <strong>{len(doc_concepts):,} document-attested text-mining</strong> + <strong>{len(led_concepts):,} ledger-attested</strong> + <strong>{len(jnl_concepts):,} journal-attested</strong> <code>htc:</code> concepts, <strong>{gaz_cnt:,}</strong> gazetteer surface forms; dual-typed as <code>skos:Concept</code> &amp; <code>crm:E55_Type</code> for LINCS / CIDOC CRM compatibility), enriched from 6 19th-century commercial dictionaries, Danika's Drugs Project (<em>British Pharmacopoeia</em> 1867 / Savory 1865 / 1866 Customs List), Wikidata, AGROVOC, STW, Getty AAT, and Catalogue of Life. Generated {date.today().isoformat()}.</p>
    <p class="meta">Project lead: <a href="https://jimclifford.ca/">Jim Clifford</a>, HGIS Lab, University of Saskatchewan ·
      Public domain (<a href="https://creativecommons.org/publicdomain/zero/1.0/">CC0 1.0</a>); <a href="{REPO_URL}/blob/main/CITATION.cff">please cite</a> ·
      <a href="{REPO_URL}">code, data and documentation on GitHub</a></p>
    <p class="meta">How this was made: the research design is the project lead's: the decision to build from the primary sources, the questions that drove the work (above all, what was hidden inside the unenumerated commodity headings), the approach of working from both directions (from the customs commodities out to their uses, and from the major industries back to their inputs), and the plan to ground as much as possible in Wikidata. The trade observations were transcribed by hand by paid research assistants. The code, classification rules, editorial notes and documentation were written by large language models, working to the project lead's instructions and reviewed by the project lead. Definitions and quotes are verbatim from the cited dictionaries, selected by keyword matching and only partly hand-checked.</p>
  </div>
  <aside id="downloads" aria-label="Downloads">
    <p class="label">Downloads</p>
    <ul>
      <li><a href="{SITE}data/global-ghost-acres.ttl.gz">Full graph (Turtle, gzip)</a></li>
      <li><a href="{SITE}void.ttl">Dataset description (VoID)</a></li>
      <li><a href="{SITE}identifier-crosswalk.tsv">Identifier crosswalk</a></li>
      <li><a href="{RAW_URL}/commodities_skos_extended.ttl">SKOS vocabulary (Turtle)</a> · <a href="{RAW_URL}/commodities_skos_extended.jsonld">JSON-LD</a></li>
      <li><a href="{RAW_URL}/commodity_gazetteer.tsv">Text-mining gazetteer (TSV)</a></li>
      <li><a href="{RAW_URL}/places_grounding.jsonl">Places (JSONL)</a></li>
      <li><a href="{RAW_URL}/end_use_network_links.tsv">End-use links (TSV)</a></li>
      <li><a href="{RAW_URL}/commodities_mappings.sssom.tsv">Mappings (SSSOM)</a></li>
      <li><a href="{CUST4_URL}/cust4_observations.tsv.gz">CUST 4 ledger lines (TSV, gzip)</a></li>
    </ul>
    <p><a href="{REPO_URL}/blob/main/MANIFEST.json">All files and checksums</a></p>
  </aside>
</section>

<div class="container">
  <div class="kpis" id="kpis"></div>

  <div class="tabs">
    <button class="tab active" id="btn-concepts" onclick="switchTab('concepts', this)">Commodities Browser ({len(concepts) + len(doc_concepts) + len(led_concepts) + len(jnl_concepts):,})</button>
    <button class="tab" id="btn-vtree" onclick="switchTab('vtree', this)">Visual Tree (Interactive SVG)</button>
    <button class="tab" id="btn-hierarchy" onclick="switchTab('hierarchy', this)">Outline Hierarchy Tree</button>
    <button class="tab" id="btn-industries" onclick="switchTab('industries', this)">Industries / End-Use Network ({len(ind_meta)})</button>
    <button class="tab" id="btn-places" onclick="switchTab('places', this)">Places &amp; Polities (499)</button>
    <button class="tab" id="btn-map" onclick="switchTab('map', this)">Map of Origins ({len(map_places)} places)</button>
    <button class="tab" id="btn-timber" onclick="switchTab('timber', this)">Timber Trade 1874–1900 ({ttj_stats["ports"]} ports)</button>
    <button class="tab" id="btn-ports" onclick="switchTab('ports', this)">Ports ({port_stats["ports"]:,})</button>
    <button class="tab" id="btn-archive" onclick="switchTab('archive', this)">Archives ({arch_stats["pages"]:,} page mentions)</button>
    <button class="tab" id="btn-ledgers" onclick="switchTab('ledgers', this)">Customs Ledgers {led_span} ({led_tot["lines"]:,} lines)</button>
  </div>

  <!-- TAB 1: COMMODITIES -->
  <div id="tab-concepts" class="panel active">
    <div class="charts-grid">
      <div class="card"><h3>Tier-1 Macro-Sectors (click to filter)</h3><div id="chart-sec"></div></div>
      <div class="card"><h3>Ecological Land Basis (<code>oe:landBasis</code>)</h3><div id="chart-land"></div></div>
      <div class="card"><h3>Layer-B Mapping Relations &amp; External LOD</h3><div id="chart-rel"></div></div>
    </div>

    <div class="controls">
      <input type="text" id="q" placeholder="Search htc ID, heading, altLabel (e.g. 'cocaine', 'copal', 'rubber', 'nux vomica'), definition, taxon, QID..." oninput="resetAndRender()">
      <select id="f-basis" onchange="resetAndRender()">
        <option value="">All Tiers ({len(concepts) + len(doc_concepts) + len(led_concepts) + len(jnl_concepts):,})</option>
        <option value="customs">Customs-Enumerated Core ({len(concepts):,})</option>
        <option value="doc">Document-Attested Text-Mining ({len(doc_concepts):,})</option>
        <option value="led">Ledger-Attested, CUST 4 and Ceylon Blue Books ({len(led_concepts):,})</option>
        <option value="jnl">Journal-Attested ({len(jnl_concepts):,})</option>
      </select>
      <select id="f-sec" onchange="resetAndRender()"><option value="">All 9 Macro-Sectors</option></select>
      <select id="f-grp" onchange="resetAndRender()"><option value="">All 44 Commodity Groups</option></select>
      <select id="f-land" onchange="resetAndRender()"><option value="">All Land Bases</option></select>
      <select id="f-rel" onchange="resetAndRender()">
        <option value="">All Mapping Tiers</option>
        <option value="skos:exactMatch">skos:exactMatch</option>
        <option value="skos:closeMatch">skos:closeMatch</option>
        <option value="skos:broadMatch">skos:broadMatch</option>
        <option value="skos:relatedMatch">skos:relatedMatch</option>
        <option value="residual">Customs Residual</option>
        <option value="ungrounded">Ungrounded (Queue)</option>
      </select>
      <select id="f-state" onchange="resetAndRender()"><option value="">All Processing States</option></select>
      <select id="f-extra" onchange="resetAndRender()">
        <option value="">Enrichment Filters</option>
        <option value="def">Has 19th-c. Definition</option>
        <option value="alt">Has skos:altLabel</option>
        <option value="relc">Has skos:related</option>
        <option value="comb">Merged oe:combinesConcept</option>
        <option value="taxa">Has Source Taxon</option>
        <option value="mat">Has Made-Of Material</option>
        <option value="agrovoc">Has AGROVOC</option>
        <option value="stw">Has STW Economics</option>
        <option value="aat">Has Getty AAT</option>
        <option value="agg">Aggregate Total Headings</option>
      </select>
      <button onclick="clearFilters()">Reset</button>
    </div>

    <div class="meta-line">
      <span id="count-info"></span>
      <span>Click any row to inspect 19th-century dictionary definition, synonyms, <code>skos:related</code>, <code>oe:combinesConcept</code>, provenance, and Turtle snippet.</span>
    </div>

    <table>
      <thead>
        <tr>
          <th style="width:74px">ID</th>
          <th>Printed Customs Heading (<code>skos:prefLabel</code> &amp; <code>altLabel</code>)</th>
          <th style="width:66px;text-align:right">Rows</th>
          <th style="width:205px">Commodity Group / Land Basis</th>
          <th style="width:120px">State / SITC</th>
          <th style="width:225px">Wikidata Anchor (Layer B)</th>
          <th style="width:210px">External LOD &amp; Taxa / Relations</th>
        </tr>
      </thead>
      <tbody id="tbody"></tbody>
    </table>
    <div class="pager" id="pager"></div>
  </div>

  <!-- TAB 1B: VISUAL TREE (INTERACTIVE SVG) -->
  <div id="tab-vtree" class="panel">
    <div class="controls">
      <input type="text" id="vt-q" placeholder="Find &amp; highlight in tree (e.g. 'cocaine', 'copal', 'rubber', 'tea', 'tallow')..." oninput="vtreeSearch(this.value)">
      <button onclick="vtreeSetDepth(1)">Sectors (9)</button>
      <button onclick="vtreeSetDepth(2)">Groups (44)</button>
      <button onclick="vtreeSetDepth(3)">+ Sub-groups</button>
      <label style="font-size:0.83rem;display:flex;align-items:center;gap:4px;cursor:pointer">
        <input type="checkbox" id="vt-doc" checked onchange="rebuildVTree()"> Include Document-, Ledger- and Journal-Attested ({len(doc_concepts) + len(led_concepts) + len(jnl_concepts):,})
      </label>
      <select id="vt-color" onchange="renderVTree()">
        <option value="sector">Color by Macro-Sector</option>
        <option value="mapping">Color by Mapping Tier</option>
      </select>
      <label style="font-size:0.83rem;display:flex;align-items:center;gap:4px;cursor:pointer">
        <input type="checkbox" id="vt-arcs" checked onchange="renderVTree()"> Show <code>related</code> / <code>combines</code> arcs
      </label>
      <button onclick="vtreeZoom(1.25)">Zoom +</button>
      <button onclick="vtreeZoom(0.8)">Zoom &minus;</button>
      <button onclick="vtreeFit()">Fit View</button>
    </div>
    <div class="vtree-layout">
      <div class="vtree-stage" id="vt-stage">
        <svg id="vt-svg" xmlns="http://www.w3.org/2000/svg">
          <g id="vt-viewport"></g>
        </svg>
        <div class="vtree-legend" id="vt-legend">
          <span><strong>Click circle/label:</strong> expand or collapse branch &amp; inspect</span>
          <span><strong>Drag:</strong> pan · <strong>Scroll:</strong> zoom</span>
          <span style="color:#6f42c1">--- <code>skos:related</code></span>
          <span style="color:#c96a00">&mdash; <code>oe:combinesConcept</code></span>
        </div>
      </div>
      <div class="vtree-side" id="vt-side">
        <h3>Tree Node Inspector</h3>
        <p style="color:var(--muted)">Click any Macro-Sector, Commodity Group, Substance Group, or leaf heading in the visual tree to inspect its definition, synonyms, botanical taxa, and cross-links.</p>
        <p style="color:var(--muted)">Tip: try typing <strong>rubber</strong>, <strong>tea</strong>, or <strong>tallow</strong> in the search box above to auto-expand matching branches and see <code>skos:related</code> / <code>oe:combinesConcept</code> arcs light up.</p>
      </div>
    </div>
  </div>

  <!-- TAB 2: HIERARCHY -->
  <div id="tab-hierarchy" class="panel">
    <div class="card" style="margin-bottom:14px;">
      <strong>4-Tier SKOS Hierarchy Structure:</strong> <code>htc:scheme</code> → <strong>9 Macro-Sectors</strong> (<code>skos:hasTopConcept</code>) → <strong>44 Mid-Level Commodity Groups</strong> (e.g., <em>Stimulant Beverages &amp; Infusions</em> uniting Tea, Coffee &amp; Cocoa; <em>Latexes &amp; Elastic Gums</em> uniting Caoutchouc, India Rubber &amp; Gutta Percha) → <strong>{len(sub_ids)} Substance Groups</strong> (one per distinct substance within a group; their labels never duplicate a customs heading's label, so every <code>skos:prefLabel</code> in the scheme is unique) → <strong>2,066 Verbatim Customs Headings</strong> (0 orphan concepts). Click any leaf chip to inspect it.
    </div>
    <div id="tree-root"></div>
  </div>

  <!-- TAB 2B: INDUSTRIES / END-USE NETWORK -->
  <div id="tab-industries" class="panel">
    <div class="card" style="margin-bottom:14px;">
      <strong>18-Industry Primary-Source End-Use Network (<code>oe:usedInIndustry</code> / <code>oe:usesCommodityInput</code>):</strong>
      Every commodity link below is mined from the <strong>full text of 6 19th-century commercial &amp; manufacturing books</strong> (6,648 pages across Ure 1840, Simmonds 1854 &amp; 1892, McCulloch 1880, Mortimer 1823, and Watt 1908) — uniting <strong>Layer-1 customs-enumerated commodities</strong> with <strong>Document-Attested minor inputs (<code>htc:doc_*</code>)</strong> without altering the 4-tier material taxonomy. Links are keyword-mined and then hand-reviewed in part: the sentence counts below are <strong>keyword-matched sentences</strong>, of which up to three per link are quoted verbatim with a citation. Links resting on a single quote are candidates, not findings (see <code>review_status</code> in the downloadable links file). Select any industry pill below or search across all 18 industries.
    </div>
    <div class="controls" style="margin-bottom:10px">
      <input type="text" id="ind-q" placeholder="Filter inputs or search across all 18 industries (e.g. 'palm oil', 'cochineal', 'shellac', 'quicksilver')..." oninput="renderIndustries()">
      <button onclick="document.getElementById('ind-q').value='';renderIndustries()">Clear Search</button>
    </div>
    <div class="controls" id="ind-buttons" style="gap:6px"></div>
    <div id="ind-content"></div>
  </div>

  <!-- TAB 3: PLACES -->
  <div id="tab-places" class="panel">
    <div class="kpis" id="place-kpis"></div>
    <div class="controls">
      <input type="text" id="pq" placeholder="Search printed place, Canadian port, QID, label..." oninput="renderPlaces()">
      <select id="f-pk" onchange="renderPlaces()">
        <option value="">All Categories</option>
        <option value="global_place">Global Places &amp; Polities</option>
        <option value="canadian_port">Canadian Customs Ports</option>
        <option value="compound">Multi-Place Compounds</option>
        <option value="aggregate">Non-Geo Aggregates</option>
        <option value="unmatched">Unmatched Queue</option>
      </select>
    </div>
    <table>
      <thead>
        <tr>
          <th>Printed Place Name</th>
          <th style="width:80px;text-align:right">Mentions</th>
          <th style="width:130px">Category</th>
          <th style="width:140px">Wikidata QID(s)</th>
          <th>Resolved Label</th>
          <th style="width:120px">Years</th>
          <th style="width:200px">Authority</th>
        </tr>
      </thead>
      <tbody id="ptbody"></tbody>
    </table>
  </div>

    <div id="lm-tip" style="position:fixed;display:none;pointer-events:none;z-index:2000;background:var(--surface);border:1px solid var(--border);border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,0.18);padding:6px 9px;font-size:0.8rem;max-width:300px"></div>
  <!-- TAB: MAP OF LEDGER ORIGINS -->
  <div id="tab-map" class="panel">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px 16px;margin-bottom:10px;font-size:0.9rem;line-height:1.5">
      <strong>Where Britain's imports came from, and what they were, {led_span}.</strong>
      The map shows the countries and places the customs ledgers (CUST 4) enter goods under; the treemap shows the commodities, grouped by sector.
      The two are linked: click a place to see what came from it, or click a commodity to see where it came from.
      {map_stats["placed"]:,} of {map_stats["lines"]:,} ledger lines ({(100 * map_stats["placed"] / map_stats["lines"]) if map_stats["lines"] else 0:.0f}%) are on the map.
      The ledgers were read by a language model, and the links to places and commodities are not yet reviewed by hand. The base map shows present-day borders.
    </div>
    <div class="controls" style="align-items:center;flex-wrap:wrap">
      <label for="map-year" style="font-size:0.88rem"><strong>Year</strong></label>
      <select id="map-year" onchange="mapState.year = this.value; drawLinked()"></select>
      <label for="map-measure" style="font-size:0.88rem"><strong>Size by</strong></label>
      <select id="map-measure" onchange="mapState.measure = this.value; drawLinked()">
        <option value="v">Value (£)</option>
        <option value="n">Ledger lines</option>
      </select>
      <label for="ot-scale" style="font-size:0.88rem"><strong>Chart over time</strong></label>
      <select id="ot-scale" onchange="otScale = this.value; drawOverTime()">
        <option value="share">Share of each year</option>
        <option value="amount">Amount</option>
      </select>
      <select id="ot-measure" aria-label="Measure for the chart over time" onchange="otMeasure = this.value; drawOverTime()">
        <option value="q">Quantity</option>
        <option value="v">Value (£)</option>
        <option value="n">Ledger lines</option>
      </select>
      <select id="ot-unit" aria-label="Unit of quantity for the chart over time" onchange="otUnit = this.value; drawOverTime()" style="display:none"></select>
      <select id="ot-level" aria-label="Commodity level for the chart over time" onchange="otLevel = this.value; drawOverTime()">
        <option value="sub">All headings for the substance</option>
        <option value="heading">The chosen heading only</option>
      </select>
      <select id="ot-join" aria-label="Places in the chart over time" onchange="otJoin = this.value === 'join'; drawOverTime()">
        <option value="join">Places joined by present-day country</option>
        <option value="print">Places as printed</option>
      </select>
      <span id="map-selection" style="font-size:0.88rem"></span>
    </div>
    <div id="map-note" style="font-size:0.82rem;color:var(--muted);margin:-4px 0 8px 2px"></div>
    <div id="sp-bar" style="display:none;font-size:0.82rem;color:var(--ink);margin:-2px 0 8px 2px;line-height:1.5"></div>
    <div class="lm-grid">
      <div id="map" style="height:560px;border:1px solid var(--border);border-radius:8px;background:var(--soft)"></div>
      <div>
        <div id="tm-title" style="font-size:1rem;color:var(--accent);margin-bottom:4px"></div>
        <div id="tm" style="position:relative;height:420px;border:1px solid var(--border);border-radius:8px;background:var(--surface);overflow:hidden"></div>
        <div id="tm-legend" style="display:flex;flex-wrap:wrap;gap:4px 12px;font-size:0.76rem;color:var(--muted);margin:6px 0 0 2px"></div>
      </div>
    </div>
    <div style="margin-top:14px;background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px 12px 8px 12px">
      <div id="ot-title" style="font-size:1rem;color:var(--accent)"></div>
      <div id="ot-sub" style="font-size:0.8rem;color:var(--muted);margin:2px 0 6px 0"></div>
      <div id="ot-legend" style="display:flex;flex-wrap:wrap;gap:4px 14px;font-size:0.78rem;color:var(--ink);margin:0 0 6px 0"></div>
      <div id="ot-chart" style="position:relative;height:300px"></div>
      <details style="margin-top:6px;font-size:0.82rem"><summary style="cursor:pointer;color:var(--accent)">The figures as a table</summary>
        <div style="overflow-x:auto"><table id="ot-table" style="font-size:0.78rem"></table></div></details>
    </div>
    <h3 id="lm-table-title" style="color:var(--accent);margin:14px 0 6px 0"></h3>
    <table>
      <thead id="lm-thead"></thead>
      <tbody id="lm-tbody"></tbody>
    </table>
    <div id="sp-section" style="display:none">
      <h3 id="sp-title" style="color:var(--accent);margin:14px 0 2px 0"></h3>
      <div style="font-size:0.82rem;color:var(--muted);margin:0 0 6px 0">Each country or region the ledger enters the goods under,
        and the ports in it that G. D. Urquhart's <em>Dues and Charges on Shipping</em> (1910) lists as exporting them. Urquhart wrote
        eleven years after the ledger and gives no quantities: this is evidence that a port handled the goods, not a record that the
        goods came through it. In bold, ports whose list names the commodity; in plain type, ports that name its class or related
        goods; in grey, weak matches. <a href="{REPO_URL}/blob/main/layer2_llm/urquhart_1910/README.md#supplying-ports-the-1899-cust-4-ledger-and-urquhart">How the link is made</a> ·
        <a href="{UQ_URL}/cust4_1899_flows.tsv">flows (TSV)</a> · <a href="{UQ_URL}/cust4_1899_supplying_ports.tsv">ports of each flow (TSV)</a></div>
      <table>
        <thead><tr><th>Ledger origin</th><th style="text-align:right">Value (£)</th><th style="text-align:right">Share</th><th>Ports listing the goods (Urquhart 1910)</th></tr></thead>
        <tbody id="sp-tbody"></tbody>
      </table>
    </div>
  </div>

  <!-- TAB: TIMBER TRADES JOURNAL -->
  <div id="tab-timber" class="panel">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px 16px;margin-bottom:10px;font-size:0.9rem;line-height:1.5">
      <strong>Timber cargoes arriving at British and Irish ports, 1874–1900, port by port.</strong>
      From the weekly import lists of the <em>Timber Trades Journal</em>: {ttj_stats["shipments"]:,} shipments between {ttj_stats["ports"]} ports.
      Click a port to see where its cargoes went or came from and what they were; click a product in the treemap to see the ports that shipped and received it.
      <strong>Figures are numbers of shipments, not quantities</strong>: the quantities in the lists could not be read reliably.
      Coverage is mostly odd years, because the volumes were photographed every other year. The lists were read by a language model and parsed by rule;
      ports and products were right about 95% of the time against a hand transcription.
      <a href="{REPO_URL}/blob/main/layer2_llm/ttj/README.md">About this layer</a> ·
      <a href="{REPO_URL}/raw/main/layer2_llm/ttj/ttj_routes.tsv">routes (TSV)</a> ·
      <a href="{REPO_URL}/raw/main/layer2_llm/ttj/ttj_port_commodity.tsv">ports by product (TSV)</a> ·
      <a href="{REPO_URL}/raw/main/ports/port_gazetteer.tsv">port gazetteer (TSV)</a>
    </div>
    <div class="controls" style="align-items:center;flex-wrap:wrap">
      <label for="tt-year" style="font-size:0.88rem"><strong>Year</strong></label>
      <select id="tt-year" onchange="ttState.year = this.value; drawTimber()"></select>
      <span style="font-size:0.82rem;color:var(--muted)">
        <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#2a78d6;vertical-align:-1px"></span> port of loading
        <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#eb6834;vertical-align:-1px;margin-left:8px"></span> British or Irish port of arrival
      </span>
      <span id="tt-selection" style="font-size:0.88rem"></span>
    </div>
    <div id="tt-note" style="font-size:0.82rem;color:var(--muted);margin:-4px 0 8px 2px"></div>
    <div class="lm-grid">
      <div id="tt-map" style="height:560px;border:1px solid var(--border);border-radius:8px;background:var(--soft)"></div>
      <div>
        <div id="tt-tm-title" style="font-size:1rem;color:var(--accent);margin-bottom:4px"></div>
        <div id="tt-tm" style="position:relative;height:420px;border:1px solid var(--border);border-radius:8px;background:var(--surface);overflow:hidden"></div>
      </div>
    </div>
    <h3 id="tt-table-title" style="color:var(--accent);margin:14px 0 6px 0"></h3>
    <table>
      <thead id="tt-thead"></thead>
      <tbody id="tt-tbody"></tbody>
    </table>
  </div>

  <!-- TAB: PORT GAZETTEER -->
  <div id="tab-ports" class="panel">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px 16px;margin-bottom:10px;font-size:0.9rem;line-height:1.5">
      <strong>Ports, and when a source shows them in use.</strong>
      {port_stats["ports"]:,} ports named in seven sources; the {port_stats["mapped"]:,} with a known position are on the map.
      Ship logbooks (CLIWOC) name a port as the start or end of a voyage, chiefly 1750–1850; Enslaved.org records slave-trade voyages at a port, 1590s–1860s;
      the <em>Timber Trades Journal</em> lists timber cargoes between ports, 1874–1900; the Canadian trade tables name the customs ports of
      Ontario and Quebec, 1763–1883, some of them lake, river or border posts; Urquhart's <em>Dues and Charges on Shipping in Foreign and
      Colonial Ports</em> describes the trading ports of the world outside the United Kingdom as they stood in 1910 (read by machine, not checked by hand);
      <em>Lloyd's Register of British and Foreign Shipping</em> for 1889–90 gives the port where each ship was registered (read by machine, not checked by hand).
      The register prints a port's name and no position, so a port known only from it was placed by its name and the flag of its ships: the port is real, but
      the place on the map may be another of the same name, and such ports are marked "placed by name".
      The <em>Lloyd's Registers</em> of 1830, 1833, 1834 and 1838 name a place as the port a ship belongs to, as its destined voyage and as where it was built.
      This is a provisional machine reading of four volumes: the registers contract most names (Sndrlnd, Liverp'l), and only forms read by a plain rule or a recorded decision are counted.
      A faint dot is a place only Enslaved.org names, from one or two shipping events (Kendal, 1800): it may record where a ship was registered or owned, not a port.
      Click a port that Urquhart (1910) describes to read what the book prints about it: its position, trade, harbour and charges.
      <strong>A date shows the port in use; a missing date shows nothing</strong>: the first four sources each cover one trade, one period and one
      part of the world, so before 1889 Australia, New Zealand, the Pacific, East Asia and the smaller ports of India are thinly covered.
      <a href="{REPO_URL}/blob/main/ports/README.md">About the gazetteer</a> ·
      <a href="{REPO_URL}/raw/main/ports/port_gazetteer.tsv">port gazetteer (TSV)</a>
    </div>
    <div class="controls" style="align-items:center;flex-wrap:wrap">
      <label for="po-period" style="font-size:0.88rem"><strong>In use during</strong></label>
      <select id="po-period" onchange="poState.period = this.value; drawPorts()">
        <option value="">Any date</option><option value="1590-1699">Before 1700</option><option value="1700-1749">1700–1749</option>
        <option value="1750-1799">1750–1799</option><option value="1800-1849">1800–1849</option><option value="1850-1873">1850–1873</option>
        <option value="1874-1900">1874–1900</option><option value="1901-1945">1901–1945</option>
      </select>
      <span style="font-size:0.85rem">
        <label><input type="checkbox" checked onchange="poState.src ^= 2; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#2a78d6;vertical-align:-1px"></span> ship logbooks</label>
        <label style="margin-left:8px"><input type="checkbox" checked onchange="poState.src ^= 4; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#eb6834;vertical-align:-1px"></span> Enslaved.org</label>
        <label style="margin-left:8px"><input type="checkbox" checked onchange="poState.src ^= 1; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#008300;vertical-align:-1px"></span> Timber Trades Journal</label>
        <label style="margin-left:8px"><input type="checkbox" checked onchange="poState.src ^= 8; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#6250d6;vertical-align:-1px"></span> Canadian trade tables</label>
        <label style="margin-left:8px"><input type="checkbox" checked onchange="poState.src ^= 16; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#b8327f;vertical-align:-1px"></span> Urquhart 1910</label>
        <label style="margin-left:8px"><input type="checkbox" checked onchange="poState.src ^= 32; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#8a6a00;vertical-align:-1px"></span> Lloyd's Register 1889–90</label>
        <label style="margin-left:8px"><input type="checkbox" checked onchange="poState.src ^= 64; drawPorts()"> <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#00857a;vertical-align:-1px"></span> Lloyd's Register 1830s (provisional)</label>
        <span style="margin-left:8px;white-space:nowrap" title="Counted among the sources switched on">named by <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#6b7088;vertical-align:-1px"></span> two, <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#3d3d4a;vertical-align:-1px"></span> three, <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:#000000;vertical-align:-1px"></span> four or more of these sources</span>
      </span>
    </div>
    <div id="po-note" style="font-size:0.82rem;color:var(--muted);margin:-4px 0 8px 2px"></div>
    <div class="lm-grid">
      <div id="po-map" style="height:560px;border:1px solid var(--border);border-radius:8px;background:var(--soft)"></div>
      <div>
        <div style="font-size:1rem;color:var(--accent);margin-bottom:4px">Ports on the map, by region</div>
        <table><thead><tr><th>Region</th><th style="text-align:right">Ports</th><th style="text-align:right">Logbooks</th><th style="text-align:right">Enslaved.org</th><th style="text-align:right">Timber</th><th style="text-align:right">Canadian tables</th><th style="text-align:right">Urquhart 1910</th><th style="text-align:right">Lloyd's 1889–90</th><th style="text-align:right">Lloyd's 1830s</th></tr></thead>
        <tbody id="po-regions"></tbody></table>
      </div>
    </div>
    <h3 id="po-table-title" style="color:var(--accent);margin:14px 0 6px 0"></h3>
    <table>
      <thead><tr><th>Port</th><th>Wikidata</th><th>Ship logbooks</th><th>Enslaved.org voyages</th><th>Canadian trade tables</th><th>Urquhart 1910</th><th style="text-align:right">Ships registered 1889–90</th><th style="text-align:right">Lloyd's 1830s: home port · voyage · built</th><th style="text-align:right">Timber shipments 1874–1900</th></tr></thead>
      <tbody id="po-tbody"></tbody>
    </table>
  </div>

  <!-- TAB: ARCHIVE PAGE MENTIONS -->
  <div id="tab-archive" class="panel">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:10px 16px;margin-bottom:10px;font-size:0.9rem;line-height:1.5">
      <strong>What the archives talk about, and where.</strong>
      Letters, reports and ledgers photographed in {arch_stats["collections"]} archival collections, chiefly the economic-botany files of the
      Royal Botanic Gardens, Kew, and timber merchants' records in the Scottish Business Archives, Glasgow.
      <strong>Figures are numbers of pages that name a commodity, not quantities.</strong>
      A place is shown beside a commodity only because the two stand close together on a page: that is nearness, not a statement that the goods
      came from or went to the place. The pages were read by a language model and its lists have not been checked by hand; about two in five
      mentions are linked to a commodity so far. The photographs, transcriptions and page references are not published.
      <a href="{REPO_URL}/blob/main/layer2_llm/archive/README.md">About this layer</a> ·
      <a href="{REPO_URL}/raw/main/layer2_llm/archive/archive_commodity_years.tsv">commodities by year (TSV)</a> ·
      <a href="{REPO_URL}/raw/main/layer2_llm/archive/archive_commodity_places.tsv">commodities and places (TSV)</a>
    </div>
    <div class="controls" style="align-items:center;flex-wrap:wrap">
      <label for="ar-coll" style="font-size:0.88rem"><strong>Collection</strong></label>
      <select id="ar-coll" onchange="arState.coll = this.value; drawArchive()"></select>
      <label for="ar-dec" style="font-size:0.88rem"><strong>Decade</strong></label>
      <select id="ar-dec" onchange="arState.dec = this.value; drawArchive()"></select>
      <span id="ar-selection" style="font-size:0.88rem"></span>
    </div>
    <div id="ar-note" style="font-size:0.82rem;color:var(--muted);margin:-4px 0 8px 2px"></div>
    <div class="lm-grid">
      <div id="ar-map" style="height:560px;border:1px solid var(--border);border-radius:8px;background:var(--soft)"></div>
      <div>
        <div id="ar-tm-title" style="font-size:1rem;color:var(--accent);margin-bottom:4px"></div>
        <div id="ar-tm" style="position:relative;height:420px;border:1px solid var(--border);border-radius:8px;background:var(--surface);overflow:hidden"></div>
        <div id="ar-legend" style="display:flex;flex-wrap:wrap;gap:4px 12px;font-size:0.76rem;color:var(--muted);margin:6px 0 0 2px"></div>
      </div>
    </div>
    <h3 id="ar-table-title" style="color:var(--accent);margin:14px 0 6px 0"></h3>
    <table>
      <thead id="ar-thead"></thead>
      <tbody id="ar-tbody"></tbody>
    </table>
  </div>

  <!-- TAB: CUST 4 LEDGERS (LAYER 2) -->
  <div id="tab-ledgers" class="panel">
    <div style="background:var(--surface);border:1px solid var(--border);border-radius:8px;padding:12px 16px;margin-bottom:14px;font-size:0.9rem;line-height:1.5">
      <p style="margin:0 0 8px 0"><strong>British import ledgers, The National Archives (Kew), CUST 4.</strong>
      Each ledger lists, country by country, the quantity, value and duty of every commodity imported in one year.
      {led_tot["lines"]:,} ledger lines from {led_tot["parts"]} transcribed parts are published so far, and
      {led_tot["mapped"]:,} of them ({(100 * led_tot["mapped"] / led_tot["lines"]) if led_tot["lines"] else 0:.0f}%) are linked to a concept in this vocabulary.</p>
      <p style="margin:0 0 8px 0"><strong>Read by a language model, not by hand.</strong> The pages were transcribed by Gemini and are published as a
      separate layer (<code>llm_extracted</code>), apart from the hand-transcribed customs data. The links from ledger headings to concepts were
      drafted with Claude and recorded row by row with a reason; they have not yet been reviewed by hand. Every line keeps its heading and
      figures as read and a citation to the ledger. The page images are Crown copyright and are not published here.</p>
      <p style="margin:0">Download:
        <a href="{CUST4_URL}/cust4_observations.tsv.gz">ledger lines (TSV, gzip)</a>,
        <a href="{CUST4_URL}/cust4_headings.tsv">headings and their concepts</a>,
        <a href="{CUST4_URL}/curated_cust4_heading_crosswalk.tsv">curated heading decisions</a>,
        <a href="{CUST4_URL}/cust4_review_queue.tsv">headings still open</a> ·
        <a href="{REPO_URL}/blob/main/layer2_llm/cust4/README.md">how the layer is built</a> ·
        <a href="{REPO_URL}/blob/main/layer2_llm/cust4/CUST4_INGEST_REPORT.md">ingest report</a></p>
    </div>
    <h3 style="color:var(--accent);margin:0 0 6px 0">Coverage by year</h3>
    <table style="margin-bottom:18px">
      <thead><tr><th>Year</th><th>Reference</th><th style="text-align:right">Parts transcribed</th><th style="text-align:right">Ledger lines</th>
        <th style="text-align:right">Linked to a concept</th><th style="text-align:right">Not a commodity</th>
        <th style="text-align:right">New concept needed</th><th style="text-align:right">Not yet linked</th></tr></thead>
      <tbody id="ledger-years"></tbody>
    </table>
    <h3 style="color:var(--accent);margin:0 0 6px 0">Ledger lines by commodity and year</h3>
    <div class="controls">
      <input type="text" id="lq" placeholder="Search commodity or htc number..." oninput="renderLedgers()">
      <span id="ledger-count" style="font-size:0.85rem;color:var(--muted);align-self:center"></span>
    </div>
    <div style="overflow-x:auto">
    <table>
      <thead id="ledger-head"></thead>
      <tbody id="ledger-body"></tbody>
    </table>
    </div>
  </div>
</div>

<script>
const META = {json.dumps(meta_payload, ensure_ascii=False)};
const CONCEPTS = {json.dumps(compact, ensure_ascii=False)};
const PLACES = {json.dumps(compact_places, ensure_ascii=False)};
const END_USES = {json.dumps(end_use_links, ensure_ascii=False)};
const IND_META = {json.dumps(ind_meta, ensure_ascii=False)};
const END_USES_BY_CID = {{}};
for (const eu of END_USES) {{ (END_USES_BY_CID[eu.commodity_id] = END_USES_BY_CID[eu.commodity_id] || []).push(eu); }}
const BY_ID = Object.fromEntries(CONCEPTS.map(c => [c.id, c]));
const LEDGER_YEARS = {json.dumps(led_years, ensure_ascii=False)};
const LEDGER_CONCEPTS = {json.dumps(led_series, ensure_ascii=False)};

const PAGE_SIZE = 75;
let curPage = 1;
let filtered = CONCEPTS;
let expandedId = null;

function esc(s) {{
  return String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}}
function fmt(n) {{ return Number(n || 0).toLocaleString(); }}
function pct(n, d) {{ return d ? ((n / d) * 100).toFixed(1) + '%' : '0%'; }}

function relBadge(rel) {{
  const map = {{
    'skos:exactMatch': ['exactMatch', 'b-exact'],
    'skos:closeMatch': ['closeMatch', 'b-close'],
    'skos:broadMatch': ['broadMatch', 'b-broad'],
    'skos:relatedMatch': ['relatedMatch', 'b-rel'],
    'residual': ['residual', 'b-res'],
    'ungrounded': ['ungrounded', 'b-un'],
    'doc_local': ['doc-attested', 'b-doc'],
  }};
  const [lbl, cls] = map[rel] || [rel, 'b-tag'];
  return `<span class="badge ${{cls}}">${{lbl}}</span>`;
}}

function jumpToConcept(id) {{
  switchTab('concepts', document.getElementById('btn-concepts'));
  clearFilters();
  document.getElementById('q').value = id;
  resetAndRender();
  expandedId = id;
  renderTable();
  window.scrollTo(0, 240);
}}

function initDashboard() {{
  const kpis = [
    [fmt(META.total_concepts) + ' + ' + fmt(META.doc_concepts) + ' + ' + fmt(META.led_concepts), 'Customs + Text-Mining + Ledger Tiers', fmt(META.gazetteer_forms) + ' normalized gazetteer forms'],
    [pct(META.grounded_rows, META.total_comm_rows), 'Layer-1 Wikidata Grounded', fmt(META.grounded_concepts) + ' customs (' + pct(META.grounded_rows + META.residual_rows, META.total_comm_rows) + ' w/ residuals)'],
    [fmt(META.doc_concepts), 'Document-Attested (htc:doc_*)', fmt(META.doc_wd_cnt) + ' WD-grounded · ' + fmt(META.doc_tx_cnt) + ' w/ Linnaean taxa'],
    [fmt(META.def_cnt) + ' / ' + fmt(META.alt_cnt), '19th-c. Defs / altLabels', '6 commercial books + Danika Drugs / 1866'],
    [fmt(META.tax_cnt + META.doc_tx_cnt) + ' / ' + fmt(META.mat_cnt), 'Taxa / Material Links', 'Verified Linnaean oe:sourceTaxon'],
    [pct(META.place_qid_mentions, META.place_total_mentions), 'Places Grounded', pct(META.place_qid_mentions + (META.place_mentions.aggregate||0), META.place_total_mentions) + ' resolved w/ aggregates'],
  ];
  document.getElementById('kpis').innerHTML = kpis.map(([v,l,s]) =>
    `<div class="kpi"><div class="val">${{v}}</div><div class="lbl">${{l}}</div><div class="sub">${{s}}</div></div>`
  ).join('');

  const fSec = document.getElementById('f-sec');
  Object.entries(META.sec_stats).forEach(([k, v]) => {{
    fSec.innerHTML += `<option value="${{k}}">${{esc(v.label)}} (${{v.cnt}})</option>`;
  }});
  const fGrp = document.getElementById('f-grp');
  Object.entries(META.grp_stats).forEach(([k, v]) => {{
    fGrp.innerHTML += `<option value="${{k}}">${{esc(v.label)}} (${{v.cnt}})</option>`;
  }});
  const fLand = document.getElementById('f-land');
  Object.keys(META.land_stats).forEach(k => {{
    fLand.innerHTML += `<option value="${{k}}">${{k}}</option>`;
  }});
  const fState = document.getElementById('f-state');
  Object.entries(META.state_stats).forEach(([k, v]) => {{
    fState.innerHTML += `<option value="${{k}}">${{k}} (${{v}})</option>`;
  }});

  const maxS = Math.max(...Object.values(META.sec_stats).map(x => x.rows));
  document.getElementById('chart-sec').innerHTML = Object.entries(META.sec_stats).map(([k, v]) => `
    <div class="bar-row" onclick="quickFilter('f-sec','${{k}}')">
      <div>${{esc(v.label)}}</div>
      <div class="bar-track"><div class="bar-fill" style="width:${{(v.rows/maxS*100).toFixed(1)}}%"></div></div>
      <div class="bar-val">${{fmt(v.rows)}} (${{pct(v.rows, META.total_comm_rows)}})</div>
    </div>`).join('');

  const maxL = Math.max(...Object.values(META.land_stats));
  document.getElementById('chart-land').innerHTML = Object.entries(META.land_stats).map(([k, v]) => `
    <div class="bar-row" onclick="quickFilter('f-land','${{k}}')">
      <div><code>${{k}}</code></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{(v/maxL*100).toFixed(1)}}%;background:#3b6e52"></div></div>
      <div class="bar-val">${{fmt(v)}} (${{pct(v, META.total_comm_rows)}})</div>
    </div>`).join('');

  const relOrder = ['skos:exactMatch','skos:closeMatch','skos:broadMatch','skos:relatedMatch','residual','ungrounded'];
  const maxR = Math.max(...relOrder.map(k => META.rel_rows[k] || 0));
  document.getElementById('chart-rel').innerHTML = relOrder.map(k => {{
    const r = META.rel_rows[k] || 0, c = META.rel_stats[k] || 0;
    return `<div class="bar-row" onclick="quickFilter('f-rel','${{k}}')">
      <div>${{relBadge(k)}} <span class="mono">(${{c}})</span></div>
      <div class="bar-track"><div class="bar-fill" style="width:${{(r/maxR*100).toFixed(1)}}%;background:#7a4f01"></div></div>
      <div class="bar-val">${{fmt(r)}} (${{pct(r, META.total_comm_rows)}})</div>
    </div>`;
  }}).join('');
}}

function quickFilter(elId, val) {{
  const el = document.getElementById(elId);
  el.value = (el.value === val) ? '' : val;
  resetAndRender();
}}

function clearFilters() {{
  ['q','f-basis','f-sec','f-grp','f-land','f-rel','f-state','f-extra'].forEach(id => document.getElementById(id).value = '');
  resetAndRender();
}}

function resetAndRender() {{
  curPage = 1;
  expandedId = null;
  const q = document.getElementById('q').value.trim().toLowerCase();
  const basis = document.getElementById('f-basis').value;
  const sec = document.getElementById('f-sec').value;
  const grp = document.getElementById('f-grp').value;
  const land = document.getElementById('f-land').value;
  const rel = document.getElementById('f-rel').value;
  const st = document.getElementById('f-state').value;
  const ex = document.getElementById('f-extra').value;

  filtered = CONCEPTS.filter(c => {{
    if (basis && c.basis !== basis) return false;
    if (sec && c.sec !== sec) return false;
    if (grp && c.grp !== grp) return false;
    if (land && c.lb !== land) return false;
    if (rel && c.rel !== rel) return false;
    if (st && c.s !== st) return false;
    if (ex === 'def' && !c.def) return false;
    if (ex === 'alt' && !c.alts.length) return false;
    if (ex === 'relc' && !c.relc.length) return false;
    if (ex === 'comb' && !c.comb.length) return false;
    if (ex === 'taxa' && !c.tx.length) return false;
    if (ex === 'mat' && !c.mat.length) return false;
    if (ex === 'agrovoc' && !c.ag.length) return false;
    if (ex === 'stw' && !c.stw.length) return false;
    if (ex === 'aat' && !c.aat.length) return false;
    if (ex === 'agg' && !c.agg) return false;
    if (q) {{
      const hay = (c.id + ' ' + c.l + ' ' + c.alts.join(' ') + ' ' + c.h + ' ' + c.grpl + ' ' + c.secl + ' ' + c.si + ' ' +
        c.sub + ' ' + c.subl + ' ' + (c.roles||[]).join(' ') + ' ' +
        c.def + ' ' + c.wd.map(x => x.join(' ')).join(' ') + ' ' +
        c.tx.map(x => x.join(' ')).join(' ')).toLowerCase();
      if (!hay.includes(q)) return false;
    }}
    return true;
  }});
  renderTable();
}}

const SITE = {json.dumps(SITE)};
const RECORD_PATHS = {json.dumps(record_paths)};
function recordUrl(id) {{
  return SITE + 'id/' + RECORD_PATHS[id];
}}

function buildTtlSnippet(c) {{
  const concept = id => '<' + recordUrl(id) + '>';
  const term = name => '<' + SITE + 'ontology/' + name + '/#resource>';
  const lines = [
    '@prefix skos: <http://www.w3.org/2004/02/skos/core#> .',
    '@prefix wd: <http://www.wikidata.org/entity/> .',
    '@prefix crm: <http://www.cidoc-crm.org/cidoc-crm/> .',
    '@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .',
    '',
    concept(c.id) + ' a skos:Concept, crm:E55_Type'
  ];
  const properties = [
    '    rdfs:label ' + JSON.stringify(c.l) + '@en',
    '    skos:prefLabel ' + JSON.stringify(c.l) + '@en',
    '    skos:inScheme <' + SITE + 'id/scheme/#resource>',
    '    skos:broader ' + concept(c.br),
    '    ' + term('attestationBasis') + ' ' + JSON.stringify(c.basis === 'doc' ? 'document_attested' : c.basis === 'led' ? 'ledger_attested' : c.basis === 'jnl' ? 'journal_attested' : 'customs_enumerated')
  ];
  for (const [property, value] of [['landBasis', c.lb], ['sitcCode', c.si],
      ...(c.basis === 'customs' ? [['substanceHead', c.h], ['processingState', c.s]] : [])]) {{
    properties.push('    ' + term(property) + ' ' + JSON.stringify(value));
  }}
  for (const [property, values] of [
      [term('dictionarySource'), c.dsrc.map(x => '<' + x[1] + '>')],
      [term('sourceTaxon'), c.tx.map(x => 'wd:' + x[0])],
      [term('madeOfMaterial'), c.mat.map(x => 'wd:' + x[0])],
      [c.agrel, c.ag.map(x => '<http://aims.fao.org/aos/agrovoc/' + x + '>')],
      [c.stwrel, c.stw.map(x => '<http://zbw.eu/stw/descriptor/' + x + '>')],
      [c.aatrel, c.aat.map(x => '<http://vocab.getty.edu/aat/' + x + '>')]]) {{
    if (values.length) properties.push('    ' + property + ' ' + values.join(', '));
  }}
  if (c.alts.length) properties.push('    skos:altLabel ' + c.alts.map(a => JSON.stringify(a) + '@en').join(', '));
  if (c.def) properties.push('    skos:definition ' + JSON.stringify(c.def) + '@en');
  if (c.sn) properties.push('    skos:scopeNote ' + JSON.stringify(c.sn) + '@en');
  if (c.wd.length) properties.push('    ' + c.rel + ' ' + c.wd.map(x => 'wd:' + x[0]).join(', '));
  for (const [property, ids] of [['skos:related', c.relc], [term('combinesConcept'), c.comb],
      [term('materialConcept'), c.matc], [term('sameCommodityAs'), c.same], [term('narrowerKindOf'), c.kindof],
      [term('hasNarrowerKind'), c.kinds], [term('subsumedInCustomsHeading'), c.sub ? [c.sub] : []]]) {{
    if (ids.length) properties.push('    ' + property + ' ' + ids.map(concept).join(', '));
  }}
  return lines.join('\\n') + ' ;\\n' + properties.join(' ;\\n') + ' .';
}}

function renderTable() {{
  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  if (curPage > totalPages) curPage = totalPages;
  const slice = filtered.slice((curPage - 1) * PAGE_SIZE, curPage * PAGE_SIZE);
  const sumRows = filtered.reduce((a, c) => a + c.r, 0);
  document.getElementById('count-info').innerHTML =
    `Showing <strong>${{fmt(filtered.length)}}</strong> concepts (<strong>${{fmt(sumRows)}}</strong> rows, ${{pct(sumRows, META.total_comm_rows)}}) — Page ${{curPage}} of ${{totalPages}}`;

  const htmlRows = [];
  for (const c of slice) {{
    const wdHtml = c.wd.length
      ? `${{relBadge(c.rel)}} ` + c.wd.map(([q, l]) =>
          `<a class="mono" target="_blank" href="https://www.wikidata.org/wiki/${{q}}">${{q}}</a> ${{esc(l)}}`
        ).join(' + ')
      : relBadge(c.rel);

    const lodParts = [];
    if (c.ag.length) lodParts.push(c.ag.map(x => `<a class="badge b-tag" target="_blank" href="http://aims.fao.org/aos/agrovoc/${{x}}">AGROVOC:${{x}}</a>`).join(''));
    if (c.stw.length) lodParts.push(c.stw.map(x => `<a class="badge b-tag" target="_blank" href="http://zbw.eu/stw/descriptor/${{x}}">STW:${{x}}</a>`).join(''));
    if (c.aat.length) lodParts.push(c.aat.map(x => `<a class="badge b-tag" target="_blank" href="http://vocab.getty.edu/aat/${{x}}">AAT:${{x}}</a>`).join(''));
    if (c.tx.length) lodParts.push('<div style="margin-top:3px">' + c.tx.slice(0,3).map(([q, n]) => `<a target="_blank" href="https://www.wikidata.org/wiki/${{q}}"><em>${{esc(n || q)}}</em></a>`).join(', ') + '</div>');
    if (c.comb.length) lodParts.push('<div style="margin-top:2px">' + c.comb.map(id => `<span class="badge b-comb" onclick="event.stopPropagation();jumpToConcept('${{id}}')">combines ${{id}}</span>`).join('') + '</div>');
    if (c.sub) lodParts.push(`<div style="margin-top:2px"><span class="badge b-sub" onclick="event.stopPropagation();jumpToConcept('${{c.sub}}')">subsumed in ${{c.sub}}</span></div>`);
    if (c.relc.length) lodParts.push('<div style="margin-top:2px;font-size:0.74rem;color:#4c267a">related: ' + c.relc.slice(0,3).map(id => `<a href="#" onclick="event.stopPropagation();jumpToConcept('${{id}}');return false;">${{esc((BY_ID[id]||{{}}).l || id)}}</a>`).join(', ') + (c.relc.length > 3 ? ` +${{c.relc.length - 3}}` : '') + '</div>');

    const altHtml = c.alts.length
      ? '<div style="margin-top:3px">' + c.alts.map(a => `<span class="badge b-alt">${{esc(a)}}</span>`).join('') + '</div>'
      : '';

    htmlRows.push(`
      <tr class="data-row" onclick="toggleDetail('${{c.id}}')">
        <td class="mono"><a href="${{recordUrl(c.id)}}" onclick="event.stopPropagation()">${{esc(c.id)}}</a></td>
        <td>
          <strong>${{esc(c.l)}}</strong>
          ${{c.basis === 'doc' ? ' <span class="badge b-doc" title="Document-attested minor 19th-c. commodity for text mining">Doc-Attested</span>' : c.basis === 'led' ? ' <span class="badge b-doc" title="Entered under its own heading in a trade ledger (CUST 4 or the Ceylon Blue Books), read from the page images">Ledger-Attested</span>' : c.basis === 'jnl' ? ' <span class="badge b-doc" title="Named in a journal (The Tropical Agriculturist, The Economist or the Board of Trade Journal); under no heading of its own in the ledgers read so far">Journal-Attested</span>' : ''}}
          ${{c.agg ? ' <span class="badge b-agg">Aggregate</span>' : ''}}
          ${{c.def ? ' <span class="badge b-tag" title="Has 19th-century dictionary definition">19c def</span>' : ''}}
          ${{altHtml}}
          <div style="font-size:0.75rem;color:var(--muted)">${{c.basis === 'doc' ? ('roles: ' + esc((c.roles||[]).join(', ') || 'minor commodity')) : (c.basis === 'led' || c.basis === 'jnl') ? esc((c.ser || []).join('; ')) : ('head: ' + esc(c.h))}}</div>
        </td>
        <td style="text-align:right;font-variant-numeric:tabular-nums">${{c.basis === 'doc' ? '<span style="color:#0c6356;font-size:0.74rem">doc</span>' : c.basis === 'led' ? '<span style="color:#0c6356;font-size:0.74rem">ledger</span>' : c.basis === 'jnl' ? '<span style="color:#0c6356;font-size:0.74rem">journal</span>' : fmt(c.r)}}</td>
        <td>
          <div style="font-weight:600;font-size:0.8rem">${{esc(c.grpl)}}</div>
          <div style="font-size:0.74rem;color:var(--muted)">${{esc(c.secl)}}</div>
          <span class="badge b-tag">${{c.lb}}</span>
        </td>
        <td><span class="badge b-tag">${{c.s}}</span><div class="mono" style="margin-top:2px;color:var(--muted)">${{c.si.replace('SITC4_','SITC ')}}</div></td>
        <td>${{wdHtml}}${{c.wdesc ? `<div style="font-size:0.74rem;color:var(--muted);margin-top:2px">${{esc(c.wdesc.slice(0,95))}}</div>` : ''}}</td>
        <td>${{lodParts.join(' ')}}</td>
      </tr>
    `);

    if (expandedId === c.id) {{
      const defBlock = c.def
        ? `<div class="def-quote"><strong>19th-Century Commercial Definition:</strong> ${{esc(c.def)}}</div>`
        : '';
      const snBlock = c.sn
        ? `<div class="def-quote" style="border-left-color:var(--accent);background:var(--accent-soft)"><strong>Historical Scope Note (<code>skos:scopeNote</code>):</strong> ${{esc(c.sn)}}</div>`
        : '';
      const dsrcHtml = c.dsrc.length
        ? c.dsrc.map(([cit, uri]) => `<div><a target="_blank" href="${{esc(uri)}}">${{esc(cit)}} ↗</a></div>`).join('')
        : 'none matched';
      const relChips = c.relc.length
        ? c.relc.map(id => `<span class="badge b-link" onclick="jumpToConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l || '')}}</span>`).join('')
        : 'none';
      const combChips = c.comb.length
        ? c.comb.map(id => `<span class="badge b-comb" onclick="jumpToConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l || '')}}</span>`).join('')
        : 'none';
      const linkChips = ids => ids.map(id => `<span class="badge b-comb" onclick="jumpToConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l || '')}}</span>`).join('');
      const kinBlock = (c.same.length ? `<div style="margin-top:4px"><strong>Same commodity under another heading (<code>oe:sameCommodityAs</code>):</strong> ${{linkChips(c.same)}}</div>` : '')
        + (c.kindof.length ? `<div style="margin-top:4px"><strong>A grade or sort of (<code>oe:narrowerKindOf</code>):</strong> ${{linkChips(c.kindof)}}</div>` : '')
        + (c.kinds.length ? `<div style="margin-top:4px"><strong>Grades and sorts within it (<code>oe:hasNarrowerKind</code>):</strong> ${{linkChips(c.kinds)}}</div>` : '');
      const matcChips = c.matc.length
        ? c.matc.map(id => `<span class="badge b-comb" onclick="jumpToConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l || '')}}</span>`).join('')
        : 'none';
      const indChips = (END_USES_BY_CID[c.id] || []).length
        ? (END_USES_BY_CID[c.id] || []).map(eu => `<span class="badge b-doc" style="cursor:pointer;margin-right:4px" onclick="switchTab('industries',document.getElementById('btn-industries'));selectIndustry('${{eu.industry_id}}')">${{esc(eu.industry_label)}} (${{eu.production_role.replace(/_/g,' ')}})</span>`).join('')
        : '';

      htmlRows.push(`
        <tr class="detail-row"><td colspan="7">
          ${{snBlock}}
          ${{defBlock}}
          <div class="detail-grid">
            <div class="detail-box">
              <h4>4-Tier Ontology &amp; Semantic Links</h4>
              <div><strong>Sector:</strong> ${{esc(c.secl)}} (<code>${{c.sec}}</code>)</div>
              <div><strong>Group:</strong> ${{esc(c.grpl)}} (<code>${{c.grp}}</code>)</div>
              <div><strong>Direct Broader:</strong> <code>${{c.br}}</code></div>
              ${{c.sub ? `<div style="margin-top:4px"><strong>Subsumed in Customs Catch-All:</strong> <span class="badge b-sub" onclick="jumpToConcept('${{c.sub}}')">${{c.sub}} ${{esc(c.subl)}}</span></div>` : ''}}
              <div style="margin-top:4px"><strong>Base Material (<code>oe:materialConcept</code>):</strong> ${{matcChips}}</div>
              <div style="margin-top:4px"><strong>Combines (<code>oe:combinesConcept</code>):</strong> ${{combChips}}</div>
              <div style="margin-top:4px"><strong>Related (<code>skos:related</code>):</strong> ${{relChips}}</div>
              ${{kinBlock}}
              ${{indChips ? `<div style="margin-top:6px"><strong>Industrial End-Uses (<code>oe:usedInIndustry</code>; products <code>oe:madeByIndustry</code>):</strong> ${{indChips}}</div>` : ''}}
            </div>
            <div class="detail-box">
              <h4>Archival Provenance &amp; Dictionary Sources</h4>
              <div><strong>Years:</strong> ${{c.basis === 'doc' ? 'not in the ledgers (dated by its dictionary source)' : c.basis === 'led' ? 'see the ledger layers for the years it is entered' : c.basis === 'jnl' ? 'named in ' + esc((c.ser || []).join(' and ')) : (c.y0 || '?') + '–' + (c.y1 || '?')}}</div>
              <div><strong>Series:</strong> ${{esc(c.ser.join('; ') || 'n/a')}}</div>
              <div><strong>Theodoridis Bucket:</strong> <code>${{c.th}}</code></div>
              ${{c.b1866 ? `<div><strong>1866 SKOS Broader:</strong> <code>htc1866:${{esc(c.b1866)}}</code></div>` : ''}}
              <div style="margin-top:4px"><strong>Dictionary Sources:</strong> ${{dsrcHtml}}</div>
            </div>
            <div class="detail-box">
              <h4>Mapping Audit &amp; Taxa / Materials</h4>
              <div><strong>Rule:</strong> <code>${{esc(c.rule || 'none')}}</code> ${{c.via ? `(via "${{esc(c.via)}}")` : ''}}</div>
              <div><strong>Source Taxa:</strong> ${{c.tx.length ? c.tx.map(([q,n,col,r]) => `<em>${{esc(n)}}</em> (<a target="_blank" href="https://www.wikidata.org/wiki/${{q}}">${{q}}</a>${{col ? ', CoL:'+col : ''}})`).join('; ') : 'none'}}</div>
              <div><strong>Made Of Material:</strong> ${{c.mat.length ? c.mat.map(([q,l]) => `${{esc(l)}} (${{q}})`).join(', ') : 'none'}}</div>
            </div>
          </div>
          <pre class="ttl">${{esc(buildTtlSnippet(c))}}</pre>
        </td></tr>
      `);
    }}
  }}
  document.getElementById('tbody').innerHTML = htmlRows.join('');
  document.getElementById('pager').innerHTML = `
    <button ${{curPage<=1?'disabled':''}} onclick="goPage(1)">« First</button>
    <button ${{curPage<=1?'disabled':''}} onclick="goPage(${{curPage-1}})">‹ Prev</button>
    <span>Page ${{curPage}} / ${{totalPages}}</span>
    <button ${{curPage>=totalPages?'disabled':''}} onclick="goPage(${{curPage+1}})">Next ›</button>
    <button ${{curPage>=totalPages?'disabled':''}} onclick="goPage(${{totalPages}})">Last »</button>
  `;
}}

function toggleDetail(id) {{ expandedId = (expandedId === id ? null : id); renderTable(); }}
function goPage(p) {{ curPage = p; expandedId = null; renderTable(); window.scrollTo(0, 240); }}

let treeBuilt = false;
function buildTree() {{
  if (treeBuilt) return;
  treeBuilt = true;
  const bySecGrp = {{}};
  for (const c of CONCEPTS) {{
    bySecGrp[c.sec] = bySecGrp[c.sec] || {{}};
    (bySecGrp[c.sec][c.grp] = bySecGrp[c.sec][c.grp] || []).push(c);
  }}
  const parts = [];
  for (const [secId, sstat] of Object.entries(META.sec_stats)) {{
    const grpMap = bySecGrp[secId] || {{}};
    const grpEntries = Object.entries(grpMap).sort((a,b) =>
      b[1].reduce((s,x)=>s+x.r,0) - a[1].reduce((s,x)=>s+x.r,0)
    );
    let grpHtml = '';
    for (const [grpId, list] of grpEntries) {{
      const gRows = list.reduce((s,x)=>s+x.r,0);
      const byBr = {{}};
      for (const c of list) {{
        const k = c.br === grpId ? '__direct__' : c.br;
        (byBr[k] = byBr[k] || []).push(c);
      }}
      let subHtml = '';
      const subEntries = Object.entries(byBr).filter(([k]) => k !== '__direct__')
        .sort((a,b) => b[1].reduce((s,x)=>s+x.r,0) - a[1].reduce((s,x)=>s+x.r,0));
      for (const [subId, mems] of subEntries) {{
        const mRows = mems.reduce((s,x)=>s+x.r,0);
        const subLbl = mems[0].h + ' (substance group)';
        subHtml += `<details class="tree-sub"><summary>${{esc(subLbl)}} <span class="mono">(${{mems.length}} headings · ${{fmt(mRows)}} rows)</span></summary><div class="leaf-list">` +
          mems.map(x => `<span class="leaf-chip" onclick="jumpToConcept('${{x.id}}')"><span class="mono">${{x.id}}</span> ${{esc(x.l)}} (${{fmt(x.r)}}) ${{relBadge(x.rel)}}</span>`).join('') +
          `</div></details>`;
      }}
      const directs = byBr['__direct__'] || [];
      if (directs.length) {{
        subHtml += `<details class="tree-sub"><summary>Direct headings <span class="mono">(${{directs.length}} headings)</span></summary><div class="leaf-list">` +
          directs.slice(0, 140).map(x => `<span class="leaf-chip" onclick="jumpToConcept('${{x.id}}')"><span class="mono">${{x.id}}</span> ${{esc(x.l)}} (${{fmt(x.r)}}) ${{relBadge(x.rel)}}</span>`).join('') +
          (directs.length > 140 ? `<span class="leaf-chip">… +${{directs.length - 140}} more (use Browser tab)</span>` : '') +
          `</div></details>`;
      }}
      grpHtml += `<details class="tree-grp"><summary>${{esc(META.grp_stats[grpId].label)}} <span class="mono">(${{list.length}} concepts · ${{fmt(gRows)}} rows)</span></summary>${{subHtml}}</details>`;
    }}
    parts.push(`<details class="tree-sec"><summary>${{esc(sstat.label)}} <span class="mono">(${{sstat.cnt}} concepts · ${{fmt(sstat.rows)}} rows · ${{grpEntries.length}} groups)</span></summary>${{grpHtml}}</details>`);
  }}
  document.getElementById('tree-root').innerHTML = parts.join('');
}}

let placesBuilt = false;
function renderPlaces() {{
  if (!placesBuilt) {{
    placesBuilt = true;
    const pk = [
      [fmt(PLACES.length), 'Unique Printed Places', fmt(META.place_total_mentions) + ' total mentions'],
      [pct(META.place_qid_mentions, META.place_total_mentions), 'Grounded to QID(s)', fmt(META.place_qid_mentions) + ' mentions'],
      [fmt(META.place_stats.canadian_port || 0), 'Canadian Customs Ports', fmt(META.place_mentions.canadian_port || 0) + ' mentions (Canada KG + WD)'],
      [fmt(META.polity_pairs), 'Empire IN_POLITY Pairs', 'Year-aware lineage links'],
    ];
    document.getElementById('place-kpis').innerHTML = pk.map(([v,l,s]) =>
      `<div class="kpi"><div class="val">${{v}}</div><div class="lbl">${{l}}</div><div class="sub">${{s}}</div></div>`
    ).join('');
  }}
  const q = document.getElementById('pq').value.trim().toLowerCase();
  const fk = document.getElementById('f-pk').value;
  const rows = PLACES.filter(p => {{
    if (fk && p.k !== fk) return false;
    if (q && !(p.n + ' ' + p.q + ' ' + p.lbl + ' ' + p.src).toLowerCase().includes(q)) return false;
    return true;
  }});
  document.getElementById('ptbody').innerHTML = rows.map(p => {{
    const qHtml = p.q ? p.q.split('+').map(q => `<a class="mono" target="_blank" href="https://www.wikidata.org/wiki/${{q}}">${{q}}</a>`).join(' + ') : '—';
    return `<tr>
      <td><strong>${{esc(p.n)}}</strong></td>
      <td style="text-align:right;font-variant-numeric:tabular-nums">${{fmt(p.r)}}</td>
      <td><span class="badge b-tag">${{p.k}}</span></td>
      <td>${{qHtml}}</td>
      <td>${{esc(p.lbl || '—')}}</td>
      <td class="mono">${{p.ys && p.ys.length ? p.ys[0] + '–' + p.ys[1] : '—'}}</td>
      <td class="mono" style="color:var(--muted)">${{esc(p.src || '—')}}</td>
    </tr>`;
  }}).join('');
}}

// =========================================================================
// INTERACTIVE PURE-SVG VISUAL TREE (ZERO EXTERNAL DEPENDENCIES)
// =========================================================================
const SEC_COLORS = {{
  'htc:sec_food_and_drink': '#1d4e6b',
  'htc:sec_minerals_metals_manufactures': '#5c6672',
  'htc:sec_forestry_timber': '#2f6b48',
  'htc:sec_hides_skins_tanning': '#8c4a27',
  'htc:sec_fibres_textiles': '#6f42c1',
  'htc:sec_botanicals_dyes_chemicals': '#b5651d',
  'htc:sec_livestock_fodder': '#a34832',
  'htc:sec_oils_fats_waxes': '#a87d1a',
  'htc:sec_unclassified_residuals': '#7a828a',
}};
const REL_COLORS = {{
  'skos:exactMatch': '#146c43',
  'skos:closeMatch': '#0d5c75',
  'skos:broadMatch': '#b57614',
  'skos:relatedMatch': '#6f42c1',
  'residual': '#7a828a',
  'ungrounded': '#b02a37',
  'doc_local': '#0c6356',
}};

let vtRoot = null;
let vtNodeMap = {{}};
let vtBuilt = false;
let vtPanZoomInit = false;
let vtSelectedId = null;
let vtMatchIds = new Set();
let vtPathIds = new Set();
let vtTx = 28, vtTy = 24, vtScale = 0.85;
let vtBounds = {{ w: 1000, h: 700 }};

function rebuildVTree() {{
  vtBuilt = false;
  vtNodeMap = {{}};
  vtMatchIds.clear();
  vtPathIds.clear();
  buildVTreeData();
  const q = document.getElementById('vt-q').value;
  if (q && q.trim()) vtreeSearch(q);
}}

function buildVTreeData() {{
  if (vtBuilt) return;
  vtBuilt = true;
  const incDoc = document.getElementById('vt-doc') ? document.getElementById('vt-doc').checked : true;

  const bySecGrp = {{}};
  for (const c of CONCEPTS) {{
    if (!incDoc && c.basis !== 'customs') continue;
    bySecGrp[c.sec] = bySecGrp[c.sec] || {{}};
    (bySecGrp[c.sec][c.grp] = bySecGrp[c.sec][c.grp] || []).push(c);
  }}

  const root = {{
    id: 'htc:scheme', label: 'htc:scheme (Archival Trade SKOS)', kind: 'root',
    rows: META.total_comm_rows, count: META.total_concepts + (incDoc ? META.doc_concepts + META.led_concepts : 0), sector: '',
    expanded: true, children: [], parent: null
  }};
  vtNodeMap[root.id] = root;

  for (const [secId, sstat] of Object.entries(META.sec_stats)) {{
    const secNode = {{
      id: secId, label: sstat.label, kind: 'sector',
      rows: sstat.rows, count: sstat.cnt + (incDoc ? (sstat.doc_cnt || 0) : 0), sector: secId,
      expanded: true, children: [], parent: root
    }};
    vtNodeMap[secId] = secNode;
    root.children.push(secNode);

    const grpMap = bySecGrp[secId] || {{}};
    const grpEntries = Object.entries(grpMap).sort((a,b) =>
      b[1].reduce((s,x)=>s+x.r,0) - a[1].reduce((s,x)=>s+x.r,0)
    );
    for (const [grpId, list] of grpEntries) {{
      const gRows = list.reduce((s,x)=>s+x.r,0);
      const grpNode = {{
        id: grpId, label: META.grp_stats[grpId].label, kind: 'group',
        rows: gRows, count: list.length, sector: secId,
        expanded: false, children: [], parent: secNode
      }};
      vtNodeMap[grpId] = grpNode;
      secNode.children.push(grpNode);

      const byBr = {{}};
      for (const c of list) {{
        const k = c.br === grpId ? '__direct__' : c.br;
        (byBr[k] = byBr[k] || []).push(c);
      }}
      const subEntries = Object.entries(byBr).filter(([k]) => k !== '__direct__')
        .sort((a,b) => b[1].reduce((s,x)=>s+x.r,0) - a[1].reduce((s,x)=>s+x.r,0));
      for (const [subId, mems] of subEntries) {{
        const mRows = mems.reduce((s,x)=>s+x.r,0);
        const subNode = {{
          id: subId, label: mems[0].h + ' (' + mems.length + ')', kind: 'subgroup',
          rows: mRows, count: mems.length, sector: secId,
          expanded: false, children: [], parent: grpNode
        }};
        vtNodeMap[subId] = subNode;
        grpNode.children.push(subNode);
        for (const c of mems.sort((a,b) => b.r - a.r)) {{
          const leaf = {{
            id: c.id, label: c.l, kind: 'concept',
            rows: c.r, count: 1, sector: secId, concept: c,
            expanded: false, children: [], parent: subNode
          }};
          vtNodeMap[c.id] = leaf;
          subNode.children.push(leaf);
        }}
      }}
      const directs = (byBr['__direct__'] || []).sort((a,b) => b.r - a.r);
      for (const c of directs) {{
        const leaf = {{
          id: c.id, label: c.l, kind: 'concept',
          rows: c.r, count: 1, sector: secId, concept: c,
          expanded: false, children: [], parent: grpNode
        }};
        vtNodeMap[c.id] = leaf;
        grpNode.children.push(leaf);
      }}
    }}
  }}
  vtRoot = root;
  if (!vtPanZoomInit) {{ initVTreePanZoom(); vtPanZoomInit = true; }}
  renderVTree();
  vtreeFit();
}}

function initVTreePanZoom() {{
  const stage = document.getElementById('vt-stage');
  let dragging = false, sx = 0, sy = 0, ox = 0, oy = 0;
  stage.addEventListener('mousedown', e => {{
    if (e.target.closest('.vtree-node')) return;
    dragging = true; sx = e.clientX; sy = e.clientY; ox = vtTx; oy = vtTy;
    stage.classList.add('dragging');
  }});
  window.addEventListener('mousemove', e => {{
    if (!dragging) return;
    vtTx = ox + (e.clientX - sx);
    vtTy = oy + (e.clientY - sy);
    applyVTreeTransform();
  }});
  window.addEventListener('mouseup', () => {{
    dragging = false; stage.classList.remove('dragging');
  }});
  stage.addEventListener('wheel', e => {{
    e.preventDefault();
    const rect = stage.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const factor = e.deltaY < 0 ? 1.15 : 0.87;
    const ns = Math.max(0.15, Math.min(3.0, vtScale * factor));
    vtTx = mx - (mx - vtTx) * (ns / vtScale);
    vtTy = my - (my - vtTy) * (ns / vtScale);
    vtScale = ns;
    applyVTreeTransform();
  }}, {{ passive: false }});
}}

function applyVTreeTransform() {{
  const vp = document.getElementById('vt-viewport');
  if (vp) vp.setAttribute('transform', `translate(${{vtTx.toFixed(1)}},${{vtTy.toFixed(1)}}) scale(${{vtScale.toFixed(3)}})`);
}}

function vtreeZoom(factor) {{
  const stage = document.getElementById('vt-stage');
  const cx = stage.clientWidth / 2, cy = stage.clientHeight / 2;
  const ns = Math.max(0.15, Math.min(3.0, vtScale * factor));
  vtTx = cx - (cx - vtTx) * (ns / vtScale);
  vtTy = cy - (cy - vtTy) * (ns / vtScale);
  vtScale = ns;
  applyVTreeTransform();
}}

function vtreeFit() {{
  const stage = document.getElementById('vt-stage');
  const sw = stage.clientWidth || 960, sh = stage.clientHeight || 720;
  const pad = 36;
  const scaleX = (sw - pad * 2) / Math.max(300, vtBounds.w);
  const scaleY = (sh - pad * 2) / Math.max(200, vtBounds.h);
  vtScale = Math.max(0.18, Math.min(1.15, Math.min(scaleX, scaleY)));
  vtTx = pad;
  vtTy = Math.max(pad, (sh - vtBounds.h * vtScale) / 2);
  applyVTreeTransform();
}}

function vtreeSetDepth(maxDepth) {{
  vtMatchIds.clear(); vtPathIds.clear();
  document.getElementById('vt-q').value = '';
  function walk(n, d) {{
    n.expanded = d < maxDepth;
    for (const ch of n.children) walk(ch, d + 1);
  }}
  walk(vtRoot, 0);
  renderVTree();
  vtreeFit();
}}

function vtreeSearch(raw) {{
  const q = (raw || '').trim().toLowerCase();
  vtMatchIds.clear();
  vtPathIds.clear();
  if (!q) {{
    vtreeSetDepth(2);
    return;
  }}
  function collapseAll(n) {{ n.expanded = false; for (const ch of n.children) collapseAll(ch); }}
  collapseAll(vtRoot);
  vtRoot.expanded = true;

  let hits = 0;
  for (const c of CONCEPTS) {{
    const hay = (c.id + ' ' + c.l + ' ' + c.alts.join(' ') + ' ' + c.h + ' ' + c.grpl).toLowerCase();
    if (hay.includes(q)) {{
      vtMatchIds.add(c.id);
      hits++;
      if (hits <= 60) {{
        let cur = vtNodeMap[c.id];
        while (cur) {{
          vtPathIds.add(cur.id);
          if (cur.parent) cur.parent.expanded = true;
          cur = cur.parent;
        }}
      }}
    }}
  }}
  renderVTree();
  vtreeFit();
}}

function focusVTreeConcept(id) {{
  let cur = vtNodeMap[id];
  if (!cur) return;
  vtMatchIds.clear(); vtPathIds.clear();
  vtMatchIds.add(id);
  while (cur) {{
    vtPathIds.add(cur.id);
    if (cur.parent) cur.parent.expanded = true;
    cur = cur.parent;
  }}
  vtSelectedId = id;
  renderVTree();
  renderVTreeInspector(vtNodeMap[id]);
  // Center on the selected node
  const stage = document.getElementById('vt-stage');
  const n = vtNodeMap[id];
  if (n && n._x !== undefined) {{
    vtScale = Math.max(vtScale, 0.78);
    vtTx = (stage.clientWidth || 900) * 0.48 - n._x * vtScale;
    vtTy = (stage.clientHeight || 700) * 0.50 - n._y * vtScale;
    applyVTreeTransform();
  }}
}}

function vtreeNodeColor(n) {{
  const mode = document.getElementById('vt-color').value;
  if (vtMatchIds.has(n.id)) return '#d99b1e';
  if (mode === 'mapping' && n.concept) return REL_COLORS[n.concept.rel] || '#5c6672';
  if (n.kind === 'root') return '#2F8F4A';
  return SEC_COLORS[n.sector] || '#1d4e6b';
}}

function renderVTree() {{
  if (!vtRoot) return;
  const COL_X = [20, 270, 560, 880, 1140];
  const ROW_H = 22;
  let nextY = 18;
  const visible = [];
  const visById = {{}};
  const links = [];

  function layout(node, depth) {{
    node._depth = depth;
    node._x = COL_X[Math.min(depth, COL_X.length - 1)];
    const kids = (node.expanded && node.children.length) ? node.children : [];
    if (!kids.length) {{
      node._y = nextY;
      nextY += ROW_H;
    }} else {{
      const ys = [];
      for (const ch of kids) {{
        layout(ch, depth + 1);
        ys.push(ch._y);
        links.push([node, ch]);
      }}
      node._y = (ys[0] + ys[ys.length - 1]) / 2;
    }}
    visible.push(node);
    visById[node.id] = node;
  }}
  layout(vtRoot, 0);

  let maxX = 0;
  for (const n of visible) maxX = Math.max(maxX, n._x + 300);
  vtBounds = {{ w: maxX + 40, h: nextY + 30 }};

  const svgParts = [];

  // 1. Hierarchical Bezier edges
  for (const [p, c] of links) {{
    const mx = (p._x + c._x) / 2;
    const isHi = vtPathIds.has(p.id) && vtPathIds.has(c.id);
    svgParts.push(`<path class="vtree-link${{isHi ? ' hi' : ''}}" d="M${{p._x}},${{p._y}} C${{mx}},${{p._y}} ${{mx}},${{c._y}} ${{c._x}},${{c._y}}" />`);
  }}

  // 2. Optional cross-links for visible skos:related & oe:combinesConcept pairs
  if (document.getElementById('vt-arcs').checked) {{
    const drawn = new Set();
    for (const n of visible) {{
      if (!n.concept) continue;
      for (const tid of (n.concept.comb || [])) {{
        const tn = visById[tid];
        if (!tn) continue;
        const dx = Math.max(55, Math.abs(n._y - tn._y) * 0.32);
        const ax = Math.max(n._x, tn._x) + 190 + dx;
        svgParts.push(`<path class="vtree-comb-arc" d="M${{n._x+8}},${{n._y}} Q${{ax}},${{(n._y+tn._y)/2}} ${{tn._x+8}},${{tn._y}}" />`);
      }}
      for (const tid of (n.concept.relc || [])) {{
        const tn = visById[tid];
        if (!tn) continue;
        const pairKey = [n.id, tid].sort().join('|');
        if (drawn.has(pairKey)) continue;
        drawn.add(pairKey);
        const dx = Math.max(45, Math.abs(n._y - tn._y) * 0.28);
        const ax = Math.max(n._x, tn._x) + 160 + dx;
        svgParts.push(`<path class="vtree-rel-arc" d="M${{n._x+8}},${{n._y}} Q${{ax}},${{(n._y+tn._y)/2}} ${{tn._x+8}},${{tn._y}}" />`);
      }}
    }}
  }}

  // 3. Nodes & labels
  for (const n of visible) {{
    const hasKids = n.children.length > 0;
    const r = n.kind === 'root' ? 8 : (n.kind === 'sector' ? 7 : (n.kind === 'group' ? 5.5 : (n.kind === 'subgroup' ? 4.5 : Math.max(3.5, Math.min(6, Math.log10(n.rows + 1) * 1.9)))));
    const col = vtreeNodeColor(n);
    const fill = (hasKids && !n.expanded) ? col : 'var(--surface)';
    const strokeW = (n.id === vtSelectedId || vtMatchIds.has(n.id)) ? 3 : 2;
    const lblText = n.label.length > 44 ? n.label.slice(0, 42) + '…' : n.label;
    const countTag = hasKids ? ` (${{n.count}})` : (n.concept && n.concept.basis !== 'customs' ? (n.concept.basis === 'led' ? ' · [ledger]' : n.concept.basis === 'jnl' ? ' · [journal]' : ' · [doc]') : ` · ${{fmt(n.rows)}}`);
    const fontW = (n.kind === 'root' || n.kind === 'sector' || vtMatchIds.has(n.id) || n.id === vtSelectedId) ? '700' : (n.kind === 'group' ? '600' : '400');
    const fontS = n.kind === 'root' ? '12.5' : (n.kind === 'sector' ? '12' : (n.kind === 'group' ? '11.2' : '10.6'));
    const dashAttr = (n.concept && n.concept.basis !== 'customs') ? ' stroke-dasharray="2.5 1.5"' : '';

    svgParts.push(`
      <g class="vtree-node" transform="translate(${{n._x}},${{n._y}})" onclick="onVTreeClick('${{esc(n.id)}}')">
        <circle r="${{r.toFixed(1)}}" fill="${{fill}}" stroke="${{col}}" stroke-width="${{strokeW}}"${{dashAttr}} />
        ${{hasKids ? `<text x="0" y="3" text-anchor="middle" font-size="8.5" font-weight="700" fill="${{n.expanded ? col : '#fff'}}">${{n.expanded ? '−' : '+'}}</text>` : ''}}
        <text x="${{(r + 6).toFixed(1)}}" y="3.8" font-size="${{fontS}}" font-weight="${{fontW}}">${{esc(lblText)}}<tspan fill="var(--muted)" font-weight="400" font-size="9.8">${{esc(countTag)}}</tspan></text>
      </g>
    `);
  }}

  document.getElementById('vt-viewport').innerHTML = svgParts.join('');
  applyVTreeTransform();
}}

function onVTreeClick(id) {{
  const n = vtNodeMap[id];
  if (!n) return;
  vtSelectedId = id;
  if (n.children.length) {{
    n.expanded = !n.expanded;
    renderVTree();
  }} else {{
    renderVTree();
  }}
  renderVTreeInspector(n);
}}

function renderVTreeInspector(n) {{
  const box = document.getElementById('vt-side');
  if (!n) return;
  if (n.kind !== 'concept') {{
    const topKids = n.children.slice(0, 12).map(ch =>
      `<div style="margin:3px 0"><a href="#" onclick="onVTreeClick('${{esc(ch.id)}}');return false;">${{esc(ch.label)}}</a> <span class="mono" style="color:var(--muted)">(${{fmt(ch.rows)}} rows)</span></div>`
    ).join('');
    box.innerHTML = `
      <span class="badge b-tag">${{n.kind.toUpperCase()}}</span>
      <h3 style="margin-top:6px">${{esc(n.label)}}</h3>
      <div class="mono" style="color:var(--muted);margin-bottom:8px">${{esc(n.id)}}</div>
      <div><strong>Concepts:</strong> ${{fmt(n.count)}} · <strong>Layer-1 Rows:</strong> ${{fmt(n.rows)}} (${{pct(n.rows, META.total_comm_rows)}})</div>
      ${{n.children.length ? `<div style="margin-top:10px"><strong>Direct Children (${{n.children.length}}):</strong>${{topKids}}${{n.children.length > 12 ? `<div style="color:var(--muted);margin-top:4px">… +${{n.children.length - 12}} more</div>` : ''}}</div>` : ''}}
      ${{n.kind === 'sector' || n.kind === 'group' ? `<div style="margin-top:12px"><button onclick="switchTab('concepts',document.getElementById('btn-concepts'));clearFilters();document.getElementById('${{n.kind==='sector'?'f-sec':'f-grp'}}').value='${{n.id}}';resetAndRender();" style="padding:6px 10px;border:1px solid var(--border);border-radius:5px;background:var(--raised);color:var(--title);cursor:pointer;font-weight:700">Filter in Table Browser →</button></div>` : ''}}
    `;
    return;
  }}
  const c = n.concept;
  const alts = c.alts.length ? '<div style="margin:6px 0">' + c.alts.map(a => `<span class="badge b-alt">${{esc(a)}}</span>`).join('') + '</div>' : '';
  const def = c.def ? `<div class="def-quote" style="margin:8px 0">${{esc(c.def)}}</div>` : '';
  const sn = c.sn ? `<div class="def-quote" style="margin:8px 0;border-left-color:var(--accent);background:var(--accent-soft)"><strong>Scope Note:</strong> ${{esc(c.sn)}}</div>` : '';
  const dsrc = c.dsrc.length ? '<div style="margin:4px 0"><strong>Sources:</strong> ' + c.dsrc.map(([cit,u]) => `<a target="_blank" href="${{esc(u)}}">${{esc(cit)}} ↗</a>`).join(' · ') + '</div>' : '';
  const wd = c.wd.length ? `${{relBadge(c.rel)}} ` + c.wd.map(([q,l]) => `<a class="mono" target="_blank" href="https://www.wikidata.org/wiki/${{q}}">${{q}}</a> ${{esc(l)}}`).join(' + ') : relBadge(c.rel);
  const taxa = c.tx.length ? '<div style="margin:5px 0"><strong>Taxa:</strong> ' + c.tx.map(([q,nm]) => `<a target="_blank" href="https://www.wikidata.org/wiki/${{q}}"><em>${{esc(nm||q)}}</em></a>`).join(', ') + '</div>' : '';
  const comb = c.comb.length ? '<div style="margin:6px 0"><strong>Combines:</strong> ' + c.comb.map(id => `<span class="badge b-comb" onclick="focusVTreeConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l||'')}}</span>`).join('') + '</div>' : '';
  const matc = c.matc.length ? '<div style="margin:6px 0"><strong>Base Material:</strong> ' + c.matc.map(id => `<span class="badge b-comb" onclick="focusVTreeConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l||'')}}</span>`).join('') + '</div>' : '';
  const relc = c.relc.length ? '<div style="margin:6px 0"><strong>Related:</strong> ' + c.relc.map(id => `<span class="badge b-link" onclick="focusVTreeConcept('${{id}}')">${{id}} ${{esc((BY_ID[id]||{{}}).l||'')}}</span>`).join('') + '</div>' : '';

  box.innerHTML = `
    <span class="mono" style="color:var(--muted)">${{c.id}}</span> · ${{c.basis === 'doc' ? '<span class="badge b-doc">Document-Attested</span>' : c.basis === 'led' ? '<span class="badge b-doc">Ledger-Attested</span>' : c.basis === 'jnl' ? '<span class="badge b-doc">Journal-Attested</span>' : (fmt(c.r) + ' rows (' + (c.y0||'?') + '–' + (c.y1||'?') + ')')}}
    <h3 style="margin-top:4px">${{esc(c.l)}}</h3>
    ${{c.sub ? `<div style="margin:4px 0"><span class="badge b-sub" onclick="focusVTreeConcept('${{c.sub}}')">subsumed in ${{c.sub}} (${{esc(c.subl)}})</span></div>` : ''}}
    ${{alts}}
    <div style="margin:5px 0;font-size:0.79rem;color:var(--muted)">${{esc(c.secl)}} → <strong>${{esc(c.grpl)}}</strong></div>
    <div style="margin:6px 0">${{wd}}</div>
    <div style="margin:5px 0"><span class="badge b-tag">${{c.s}}</span> <span class="badge b-tag">${{c.lb}}</span> <span class="badge b-tag">${{c.si.replace('SITC4_','SITC ')}}</span></div>
    ${{sn}}
    ${{def}}
    ${{dsrc}}
    ${{taxa}}
    ${{matc}}
    ${{comb}}
    ${{relc}}
    <div style="margin-top:12px">
      <button onclick="jumpToConcept('${{c.id}}')" style="padding:6px 10px;border:1px solid var(--border);border-radius:5px;background:var(--raised);color:var(--title);cursor:pointer;font-weight:700">Open Full Record &amp; Turtle →</button>
    </div>
  `;
}}

let activeIndId = 'oe:ind_calico_printing';
let indBuilt = false;
const ROLE_ORDER = [
  ['primary_feedstock', 'Primary Feedstock / Base Material', '#146c43'],
  ['alkali_or_reagent', 'Alkali, Acid & Chemical Reagent', '#1d4e6b'],
  ['dye_or_colorant', 'Dyestuff, Dyewood & Pigment', '#8c2d19'],
  ['mordant_or_fixer', 'Mordant & Colour Fixer', '#6f42c1'],
  ['tanning_or_curing', 'Tanning, Tawing & Currying Agent', '#8c4a27'],
  ['thickener_or_sizing', 'Thickener, Gum, Resin & Sizing', '#7a4f01'],
  ['bleaching_agent', 'Bleaching & Clarifying Agent', '#0d5c75'],
  ['flavouring_or_scent', 'Flavouring, Spice & Perfume', '#9c4221'],
  ['solvent_or_fuel', 'Solvent, Flux, Fuel & Lubricant', '#495057'],
  ['filler_or_admixture', 'Binder, Dairy, Fibre & Admixture', '#4a5568'],
  ['preservative_or_coating', 'Preservative, Coating & Caulking', '#5c4033'],
  ['refractory_material', 'Refractory, Crucible & Mould Material', '#8a4b08'],
  ['product', 'Product of the Industry (made, not an input)', '#1f3a5f'],
];

function buildIndustryButtons() {{
  const box = document.getElementById('ind-buttons');
  if (!box) return;
  const counts = {{}};
  for (const r of END_USES) counts[r.industry_id] = (counts[r.industry_id] || 0) + 1;
  box.innerHTML = Object.entries(IND_META).map(([id, m]) => {{
    const active = (id === activeIndId);
    const st = active ? 'background:var(--title);color:var(--bg);border-color:var(--title)' : '';
    return `<button onclick="selectIndustry('${{id}}')" id="indbtn-${{id}}" style="${{st}}">${{esc(m.label)}} <span style="opacity:0.75">(${{counts[id]||0}})</span></button>`;
  }}).join('');
}}

function selectIndustry(indId) {{
  activeIndId = indId;
  const qEl = document.getElementById('ind-q');
  if (qEl) qEl.value = '';
  buildIndustryButtons();
  renderIndustries();
}}

function renderIndustries() {{
  if (!indBuilt) {{
    indBuilt = true;
    buildIndustryButtons();
  }}
  const q = ((document.getElementById('ind-q') || {{}}).value || '').trim().toLowerCase();

  // If user typed a search query, search across ALL 18 industries!
  if (q) {{
    const hits = END_USES.filter(r =>
      (r.commodity_label + ' ' + r.commodity_id + ' ' + r.industry_label + ' ' + r.production_role_label + ' ' +
       (r.evidence_quotes || []).map(x => x.quote).join(' ')).toLowerCase().includes(q)
    );
    let html = `<div class="card" style="margin-bottom:14px;border-left:4px solid #b58d3d">
      <h3 style="margin:0">Cross-Industry Search: “${{esc(q)}}” — ${{hits.length}} attested links across ${{new Set(hits.map(x=>x.industry_id)).size}} industries</h3>
    </div>`;
    if (!hits.length) {{
      document.getElementById('ind-content').innerHTML = html + '<div class="card">No matching commodity-industry links found.</div>';
      return;
    }}
    html += `<div class="card"><table><thead><tr>
      <th style="width:210px">Industry</th>
      <th style="width:210px">Commodity &amp; Role</th>
      <th style="width:95px">Attestation</th>
      <th>Primary-Source Quotes</th>
    </tr></thead><tbody>`;
    for (const r of hits) {{
      const quotesHtml = (r.evidence_quotes || []).slice(0, 2).map(qt => `
        <div class="def-quote" style="margin:0 0 5px 0;padding:5px 9px;font-size:0.8rem">
          “${{esc(qt.quote)}}” <a target="_blank" href="${{esc(qt.uri)}}">[${{esc(qt.citation)}} ↗]</a>
        </div>`).join('');
      html += `<tr>
        <td><a href="#" onclick="selectIndustry('${{r.industry_id}}');return false;" style="font-weight:700">${{esc(r.industry_label)}}</a></td>
        <td>
          <a href="#" onclick="jumpToConcept('${{r.commodity_id}}');return false;" style="font-weight:700">${{esc(r.commodity_label)}}</a>
          <div style="margin-top:2px"><span class="badge b-tag">${{esc(r.production_role_label)}}</span></div>
        </td>
        <td><span class="badge b-exact">${{r.book_count}}b / ${{r.mention_count}}m</span></td>
        <td>${{quotesHtml}}</td>
      </tr>`;
    }}
    html += '</tbody></table></div>';
    document.getElementById('ind-content').innerHTML = html;
    return;
  }}

  const rows = END_USES.filter(x => x.industry_id === activeIndId);
  const meta = IND_META[activeIndId] || {{ label: activeIndId, desc: '' }};
  const l1n = rows.filter(x => x.attestation_basis === 'customs_enumerated').length;
  const docn = rows.length - l1n;
  const totM = rows.reduce((s, x) => s + (x.mention_count || 0), 0);
  const totQ = rows.reduce((s, x) => s + (x.evidence_quotes || []).length, 0);

  let html = `
    <div class="card" style="margin-bottom:14px;border-left:4px solid var(--line)">
      <div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px">
        <h3 style="margin:0;font-size:1.15rem">${{esc(meta.label)}} <span class="mono" style="font-weight:400;color:var(--muted)">(${{activeIndId}})</span></h3>
        <div>
          <span class="badge b-exact">${{rows.length}} Attested Inputs</span>
          <span class="badge b-close">${{l1n}} Layer-1 Customs</span>
          <span class="badge b-doc">${{docn}} Doc-Attested</span>
          <span class="badge b-tag">${{fmt(totM)}} Keyword-Matched Sentences</span>
          <span class="badge b-tag">${{fmt(totQ)}} Verbatim Quotes Shown</span>
        </div>
      </div>
      <p style="margin:8px 0 0 0;color:var(--muted);font-size:0.86rem">${{esc(meta.desc)}}</p>
    </div>
  `;

  for (const [rkey, rlbl, rcol] of ROLE_ORDER) {{
    const rlist = rows.filter(x => x.production_role === rkey);
    if (!rlist.length) continue;
    html += `<div class="card" style="margin-bottom:14px;">
      <h3 style="border-bottom:2px solid ${{rcol}};padding-bottom:6px;margin-bottom:10px;color:${{rcol}}">${{esc(rlbl)}} (${{rlist.length}})</h3>
      <table>
        <thead>
          <tr>
            <th style="width:230px">Commodity</th>
            <th style="width:105px">Tier / Rows</th>
            <th style="width:95px">Attestation</th>
            <th>Primary-Source Evidence Quotes (Ure 1840, Simmonds 1854/1892, McCulloch 1880, Mortimer 1823, Watt 1908)</th>
          </tr>
        </thead>
        <tbody>`;
    for (const r of rlist) {{
      const tierBadge = r.attestation_basis === 'document_attested'
        ? '<span class="badge b-doc">Doc-Attested</span>'
        : r.attestation_basis === 'ledger_attested' ? '<span class="badge b-doc">Ledger-Attested</span>'
        : r.attestation_basis === 'journal_attested' ? '<span class="badge b-doc">Journal-Attested</span>'
        : `<span class="badge b-close">Layer-1</span><div class="mono" style="color:var(--muted);margin-top:2px">${{fmt(r.layer1_rows)}} rows</div>`;
      const quotesHtml = (r.evidence_quotes || []).map(q => `
        <div class="def-quote" style="margin:0 0 6px 0;padding:6px 10px;font-size:0.81rem">
          “${{esc(q.quote)}}”
          <div style="font-family:-apple-system,sans-serif;font-size:0.74rem;margin-top:3px">
            — <a target="_blank" href="${{esc(q.uri)}}">${{esc(q.citation)}} ↗</a>
          </div>
        </div>
      `).join('');
      html += `
        <tr>
          <td>
            <a href="#" onclick="jumpToConcept('${{r.commodity_id}}');return false;" style="font-weight:700">${{esc(r.commodity_label)}}</a>
            <div class="mono" style="color:var(--muted)">${{r.commodity_id}}${{r.wikidata_qid ? ` · <a target="_blank" href="https://www.wikidata.org/wiki/${{r.wikidata_qid}}">${{r.wikidata_qid}}</a>` : ''}}</div>
            <div style="font-size:0.74rem;color:var(--muted)">${{esc(r.commodity_group)}}</div>
          </td>
          <td>${{tierBadge}}</td>
          <td>
            <span class="badge b-exact">${{r.book_count}} book${{r.book_count>1?'s':''}}</span>
            <div class="mono" style="color:var(--muted);margin-top:2px">${{r.mention_count}} matched sent.</div>
          </td>
          <td>${{quotesHtml}}</td>
        </tr>`;
    }}
    html += `</tbody></table></div>`;
  }}
  document.getElementById('ind-content').innerHTML = html;
}}

function switchTab(name, btn) {{
  document.querySelectorAll('.tab').forEach(b => b.classList.remove('active'));
  document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
  btn.classList.add('active');
  document.getElementById('tab-' + name).classList.add('active');
  if (name === 'vtree') buildVTreeData();
  if (name === 'hierarchy') buildTree();
  if (name === 'industries') renderIndustries();
  if (name === 'places') renderPlaces();
  if (name === 'ledgers') renderLedgers();
  if (name === 'map') openMap();
  if (name === 'timber') openTimber();
  if (name === 'archive') openArchive();
  if (name === 'ports') openPorts();
}}

// ---- Linked map and treemap of ledger origins (Leaflet is loaded only when the tab is first opened) ----
let MAPDATA = null, LMAP = null, MAPLAYER = null;
const MEASURE_NOTE = {{
  official: 'Values are official values, at fixed historic rates, not market prices. ',
  real: 'Values are real values, computed by the customs at current prices; not comparable with the official values of earlier years. ',
  declared: 'Values are those declared by importers, at current prices; a different measure from the official and computed real values of earlier years. ',
}};
const mapState = {{year: '', measure: 'v', place: null, concept: null}};
// One fixed hue per sector (never re-assigned when a filter changes); neutral greys for the two residual groups.
const SECTOR_HUE = {{
  'htc:sec_minerals_metals_manufactures': '#2a78d6', 'htc:sec_food_and_drink': '#eb6834',
  'htc:sec_fibres_textiles': '#1baf7a', 'htc:sec_botanicals_dyes_chemicals': '#eda100',
  'htc:sec_hides_skins_tanning': '#e87ba4', 'htc:sec_forestry_timber': '#008300',
  'htc:sec_oils_fats_waxes': '#6250d6', 'htc:sec_livestock_fodder': '#e34948',
  'htc:sec_unclassified_residuals': '#7d848c', '_unlinked': '#b9bdc2'}};
const UNLINKED = '_unlinked';
function loadOnce(tag, attrs) {{
  return new Promise((resolve, reject) => {{
    const el = document.createElement(tag);
    Object.assign(el, attrs); el.onload = resolve; el.onerror = reject;
    document.head.appendChild(el);
  }});
}}
async function openMap() {{
  if (LMAP) {{ LMAP.invalidateSize(); return; }}
  const note = document.getElementById('map-note');
  note.textContent = 'Loading map...';
  try {{
    if (!window.L) {{
      await loadOnce('link', {{rel: 'stylesheet', href: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'}});
      await loadOnce('script', {{src: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'}});
    }}
    MAPDATA = await (await fetch('data/cust4-map.json')).json();
  }} catch (e) {{ note.textContent = 'The map could not be loaded (it needs an internet connection).'; return; }}
  // start on the year with the most ledger lines: sums across years mix full and part-transcribed ledgers
  const perYear = {{}};
  MAPDATA.places.forEach(p => Object.entries(p.y).forEach(([y, d]) => perYear[y] = (perYear[y] || 0) + d.n));
  mapState.year = Object.keys(perYear).sort((a, b) => perYear[b] - perYear[a])[0];
  const sel = document.getElementById('map-year');
  sel.innerHTML = MAPDATA.years.map(y => `<option>${{y}}</option>`).join('') + '<option value="">All years</option>';
  sel.value = mapState.year;
  LMAP = L.map('map', {{worldCopyJump: true}}).setView([25, -10], 2);
  LMAP.createPane('spPorts').style.zIndex = 450;   // Urquhart's ports above the ledger's origin circles
  L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{maxZoom: 8,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}}).addTo(LMAP);
  window.addEventListener('resize', () => {{ if (document.getElementById('tab-map').classList.contains('active')) {{ drawTreemap(); drawOverTime(); }} }});
  drawLinked();
}}
const lmNum = n => Math.round(n).toLocaleString('en-GB');
const lmFmt = n => mapState.measure === 'v' ? '£' + lmNum(n) : lmNum(n) + (Math.round(n) === 1 ? ' line' : ' lines');
function lmYears(p) {{ return Object.entries(p.y).filter(([y]) => !mapState.year || y === mapState.year).map(e => e[1]); }}
// measure for one place, for one commodity (or all commodities, lines without a commodity included)
function placeMeasure(p, cid) {{
  const v = mapState.measure === 'v';
  let t = 0;
  for (const d of lmYears(p)) {{
    if (cid === UNLINKED) t += v ? d.uv : d.u;
    else if (cid) {{ const c = d.c.find(c => c[0] === cid); if (c) t += v ? c[2] : c[1]; }}
    else t += v ? d.c.reduce((a, c) => a + c[2], 0) + d.uv : d.n;
  }}
  return t;
}}
// commodity totals for one place, or for all places
function commodityTotals(place) {{
  const v = mapState.measure === 'v', tot = new Map();
  for (const p of (place ? [place] : MAPDATA.places)) for (const d of lmYears(p)) {{
    for (const c of d.c) tot.set(c[0], (tot.get(c[0]) || 0) + (v ? c[2] : c[1]));
    const u = v ? d.uv : d.u;
    if (u) tot.set(UNLINKED, (tot.get(UNLINKED) || 0) + u);
  }}
  return tot;
}}
const lmLabel = cid => cid === UNLINKED ? 'Headings not yet linked to a commodity' : ((BY_ID[cid] || {{}}).l || cid);
const lmSector = cid => cid === UNLINKED ? [UNLINKED, 'Not yet linked to a commodity'] : [(BY_ID[cid] || {{}}).sec || UNLINKED, (BY_ID[cid] || {{}}).secl || 'Other'];
function lmTip(ev, html) {{
  const t = document.getElementById('lm-tip');
  if (!html) {{ t.style.display = 'none'; return; }}
  t.innerHTML = html; t.style.display = 'block';
  const w = t.offsetWidth, h = t.offsetHeight;
  t.style.left = Math.min(ev.clientX + 14, window.innerWidth - w - 8) + 'px';
  t.style.top = (ev.clientY + 16 + h > window.innerHeight ? ev.clientY - h - 10 : ev.clientY + 16) + 'px';
}}
function drawLinked() {{
  const st = mapState, yr = st.year || 'all years transcribed';
  const chip = (label, clear) => `<span style="display:inline-block;background:var(--accent-soft);border:1px solid var(--border);border-radius:12px;padding:1px 4px 1px 9px;margin-left:6px">${{label}} <button onclick="${{clear}}" title="Clear" style="border:0;background:none;cursor:pointer;color:var(--accent);font-weight:700">×</button></span>`;
  document.getElementById('map-selection').innerHTML =
    (st.place ? chip('Place: <strong>' + esc(st.place.l) + '</strong>', 'mapState.place=null;drawLinked()') : '')
    + (st.concept ? chip('Commodity: <strong>' + esc(lmLabel(st.concept)) + '</strong>', 'mapState.concept=null;drawLinked()') : '');
  document.getElementById('map-note').textContent =
    (st.measure === 'v' ? (st.year ? (MEASURE_NOTE[(MAPDATA.measures || {{}})[st.year]] || '')
        : 'All years: the sum of the years transcribed in full so far. The measure of value changes: official values '
          + 'at fixed historic rates to 1855, computed real values from 1857 to 1870, values declared by importers from 1875. ') : '')
    + 'Circle area and box area follow the chosen measure.'
    + (Object.keys(MAPDATA.withheld || {{}}).length ? ' Years only partly transcribed are left out for now: '
       + Object.entries(MAPDATA.withheld).map(([y, [a, b]]) => `${{y}} (${{a}} of ${{b}} parts)`).join(', ') + '.' : '');
  drawMapCircles(); drawTreemap(); drawOverTime(); drawLinkedTable(); drawSupply();
}}
function drawMapCircles() {{
  const st = mapState;
  if (MAPLAYER) MAPLAYER.remove();
  MAPLAYER = L.layerGroup().addTo(LMAP);
  const rows = MAPDATA.places.map(p => [p, placeMeasure(p, st.concept)]).filter(x => x[1] > 0).sort((a, b) => b[1] - a[1]);
  const max = rows.length ? rows[0][1] : 1;
  const hue = st.concept ? SECTOR_HUE[lmSector(st.concept)[0]] : '#b58d3d';
  rows.forEach(([p, n]) => {{
    const chosen = st.place === p;
    L.circleMarker([p.lat, p.lon], {{radius: 3 + 27 * Math.sqrt(n / max), color: chosen ? '#111' : '#fff', weight: chosen ? 2.5 : 1,
        fillColor: hue, fillOpacity: st.place && !chosen ? 0.35 : 0.75}})
      .bindTooltip(`<strong>${{lmFmt(n)}}</strong><br>${{esc(p.l)}}` + (st.concept ? `<br><span style="color:var(--muted)">${{esc(lmLabel(st.concept))}}</span>` : ''))
      .on('click', () => {{ st.place = chosen ? null : p; drawLinked(); }})
      .addTo(MAPLAYER);
  }});
}}
// Squarified treemap (Bruls, Huizing and van Wijk): items [{{v, ...}}] sorted by v descending, laid into x,y,w,h
function squarify(items, x, y, w, h) {{
  const total = items.reduce((a, i) => a + i.v, 0), out = [];
  if (!total || w <= 0 || h <= 0) return out;
  const scale = w * h / total;
  let rest = items.map(i => ({{item: i, a: i.v * scale}})), row = [];
  const worst = (r, side) => {{ const s = r.reduce((a, i) => a + i.a, 0), mx = Math.max(...r.map(i => i.a)), mn = Math.min(...r.map(i => i.a));
    return Math.max(side * side * mx / (s * s), s * s / (side * side * mn)); }};
  const flush = () => {{
    const s = row.reduce((a, i) => a + i.a, 0);
    if (w >= h) {{ const cw = s / h; let cy = y; row.forEach(i => {{ out.push({{...i.item, x, y: cy, w: cw, h: i.a / cw}}); cy += i.a / cw; }}); x += cw; w -= cw; }}
    else {{ const ch = s / w; let cx = x; row.forEach(i => {{ out.push({{...i.item, x: cx, y, w: i.a / ch, h: ch}}); cx += i.a / ch; }}); y += ch; h -= ch; }}
    row = [];
  }};
  while (rest.length) {{
    const side = Math.min(w, h), next = rest[0];
    if (!row.length || worst(row.concat([next]), side) <= worst(row, side)) {{ row.push(next); rest.shift(); }}
    else flush();
  }}
  if (row.length) flush();
  return out;
}}
function drawTreemap() {{
  const st = mapState, box = document.getElementById('tm');
  const tot = commodityTotals(st.place), grand = [...tot.values()].reduce((a, b) => a + b, 0);
  document.getElementById('tm-title').textContent = (st.place ? 'Commodities from ' + st.place.l : 'Commodities from all places')
    + ', ' + (st.year || 'all years') + (grand ? ' — ' + lmFmt(grand) : '');
  box.innerHTML = '';
  if (!grand) {{ box.innerHTML = '<div style="padding:16px;color:var(--muted)">Nothing entered for this selection.</div>'; return; }}
  const sectors = new Map();
  for (const [cid, v] of tot) {{ if (v <= 0) continue; const [sid, sl] = lmSector(cid);
    if (!sectors.has(sid)) sectors.set(sid, {{id: sid, label: sl, v: 0, kids: []}});
    const s = sectors.get(sid); s.v += v; s.kids.push({{cid, v}}); }}
  const W = box.clientWidth, H = box.clientHeight, GAP = 2, HEAD = 15;
  const secList = [...sectors.values()].sort((a, b) => b.v - a.v);
  for (const s of squarify(secList, 0, 0, W, H)) {{
    const hue = SECTOR_HUE[s.id] || SECTOR_HUE[UNLINKED];
    const head = s.w > 70 && s.h > 44 ? HEAD : 0;
    if (head) {{ const hd = document.createElement('div');
      hd.style.cssText = `position:absolute;left:${{s.x + GAP}}px;top:${{s.y + GAP}}px;width:${{s.w - 2 * GAP}}px;height:${{head - 1}}px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis;font-size:10.5px;line-height:${{head - 1}}px;font-weight:700;color:var(--title);border-top:3px solid ${{hue}};box-sizing:border-box;padding-left:2px`;
      hd.textContent = s.label; box.appendChild(hd); }}
    const kids = s.kids.sort((a, b) => b.v - a.v);
    for (const k of squarify(kids, s.x + GAP, s.y + GAP + head, s.w - 2 * GAP, s.h - 2 * GAP - head)) {{
      const w = k.w - 1, h = k.h - 1; if (w < 1 || h < 1) continue;
      const cell = document.createElement('div'), chosen = st.concept === k.cid;
      cell.style.cssText = `position:absolute;left:${{k.x}}px;top:${{k.y}}px;width:${{w}}px;height:${{h}}px;box-sizing:border-box;overflow:hidden;cursor:pointer;`
        + `background:color-mix(in srgb, ${{hue}} ${{st.concept && !chosen ? 18 : 42}}%, var(--surface));outline:${{chosen ? '2.5px solid var(--title)' : 'none'}};outline-offset:-2px;`
        + 'font-size:10.5px;line-height:1.2;color:var(--title);padding:2px 3px';
      if (w > 46 && h > 15) cell.textContent = lmLabel(k.cid) + (h > 30 ? '\\n' + lmFmt(k.v) : '');
      cell.style.whiteSpace = 'pre-line';
      cell.tabIndex = 0;
      const tip = `<strong>${{lmFmt(k.v)}}</strong> (${{(100 * k.v / grand).toFixed(1)}}%)<br>${{esc(lmLabel(k.cid))}}<br><span style="color:var(--muted)">${{esc(s.label)}}</span>`;
      cell.onpointermove = ev => {{ cell.style.filter = 'brightness(0.93)'; lmTip(ev, tip); }};
      cell.onpointerleave = () => {{ cell.style.filter = ''; lmTip(null); }};
      const pick = () => {{ st.concept = chosen ? null : k.cid; lmTip(null); drawLinked(); }};
      cell.onclick = pick; cell.onkeydown = ev => {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); pick(); }} }};
      cell.setAttribute('aria-label', lmLabel(k.cid) + ', ' + lmFmt(k.v));
      box.appendChild(cell);
    }}
  }}
  document.getElementById('tm-legend').innerHTML = secList.map(s =>
    `<span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;vertical-align:-1px;margin-right:4px;background:color-mix(in srgb, ${{SECTOR_HUE[s.id] || SECTOR_HUE[UNLINKED]}} 42%, var(--surface));border-top:3px solid ${{SECTOR_HUE[s.id] || SECTOR_HUE[UNLINKED]}};box-sizing:border-box"></span>${{esc(s.label)}} (${{(100 * s.v / grand).toFixed(0)}}%)</span>`).join('');
}}
// ---- Change over time: one stacked bar per transcribed year, on a true time axis ----
// A commodity chosen: its sources by place. Only a place chosen: what came from it, by sector. Neither: all goods
// by place. The top seven series take the categorical hues in fixed order; the rest fold into "Other places".
let otScale = 'share', otLevel = 'sub', otMeasure = 'q', otUnit = '';
// joined: places that are one present-day country under several historical names make one series
// (curated_cust4_place_groups.tsv); the map always shows the places as printed
let otJoin = true;
// the measure in use (q, v or n) and, for quantity, the unit family; set by otSeries on each draw
let otM = 'v', otFam = '', otYearFam = null;  // otYearFam: in the share view, each year's own unit family
// quantities arrive in each family's base unit (lb, bushel, gallon, cubic foot, number...); the chart shows the
// largest listed unit in which the biggest year still comes to ten or more
const OT_UNITS = {{
  weight: [['tons', 2240], ['cwt', 112], ['lb', 1]], grain: [['quarters', 8], ['bushels', 1]],
  liquid: [['gallons', 1]], proof_gallons: [['proof gallons', 1]], timber_cubic: [['loads', 50], ['cubic feet', 1]],
  count: [['number', 1]], pairs: [['pairs', 1]], pieces: [['pieces', 1]],
  length_yards: [['yards', 1]], area_square_yards: [['square yards', 1]],
}};
const OT_FAM = {{weight: 'Weight', grain: 'Grain measure', liquid: 'Liquid measure', proof_gallons: 'Proof spirit',
  timber_cubic: 'Timber measure', count: 'Number', pairs: 'Pairs', pieces: 'Pieces', length_yards: 'Length', area_square_yards: 'Area'}};
// every year-slice of the map data: the placed origins and the lines whose origin is not yet placed
function otSlices() {{
  const out = [];
  for (const p of MAPDATA.places) for (const [y, d] of Object.entries(p.y)) out.push([y, d]);
  for (const [y, d] of Object.entries(MAPDATA.unplaced)) out.push([y, d]);
  return out;
}}
// the unit families the chosen commodity's lines are counted in, most lines first
function otFamilies(set) {{
  const f = {{}};
  for (const [, d] of otSlices()) for (const c of d.c) if (set.has(c[0]) && c[3])
    for (const [k, [n]] of Object.entries(c[3])) f[k] = (f[k] || 0) + n;
  return Object.entries(f).sort((a, b) => b[1] - a[1]);
}}
// the concepts a chosen commodity stands for: its substance group (all its headings) or the one heading
function otConcepts(cid) {{
  if (!cid || cid === UNLINKED) return null;
  const br = (BY_ID[cid] || {{}}).br;
  if (otLevel !== 'sub' || !br || !(MAPDATA.subs || {{}})[br]) return new Set([cid]);
  return new Set(CONCEPTS.filter(c => c.br === br).map(c => c.id));
}}
function otWhat(cid) {{
  const br = (BY_ID[cid] || {{}}).br, set = otConcepts(cid);
  return set && set.size > 1 ? `${{MAPDATA.subs[br]}} (all ${{set.size}} headings)` : lmLabel(cid);
}}
const OT_HUES = ['#257de0', '#f47230', '#00b894', '#f2a600', '#ee7fac', '#008a17', '#6a4ce2'];
const OT_OTHER = '#9aa0a6', OT_UNPLACED = '#d5d8dc';
const OT_ERA = {{official: 'Official values (fixed rates)', real: 'Real values (computed)', declared: 'Declared values'}};
function otMeasureOf(d, cid, set, y) {{  // one year of one place (or of the not-yet-placed lines)
  const v = otM === 'v';
  if (otM === 'q') {{ const f = otYearFam ? otYearFam[y] : otFam;
    return d.c.reduce((a, c) => a + (set.has(c[0]) && c[3] && c[3][f] ? c[3][f][1] : 0), 0); }}
  if (cid === UNLINKED) return v ? (d.uv || 0) : (d.u || 0);
  if (set) return d.c.reduce((a, c) => a + (set.has(c[0]) ? (v ? c[2] : c[1]) : 0), 0);
  return v ? d.c.reduce((a, c) => a + c[2], 0) + (d.uv || 0) : d.n;
}}
function otSeries() {{
  const st = mapState, years = MAPDATA.years, rows = new Map();  // key -> {{label, vals: {{year: x}}}}
  const add = (key, label, y, x) => {{ if (!x) return; if (!rows.has(key)) rows.set(key, {{key, label, vals: {{}}}});
    const r = rows.get(key); r.vals[y] = (r.vals[y] || 0) + x; }};
  const set = otConcepts(st.concept);
  // A year with almost none of the commodity (under 2% of the middle year's value) has no shares worth showing:
  // its main trade is on pages not yet transcribed (tea in 1841) or was not entered in that ledger (tea before 1812).
  // Such years are drawn as outlines and do not count when the places are ranked.
  const vt = {{}}, thin = {{}};
  if (set) {{
    for (const [y, d] of otSlices()) for (const c of d.c) if (set.has(c[0])) vt[y] = (vt[y] || 0) + c[2];
    const vals = Object.values(vt).filter(x => x > 0).sort((a, b) => a - b), med = vals[Math.floor(vals.length / 2)] || 0;
    if (otScale === 'share' && med) for (const y of years) if ((vt[y] || 0) < 0.02 * med) thin[y] = [vt[y] || 0, med];
  }}
  // quantity only makes sense for one commodity; without one the chart counts value or lines
  const fams = set && otMeasure === 'q' ? otFamilies(set) : [];
  otM = otMeasure === 'q' ? (fams.length ? 'q' : 'v') : otMeasure;
  otFam = otM === 'q' ? (fams.find(f => f[0] === otUnit) || fams[0])[0] : '';
  // A year's shares do not depend on its unit, so in the share view each year is counted in the unit family most
  // of its lines use (wheat: grain measure to 1862, weight from 1865). The amount view keeps one family throughout.
  otYearFam = null;
  if (otM === 'q' && otScale === 'share' && fams.length > 1) {{
    const per = {{}};
    for (const [y, d] of otSlices()) for (const c of d.c) if (set.has(c[0]) && c[3])
      for (const [f, [n]] of Object.entries(c[3])) {{ const k = per[y] || (per[y] = {{}}); k[f] = (k[f] || 0) + n; }}
    otYearFam = {{}};
    for (const [y, k] of Object.entries(per)) otYearFam[y] = Object.entries(k).sort((a, b) => b[1] - a[1] || (a[0] === otFam ? -1 : 1))[0][0];
  }}
  if (st.place && !st.concept) {{
    for (const p of MAPDATA.places) if (p.q === st.place.q) for (const [y, d] of Object.entries(p.y)) {{
      for (const c of d.c) {{ const [sid, sl] = lmSector(c[0]); add(sid, sl, y, otM === 'v' ? c[2] : c[1]); }}
      add(UNLINKED, 'Not yet linked to a commodity', y, otM === 'v' ? (d.uv || 0) : (d.u || 0));
    }}
    const list = [...rows.values()].sort((a, b) => a.key === UNLINKED ? 1 : b.key === UNLINKED ? -1 : a.label.localeCompare(b.label));
    list.forEach(r => r.color = SECTOR_HUE[r.key] || SECTOR_HUE[UNLINKED]);
    return {{list, kind: 'sector', fams}};
  }}
  for (const p of MAPDATA.places) {{ const g = otJoin && p.g;
    for (const [y, d] of Object.entries(p.y)) add(g ? g[0] : p.q, g ? g[1] : p.l, y, otMeasureOf(d, st.concept, set, y)); }}
  const totals = {{}};
  for (const y of years) totals[y] = [...rows.values()].reduce((a, r) => a + (r.vals[y] || 0), 0)
    + otMeasureOf(MAPDATA.unplaced[y] || {{c: [], n: 0, u: 0, uv: 0}}, st.concept, set, y);
  // rank by the sum of yearly shares, so that a source important in the early ledgers is not swamped by later values
  const score = r => years.reduce((a, y) => a + (totals[y] && !thin[y] ? (r.vals[y] || 0) / totals[y] : 0), 0);
  const ranked = [...rows.values()].sort((a, b) => score(b) - score(a) || a.label.localeCompare(b.label));
  const top = ranked.slice(0, OT_HUES.length), rest = ranked.slice(OT_HUES.length);
  top.forEach((r, i) => r.color = OT_HUES[i]);
  const list = top;
  if (rest.length) {{
    const o = {{key: '_other', label: `Other places (${{rest.length}})`, vals: {{}}, color: OT_OTHER}};
    for (const r of rest) for (const [y, x] of Object.entries(r.vals)) o.vals[y] = (o.vals[y] || 0) + x;
    list.push(o);
  }}
  const u = {{key: '_unplaced', label: 'Origin not yet placed', vals: {{}}, color: OT_UNPLACED}};
  for (const [y, d] of Object.entries(MAPDATA.unplaced)) {{ const x = otMeasureOf(d, st.concept, set, y); if (x) u.vals[y] = x; }}
  if (Object.keys(u.vals).length) list.push(u);
  // for quantity: per year, the commodity's lines and how many of them have an amount in the chosen unit
  const cover = {{}};
  if (otM === 'q') for (const [y, d] of otSlices()) for (const c of d.c) if (set.has(c[0])) {{
    const k = cover[y] || (cover[y] = [0, 0]);
    const f = otYearFam ? otYearFam[y] : otFam;
    k[1] += c[1]; if (c[3] && c[3][f]) k[0] += c[3][f][0];
  }}
  return {{list, kind: 'place', fams, cover, thin}};
}}
function drawOverTime() {{
  const box = document.getElementById('ot-chart');
  if (!MAPDATA || !box) return;
  const st = mapState, share = otScale === 'share';
  const {{list, kind, fams, cover, thin: thinAll}} = otSeries();
  const v = otM === 'v', q = otM === 'q';
  const years = MAPDATA.years, partial = {{}}, measures = MAPDATA.measures || {{}};
  // the unit picker: shown only when quantities are charted, listing the commodity's unit families
  const usel = document.getElementById('ot-unit');
  usel.style.display = q && !otYearFam ? '' : 'none';
  usel.innerHTML = fams.map(([f, n]) => `<option value="${{f}}">${{OT_FAM[f] || f}} (${{lmNum(n)}} lines)</option>`).join('');
  if (q) usel.value = otFam;
  const tot = {{}};
  years.forEach(y => tot[y] = list.reduce((a, r) => a + (r.vals[y] || 0), 0));
  // quantities: rescale from the base unit to the largest unit in which the biggest year still comes to ten or more
  // (each unit family on its own, when the share view counts years in different families)
  let unit = '';
  const unitOf = {{}}, famOf = y => (otYearFam && otYearFam[y]) || otFam, runs = [];
  if (q) {{
    for (const f of [...new Set(years.map(famOf))]) {{
      const ys = years.filter(y => famOf(y) === f && tot[y]);
      const big = Math.max(0, ...ys.map(y => tot[y]));
      const [name, div] = OT_UNITS[f].find(([, d]) => big / d >= 10) || OT_UNITS[f][OT_UNITS[f].length - 1];
      if (f === otFam) unit = name;
      for (const y of ys) {{ unitOf[y] = name; for (const r of list) if (r.vals[y]) r.vals[y] /= div; tot[y] /= div; }}
    }}
    // runs of years counted in one family, for the subtitle: "grain measure 1809-1862, weight 1865-1899"
    for (const y of years.filter(y => tot[y])) {{
      const f = famOf(y), last = runs[runs.length - 1];
      if (last && last.f === f) last.to = y; else runs.push({{f, from: y, to: y}});
    }}
  }}
  const mixed = runs.length > 1;
  const thin = {{}};  // years too thin to share out (see otSeries), among those with a bar
  for (const [y, t] of Object.entries(thinAll || {{}})) if (tot[y]) thin[y] = t;
  const anyThin = Object.keys(thin).length > 0;
  const what = st.concept ? otWhat(st.concept) : 'all goods';
  document.getElementById('ot-title').textContent = kind === 'sector'
    ? `What came from ${{st.place.l}}, by sector, over time`
    : `Where ${{st.concept ? otWhat(st.concept) : 'imports'}} came from, over time` + (st.concept ? '' : ' (all goods)');
  const mname = q ? (mixed ? 'quantity' : `quantity (${{unit}})`) : v ? 'value' : 'ledger lines';
  let sub = (share ? `Each bar is one year: the share of its ${{mname}} from each ${{kind === 'sector' ? 'sector' : 'place'}}. `
      : `Each bar is one year, in ${{q ? unit : v ? 'pounds' : 'ledger lines'}}. `);
  if (q) {{
    const all = Object.values(cover).reduce((a, k) => a + k[1], 0), inu = Object.values(cover).reduce((a, k) => a + k[0], 0);
    const none = years.filter(y => cover[y] && cover[y][1] && !cover[y][0]);
    const fl = f => (OT_FAM[f] || f).toLowerCase();
    if (mixed) sub += 'The ledgers change the unit, and the shares within a year do not depend on it, so each year is counted in the unit '
      + 'most of its lines use: ' + runs.map(r => `${{fl(r.f)}} ${{r.from === r.to ? r.from : r.from + '–' + r.to}}`).join(', ')
      + '. To compare amounts, show the amount, one unit at a time. ';
    sub += `${{(100 * inu / all).toFixed(0)}}% of this commodity's ledger lines give an amount ${{mixed ? 'in the unit of their year' : 'by ' + fl(otFam)}}; `
      + 'lines in other units or with an amount that could not be read are left out' + (fams.length > 1 && !mixed ? ' (choose another unit above)' : '') + '. '
      + (none.length ? `No amounts ${{mixed ? '' : 'in this unit '}}for ${{none.join(', ')}}${{none.includes('1870') ? ' (the 1870 ledger gives values only)' : ''}}. ` : '');
  }} else if (otMeasure === 'q') {{
    sub += st.concept ? 'This commodity has no amounts in a unit the chart can add up, so it is shown by value. '
      : 'Quantities can only be added up for one commodity: choose one to see them. Until then the chart shows value. ';
  }}
  if (anyThin) sub += 'Dashed outlines are years with almost none of it in the transcribed pages (under 2% of the middle year), '
    + 'where its main trade is on pages not yet transcribed or was not entered in that ledger: their shares would mislead. ';
  const wh = Object.keys(MAPDATA.withheld || {{}});
  if (kind === 'place') sub += otJoin
    ? 'Places are joined by the present-day country that holds their main ports (Hanover, Hamburg and the Hanseatic Towns '
      + 'with Germany; Bengal, Bombay, Madras and the Company’s territories as India); a heading that spans several countries today '
      + '(Prussia, the Ottoman Empire, East Indies and China) stays as printed. Point at a name to see what it joins. '
    : 'Places are shown as the ledgers name them, so one country can appear under several names over time. ';
  sub += 'Only years transcribed in full have a bar' + (wh.length ? ` (${{wh.join(', ')}} are partly transcribed and left out for now)` : '') + '.'
    + (v ? ' The measure of value changes in 1857 and 1875 (marked above the bars).' : '')
    + (kind === 'place' ? ' Click a bar to show that year on the map; click a name to select the place.' : ' Click a bar to show that year.');
  document.getElementById('ot-sub').textContent = sub;
  // legend: names in stack order, bottom first
  const leg = document.getElementById('ot-legend');
  leg.innerHTML = '';
  list.forEach(r => {{
    const s = document.createElement('span');
    const sw = document.createElement('span');
    sw.style.cssText = `display:inline-block;width:10px;height:10px;border-radius:2px;vertical-align:-1px;margin-right:5px;background:${{r.color}}`;
    s.appendChild(sw); s.appendChild(document.createTextNode(r.label));
    // a joined country is several places: its name selects none of them (choose one on the map)
    const mem = kind === 'place' && otJoin ? MAPDATA.places.filter(p => p.g && p.g[0] === r.key) : [];
    const pl = kind === 'place' && !mem.length && MAPDATA.places.find(p => p.q === r.key);
    if (mem.length) s.title = 'Joined: ' + [...new Set(mem.map(p => p.l))].join(', ');
    if (pl) {{ s.style.cursor = 'pointer'; s.title = 'Select this place';
      if (st.place && st.place.q === r.key) s.style.fontWeight = '700';
      s.onclick = () => {{ st.place = st.place && st.place.q === r.key ? null : pl; drawLinked(); }}; }}
    leg.appendChild(s);
  }});
  if (anyThin) {{
    const tk = document.createElement('span');
    tk.innerHTML = '<span style="display:inline-block;width:10px;height:10px;border-radius:2px;vertical-align:-1px;margin-right:5px;border:1px dashed #9aa0a6;box-sizing:border-box"></span>Dashed: too little of it that year to share out';
    tk.style.color = 'var(--muted)'; leg.appendChild(tk);
  }}
  // geometry
  const W = box.clientWidth, H = box.clientHeight, M = {{l: 52, r: 10, t: v ? 22 : 8, b: 30}};
  const pw = W - M.l - M.r, ph = H - M.t - M.b;
  const y0 = +years[0] - 1, y1 = +years[years.length - 1] + 1;
  const X = y => M.l + (y - y0 + 0.5) / (y1 - y0 + 1) * pw;
  const bw = Math.max(3, Math.min(24, 0.8 * pw / (y1 - y0 + 1)));
  const max = share ? 1 : Math.max(1, ...years.map(y => tot[y]));
  // a clean step for about four gridlines, and a top that is a whole number of steps
  const step = share ? 0.25 : (m => {{ const e = Math.pow(10, Math.floor(Math.log10(m))), f = m / e;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * e; }})(max / 4);
  const nTicks = share ? 4 : Math.max(1, Math.ceil(max / step - 1e-9)), top = step * nTicks;
  const Y = x => M.t + ph - x / top * ph;
  const compact = n => n >= 1e6 ? (n / 1e6).toLocaleString('en-GB', {{maximumFractionDigits: 1}}) + 'M'
    : n >= 1e4 ? (n / 1e3).toLocaleString('en-GB', {{maximumFractionDigits: 0}}) + 'K' : n.toLocaleString('en-GB');
  const fnum = n => q && n < 100 ? n.toLocaleString('en-GB', {{maximumFractionDigits: 1}}) : lmNum(n);
  const fmtAmt = (n, y) => q ? fnum(n) + ' ' + (unitOf[y] || unit) : v ? '£' + lmNum(n) : lmNum(n) + (Math.round(n) === 1 ? ' line' : ' lines');
  let svg = `<svg width="${{W}}" height="${{H}}" role="img" aria-label="${{esc(document.getElementById('ot-title').textContent)}}" style="display:block;font-family:system-ui,-apple-system,'Segoe UI',sans-serif">`;
  // gridlines and y ticks
  for (let i = 0; i <= nTicks; i++) {{
    const val = step * i, yy = Y(val);
    svg += `<line x1="${{M.l}}" x2="${{W - M.r}}" y1="${{yy}}" y2="${{yy}}" stroke="${{i ? 'var(--grid)' : 'var(--axis)'}}" stroke-width="1"/>`;
    svg += `<text x="${{M.l - 6}}" y="${{yy + 3.5}}" text-anchor="end" font-size="10.5" fill="var(--muted)" style="font-variant-numeric:tabular-nums">${{share ? Math.round(val * 100) + '%' : (v ? '£' : '') + compact(val)}}</text>`;
  }}
  // decade ticks
  for (let d = Math.ceil(y0 / 10) * 10; d <= y1; d += 10)
    svg += `<text x="${{X(d)}}" y="${{H - M.b + 16}}" text-anchor="middle" font-size="10.5" fill="var(--muted)">${{d}}</text>`
      + `<line x1="${{X(d)}}" x2="${{X(d)}}" y1="${{M.t + ph}}" y2="${{M.t + ph + 4}}" stroke="#c2c2c2"/>`;
  // where the measure of value changes
  if (v) {{
    let start = 0;
    for (let i = 1; i <= years.length; i++) {{
      if (i < years.length && measures[years[i]] === measures[years[start]]) continue;
      const a = start ? (X(+years[start - 1]) + X(+years[start])) / 2 : M.l;
      const b = i < years.length ? (X(+years[i - 1]) + X(+years[i])) / 2 : W - M.r;
      if (start) svg += `<line x1="${{a}}" x2="${{a}}" y1="${{M.t - 14}}" y2="${{M.t + ph}}" stroke="#c2c2c2" stroke-width="1"/>`;
      const lab = OT_ERA[measures[years[start]]] || '';
      if (b - a > 60) svg += `<text x="${{(Math.max(a, M.l) + b) / 2}}" y="${{M.t - 7}}" text-anchor="middle" font-size="10.5" fill="var(--muted)">${{esc(lab)}}</text>`;
      start = i;
    }}
  }}
  // bars: stack bottom-up in legend order, 2px surface gap between segments, rounded top
  for (const y of years) {{
    const t = tot[y]; if (!t) continue;
    const x = X(+y) - bw / 2, op = partial[y] ? 0.4 : 1, chosen = st.year === y;
    let acc = thin[y] ? 1 : 0;
    const segs = thin[y] ? [] : list.filter(r => r.vals[y] > 0);
    if (thin[y]) svg += `<rect x="${{x + 0.5}}" y="${{Y(1) + 0.5}}" width="${{bw - 1}}" height="${{Y(0) - Y(1) - 1}}" fill="none" stroke="#9aa0a6" stroke-width="1" stroke-dasharray="3 3" rx="2"/>`;
    segs.forEach((r, i) => {{
      const val = share ? r.vals[y] / t : r.vals[y];
      const yb = Y(acc), yt = Y(acc + val); acc += val;
      let h = yb - yt - (i ? 2 : 0); const yTop = yt;
      if (h <= 0.4) return;
      const last = i === segs.length - 1, rr = last ? Math.min(3, bw / 2, h) : 0;
      svg += rr ? `<path d="M${{x}},${{yTop + h}}V${{yTop + rr}}Q${{x}},${{yTop}} ${{x + rr}},${{yTop}}H${{x + bw - rr}}Q${{x + bw}},${{yTop}} ${{x + bw}},${{yTop + rr}}V${{yTop + h}}Z" fill="${{r.color}}" opacity="${{op}}"/>`
        : `<rect x="${{x}}" y="${{yTop}}" width="${{bw}}" height="${{h}}" fill="${{r.color}}" opacity="${{op}}"/>`;
    }});
    if (chosen) svg += `<rect x="${{x - 2.5}}" y="${{Y(acc) - 2.5}}" width="${{bw + 5}}" height="${{Y(0) - Y(acc) + 5}}" fill="none" stroke="var(--title)" stroke-width="1.5" rx="2"/>`;
    // hit target: the whole column, wider than the bar
    const hw = Math.max(bw + 4, 12);
    svg += `<rect class="ot-hit" data-y="${{y}}" x="${{X(+y) - hw / 2}}" y="${{M.t}}" width="${{hw}}" height="${{ph}}" fill="transparent" tabindex="0" style="cursor:pointer;outline:none"/>`;
  }}
  svg += '</svg>';
  box.innerHTML = svg;
  const tip = y => {{
    const t = tot[y], rows = list.filter(r => r.vals[y] > 0).slice().reverse();
    const head = `<strong>${{y}}</strong> · ${{esc(what)}} · ${{fmtAmt(t, y)}}`
      + (v && measures[y] ? `<br><span style="color:var(--muted)">${{esc(OT_ERA[measures[y]])}}</span>` : '')
      + (partial[y] ? `<br><span style="color:var(--muted)">Only ${{partial[y][0]}} of ${{partial[y][1]}} parts of this ledger transcribed</span>` : '')
      + (q && cover[y] && cover[y][0] < cover[y][1] ? `<br><span style="color:var(--muted)">${{lmNum(cover[y][0])}} of ${{lmNum(cover[y][1])}} lines give an amount in ${{mixed ? (OT_FAM[famOf(y)] || '').toLowerCase() : 'this unit'}}</span>` : '');
    if (thin[y]) return head + `<br>Only £${{lmNum(thin[y][0])}} of it in this year's transcribed pages, against £${{lmNum(thin[y][1])}} `
      + 'in the middle year: too little to say where it came from.';
    return head + '<br>' + rows.map(r => `<span style="display:inline-block;width:10px;height:2px;background:${{r.color}};vertical-align:3px;margin-right:5px"></span>`
      + `<strong>${{share ? (100 * r.vals[y] / t).toFixed(1) + '%' : fmtAmt(r.vals[y], y)}}</strong> ${{esc(r.label)}}`).join('<br>');
  }};
  box.querySelectorAll('.ot-hit').forEach(el => {{
    const y = el.dataset.y;
    if (thin[y]) el.setAttribute('aria-label', `${{y}}: too little of it in the transcribed pages to show where it came from`);
    else el.setAttribute('aria-label', `${{y}}: ` + list.filter(r => r.vals[y] > 0).map(r => `${{r.label}} ${{share ? (100 * r.vals[y] / tot[y]).toFixed(1) + '%' : fmtAmt(r.vals[y], y)}}`).join('; '));
    el.onpointermove = ev => lmTip(ev, tip(y));
    el.onpointerleave = () => lmTip(null);
    el.onfocus = () => {{ const b = el.getBoundingClientRect(); lmTip({{clientX: b.right, clientY: b.top + 40}}, tip(y)); }};
    el.onblur = () => lmTip(null);
    const pick = () => {{ st.year = st.year === y ? '' : y; document.getElementById('map-year').value = st.year; lmTip(null); drawLinked(); }};
    el.onclick = pick; el.onkeydown = ev => {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); pick(); }} }};
  }});
  // the same figures as a table
  const tb = document.getElementById('ot-table');
  tb.innerHTML = '<thead><tr><th>Year</th>' + list.map(r => `<th style="text-align:right">${{esc(r.label)}}</th>`).join('')
    + `<th style="text-align:right">Total${{q && !mixed ? ' (' + unit + ')' : ''}}</th></tr></thead><tbody>` + years.filter(y => tot[y]).map(y => `<tr><td>${{y}}${{partial[y] ? ' (part)' : ''}}${{thin[y] ? ' (too little to share out)' : ''}}</td>`
    + list.map(r => `<td style="text-align:right">${{r.vals[y] ? (share ? (100 * r.vals[y] / tot[y]).toFixed(1) + '%' : fnum(r.vals[y])) : ''}}</td>`).join('')
    + `<td style="text-align:right">${{v ? '£' : ''}}${{fnum(tot[y])}}${{q && mixed ? ' ' + unitOf[y] : ''}}</td></tr>`).join('') + '</tbody>';
}}
// The same figures as a table: places for a chosen commodity, otherwise commodities for the chosen place
function drawLinkedTable() {{
  const st = mapState, right = v => `<td style="text-align:right">${{v}}</td>`;
  let rows, first, title;
  if (st.concept) {{
    rows = MAPDATA.places.map(p => [esc(p.l), placeMeasure(p, st.concept)]).filter(r => r[1] > 0);
    first = 'Place'; title = `Where ${{lmLabel(st.concept)}} came from, ${{st.year || 'all years'}}`;
  }} else {{
    rows = [...commodityTotals(st.place)].map(([cid, v]) => [cid === UNLINKED ? esc(lmLabel(cid))
      : `<span class="badge b-comb" style="cursor:pointer" onclick="jumpToConcept('${{cid}}')">${{cid}}</span> ${{esc(lmLabel(cid))}}`, v]).filter(r => r[1] > 0);
    first = 'Commodity'; title = `Commodities from ${{st.place ? st.place.l : 'all places'}}, ${{st.year || 'all years'}}`;
  }}
  rows.sort((a, b) => b[1] - a[1]);
  const total = rows.reduce((a, r) => a + r[1], 0);
  document.getElementById('lm-table-title').textContent = title + (rows.length > 40 ? ` (largest 40 of ${{lmNum(rows.length)}})` : '');
  document.getElementById('lm-thead').innerHTML = `<tr><th>${{first}}</th><th style="text-align:right">${{st.measure === 'v' ? 'Value (£)' : 'Ledger lines'}}</th><th style="text-align:right">Share</th></tr>`;
  document.getElementById('lm-tbody').innerHTML = rows.slice(0, 40).map(r => `<tr><td>${{r[0]}}</td>` + right(lmNum(r[1])) + right((100 * r[1] / total).toFixed(1) + '%') + '</tr>').join('');
}}

// ---- Supplying ports: for the ledger year linked to Urquhart (1910), the ports of each origin that Urquhart lists as
// exporting the chosen commodity. Loaded only when that year and a commodity are chosen.
const SP_YEAR = '{sp_stats["year"]}';
let SP = null, SPLOAD = null, SPLAYER = null, spWeak = false, spTok = 0;
const SP_SAME = 2;     // match levels 0-1 name this commodity (its own concept, or one curated as the same goods)
const SP_STRONG = 5;   // match levels 0-4 are strong evidence; 5 and 6 are weak
const SP_LEVEL = ['names this commodity', 'names the same goods under another heading',
  'names goods this heading includes', 'names the class of goods it belongs to', 'names other goods of the same class',
  'names goods of the same broad sector only (weak)', "names goods the ledger's catch-all heading may include (weak)"];
const SP_STATUS = ['', 'No port of this origin in Urquhart lists these goods.', 'Urquhart prints no export lists for its ports.',
  'No ports of this origin in Urquhart.', 'No ports of this origin in Urquhart.'];
const spDot = lv => lv < SP_SAME ? {{radius: 4.5, color: '#111', weight: 1.2, fillColor: '#111', fillOpacity: 1}}
  : lv < SP_STRONG ? {{radius: 4.5, color: '#111', weight: 1.8, fillColor: '#fff', fillOpacity: 1}}
  : {{radius: 3.5, color: '#777', weight: 1.2, fillColor: '#fff', fillOpacity: 0.7, dashArray: '2 2'}};
const spKey = lv => `<svg width="11" height="11" style="vertical-align:-1px"><circle cx="5.5" cy="5.5" r="${{lv < SP_STRONG ? 4 : 3.5}}" fill="${{spDot(lv).fillColor}}" stroke="${{spDot(lv).color}}" stroke-width="${{spDot(lv).weight}}"${{lv >= SP_STRONG ? ' stroke-dasharray="2 2"' : ''}}/></svg>`;
async function drawSupply() {{
  const st = mapState, bar = document.getElementById('sp-bar'), sec = document.getElementById('sp-section'), tok = ++spTok;
  if (SPLAYER) {{ SPLAYER.remove(); SPLAYER = null; }}
  if (!SP_YEAR || st.year !== SP_YEAR) {{ bar.style.display = 'none'; sec.style.display = 'none'; return; }}
  bar.style.display = '';
  if (!st.concept || st.concept === UNLINKED) {{
    sec.style.display = 'none';
    bar.innerHTML = `<strong>Ports, ${{SP_YEAR}}:</strong> choose a commodity in the treemap to see the ports of each origin that Urquhart's <em>Dues and Charges on Shipping</em> (1910) lists as exporting it.`;
    return;
  }}
  if (!SP) {{
    bar.textContent = 'Loading ports...';
    try {{ SP = await (SPLOAD = SPLOAD || fetch('data/cust4-supplying-ports.json').then(r => r.json())); }}
    catch (e) {{ SPLOAD = null; bar.textContent = 'The ports could not be loaded.'; return; }}
  }}
  if (tok !== spTok) return;   // the selection changed while loading
  const inPlace = o => !st.place || SP.origins[o][1] === st.place.q;
  const links = (SP.links[st.concept] || []).filter(l => inPlace(l[0]));
  // one dot per port, at its strongest match
  const best = new Map();
  for (const [o, p, lv, term] of links) {{ const b = best.get(p); if (!b || lv < b.lv) best.set(p, {{lv, term, o}}); }}
  const count = [0, 0, 0];
  for (const b of best.values()) count[b.lv < SP_SAME ? 0 : b.lv < SP_STRONG ? 1 : 2]++;
  SPLAYER = L.layerGroup().addTo(LMAP);
  [...best].filter(([p, b]) => SP.ports[p][2] !== null && (spWeak || b.lv < SP_STRONG))
    .sort((a, b) => b[1].lv - a[1].lv).forEach(([p, b]) => {{
      const port = SP.ports[p];
      L.circleMarker([port[2], port[3]], {{...spDot(b.lv), pane: 'spPorts'}})
        .bindTooltip(`<strong>${{esc(port[1])}}</strong><br>Urquhart (1910) lists “${{esc(b.term)}}” among its exports, which ${{SP_LEVEL[b.lv]}}.`
          + `<br><span style="color:var(--muted)">Ledger origin: ${{esc(SP.origins[b.o][0])}}<br>Click for Urquhart's entry</span>`)
        .on('click', e => poUrquhart(port[0], e.target))
        .addTo(SPLAYER);
    }});
  const label = esc(lmLabel(st.concept));
  bar.innerHTML = `<strong>Ports, from Urquhart (1910):</strong> `
    + `${{spKey(0)}} names ${{label}} (${{count[0]}}) &nbsp; ${{spKey(1)}} names its class or related goods (${{count[1]}}) &nbsp; `
    + `<label style="cursor:pointer">${{spKey(3)}} <input type="checkbox" ${{spWeak ? 'checked' : ''}} onchange="spWeak = this.checked; drawSupply()" style="vertical-align:-2px"> weak matches (${{count[2]}})</label>`
    + ` · Evidence that a port handled such goods in 1910, not a record of the ${{SP_YEAR}} cargoes. Click a port for Urquhart's entry.`;
  // the table: every ledger origin of the commodity, with its ports
  const flows = SP.flows[st.concept] || [], total = flows.reduce((a, f) => a + f[1], 0);
  const byOrigin = new Map();
  for (const [o, p, lv] of links) {{ const m = byOrigin.get(o) || new Map(); if (!m.has(p) || lv < m.get(p)) m.set(p, lv); byOrigin.set(o, m); }}
  const rows = flows.filter(f => inPlace(f[0])).sort((a, b) => b[1] - a[1]);
  document.getElementById('sp-title').textContent = `Ports that may have supplied ${{lmLabel(st.concept)}}, ${{SP_YEAR}}`
    + (st.place ? ' — ' + st.place.l : '');
  document.getElementById('sp-tbody').innerHTML = rows.map(([o, v, stt]) => {{
    const ports = [...(byOrigin.get(o) || [])].filter(([p, lv]) => spWeak || lv < SP_STRONG)
      .sort((a, b) => a[1] - b[1] || SP.ports[a[0]][1].localeCompare(SP.ports[b[0]][1]));
    const weakOnly = !ports.length && [...(byOrigin.get(o) || [])].length;
    const cell = ports.length ? ports.map(([p, lv]) => lv === 0 ? `<strong>${{esc(SP.ports[p][1])}}</strong>`
        : lv < SP_STRONG ? esc(SP.ports[p][1]) : `<span style="color:var(--muted)">${{esc(SP.ports[p][1])}}</span>`).join(', ')
      : `<span style="color:var(--muted)">${{weakOnly ? 'Weak matches only (tick “weak matches” above to show them).' : SP_STATUS[stt] || ''}}</span>`;
    return `<tr><td>${{esc(SP.origins[o][0])}}</td><td style="text-align:right">${{lmNum(v)}}</td>`
      + `<td style="text-align:right">${{total ? (100 * v / total).toFixed(1) + '%' : ''}}</td><td>${{cell}}</td></tr>`;
  }}).join('') || '<tr><td colspan="4" style="color:var(--muted)">No ledger origin of this commodity in this selection.</td></tr>';
  sec.style.display = '';
}}

// ---- Timber Trades Journal: linked port map and treemap (shipment counts) ----
let TT = null, TTMAP = null, TTLAYER = null;
const ttState = {{year: '', port: null, form: null}};
const TT_OUT = '#2a78d6', TT_IN = '#eb6834';
async function openTimber() {{
  if (TTMAP) {{ TTMAP.invalidateSize(); return; }}
  const note = document.getElementById('tt-note');
  note.textContent = 'Loading map...';
  try {{
    if (!window.L) {{
      await loadOnce('link', {{rel: 'stylesheet', href: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'}});
      await loadOnce('script', {{src: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'}});
    }}
    TT = await (await fetch('data/ttj-timber.json')).json();
  }} catch (e) {{ note.textContent = 'The map could not be loaded (it needs an internet connection).'; return; }}
  const perYear = {{}};
  TT.routes.forEach(r => perYear[r[2]] = (perYear[r[2]] || 0) + r[3]);
  const years = Object.keys(perYear).sort();
  ttState.year = years.slice().sort((a, b) => perYear[b] - perYear[a])[0];
  const sel = document.getElementById('tt-year');
  sel.innerHTML = years.map(y => `<option value="${{y}}">${{y}} (${{lmNum(perYear[y])}})</option>`).join('') + '<option value="">All years</option>';
  sel.value = ttState.year;
  TTMAP = L.map('tt-map', {{worldCopyJump: true}}).setView([52, -15], 3);
  L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{maxZoom: 10,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}}).addTo(TTMAP);
  window.addEventListener('resize', () => {{ if (document.getElementById('tab-timber').classList.contains('active')) drawTimberTreemap(); }});
  drawTimber();
}}
const ttYear = y => !ttState.year || String(y) === ttState.year;
const ttShips = n => lmNum(n) + (n === 1 ? ' shipment' : ' shipments');
function drawTimber() {{
  const st = ttState;
  const chip = (label, clear) => `<span style="display:inline-block;background:var(--accent-soft);border:1px solid var(--border);border-radius:12px;padding:1px 4px 1px 9px;margin-left:6px">${{label}} <button onclick="${{clear}}" title="Clear" style="border:0;background:none;cursor:pointer;color:var(--accent);font-weight:700">×</button></span>`;
  document.getElementById('tt-selection').innerHTML =
    (st.port !== null ? chip('Port: <strong>' + esc(TT.ports[st.port].n) + '</strong>', 'ttState.port=null;drawTimber()') : '')
    + (st.form !== null ? chip('Product: <strong>' + esc(TT.forms[st.form].f) + '</strong>', 'ttState.form=null;drawTimber()') : '');
  document.getElementById('tt-note').textContent = 'Circle area and box area follow the number of shipments.'
    + (st.year ? '' : ' All years: mostly odd years, so not an even run.');
  // per-port totals for the current view
  const out = new Map(), inn = new Map(), lines = [];
  const add = (m, k, n) => m.set(k, (m.get(k) || 0) + n);
  if (st.form !== null) {{
    for (const r of TT.pc) if (r[2] === st.form && ttYear(r[3])) add(r[1] ? inn : out, r[0], r[4]);
  }} else if (st.port !== null) {{
    for (const r of TT.routes) if (ttYear(r[2])) {{
      if (r[0] === st.port) {{ add(inn, r[1], r[3]); }}
      else if (r[1] === st.port) {{ add(out, r[0], r[3]); }}
    }}
    for (const [k, n] of inn) lines.push([st.port, k, n]);
    for (const [k, n] of out) lines.push([k, st.port, n]);
  }} else {{
    for (const r of TT.routes) if (ttYear(r[2])) {{ add(out, r[0], r[3]); add(inn, r[1], r[3]); }}
  }}
  if (TTLAYER) TTLAYER.remove();
  TTLAYER = L.layerGroup().addTo(TTMAP);
  const max = Math.max(1, ...out.values(), ...inn.values());
  if (lines.length) {{
    const lmax = Math.max(...lines.map(l => l[2])), me = TT.ports[st.port];
    lines.sort((a, b) => a[2] - b[2]).forEach(([a, b, n]) => {{
      const o = TT.ports[a], d = TT.ports[b];
      L.polyline([[o.lat, o.lon], [d.lat, d.lon]], {{color: '#44505c', weight: 0.6 + 4 * Math.sqrt(n / lmax), opacity: 0.35, interactive: false}}).addTo(TTLAYER);
    }});
    L.circleMarker([me.lat, me.lon], {{radius: 7, color: '#111', weight: 2.5, fillColor: '#fff', fillOpacity: 1}})
      .bindTooltip(`<strong>${{esc(me.n)}}</strong> (chosen)`).on('click', () => {{ st.port = null; drawTimber(); }}).addTo(TTLAYER);
  }}
  const marks = [];
  for (const [k, n] of out) marks.push([k, n, TT_OUT, 'loaded']);
  for (const [k, n] of inn) marks.push([k, n, TT_IN, 'arrived']);
  marks.sort((a, b) => b[1] - a[1]).forEach(([k, n, hue, word]) => {{
    const p = TT.ports[k];
    L.circleMarker([p.lat, p.lon], {{radius: 2.5 + 22 * Math.sqrt(n / max), color: '#fff', weight: 1, fillColor: hue, fillOpacity: 0.72}})
      .bindTooltip(`<strong>${{ttShips(n)}}</strong> ${{word}}<br>${{esc(p.n)}}` + (p.w && p.w !== p.n ? ` <span style="color:var(--muted)">(${{esc(p.w)}})</span>` : ''))
      .on('click', () => {{ st.port = k; st.form = null; drawTimber(); }})
      .addTo(TTLAYER);
  }});
  drawTimberTreemap(); drawTimberTable(out, inn);
}}
function ttFormTotals() {{
  const st = ttState, tot = new Map();
  // for one port: every product it shipped or received; otherwise arrivals, so each cargo is counted once
  for (const r of TT.pc) if (ttYear(r[3]) && (st.port !== null ? r[0] === st.port : r[1] === 1)) tot.set(r[2], (tot.get(r[2]) || 0) + r[4]);
  return tot;
}}
function drawTimberTreemap() {{
  const st = ttState, box = document.getElementById('tt-tm'), tot = ttFormTotals();
  const grand = [...tot.values()].reduce((a, b) => a + b, 0);
  document.getElementById('tt-tm-title').textContent = (st.port !== null ? 'Products at ' + TT.ports[st.port].n : 'Products arriving at all ports')
    + ', ' + (st.year || 'all years') + (grand ? ' — ' + lmNum(grand) + ' cargo mentions' : '');
  box.innerHTML = '';
  if (!grand) {{ box.innerHTML = '<div style="padding:16px;color:var(--muted)">Nothing recorded for this selection.</div>'; return; }}
  const items = [...tot].map(([f, v]) => ({{f, v}})).sort((a, b) => b.v - a.v);
  for (const k of squarify(items, 0, 0, box.clientWidth, box.clientHeight)) {{
    const w = k.w - 2, h = k.h - 2; if (w < 1 || h < 1) continue;
    const cell = document.createElement('div'), chosen = st.form === k.f, form = TT.forms[k.f];
    cell.style.cssText = `position:absolute;left:${{k.x + 1}}px;top:${{k.y + 1}}px;width:${{w}}px;height:${{h}}px;box-sizing:border-box;overflow:hidden;cursor:pointer;white-space:pre-line;`
      + `background:color-mix(in srgb, #008300 ${{st.form !== null && !chosen ? 12 : 30}}%, var(--surface));outline:${{chosen ? '2.5px solid var(--title)' : 'none'}};outline-offset:-2px;`
      + 'font-size:10.5px;line-height:1.2;color:var(--title);padding:2px 3px';
    if (w > 44 && h > 15) cell.textContent = form.f + (h > 30 ? '\\n' + lmNum(k.v) : '');
    cell.tabIndex = 0;
    const tip = `<strong>${{lmNum(k.v)}}</strong> (${{(100 * k.v / grand).toFixed(1)}}%)<br>${{esc(form.f)}}`
      + (form.l ? `<br><span style="color:var(--muted)">Concept: ${{esc(form.l)}}</span>` : '<br><span style="color:var(--muted)">No concept yet</span>');
    cell.onpointermove = ev => {{ cell.style.filter = 'brightness(0.93)'; lmTip(ev, tip); }};
    cell.onpointerleave = () => {{ cell.style.filter = ''; lmTip(null); }};
    const pick = () => {{ st.form = chosen ? null : k.f; st.port = null; lmTip(null); drawTimber(); }};
    cell.onclick = pick; cell.onkeydown = ev => {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); pick(); }} }};
    cell.setAttribute('aria-label', form.f + ', ' + lmNum(k.v));
    box.appendChild(cell);
  }}
}}
function drawTimberTable(out, inn) {{
  const st = ttState, right = v => `<td style="text-align:right">${{v}}</td>`, yr = st.year || 'all years';
  let title, head, rows;
  if (st.port === null && st.form === null) {{
    const tot = ttFormTotals(), g = [...tot.values()].reduce((a, b) => a + b, 0);
    title = `Products arriving at all ports, ${{yr}}`; head = ['Product', 'Concept in the vocabulary', 'Cargo mentions', 'Share'];
    rows = [...tot].sort((a, b) => b[1] - a[1]).map(([f, v]) => [esc(TT.forms[f].f),
      TT.forms[f].c ? `<span class="badge b-comb" style="cursor:pointer" onclick="jumpToConcept('${{TT.forms[f].c}}')">${{TT.forms[f].c}}</span> ${{esc(TT.forms[f].l)}}` : '<span style="color:var(--muted)">none yet</span>',
      lmNum(v), (100 * v / g).toFixed(1) + '%']);
  }} else {{
    const what = st.form !== null ? TT.forms[st.form].f : TT.ports[st.port].n;
    title = st.form !== null ? `Ports shipping and receiving ${{what}}, ${{yr}}` : `Ports trading with ${{what}}, ${{yr}}`;
    head = ['Port', 'Role', 'Shipments', ''];
    rows = [...[...out].map(([k, n]) => [k, n, 'port of loading']), ...[...inn].map(([k, n]) => [k, n, 'port of arrival'])]
      .sort((a, b) => b[1] - a[1]).map(([k, n, role]) => [esc(TT.ports[k].n), role, lmNum(n), '']);
  }}
  document.getElementById('tt-table-title').textContent = title + (rows.length > 40 ? ` (largest 40 of ${{lmNum(rows.length)}})` : '');
  document.getElementById('tt-thead').innerHTML = '<tr>' + head.map((h, i) => `<th${{i > 1 ? ' style="text-align:right"' : ''}}>${{h}}</th>`).join('') + '</tr>';
  document.getElementById('tt-tbody').innerHTML = rows.slice(0, 40).map(r => `<tr><td>${{r[0]}}</td><td>${{r[1]}}</td>` + right(r[2]) + right(r[3]) + '</tr>').join('');
}}

// ---- Archives: linked map of places and treemap of commodities (pages naming a commodity) ----
let AR = null, ARMAP = null, ARLAYER = null;
const arState = {{coll: '', dec: '', place: null, concept: null}};
const arLabel = cid => (BY_ID[cid] || {{}}).l || AR.labels[cid] || cid;
const arPages = n => lmNum(n) + (n === 1 ? ' page' : ' pages');
const arDec = d => d ? d + 's' : 'undated';
async function openArchive() {{
  if (ARMAP) {{ ARMAP.invalidateSize(); return; }}
  const note = document.getElementById('ar-note');
  note.textContent = 'Loading map...';
  try {{
    if (!window.L) {{
      await loadOnce('link', {{rel: 'stylesheet', href: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'}});
      await loadOnce('script', {{src: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'}});
    }}
    AR = await (await fetch('data/archive-pages.json')).json();
  }} catch (e) {{ note.textContent = 'The map could not be loaded (it needs an internet connection).'; return; }}
  const perColl = {{}}, perDec = {{}};
  AR.cy.forEach(r => {{ perColl[r[0]] = (perColl[r[0]] || 0) + r[3]; perDec[r[1]] = (perDec[r[1]] || 0) + r[3]; }});
  document.getElementById('ar-coll').innerHTML = '<option value="">All collections</option>'
    + Object.keys(perColl).sort((a, b) => perColl[b] - perColl[a])
        .map(i => `<option value="${{i}}">${{esc(AR.collections[i].h)}} (${{lmNum(perColl[i])}})</option>`).join('');
  document.getElementById('ar-dec').innerHTML = '<option value="">All dates</option>'
    + Object.keys(perDec).map(Number).sort((a, b) => (a || 9999) - (b || 9999))
        .map(d => `<option value="${{d}}">${{arDec(d)}} (${{lmNum(perDec[d])}})</option>`).join('');
  ARMAP = L.map('ar-map', {{worldCopyJump: true}}).setView([18, 40], 2);
  L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{maxZoom: 9,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}}).addTo(ARMAP);
  window.addEventListener('resize', () => {{ if (document.getElementById('tab-archive').classList.contains('active')) drawArchiveTreemap(); }});
  drawArchive();
}}
const arKeep = r => (arState.coll === '' || String(r[0]) === arState.coll) && (arState.dec === '' || String(r[1]) === arState.dec);
// pages per commodity: all pages when no place is chosen, else the pages where the commodity stands near that place
function arConceptTotals() {{
  const st = arState, tot = new Map();
  if (st.place === null) {{ for (const r of AR.cy) if (arKeep(r)) tot.set(r[2], (tot.get(r[2]) || 0) + r[3]); }}
  else for (const r of AR.cp) if (arKeep(r) && r[3] === st.place) tot.set(r[2], (tot.get(r[2]) || 0) + r[4]);
  return tot;
}}
function arPlaceTotals() {{
  const st = arState, tot = new Map();
  for (const r of AR.cp) if (arKeep(r) && (st.concept === null || r[2] === st.concept)) tot.set(r[3], (tot.get(r[3]) || 0) + r[4]);
  return tot;
}}
function drawArchive() {{
  const st = arState;
  const chip = (label, clear) => `<span style="display:inline-block;background:var(--accent-soft);border:1px solid var(--border);border-radius:12px;padding:1px 4px 1px 9px;margin-left:6px">${{label}} <button onclick="${{clear}}" title="Clear" style="border:0;background:none;cursor:pointer;color:var(--accent);font-weight:700">×</button></span>`;
  document.getElementById('ar-selection').innerHTML =
    (st.place !== null ? chip('Place: <strong>' + esc(AR.places[st.place].l) + '</strong>', 'arState.place=null;drawArchive()') : '')
    + (st.concept !== null ? chip('Commodity: <strong>' + esc(arLabel(st.concept)) + '</strong>', 'arState.concept=null;drawArchive()') : '');
  document.getElementById('ar-note').textContent = 'Circle area: pages where a commodity stands near the place. Box area: pages naming the commodity. '
    + 'Click a place to see the commodities named near it; click a commodity to see the places named near it.';
  if (ARLAYER) ARLAYER.remove();
  ARLAYER = L.layerGroup().addTo(ARMAP);
  const rows = [...arPlaceTotals()].sort((a, b) => b[1] - a[1]), max = rows.length ? rows[0][1] : 1;
  const hue = st.concept !== null ? (SECTOR_HUE[lmSector(st.concept)[0]] || SECTOR_HUE[UNLINKED]) : '#b58d3d';
  for (const [k, n] of rows) {{
    const p = AR.places[k], chosen = st.place === k;
    L.circleMarker([p.lat, p.lon], {{radius: 3 + 25 * Math.sqrt(n / max), color: chosen ? '#111' : '#fff', weight: chosen ? 2.5 : 1,
        fillColor: hue, fillOpacity: st.place !== null && !chosen ? 0.3 : 0.72}})
      .bindTooltip(`<strong>${{arPages(n)}}</strong><br>${{esc(p.l)}}` + (st.concept !== null ? `<br><span style="color:var(--muted)">near ${{esc(arLabel(st.concept))}}</span>` : ''))
      .on('click', () => {{ st.place = chosen ? null : k; drawArchive(); }})
      .addTo(ARLAYER);
  }}
  drawArchiveTreemap(); drawArchiveTable(rows);
}}
function drawArchiveTreemap() {{
  const st = arState, box = document.getElementById('ar-tm'), tot = arConceptTotals();
  const grand = [...tot.values()].reduce((a, b) => a + b, 0);
  document.getElementById('ar-tm-title').textContent = (st.place !== null ? 'Commodities named near ' + AR.places[st.place].l : 'Commodities named in the archives')
    + (st.dec !== '' ? ', ' + arDec(Number(st.dec)) : '') + (grand ? ' — ' + lmNum(grand) + ' page mentions' : '');
  box.innerHTML = '';
  if (!grand) {{ box.innerHTML = '<div style="padding:16px;color:var(--muted)">Nothing recorded for this selection.</div>'; document.getElementById('ar-legend').innerHTML = ''; return; }}
  const all = [...tot].map(([cid, v]) => ({{cid, v}})).sort((a, b) => b.v - a.v), TOP = 70;
  const items = all.slice(0, TOP), rest = all.slice(TOP).reduce((a, k) => a + k.v, 0), seen = new Map();
  if (rest) items.push({{cid: null, v: rest, n: all.length - TOP}});
  items.sort((a, b) => b.v - a.v);
  for (const k of squarify(items, 0, 0, box.clientWidth, box.clientHeight)) {{
    const w = k.w - 2, h = k.h - 2; if (w < 1 || h < 1) continue;
    const cell = document.createElement('div'), chosen = k.cid !== null && st.concept === k.cid;
    const sec = k.cid === null ? [UNLINKED, 'Other commodities'] : lmSector(k.cid), hue = SECTOR_HUE[sec[0]] || SECTOR_HUE[UNLINKED];
    if (k.cid !== null) seen.set(sec[0], sec[1]);
    const name = k.cid === null ? lmNum(k.n) + ' smaller commodities' : arLabel(k.cid);
    cell.style.cssText = `position:absolute;left:${{k.x + 1}}px;top:${{k.y + 1}}px;width:${{w}}px;height:${{h}}px;box-sizing:border-box;overflow:hidden;white-space:pre-line;`
      + `cursor:${{k.cid === null ? 'default' : 'pointer'}};background:color-mix(in srgb, ${{hue}} ${{st.concept !== null && !chosen ? 12 : 32}}%, var(--surface));`
      + `outline:${{chosen ? '2.5px solid var(--title)' : 'none'}};outline-offset:-2px;font-size:10.5px;line-height:1.2;color:var(--title);padding:2px 3px`;
    if (w > 44 && h > 15) cell.textContent = name + (h > 30 ? '\\n' + lmNum(k.v) : '');
    const tip = `<strong>${{arPages(k.v)}}</strong> (${{(100 * k.v / grand).toFixed(1)}}%)<br>${{esc(name)}}<br><span style="color:var(--muted)">${{esc(sec[1])}}</span>`;
    cell.onpointermove = ev => {{ cell.style.filter = 'brightness(0.93)'; lmTip(ev, tip); }};
    cell.onpointerleave = () => {{ cell.style.filter = ''; lmTip(null); }};
    if (k.cid !== null) {{
      cell.tabIndex = 0;
      const pick = () => {{ st.concept = chosen ? null : k.cid; lmTip(null); drawArchive(); }};
      cell.onclick = pick; cell.onkeydown = ev => {{ if (ev.key === 'Enter' || ev.key === ' ') {{ ev.preventDefault(); pick(); }} }};
    }}
    cell.setAttribute('aria-label', name + ', ' + arPages(k.v));
    box.appendChild(cell);
  }}
  document.getElementById('ar-legend').innerHTML = [...seen].map(([id, label]) =>
    `<span><span style="display:inline-block;width:10px;height:10px;border-radius:2px;vertical-align:-1px;margin-right:4px;background:color-mix(in srgb, ${{SECTOR_HUE[id] || SECTOR_HUE[UNLINKED]}} 32%, var(--surface));border:1px solid ${{SECTOR_HUE[id] || SECTOR_HUE[UNLINKED]}}"></span>${{esc(label)}}</span>`).join('');
}}
function drawArchiveTable(placeRows) {{
  const st = arState, right = v => `<td style="text-align:right">${{v}}</td>`;
  let title, head, rows;
  if (st.concept !== null && st.place === null) {{
    const g = placeRows.reduce((a, r) => a + r[1], 0);
    title = 'Places named near ' + arLabel(st.concept); head = ['Place', 'Wikidata', 'Pages', 'Share'];
    rows = placeRows.map(([k, n]) => [esc(AR.places[k].l), AR.places[k].q ? `<a href="https://www.wikidata.org/wiki/${{AR.places[k].q}}" target="_blank" rel="noopener">${{AR.places[k].q}}</a>` : '', lmNum(n), (100 * n / g).toFixed(1) + '%']);
  }} else {{
    const tot = arConceptTotals(), g = [...tot.values()].reduce((a, b) => a + b, 0);
    title = st.place !== null ? 'Commodities named near ' + AR.places[st.place].l : 'Commodities named in the archives';
    head = ['Commodity', 'Sector', 'Pages', 'Share'];
    rows = [...tot].sort((a, b) => b[1] - a[1]).map(([cid, v]) => [
      `<span class="badge b-comb" style="cursor:pointer" onclick="jumpToConcept('${{cid}}')">${{cid}}</span> ${{esc(arLabel(cid))}}`, esc(lmSector(cid)[1]), lmNum(v), (100 * v / g).toFixed(1) + '%']);
  }}
  document.getElementById('ar-table-title').textContent = title + (rows.length > 40 ? ` (largest 40 of ${{lmNum(rows.length)}})` : '');
  document.getElementById('ar-thead').innerHTML = '<tr>' + head.map((h, i) => `<th${{i > 1 ? ' style="text-align:right"' : ''}}>${{h}}</th>`).join('') + '</tr>';
  document.getElementById('ar-tbody').innerHTML = rows.slice(0, 40).map(r => `<tr><td>${{r[0]}}</td><td>${{r[1]}}</td>` + right(r[2]) + right(r[3]) + '</tr>').join('');
}}

// ---- Ports: every port with a position, by source and by the years a source shows it in use ----
let PO = null, POMAP = null, POLAYER = null;
const poState = {{period: '', src: 127}};
const PO_HUE = {{1: '#008300', 2: '#2a78d6', 4: '#eb6834', 8: '#6250d6', 16: '#b8327f', 32: '#8a6a00', 64: '#00857a'}}, PO_MANY = {{2: '#6b7088', 3: '#3d3d4a', 4: '#000000'}};
const PO_REGIONS = [['British Isles', 49, 61, -11, 2], ['Baltic and Scandinavia', 53, 71, 4, 32], ['Western and southern Europe, Mediterranean', 30, 53, -10, 40],
  ['North America, Atlantic side', 24, 62, -100, -50], ['North America, Pacific side', 30, 62, -170, -115], ['Caribbean and Central America', 7, 24, -93, -58],
  ['South America', -56, 7, -82, -34], ['West and Central Africa', -18, 22, -18, 15], ['Southern and East Africa, Indian Ocean', -36, 12, 15, 60],
  ['India, Ceylon and Burma', 5, 30, 66, 99], ['South-East Asia', -11, 22, 99, 128], ['East Asia', 20, 46, 105, 146],
  ['Australia', -44, -10, 112, 154], ['New Zealand and the Pacific', -48, 25, 154, 180]];
async function openPorts() {{
  if (POMAP) {{ POMAP.invalidateSize(); return; }}
  const note = document.getElementById('po-note');
  note.textContent = 'Loading map...';
  try {{
    if (!window.L) {{
      await loadOnce('link', {{rel: 'stylesheet', href: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.css'}});
      await loadOnce('script', {{src: 'https://unpkg.com/leaflet@1.9.4/dist/leaflet.js'}});
    }}
    PO = await (await fetch('data/ports.json')).json();
  }} catch (e) {{ note.textContent = 'The map could not be loaded (it needs an internet connection).'; return; }}
  POMAP = L.map('po-map', {{worldCopyJump: true, preferCanvas: true}}).setView([25, 0], 2);
  L.tileLayer('https://tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png', {{maxZoom: 10,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}}).addTo(POMAP);
  drawPorts();
}}
// the sources that show this port in use in the chosen period (bit mask), among the sources switched on
function poShown(p) {{
  let m = p[4] & poState.src;
  if (poState.period) {{
    const [a, b] = poState.period.split('-').map(Number), hit = (f, l) => f && f <= b && l >= a;
    if ((m & 1) && !(1874 <= b && 1900 >= a)) m &= ~1;
    if ((m & 2) && !hit(p[6], p[7])) m &= ~2;
    if ((m & 4) && !hit(p[9], p[10])) m &= ~4;
    if ((m & 8) && !hit(p[12], p[13])) m &= ~8;
    if ((m & 16) && !(1910 <= b && 1910 >= a)) m &= ~16;
    if ((m & 32) && !(1889 <= b && 1890 >= a)) m &= ~32;
    if ((m & 64) && !(1830 <= b && 1838 >= a)) m &= ~64;
  }}
  return m;
}}
// what Urquhart's Dues and Charges on Shipping (1910) prints about a port, shown when the port is clicked
let POU = null;
async function poUrquhart(uid, marker) {{
  if (!marker.getPopup()) {{
    try {{ POU = POU || await (await fetch('data/urquhart-ports.json')).json(); }} catch (e) {{ return; }}
    const u = POU[uid]; if (!u) return;
    const para = t => esc(t).replace(/\\n+/g, '<br>');
    const open = new Set(['Population', 'Imports', 'Import', 'Exports', 'Export']);
    const short = u[8].filter(a => open.has(a[0]) && a[1].length < 400), long = u[8].filter(a => !short.includes(a));
    marker.bindPopup(`<div style="max-height:340px;overflow-y:auto;font-size:0.82rem;line-height:1.4">`
      + `<strong style="font-size:0.95rem">${{esc(u[0])}}</strong><br><span style="color:var(--muted)">${{esc(u[1])}}`
      + (u[6].length ? ' · also ' + esc(u[6].join(', ')) : '') + `</span>`
      + (u[7] ? `<p style="margin:6px 0">${{para(u[7])}}</p>` : '')
      + (u[5] && !short.some(a => a[0] === 'Population') ? `<p style="margin:4px 0"><strong>Population.</strong> ${{esc(u[5])}}</p>` : '')
      + short.map(a => `<p style="margin:4px 0"><strong>${{esc(a[0])}}.</strong> ${{para(a[1])}}</p>`).join('')
      + long.map(a => `<details style="margin:3px 0"><summary style="cursor:pointer"><strong>${{esc(a[0])}}</strong></summary><div style="margin:3px 0 6px 0">${{para(a[1])}}</div></details>`).join('')
      + `<p style="margin:8px 0 0;color:var(--muted)">G. D. Urquhart, <em>Dues and Charges on Shipping in Foreign and Colonial Ports</em> (1910), `
      + `<a href="https://archive.org/details/dueschargesonshi00urqurich/page/n${{u[3] - 1}}/mode/1up" target="_blank" rel="noopener">p. ${{u[2]}}</a>. `
      + `Machine transcription, not checked by hand.</p></div>`, {{maxWidth: 440, minWidth: 300}});
  }}
  marker.openPopup();
}}
function drawPorts() {{
  if (POLAYER) POLAYER.remove();
  POLAYER = L.layerGroup().addTo(POMAP);
  const span = (f, l) => f ? (f === l ? String(f) : f + '–' + l) : '';
  const shown = PO.map(p => [p, poShown(p)]).filter(x => x[1]);
  const reg = PO_REGIONS.map(r => [r[0], 0, 0, 0, 0, 0, 0, 0, 0]); let other = [0, 0, 0, 0, 0, 0, 0, 0];
  const bits = m => {{ let n = 0; for (; m; m &= m - 1) n++; return n; }};
  shown.sort((a, b) => bits(a[1]) - bits(b[1]));      // ports named by more sources are drawn last, on top
  for (const [p, m] of shown) {{
    let n = 0; for (let b = m; b; b &= b - 1) n++;      // how many of the sources switched on name the port
    const many = n > 1;
    L.circleMarker([p[1], p[2]], {{radius: many ? 4 + Math.min(n, 4) / 2 : 4, color: '#fff', weight: 1, fillColor: many ? PO_MANY[Math.min(n, 4)] : PO_HUE[m], fillOpacity: p[17] ? 0.3 : 0.85}})
      .bindTooltip(`<strong>${{esc(p[0])}}</strong>`
        + ((m & 2) ? `<br>Ship logbooks: ${{span(p[6], p[7]) || 'undated'}}` + (p[8] ? ` (${{p[8]}} ${{p[8] === 1 ? 'year' : 'years'}})` : '') : '')
        + ((m & 4) ? `<br>Enslaved.org: ${{lmNum(p[11])}} ${{p[11] === 1 ? 'voyage' : 'voyages'}}${{p[9] ? ', ' + span(p[9], p[10]) : ''}}` + (p[17] ? ' — the only record of this place as a port' : '') : '')
        + ((m & 8) ? `<br>Canadian trade tables: ${{span(p[12], p[13])}}` : '')
        + ((m & 16) ? `<br>Urquhart 1910: p. ${{p[14]}}` + (p[18] ? ' — click for its description' : '') : '')
        + ((m & 32) ? `<br>Lloyd's Register 1889–90: ${{lmNum(p[15])}} ${{p[15] === 1 ? 'ship' : 'ships'}} registered` + (p[16] ? ' (placed by name)' : '') : '')
        + ((m & 64) ? `<br>Lloyd's Register 1830s (provisional): home port of ${{lmNum(p[19])}}, voyage of ${{lmNum(p[20])}}, building place of ${{lmNum(p[21])}} ship entries` + (p[16] && !(p[4] & 32) ? ' (placed by name)' : '') : '')
        + ((m & 1) ? `<br>Timber Trades Journal: ${{lmNum(p[5])}} shipments, 1874–1900` : ''))
      .on('click', e => {{ if (p[18]) poUrquhart(p[18], e.target); }})
      .addTo(POLAYER);
    const r = PO_REGIONS.findIndex(r => p[1] >= r[1] && p[1] <= r[2] && p[2] >= r[3] && p[2] <= r[4]);
    const row = r < 0 ? other : reg[r], off = r < 0 ? 0 : 1;
    row[off]++; if (m & 2) row[off + 1]++; if (m & 4) row[off + 2]++; if (m & 1) row[off + 3]++; if (m & 8) row[off + 4]++; if (m & 16) row[off + 5]++; if (m & 32) row[off + 6]++; if (m & 64) row[off + 7]++;
  }}
  const td = v => `<td style="text-align:right">${{v ? lmNum(v) : '<span style="color:var(--muted)">0</span>'}}</td>`;
  document.getElementById('po-regions').innerHTML = reg.map(r => `<tr><td>${{r[0]}}</td>` + r.slice(1).map(td).join('') + '</tr>').join('')
    + `<tr><td>Elsewhere</td>` + other.map(td).join('') + '</tr>';
  document.getElementById('po-note').textContent = lmNum(shown.length) + ' ports shown'
    + (poState.period ? ', in use at some point in ' + poState.period.replace('-', '–') + ' according to a source switched on.' : '.')
    + ' A port a source names without a position is not on the map.';
  const weight = p => p[5] + p[8] * 20 + p[11] + (p[13] - p[12]) * 5 + p[15] * 5 + p[19] + p[20] + p[21];
  const top = shown.slice().sort((a, b) => weight(b[0]) - weight(a[0])).slice(0, 60);
  document.getElementById('po-table-title').textContent = 'Most attested ports in this selection (60 of ' + lmNum(shown.length) + ')';
  document.getElementById('po-tbody').innerHTML = top.map(([p, m]) => `<tr><td>${{esc(p[0])}}</td>`
    + `<td>${{p[3] ? `<a href="https://www.wikidata.org/wiki/${{p[3]}}" target="_blank" rel="noopener">${{p[3]}}</a>` : ''}}</td>`
    + `<td>${{(p[4] & 2) ? (span(p[6], p[7]) || 'undated') + (p[8] ? ` · ${{p[8]}} ${{p[8] === 1 ? 'year' : 'years'}}` : '') : ''}}</td>`
    + `<td>${{(p[4] & 4) ? lmNum(p[11]) + (p[9] ? ' · ' + span(p[9], p[10]) : '') + (p[17] ? ' · thin' : '') : ''}}</td>`
    + `<td>${{(p[4] & 8) ? span(p[12], p[13]) : ''}}</td>`
    + `<td>${{(p[4] & 16) ? 'p. ' + p[14] : ''}}</td>`
    + `<td style="text-align:right">${{(p[4] & 32) ? lmNum(p[15]) + (p[16] ? ' · placed by name' : '') : ''}}</td>`
    + `<td style="text-align:right">${{(p[4] & 64) ? lmNum(p[19]) + ' · ' + lmNum(p[20]) + ' · ' + lmNum(p[21]) : ''}}</td>`
    + `<td style="text-align:right">${{(p[4] & 1) ? lmNum(p[5]) : ''}}</td></tr>`).join('');
}}

function renderLedgers() {{
  const num = n => n.toLocaleString('en-GB');
  const right = v => `<td style="text-align:right">${{v}}</td>`;
  document.getElementById('ledger-years').innerHTML = LEDGER_YEARS.map(r =>
    `<tr><td><strong>${{r[0]}}</strong></td><td>${{esc(r[1])}}</td>` + right(r[2]) + right(num(r[3]))
    + right(`${{num(r[4])}} (${{(100 * r[4] / r[3]).toFixed(0)}}%)`) + right(num(r[5])) + right(num(r[6])) + right(num(r[7])) + '</tr>').join('');
  const years = LEDGER_YEARS.map(r => r[0]);
  document.getElementById('ledger-head').innerHTML = '<tr><th>Commodity</th><th style="text-align:right">All years</th>'
    + years.map(y => `<th style="text-align:right">${{y}}</th>`).join('') + '</tr>';
  const q = (document.getElementById('lq').value || '').trim().toLowerCase();
  const rows = LEDGER_CONCEPTS.filter(r => !q || r[0].toLowerCase().includes(q) || ((BY_ID[r[0]] || {{}}).l || '').toLowerCase().includes(q));
  document.getElementById('ledger-count').textContent = `${{num(rows.length)}} of ${{num(LEDGER_CONCEPTS.length)}} commodities`
    + (rows.length > 300 ? ' (first 300 shown)' : '') + '. Figures are the number of ledger lines, one per country and duty class.';
  document.getElementById('ledger-body').innerHTML = rows.slice(0, 300).map(r =>
    `<tr><td><span class="badge b-comb" style="cursor:pointer" onclick="jumpToConcept('${{r[0]}}')">${{r[0]}}</span> ${{esc((BY_ID[r[0]] || {{}}).l || '')}}</td>`
    + right(`<strong>${{num(r[1].reduce((a, b) => a + b, 0))}}</strong>`) + r[1].map(n => right(n ? num(n) : '')).join('') + '</tr>').join('');
}}

initDashboard();
renderTable();
</script>
<footer class="site"><span>Global Ghost Acres · <a href="https://jimclifford.ca/">Jim Clifford</a>, Department of History, University of Saskatchewan</span>
<span>Design from <a href="https://jimclifford.ca/">jimclifford.ca</a> · Set in Atkinson Hyperlegible Next (Braille Institute, SIL OFL) · Press <b>d</b> for dark mode</span></footer>
<script>{MODE_JS}</script>
</body>
</html>
"""
    OUT_HTML.write_text(html_doc, encoding="utf-8")
    DOCS_HTML.parent.mkdir(parents=True, exist_ok=True)
    DOCS_HTML.write_text(html_doc, encoding="utf-8")
    (DOCS_HTML.parent / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Wrote {OUT_HTML} ({OUT_HTML.stat().st_size/1024:.1f} KB) and {DOCS_HTML}")


if __name__ == "__main__":
    main()
