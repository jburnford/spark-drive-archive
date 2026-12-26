"""Coffee, chicory and tea: a trade the 1907 census left out, three processes, five materials, 21 links (2026-12-26).

usage: python3 industry_ontology/migration/coffee_chicory_tea.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Added at the user's direction, 2026-12-26.

Why it was missing: v5 took its trades from Cd. 6320, whose census exempted tea blending and packing, coffee roasting,
grinding and packing, and coffee and chicory mixing as "incidental to the selling of the goods" (pp. 2, 24).
Raw and roasted are separate materials because the ledgers print them as separate headings. Chicory is mixed in at the
coffee roaster's, so the mixing is part of coffee roasting and grinding. Lard is transformed, not auxiliary: it stays on
the chicory (role rule of eb1911_links.py).
Reprints: the 1911 Britannica on roasting chicory repeats the 9th edition (1876) and is marked so; its account of coffee
roasting repeats the 9th edition too (1877), so the 1877 printing is cited and the 1911 one is not used. Spons 1882 on lard
rewords Ure-Hunt 1861.
Tea blending is attested here only from 1893: the first evidence read, not the start of the practice.
Grade: B where the passage states British practice, otherwise T.
Moved: the 1851 census heading "Chicory manufacture", which had been filed under spice grinding for want of a place.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON, FIRST_ID = "coffee_tea_20261226", "2026-12-26", 3700   # ids R3700-R3749 agreed for this branch
TRADE = "trade:coffee_chicory_tea"
BASIS = "proposed (knowledge)"
CD = ("Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), p. 24 "
      "[cd6320_1912_final_report_census_of_production_1907]")
CD_QUOTE = "The processes of tea blending and packing, coffee roasting, grinding, and packing, coffee and chicory mixing"
URE = "Andrew Ure, A Dictionary of Arts, Manufactures, and Mines (London, 1839), s.v. COFFEE, p. 309 (OCR page marker 328) [b2930345x]"
HUNT = "Ure's Dictionary of Arts, Manufactures, and Mines, ed. R. Hunt (London, 1861), vol. I, s.v. CHICORY, p. 656 (OCR page marker 671) [b21780559_0001]"
SPONS = ("Spons' Encyclopaedia of the Industrial Arts, Manufactures, and Raw Commercial Products, vol. I (London, 1882), s.v. CHICORY, "
         "p. 632 (OCR page marker 645) [b21780572_0001]")
EB9 = "Encyclopaedia Britannica, 9th ed. (Edinburgh, {}), vol. {}, s.v. {} [Nineteenth-Century Knowledge Project transcription, {}]"
EB9_CH = EB9.format(1876, 5, "CHICORY, p. 614", "kp-eb0905-061404")
EB9_CO = EB9.format(1877, 6, "COFFEE, article beginning p. 110", "kp-eb0906-011001")
EB11 = "Encyclopaedia Britannica, 11th ed. (1910-11), vol. 6, s.v. CHICORY, p. 131 [https://britannica11.org/article/06-0144-491218]"
TH93 = "T. E. Thorpe, A Dictionary of Applied Chemistry, 1st ed., vol. 3 (1893), s.v. TEA, p. 791 (OCR page marker 804) [b21713595_0003]"
TH12 = "T. E. Thorpe, A Dictionary of Applied Chemistry, rev. ed., vol. 2 (1912), s.v. CHICORY, p. 1 (OCR page marker 12) [b31355080_0002]"
TH13 = "T. E. Thorpe, A Dictionary of Applied Chemistry, rev. ed., vol. 5 (1913), s.v. TEA, p. 432 (OCR page marker 443) [b31355080_0005]"

# id: label, definition, scope, exclusion, alt labels, [(concept, relation, heading)]
MATERIALS = {
    "coffee": ("Coffee (raw)", "The dried seeds of Coffea arabica and its kin, as imported and before roasting.",
               "Raw coffee of all growths.", "Not roasted or ground coffee (mat:coffee_roasted). Not chicory (mat:chicory_root).",
               "coffee beans; coffee berries", [("0076", "same_goods", "Coffee"), ("0326", "same_goods", "Coffee Raw")]),
    "coffee_roasted": ("Coffee, roasted or ground", "Coffee after roasting, whole or ground, as sold for making the drink.",
                       "Roasted coffee, whole or ground.",
                       "Not raw coffee (mat:coffee). Not roasted chicory (mat:chicory_roasted), which was often mixed with it.",
                       "ground coffee; roasted coffee",
                       [("1040", "same_goods", "Coffee Kiln Dried Roasted or Ground"), ("1190", "joint_heading", "Coffee and Chicory mixed")]),
    "chicory_root": ("Chicory root (raw or kiln-dried)", "The root of Cichorium intybus, sliced and kiln-dried for the roaster.",
                     "Raw and kiln-dried root, home-grown or imported.",
                     "Not roasted or ground chicory (mat:chicory_roasted). Not the leaves grown for salad or fodder.", "succory root",
                     [("0771", "same_goods", "Chicory Raw or Kiln-Dried"), ("1737", "aggregate", "Chicory Other Vegetable matter")]),
    "chicory_roasted": ("Chicory, roasted or ground", "Chicory root roasted and ground, used with coffee or in place of it.",
                        "Roasted chicory, whole or ground.", "Not the raw or kiln-dried root (mat:chicory_root). Not coffee (mat:coffee_roasted).",
                        "ground chicory", [("0811", "same_goods", "Chicory Roasted or Ground"), ("1190", "joint_heading", "Coffee and Chicory mixed")]),
    "tea": ("Tea", "The dried leaf of Camellia sinensis, made up in the country of growth and imported ready for use.",
            "Black and green tea of all growths.", "Not the making of tea from the green leaf, done where it was grown.", "",
            [("0081", "same_goods", "Tea"), ("1984", "narrower", "Tea for the Manufacture of Caffeine")]),
}
FAMILY = "foods"
# id: label, definition, scope, exclusion, alt labels, basis, note
PROCESSES = {
    "coffee_roasting": ("Coffee roasting and grinding", "Roasting raw coffee in revolving cylinders and grinding it for sale, alone or mixed with chicory.",
                        "Roasting, cooling, grinding, mixing with chicory, and packing.",
                        "Not roasting chicory (proc:chicory_roasting). Not cocoa (proc:cocoa_chocolate_making). Not cleaning and hulling where coffee was grown.",
                        "coffee roaster; coffee and chicory mixing",
                        "census heading Coffee-roaster (1841 GB, 18 pp.); Cd. 6320 pp. 2, 24 names coffee roasting, grinding and packing, and coffee and chicory mixing, as left out of the census"),
    "chicory_roasting": ("Chicory roasting and grinding", "Roasting sliced and kiln-dried chicory root with a little lard, and grinding it to mix with coffee.",
                         "Roasting, cooling and grinding, and slicing and kiln-drying where the roaster did it.",
                         "Not coffee roasting or the mixing of the two (proc:coffee_roasting). Not growing the root. Not spice grinding (proc:spice_grinding).",
                         "chicory manufacture; chicory roaster", "census heading Chicory manufacture (1851 GB, 3 pp.)"),
    "tea_blending": ("Tea blending and packing", "Mixing teas of different growths to a wanted flavour and price, and packing them for sale.",
                     "Tasting, blending, and packing in packets and tins by wholesale dealers and grocers.",
                     "Not the making of tea where it was grown. Not selling tea unmixed.", "tea blender; tea packing",
                     "Cd. 6320 pp. 2, 24 names tea blending and packing as left out of the census; no population-census heading separates blending from dealing"),
}
HEADINGS = [("coffee_roasting", "1841_GB", "Coffee-roaster", "n/a", "india.history.resource.75432 IA p. 31", "same"),
            ("coffee_roasting", "1881_EW", "Grocer, Tea, Coffee, Chocolate—Maker, Dealer", "16.3", "cu31924063571123 IA p. 47", "part"),
            ("tea_blending", "1881_EW", "Grocer, Tea, Coffee, Chocolate—Maker, Dealer", "16.3", "cu31924063571123 IA p. 47", "part")]
I, O = ("input", "transforms", ""), ("output", "yields", "main")
BR = "Britain"
CARRY9 = "text carried over from Britannica 9th ed. (1876)"
URE_Q = ("When well roasted in the sheet iron cylinders set to revolve over a fire, it should have a uniform chocolate colour, a point readily hit by "
         "experienced roasters, who now manage the business very well for the principal coffee dealers both of London and Paris")
EB9_Q = "in Britain large roasts are the rule, in dealing with which much difficulty is experienced in producing uniform torréfaction"
CH_Q = "In this condition the material is sold to the chicory roaster, by whom it is roasted till it assumes a deep brown colour"
TH12_Q = "cultivated for the sake of its root, which, when dried, roasted, and ground, is largely used for mixing with coffee"
MIX_Q = "When roasted the chicory is ground to powder and mixed with the coffee."
CD_ARGS = ("s1907", 1912, CD, CD_QUOTE, "United Kingdom (national returns)", "1907", "B")
# process, material, role, slice, year, citation, quote, place, year_scope, grade, note
LINKS = [
    ("coffee_roasting", "coffee", I, "s1840", 1839, URE, URE_Q, "London", "", "B", ""),
    ("coffee_roasting", "coffee_roasted", O, "s1840", 1839, URE, URE_Q, "London", "", "B", ""),
    ("coffee_roasting", "chicory_roasted", I, "s1840", 1861, HUNT, MIX_Q, BR, "", "B", "The paragraph describes the practice \"in this country\"."),
    ("coffee_roasting", "coffee", I, "s1890", 1877, EB9_CO, EB9_Q, BR, "", "B", "Repeated in the 11th edition (1910-11)."),
    ("coffee_roasting", "coffee_roasted", O, "s1890", 1877, EB9_CO, EB9_Q, BR, "", "B", "Repeated in the 11th edition (1910-11)."),
    ("coffee_roasting", "chicory_roasted", I, "s1890", 1882, SPONS, "The only use to which chicory is applied in this country is for the adulteration of coffee",
     BR, "", "B", ""),
    ("coffee_roasting", "coffee", I, *CD_ARGS, ""),
    ("coffee_roasting", "coffee_roasted", O, *CD_ARGS, ""),
    ("coffee_roasting", "chicory_roasted", I, *CD_ARGS, ""),
    ("chicory_roasting", "chicory_root", I, "s1840", 1861, HUNT, "Chicory root is heated in iron cylinders, which are kept revolving as in the roasting of coffee.",
     BR, "", "B", "The paragraph goes on to the practice \"in this country\"."),
    ("chicory_roasting", "lard", I, "s1840", 1861, HUNT, "In this country about two pounds of lard are added to every cwt. of chicory during the roasting process",
     BR, "", "B", "Butter was used in France."),
    ("chicory_roasting", "chicory_roasted", O, "s1840", 1861, HUNT, MIX_Q, BR, "", "B", "The paragraph describes the practice \"in this country\"."),
    ("chicory_roasting", "chicory_root", I, "s1890", 1876, EB9_CH, CH_Q, BR, "", "B", "The root came from Belgium and its neighbours, and from Yorkshire."),
    ("chicory_roasting", "lard", I, "s1890", 1882, SPONS, "In England, about 2 lb. of lard are added to every hundredweight of chicory while roasting",
     "England", "text carried over from Ure-Hunt 1861 i (1861)", "B", "Reworded from the earlier book. Earlier printing: {lard_s1840}."),
    ("chicory_roasting", "chicory_roasted", O, "s1890", 1876, EB9_CH, CH_Q, BR, "", "B", ""),
    ("chicory_roasting", "chicory_root", I, "s1907", 1912, TH12, TH12_Q, "", "", "T", ""),
    ("chicory_roasting", "chicory_roasted", O, "s1907", 1912, TH12, TH12_Q, "", "", "T", ""),
    ("chicory_roasting", "chicory_root", I, "s1907", 1911, EB11, CH_Q, BR, CARRY9, "B",
     "The root came from Belgium and its neighbours, and from Yorkshire. Earlier printing: {chicory_root_s1890}."),
    ("tea_blending", "tea", I, "s1890", 1893, TH93, "Indian teas are good for blending on account of their high flavour, but that in every mixture a China tea should preponderate",
     "", "", "T", "The first evidence of blending read so far, not the start of the practice."),
    ("tea_blending", "tea", I, *CD_ARGS, ""),
    ("tea_blending", "tea", I, "s1907", 1913, TH13, "The larger wholesale dealers have analyses made of the waters used in the different towns and districts which they supply, "
     "and blend different teas so as to suit the requirements of different neighbourhoods", "", "", "T", "No country named."),
]


def main():
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in ("trades", "processes", "process_trades", "census_headings", "materials", "definitions",
                                                            "label_candidates", "material_commodity_crosswalk", "links", "link_reviews")}
    rows = {n: v[1] for n, v in tabs.items()}

    def add(table, key, **row):
        if not any(all(r[k] == row[k] for k in key) for r in rows[table]):
            rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    add("trades", ["trade_id"], trade_id=TRADE, trade_label="Coffee roasting, chicory roasting and tea blending", section="VII",
        sector_id="sec:food_drink_tobacco", establishment="outside_cop", census_status="outside_cop",
        source="Added 2026-12-26 at the user's direction. Cd. 6320 left these occupations out as \"incidental to the selling of the goods\" "
               "(p. 24; also p. 2). Census: 1841 GB Coffee-roaster (18 pp.); 1851 GB Chicory manufacture (3 pp.); 1881 E&W Grocer, Tea, Coffee, "
               "Chocolate—Maker, Dealer.")
    for k, (lab, d, sc, ex, alt, basis) in PROCESSES.items():
        pid = "proc:" + k
        add("processes", ["process_id"], process_id=pid, process_label=lab, home_trade_id=TRADE, production_function="processing",
            function_basis="proposed; to check", historical_development="undetermined", development_basis="not settled from the sources read; to check")
        add("process_trades", ["trade_id", "process_id"], trade_id=TRADE, process_id=pid, placement="in", printed_basis=basis,
            note="Added at the user's direction, 2026-12-26.")
        add("definitions", ["concept_id"], concept_id=pid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt, definition_basis=BASIS)
    for k, (lab, d, sc, ex, alt, heads) in MATERIALS.items():
        mid = "mat:" + k
        add("materials", ["material_id"], material_id=mid, material_label=lab, kind="substance", family=FAMILY,
            note="Added with the coffee, chicory and tea trade (2026-12-26).")
        add("definitions", ["concept_id"], concept_id=mid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt, definition_basis=BASIS)
        for c, rel, h in heads:
            add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id=mid, concept_id="htc:" + c, relation=rel, basis=f'heading "{h}"')
    # chicory leaves spice grinding
    for r in rows["census_headings"]:
        if r["heading"] == "Chicory manufacture" and r["process_id"] == "proc:spice_grinding":
            r.update(process_id="proc:chicory_roasting", match="same", note="Moved from proc:spice_grinding when chicory roasting got its own process (2026-12-26).")
    for k, cen, h, order, cite, match in HEADINGS:
        add("census_headings", ["process_id", "census", "heading"], process_id="proc:" + k, census=cen, heading=h, order=order, cite=cite,
            match=match, source="census vocabulary 2026-12-15")
    for r in rows["definitions"]:
        if r["concept_id"] == "proc:spice_grinding" and "cloves, and chicory;" in r["scope_note"]:
            r["scope_note"] = r["scope_note"].replace("cinnamon, cloves, and chicory;", "cinnamon and cloves;")
            r["exclusion_note"] += " Not chicory (proc:chicory_roasting)."
    rows["label_candidates"][:] = [r for r in rows["label_candidates"] if (r["concept_id"], r["label"]) != ("proc:spice_grinding", "chicory roasting")]

    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    tag = f"reading pass {ROUND}, claim "
    have = {l["placement_basis"] for l in rows["links"]}
    ids, added = {}, 0
    for i, (p, m, (direction, relation, yk), sl, year, cite, quote, place, scope, grade, note) in enumerate(LINKS):
        lid = f"R{FIRST_ID + i}"
        ids.setdefault(f"{m}_{sl}", lid)
        if tag + str(i + 1) in have:
            continue
        added += 1
        note = note.format(**ids) if "{" in note else note
        add("links", ["link_id"], link_id=lid, process_id="proc:" + p, trade_id=TRADE, direction=direction, relation=relation, yield_kind=yk,
            material_ids="mat:" + m, material_label=label["mat:" + m], slice=sl, source_year=str(year), source_citation=cite, quote=quote,
            evidence_kind="census_return" if cite == CD else "works_practice", quote_checked="ocr_exact_coffee_tea_20261226",
            place_scope=place, year_scope=scope, placement_basis=tag + str(i + 1), notes=note)
        add("link_reviews", ["link_id", "review_round"], link_id=lid, process_id="proc:" + p, review_round=ROUND, reviewer="Claude (claude-opus-5-6)",
            reviewed_on=ON, grade=grade, finding="British practice in the passage" if grade == "B"
            else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added")


if __name__ == "__main__":
    main()
