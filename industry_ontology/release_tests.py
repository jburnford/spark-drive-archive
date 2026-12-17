"""Release tests for the v5 industry ontology: small, repeatable checks of the distinctions historical use depends on.

usage: python3 industry_ontology/build_v5.py && DRAFT=draft/v2 python3 industry_ontology/draft/match_proposals.py
       python3 industry_ontology/release_tests.py

From the two round-two reviews (16 December 2026, LOD_RELEASE_PLAN.md section 7). Exit status 1 if any test fails.
"""
import csv, os, sys
from pathlib import Path

ONT = Path(__file__).resolve().parent
sys.path.insert(0, str(ONT)); sys.path.insert(0, str(ONT / "draft"))
from eligibility import why_not, role
from resolve_labels import sourced_new

DR = os.environ.get("DRAFT", "draft/v2")
rd = lambda p: list(csv.DictReader(open(ONT / p, encoding="utf-8"), delimiter="\t"))
L = {l["link_id"]: l for l in rd("curated/curated_v5_links.tsv")}
D = {(r["process"], r["role"], r["material"]): r for r in rd(f"{DR}/proposed_matched.tsv")}
fails = []


def test(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f": {detail}"))
    if not ok: fails.append(name)


# 1. reprinted text does not fill a later slice: the 1878 Dartford account repeats 1861 (R1338-40)
for m in ("wheat", "flour"):
    r = D[("grain_milling", "in" if m == "wheat" else "out", m)]
    test(f"grain milling: {m} stays open in the 1890 slice", "9" in r["slices_unconfirmed"].split(), r["status"])
test("R1338-40 are carried-over text", all(why_not(L[i]) == "text carried over" for i in ("R1338", "R1339", "R1340")))

# 2. a failed attempt is not a yield (R1365); the passages that do document pig iron give the 1890 output
test("R1365 (spiegeleisen attempt that failed) does not count", why_not(L["R1365"]) == "failed practice", why_not(L["R1365"]))
r = D[("iron_smelting", "out", "spiegeleisen")]
test("iron smelting: spiegeleisen stays open in the 1890 slice", "9" in r["slices_unconfirmed"].split(), r["status"])
r = D[("iron_smelting", "out", "pig_iron")]
test("iron smelting: pig iron confirmed in 1890 from the E200/E201 passages",
     r["status"] == "confirmed" and ("E1233" in r["evidence"] or "E1234" in r["evidence"]), r["status"] + " " + r["evidence"][:80])

# 3. every held-back id names one row (Q0001 once meant emery and a census product)
held = sourced_new(DR)   # raises if an id is missing or repeated across files
ids = [h for h, _, _ in held]
test("held-back ids are unique and reader-specific", len(ids) == len(set(ids)) and all(i[0] in "HQS" for i in ids))

# 4. bread rests on held-back links only: visible as such, while the curated output stays empty
r = D[("bread_baking", "out", "bread")]
cur_out = [l for l in L.values() if l["process_id"] == "proc:bread_baking" and l["direction"] == "output" and not why_not(l)]
test("bread: output confirmed only by held-back links", r["confirmed_by"] == "held" and not cur_out,
     f"{r['confirmed_by']} / {len(cur_out)} curated outputs")

# 5. roles the source does not state, and outputs with no rank, confirm no role
test("role not stated -> no confirmable role", role({"relation": "transforms", "role_basis": "draft"}) == "in?")
test("output with no rank -> not counted as main", role({"relation": "yields", "yield_kind": ""}) == "out?")

# 6. former and retrospective passages do not count (E610 brimstone acid; R1645 Macintosh 1823)
test("E610 (formerly most usual) does not count", why_not(L["E610"]) == "former practice", why_not(L["E610"]))
test("R1645 (an 1823 discovery told in 1891) does not count for 1890", why_not(L["R1645"]).startswith("describes 1823"))

# 7. every carried link points to its earlier printing
bad = [i for i, l in L.items() if l["year_scope"].startswith("text carried over")
       and ("Earlier printing:" not in l["notes"] or "predecessor unresolved" in l["notes"])]
test("every carried link points to its earlier printing", not bad, ", ".join(bad[:10]))

