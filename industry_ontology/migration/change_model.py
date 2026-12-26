"""Adopt the change model (user, 2026-12-26). Rerunnable: a second run changes nothing.

    python3 industry_ontology/migration/change_model.py && python3 industry_ontology/iri_register.py

  1. curated_v5_changes.tsv   dated statements that something changed, from inputs/change_statements_20261226.tsv
     (soap alkali, blue dye, wrought iron, tanning). Overlap is the default: "replaced" needs a source saying the older ended.
  2. curated_v5_meanings.tsv  words that stood for different things at different times.
  3. two processes that ended or shrank before 1907: charcoal fining, coke refining.
  4. gambier gets its own material; three links naming it move, with a new review event each.
  5. E851 (barilla imports "greatly declined") is marked practice = declining: it still counts, as reduced use.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUR = HERE.parent / "curated"
ON, WHO, ROUND = "2026-12-26", "Claude (claude-opus-5-6)", "change_model_20261226"


def rd(p):
    with open(p, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter="\t")
        return list(r), r.fieldnames


def wr(name, cols, rows):
    with open(CUR / name, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(rows)


def add(name, key, new):
    rows, cols = rd(CUR / name)
    have = {tuple(r[k] for k in key) for r in rows}
    rows += [{c: "" for c in cols} | n for n in new if tuple(n[k] for k in key) not in have]
    wr(name, cols, rows)


# ---------------------------------------------------------------- 1. changes
EB = {"1797": "Encyclopaedia Britannica, 3rd ed. (Edinburgh, 1797)", "1801": "Supplement to the Encyclopaedia Britannica, 3rd ed. (Edinburgh, 1801)",
      "1824": "Supplement to the Encyclopaedia Britannica, 4th-6th eds. (Edinburgh, 1824)", "1842": "Encyclopaedia Britannica, 7th ed. (Edinburgh, 1842)",
      "1860": "Encyclopaedia Britannica, 8th ed. (Edinburgh, 1853-60)", "1911": "Encyclopaedia Britannica, 11th ed. (Cambridge, 1910-11)"}
ID = {"barilla": "mat:barilla", "potash": "mat:pearl_and_pot_ashes", "kelp": "mat:kelp", "woad": "mat:woad", "indigo": "mat:indigo",
      "woad (as a dye)": "mat:woad", "woad (as a ferment for the indigo vat)": "mat:woad", "indigo from India": "mat:indigo",
      "indigo from Mexico and the West Indies": "mat:indigo", "charcoal in the blast furnace": "mat:wood_charcoal",
      "coke in the blast furnace": "mat:coke", "charcoal in the finery": "mat:wood_charcoal", "coke in the finery": "mat:coke",
      "finery with charcoal": "proc:iron_fining", "finery (makes malleable iron)": "proc:iron_fining",
      "refinery (prepares pig for puddling)": "proc:iron_refining", "puddling with coal": "proc:iron_puddling",
      "puddling by boiling, without refining": "proc:iron_puddling", "steel": "proc:steel_making", "oak bark": "mat:tanning_bark",
      "bar iron from Russia and Sweden": "mat:bar_iron", "bar iron made in Britain": "mat:bar_iron",
      "valonia": "mat:valonia", "gambier": "mat:gambier", "sumach (goat and sheep skins)": "mat:shumach",
      "sulphuric acid": "mat:sulphuric_acid", "unhairing with lime": "mat:lime", "mimosa bark from Australia": "mat:mimosa_bark",
      "mimosa bark from Natal": "mat:mimosa_bark"}
SODA = {("proc:soap_making", "factory soda (Leblanc)"): "mat:soda_ash", ("proc:alkali_making", "factory soda (Leblanc)"): "proc:alkali_making",
        ("proc:alkali_making", "factory soda (ammonia process)"): "proc:alkali_ammonia_soda"}
COLS = ["change_id", "case", "kind", "process_id", "older_id", "older_label", "newer_id", "newer_label", "extent", "when_stated",
        "from_year", "to_year", "date_basis", "place", "reason", "older_after", "source_year", "first_printed", "source_citation",
        "quote", "check_result", "check_note"]
out = []
for r in rd(HERE / "inputs/change_statements_20261226.tsv")[0]:
    p = r["process_id"].replace("NEW ", "")
    if "sumach" in r["to"]:
        p = "proc:tawing_light_leather"      # sumach was for skins; proc:tanning is hides
    cite = f"{EB[r['year']]}, {r['article']}" if r["article"] else r["headword"].strip("()")
    if "link E142" in cite:
        cite = "T. E. Thorpe, A Dictionary of Applied Chemistry, 1st ed., vol. 3 (London, 1893), p. 452 [b21713595_0003] (link E142)"
    note = r["check_note"].replace("The user supplied this change.", "Supplied by the project lead.").replace("The user: sumach", "Project lead: sumach")
    g = lambda lab: SODA.get((p, lab), ID.get(lab, ""))
    out.append(dict(zip(COLS, [r["id"], r["case"], r["kind"], p, g(r["from"]), r["from"], g(r["to"]), r["to"], r["extent"], r["when"],
                               r["from_year"], r["to_year"], r["date_basis"], r["place"], r["reason"], r["older_after"], r["year"],
                               r["first_printed"], cite, r["quote"], r["check"], note])))
if not (CUR / "curated_v5_changes.tsv").exists():      # once curated, the table is the source of truth
    wr("curated_v5_changes.tsv", COLS, out)

# ---------------------------------------------------------------- 2. meanings
MC = ["meaning_id", "term", "sense", "stands_for", "from_year", "to_year", "date_note", "source", "consequence"]
MEAN = [
 ("MN01", "soda", "ash of shore plants or seaweed", "mat:barilla;mat:kelp", "", "", "the sense in 1797; fading after the 1820s", "Britannica 1797 s.v. SOAP", "A 1797 'soda' is never mat:soda_ash, which is a factory product."),
 ("MN02", "soda", "carbonate of soda made from salt", "mat:soda_ash", "1823", "", "from Muspratt's works; both senses overlap", "Britannica 1911 s.v. ALKALI MANUFACTURE", ""),
 ("MN03", "terra japonica, catechu, cutch", "extract of Indian acacia wood", "mat:cutch", "", "", "the sense in 1810; continues", "Britannica 1810 s.v. TANNING ('mimosa catechu, commonly called Japan earth')", "From India and Burma."),
 ("MN04", "terra japonica, catechu, gambier", "extract of a shrub grown in Singapore and the Malay Archipelago", "mat:gambier", "", "", "by about 1833; overlaps MN03", "McCulloch s.v. CATECHU (Philadelphia 1852 printing); Britannica 1911 s.v. LEATHER", "The ledgers' Cutch heading includes gambier until Gambier gets its own in 1861. The word alone does not say which."),
 ("MN05", "finery, refinery", "hearth that makes malleable iron with charcoal", "proc:iron_fining", "", "", "the sense in 1797", "Britannica Supplement 1824 s.v. IRON-MAKING", ""),
 ("MN06", "finery, refinery", "hearth that prepares pig iron for puddling, with coke", "proc:iron_refining", "", "", "before 1824 to 1911", "Britannica Supplement 1824 s.v. IRON-MAKING; Britannica 1911 s.v. IRON AND STEEL", ""),
 ("MN07", "steel", "iron with enough carbon to harden", "mat:blister_steel", "", "", "the only sense until about 1860; continues", "Britannica 1911 s.v. IRON AND STEEL", "Older statements about steel do not concern the metal that gained on wrought iron."),
 ("MN08", "steel", "also low-carbon metal cast from a melt", "mat:steel_ingots", "1860", "", "about 1860", "Britannica 1911 s.v. IRON AND STEEL", "")]
if not (CUR / "curated_v5_meanings.tsv").exists():
    wr("curated_v5_meanings.tsv", MC, [dict(zip(MC, m)) for m in MEAN])

# ---------------------------------------------------------------- 3. processes
IS = "trade:iron_and_steel"
SRC = "Supplement to the Encyclopaedia Britannica, 4th-6th eds. (Edinburgh, 1824), s.v. IRON-MAKING (changes CH014, CH015)"
add("curated_v5_processes.tsv", ["process_id"], [
 dict(process_id="proc:iron_fining", process_label="Fining pig iron in the charcoal finery", home_trade_id=IS, census_status="historical", production_function="processing", function_basis="proposed; to check", historical_development="established", development_basis=SRC, note="Not in the 1907 census. When it ended is not settled: see CH014."),
 dict(process_id="proc:iron_refining", process_label="Refining pig iron in the coke refinery", home_trade_id=IS, production_function="processing", function_basis="proposed; to check", historical_development="undetermined", development_basis=SRC, note="Not named in the 1907 census; 'sometimes used' in 1911 (CH017).")])
add("curated_v5_process_trades.tsv", ["trade_id", "process_id"], [
 dict(trade_id=IS, process_id="proc:iron_fining", placement="in", printed_basis="not printed in Cd. 6320", note="earlier process, placed by its product (malleable bars)"),
 dict(trade_id=IS, process_id="proc:iron_refining", placement="in", printed_basis="not printed in Cd. 6320", note="step before puddling")])
add("curated_v5_definitions.tsv", ["concept_id"], [
 dict(concept_id="proc:iron_fining", definition="Melting pig iron with charcoal under a blast in an open hearth and hammering the lump into malleable bars.", scope_note="The finery that makes malleable iron directly, before and alongside early puddling.", exclusion_note="Not the coke refinery that only prepares pig iron for puddling (proc:iron_refining), though the same names were used. Not puddling (proc:iron_puddling).", alt_labels="charcoal finery", definition_basis="proposed (knowledge); " + SRC),
 dict(concept_id="proc:iron_refining", definition="Remelting pig iron with coke under a blast to remove part of its carbon and silicon before puddling.", scope_note="The refinery or running-out fire; its product is refined iron or plate metal, not malleable iron.", exclusion_note="Not charcoal fining (proc:iron_fining), which makes malleable iron. Not puddling (proc:iron_puddling), which could be done by boiling without it.", alt_labels="coke refinery", definition_basis="proposed (knowledge); " + SRC),
 dict(concept_id="mat:gambier", definition="Tanning and dyeing extract boiled from the leaves of the shrub Uncaria gambir.", scope_note="Grown and boiled in Singapore, the Straits and the Malay Archipelago. Period sources also call it terra japonica or catechu (curated_v5_meanings.tsv).", exclusion_note="Not cutch (mat:cutch), the extract of Indian and Burmese acacia wood.", alt_labels="", definition_basis="proposed (knowledge); McCulloch s.v. CATECHU; Thorpe 1891 s.v. LEATHER")])
rows, cols = rd(CUR / "curated_v5_definitions.tsv")
for r in rows:
    if r["concept_id"] == "mat:cutch":
        r.update(definition="Tanning and dyeing extract from the wood of Acacia catechu, from India and Burma.",
                 scope_note="Cutch and catechu; also links whose source says only terra japonica, which can mean gambier.",
                 exclusion_note="Not gambier (mat:gambier), from Uncaria gambir. A period word alone may not say which (curated_v5_meanings.tsv).",
                 alt_labels="catechu", definition_basis="proposed (knowledge); split from gambier 2026-12-26")
    if r["concept_id"] == "mat:barilla":
        r["scope_note"] = r["scope_note"].replace("until Leblanc soda displaced it", "and, in falling amounts, alongside Leblanc soda")
    if r["concept_id"] == "proc:iron_puddling":
        r["scope_note"] = r["scope_note"].replace("Includes refining of pig iron, puddling", "Includes puddling")
        if "proc:iron_refining" not in r["exclusion_note"]:
            r["exclusion_note"] += " Not the coke refinery before puddling (proc:iron_refining) or charcoal fining (proc:iron_fining)."
        r["alt_labels"] = "; ".join(a for a in r["alt_labels"].split("; ") if a != "finery")
wr("curated_v5_definitions.tsv", cols, rows)

# ---------------------------------------------------------------- 4. gambier
add("curated_v5_materials.tsv", ["material_id"], [dict(material_id="mat:gambier", material_label="Gambier", kind="substance", family="tanning_materials", note="Split from mat:cutch 2026-12-26.")])
add("curated_v5_material_commodity_crosswalk.tsv", ["material_id", "concept_id"], [
 dict(material_id="mat:gambier", concept_id="htc:0355", relation="same_goods", basis='heading "Gambier" (its own in CUST 4 from 1861)'),
 dict(material_id="mat:gambier", concept_id="htc:0206", relation="aggregate", basis='heading "Cutch and Gambier"'),
 dict(material_id="mat:gambier", concept_id="htc:0275", relation="aggregate", basis='heading "Cutch" includes gambier from Singapore before 1861'),
 dict(material_id="mat:cutch", concept_id="htc:0206", relation="aggregate", basis='heading "Cutch and Gambier"')])
MOVE = {"E1187": ("mat:cutch; mat:gambier", "names both: 'catechu, or gambier, and cutch'", "E1187; E1187__m2; E1187__q1"),
        "R0719": ("mat:gambier", "names gambier", "R0719__m2; R0719__q1"), "R0726": ("mat:gambier", "names gambier", "R0726__m2; R0726__q1")}
rows, cols = rd(CUR / "curated_v5_links.tsv")
for r in rows:
    if r["link_id"] in MOVE:
        r["material_ids"] = MOVE[r["link_id"]][0]
    if r["link_id"] in ("E1199", "E1229") and "gambier" not in r["notes"]:
        r["notes"] = "; ".join(filter(None, [r["notes"], "terra japonica: the quote does not say whether cutch or gambier"]))
    if r["link_id"] == "E851":
        r["practice"] = "declining"
wr("curated_v5_links.tsv", cols, rows)
pid = {r["link_id"]: r["process_id"] for r in rows}
ev = [dict(link_id=k, process_id=pid[k], review_round=ROUND, reviewer=WHO, reviewed_on=ON, grade="T", finding=v[1], action="material now " + v[0], method="model_reviewed", target_version=v[2]) for k, v in MOVE.items()]
ev.append(dict(link_id="E851", process_id=pid["E851"], review_round=ROUND, reviewer=WHO, reviewed_on=ON, grade="T", finding="the quote states a decline, not plain use", action="practice declining", method="model_reviewed", target_version="E851; E851__q1"))
add("curated_v5_link_reviews.tsv", ["link_id", "review_round"], ev)
print(len(out), "changes;", len(MEAN), "meanings")
