"""Missing materials (2026-12-19). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/missing_materials_v1.py [--after-grading]
       (then iri_register.py, build_v5.py, release_tests.py, export_rdf.py)

The nine missing_material notes of the definitions pass. Most needed a material the draft had proposed and that
OCR-checked reading-pass rows (reading/*_new_materials.tsv, held ids H/Q/S) had waited on; two needed a process
(cementation of bar iron, copperas making). Decisions, the Fable read and its revisions:
reviews/2026-12-13/industry_ontology/session_20261218/defs/missing_materials/MISSING_MATERIAL_DECISIONS.md ("Revised").
  - materials are kept by form (flints / ground flint; Cornish stone / ground Cornish stone; puddled bars / bar iron;
    mica of commerce / mica clay from china-clay washing);
  - a process is split only where its raw materials differ (cementation: bar iron; copperas: pyrites);
  - one link per (process, material, direction, slice); every new quote was matched in the OCR.

Links in holdout_v1 are not touched; their changes (HELD) run only with --after-grading.
"""
import argparse
import csv
import json
import re
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
DAY = "2026-12-19"
TAG = "Missing materials (2026-12-19):"
BASIS = "proposed (knowledge; missing materials 2026-12-19, Fable-checked)"
CHECKED = "ocr_exact_missing_materials_20261219"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def wr(p, rows, cols):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)


CHEM = "trade:chemicals_coal_tar_products_drugs_and_perfumery"
IS = "trade:iron_and_steel"
QUARRY = "trade:quarries_other_than_iron_slate_and_limestone"
CD = ("Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), scan p. {} "
      "[cd6320_1912_final_report_census_of_production_1907]")

PROCS = {  # id: (label, home trade, development, development basis, placed like (trade, process))
    "proc:steel_cementation": (
        "Steel converting (cementation of bar iron into blister steel)", IS, "established",
        "proposed (knowledge): the Sheffield converting furnace, described by Ure 1839 and Thorpe 1891 and 1912; to check",
        (IS, "proc:crucible_steel_making")),
    "proc:copperas_making": (
        "Copperas making (green vitriol from weathered pyrites)", CHEM, "established",
        "proposed (knowledge): copperas works on coal-measure pyrites in Ure 1839; South Lancashire works in Thorpe 1912; to check",
        (CHEM, "proc:mordant_liquor_making")),
}
PLACE_NOTE = {"proc:steel_cementation": "1907 prints crucible steel but not blister steel; the converting furnace is part of the iron and steel trade",
              "proc:copperas_making": "1907 prints no copperas line; copperas works returned with the chemical trade"}

MATS = {  # id: (label, family, note)
    "mat:asbestos": ("Asbestos (raw fibre)", "minerals_clays", "draft v2 id"),
    "mat:asbestos_goods": ("Asbestos goods (packing, cloth, millboard)", "minerals_clays", "draft v2 id"),
    "mat:tincal": ("Tincal (crude borax)", "minerals_clays", "draft v2 id; crude borax as imported, split from mat:borax by form"),
    "mat:boracic_acid": ("Boracic acid", "alkali_acid", "draft v2 id"),
    "mat:borate_of_lime": ("Borate of lime (boronatrocalcite, pandermite, colemanite)", "minerals_clays", "draft v2 id"),
    "mat:mica": ("Mica (sheet and ground mica of commerce)", "minerals_clays", "draft v2 id; imported mica"),
    "mat:mica_clay": ("Fine mica (mica clay) from china-clay washing", "minerals_clays", "by-product of china clay working (Spons 1882)"),
    "mat:ganister": ("Ganister", "minerals_clays", "draft v2 id"),
    "mat:flints": ("Flints (raw: chalk and beach flints)", "minerals_clays", "draft v2 id"),
    "mat:ground_flint": ("Ground flint (calcined, flint powder)", "minerals_clays", "draft v2 id; draft mat:calcined_flint folded in"),
    "mat:cornish_stone": ("Cornish stone (china stone)", "minerals_clays", "draft v2 id; the stone as quarried"),
    "mat:ground_cornish_stone": ("Ground Cornish stone (ground china stone)", "minerals_clays", "the ground form, as ground flint"),
    "mat:guts": ("Guts (raw intestines)", "slaughterhouse_residues", "replaces draft mat:sheep_guts: the species is not the form"),
    "mat:gut_strings": ("Gut strings (catgut)", "slaughterhouse_residues", "draft v2 id"),
    "mat:human_hair": ("Human hair", "animal_fibres_hair", "draft v2 id"),
    "mat:wigs_and_hair_work": ("Wigs and hair work", "animal_fibres_hair", "draft v2 id"),
    "mat:blister_steel": ("Blister steel (cemented bar)", "metals_ores", "draft v2 id"),
    "mat:bar_iron": ("Bar iron (wrought iron in merchant bars)", "metals_ores",
                     "replaces draft mat:bar_iron_for_conversion_into_steel and mat:swedish_bar_iron (grade, not form)"),
    "mat:puddled_bars": ("Puddled bars", "metals_ores", "printed apart from wrought iron bars in Cd. 6320"),
}
XW = [  # (material, concept, relation, basis)
    ("mat:asbestos", "htc:0921", "same_goods", 'heading "Asbestos Raw"'),
    ("mat:asbestos", "htc:0650", "narrower", 'heading "Asbestos 1st Class"'),
    ("mat:asbestos", "htc:0651", "narrower", 'heading "Asbestos 2nd Class"'),
    ("mat:asbestos", "htc:0605", "narrower", 'heading "Asbestos 3rd Class"'),
    ("mat:tincal", "htc:1425", "same_goods", 'heading "Borax Unrefined"'),
    ("mat:tincal", "htc:1115", "aggregate", 'heading "Borax", imported under the name of tincal as well as refined'),
    ("mat:boracic_acid", "htc:1487", "same_goods", 'heading "Boracic Acid"'),
    ("mat:borate_of_lime", "htc:1511", "same_goods", 'heading "Chemical Manufactures and Products Borate of Lime"'),
    ("mat:borate_of_lime", "htc:1742", "related", 'heading "Chemical Manufactures and Products Boracite", a magnesium borate'),
    ("mat:mica", "htc:1629", "same_goods", 'heading "Mica"'),
    ("mat:mica", "htc:1477", "narrower", 'heading "Mica, crude"'),
    ("mat:mica", "htc:1421", "narrower", 'heading "Mica, cut"'),
    ("mat:mica", "htc:1013", "narrower", 'heading "Mica Ground"'),
    ("mat:mica", "htc:0920", "joint_heading", 'heading "Mica Talc etc"'),
    ("mat:flints", "htc:led_flint_stones_for_potters", "narrower", 'ledger heading "Flint Stones for Potters"'),
    ("mat:gut_strings", "htc:led_catgut_catlings_and_harp_strings", "same_goods", 'ledger heading "Catgut, Catlings and Harp Strings"'),
    ("mat:human_hair", "htc:1892", "same_goods", 'heading "Hair Human"'),
    ("mat:wigs_and_hair_work", "htc:0722", "aggregate", 'heading "Hair Manufactures of Hair not being of Goats Hair or Wool"'),
    ("mat:bar_iron", "htc:0233", "same_goods", 'heading "Iron Bars"'),
    ("mat:bar_iron", "htc:1247", "joint_heading", 'heading "Iron Bar Angle Bolt and Rod"'),
    ("mat:bar_iron", "htc:1355", "joint_heading", 'heading "Iron Steel Bar of all Kinds"'),
    ("mat:puddled_bars", "htc:1454", "same_goods", 'heading "Iron Puddled"'),
    ("mat:puddled_bars", "htc:0933", "joint_heading", 'heading "Iron Pig and Puddled"'),
]
XW = [(m, c, r, f"{b} (missing materials {DAY})") for m, c, r, b in XW]

