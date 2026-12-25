"""Overlaps and boundaries (2026-12-18). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/overlaps_v1.py [--after-grading]
       (then iri_register.py, build_v5.py, release_tests.py, export_rdf.py)

The overlap notes of the definitions pass, and the boundary notes where two ids claim one product, were sorted by
three rules and read independently by Fable against the link quotes and the 1907 printed products. Decisions and
reasons: reviews/2026-12-13/industry_ontology/session_20261218/defs/overlaps/OVERLAP_DECISIONS.md ("Revised").
  1. the same work printed under two 1907 trades is one process placed in both trades;
  2. a product claimed by two processes gets one home, chosen by the 1907 printed products, then the period trade;
  3. processes are merged only where neither the census nor the period sources separate them (none here);
  4. materials are kept by form (plaster of Paris, coir yarn).

Links in holdout_v1 are not touched; their changes (HELD) run only with --after-grading.
"""
import argparse
import csv
import json
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
DAY = "2026-12-18"
TAG = "Overlaps (2026-12-18):"
BASIS = "proposed (knowledge; overlaps 2026-12-18, Fable-checked)"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def wr(p, rows, cols):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)


T_WIRE = "trade:wire"
T_QUARRY = "trade:quarries_other_than_iron_slate_and_limestone"
T_COKE = "trade:coke_works_at_collieries"
T_CLOTH = "trade:clothing_handkerchief_and_millinery"
T_ROF = "trade:royal_ordnance_factories"
T_NAVAL = "trade:naval_ordnance_department"
T_GALV = "trade:galvanised_sheet_hardware_hollow_ware_tinned_and"

MATS = {  # id: (label, family, note)
    "mat:plaster_of_paris": ("Plaster of Paris (burnt gypsum)", "minerals_clays", "split from mat:gypsum by form"),
    "mat:coir_yarn": ("Coir yarn", "raw_fibres", "split from mat:cordage_and_cables_coir and mat:coir_fibre by form"),
    "mat:bicarbonate_of_soda": ("Bicarbonate of soda", "alkali_acid", "split from mat:soda_compounds"),
    "mat:antimony": ("Antimony (regulus)", "metals_ores", "the metal, for Britannia and type metal"),
}
RELABEL_MAT = {"mat:gypsum": "Gypsum (raw)", "mat:cordage_and_cables_coir": "Coir cordage and cables",
               "mat:cocoa_chocolate": "Cocoa and chocolate"}
RELABEL_PROC = {
    "proc:wire_goods_making": "Wire netting and smallware making",
    "proc:civil_engineering": "Civil engineering works (railways, roads, bridges, docks, sewers)",
    "proc:tawing_light_leather": "Light leather dressing (alum-tawed, sumach-tanned and oil-dressed skins)",
    "proc:brass_founding": "Brass and other copper-alloy making, casting and rolling",
    "proc:pewter_making": "Pewter making",
    "proc:coke_byproduct_recovery": "By-product recovery at coke ovens (tar, ammoniacal liquor, benzol)",
}
XW = [("mat:plaster_of_paris", "htc:0896", "joint_heading", 'heading "Gypsum or Plaster Ground" (overlaps 2026-12-18)'),
      ("mat:coir_yarn", "htc:1819", "same_goods", 'heading "Coir Yarn" (overlaps 2026-12-18)'),
      ("mat:coir_yarn", "htc:1494", "joint_heading", 'heading "Cordage and Cables Coir Yarn" (overlaps 2026-12-18)'),
      ("mat:bicarbonate_of_soda", "htc:1329", "same_goods", 'heading "Soda Bicarbonate" (overlaps 2026-12-18)')]

# placements: (trade, process) -> items to remove from printed_products, or a new row copied from (trade, process)
DROP = {(T_WIRE, "proc:wire_goods_making"): ["Mattresses"],
        (T_COKE, "proc:coke_byproduct_recovery"): ["Sulphate of Ammonia"],
        (T_ROF, "proc:ordnance_making"): ["Shot and Shell"],
        (T_NAVAL, "proc:ordnance_making"): ["Filling and Repair of Shells and Cartridges", "Repairs to Ammunition Packages"],
        (T_NAVAL, "proc:ammunition_making"): ["Repairs to Torpedoes", "Repairs to Ordnance, &c.",
                                              "Work on Naval Ordnance Vessels", "Generation of Electricity"],
        (T_GALV, "proc:pewter_making"): ["Ornamental Metal Work, not separately distinguished (chiefly brass, bronze, copper, &c.)"]}
