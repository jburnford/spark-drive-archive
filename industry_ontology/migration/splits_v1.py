"""Splits by raw material (2026-12-18). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/splits_v1.py [--after-grading]
       (then iri_register.py, build_v5.py, release_tests.py, export_rdf.py)

The 65 "split" notes left by the definitions pass were sorted against the model's rule (split a process only where the
parts use different raw materials, and only where there is a trade of its own and evidence to move; materials are kept
by form), then read independently by Fable against the link quotes. Decisions and reasons:
reviews/2026-12-13/industry_ontology/session_20261218/defs/splits/SPLIT_DECISIONS.md (section "Revised").

- five processes minted: lichen dyes (from dyewood extracts), electrotyping (from stereotyping), iodine from kelp and
  saltpetre conversion (from the chemicals-n.e.s. residual), rosin distilling (from turpentine);
- twelve materials minted: candle stearine (stearic acid), invert sugar, coal-tar, shale and wood naphtha, fireclay,
  ball clay, methylated spirit, spun silk yarn, curled hair, junk, rosin oil;
- links moved or retagged by reading their quotes; new output links reuse the quote of an existing link;
- two links withdrawn (R1922, R0956); parents relabelled and their notes and labels narrowed.

Links in the student holdout (benchmark/holdout_v1.json) are not touched: their changes are listed in HELD and are
applied only with --after-grading, once the students' grades are in, so the answer key does not change under them.
Deferred, not decided: gold thread making and rubber substitutes (every link held out).
"""
import argparse
import csv
import json
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
DAY = "2026-12-18"
TAG = "Splits (2026-12-18):"
BASIS = "proposed (knowledge; splits 2026-12-18, Fable-checked)"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def wr(p, rows, cols):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)


CHEM = "trade:chemicals_coal_tar_products_drugs_and_perfumery"
TYPE = "trade:typefounding_stereotyping_engraving_and_die_sink"

# ---------------------------------------------------------------- processes
# id: (label, home trade, development, development basis, split_from, copy placement of)
PROCS = {
    "proc:lichen_dye_making": ("Archil, cudbear and litmus making (lichen dyes)", CHEM, "established",
                               "proposed (knowledge): cudbear patented in Glasgow 1758; archil made in London through the period; to check",
                               "proc:dyewood_extract_making", "proc:dyewood_extract_making"),
    "proc:electrotyping": ("Electrotyping", TYPE, "newly_introduced",
                           "proposed (knowledge): electrotyping from 1839-40 (Spencer, Jacobi); to check",
                           "proc:stereotyping_electrotyping", "proc:stereotyping_electrotyping"),
    "proc:iodine_making": ("Iodine making from kelp", CHEM, "newly_introduced",
                           "proposed (knowledge): iodine made from kelp at Glasgow from the 1840s; to check",
                           "proc:chemicals_nes", "proc:chemicals_nes"),
    "proc:saltpetre_conversion": ("Saltpetre conversion (from nitrate of soda)", CHEM, "newly_introduced",
                                  "proposed (knowledge): conversion saltpetre after Stassfurt potash salts, 1860s; to check",
                                  "proc:chemicals_nes", "proc:chemicals_nes"),
    "proc:rosin_distilling": ("Rosin distilling (rosin oil and rosin spirit)", "trade:oil_and_tallow", "undetermined",
                              "proposed; to check", "proc:turpentine_making", "proc:turpentine_making"),
}
RELABEL_PROC = {"proc:stereotyping_electrotyping": "Stereotyping"}

# ---------------------------------------------------------------- materials
# id: (label, family, note)
MATS = {
    "mat:stearic_acid": ("Candle stearine (stearic and palmitic acids)", "fats_oils", "split from mat:stearine"),
    "mat:invert_sugar": ("Invert sugar", "starch_grain", "split from mat:glucose"),
    "mat:coal_tar_naphtha": ("Coal-tar naphtha", "coal_carbonisation", "split from mat:naphtha"),
    "mat:shale_naphtha": ("Shale naphtha", "mineral_oils", "split from mat:naphtha"),
    "mat:wood_naphtha": ("Wood naphtha (wood spirit)", "spirits_solvents", "split from mat:naphtha"),
    "mat:fireclay": ("Fireclay", "minerals_clays", "split from mat:clay"),
    "mat:ball_clay": ("Ball clay (pipe clay)", "minerals_clays", "split from mat:clay"),
    "mat:methylated_spirit": ("Methylated spirit", "spirits_solvents", "split from mat:spirits"),
    "mat:spun_silk_yarn": ("Spun silk yarn", "animal_fibres_hair", "split from mat:thrown_silk"),
    "mat:curled_hair": ("Curled hair", "animal_fibres_hair", "split from mat:horse_hair"),
    "mat:junk": ("Junk (old rope)", "fibres_rags", "split from mat:junk_and_oakum"),
    "mat:rosin_oil": ("Rosin oil", "resins_gums", "minted with proc:rosin_distilling"),
}
RELABEL_MAT = {"mat:glucose": "Glucose", "mat:naphtha": "Naphtha (kind not stated)",
               "mat:clay": "Clay (brick clay or kind not stated)", "mat:stearine": "Stearine (pressed fat)",
               "mat:thrown_silk": "Thrown silk", "mat:steel_ingots_bars": "Steel blooms, billets and bars"}