# waiting reading-pass rows -> links. held id: (new link id, material ids, overrides)
PASS = {"H": "harvest_20261216", "Q": "qwen_or_20261216", "S": "sonnet_cd6320_20261216"}
T3 = "Thorpe 1912 iv (scan p. 381) [b31355080_0004]"
TAKE = {
    "H0378": ("R2501", "mat:asbestos", {}), "H0379": ("R2502", "mat:asbestos", {}),
    "H0380": ("R2503", "mat:asbestos", {}), "H0381": ("R2504", "mat:asbestos", {}),
    "Q0055": ("R2505", "mat:asbestos_goods", {}), "Q1347": ("R2506", "mat:asbestos", {}),
    "Q0133": ("R2507", "mat:tincal", {}), "Q0134": ("R2508", "mat:borate_of_lime", {}),
    "Q0135": ("R2509", "mat:boracic_acid", {}),
    "Q1346": ("R2510", "mat:mica", {}),
    "H0187": ("R2511", "mat:ganister", {}), "H0375": ("R2512", "mat:ganister", {}),
    "S0051": ("R2513", "mat:ganister", {"note": 'Joint heading "Sandstone, including Ganister": the figures are not ganister alone.'}),
    "S0052": ("R2514", "mat:clay", {"note": 'Joint heading "Clay and Shale, other than Fireclay and Oil Shale".'}),
    "S0050": ("R2515", "mat:fireclay", {}),
    "S0041": ("R2516", "mat:flints", {"note": 'Joint heading "Chert and Flint".'}),
    "H0393": ("R2517", "mat:flints", {}), "H0395": ("R2518", "mat:flints", {}),
    "H0396": ("R2519", "mat:cornish_stone", {"label": "Cornish stone (ground in the pan)",
                                             "note": "Read as Cornish stone: the pan grinds flint, Cornish stone and felspar."}),
    "H0397": ("R2520", "mat:flints; mat:cornish_stone", {"label": "Flint and stone (ground in the pan)",
                                                         "note": "Flint and china stone are both ground in the pan."}),
    "H0394": ("R2521", "mat:ground_flint", {}),
    "Q1690": ("R2522", "mat:ground_flint; mat:ground_cornish_stone", {
        "label": "Flint and stone reduced to an impalpable powder",
        "quote": "The flint and stone require to be reduced to an impalpable powder, in order that their particles may be uniformly diffused among the particles of clay in the slip."}),
    "Q0799": ("R2523", "mat:ground_flint; mat:ground_cornish_stone", {
        "label": "Flint and stone reduced to impalpable powders",
        "quote": "The flint and stone must be reduced to impalpable powders, in order that their particles may be uniformly diffused among the particles of clay in the slip."}),
    "H0387": ("R2524", "mat:ground_flint", {"note": "Ure's article is on Staffordshire pottery, where 'stoneware' here means white earthenware."}),
    "H0389": ("R2525", "mat:ground_flint", {}),
    "H0390": ("R2526", "mat:ground_flint; mat:ground_cornish_stone", {
        "label": "Flint and china stone in the cream-colour body",
        "quote": "The proportions used for the average cream-colour body are: ball clay, 50 p.c.; china clay, 10 p.c.; flint, 37 p.c.; china stone, 3 p.c."}),
    "Q0257": ("R2527", "mat:ground_flint", {}), "Q0259": ("R2528", "mat:ground_flint", {}),
    "Q0319": ("R2529", "mat:ground_flint", {}), "Q0324": ("R2530", "mat:ground_flint", {}),
    "Q0985": ("R2531", "mat:ground_flint", {}),
    "Q0040": ("R2532", "mat:ground_flint", {}), "Q1555": ("R2533", "mat:ground_flint", {}),
    "H0388": ("R2534", "mat:ground_cornish_stone", {}),
    "Q0377": ("R2535", "mat:ground_cornish_stone", {}),
    "Q0983": ("R2536", "mat:ground_cornish_stone", {"label": "stone (china stone)"}),
    "H0391": ("R2537", "mat:ground_cornish_stone", {}),
    "Q0265": ("R2538", "mat:ground_cornish_stone", {}),
    "Q0253": ("R2539", "mat:cornish_stone", {}),
    "Q1575": ("R2540", "mat:cornish_stone", {
        "quote": "It is now obtained principally from the neighbourhood of St. Stephens, near St. Austell."}),
    "H0398": ("R2541", "mat:cornish_stone", {
        "process": "proc:china_clay_working", "trade": QUARRY, "direction": "output", "relation": "yields", "yield_kind": "main",
        "note": "Moved from potters' grinding: the stone raised in Cornwall is the quarry's output."}),
    "H0511": ("R2542", "mat:guts", {}), "H0512": ("R2543", "mat:guts", {}),
    "Q0513": ("R2544", "mat:gut_strings", {}),
    "Q1067": ("R2545", "mat:human_hair", {}), "Q1068": ("R2546", "mat:wigs_and_hair_work", {}),
    "H0560": ("R2547", "mat:wigs_and_hair_work", {}),
    "H0180": ("R2548", "mat:blister_steel", {}), "Q0331": ("R2549", "mat:blister_steel", {}),
    "Q0337": ("R2550", "mat:blister_steel", {}),
    "Q1760": ("R2551", "mat:blister_steel", {}), "Q1233": ("R2552", "mat:blister_steel", {}),
    "H0179": ("R2553", "mat:bar_iron", {"process": "proc:steel_cementation",
                                        "note": "Moved from crucible steel: bar iron is converted in the cementation furnace."}),
    "H0184": ("R2554", "mat:bar_iron", {"process": "proc:steel_cementation",
                                        "note": "Moved from crucible steel: bar iron is converted in the cementation furnace."}),
}
EARLIER = {  # carried-over text: the earlier printing, linked in this batch
    "Q0799": "R2522", "Q0259": "R2527", "Q0324": "R2529", "Q0040": "R2533", "Q0337": "R2549", "Q1233": "R2551"}
