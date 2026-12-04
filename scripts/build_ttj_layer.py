#!/usr/bin/env python3
"""Build the Timber Trades Journal layer (`llm_extracted`): timber cargoes arriving at British and Irish ports,
1874-1900, counted as shipments between ports.

Input : the sibling repository timber-data ($OE_TTJ_ROOT), file kg/timber_kg.json: the aggregate graph that
        project builds from the journal's weekly import lists (pages read by Gemini, then parsed by rule).
        ports/port_gazetteer.tsv (scripts/build_port_gazetteer.py) for port identifiers, points and links.
Output: layer2_llm/ttj/
          ttj_routes.tsv            origin port, arrival port, year, shipments
          ttj_port_commodity.tsv    port, direction, product form, concept, year, shipments
          ttj_terms.tsv             every product form and wood species, its shipments and its concept
          TTJ_INGEST_REPORT.md

The measure is the number of shipments. The source project found the transcribed quantities unreliable (38%
exact against a hand transcription) and never sums them; this layer does not carry them at all.
Product forms and species reach concepts only through curated_ttj_term_crosswalk.tsv, which is guarded: a term
in the data with no row, a row for a term not in the data, or a concept label that no longer matches the
registry stops the build.
"""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_port_gazetteer import norm  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "layer2_llm" / "ttj"
GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
TTJ_ROOT = Path(os.environ.get("OE_TTJ_ROOT", "/home/jic823/Documents/timber-data"))
SOURCE = "Timber Trades Journal, weekly import lists"


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def write_tsv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    graph = json.loads((TTJ_ROOT / "kg" / "timber_kg.json").read_text(encoding="utf-8"))
    reg = {r["concept_id"]: r["commodity_as_printed"] for r in read_tsv(GROUND / "htc_id_registry.tsv")}
    # Concepts attested in the commercial dictionaries (htc:doc_*) are part of the vocabulary too: woods the
    # customs ledgers never enumerate (greenheart, jarrah, lancewood) have their concept there.
    with open(GROUND / "document_attested_concepts.jsonl", encoding="utf-8") as fh:
        for line in fh:
            if line.strip():
                d = json.loads(line)
                reg.setdefault(d["concept_id"], d["skos_prefLabel"])
    gaz = {r["port_id"]: r for r in read_tsv(ROOT / "ports" / "port_gazetteer.tsv")}
    nodes = {n["id"]: n for n in graph["nodes"]}

    def port(node_id):
        pid = "oep:port_" + norm(nodes[node_id]["label"]).replace(" ", "_")
        if pid not in gaz:
            raise SystemExit(f"port {nodes[node_id]['label']!r} is not in ports/port_gazetteer.tsv: rebuild the gazetteer")
        return pid, gaz[pid]["port_name"]

    # ---- terms and their concepts ----
    terms = {(("form" if n["type"] == "Commodity" else "species"), n["label"]): n["shipments"]
             for n in graph["nodes"] if n["type"] in ("Commodity", "Species")}
    xw, problems = {}, []
    for i, r in enumerate(read_tsv(OUT / "curated_ttj_term_crosswalk.tsv"), 2):
        r = {k: (v or "").strip() for k, v in r.items()}
        key = (r["kind"], r["term"])
        if key in xw:
            problems.append(f"line {i}: {key} given twice")
        if key not in terms:
            problems.append(f"line {i}: {key} is not a term in the data (stale?)")
        if not r["rationale"]:
            problems.append(f"line {i}: no rationale")
        if r["action"] == "map":
            if reg.get(r["concept_id"]) != r["concept_label"]:
                problems.append(f"line {i}: label guard {r['concept_label']!r} != registry {reg.get(r['concept_id'])!r}")
            if r["relation"] not in {"exact", "narrower", "broader"}:
                problems.append(f"line {i}: map needs relation exact|narrower|broader")
        elif r["action"] not in {"new_concept_needed", "not_commodity"} or r["concept_id"] or r["relation"]:
            problems.append(f"line {i}: bad action, or a concept on a row that does not map")
        xw[key] = r
    problems += [f"term {k} has no row in the crosswalk" for k in sorted(set(terms) - set(xw))]
    if problems:
        raise SystemExit("curated_ttj_term_crosswalk.tsv:\n  " + "\n  ".join(problems))
    write_tsv(OUT / "ttj_terms.tsv",
              ["kind", "term", "shipments", "action", "mapping_relation", "concept_id", "concept_label"],
              [[k, t, n, xw[(k, t)]["action"], xw[(k, t)]["relation"], xw[(k, t)]["concept_id"], xw[(k, t)]["concept_label"]]
               for (k, t), n in sorted(terms.items(), key=lambda x: (x[0][0], -x[1], x[0][1]))])

    # ---- routes and port-by-commodity counts ----
    routes, pc = Counter(), Counter()
    for e in graph["edges"]:
        if e["type"] == "ROUTE":
            (o, _), (d, _) = port(e["source"]), port(e["target"])
            routes[(o, d, int(e["year"]))] += int(e["shipments"])
        elif e["type"] in ("EXPORTED", "IMPORTED"):
            pid, _ = port(e["source"])
            pc[(pid, "shipped_from" if e["type"] == "EXPORTED" else "arrived_at", nodes[e["target"]]["label"], int(e["year"]))] += int(e["shipments"])
    name = lambda pid: gaz[pid]["port_name"]
    write_tsv(OUT / "ttj_routes.tsv",
              ["extraction_layer", "source", "origin_port_id", "origin_port", "arrival_port_id", "arrival_port", "year", "shipments"],
              [["llm_extracted", SOURCE, o, name(o), d, name(d), y, n]
               for (o, d, y), n in sorted(routes.items(), key=lambda x: (x[0][2], name(x[0][0]), name(x[0][1])))])
    rows = []
    for (pid, direction, form, y), n in sorted(pc.items(), key=lambda x: (x[0][3], name(x[0][0]), x[0][1], x[0][2])):
        x = xw[("form", form)]
        rows.append(["llm_extracted", SOURCE, pid, name(pid), direction, form, x["concept_id"], x["concept_label"],
                     "curated_crosswalk" if x["action"] == "map" else x["action"], x["relation"], y, n])
    write_tsv(OUT / "ttj_port_commodity.tsv",
              ["extraction_layer", "source", "port_id", "port", "direction", "product_form", "concept_id", "concept_label",
               "mapping_basis", "mapping_relation", "year", "shipments"], rows)

    # ---- report ----
    by_year = Counter()
    for (o, d, y), n in routes.items():
        by_year[y] += n
    form_n = Counter()
    for (pid, direction, form, y), n in pc.items():
        if direction == "arrived_at":
            form_n[form] += n
    mapped = sum(n for f, n in form_n.items() if xw[("form", f)]["action"] == "map")
    ports_o = {o for o, d, y in routes}
    ports_d = {d for o, d, y in routes}
    used = ports_o | ports_d | {k[0] for k in pc}
    meta = graph.get("meta", {})
    rep = [
        "# Timber Trades Journal layer: ingest report", "",
        f"Source graph: {meta.get('title', '')}, built {meta.get('built', '')}, {meta.get('shipments', 0):,} shipment records.", "",
        f"- Routes: {len(routes):,} origin-arrival-year rows, {sum(routes.values()):,} shipments, "
        f"{len(ports_o):,} origin ports and {len(ports_d):,} arrival ports.",
        f"- Product forms: {len(form_n)}; {100 * mapped / sum(form_n.values()):.1f}% of arriving cargo mentions are of a form linked to a concept.",
        f"- Ports used: {len(used):,}; {sum(1 for p in used if gaz[p]['wikidata_qid']):,} linked to Wikidata, "
        f"{sum(1 for p in used if gaz[p]['lat']):,} with a point.", "",
        "The source's own caveats apply: counts are shipments, never quantities; even years from 1876 to 1892 are "
        "nearly absent because the volumes were photographed every other year; London in 1877 is not included; and "
        "about 15% of origin mentions could not be normalised to a port and are left out of the routes.", "",
        "| Year | Shipments on routes |", "|---|---|",
    ] + [f"| {y} | {n:,} |" for y, n in sorted(by_year.items())]
    rep += ["", "| Terms | Mapped | New concept needed |", "|---|---|---|"]
    for kind in ("form", "species"):
        ks = [k for k in xw if k[0] == kind]
        rep.append(f"| {kind} | {sum(1 for k in ks if xw[k]['action'] == 'map')} | {sum(1 for k in ks if xw[k]['action'] == 'new_concept_needed')} |")
    (OUT / "TTJ_INGEST_REPORT.md").write_text("\n".join(rep) + "\n", encoding="utf-8")
    print(f"routes {len(routes):,} | shipments {sum(routes.values()):,} | port-commodity rows {len(rows):,} | ports {len(used):,}")


if __name__ == "__main__":
    sys.exit(main())