XW = [("mat:stearic_acid", "htc:0030", "joint_heading", 'ledger heading "Tallow and Stearine" (splits 2026-12-18)'),
      ("mat:stearic_acid", "htc:0910", "related", 'heading "Stearine": the trade name covers both stearic acid and pressed stearine (splits 2026-12-18)'),
      ("mat:coal_tar_naphtha", "htc:1216", "aggregate", 'heading "Naphtha" (splits 2026-12-18)'),
      ("mat:shale_naphtha", "htc:1216", "aggregate", 'heading "Naphtha" (splits 2026-12-18)'),
      ("mat:wood_naphtha", "htc:1216", "aggregate", 'heading "Naphtha" (splits 2026-12-18)'),
      ("mat:fireclay", "htc:1451", "aggregate", 'heading "Clay unmanufactured" (splits 2026-12-18)'),
      ("mat:ball_clay", "htc:1451", "aggregate", 'heading "Clay unmanufactured" (splits 2026-12-18)'),
      ("mat:curled_hair", "htc:0255", "aggregate", 'heading "Horse Hair" (splits 2026-12-18)'),
      ("mat:junk", "htc:0508", "joint_heading", 'heading "Junk and Oakum" (splits 2026-12-18)')]

# ---------------------------------------------------------------- links
# process moves: link -> (process, trade or None to keep, reason)
MOVE = {}
for lid in "E1026 E1027 E1028 E1029 R2032 R2033 R2034 R2035".split():
    MOVE[lid] = ("proc:lichen_dye_making", None, "lichen, urine and lime, or archil, cudbear and litmus")
for lid in "R0879 R0880 R0883 R2302".split():
    MOVE[lid] = ("proc:electrotyping", None, "blacklead, copper sulphate bath or glue moulds of electrotyping")
MOVE["R2041"] = ("proc:electrotyping", TYPE, "a mould 'to be reproduced in electrotype copper' (Thorpe 1912 ii, s.v. electro-deposition)")
for lid in "R2176 R2301".split():
    MOVE[lid] = ("proc:electroplating", "trade:plate_and_jewellery", "retorts and crucibles coated with copper: plating objects, not printing plates")
for lid in "E728 E729".split():
    MOVE[lid] = ("proc:iodine_making", None, "iodine from kelp")
for lid in "E711 E712".split():
    MOVE[lid] = ("proc:saltpetre_conversion", None, "saltpetre from nitrate of soda (conversion); place not stated")
for lid in "R0337 R0338".split():
    MOVE[lid] = ("proc:rosin_distilling", None, "dry distillation of rosin by rosin distillers")
MOVE["R2141"] = ("proc:rubber_goods", None, "fresh rubber compounded with reclaimed: an input of rubber goods making")
MOVE["R1577"] = ("proc:clay_pipe_making", "trade:china_and_earthenware", "pipe clay for tobacco pipes, not briar pipes")

# material changes: link -> ([(old or None to add, new)], reason)
SWAP = {}
for lid in "E019 R1113 R1114 E156".split():
    SWAP[lid] = ([("mat:stearine", "mat:stearic_acid")], "candle stearine is fatty acid")
SWAP["R2087"] = ([("mat:stearine", "mat:stearic_acid")], "inferred: a match recipe's 'stearine' read as the commercial (candle) stearine")
SWAP["E103"] = ([("mat:glucose", "mat:invert_sugar")], "the passage speaks only of invert sugar")
for lid in "E082 R0225 R1779".split():
    SWAP[lid] = ([("mat:naphtha", "mat:coal_tar_naphtha")], "coal-tar naphtha")
for lid in "R0273 R1678".split():
    SWAP[lid] = ([("mat:naphtha", "mat:shale_naphtha")], "shale naphtha")
for lid in "R0465 R0631 R0632 R0662 R0670 R0694 R0707".split():
    SWAP[lid] = ([("mat:clay", "mat:fireclay")], "fireclay")