assert len({v[0] for v in TAKE.values()}) == len(TAKE)

# new links from passages found in this pass (all matched in the OCR relay, 2026-12-19)
# id: (process, trade, direction, relation, yield_kind, materials, label, slice, year, citation, quote, evidence, place)
U39 = "Ure 1839 (scan p. 1232) [b2930345x]"
NEWQ = {
    "R2555": ("proc:copperas_making", CHEM, "input", "transforms", "", "mat:pyrites", "Coal-measure pyrites, stratified and weathered",
              "s1840", "1839", U39, "The copperas of commerce is made in a much cheaper way, by stratifying the pyrites found in the coal",
              "works_practice", ""),
    "R2556": ("proc:copperas_making", CHEM, "output", "yields", "main", "mat:copperas", "Copperas of commerce",
              "s1840", "1839", U39, "The copperas of commerce is made in a much cheaper way, by stratifying the pyrites found in the coal",
              "works_practice", ""),
    "R2557": ("proc:copperas_making", CHEM, "input", "transforms", "", "mat:scrap_iron", "Plates of old iron (to saturate the acid)",
              "s1840", "1839", "Ure 1839 (scan p. 1233) [b2930345x]",
              "lixiviating with water the supersulphate of iron thus formed, saturating the excess of acid with plates of old iron, then evaporating and crystallizing",
              "works_practice", ""),
    "R2558": ("proc:copperas_making", CHEM, "input", "transforms", "", "mat:pyrites", "Iron pyrites of the Coal-measures (brass-lumps, coal-brasses)",
              "s1890", "1882", "Spons ii (scan p. 214) [b21780572_0002]",
              'Practically it is obtained by exposing the soft whitish iron pyrites of the Coal-measures, often known as "brass-lumps" or "coal-brasses," to the action of air and moisture.',
              "british_trade_statement", ""),
    "R2559": ("proc:copperas_making", CHEM, "output", "yields", "main", "mat:copperas", "Copperas (green vitriol)",
              "s1890", "1882", "Spons ii (scan p. 214) [b21780572_0002]",
              "Copperas (green vitriol), scientifically known as ferrous sulphate, may be made by dissolving scrap iron in dilute sulphuric acid. Practically it is obtained by exposing the soft whitish iron pyrites of the Coal-measures",
              "british_trade_statement", ""),
    "R2560": ("proc:copperas_making", CHEM, "input", "transforms", "", "mat:scrap_iron", "Old iron (to neutralise the acid)",
              "s1890", "1878", "Ure-Hunt 1878 iv (scan p. 961) [b21780560_0004]",
              "old iron is mixed with the liquor, to neutralise the excess of acid generated from the pyrites",
              "works_practice", ""),
    "R2561": ("proc:copperas_making", CHEM, "input", "transforms", "", "mat:pyrites", "Pyrites, oxidised by air and rain",
              "s1907", "1912", "Thorpe 1912 iii (scan p. 189) [b31355080_0003]",
              "is manufactured in large quantities in South Lancashire by the oxidation of pyrites by air and rain",
              "british_trade_statement", "South Lancashire"),
    "R2562": ("proc:copperas_making", CHEM, "output", "yields", "main", "mat:copperas", "Ferrous sulphate, green vitriol, or copperas",
              "s1907", "1912", "Thorpe 1912 iii (scan p. 189) [b31355080_0003]",
              "is manufactured in large quantities in South Lancashire by the oxidation of pyrites by air and rain",
              "british_trade_statement", "South Lancashire"),
    "R2563": ("proc:steel_cementation", IS, "output", "yields", "main", "mat:blister_steel", "Blistered steel",
              "s1840", "1839", "Ure 1839 (scan p. 1191) [b2930345x]",
              "hands out the steel bars, which being covered with blisters, from the formation and bursting of vesicles on the surface filled with gaseous carbon, is called *blistered steel*.",
              "works_practice", ""),
    "R2564": ("proc:steel_cementation", IS, "input", "transforms", "", "mat:bar_iron", "Bar iron of the best quality",
              "s1890", "1891", "Thorpe 1891 ii (scan p. 374) [b21713595_0002]",
              "For this purpose, bar iron of the best quality is cut up in suitable lengths and placed in charcoal in the cementation furnace.",
              "works_practice", ""),
    "R2565": ("proc:steel_cementation", IS, "input", "uses_as_auxiliary", "", "mat:wood_charcoal", "Charcoal (cementation)",
              "s1890", "1891", "Thorpe 1891 ii (scan p. 374) [b21713595_0002]",
              "For this purpose, bar iron of the best quality is cut up in suitable lengths and placed in charcoal in the cementation furnace.",
              "works_practice", ""),
    "R2566": ("proc:steel_cementation", IS, "output", "yields", "main", "mat:blister_steel", "Blister steel",
              "s1890", "1891", "Thorpe 1891 ii (scan p. 374) [b21713595_0002]",
              "The product is known as 'blister' steel, the name being derived from the characteristic hollow protuberances occurring on the surface.",
              "works_practice", ""),
    "R2567": ("proc:steel_cementation", IS, "output", "yields", "main", "mat:blister_steel", "Blister steel",
              "s1907", "1912", "Thorpe 1912 iii (scan p. 181) [b31355080_0003]",
              "The product is known as 'blister' steel, the name being derived from the characteristic appearance of the surface.",
              "works_practice", ""),
    "R2568": ("proc:iron_puddling", IS, "output", "yields", "main", "mat:puddled_bars", "Puddled Bars",
              "s1907", "1912", CD.format(128), "Puddled Bars ... .. | 68,000 | 6,000 | — | 74,000",
              "census_return", "United Kingdom"),
    "R2569": ("proc:iron_puddling", IS, "output", "yields", "main", "mat:bar_iron", "Wrought Iron in Bars, Rods, Angles, Shapes, or Sections",
              "s1907", "1912", CD.format(128), "Wrought Iron in Bars, Rods, Angles, Shapes, or Sections. | 666,000 | 161,000 | — | 827,000",
              "census_return", "United Kingdom"),
    "R2570": ("proc:china_clay_working", QUARRY, "output", "yields", "by_product", "mat:mica_clay", "Fine mica (mica clay)",
              "s1890", "1882", "Spons i (scan p. 651) [b21780572_0001]",
              "Sometimes, however, it is collected, dried in the manner of clay proper, and sold to the makers of soft paper, paste-board, inferior pottery, &c., at a low price",
              "works_practice", "Cornwall"),
    "R2571": ("proc:china_clay_working", QUARRY, "output", "yields", "by_product", "mat:mica_clay", "Mica",
              "s1907", "1912", CD.format(519), "Mica ... .. | 25,000 | 13,000",
              "census_return", "United Kingdom"),
    "R2572": ("proc:clay_shale_digging", QUARRY, "output", "yields", "main", "mat:fireclay", "Fireclay (quarry returns)",
              "s1907", "1912", CD.format(519), "Fireclay ... .. | 44,000 | 12,000",
              "census_return", "United Kingdom"),
}
NEW_NOTE = {
    "R2556": "The sentence runs over the page: 'measures ... upon a sloping puddled platform of stone' (scan 1233).",
    "R2568": "Output sold as puddled bars; the make of puddled and scrap-iron bars was estimated at about 1,100,000 tons (scan 55), most rolled on into bar iron by the same firms.",
    "R2571": "The 1907 quarry mica (all England) is read as the china-clay works' fine mica on the evidence of Spons 1882 (R2570); imported mica of commerce is mat:mica.",
    "R2572": "Fireclay on quarry schedules; fireclay mines returned under the coal mines trade (R2515).",
}
assert not set(NEWQ) & {v[0] for v in TAKE.values()}

