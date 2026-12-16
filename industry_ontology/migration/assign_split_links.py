#!/usr/bin/env python3
"""Step 3 of PLAN_v5, part 1, run once: assign attested v4 links whose v4 process is now split across several
v5 processes. Each assignment was made by reading the link's quote (2026-12-16). A quote that speaks of the whole
trade and names no single process becomes a trade-level link (process left empty).

Writes curated/curated_v5_link_assignments.tsv (edge_id, process_id, trade_id, basis). After this runs, that table
is curated: change an assignment there, with a basis, not here.
"""
import csv
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUR = HERE.parent / "curated"

READ = "assigned by reading the quote, 2026-12-16"
TRADE = "trade-level: the quote speaks of the whole trade and names no one process; read 2026-12-16"

CALICO = "proc:calico_textile_printing"
W_SPIN, W_WEAVE = "proc:woollen_carding_spinning", "proc:woollen_weaving_milling"
X_SPIN, X_WEAVE = "proc:worsted_alpaca_mohair_spinning", "proc:worsted_weaving"
SUPER, MANURE = "proc:superphosphate_making", "proc:manure_making"

EXPLICIT = {
    # manures
    "E057": (SUPER, "", READ + ": 'employed for the manufacture of superphosphate'"),
    "E058": (SUPER, "", READ + ": 'chiefly used for making superphosphates and compound manures'; superphosphate first"),
    "E059": (SUPER, "", READ + ": 'a mineral superphosphate'"),
    "E151": (SUPER, "", READ + ": mineral phosphates treated with sulphuric acid (Lawes 1842)"),
    "E160": (SUPER, "", READ + ": guano dissolved with sulphuric acid"),
    "E161": (SUPER, "", READ + ": 'for the manufacture of high-class superphosphates'"),
    "E670": (MANURE, "", READ + ": 'used for making compound manures'"),
    "E671": (SUPER, "", READ + ": the product is superphosphate"),
    # whole trades
    "E147": ("", "trade:glass_stone_roofing_felts_and_miscellaneous", TRADE),
    "E706": ("", "trade:glass_stone_roofing_felts_and_miscellaneous", TRADE + " (salt cake for glass in general)"),
    "E707": ("", "trade:glass_stone_roofing_felts_and_miscellaneous", TRADE),
    "E855": ("", "trade:glass_stone_roofing_felts_and_miscellaneous",
             TRADE + " ('green glass'; which v5 glass process that is needs a period source)"),
    "E384": ("", "trade:china_and_earthenware", TRADE + " (a glaze recipe; the ware is not named)"),
    "E386": ("", "trade:china_and_earthenware", TRADE + " (a glaze frit; the ware is not named)"),
    "E725": ("", "trade:china_and_earthenware", TRADE),
    "E629": ("", "", TRADE + " (pot and patent stills together)"),
    "E630": ("", "", TRADE),
    "E654": ("", "", TRADE),
    "E657": ("", "", TRADE),
    "E658": ("", "", TRADE),
    "E701": ("", "", TRADE + " (wet and dry coopering together)"),
    "E727": ("", "", TRADE),
    # linen
    "E664": ("proc:linen_weaving", "", READ + ": a weaving department's linen piece goods"),
    "E665": ("proc:linen_weaving", "", READ + ": linen piece goods"),
    # woollen and worsted, by stage
    "E644": (W_SPIN, "", READ + ": raw materials of the woollen industry (wools, shoddy, mungo)"),
    "E648": (W_WEAVE, "", READ + ": woollen cloths are the weaving and milling product"),
    "E744": (W_WEAVE, "", READ + ": cloth milled (fulled)"),
    "E1070": (W_WEAVE, "", READ + ": the cloth's list (selvage) is woven of goats' hair"),
    "E1076": (W_WEAVE, "", READ + ": size on warp yarn, a weaving material"),
    "E1101": (W_WEAVE, "", READ + ": size on warp yarn, a weaving material"),
    "E647": (X_SPIN, "", READ + ": worsted yarn is the spinning product"),
    "E1093": (X_WEAVE, "", READ + ": cotton or silk warps in mixed fabrics"),
    "E1094": (X_WEAVE, "", READ + ": alpaca figured goods, a woven fabric"),
    "E1095": (X_WEAVE, "", READ + ": silk warp in paramattas"),
}


def rule(e):
    v4, mat = e["process_id"], e["material_label"].lower()
    if v4 == "proc:calico_printing":
        return CALICO, "", READ + ": a printing material or product; none is roller-engraving copper or wood"
    if v4 == "proc:woollen_scouring_milling":
        return W_WEAVE, "", READ + ": fulling (milling) material"
    if v4 == "proc:woollen_spinning_weaving":
        if "oil" in mat or "oleine" in mat:
            return W_SPIN, "", READ + ": oil for scribbling, carding and spinning"
        return W_SPIN, "", READ + ": raw fibre, which enters at carding and spinning"
    if v4 == "proc:worsted_spinning_weaving":
        return X_SPIN, "", READ + ": combing fibre, which enters at combing and spinning"
    return None


def main():
    P = list(csv.DictReader(open(CUR / "curated_v5_processes.tsv"), delimiter="\t"))
    split = defaultdict(set)
    for p in P:
        for v in p["v4_process_ids"].split(";"):
            if v:
                split[v].add(p["process_id"])
    edges = list(csv.DictReader(open(HERE / "inputs" / "industry_material_edges.tsv"), delimiter="\t"))
    rows, missing = [], []
    for e in edges:
        if e["status"] != "attested" or len(split.get(e["process_id"], ())) < 2:
            continue
        got = EXPLICIT.get(e["edge_id"]) or rule(e)
        if not got:
            missing.append(e["edge_id"])
            continue
        pid, tid, basis = got
        assert not pid or pid in split[e["process_id"]], (e["edge_id"], pid)
        rows.append({"edge_id": e["edge_id"], "process_id": pid, "trade_id": tid, "basis": basis})
    assert not missing, missing
    with open(CUR / "curated_v5_link_assignments.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, ["edge_id", "process_id", "trade_id", "basis"], delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: int(r["edge_id"][1:])))
    print(f"{len(rows)} assignments; trade-level {sum(1 for r in rows if not r['process_id'])}")


if __name__ == "__main__":
    main()