for lid in "E982 R0634 R0643 R0665 R0666 R0667 R0647 R1577 R0648 R0651".split():
    SWAP[lid] = ([("mat:clay", "mat:ball_clay")], "ball or pipe clay (Dorset and Devon)")
SWAP["R1843"] = ([(None, "mat:methylated_spirit")], "the quote names methylated spirits beside alcohol")
for lid in "R1840 R2140 R2208".split():
    SWAP[lid] = ([(None, "mat:methylated_spirit")], "the quote names methylated spirit")
SWAP["R0043"] = ([(None, "mat:wood_naphtha")], "the quote names wood naphtha, the additive")
SWAP["R2334"] = ([(None, "mat:spun_silk_yarn")], "the heading names thrown silk and spun silk yarn")
SWAP["R2200"] = ([("mat:horse_hair", "mat:curled_hair")], "short hair for stuffing is curled hair")
for lid in "R0825 R0828".split():
    SWAP[lid] = ([("mat:junk_and_oakum", "mat:junk")], "paper makers' old ropes are junk, not picked oakum")
SWAP["R0478"] = ([(None, "mat:steel_ingots")], "ingots and billets: two forms")

HELD = {  # held-out links: applied only with --after-grading
    "E676": [("mat:naphtha", "mat:coal_tar_naphtha")], "R0789": [("mat:naphtha", "mat:coal_tar_naphtha")],
    "R1645": [("mat:naphtha", "mat:coal_tar_naphtha")],
    "R0633": [("mat:clay", "mat:fireclay")], "R0635": [("mat:clay", "mat:fireclay")],
    "R0663": [("mat:clay", "mat:fireclay")], "R0668": [("mat:clay", "mat:fireclay")],
    "R0669": [("mat:clay", "mat:fireclay")],
    "R0376": [("mat:horse_hair", "mat:curled_hair")], "R0384": [("mat:horse_hair", "mat:curled_hair")],
    "R2382": [(None, "mat:spun_silk_yarn")],
}

WITHDRAW = {"R1922": "Ore washing at Bristol is ore preparation, not an output of zinc smelting (splits 2026-12-18).",
            "R0956": "Same quote and material as R1094 on proc:brush_making; artists' hair pencils are brush making (splits 2026-12-18)."}

# new links: id -> (quote of, process, trade, direction, material, label, yield_kind)
NEW = {
    "E1258": ("E661", "proc:invert_sugar_making", "trade:sugar_and_glucose", "output", "mat:invert_sugar", "Invert sugars", "main"),
    "E1259": ("R1358", "proc:invert_sugar_making", "trade:sugar_and_glucose", "output", "mat:invert_sugar", "Commercial invert sugar", "main"),
    "E1260": ("E660", "proc:silk_waste_spinning", "trade:silk", "output", "mat:spun_silk_yarn", "Spun silk yarn", "main"),
    "E1261": ("R1692", "proc:silk_waste_spinning", "trade:silk", "output", "mat:spun_silk_yarn", "Carded spun silk", "main"),
    "E1262": ("R0378", "proc:horsehair_dressing", None, "output", "mat:curled_hair", "Curly hair spun into cord and boiled", "main"),
    "E1263": ("R0337", "proc:rosin_distilling", "trade:oil_and_tallow", "output", "mat:rosin_oil", "Rosin oil", "main"),
    "E1264": ("R0338", "proc:rosin_distilling", "trade:oil_and_tallow", "output", "mat:rosin_oil", "Rosin oil", "main"),
    "E1265": ("R0043", "proc:spirit_methylating", None, "output", "mat:methylated_spirit", "Methylated spirits", "main"),
    "E1266": ("R0236", "proc:wood_distilling", None, "output", "mat:wood_naphtha", "Wood spirit", "by_product"),
}