MOVE = {"R0460": "proc:steel_cementation", "R0468": "proc:steel_cementation"}  # charcoal of the converting furnace
ADD = {"R0657": "mat:ground_cornish_stone"}  # its label already names Cornish stone
PLACE = {"R1979": "India (wootz)"}
HELD = {"R2317": "mat:cornish_stone"}  # "China Clay and China Stone": joint heading

D = lambda d, s, e, a=None: {k: v for k, v in (("definition", d), ("scope_note", s), ("exclusion_note", e), ("alt_labels", a)) if v is not None}
DEFS = {
    "proc:steel_cementation": D(
        "Converting bars of wrought iron into blister steel by heating them packed in charcoal for a week or more in the closed chests of a cementation furnace.",
        "Includes packing bars in charcoal cement, firing the converting furnace, drawing the blister steel, and tilting or faggoting it into shear steel; Sheffield was the centre. Swedish, Russian and Madras bar was imported for converting in 1839; by 1878 English iron supplied about 20,000 tons a year.",
        "Not melting blister steel in crucibles (proc:crucible_steel_making). Not Bessemer or open-hearth steel (proc:steel_making). Not puddling (proc:iron_puddling), which makes bar iron. Not case-hardening finished articles.",
        "converting; steel converter; converting furnace; cementation furnace; shear steel"),
    "proc:copperas_making": D(
        "Making copperas (green vitriol) by weathering coal-measure pyrites in beds, leaching the liquor, neutralising it with old iron, and crystallising.",
        "Includes stratifying pyrites (coal brasses) on puddled stone beds, leaching, adding scrap iron, boiling down in lead pans and crystallising. South Lancashire works still made it in large quantities in 1912.",
        "Not alum making (proc:alum_making), whose liquors also deposit copperas as a co-product. Not mordant making (proc:mordant_liquor_making), which buys copperas. Not sulphuric acid making (proc:sulphuric_acid_making), which burns pyrites. Not blue vitriol (proc:copper_sulphate_making).",
        "copperas works; green vitriol making"),
    "mat:asbestos": D(
        "The fibrous mineral, raw or as cleaned fibre, imported chiefly from Italy and Canada for spinning, packings, boiler coverings and fireproof goods.",
        "Includes crude and fibred asbestos of the customs' first, second and third classes, and asbestos as a solid lubricant.",
        "Not asbestos yarn, cloth, millboard or packing (mat:asbestos_goods). Not slag wool (proc:slag_wool_making). Not French chalk or talc.",
        "amianthus"),
    "mat:asbestos_goods": D(
        "Manufactured asbestos: yarn, cloth, rope, millboard, jointing and engine packings.",
        "Includes asbestos millboard jointing and packings sold to engineers and machine shops.",
        "Not raw fibre (mat:asbestos). Not boiler covering compositions plastered on (proc:boiler_covering). Not packings of hemp or rubber.",
        "asbestos manufactures; asbestos millboard; asbestos packing"),
    "mat:tincal": D(
        "Crude borax imported from Tibet and India in greasy crystals, refined in Britain by dissolving and recrystallising.",
        "Includes tincal and crude or unrefined borax.",
        "Not refined borax (mat:borax). Not boracic acid (mat:boracic_acid) or borate of lime (mat:borate_of_lime), the other raw borates.",
        "crude borax; unrefined borax"),
    "mat:boracic_acid": D(
        "Boric acid, chiefly crude acid from the Tuscan lagoons converted into borax with soda, and refined acid for glazes, enamels and preserving.",
        "Includes native and crude Tuscan boracic acid and refined boric acid.",
        "Not borax (mat:borax) or tincal (mat:tincal). Not borate of lime (mat:borate_of_lime).",
        "boric acid; Tuscan boracic acid"),
    "mat:borate_of_lime": D(
        "Native calcium borates imported from South America, Asia Minor and California, boiled with soda to make borax and boracic acid.",
        "Includes boronatrocalcite, ulexite and tiza from Chile and Peru, pandermite from Asia Minor and colemanite from California.",
        "Not tincal (mat:tincal) or boracic acid (mat:boracic_acid). Not refined borax (mat:borax).",
        "boronatrocalcite; ulexite; tiza; pandermite; colemanite"),
    "mat:mica": D(
        "Mica of commerce: sheets, splittings and ground mica, imported chiefly from India, the United States and Canada, for stove windows, lamp chimneys, insulation and lubricants.",
        "Includes crude, cut, trimmed and ground mica.",
        "Not fine mica or mica clay from china-clay washing (mat:mica_clay). Not micanite or other mica goods. Not talc or French chalk.",
        "muscovite; sheet mica; ground mica"),
    "mat:mica_clay": D(
        "Fine mica and inferior clay settled in the 'micas' of china-clay works, dried and sold cheaply to makers of soft paper, pasteboard and inferior pottery.",
        "Includes fine mica and mica clay; the 1907 Census quarry mica (25,000 tons, all England) is read as this by-product.",
        "Not mica of commerce (mat:mica). Not washed china clay (mat:china_clay). Not the sand and coarse mica thrown away.",
        "fine mica; mica clay"),
    "mat:ganister": D(
        "A hard, close-grained siliceous rock of the coal measures, ground for furnace and converter linings and silica bricks.",
        "Includes ganister raised in the Sheffield and other coal-measure districts, crushed and mixed with fireclay.",
        "Not fireclay (mat:fireclay). Not sand (mat:sand) or building sandstone. Not the silica bricks made from it.",
        "gannister; silica rock"),
    "mat:flints": D(
        "Raw flints, nodules from the chalk and boulder flints from beaches, bought by potters' millers for calcining and grinding.",
        "Includes chalk flints of southern and eastern England and beach flints from Newhaven, Dieppe and Tréport. The Census heading 'Chert and Flint' is a joint heading.",
        "Not calcined and ground flint (mat:ground_flint). Not flint glass (mat:flint_glass). Not gun flints. Not the chert runners and pavers of the grinding pan.",
        "flint stones; boulder flints; flints for potters"),
    "mat:ground_flint": D(
        "Flint calcined and ground wet to a fine powder, sold to potters for bodies and glazes and used in crucible and artificial stone mixtures.",
        "Includes calcined flint, flint powder and flint liquor or slip.",
        "Not raw flints (mat:flints). Not sand (mat:sand). Not flint glass (mat:flint_glass).",
        "flint powder; calcined flint; flint slip; ground flints"),
    "mat:cornish_stone": D(
        "China stone, a partly decomposed granite quarried near St Austell in Cornwall and sent in blocks to the potteries.",
        "Includes china stone, Cornish stone and moor stone as raised and sold.",
        "Not china clay (mat:china_clay), washed from more decomposed rock. Not the ground stone (mat:ground_cornish_stone). Not building granite.",
        "china stone; petuntse; moor stone; growan"),
    "mat:ground_cornish_stone": D(
        "Cornish stone ground wet to a fine powder for porcelain and earthenware bodies and glazes.",
        "Includes ground china stone and stone slip, printed as 'stone' in body and glaze recipes.",
        "Not the stone as quarried (mat:cornish_stone). Not ground flint (mat:ground_flint) or felspar.",
        "ground china stone"),
    "mat:guts": D(
        "Raw intestines, chiefly of sheep, cleaned and scraped for catgut and cords, and of cattle, sheep and pigs for sausage casings.",
        "Includes sheep guts for musical strings and hatters' cords.",
        "Not finished gut strings (mat:gut_strings). Not goldbeaters' skin. Not tripe as food.",
        "sheep guts; animal intestines"),
    "mat:gut_strings": D(
        "Strings and cords twisted from cleaned guts: catgut for violins, harps and guitars, and cords for clocks, whips, bows and light machine belting.",
        "Includes catgut, catlings, harp and fiddle strings, hatters' bowstrings and gut cord.",
        "Not raw guts (mat:guts). Not silkworm gut. Not wire strings.",
        "catgut; catlings; fiddle strings; harp strings"),
    "mat:human_hair": D(
        "Human hair, cut or combed and imported chiefly from the Continent, dressed for wigs, chignons, switches and other hair work.",
        "Includes long cut hair and combings as sold to hair merchants and wigmakers.",
        "Not horse hair (mat:horse_hair) or other animal hair. Not wigs and hair goods (mat:wigs_and_hair_work).",
        ""),
    "mat:wigs_and_hair_work": D(
        "Wigs, chignons, switches, hair pads and frames and other goods made of human hair.",
        "Includes the 1907 headings 'Wigs and other Manufactures of Hair' and 'Hair Pads and Frames'.",
        "Not human hair as raw material (mat:human_hair). Not horsehair seating or hair cloth. Not brushes.",
        "wigs; hair goods; chignons; hair pads"),
    "mat:blister_steel": D(
        "Bar iron converted to steel by cementation in charcoal, named from the blisters on its surface; melted for cast steel or tilted into shear steel.",
        "Includes blister and blistered steel, converted bars and steel of cementation.",
        "Not cast or crucible steel (mat:steel_ingots). Not bar iron (mat:bar_iron). Not Bessemer or open-hearth steel.",
        "blistered steel; converted bars; steel of cementation"),
    "mat:bar_iron": D(
        "Wrought iron rolled into merchant bars, rods, angles and sections; the best Swedish, Russian and charcoal bar was converted into steel.",
        "Includes merchant bar, best and common bar, and imported Swedish (Dannemora) and Russian bar for converting.",
        "Not puddled bars (mat:puddled_bars), the rough first rolling. Not pig iron (mat:pig_iron). Not steel bars (mat:steel_ingots_bars). Not scrap (mat:scrap_iron).",
        "wrought iron bars; merchant bar; Swedish iron; steel iron"),
    "mat:puddled_bars": D(
        "Rough bars rolled from the shingled puddled bloom, the first form of wrought iron, cut and piled for re-rolling into merchant bar.",
        "Includes puddled bar and muck bar. The 1907 Census estimated the make of puddled and scrap-iron bars at about 1,100,000 tons, but sold only 74,000.",
        "Not merchant bar and sections (mat:bar_iron). Not pig iron (mat:pig_iron). Not steel blooms (mat:steel_ingots_bars).",
        "muck bar; puddled bar; puddled iron"),
    "proc:stoneware_sanitary_making": D(
        "Making stoneware, red ware and sanitary ware, mostly from coarse clays, by shaping, firing and glazing with salt or lead glaze.",
        "Includes salt-glazed stoneware, drain pipes, red pottery, brown and yellow ware, sinks, lavatory basins and sanitary fittings, partly in fireclay; also fine white stoneware of ball clay, china clay, flint and stone.",
        None),
}
SUBS = [  # (concept, column, old, new)
    ("proc:crucible_steel_making", "exclusion_note",
     "Not the earlier blistering or cementation of bar iron, which is in the Iron and Steel trade but has no separate id here.",
     "Not the cementation of bar iron into blister steel (proc:steel_cementation)."),
    ("proc:alum_making", "exclusion_note", "Not copperas or mordant liquor making (proc:mordant_liquor_making).",
     "Not copperas from weathered pyrites (proc:copperas_making); copperas crystallised from alum liquors is a co-product here. Not mordant making (proc:mordant_liquor_making)."),
    ("proc:mordant_liquor_making", "exclusion_note", "Not dry colour making (proc:dry_colour_making).",
     "Not dry colour making (proc:dry_colour_making). Not copperas making (proc:copperas_making)."),
    ("proc:gut_string_making", "exclusion_note", " No material id for raw gut exists; the form is animal intestines.", ""),
    ("proc:china_clay_working", "scope_note", "mica recovered as a by-product.",
     "fine mica settled in the 'micas' and sold as mica clay."),
    ("mat:borax", "scope_note", "Includes crude tincal and refined borax, borate of soda and borax used in solder and glaze.",
     "Includes refined borax, borax glass and borate of soda, used in solder, glazes and enamels."),
    ("mat:borax", "exclusion_note", "Not boracic acid.",
     "Not crude tincal (mat:tincal), boracic acid (mat:boracic_acid) or borate of lime (mat:borate_of_lime)."),
    ("mat:borax", "alt_labels", "; tincal", ""),
    ("mat:flint_glass", "exclusion_note", "Not sand (mat:sand), flint and calcined flint of potters.",
     "Not sand (mat:sand) or the potters' raw and ground flint (mat:flints, mat:ground_flint)."),
]
DROP_ALT = {  # product names stay on the material (one label, one concept)
    "proc:asbestos_goods": ["asbestos manufactures", "asbestos millboard"],
    "proc:china_clay_working": ["china stone", "Cornish stone"],
    "proc:colliery_minerals": ["ganister"],
    "proc:wig_making": ["hair goods", "wigs"],
    "proc:iron_puddling": ["puddled bars"],
}
APPEND = [("mat:steel_ingots", "exclusion_note", "Not blister steel (mat:blister_steel).")]


