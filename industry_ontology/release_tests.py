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

# 4. in the draft bread rested on held-back links only, visible as such; its curated output now comes from the 1907 census (2027-01-01)
r = D[("bread_baking", "out", "bread")]
cur_out = [l for l in L.values() if l["process_id"] == "proc:bread_baking" and l["direction"] == "output" and not why_not(l)]
test("bread: the draft's output rests on held-back links; the curated one on the census",
     r["confirmed_by"] == "held" and bool(cur_out) and all(l["evidence_kind"] == "census_return" for l in cur_out),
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

# 12. seven-process pilot (migration/pilot_fixes.py, curated_v5_link_reviews.tsv, curated_v5_definitions.tsv)
PILOT = ["proc:brewing", "proc:lime_burning", "proc:iron_smelting", "proc:grain_milling",
         "proc:worsted_alpaca_mohair_spinning", "proc:soap_making", "proc:soft_soap_boiling", "proc:tanning"]
import reviews as review_log  # noqa: E402
REV = review_log.current()            # latest event per link by round order; raises on an E
HIST = review_log.history()
DEF = {r["concept_id"] for r in rd("curated/curated_v5_definitions.tsv")}
unrev = [l["link_id"] for l in L.values() if l["process_id"] in PILOT and l["link_id"] not in REV]
test("every pilot link has a review grade", not unrev, ", ".join(unrev))
test("every pilot process has a definition, scope and exclusion note", all(p in DEF for p in PILOT))
raw = [l["link_id"] for l in L.values() if l["process_id"] == "proc:worsted_alpaca_mohair_spinning"
       and l["direction"] == "input" and l["material_ids"] in ("mat:wool", "mat:mohair_alpaca")]
test("worsted spinning takes tops, not raw wool or alpaca (raw fibre goes to the trade or to combing)", not raw, ", ".join(raw))
test("soda from barilla, kelp or black ash becomes part of hard soap (E777, E778, E851, E142)",
     all(L[i]["relation"] == "transforms" for i in ("E777", "E778", "E851", "E142")))
test("soap-makers' own soda making is alkali making (R1698, R1700)",
     all(L[i]["process_id"] == "proc:alkali_making" for i in ("R1698", "R1700")))
test("1797-1817 Britannica soap text does not count for the 1840 slice",
     all(why_not(L[i]) == "text carried over" for i in ("E777", "E778", "E779", "E780", "E819", "E820", "E821",
                                                         "E822", "E823", "E1231", "E1232", "E731")))
test("1912 Thorpe sentences unchanged since 1891 do not count for 1907 (R0447, R0724-26, R2180)",
     all(why_not(L[i]) == "text carried over" for i in ("R0447", "R0724", "R0725", "R0726", "R2180")))
test("1840 hard soap, tanning and kelp burning keep a current output (E1237, E1253, E1255)",
     all(L[i]["direction"] == "output" and not why_not(L[i]) for i in ("E1237", "E1253", "E1255")))
test("E1236 (1842 TANNING) is the 1810 text and does not count", why_not(L["E1236"]) == "text carried over")
test("Russia leather is foreign practice (E1193); divi-divi in 1842 is only possible (E1230)",
     why_not(L["E1193"]) == "foreign practice" and L["E1230"]["practice"] == "possible")
test("malt is not an output of brewing (R0007)", "mat:malt" not in L["R0007"]["material_ids"])

# 12b. gap reading (migration/pilot_gaps.py)
COV = {r["process_id"]: r for r in rd("build/v5_coverage.tsv")}
test("lime burning, worsted spinning and soft soap are covered in every slice after the gap reading",
     all(COV[p]["covered"] == "yes" for p in ("proc:lime_burning", "proc:worsted_alpaca_mohair_spinning", "proc:soft_soap_boiling")))
test("fish oil in soft soap by 1898 is a former Scottish practice (E1250)", why_not(L["E1250"]) == "former practice")

# 12c. Britannica 1823 check (migration/eb1823_carries.py)
EB11 = rd("reading/eb_earlier_printings_EB11.tsv")
test("every 1823 Britannica passage found in an earlier edition is counted as carried text, with its earlier printing",
     bool(EB11) and all(why_not(L[r["link_id"]]) == "text carried over" and "Earlier printing:" in L[r["link_id"]]["notes"]
                        for r in EB11 if r["earliest_code"]))
test("E1109 cites the LINLITHGOW entry it quotes", "s.v. LINLITHGOW" in L["E1109"]["source_citation"]
     and "/104.html" in L["E1109"]["source_citation"])

# 12d. carried text counts when first printed inside its slice (eligibility.carried_from)
_c = lambda ys, sl: why_not({"year_scope": ys, "slice": sl})
test("text first printed inside the slice counts; before the slice, or undated, it does not",
     _c("text carried over from Britannica 6th ed. (1823)", "s1840") == ""
     and _c("text carried over from Britannica 4th ed. (1810)", "s1840") == "text carried over"
     and _c("text carried over from Britannica 2nd ed. (1778-83)", "s1840") == "text carried over"
     and _c("text carried over from Thorpe 1893 iii (1893)", "s1907") == "text carried over"
     and _c("text carried over from an earlier printing", "s1890") == "text carried over")

# 12e. Britannica 1842/1853-60 check (migration/eb_carries_1842_1860.py)
EB15_16 = rd("reading/eb_earlier_printings_EB15.tsv") + rd("reading/eb_earlier_printings_EB16.tsv")
FALSE_TRIGRAM, REVISED_EB = {"E900", "E902", "E935"}, {"E810", "E957", "E1140", "E1144", "E1145", "E1131", "E1142"}
test("1842/1850s passages first printed in 1824 or 1842 count; those first printed before 1820 do not",
     all(bool(why_not(L[r["link_id"]])) == (r["earliest_code"] in {"EB.1", "EB.4", "EB.5", "EB.7", "EB.9", "EB.10"})
         for r in EB15_16 if r["earliest_code"] and r["link_id"] in L  # withdrawn links leave the check
         and r["link_id"] not in FALSE_TRIGRAM | REVISED_EB
         and L[r["link_id"]]["evidence_kind"] != "foreign_practice" and not L[r["link_id"]]["practice"]))
test("revised passages are noted but not carried (E810 citric/tartaric acid, E957 sapanwood)",
     all(not L[i]["year_scope"].startswith("text carried over") and "revised" in L[i]["notes"] for i in REVISED_EB))
test("false trigram matches fall back to the exact match: E900/E902 1842 (counts), E935 1810 (does not)",
     "7th ed. (1842)" in L["E900"]["year_scope"] and not why_not(L["E902"]) and why_not(L["E935"]) == "text carried over")

# 12f. U-grade recheck (migration/u_grade_recheck.py)
test("E006 (Simmonds 1863 text) and E012 (McCulloch 1834 text) do not count for 1870-99",
     why_not(L["E006"]) == "text carried over" and why_not(L["E012"]) == "text carried over")
test("palm oil in hard soap, 1870-99, rests on Thorpe 1893 (E1256)", not why_not(L["E1256"]) and L["E1256"]["slice"] == "s1890")
test("R0006 quotes Pereira's dated statement (1834) and counts", "1834" in L["R0006"]["quote"] and not why_not(L["R0006"]))
test("E829 'crude soda' is soda ash, not black ash", L["E829"]["material_ids"] == "mat:soda_ash")
test("every U grade from the first pilot pass has been rechecked", all(r["review_round"] != "pilot_20261217"
                                                                      for r in REV.values() if r["grade"] == "U"))

# 13. accepted IRI patterns (2026-12-17): permanent once published
from export_rdf import iri  # noqa: E402
B_ = "https://jimclifford.ca/spark-drive-archive/"
test("IRI patterns are the accepted ones", [str(x) for x in (
    iri("process", "proc:tanning"), iri("trade", "trade:leather"), iri("material", "mat:hides"),
    iri("slice", "s1840"), iri("assertion", "E1236"), iri("assertion", "E825__m2"), iri("evidence", "E1236__q1"),
    iri("commodity", "htc:0022"), iri("commodity", "htc:led_tanners_waste"))] == [B_ + x for x in (
    "ontology/proc_tanning/#concept", "ontology/trade_leather/#concept", "ontology/mat_hides/#concept",
    "ontology/slice_s1840/#concept", "ontology/v5_assertion/E1236/#resource", "ontology/v5_assertion/E825__m2/#resource",
    "ontology/v5_assertion/E1236__q1/#resource", "id/00/0022/#concept", "id/led/led_tanners_waste/#concept")])


# --- 12g. structured dating, both bounds (round-three review, blocker 1) -------------------------------------------
from eligibility import dating  # noqa: E402
_syn = lambda sl, sy, ys: {"slice": sl, "source_year": sy, "year_scope": ys, "evidence_kind": "", "practice": ""}
test("a passage printed after its slice ends does not count (both bounds tested)",
     why_not(_syn("s1890", "1905", "current")).startswith("describes 1905, after"))
test("s1907 closes in 1912: a 1913 printing does not count for it, a 1912 one does",
     why_not(_syn("s1907", "1913", "")) != "" and why_not(_syn("s1907", "1912", "")) == "")
test("a range across a slice boundary is held back until reviewed (E728, 1841 to 1878)",
     why_not(L["E728"]) == "period crosses the slice boundary")
test("separate dates in one passage: the one inside the slice counts (E137, 1861 and 1886)", not why_not(L["E137"]))
test("practice continuing to a printing inside the slice counts (R1653, since 1816; 1912)", not why_not(L["R1653"]))
test("R1363 (Neilson's first trials, told in 1861) has no date of its own and does not count",
     why_not(L["R1363"]) == "described period not dated" and dating(L["R1363"])["described_basis"] == "undated_retrospective")
test("a bare earlier year counts no longer (E729, 1845, for 1870-99; E229, by 1861, reprinted 1878)",
     why_not(L["E729"]).startswith("describes 1845") and why_not(L["E229"]).startswith("describes 1861"))
test("carries name the earliest printing found (E731 1771; E821, E822, E1109 1797)",
     [dating(L[k])["first_from"] for k in ("E731", "E821", "E822", "E1109")] == [1771, 1797, 1797, 1797])
_ov = {r["link_id"]: r for r in rd("curated/curated_v5_dating_overrides.tsv")}
test("E778 keeps its by-eye 1810 against the search's 1817, and the override is logged",
     dating(L["E778"])["first_from"] == 1810 and _ov["E778"]["decision"] == "keep curated")
test("every carried link names its first printing with a year", all(
     dating(l)["first_from"] for l in L.values() if l["year_scope"].startswith("text carried over")))

# --- 13. IRI stability (round-three review, blocker 7) ---------------------------------------------------------------
import copy, subprocess  # noqa: E402,E401
from iri_register import Register, qhash  # noqa: E402
REG_ROWS = rd("curated/curated_v5_iri_register.tsv")
test("IRI register is up to date with the links",
     subprocess.run([sys.executable, "iri_register.py", "--check"], cwd=Path(__file__).parent,
                    capture_output=True).returncode == 0)
L = {l["link_id"]: l for l in rd("curated/curated_v5_links.tsv")}


def keys_after(change):
    reg = Register(copy.deepcopy(REG_ROWS)); links = copy.deepcopy(list(L.values()))
    change({l["link_id"]: l for l in links})
    reg.apply(links, {}, "test", "test")
    return reg
before = {(r["link_id"], r["material_id"]): r["key"] for r in REG_ROWS if r["kind"] == "assertion" and r["status"] == "current"}
rev = keys_after(lambda d: d["E825"].update(material_ids="; ".join(reversed(d["E825"]["material_ids"].split("; ")))))
test("reversing E825's materials leaves every assertion IRI with its material",
     {(r["link_id"], r["material_id"]): r["key"] for r in rev.rows if r["kind"] == "assertion" and r["status"] == "current"} == before
     and before[("E825", "mat:tallow")] == "E825" and before[("E825", "mat:rosin")] == "E825__m4")
sub = keys_after(lambda d: d["E1236"].update(quote="A substituted quote."))
q = {r["key"]: r for r in sub.keys("evidence", "E1236")}
test("a substituted quote gets a new key and the old one points to it",
     q["E1236__q1"]["status"] == "superseded" and q["E1236__q1"]["replaced_by"] == "E1236__q2"
     and q["E1236__q2"]["status"] == "current" and q["E1236__q2"]["quote_sha1"] == qhash("A substituted quote."))
rep = keys_after(lambda d: d["E1237"].update(material_ids="mat:soft_soap"))
a = {r["key"]: r for r in rep.keys("assertion", "E1237")}
test("a replaced material keeps its old key as superseded and the new pair gets a new key",
     a["E1237"]["status"] == "superseded" and a["E1237"]["replaced_by"] == "E1237__m2" and a["E1237__m2"]["material_id"] == "mat:soft_soap")
test("the pilot's own substitutions are recorded (R0006 and R2357 quotes, E829 material)",
     all(any(r["key"] == k and r["status"] == "superseded" for r in REG_ROWS) for k in ("R0006__q1", "R2357__q1", "E829")))

# --- 14. roles (round-three review: transforms is not primacy) -------------------------------------------------------
from rdflib import Graph as _G, Literal as _Lit, URIRef as _U  # noqa: E402
_pg = _G().parse(Path(__file__).parent / "build" / "v5_pilot.ttl")
_T = lambda n: _U(f"{B_}ontology/{n}/#resource")
test("no assertion is ranked primary_feedstock without a quote that ranks it",
     not list(_pg.subjects(_T("productionRole"), _Lit("primary_feedstock"))))
test("transformed inputs keep their reading as inputRelation, not as a role",
     len(list(_pg.subjects(_T("inputRelation"), _Lit("transforms")))) > 100)
test("draft roles give neither a role nor an input relation",
     all(not list(_pg.objects(s, _T("productionRole"))) and not list(_pg.objects(s, _T("inputRelation")))
         for l in L.values() if l["role_basis"] == "draft"
         for s in _pg.subjects(_U("http://purl.org/dc/terms/identifier"), _Lit(l["link_id"]))))

# --- 13b. review history apart from the current grade (round-three review, blocker 4) --------------------------------
ALL_EV = [e for ev in HIST.values() for e in ev]
test("no link's current grade is an E (a correction is regraded as it now stands)",
     all(r["grade"] in review_log.GRADES for r in REV.values()))
test("R2312 and E829 are regraded after their corrections (C and B)",
     REV["R2312"]["grade"] == "C" and REV["E829"]["grade"] == "B" and REV["E829"]["review_round"] == "regrade_20261217")
test("every review event says how it was made and what it judged",
     all(e["method"] in review_log.METHODS and e["target_version"] for e in ALL_EV))
_keys = {r["key"] for r in REG_ROWS}
test("every judged key is in the IRI register",
     all(k.strip() in _keys for e in ALL_EV for k in e["target_version"].split(";")))
test("the pilot's review of R0006 judged the quote since superseded (R0006__q1)",
     HIST["R0006"][0]["target_version"].endswith("R0006__q1") and REV["R0006"]["target_version"].endswith("R0006__q2"))
test("R0006 (an illegal adulterant) no longer carries B", REV["R0006"]["grade"] != "B")
test("R1368 quotes the failure clause, as R1365 does",
     "has not succeeded" in L["R1368"]["quote"] and L["R1368"]["practice"] == "failed")

# --- 13c. claim status: the default export holds positive claims; exclusions go to the audit file (blocker 5) -------
_au = _G().parse(Path(__file__).parent / "build" / "v5_pilot_audit.ttl")
_st = lambda g_: {str(o) for o in g_.objects(None, _T("claimStatus"))}
test("default export: no not-counted or unresolved assertion", not (_st(_pg) & {"not_counted", "unresolved"}))
test("audit file: only not-counted or unresolved assertions, each with its quote",
     _st(_au) <= {"not_counted", "unresolved"} and all(list(_au.objects(x, _T("preferredEvidence")))
                                                      for x in _au.subjects(_T("claimStatus"), None)))
test("failed and possible practice (R1365, R1368, E1230) are in the audit file, not the default",
     all(list(_au.subjects(_U("http://purl.org/dc/terms/identifier"), _Lit(k)))
         and not list(_pg.subjects(_U("http://purl.org/dc/terms/identifier"), _Lit(k))) for k in ("R1365", "R1368", "E1230")))
test("no review status without a logged check (no default value)",
     "machine_read_quote_checked" not in {str(o) for o in _pg.objects(None, _T("reviewStatus"))})

# --- 15. student holdout (benchmark/make_holdout.py): frozen, and untouched by model or reviewer --------------------
import json as _json  # noqa: E402
_hm = _json.load(open(Path(__file__).parent / "benchmark" / "holdout_v1.json", encoding="utf-8"))
_held = set(_hm["held_out_links"])
test("holdout_v1 is frozen (its file matches the manifest)",
     subprocess.run([sys.executable, "benchmark/make_holdout.py", "--check"], cwd=Path(__file__).parent,
                    capture_output=True).returncode == 0)
test("holdout_v1: 200 sampled, 100 hard, 30 of each double-scored",
     _hm["probability_sample"] == 200 and _hm["hard_cases"] == 100 and _hm["double_scored"] == 60)
test("no held-out link has a review event (students score them first)",
     not (_held & {e["link_id"] for e in ALL_EV}), ", ".join(sorted(_held & {e["link_id"] for e in ALL_EV})))

# --- 16. definitions for every concept (migration/definitions_v1.py) ------------------------------------------------
import re as _re  # noqa: E402
_defs = {r["concept_id"]: r for r in rd("curated/curated_v5_definitions.tsv")}
_pl = {r["process_id"]: r["process_label"] for r in rd("curated/curated_v5_processes.tsv")}
_ml = {r["material_id"]: r["material_label"] for r in rd("curated/curated_v5_materials.tsv")}
_nl = lambda s: _re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()
_miss = [c for c in list(_pl) + list(_ml) if c not in _defs or not all(_defs[c][k].strip() for k in ("definition", "scope_note", "exclusion_note"))]
test("every process and material has a definition, scope note and exclusion note", not _miss, ", ".join(_miss[:20]))
_own = {}
for _c, _r in _defs.items():
    for _x in filter(None, (s.strip() for s in _r["alt_labels"].split(";"))):
        _own.setdefault(_nl(_x), set()).add(_c)
_pref = {_nl(l): c for c, l in {**_pl, **_ml}.items()}
_two = sorted(k for k, v in _own.items() if len(v) > 1 or (k in _pref and _pref[k] not in v))
test("no alternative label names two concepts or another concept's preferred label", not _two, "; ".join(_two[:20]))
_cand = {(r["concept_id"], _nl(r["label"])) for r in rd("curated/curated_v5_label_candidates.tsv")}
test("unattested label candidates are not published as alternative labels",
     not {(c, k) for k, v in _own.items() for c in v} & _cand)

# --- 17. the 1797 slice (migration/eb1797_links.py): the 3rd edition and its Supplement, practice only --------------------
_c97 = {r["claim"]: r for r in rd("migration/inputs/eb1797_claims_20261225.tsv")}
_l97 = [l for l in L.values() if l["slice"] == "s1797"]
_k97 = lambda l: _c97.get(l["placement_basis"].rsplit("claim ", 1)[-1])
test("every 1797 link comes from one accepted claim, quote for quote",
     len(_l97) == len(_c97) and all(_k97(l) and _k97(l)["quote"] == l["quote"] for l in _l97))
test("1797 links cite the 3rd edition (1797) or its Supplement (1801)",
     all(l["source_year"] in ("1797", "1801") and l["source_year"] in l["source_citation"] for l in _l97))
_b97 = [l["link_id"] for l in _l97 if bool(l["practice"]) == (not why_not(l))]
test("a 1797 link counts unless its practice was already past, reprinted or not", not _b97, ", ".join(_b97[:20]))
test("text first printed in 1771 is dated 1771 (E731 as reprinted in 1797)",
     all(dating(l)["first_from"] == int(_k97(l)["first_printed"]) for l in _l97 if _k97(l)["first_printed"] == "1771"))
_hp = {(L[i]["process_id"], m) for i in _held for m in L[i]["material_ids"].split("; ")}
test("no 1797 link touches a pair the students score first (pairs not named here)",
     not any((l["process_id"], m) in _hp for l in _l97 for m in l["material_ids"].split("; ")))
test("a British place is given for every B grade in 1797, and for no T",
     all((_k97(l)["grade"] == "B") == bool(l["place_scope"]) for l in _l97))

# --- 18. the change model (migration/change_model.py) ----------------------------------------------------------------
_ch = rd("curated/curated_v5_changes.tsv")
test("a decline still counts, marked as declining (E851, barilla)", L["E851"]["practice"] == "declining" and not why_not(L["E851"]))
test("'replaced' only where a source says the older thing ended",
     all(c["extent"] == "wholly" and "ended" in c["older_after"] for c in _ch if c["kind"] == "replaced"))
test("every change that names an older thing says what became of it", all(c["older_after"] for c in _ch if c["older_label"]))
test("no change statement touches a pair the students score first (pairs not named here)",
     # a change that names no process says nothing about use, so it cannot match a sealed trade-level pair (user, 2027-01-01)
     not any(c["process_id"] and (c["process_id"], c[k]) in _hp for c in _ch for k in ("older_id", "newer_id")))
test("sumach is recorded for skins, not hides (CH030)",
     all(c["process_id"] == "proc:tawing_light_leather" for c in _ch if "mat:shumach" in (c["older_id"], c["newer_id"])))
test("gambier links are not filed as cutch (R0719, R0726)", all(L[i]["material_ids"] == "mat:gambier" for i in ("R0719", "R0726")))
test("no evidence is 'not known', never an ending: each 'said ended' names its change",
     all(not r[s].startswith("said ended") or r[s].split(": ")[1] in {c["change_id"] for c in _ch}
         for r in rd("build/v5_states.tsv") for s in ("s1797", "s1840", "s1890", "s1907")))

_cp = rd("curated/curated_v5_change_places.tsv")
_cid = {c["change_id"]: c for c in _ch}
test("each change place names a known change, a role and a place, once",
     all(r["change_id"] in _cid and r["role"] in ("felt_at", "older_source", "newer_source") and r["place_id"] and r["lat"]
         and r["relation"] in ("exact", "wider") for r in _cp)
     and len({(r["change_id"], r["role"], r["place_id"]) for r in _cp}) == len(_cp))
test("a change place quotes the change record's own words",
     all(r["as_stated"] == _cid[r["change_id"]][{"felt_at": "place", "older_source": "older_label", "newer_source": "newer_label"}[r["role"]]]
         for r in _cp))

print(f"\n{len(fails)} failed" if fails else "\nall release tests passed")
sys.exit(1 if fails else 0)