ADD_ITEMS = {(T_ROF, "proc:ammunition_making"): ["Shot and Shell"]}
NEW_ROWS = {  # (trade, process): (copy of (trade, process), printed_products, note)
    (T_WIRE, "proc:metal_bedstead_making"): ((T_WIRE, "proc:wire_goods_making"), "Mattresses",
                                             "wire mattresses have one home (metal bedstead and wire mattress making), printed under both trades"),
    (T_QUARRY, "proc:stone_dressing"): ((T_QUARRY, "proc:stone_quarrying"), "",
                                        "setts and kerbs dressed by sett makers at the quarries (uses on p. 63)"),
    (T_COKE, "proc:ammonia_salts"): ((T_COKE, "proc:coke_byproduct_recovery"), "Sulphate of Ammonia",
                                     "the same operation (liquor and acid) wherever done: gas works, chemical works, coke ovens"),
    (T_CLOTH, "proc:silk_making_up"): ((T_CLOTH, "proc:shirt_underclothing_making"), "Ties; Handkerchiefs and Scarves",
                                       "silk ties, scarves and handkerchiefs made in clothing works (the model divides by fibre)"),
    (T_CLOTH, "proc:linen_making_up"): ((T_CLOTH, "proc:shirt_underclothing_making"), "Handkerchiefs and Scarves",
                                        "linen handkerchiefs made in clothing works (the model divides by fibre)"),
    (T_GALV, "proc:brassware_making"): ((T_GALV, "proc:pewter_making"),
                                        "Ornamental Metal Work, not separately distinguished (chiefly brass, bronze, copper, &c.)",
                                        "ornamental brass, bronze and copper work, a residual line printed beside pewter"),
}

MOVE = {  # link -> (process, trade, reason)
    "R1557": ("proc:electroplating", "trade:plate_and_jewellery", "Britannia metal is made and worked in the electroplate trade"),
    "R1558": ("proc:electroplating", "trade:plate_and_jewellery", "Britannia metal is made and worked in the electroplate trade"),
    "R1047": ("proc:brassware_making", "trade:finished_brass", "articles cast in sand moulds are brassfounders' goods"),
    "R1049": ("proc:brassware_making", "trade:finished_brass", "articles cast in sand moulds are brassfounders' goods"),
    "R1167": ("proc:ammonia_salts", T_COKE, "sulphate of ammonia made from the liquor at the ovens"),
    "R1169": ("proc:ammonia_salts", T_COKE, "the acid of the sulphate saturator"),
}
SWAP = {}
for lid in "E799 R0646 R0650 R0786 R0881 R0894 R0917 R1400".split():
    SWAP[lid] = ([("mat:gypsum", "mat:plaster_of_paris")], "burnt plaster, not raw gypsum")
SWAP["R0374"] = ([("mat:cordage_and_cables_coir", "mat:coir_fibre")], "loose fibre, not cordage")
SWAP["R0373"] = ([("mat:cordage_and_cables_coir", "mat:coir_yarn")], "coir yarn")
SWAP["R0130"] = ([("mat:soda_compounds", "mat:bicarbonate_of_soda")], "the salt is named")
for lid in "R0973 R0974 R0924".split():
    SWAP[lid] = ([(None, "mat:bicarbonate_of_soda")], "the quote names bicarbonate of soda")
for lid in "R0892 R0655 E384 E386".split():
    SWAP[lid] = ([(None, "mat:flint_glass")], "the quote names flint glass")
for lid in "E937 R2006".split():
    SWAP[lid] = ([(None, "mat:sugar_of_lead")], "the quote names acetate as well as nitrate of lead")
