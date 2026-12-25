"""Drafting packets for definitions and scope notes of every v5 process and material.

    python3 industry_ontology/draft/defs_packets.py OUTDIR

Writes one Markdown packet per batch (processes by Cd. 6320 sector, materials by family) plus
`all_processes.tsv` and `all_materials.tsv` (ids and labels, for cross-references) and `existing.tsv`
(the pilot definitions, the style model). Concepts that already have a definition are left out.

Quotes shown to drafters come only from links outside the student holdout (benchmark/holdout_v1.json,
`held_out_links`): holdout links are never used as examples before humans have graded them. Packets hold
short quotes from period works, so OUTDIR belongs outside the repository.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parents[1]
CUR = HERE / "curated"
sys.path.insert(0, str(HERE))
import reviews  # noqa: E402


def rd(p):
    return pd.read_csv(p, sep="\t", dtype=str, keep_default_na=False, quoting=3)


PROC_BATCHES = {
    "P1_chemical": ["sec:chemical_allied"],
    "P2_food": ["sec:food_drink_tobacco"],
    "P3_iron_engineering": ["sec:iron_steel_engineering"],
    "P4_textiles_clothing": ["sec:textiles", "sec:clothing"],
    "P5_mines_building_utility": ["sec:mines_quarries", "sec:clay_stone_building", "sec:public_utility"],
    "P6_metals_paper": ["sec:other_metals", "sec:paper_printing"],
    "P7_leather_timber_misc": ["sec:leather_canvas_rubber", "sec:timber", "sec:miscellaneous", ""],
}
MAT_BATCHES = {
    "M1_chemicals_minerals": ["alkali_acid", "sulphur_materials", "coal_carbonisation", "minerals_clays",
                              "metals_ores", "lead_products"],
    "M2_dyes_gums_drugs": ["dyestuffs_pigments", "resins_gums", "drugs_botanicals", "tanning_materials",
                           "essential_oils", "spices_aromatics"],
    "M3_fats_foods": ["fats_oils", "oilseeds", "starch_grain", "foods", "fruit_wine_acids", "manure_materials",
                      "slaughterhouse_residues"],
}  # every other family goes to M4


def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    P = rd(CUR / "curated_v5_processes.tsv")
    T = rd(CUR / "curated_v5_trades.tsv")
    M = rd(CUR / "curated_v5_materials.tsv")
    L = rd(CUR / "curated_v5_links.tsv")
    PT = rd(CUR / "curated_v5_process_trades.tsv")
    H = rd(CUR / "curated_v5_census_headings.tsv")
    X = rd(CUR / "curated_v5_material_commodity_crosswalk.tsv")
    D = rd(CUR / "curated_v5_definitions.tsv")
    A = rd(HERE / "draft" / "v2" / "material_label_aliases.tsv")
    held = set(json.load(open(HERE / "benchmark" / "holdout_v1.json"))["held_out_links"])
    grade = {k: v["grade"] for k, v in reviews.current().items()} if hasattr(reviews, "current") else {}
    done = set(D.concept_id)

    tlabel = dict(zip(T.trade_id, T.trade_label))
    tsec = dict(zip(T.trade_id, T.sector_id))
    mlabel = dict(zip(M.material_id, M.material_label))
    plabel = dict(zip(P.process_id, P.process_label))
    L["mats"] = L.material_ids.map(lambda s: [m.strip() for m in s.split(";") if m.strip()])
    open_links = L[~L.link_id.isin(held)]

    P[["process_id", "process_label", "home_trade_id"]].to_csv(out / "all_processes.tsv", sep="\t", index=False)
    M[["material_id", "material_label", "family"]].to_csv(out / "all_materials.tsv", sep="\t", index=False)
    D.to_csv(out / "existing.tsv", sep="\t", index=False)

    def quotes(rows, n):
        """Up to n quotes, B-graded first, then one per slice."""
        rows = rows.assign(_g=rows.link_id.map(lambda i: {"B": 0, "C": 1, "T": 2}.get(grade.get(i, ""), 3)),
                           _q=rows.quote.str.len())
        rows = rows[(rows.quote != "") & (rows.evidence_kind != "foreign_practice")]
        picked, seen = [], set()
        for _, r in rows.sort_values(["_g", "_q"]).iterrows():
            if r.slice in seen and len(rows.slice.unique()) > len(seen):
                continue
            seen.add(r.slice)
            picked.append(r)
            if len(picked) == n:
                break
        return [f'    - {r.link_id} [{r.slice}, {r.direction} {r.material_label}] {r.source_citation}: "{r.quote}"'
                for r in picked]

    # ---- processes
    for batch, secs in PROC_BATCHES.items():
        rows = P[P.home_trade_id.map(lambda t: tsec.get(t, "")).isin(secs) & ~P.process_id.isin(done)]
        lines = [f"# Process packet {batch}: {len(rows)} processes", ""]
        for _, p in rows.iterrows():
            pid = p.process_id
            lk = L[L.process_id == pid]
            ins = Counter(m for ms in lk[lk.direction == "input"].mats for m in ms if m)
            outs = Counter(m for ms in lk[lk.direction == "output"].mats for m in ms if m)
            lines += [f"## {pid} — {p.process_label}",
                      f"- home trade: {tlabel.get(p.home_trade_id, p.home_trade_id)} ({p.census_status or 'status not set'})",
                      f"- function: {p.production_function}; development: {p.historical_development}"]
            if p.split_from:
                lines.append(f"- split from: {p.split_from}")
            if p.note:
                lines.append(f"- note: {p.note}")
            for _, r in PT[PT.process_id == pid].iterrows():
                lines.append(f"- placed in trade {tlabel.get(r.trade_id, r.trade_id)} ({r.placement}): products "
                             f"\"{r.printed_products}\"; {r.printed_basis} {r.note}".rstrip())
            hd = H[H.process_id == pid]
            if len(hd):
                lines.append("- census headings: " + "; ".join(f"{h.heading} ({h.census}, {h.match})" for _, h in hd.iterrows()))
            if ins:
                lines.append("- inputs: " + ", ".join(f"{m} {mlabel.get(m, '')} ×{c}" for m, c in ins.most_common(15)))
            if outs:
                lines.append("- outputs: " + ", ".join(f"{m} {mlabel.get(m, '')} ×{c}" for m, c in outs.most_common(10)))
            q = quotes(open_links[open_links.process_id == pid], 3)
            if q:
                lines += ["- quotes (citable as definition_basis):"] + q
            lines.append("")
        (out / f"{batch}.md").write_text("\n".join(lines))
        print(batch, len(rows))

    # ---- materials
    fam_batch = {f: b for b, fs in MAT_BATCHES.items() for f in fs}
    alias = defaultdict(list)
    for _, a in A.iterrows():
        if a.target.startswith("="):
            alias["mat:" + a.target[1:].split("|")[0].strip()].append(a.label)
    by_mat = defaultdict(list)
    for i, ms in zip(L.index, L.mats):
        for m in ms:
            by_mat[m].append(i)
    for batch in list(MAT_BATCHES) + ["M4_fibres_hides_wood_other"]:
        rows = M[M.family.map(lambda f: fam_batch.get(f, "M4_fibres_hides_wood_other")) == batch]
        rows = rows[~rows.material_id.isin(done)]
        lines = [f"# Material packet {batch}: {len(rows)} materials", ""]
        for _, m in rows.iterrows():
            mid = m.material_id
            lk = L.loc[by_mat.get(mid, [])]
            lines += [f"## {mid} — {m.material_label}", f"- kind: {m.kind}; family: {m.family}"]
            if m.note:
                lines.append(f"- note: {m.note}")
            if alias.get(mid):
                lines.append("- printed forms mapped here: " + "; ".join(sorted(set(alias[mid]))[:25]))
            labs = Counter(lk.material_label)
            if labs:
                lines.append("- labels on links: " + "; ".join(f"{k} ×{v}" for k, v in labs.most_common(12)))
            use = Counter(zip(lk.process_id, lk.direction))
            if use:
                lines.append("- used by: " + ", ".join(f"{p} ({d}) ×{c}" for (p, d), c in use.most_common(12)))
            xw = X[X.material_id == mid]
            if len(xw):
                lines.append("- customs concepts: " + "; ".join(f"{x.concept_id} {x.relation} ({x.basis})" for _, x in xw.iterrows()))
            q = quotes(open_links.loc[[i for i in by_mat.get(mid, []) if i in open_links.index]], 2)
            if q:
                lines += ["- quotes (citable as definition_basis):"] + q
            lines.append("")
        (out / f"{batch}.md").write_text("\n".join(lines))
        print(batch, len(rows))


if __name__ == "__main__":
    main(sys.argv[1])
