"""Add the knowledge-first draft to the page graph: build/graph.json -> OUT (graph.json for the network page).

usage: python3 industry_ontology/draft/add_proposals_to_graph.py OUT.json

Each proposal in draft/proposed_matched.tsv becomes one link per slice it is not yet confirmed in (s: "draft"); slices
already confirmed are drawn by the attested links themselves. New materials come from draft/new_material_label_map.tsv
and new_materials_proposed.tsv, flagged np (not yet in the curated material table).
"""
import csv, json, sys
from pathlib import Path
ONT = Path(__file__).resolve().parent.parent
import os
DR = os.environ.get("DRAFT", "draft")   # DRAFT=draft/v2 for the reviewed draft
rd = lambda p: list(csv.DictReader(open(ONT / p, encoding="utf-8"), delimiter="\t"))
SL = {"4": "s1840", "9": "s1890", "7": "s1907"}
g = json.load(open(ONT / "build/graph.json", encoding="utf-8"))
procs = {p["process_id"]: p for p in rd("curated/curated_v5_processes.tsv")}
lmap = {r["label"]: r["material_id"] for r in rd(f"{DR}/new_material_label_map.tsv") if r["from"] == "D"}
have = {m["id"] for m in g["materials"]}
for m in rd("curated/curated_v5_materials.tsv"):   # curated materials no sourced link uses yet
    if m["material_id"] not in have:
        g["materials"].append({"id": m["material_id"], "label": m["material_label"], "family": m["family"], "kind": m["kind"], "x": []})
        have.add(m["material_id"])
for m in rd(f"{DR}/new_materials_proposed.tsv"):
    if m["material_id"] not in have:
        g["materials"].append({"id": m["material_id"], "label": m["material_label"], "family": m["family"], "kind": "substance", "x": [], "np": True})
        have.add(m["material_id"])
# quote-checked links that wait on new materials (harvest H, Qwen confirmation Q): sourced, so drawn as attested
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve_labels import sourced_new
REL = {("transforms", ""): "in", ("uses_as_auxiliary", ""): "aux", ("yields", "main"): "out", ("yields", "by_product"): "by", ("yields", ""): "out"}
nh = nu = 0
for lid, r, mid in sourced_new(DR):
    if not mid: nu += 1; continue
    pid = r["process_id"]
    if mid not in have:
        g["materials"].append({"id": mid, "label": r.get("new_material_label") or mid[4:], "family": "other", "kind": "substance", "x": [], "np": True}); have.add(mid)
    g["links"].append({"e": lid, "p": pid, "i": r["trade_id"] or (procs[pid]["home_trade_id"] if pid else ""), "m": mid,
                       "r": REL.get((r["relation"], r["yield_kind"]), "in"), "s": "attested", "sl": r["slice"], "k": r["evidence_kind"],
                       "c": r["source_citation"], "y": r["source_year"], "q": r["quote"], **({"ys": r["year_scope"]} if r.get("year_scope") else {})})
    nh += 1
print(nh, "sourced links waiting on new materials;", nu, "whose material is not yet mapped")
n = 0
for i, r in enumerate(rd(f"{DR}/proposed_matched.tsv")):
    pid = "proc:" + r["process"]
    mid = lmap[r["material"][1:]] if r["material"].startswith("+") else "mat:" + r["material"]
    for c in r["slices_unconfirmed"].split():
        g["links"].append({"e": f"D{i+1:04d}", "p": pid, "i": procs[pid]["home_trade_id"], "m": mid, "r": r["role"], "s": "draft",
                           "sl": SL[c], "k": "partly" if r["status"] == "partly" else "unconfirmed", "q": r["note"]})
        n += 1
json.dump(g, open(sys.argv[1], "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(n, "draft links;", sum(1 for m in g["materials"] if m.get("np")), "new materials;", [s["id"] for s in g["slices"]])