SWAP["R1557"] = ([(None, "mat:antimony")], "the quote gives tin, copper and antimony")
INPUT = {"R2176", "R2301"}  # deposited copper: an input of plating, not an output
HELD = {"R0878": [("mat:gypsum", "mat:plaster_of_paris")], "R1333": [("mat:gypsum", "mat:plaster_of_paris")],
        "R2242": [("mat:gypsum", "mat:plaster_of_paris")],
        "R1289": [("mat:glass", "mat:flint_glass")], "R2238": [("mat:glass", "mat:flint_glass")],
        "R0371": [("mat:cordage_and_cables_coir", "mat:coir_fibre")],
        "R0372": [("mat:cordage_and_cables_coir", "mat:coir_fibre")]}
WITHDRAW = {"R0902": "Same quote as R0899 on proc:ivory_turnery: billiard balls are turned by ivory turners (overlaps 2026-12-18).",
            "R0901": "Defines the game; does not say the table maker makes or uses ivory (overlaps 2026-12-18)."}
NEW = {  # id -> (quote of, process, direction, material, label)
    "E1267": ("R0603", "proc:plaster_making", "output", "mat:plaster_of_paris", "Plaster of Paris"),
    "E1268": ("R0604", "proc:plaster_making", "output", "mat:plaster_of_paris", "Plaster of Paris"),
    "E1269": ("R0605", "proc:plaster_making", "output", "mat:plaster_of_paris", "Plaster of Paris"),
}
CANDIDATE_MOVE = {("proc:pewter_making", "Britannia metal ware"): "proc:electroplating"}