# 8. the matcher and the coverage table use the same rule: no excluded link is cited as evidence for a proposal
used = {i for r in D.values() for i in r["evidence"].split("; ") if i}
leaked = sorted(i for i in used if i in L and why_not(L[i]))
test("no excluded link is cited as proposal evidence", not leaked, ", ".join(leaked[:10]))

# 9. material identity (round-two mapping review): the form the passage supports, no more and no less
W = {w["link_id"] for w in rd("curated/curated_v5_withdrawn_links.tsv")}
test("corrosive sublimate is not calomel (R2059, R2289)",
     all(L[i]["material_ids"] == "mat:corrosive_sublimate" for i in ("R2059", "R2289")))
test("coir in rope is the fibre, not coir cordage (R1626)", L["R1626"]["material_ids"] == "mat:coir_fibre")
test("leather with no form stated stays unspecified (R2099, R2101)",
     all(L[i]["material_ids"] == "mat:leather" for i in ("R2099", "R2101")))
test("a general definition of weaving gives linen weaving no cotton (R1397 withdrawn)", "R1397" in W and "R1397" not in L)
test("linseed in a list of oils is the oil (R0957, R1712)", all(L[i]["material_ids"] == "mat:linseed_oil" for i in ("R0957", "R1712")))

# 10. named links from the reviews (migration/round2_links.py)
test("British patent-still inputs exclude the UK alcohol list (R1538-42 sit on the trade)",
     not any(L[i]["process_id"] for i in ("R1538", "R1539", "R1540", "R1541", "R1542"))
     and all(L[i]["trade_id"] == "trade:spirit_distilling" for i in ("R1538", "R1542")))
lb07 = [l for l in L.values() if l["process_id"] == "proc:lampblack_making" and l["direction"] == "output"
        and l["slice"] == "s1907" and not why_not(l)]
test("lampblack making: 1907 output stays open (R0307 gives a use, not production)", not lb07, ", ".join(l["link_id"] for l in lb07))
test("a refining reagent is auxiliary, the oil refined is the input (R0359, E1235)",
     L["R0359"]["material_ids"] == "mat:rape_oil" and L["E1235"]["relation"] == "uses_as_auxiliary")
test("bone ash, not bones, enters bone china (R1584)", L["R1584"]["process_id"] == "proc:china_making" and L["R1584"]["material_ids"] == "mat:bone_ash")
test("French and Flemish scutching is foreign practice (R1282)", why_not(L["R1282"]) == "foreign practice")
test("a failed or unranked yield never confirms a main output: spent bark reused is an input (R1770)",
     L["R1770"]["direction"] == "input")

# 11. the knowledge-first draft (draft/v2/patch_round2.tsv, materials_patch.tsv)
EQUIP = [("coal_mining", "mine_machinery"), ("coal_mining", "wire_ropes"), ("electricity_generation", "dynamos_motors_and_electrical_apparatus"),
         ("electricity_generation", "steam_turbines"), ("gas_making", "gas_meters"), ("calico_textile_printing", "engraved_copper_rollers")]
test("equipment is not proposed as a material input", not any(k for k in D if (k[0], k[2]) in EQUIP))
test("rope making's main product, ordinary cordage, is proposed in every slice",
     D.get(("rope_twine", "out", "cordage"), {}).get("slices") == "4 9 7")
test("sheet-steel slips, not finished pens, enter pen making", ("steel_pen_making", "in", "pen_steel_slips") in D
     and ("steel_pen_making", "in", "steel_pens") not in D)
HL = {h: m for h, r, m in held}
test("organ wood and metal is not read as tin-lead pipe metal", HL.get("H0520") != "mat:organ_pipe_metal", HL.get("H0520"))
test("finings are a product apart from isinglass", ("isinglass_finings", "out", "brewers_finings") in D
     and ("isinglass_finings", "in", "isinglass") in D)
test("rails of a kind not stated stay generic in the earliest slice",
     "4" in D.get(("steel_rolling_forging", "out", "rails"), {}).get("slices", "")
     and "4" not in D.get(("steel_rolling_forging", "out", "steel_rails"), {}).get("slices", "4"))

print(f"\n{len(fails)} failed" if fails else "\nall release tests passed")
sys.exit(1 if fails else 0)
