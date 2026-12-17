"""Round-two review fixes to curated_v5_links.tsv (Astra reviews of 16 December 2026). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/round2_fixes.py

1. Two new columns, so the build can tell practice from description and stated roles from inferred ones:
   - role_basis (after yield_kind): "draft" when the reader confirmed the material but the passage does not state its
     role, so the relation was taken from the draft (51 links whose notes say so). Such links confirm no role.
   - practice (after year_scope): what the passage says of the practice when it is not current practice: former,
     failed, proposed or possible. Set here from a reading of every quote and year_scope that says "formerly", "at one
     time", "used to be", "attempt", "not succeeded" and the like (see PRACTICE below, each with its reason).
2. Year scopes that describe an earlier time get the form eligibility.py reads ("1823 (told in 1891)").
3. Pig iron outputs read from the passages of E200 and E201 (the reviewers' release test: the 1890 slice of iron
   smelting had no main output but the failed spiegeleisen trial).
4. Every link whose text was carried over from an earlier printing gets a pointer to that printing: the curated link
   that already cites it, or the earliest-printing row the merge set aside (with its citation), so no carry is left
   without its predecessor.
"""
import csv, glob, re
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
LINKS = ONT / "curated/curated_v5_links.tsv"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

PRACTICE = {
    "E610": ("former", "the passage: brimstone acid was \"formerly most usual\"; pyrites acid had replaced it by 1890"),
    "E687": ("former", "madder \"once of such great importance, has now been almost entirely replaced\" by alizarin"),
    "E732": ("former", "potash \"was at one time prepared by the soapmaker\"; by 1904 bought caustic"),
    "E734": ("former", "quicklime causticised pearlash \"at one time\" (same passage as E732)"),
    "E787": ("former", "\"Formerly it was the custom to boil linen in lyes of pearl ashes\""),
    "R0099": ("former", "Salsola \"was formerly grown specially\" for barilla"),
    "R0100": ("former", "barilla from Salsola \"formerly grown specially\" (same passage as R0099)"),
    "R0108": ("former", "English alum \"was formerly prepared from alum shale\""),
    "R0687": ("former", "kelp in crown glass: the materials \"used to be\" sand and kelp; \"soda ash is now generally employed\""),
    "R1365": ("failed", "the attempt to obtain spiegeleisen by adding manganese ores to the charge \"has not succeeded\""),
    "R1368": ("failed", "manganese ores added to the charge in the failed spiegeleisen attempt (same passage as R1365)"),
}
YEAR_SCOPE = {
    "R1645": ("1823 (told in 1891)", "the passage tells of Macintosh's discovery of 1823, not practice in 1891"),
}
NEW = [
    dict(link_id="E1233", of="E200", direction="output", relation="yields", yield_kind="main", material_ids="mat:pig_iron",
         material_label="No. 3 Ormesby (Cleveland) hot blast pig-iron",
         notes="Output read from the passage of E200 (second review, 16 Dec. 2026): the charge table gives the "
               "products of one ton of No. 3 Cleveland pig-iron."),
    dict(link_id="E1234", of="E201", direction="output", relation="yields", yield_kind="main", material_ids="mat:pig_iron",
         material_label="Haematite pig-iron low in phosphorus (Cumberland)",
         notes="Output read from the passage of E201 (second review, 16 Dec. 2026): Cumberland haematite is "
               "\"employed in the preparation of a pig-iron low in phosphorus\"."),
]


def main():
    links = rd(LINKS)
    cols = list(links[0].keys())
    for new, after in (("role_basis", "yield_kind"), ("practice", "year_scope")):
        if new not in cols:
            cols.insert(cols.index(after) + 1, new)
    for l in links:
        l.setdefault("role_basis", ""); l.setdefault("practice", "")
        if "role not stated in the passage" in l["notes"]:
            l["role_basis"] = "draft"
    L = {l["link_id"]: l for l in links}
    for lid, (val, why) in PRACTICE.items():
        l = L[lid]; l["practice"] = val
        if "Practice:" not in l["notes"]:
            l["notes"] = (l["notes"] + f" Practice: {val} ({why}).").strip()
    for lid, (ys, why) in YEAR_SCOPE.items():
        l = L[lid]
        if l["year_scope"] != ys:
            l["notes"] = (l["notes"] + f" Year scope was {l['year_scope']!r}: {why}.").strip(); l["year_scope"] = ys
    for n in NEW:
        if n["link_id"] in L: continue
        src = L[n["of"]]
        row = {**src, **{k: v for k, v in n.items() if k != "of"}, "role_basis": "", "practice": "",
               "placement_basis": "second review 2026-12-16"}
        links.append(row); L[row["link_id"]] = row
    # 4. pointers from carried links to the earlier printing
    def keys(l):
        return {(l["process_id"] or l["trade_id"], m, l["direction"]) for m in l["material_ids"].split("; ")}
    idx = {}
    for l in links:
        if not l["year_scope"].startswith("text carried over"):
            for k in keys(l): idx.setdefault(k, []).append(l)
    aside = []
    for f in sorted(glob.glob(str(ONT / "reading/*_rejected.tsv")) + glob.glob(str(ONT / "reading/*_new_materials.tsv"))):
        for i, r in enumerate(rd(f)):
            if r.get("notes", "").startswith("Earliest printing"): aside.append((Path(f).name, r))
    n_ptr = n_aside = 0
    for l in links:
        ys = l["year_scope"]
        if not ys.startswith("text carried over") or "Earlier printing:" in l["notes"]: continue
        yr = (re.search(r"\((\d{4})\)", ys) or [None, None])[1]
        pre = sorted({p["link_id"] for k in keys(l) for p in idx.get(k, []) if p["source_year"] == yr})
        if pre:
            l["notes"] = (l["notes"] + f" Earlier printing: {', '.join(pre)}.").strip(); n_ptr += 1; continue
        hit = [(f, r) for f, r in aside if r["process_id"] == l["process_id"] and r["direction"] == l["direction"]
               and r["source_year"] == yr and l["source_citation"] in r["notes"]]
        if hit:
            f, r = hit[0]
            same = sorted({p["link_id"] for k in keys(l) for p in idx.get(k, []) if p["slice"] == r["slice"]})
            why = (f"its slice already has {', '.join(same)}" if same else
                   "held back with the new materials" if "new_materials" in f else r.get("reason", "set aside"))
            l["notes"] = (l["notes"] + f" Earlier printing: {r['source_citation']} (not linked separately: {why}).").strip()
            n_aside += 1
        else:
            l["notes"] = (l["notes"] + " Earlier printing: not found (predecessor unresolved).").strip()
    with open(LINKS, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    unres = sum("predecessor unresolved" in l["notes"] for l in links)
    print(f"{len(links)} links; role_basis draft {sum(l['role_basis'] == 'draft' for l in links)}; practice set "
          f"{sum(bool(l['practice']) for l in links)}; carries pointed to a curated link {n_ptr}, to a set-aside row "
          f"{n_aside}, unresolved {unres}")


if __name__ == "__main__":
    main()