D = lambda d, s, e, a=None: {k: v for k, v in (("definition", d), ("scope_note", s), ("exclusion_note", e), ("alt_labels", a)) if v is not None}
DEFS = {
    "mat:plaster_of_paris": D(
        "Gypsum partly deprived of its water by burning and then ground, which sets hard when mixed with water; used for moulds, casts, ornament and surgical bandages.",
        "Includes plaster of Paris, Paris plaster and calcined gypsum for moulds, stucco, picture-frame ornament, and lithographers', potters' and gold beaters' work.",
        "Not raw gypsum (mat:gypsum). Not lime or cement (mat:lime, mat:cement). Not the burning (proc:plaster_making).",
        "plaster of Paris; Paris plaster; calcined gypsum"),
    "mat:gypsum": D(
        "Hydrated sulphate of lime as quarried, including alabaster, used for burning to plaster, in brewing water, as a manure and as a filler.",
        "Includes raw and ground gypsum, alabaster, selenite and plaster stone.",
        "Not burnt gypsum (mat:plaster_of_paris). Not lime (mat:lime), a burnt carbonate. Not cement (mat:cement). Not chalk (mat:chalk).",
        "alabaster; sulphate of lime; plaster stone; selenite"),
    "mat:coir_yarn": D(
        "Coconut husk fibre spun into yarn, chiefly in Ceylon and on the Malabar coast, and bought by British mat and matting makers.",
        "Includes coir yarn imported in hanks and bales for mats, matting and cordage.",
        "Not the loose fibre (mat:coir_fibre). Not coir rope and cables (mat:cordage_and_cables_coir). Not mats or matting (proc:coir_mat_making).", ""),
    "mat:coir_fibre": D(
        "The fibre of the coconut husk, imported loose for ropes, brushes and stuffing.",
        "Includes coir and coco-nut fibre as loose fibre for ropes, brush stock and stuffing.",
        "Not coir yarn (mat:coir_yarn) or coir cordage and cables (mat:cordage_and_cables_coir). Not coir matting (proc:coir_mat_making). Not manila (mat:abaca), hemp (mat:hemp) or piassava (mat:piassava_fibre_and_other_fibres_for_brush_making)."),
    "mat:cordage_and_cables_coir": D(
        "Ropes and cables of coir, as the customs heading prints them, made chiefly in Ceylon and India.",
        "Includes coir rope, cables and warps imported made.",
        "Not the loose fibre (mat:coir_fibre) or coir yarn (mat:coir_yarn). Not hemp or manila cordage (mat:cordage). Not matting (proc:coir_mat_making).",
        "coir rope"),
    "mat:bicarbonate_of_soda": D(
        "Sodium bicarbonate, made from soda crystals with carbonic acid or directly by the ammonia-soda process, used in baking powders, effervescent salts and aerated waters.",
        "Includes bicarbonate of soda and sodium bicarbonate as made by alkali and ammonia-soda works.",
        "Not soda ash or soda crystals (mat:soda_ash). Not caustic soda (mat:caustic_soda). Not the soda compounds group (mat:soda_compounds).",
        "sodium bicarbonate"),
    "mat:soda_compounds": D(None,
        'Group heading for passages that print only "soda compounds" without naming the salt.',
        "Not a specific salt: use mat:soda_ash, mat:caustic_soda, mat:salt_cake or mat:bicarbonate_of_soda when named. Not mat:alkali, which includes potash. Not salt (mat:salt) or soda from kelp (mat:kelp).",
        "soda salts; sodium compounds"),
    "mat:antimony": D(
        "Metallic antimony smelted from the ore and sold as regulus, used to harden lead and tin in type metal, Britannia metal and bearing metals.",
        "Includes regulus of antimony and star antimony.",
        "Not the ore or crude (liquated sulphide) antimony (mat:antimony_ore). Not tin or lead (mat:tin, mat:pig_lead).", ""),
    "mat:kid_skins": D(
        "Skins of kids and young lambs, raw or dried, bought for dressing into glove leather; kid names the use as much as the animal.",
        None,
        "Not goat skins for morocco and other leathers (mat:skins_furs_pelts_goat_undressed) or sheepskins for roans, skivers, parchment and wool (mat:sheepskins). Not calf skins (mat:calf_skins). Not dressed glove leather (mat:leather_dressed)."),
    "mat:peruvian_guano": D(None,
        "Includes Peruvian guano, whole or dissolved with sulphuric acid.",
        "Not phosphatic guano (mat:phosphatic_guano), poor in nitrogen. Guano printed without its kind is not assumed Peruvian. Not superphosphate (mat:superphosphate) or nitrate of soda (mat:nitrate_of_soda). Not bird or other dung in tanning (mat:pigeon_dung).",
        "Peruvian guano; ammoniacal guano"),
    "mat:cocoa_chocolate": D(
        "Prepared cocoa and chocolate, the product of the cocoa works.", None,
        "Not raw cocoa beans (mat:cocoa). Not chocolate or sugar confectionery (proc:sugar_confectionery_making). Not the manufacture (proc:cocoa_chocolate_making).",
        "chocolate; cocoa powder; cocoa extract"),
    "proc:wire_goods_making": D(
        "Weaving and fabricating drawn wire into netting, fencing, cages, smallwares and other wire articles.",
        "Includes wire netting and fencing, sieves and cages, smallwares made from drawn wire, and brass and copper wire manufactures. Smallwares are older goods; netting is of the later part of the period.",
        "Not wire mattresses (proc:metal_bedstead_making), though the wire trade also printed them. Not drawing the wire (proc:iron_steel_wire_drawing, proc:copper_brass_wire_drawing). Not wire rope (proc:wire_rope_making). Not nails and staples as nail making (proc:nail_making).",
        "wire netting; wire work; wire worker; wire fencing; wire weaver"),
    "proc:metal_bedstead_making": D(None,
        "Includes iron and brass bedsteads, ships' berths with spring bottoms, wire mattresses whether made in bedstead or wire works, and parts such as brass mounts and cased tubes. Birmingham was the main centre.",
        None, "bedstead maker; metallic bedsteads; wire mattress"),
    "proc:pewter_making": D(
        "Casting and spinning pewter, an alloy of tin with lead, antimony or copper, into pots, plates, measures and other ware.",
        "Includes pewter pots, plates and measures cast in brass moulds and finished on the lathe.",
        "Not Britannia-metal ware (proc:electroplating). Not ornamental brass, bronze and copper work (proc:brassware_making). Not the white-metal alloys as materials (proc:solder_white_metal_making). Not tin smelting (proc:tin_smelting). Not tinplate working (proc:soldering_tinware).",
        "pewterer; pewter ware; pewter"),
    "proc:brassware_making": D(None,
        "Includes cocks, valves and waterworks fittings, gas fittings, bedstead and coffin furniture, carriage and harness goods, church and shop brasswork, and ornamental brass, bronze and copper work; turning, fitting, polishing, lacquering and bronzing. The brass is cast by the firm from bought alloy and scrap.",
        None, "brass finishing; engineers' brass work; ornamental metal work"),
    "proc:brass_founding": D(None, None,
        "Not copper smelting from ore (proc:copper_smelting) or rolling pure copper (proc:copper_rolling). Not articles cast to pattern and finished by brassfounders (proc:brassware_making). Not Britannia-metal ware (proc:electroplating). Not wire drawing (proc:copper_brass_wire_drawing) or tube making (proc:tube_making). Not tin and white-metal alloys (proc:solder_white_metal_making)."),
    "proc:ammonia_salts": D(None,
        "Includes distilling ammoniacal liquor with lime, passing the vapour into a lead-lined saturator of sulphuric acid, and crystallising or drying the salt; sal ammoniac and carbonate of ammonia made from it. The same process at gas works, coke ovens and chemical works.",
        "Not gas making (proc:gas_making) or coke making (proc:coke_making), which produce the liquor. Not the condensing and scrubbing of coke-oven gas (proc:coke_byproduct_recovery), which yields it. Not manure mixing (proc:manure_making), where sulphate of ammonia is a purchased input. Not ammonia-soda alkali making (proc:alkali_ammonia_soda)."),
    "proc:coke_byproduct_recovery": D(
        "Recovering tar, ammoniacal liquor and benzol from the gases of coke ovens by condensing and scrubbing, instead of burning them off.",
        "Includes tar and ammoniacal liquor from the condensers, tar oils and pitch, and benzol and toluol from the scrubbers. Only by-product ovens (Simon-Carves, Otto-Hoffmann type) give these; beehive ovens wasted them.",
        "Not the coking itself (proc:coke_making). Not making sulphate of ammonia from the liquor (proc:ammonia_salts), though done at the ovens. Not tar distilling (proc:tar_distilling). Not coal gas making (proc:gas_making)."),
    "proc:shirt_underclothing_making": D(
        "Cutting and sewing shirts, collars, cuffs and underclothing, and handkerchiefs and ties of cotton and mixed cloth.",
        "Includes white work, shirt and collar making, ladies' underclothing, braces and belts, household articles, and handkerchiefs, scarves and ties not of silk or linen.",
        "Not knitted underwear (proc:hosiery_knitting). Not tailoring (proc:tailoring) or dressmaking (proc:dressmaking). Not silk ties, scarves and handkerchiefs (proc:silk_making_up) or linen handkerchiefs (proc:linen_making_up), wherever made."),
    "proc:silk_making_up": D(None,
        "Includes cutting, sewing and lining ties, and hemming and finishing silk handkerchiefs and scarves, in silk works or clothing factories.",
        "Not weaving silk (proc:silk_weaving). Not ties and handkerchiefs of other cloth (proc:shirt_underclothing_making, proc:linen_making_up)."),
    "proc:linen_making_up": D(None,
        "Includes hemming and hemstitching handkerchiefs, cutting and sewing table and bed linen, embroidery and drawn-thread work, in Irish factories and clothing works.",
        "Not weaving linen (proc:linen_weaving). Not handkerchiefs and goods of cotton or silk (proc:shirt_underclothing_making, proc:silk_making_up). Not soft furnishings (proc:soft_furnishing_making)."),
    "proc:ordnance_making": D(
        "Casting, forging and boring heavy guns, howitzers and their mountings, and making torpedoes and submarine mines.",
        "Includes steel guns built up from forged and wire-wound tubes, quick-firing and machine guns, mountings, torpedoes and mines, and the Royal Ordnance Factories' gun work. Torpedoes are kept here as engineering work, though the ammunition trade also prints them.",
        "Not shot, shell, cartridges or fuzes (proc:ammunition_making). Not small arms (proc:small_arms_making). Not powder and explosives (proc:gunpowder, proc:high_explosives). Not armour plate rolling (proc:steel_rolling_forging)."),
    "proc:ammunition_making": D(
        "Making shot, shell, cartridges, percussion caps, fuzes and other ammunition, and filling and assembling them with powder and metal parts.",
        "Includes shot and shell, military, naval and sporting cartridges and cases, percussion caps, detonators, fuzes, rockets and torpedo warheads, and filling them, in private works or government factories. The cases and projectiles are made here; the powder or explosive is an input.",
        "Not making the powder or high explosive (proc:gunpowder, proc:high_explosives). Not guns, mountings or torpedoes (proc:ordnance_making) or small arms (proc:small_arms_making). Not firework or signal making (proc:firework_making)."),
    "proc:stone_quarrying": D(None,
        "Includes blasting and hewing blocks, rough dressing at the quarry, road stone and building stone; granite of Aberdeen and Cornwall, whinstone, sandstone, freestone and ganister.",
        "Not slate (proc:slate_quarrying) or limestone (proc:limestone_quarrying). Not dressing and carving, or setts and kerbs even when made at the quarry (proc:stone_dressing). Not breaking road metal and ballast (proc:road_materials_ballast_making). Not clay, sand or gravel pits (proc:clay_shale_digging, proc:chalk_flint_sand_gravel)."),
    "proc:road_materials_ballast_making": D(
        "Breaking stone, slag and gravel into road metal and ballast, and preparing road and railway materials.",
        "Includes broken granite and whinstone for road metal, railway ballast, slag broken for roads, and stone sold by weight for paving.",
        "Not asphalt and paving blocks (proc:asphalt_paving_block_making) or tar macadam (proc:tar_paving). Not quarrying the stone (proc:stone_quarrying). Not setts, kerbs or other dressed stone (proc:stone_dressing). Not laying the road (proc:civil_engineering)."),
    "proc:building_construction": D(
        "Erecting, altering and repairing houses and other buildings by a builder or contractor.", None,
        "Not roads, sewers, railways, harbours or waterworks (proc:civil_engineering). Not factory joinery sold apart (proc:joinery). Not stone dressing at the mason's yard (proc:stone_dressing), brick making (proc:brick_making) or line laying (proc:line_construction)."),
    "proc:billiard_table_making": D(
        "Making billiard and bagatelle tables, with slate beds, wooden frames, cloth and rubber cushions, and cues.",
        "Includes framing, bedding in slate, covering with cloth, fitting cushions, making cues, and setting up and repairing tables. The balls are bought from ivory turners.",
        "Not general cabinet making (proc:cabinet_making), though done in the same shops. Not sports requisites (proc:sports_goods_making). Not turning billiard balls (proc:ivory_turnery). Rubber cushions are bought ready vulcanised (mat:rubber_goods) from proc:rubber_goods."),
    "proc:tawing_light_leather": D(
        "Dressing sheep, goat and kid skins into light leather by tawing with alum and salt, tanning with sumach, or dressing with oil (chamois).",
        "Includes bating, alum-and-salt tawing for glove and white leather, sumach tanning of goat and sheep skins for morocco, roans and skivers, oil dressing for chamois, staking and finishing, and hat and bookbinders' leather; the dressers' pulled wool and skin by-products.",
        "Not heavy vegetable tanning of hides (proc:tanning), even where sumach brightens the colour. Not chrome tanning (proc:chrome_tanning). Not currying (proc:currying). Not parchment (proc:parchment_making). Not glove making (proc:leather_glove_making). Product is mat:leather_dressed."),
    "proc:tanning": D(None, None,
        "Not currying (proc:currying), which dresses tanned leather with oils and greases. Not chrome tanning (proc:chrome_tanning). Not light leather (proc:tawing_light_leather): goat and sheep skins tanned with sumach, tawed or oil-dressed. Not parchment making (proc:parchment_making) or fur dressing (proc:fur_dressing_dyeing). Not making tanning extracts (proc:dyewood_extract_making)."),
    "proc:boiler_making": D(None,
        "Includes land and locomotive boilers, tanks, flues and gasholder plate work; plate-working and riveting in the boiler shop. Riveted iron plate gave way increasingly to steel plate in the later part of the period.",
        "Not the engine itself (proc:engine_building). Not marine boilers (proc:marine_engineering). Not iron or steel ship hulls (proc:iron_steel_shipbuilding). Not the plate rolling that supplies the boiler maker (proc:steel_rolling_forging). Not boiler covering (proc:boiler_covering)."),
    "proc:marine_engineering": D(None,
        "Includes reciprocating compound, triple and quadruple expansion engines, turbines, marine boilers, propeller shafts, auxiliary machinery and ship fittings, and machinery supplied to other shipbuilders.",
        "Not building the hull (proc:iron_steel_shipbuilding or proc:wooden_shipbuilding). Not land engines and locomotives (proc:engine_building). Not land and locomotive boilers (proc:boiler_making). Not repair work (proc:ship_repairing)."),
}
SUBS = [  # (concept, column, old, new)
    ("proc:meat_fish_preserving", "exclusion_note", "Not sausage making (proc:sausage_making).", "Not sausages and brawn (proc:sausage_making)."),
    ("proc:shoddy_flock", "exclusion_note", "Not bedding flock (proc:flock_making).", "Not bedding flock (proc:flock_making), though woollen mills also return flocks."),
    ("proc:silver_refining", "scope_note", "Pig lead and litharge are outputs.", "Desilverised pig lead (about 80,000 tons in 1907) and litharge are co-products."),
    ("proc:stone_dressing", "scope_note", "setts and kerbs;", "setts and kerbs, whether dressed at the yard or by sett makers at the quarry;"),
]