# ---------------------------------------------------------------- definitions
D = lambda d, s, e, a="": {"definition": d, "scope_note": s, "exclusion_note": e, "alt_labels": a}
DEFS = {
    "proc:lichen_dye_making": D(
        "Making archil, cudbear and litmus from dye lichens by steeping them in stale urine or ammonia with lime until the colouring matter develops.",
        "Includes grinding imported orchella weed and Scottish or Norwegian cudbear lichens, fermenting them with urine or ammonia and lime, and drying cudbear to powder; archil makers in London, cudbear works in Glasgow, and litmus for chemists.",
        "Not dyewood and madder extracts (proc:dyewood_extract_making). Not coal-tar dye making (proc:dyestuff_making). Not dyeing with the lichen dyes (proc:dyeing). The raw lichens (mat:orchal) are inputs, not products."),
    "proc:electrotyping": D(
        "Copying type, woodcuts, medals and other surfaces by depositing copper from a sulphate bath on a blackleaded mould of wax, gutta-percha or glue.",
        "Includes taking the impression, blackleading or otherwise making the mould conductive, depositing the copper shell and backing it with type metal; printing electros and art electrotypes of medallions and plate.",
        "Not stereotyping in type metal (proc:stereotyping_electrotyping). Not plating finished articles (proc:electroplating), though the bath is the same. Not type founding (proc:type_founding) or process blocks (proc:process_block_making)."),
    "proc:stereotyping_electrotyping": D(
        "Making duplicate printing plates by casting type metal in a plaster or papier-mache (flong) mould taken from set type.",
        "Includes moulding in plaster of Paris or flong, drying, casting in type metal, shaving and finishing, and curved plates for rotary newspaper presses.",
        "Not electrotyping (proc:electrotyping). Not type founding (proc:type_founding). Not setting and printing (proc:letterpress_printing). Not engraving blocks (proc:plate_block_engraving) or process blocks (proc:process_block_making).",
        "stereotype founding"),
    "proc:dyewood_extract_making": D(
        "Grinding dyewoods and preparing dye and tanning extracts and madder preparations by rasping, boiling and evaporating, or by treating madder with acid.",
        "Includes rasping and chipping logwood, fustic, Brazil wood and sapan wood; boiling to liquid or solid extracts for dyers, printers and tanners; garancine from ground madder treated with sulphuric acid, and garanceux from spent madder.",
        "Not lichen dyes (proc:lichen_dye_making). Not coal-tar dye making (proc:dyestuff_making). Not the dyeing or printing that uses extracts (proc:dyeing, proc:calico_textile_printing). Not tanning (proc:tanning). Raw dyewoods remain inputs, not products."),
    "proc:iodine_making": D(
        "Extracting iodine, with potash salts, from the lixiviated ash of kelp by crystallising the salts and distilling the mother liquor with sulphuric acid and manganese.",
        "Includes lixiviating kelp, crystallising out potash salts and common salt, and distilling iodine from the mother liquor, chiefly at Glasgow from the 1840s; iodine from Chilean nitrate liquors later competed.",
        "Not kelp burning on the shore (proc:kelp_burning). Not fine chemicals made from iodine (proc:fine_chemicals). Not other chemicals not elsewhere named (proc:chemicals_nes)."),
    "proc:saltpetre_conversion": D(
        "Making saltpetre (nitrate of potash) by double decomposition of nitrate of soda with muriate of potash, and crystallising the product.",
        "Includes dissolving Chile nitrate and potassium chloride together, boiling down, separating the common salt, and crystallising conversion saltpetre for gunpowder, matches and fireworks, chiefly after Stassfurt potash salts became cheap in the 1860s.",
        "Not refining imported Indian saltpetre (proc:gunpowder). Not nitric acid making (proc:nitric_acid_making), which also uses nitrate of soda. Not other chemicals not elsewhere named (proc:chemicals_nes).",
        "saltpetre making"),
    "proc:chemicals_nes": D(
        "Making chemicals not separately printed: residual inorganic and organic salts and compounds such as prussiates, caustic potash and boiler compositions.",
        "A residual heading of the 1907 census, with no single method. Includes caustic potash, prussiates, boiler compositions and disincrustants.",
        "Not a sorting of any named chemical already given its own id (proc:sulphuric_acid_making, proc:nitric_acid_making, proc:borax_refining, proc:fine_chemicals, proc:alum_making, proc:iodine_making, proc:saltpetre_conversion). Not alkali manufacture (proc:alkali_making). Not arsenic refining from ore (proc:arsenic_refining).",
        "chemicals not otherwise enumerated"),
    "proc:rosin_distilling": D(
        "Dry distillation of rosin in iron stills to make rosin spirit, rosin oils and pitch.",
        "Includes distilling rosin, separating the light rosin spirit from the heavier rosin oils, refining the oils for lubricating greases, printing ink and paint, and running off the pitch.",
        "Not turpentine distilling, which leaves rosin as its residue (proc:turpentine_making). Not tar distilling (proc:tar_distilling) or wood distilling (proc:wood_distilling). Not lubricant blending (proc:lubricant_making), which buys rosin oil."),
    "proc:turpentine_making": D(
        "Making oil of turpentine by distilling pine resin with water, with rosin as the residue.",
        "Includes distilling imported crude turpentine in copper stills, with rosin as the residue, and turpentine substitutes such as petroleum spirit and white spirit. Crude turpentine was distilled in Britain early in the period; later, spirits of turpentine and rosin came ready distilled from America and France.",
        "Not rosin distilling (proc:rosin_distilling). Not essential oil distilling of flowers and spices (proc:essential_oil_distilling). Not varnish making (proc:varnish_making) or paint mixing (proc:paint_colour), which use turpentine. Not wood distilling (proc:wood_distilling). Not tar distilling (proc:tar_distilling).",
        "turpentine distiller; spirits of turpentine"),
    "mat:stearic_acid": D(
        "The solid fatty acids, chiefly stearic and palmitic, made from tallow, palm oil and other fats by saponification or distillation and sold as stearine for candles.",
        "Includes candle stearine, stearic acid and palm wax, and the distilled fatty acids recovered from cotton-oil foots and other greases, pressed free of the liquid oleine.",
        "Not pressed glyceride stearines for margarine and cooking fat (mat:stearine). Not the liquid acid pressed out (mat:oleine). Not stearine pitch (mat:stearine_pitch). Not candles (mat:candles) or paraffin wax (mat:paraffin_wax).",
        "stearic acid; palm wax"),
    "mat:stearine": D(
        "The solid part of tallow or vegetable fats separated by cooling and pressing, still a neutral fat, used for margarine, cooking fats and candles.",
        "Includes tallow stearine (beef stearine), cocoa-nut and palm-kernel stearines and cotton-oil stearine: the solid pressed cake left after the liquid part is drawn off.",
        "Not candle stearine made of fatty acids (mat:stearic_acid). Not the liquid parts pressed out, oleine (mat:oleine) or oleo oil (mat:oleo_margarine_or_oleo_oil). Not raw tallow (mat:tallow). Not stearine pitch (mat:stearine_pitch).",
        "stearin; tallow stearine; beef stearine; cocoa stearine"),
    "mat:invert_sugar": D(
        "Cane or beet sugar split by acid into a syrup or solid of dextrose and laevulose, sold to brewers as brewing sugar.",
        "Includes commercial invert sugar and brewers' invert made by hydrolysing raw cane sugar, used in brewing and confectionery.",
        "Not glucose made from starch (mat:glucose). Not raw or refined sugar (mat:raw_sugar, mat:refined_sugar) or treacle (mat:molasses). Not the making (proc:invert_sugar_making)."),
    "mat:glucose": D(
        "The sweet syrup or solid sugar made from starch by acid action, used by brewers, confectioners, vinegar makers and others.",
        "Includes starch syrups, glucose syrup, solid glucose and commercial dextrose, made chiefly from maize, rice or potato starch.",
        "Not invert sugar made from cane sugar (mat:invert_sugar). Not cane sugar, raw or refined (mat:raw_sugar, mat:refined_sugar), or treacle (mat:molasses). Not starch (mat:starch) or dextrine (mat:dextrine). Not the making (proc:glucose_making).",
        "grape sugar; starch sugar; starch syrup; dextrose; saccharum; brewing sugar"),
    "mat:coal_tar_naphtha": D(
        "The light solvent oil distilled from coal tar and rectified, used to dissolve india-rubber, gums and resins.",
        "Includes crude and solvent naphtha from gasworks and tar-works tar, and the coal naphtha printed as coal oil early in the period.",
        "Not benzol (mat:benzol), the purer fraction. Not shale or wood naphtha (mat:shale_naphtha, mat:wood_naphtha). Not coal tar itself (mat:coal_tar).",
        "coal naphtha; solvent naphtha"),
    "mat:shale_naphtha": D(
        "The light spirit distilled from the crude oil of Scottish oil shale, used as a solvent and for degreasing.",
        "Includes shale naphtha and light spirit from the paraffin oil works of the Lothians.",
        "Not coal-tar naphtha (mat:coal_tar_naphtha). Not burning or lubricating oils (mat:lubricating_oils). Not paraffin wax (mat:paraffin_wax)."),
    "mat:wood_naphtha": D(
        "Crude methyl alcohol from the distillation of wood, used to make spirit undrinkable and as a solvent.",
        "Includes wood spirit, pyroxylic spirit and methyl alcohol as sold to methylators and varnish makers.",
        "Not coal-tar or shale naphtha (mat:coal_tar_naphtha, mat:shale_naphtha). Not acetic acid (mat:acetic_acid) or tar (mat:tar) from the same stills. Not methylated spirit (mat:methylated_spirit).",
        "wood spirit"),
    "mat:naphtha": D(
        "A light volatile solvent spirit printed as naphtha without saying whether it came from coal tar, shale, wood or petroleum.",
        "Used for passages that print only naphtha: the solvent for rubber, gums and resins and for degreasing.",
        "Not coal-tar, shale or wood naphtha where the source says which (mat:coal_tar_naphtha, mat:shale_naphtha, mat:wood_naphtha). Not benzol (mat:benzol), mineral lubricating oils (mat:lubricating_oils) or turpentine (mat:turpentine_oil).",
        "crude naphtha"),
    "mat:fireclay": D(
        "Refractory clay, mostly from beneath coal seams, that stands great heat; used for firebricks, crucibles, glass-house pots, gas retorts and sanitary ware.",
        "Includes Stourbridge, Stannington and Burton-on-Trent clays, siliceous fireclays, and coal-measure shales ground for fireclay goods.",
        "Not ball clay or pipe clay (mat:ball_clay). Not china clay (mat:china_clay). Not brick clay (mat:clay).",
        "fire clay"),
    "mat:ball_clay": D(
        "Fine, plastic, light-burning clay from Dorset and Devon, used in earthenware and for tobacco pipes as pipe clay.",
        "Includes Poole and Wareham clays and the Devon clays shipped to the Staffordshire and Scottish potteries, and pipe clay for tobacco pipes, whitening and resist pastes.",
        "Not china clay (mat:china_clay), the kaolin of Cornwall. Not fireclay (mat:fireclay). Not brick clay (mat:clay).",
        "pipe clay; potters clay"),
    "mat:clay": D(
        "Common plastic clay dug for bricks, tiles and coarse ware, and clay of a kind the source does not state.",
        "Includes brick clay and earth, coal-measure clays, red clays and marls, loam and plastic clay as dug, whether or not weathered or ground.",
        "Not fireclay (mat:fireclay) or ball and pipe clay (mat:ball_clay) where the source names them. Not china clay (mat:china_clay). Not fullers earth (mat:fullers_earth). Not finished bricks or earthenware (mat:china_earthenware). Not alluvial mud for cement (mat:thames_mud). Not clay digging (proc:clay_shale_digging).",
        "brick earth; plastic clay; loam; marl"),
    "mat:methylated_spirit": D(
        "Spirit of wine mixed with about a tenth of wood naphtha, sold free of duty for use in manufactures.",
        "Includes methylated spirit and methylated finish, allowed from 1855 and later with mineral naphtha added; the solvent for varnishes, polishes and shellac, and a fuel.",
        "Not plain or potable spirit (mat:spirits). Not wood naphtha alone (mat:wood_naphtha). Not the mixing (proc:spirit_methylating).",
        "methylated spirits"),
    "mat:spun_silk_yarn": D(
        "Yarn spun from waste silk and noils by dressing, carding and drawing, as distinct from silk thrown from reeled filament.",
        "Includes spun silk and carded spun silk, used for velvets, plush, sewing silk and mixed fabrics.",
        "Not thrown silk (mat:thrown_silk). Not waste silk (mat:waste_silk) or silk noils (mat:silk_noils), its raw materials.",
        "spun silk"),
    "mat:thrown_silk": D(
        "Raw silk twisted into singles, tram and organzine by the throwster.",
        "Includes tram for weft and organzine for warp, used for weaving, lace, hosiery and elastic web.",
        "Not spun silk yarn made from waste (mat:spun_silk_yarn). Not raw silk (mat:raw_silk) or waste silk (mat:waste_silk). Not cotton or linen yarn (mat:cotton_yarn, mat:linen_yarn). Not silk cloth.",
        "tram; organzine; silk thread; silk yarn; silk warp"),
    "mat:curled_hair": D(
        "Short horse, cow and hog hair spun into ropes, boiled and dried so that it springs into curls, used for stuffing.",
        "Includes curled hair for stuffing furniture, mattresses and carriage seats.",
        "Not long hair for weaving or brushes (mat:horse_hair). Not kapok (mat:kapok) or flock (proc:flock_making). Not the curling (proc:horsehair_dressing)."),
    "mat:horse_hair": D(
        "Hair of the horse's mane and tail, cleaned and sorted, for hair-cloth, brushes, lines and the curler.",
        "Includes long tail hair for weaving, short hair before curling, and cow and hog hair mixed in.",
        "Not curled hair for stuffing (mat:curled_hair). Not bristles (mat:bristles) or mohair (mat:mohair_alpaca). Not the dressing (proc:horsehair_dressing) or hair-cloth weaving (proc:hair_seating_weaving).",
        "horse's hair; cleaned hair; dressed hair"),
    "mat:junk": D(
        "Old condemned rope and cordage, sold by weight for picking into oakum or for paper making.",
        "Includes old ropes bought by brown-paper makers and oakum pickers.",
        "Not picked oakum (mat:oakum). Not new cordage (mat:cordage) or hemp (mat:hemp). Not rags (mat:rags).",
        "old ropes; old cordage"),
    "mat:junk_and_oakum": D(
        "The customs heading for old rope and oakum together, kept for the crosswalk.",
        "Use only where a source prints junk and oakum together.",
        "Not junk (mat:junk) or oakum (mat:oakum) where the source names one. Not rags (mat:rags)."),
    "mat:rosin_oil": D(
        "The heavy oils got by dry distillation of rosin, used in lubricating greases, printing ink and paint.",
        "Includes rosin oils of several grades and rosin spirit, the light first runnings.",
        "Not rosin (mat:rosin). Not oil of turpentine (mat:turpentine_oil). Not mineral lubricating oils (mat:lubricating_oils)."),
}
SUBS = [  # (concept, column, old, new): sentence repoints in other concepts' notes
    ("proc:gunpowder", "exclusion_note", "saltpetre making from nitrate of soda (proc:chemicals_nes)", "saltpetre conversion from nitrate of soda (proc:saltpetre_conversion)"),
    ("proc:kelp_burning", "exclusion_note", "Not iodine extraction (proc:chemicals_nes).", "Not iodine extraction (proc:iodine_making)."),
    ("proc:nitric_acid_making", "exclusion_note", "Not saltpetre refining (proc:chemicals_nes).", "Not saltpetre making (proc:saltpetre_conversion, proc:gunpowder)."),
    ("proc:electroplating", "exclusion_note", "Not stereotyping and electrotyping for printing (proc:stereotyping_electrotyping), though the bath is the same.", "Not electrotyping (proc:electrotyping), though the bath is the same."),
    ("proc:dyeing", "exclusion_note", "(proc:dyestuff_making, proc:dyewood_extract_making)", "(proc:dyestuff_making, proc:dyewood_extract_making, proc:lichen_dye_making)"),
    ("proc:spirit_methylating", "alt_labels", "methylated spirit", ""),
    ("mat:spirits", "exclusion_note", "Not methylated spirit as a separate product (proc:spirit_methylating).", "Not methylated spirit (mat:methylated_spirit)."),
    ("mat:rags", "exclusion_note", "(mat:junk_and_oakum)", "(mat:junk)"),
    ("mat:cordage", "exclusion_note", "(mat:oakum, mat:junk_and_oakum)", "(mat:oakum, mat:junk)"),
    ("mat:oakum", "exclusion_note", "Not junk (mat:junk_and_oakum)", "Not junk (mat:junk)"),
    ("mat:turpentine_oil", "exclusion_note", "coal-tar naphtha (mat:naphtha)", "coal-tar naphtha (mat:coal_tar_naphtha)"),
    ("mat:benzol", "exclusion_note", "Not naphtha (mat:naphtha)", "Not naphtha (mat:coal_tar_naphtha, mat:naphtha)"),
    ("mat:china_clay", "exclusion_note", "Not common clay (mat:clay), ball clay or fireclay,", "Not common clay (mat:clay), ball clay (mat:ball_clay) or fireclay (mat:fireclay),"),
    ("mat:raw_silk", "exclusion_note", "thrown or spun silk (mat:thrown_silk)", "thrown or spun silk (mat:thrown_silk, mat:spun_silk_yarn)"),
    ("mat:waste_silk", "exclusion_note", "thrown silk (mat:thrown_silk)", "thrown silk (mat:thrown_silk), spun silk yarn made from it (mat:spun_silk_yarn)"),
    ("mat:cottonseed_oil", "exclusion_note", "(mat:stearine, mat:stearine_pitch)", "(mat:stearic_acid, mat:stearine_pitch)"),
    ("mat:candles", "exclusion_note", "(mat:stearine, mat:tallow,", "(mat:stearic_acid, mat:stearine, mat:tallow,"),
    ("mat:oleine", "exclusion_note", "Not the solid stearine pressed with it (mat:stearine).", "Not the solid candle stearine pressed from it (mat:stearic_acid)."),
    ("mat:stearine_pitch", "exclusion_note", "Not stearine (mat:stearine).", "Not the distilled fatty acids (mat:stearic_acid) or pressed stearine (mat:stearine)."),
    ("mat:steel_ingots_bars", "exclusion_note", "(mat:steel_ingots), if these are treated as separate.", "(mat:steel_ingots)."),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--after-grading", action="store_true", help="also apply the held-out links' changes")
    a = ap.parse_args()
    held = {x if isinstance(x, str) else x.get("link_id")
            for x in json.load(open(ONT / "benchmark" / "holdout_v1.json"))["held_out_links"]}
    touched = set(MOVE) | set(SWAP) | set(WITHDRAW) | {v[0] for v in NEW.values()}
    assert not (touched & held), f"held-out links outside HELD: {sorted(touched & held)}"
    assert set(HELD) <= held, f"HELD lists links not held out: {sorted(set(HELD) - held)}"

    # processes and placements
    procs = rd(CUR / "curated_v5_processes.tsv"); pcols = list(procs[0].keys())
    have = {p["process_id"] for p in procs}
    for pid, (label, home, dev, devb, frm, _) in PROCS.items():
        if pid not in have:
            procs.append({c: "" for c in pcols} | {
                "process_id": pid, "process_label": label, "home_trade_id": home, "production_function": "processing",
                "function_basis": "proposed; to check", "historical_development": dev, "development_basis": devb,
                "split_from": frm, "note": f"{TAG} split from {frm} by raw material."})
    for p in procs:
        if p["process_id"] in RELABEL_PROC:
            p["process_label"] = RELABEL_PROC[p["process_id"]]
    wr(CUR / "curated_v5_processes.tsv", procs, pcols)

    pt = rd(CUR / "curated_v5_process_trades.tsv"); tcols = list(pt[0].keys())
    placed = {(r["trade_id"], r["process_id"]) for r in pt}
    for pid, (_, home, _, _, _, like) in PROCS.items():
        if (home, pid) not in placed:
            src = next(r for r in pt if r["process_id"] == like and r["trade_id"] == home)
            pt.append(src | {"process_id": pid, "note": f"{TAG} placed as {like}, from which it was split."})
    wr(CUR / "curated_v5_process_trades.tsv", pt, tcols)

    # materials and crosswalk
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

    # links
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys())
    by = {l["link_id"]: l for l in links}
    note = lambda l, s: l["notes"] if s in l["notes"] else f"{l['notes']} {s}".strip()
    for lid, (pid, trade, why) in MOVE.items():
        l = by[lid]
        if l["process_id"] != pid:
            l["notes"] = note(l, f"{TAG} moved from {l['process_id']} to {pid}: {why}.")
            l["process_id"] = pid
            if trade:
                l["trade_id"] = trade

    def swap(l, pairs, why):
        ms = [m.strip() for m in l["material_ids"].split(";") if m.strip()]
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

    wd = rd(CUR / "curated_v5_withdrawn_links.tsv"); wcols = list(wd[0].keys())
    for lid, why in WITHDRAW.items():
        if lid in by:
            wd.append({c: "" for c in wcols} | {k: v for k, v in by[lid].items() if k in wcols}
                      | {"link_id": lid, "withdrawn_on": DAY, "reason": why})
    links = [l for l in links if l["link_id"] not in WITHDRAW]
    wr(CUR / "curated_v5_withdrawn_links.tsv", wd, wcols)

    for nid, (src, pid, trade, direction, mid, label, yk) in NEW.items():
        if nid in by:
            continue
        s = by[src]
        links.append(s | {"link_id": nid, "process_id": pid, "trade_id": trade or s["trade_id"],
                          "direction": direction, "relation": "yields" if direction == "output" else "transforms",
                          "yield_kind": yk if direction == "output" else "", "role_basis": "",
                          "material_ids": mid, "material_label": label, "practice": "", "mix_varies": "",
                          "placement_basis": f"splits {DAY}: output read from the quote of {src}",
                          "notes": f"{TAG} added from the quote of {src}.", "v4_process_id": ""})
    wr(CUR / "curated_v5_links.tsv", links, cols)

    # definitions
    defs = rd(CUR / "curated_v5_definitions.tsv"); dcols = list(defs[0].keys())
    dby = {d["concept_id"]: d for d in defs}
    for cid, d in DEFS.items():
        if cid not in dby:
            dby[cid] = {c: "" for c in dcols} | {"concept_id": cid}
            defs.append(dby[cid])
        dby[cid].update(d)
        dby[cid]["definition_basis"] = BASIS
    for cid, col, old, new in SUBS:
        v = dby[cid][col]
        if old in v:
            if col == "alt_labels":
                v = "; ".join(x for x in (s.strip() for s in v.split(";")) if x and x != old)
            else:
                v = v.replace(old, new)
            dby[cid][col] = v
    wr(CUR / "curated_v5_definitions.tsv", defs, dcols)

    print(f"processes {len(procs)}; materials {len(mats)}; links {len(links)}; withdrawn {len(wd)}; "
          f"definitions {len(defs)}; held-out changes {'applied' if a.after_grading else 'queued'}: {len(HELD)}")


if __name__ == "__main__":
    main()
