"""Match the knowledge-first draft (proposed_*.tsv) against sourced links, by material id and role.

usage: [DRAFT=draft/v2] python3 industry_ontology/draft/match_proposals.py

Sourced links are the curated links plus the quote-checked links that wait on new materials (reading/*_new_materials.tsv,
resolved by draft/resolve_labels.py). Which links count is eligibility.py's rule, the same one the build uses for
coverage: no foreign practice, no text carried over from an earlier printing, no former, failed, proposed or merely
possible practice, no passage describing a time before its slice. A proposal is confirmed in a slice when a sourced link
has the same process, material, slice and stated role (in, aux, out, by); a link with the same direction but another
role, an output with no rank, or a role the passage does not state marks the slice "other role". Status "partly" needs
at least one exact slice; "partly_other_role" has only other roles. Column confirmed_by says whether the exact slices
rest on curated links, on held-back links (still waiting on a new material), or on both. Writes DRAFT/proposed_matched.tsv
and DRAFT/sourced_not_proposed.tsv.
"""
import csv, glob, os, sys
from collections import defaultdict, Counter
from pathlib import Path
ONT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resolve_labels import sourced_new
DR = os.environ.get("DRAFT", "draft")   # DRAFT=draft/v2 for the reviewed draft
rd = lambda p: list(csv.DictReader(open(ONT / p, encoding="utf-8"), delimiter="\t"))
SL = {"s1840": "4", "s1890": "9", "s1907": "7"}
P = {r["process_id"][5:]: r for r in rd("curated/curated_v5_processes.tsv")}
T = {r["trade_id"]: r["sector_id"] for r in rd("curated/curated_v5_trades.tsv")}
lmap = {(r["from"], r["label"]): r["material_id"][4:] for r in rd(f"{DR}/new_material_label_map.tsv")}


sys.path.insert(0, str(ONT))
from eligibility import counts, role


ex = defaultdict(lambda: defaultdict(list))   # (process, direction, material) -> slice -> [(link id, role)]
for r in rd("curated/curated_v5_links.tsv"):
    if not counts(r) or not r["process_id"]: continue
    for m in r["material_ids"].split("; "):
        if m: ex[(r["process_id"][5:], r["direction"], m[4:])][SL[r["slice"]]].append((r["link_id"], role(r)))
for lid, r, mid in sourced_new(DR):
    if mid and counts(r) and r["process_id"] and r["slice"] in SL:
        ex[(r["process_id"][5:], r["direction"], mid[4:])][SL[r["slice"]]].append((lid, role(r)))
rows, proposed = [], set()
for f in sorted(glob.glob(str(ONT / DR / "proposed_*.tsv"))):
    if f.endswith("_matched.tsv"): continue
    for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
        d = "input" if r["role"] in ("in", "aux") else "output"
        m = lmap[("D", r["material"][1:])] if r["material"].startswith("+") else r["material"]
        key = (r["process"], d, m); proposed.add(key)
        want = r["slices"].split(); e = ex.get(key, {})
        same = [c for c in want if any(ro == r["role"] for _, ro in e.get(c, []))]
        other = [c for c in want if c in e and c not in same]
        st = ("confirmed" if len(same) == len(want) else "confirmed_other_role" if len(same) + len(other) == len(want) and same
              else "other_role" if len(other) == len(want) else "partly" if same else "partly_other_role" if other else "unconfirmed")
        by = {"held" if i[0] in "HQS" else "curated" for c in same for i, ro in e.get(c, []) if ro == r["role"]}
        by = "+".join(sorted(by))
        rows.append([T.get(P[r["process"]]["home_trade_id"], ""), r["process"], r["role"], r["material"], r["slices"],
                     " ".join(c for c in want if c not in e), " ".join(other), st, by,
                     "; ".join(sorted({i for v in e.values() for i, _ in v}))[:300], r["note"]])
with open(ONT / DR / "proposed_matched.tsv", "w", encoding="utf-8") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(["sector", "process", "role", "material", "slices", "slices_unconfirmed", "slices_other_role", "status", "confirmed_by", "evidence", "note"]); w.writerows(rows)
extra = sorted([T.get(P[p]["home_trade_id"], "") if p in P else "", p, d, m, " ".join(sorted(v, key="497".index)), " ".join(i for x in v.values() for i, _ in x)[:200]]
               for (p, d, m), v in ex.items() if (p, d, m) not in proposed)
with open(ONT / DR / "sourced_not_proposed.tsv", "w", encoding="utf-8") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n"); w.writerow(["sector", "process", "direction", "material", "slices", "link_ids"]); w.writerows(extra)
print(len(rows), "proposals:", dict(Counter(r[7] for r in rows)), "|", len(extra), "sourced links matching no proposal")