def items(s):
    return [x.strip() for x in s.split(";") if x.strip()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--after-grading", action="store_true", help="also apply the held-out links' changes")
    a = ap.parse_args()
    held = {x if isinstance(x, str) else x.get("link_id")
            for x in json.load(open(ONT / "benchmark" / "holdout_v1.json"))["held_out_links"]}
    touched = set(MOVE) | set(SWAP) | set(WITHDRAW) | INPUT | {v[0] for v in NEW.values()}
    assert not (touched & held), f"held-out links outside HELD: {sorted(touched & held)}"
    assert set(HELD) <= held, f"HELD lists links not held out: {sorted(set(HELD) - held)}"

    procs = rd(CUR / "curated_v5_processes.tsv"); pcols = list(procs[0].keys())
    for p in procs:
        if p["process_id"] in RELABEL_PROC:
            p["process_label"] = RELABEL_PROC[p["process_id"]]
    wr(CUR / "curated_v5_processes.tsv", procs, pcols)

    pt = rd(CUR / "curated_v5_process_trades.tsv"); tcols = list(pt[0].keys())
    row = {(r["trade_id"], r["process_id"]): r for r in pt}
    for key, drop in DROP.items():
        r = row[key]
        kept = [x for x in items(r["printed_products"]) if x not in drop]
        if len(kept) != len(items(r["printed_products"])):
            r["printed_products"] = "; ".join(kept)
            r["note"] = f"{r['note']} {TAG} moved {', '.join(drop)} to its one home.".strip()
    for key, add in ADD_ITEMS.items():
        r = row[key]
        have = items(r["printed_products"])
        if not set(add) <= set(have):
            r["printed_products"] = "; ".join(have + [x for x in add if x not in have])
            r["note"] = f"{r['note']} {TAG} {', '.join(add)} placed here (projectiles are ammunition).".strip()
    for key, (like, printed, why) in NEW_ROWS.items():
        if key not in row:
            src = row[like]
            pt.append(src | {"trade_id": key[0], "process_id": key[1], "printed_products": printed,
                             "printed_basis": src["printed_basis"] if printed else "",
                             "note": f"{TAG} {why}."})
    wr(CUR / "curated_v5_process_trades.tsv", pt, tcols)

    mats = rd(CUR / "curated_v5_materials.tsv"); mcols = list(mats[0].keys())
    have = {m["material_id"] for m in mats}
    for mid, (label, fam, note) in MATS.items():
        if mid not in have:
            mats.append({c: "" for c in mcols} | {"material_id": mid, "material_label": label, "kind": "substance",
                                                  "family": fam, "note": f"{TAG} {note}."})
    for m in mats:
        if m["material_id"] in RELABEL_MAT:
            m["material_label"] = RELABEL_MAT[m["material_id"]]
    wr(CUR / "curated_v5_materials.tsv", mats, mcols)

    xw = rd(CUR / "curated_v5_material_commodity_crosswalk.tsv"); xcols = list(xw[0].keys())
    have = {(x["material_id"], x["concept_id"]) for x in xw}
    xw += [dict(zip(xcols, r)) for r in XW if r[:2] not in have]
    wr(CUR / "curated_v5_material_commodity_crosswalk.tsv", xw, xcols)

    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys())
    by = {l["link_id"]: l for l in links}
    note = lambda l, s: l["notes"] if s in l["notes"] else f"{l['notes']} {s}".strip()
    for lid, (pid, trade, why) in MOVE.items():
        l = by[lid]
        if l["process_id"] != pid:
            l["notes"] = note(l, f"{TAG} moved from {l['process_id']} to {pid}: {why}.")
            l["process_id"], l["trade_id"] = pid, trade

    def swap(l, pairs, why):
        ms = items(l["material_ids"])
        for old, new in pairs:
            if new in ms:
                continue
            if old is None:
                ms.append(new)
            else:
                assert old in ms, f"{l['link_id']}: {old} not on the link"
                ms[ms.index(old)] = new
            l["notes"] = note(l, f"{TAG} {(old + ' -> ') if old else 'added '}{new}: {why}.")
        l["material_ids"] = "; ".join(ms)
    for lid, (pairs, why) in SWAP.items():
        swap(by[lid], pairs, why)
    if a.after_grading:
        for lid, pairs in HELD.items():
            swap(by[lid], pairs, "held-out change applied after grading")
    for lid in INPUT:
        l = by[lid]
        if l["direction"] != "input":
            l.update(direction="input", relation="transforms", yield_kind="")
            l["notes"] = note(l, f"{TAG} the deposited copper is an input of plating, not an output.")

    wd = rd(CUR / "curated_v5_withdrawn_links.tsv"); wcols = list(wd[0].keys())
    for lid, why in WITHDRAW.items():
        if lid in by:
            wd.append({c: "" for c in wcols} | {k: v for k, v in by[lid].items() if k in wcols}
                      | {"link_id": lid, "withdrawn_on": DAY, "reason": why})
    links = [l for l in links if l["link_id"] not in WITHDRAW]
    wr(CUR / "curated_v5_withdrawn_links.tsv", wd, wcols)

    for nid, (src, pid, direction, mid, label) in NEW.items():
        if nid in by:
            continue
        s = by[src]
        links.append(s | {"link_id": nid, "process_id": pid, "direction": direction, "relation": "yields",
                          "yield_kind": "main", "role_basis": "", "material_ids": mid, "material_label": label,
                          "practice": "", "mix_varies": "",
                          "placement_basis": f"overlaps {DAY}: output read from the quote of {src}",
                          "notes": f"{TAG} added from the quote of {src}.", "v4_process_id": ""})
    wr(CUR / "curated_v5_links.tsv", links, cols)

    defs = rd(CUR / "curated_v5_definitions.tsv"); dcols = list(defs[0].keys())
    dby = {d["concept_id"]: d for d in defs}
    for cid, d in DEFS.items():
        if cid not in dby:
            dby[cid] = {c: "" for c in dcols} | {"concept_id": cid, "definition_basis": BASIS}
            defs.append(dby[cid])
        dby[cid].update(d)
        if "overlaps 2026-12-18" not in dby[cid]["definition_basis"]:  # keep the earlier basis (pilot rows too)
            dby[cid]["definition_basis"] += "; revised (overlaps 2026-12-18, Fable-checked)"
    for cid, col, old, new in SUBS:
        if old in dby[cid][col]:
            dby[cid][col] = dby[cid][col].replace(old, new)
    wr(CUR / "curated_v5_definitions.tsv", defs, dcols)

    cand = rd(CUR / "curated_v5_label_candidates.tsv"); ccols = list(cand[0].keys())
    for c in cand:
        to = CANDIDATE_MOVE.get((c["concept_id"], c["label"]))
        if to:
            c["concept_id"] = to
    wr(CUR / "curated_v5_label_candidates.tsv", cand, ccols)

    print(f"placements {len(pt)}; materials {len(mats)}; links {len(links)}; withdrawn {len(wd)}; "
          f"definitions {len(defs)}; held-out changes {'applied' if a.after_grading else 'queued'}: {len(HELD)}")


if __name__ == "__main__":
    main()