def items(s):
    return [x.strip() for x in s.split(";") if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--after-grading", action="store_true", help="also apply the held-out links' changes")
    a = ap.parse_args()
    held = {x if isinstance(x, str) else x.get("link_id")
            for x in json.load(open(ONT / "benchmark" / "holdout_v1.json"))["held_out_links"]}
    touched = set(MOVE) | set(ADD) | set(PLACE)
    assert not (touched & held), f"held-out links outside HELD: {sorted(touched & held)}"
    assert set(HELD) <= held, f"HELD lists links not held out: {sorted(set(HELD) - held)}"

    procs = rd(CUR / "curated_v5_processes.tsv"); pcols = list(procs[0].keys())
    have = {p["process_id"] for p in procs}
    for pid, (label, home, dev, devb, _) in PROCS.items():
        if pid not in have:
            procs.append({c: "" for c in pcols} | {
                "process_id": pid, "process_label": label, "home_trade_id": home, "production_function": "processing",
                "function_basis": "proposed; to check", "historical_development": dev, "development_basis": devb,
                "note": f"{TAG} minted for a missing material note (its raw material differs)."})
    wr(CUR / "curated_v5_processes.tsv", procs, pcols)

    pt = rd(CUR / "curated_v5_process_trades.tsv"); tcols = list(pt[0].keys())
    placed = {(r["trade_id"], r["process_id"]) for r in pt}
    for pid, (_, home, _, _, like) in PROCS.items():
        if (home, pid) not in placed:
            src = next(r for r in pt if (r["trade_id"], r["process_id"]) == like)
            pt.append(src | {"process_id": pid, "printed_products": "", "printed_page": "", "printed_basis": "",
                             "note": f"{TAG} {PLACE_NOTE[pid]}."})
    wr(CUR / "curated_v5_process_trades.tsv", pt, tcols)

    mats = rd(CUR / "curated_v5_materials.tsv"); mcols = list(mats[0].keys())
    have = {m["material_id"] for m in mats}
    for mid, (label, fam, note) in MATS.items():
        if mid not in have:
            mats.append({c: "" for c in mcols} | {"material_id": mid, "material_label": label, "kind": "substance",
                                                  "family": fam, "note": f"{TAG} {note}."})
    wr(CUR / "curated_v5_materials.tsv", mats, mcols)
    M = {m["material_id"] for m in mats}

    xw = rd(CUR / "curated_v5_material_commodity_crosswalk.tsv"); xcols = list(xw[0].keys())
    have = {(x["material_id"], x["concept_id"]) for x in xw}
    xw += [dict(zip(xcols, r)) for r in XW if r[:2] not in have]
    wr(CUR / "curated_v5_material_commodity_crosswalk.tsv", xw, xcols)

    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys())
    by = {l["link_id"]: l for l in links}
    wd_ids = {w["link_id"] for w in rd(CUR / "curated_v5_withdrawn_links.tsv")}
    note = lambda l, s: l["notes"] if s in l["notes"] else f"{l['notes']} {s}".strip()

    rows = {}
    for f in sorted((ONT / "reading").glob("*_new_materials.tsv")):
        for r in rd(f):
            rows[r["held_id"]] = r
    for hid, (lid, mids, o) in TAKE.items():
        if lid in by:
            continue
        assert lid not in wd_ids, lid
        r = rows[hid]
        assert r["keep"] == "yes" and r["found"] == "yes", hid
        assert all(m in M for m in items(mids)), (hid, mids)
        tag = PASS[hid[0]]
        notes = [r["notes"]] if r["notes"] else []
        notes.append(f"{TAG} held as {hid} until its material was minted.")
        if o.get("note"):
            notes.append(o["note"])
        if hid in EARLIER:
            e = EARLIER[hid]
            src = next(rows[h] for h, v in TAKE.items() if v[0] == e)
            notes.append(f"Earlier printing: {src['source_citation']}, linked as {e}.")
        if o.get("quote"):
            notes.append(f"Quote replaced by a sentence on the same page that states the claim (reader's quote: \"{r['quote'][:120]}\").")
        links.append({c: "" for c in cols} | {
            "link_id": lid, "process_id": o.get("process", r["process_id"]), "trade_id": o.get("trade", r["trade_id"]),
            "direction": o.get("direction", r["direction"]), "relation": o.get("relation", r["relation"]),
            "yield_kind": o.get("yield_kind", r["yield_kind"]),
            "role_basis": "draft" if "role not stated in the passage" in r["notes"] else "",
            "material_ids": mids, "material_label": o.get("label", r["material_label"]), "slice": r["slice"],
            "source_year": r["source_year"], "source_citation": r["source_citation"], "quote": o.get("quote", r["quote"]),
            "evidence_kind": r["evidence_kind"], "quote_checked": CHECKED if o.get("quote") else f"ocr_exact_{tag}",
            "place_scope": r["place_scope"], "year_scope": r.get("year_scope", ""),
            "placement_basis": f"reading pass {tag} (held {hid}); merged by the missing-materials migration {DAY}, Fable-checked",
            "notes": " ".join(notes)})
        by[lid] = links[-1]
    for lid, (pid, trade, d, rel, yk, mids, label, sl, yr, cit, q, ev, place) in NEWQ.items():
        if lid in by:
            continue
        assert lid not in wd_ids, lid
        assert all(m in M for m in items(mids)), (lid, mids)
        links.append({c: "" for c in cols} | {
            "link_id": lid, "process_id": pid, "trade_id": trade, "direction": d, "relation": rel, "yield_kind": yk,
            "material_ids": mids, "material_label": label, "slice": sl, "source_year": yr, "source_citation": cit,
            "quote": q, "evidence_kind": ev, "quote_checked": CHECKED, "place_scope": place,
            "year_scope": "current; 1907" if yr == "1912" and "Cd. 6320" in cit else "current",
            "placement_basis": f"missing materials {DAY}: passage found and matched in the OCR, Fable-checked",
            "notes": f"{TAG} new passage. {NEW_NOTE.get(lid, '')}".strip()})
        by[lid] = links[-1]

    for lid, pid in MOVE.items():
        l = by[lid]
        if l["process_id"] != pid:
            l["notes"] = note(l, f"{TAG} moved from {l['process_id']} to {pid}: the charcoal of the converting furnace.")
            l["process_id"] = pid
    for lid, mid in ADD.items():
        l = by[lid]
        if mid not in items(l["material_ids"]):
            l["material_ids"] = "; ".join(items(l["material_ids"]) + [mid])
            l["notes"] = note(l, f"{TAG} added {mid}: the quote and label name ground Cornish stone.")
    for lid, place in PLACE.items():
        l = by[lid]
        if l["place_scope"] != place:
            l["place_scope"] = place
            l["notes"] = note(l, f"{TAG} place scope set: the passage describes Indian wootz making.")
    if a.after_grading:
        for lid, mid in HELD.items():
            l = by[lid]
            if mid not in items(l["material_ids"]):
                l["material_ids"] = "; ".join(items(l["material_ids"]) + [mid])
                l["notes"] = note(l, f"{TAG} added {mid} (joint heading China Clay and China Stone), held-out change applied after grading.")
    wr(CUR / "curated_v5_links.tsv", links, cols)

    defs = rd(CUR / "curated_v5_definitions.tsv"); dcols = list(defs[0].keys())
    dby = {d["concept_id"]: d for d in defs}
    for cid, d in DEFS.items():
        if cid not in dby:
            dby[cid] = {c: "" for c in dcols} | {"concept_id": cid, "definition_basis": BASIS}
            defs.append(dby[cid])
        dby[cid].update(d)
        if "missing materials 2026-12-19" not in dby[cid]["definition_basis"]:
            dby[cid]["definition_basis"] += "; revised (missing materials 2026-12-19, Fable-checked)"
    for cid, col, old, new in SUBS:
        if old in dby[cid][col]:
            dby[cid][col] = dby[cid][col].replace(old, new).strip("; ")
            if "missing materials 2026-12-19" not in dby[cid]["definition_basis"]:
                dby[cid]["definition_basis"] += "; revised (missing materials 2026-12-19, Fable-checked)"
    for cid, drop in DROP_ALT.items():
        alts = items(dby[cid]["alt_labels"])
        if any(x in alts for x in drop):
            dby[cid]["alt_labels"] = "; ".join(x for x in alts if x not in drop)
    for cid, col, add in APPEND:
        if add not in dby[cid][col]:
            dby[cid][col] = f"{dby[cid][col]} {add}".strip()
    wr(CUR / "curated_v5_definitions.tsv", defs, dcols)

    print(f"processes {len(procs)}; placements {len(pt)}; materials {len(mats)}; links {len(links)}; "
          f"definitions {len(defs)}; held-out changes {'applied' if a.after_grading else 'queued'}: {len(HELD)}")


if __name__ == "__main__":
    main()
