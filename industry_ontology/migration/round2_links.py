"""Named links from the review rounds of 16 December 2026, each read again against its quote. Idempotent.

usage: python3 industry_ontology/migration/round2_links.py

Sources: first_review_20261216.md (R0033, E959, R0521, R0359, R0305, R0307, R0171-72, E032, R0872) and the two
round-two reviews, REVIEW_round2_astra.md and REVIEW_round2_astra_independent.md (R1538-42, R2121, R1282, R1299,
R2026, R2347, R1770, R0942, R1105, R1519, R2395, R2399, R1798, R1584-85, R2156, R2168, R1091, R0955/R1939).
Every change appends its reason to the link's notes ("Round-two review (2026-12-16): ...").
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
DATE = "2026-12-16"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
CD_CIT = ("Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), scan p. 435 "
          "[cd6320_1912_final_report_census_of_production_1907]")

MATERIALS = [
    ("mat:bone_ash", "Bone ash (calcined bones in powder)", "substance", "slaughterhouse_residues",
     f"Promoted from the draft ({DATE}): the calcined form that enters bone china, kept apart from raw bones."),
    ("mat:tarred_hemp_yarn", "Tarred hemp yarn", "substance", "raw_fibres",
     f"Promoted from the draft ({DATE}): the immediate form; whether the maker tarred it is a separate claim."),
    ("mat:spent_shale", "Spent shale (retort residue)", "substance", "coal_carbonisation",
     f"Promoted from the draft ({DATE}): the coke-like residue left in shale retorts."),
    ("mat:sandalwood_oil", "Sandalwood oil (santal oil)", "substance", "essential_oils",
     f"Minted {DATE}: the distilled oil the perfumer used, kept apart from the wood."),
    ("mat:nutmeg_and_mace_oils", "Essential oils of nutmeg and mace", "substance", "essential_oils",
     f"Minted {DATE}: the distilled oils the perfumer used, kept apart from the spices."),
    ("mat:weld_extract", "Weld extract (yellow colour)", "substance", "dyestuffs_pigments",
     f"Minted {DATE}: the vegetable extract a colour user bought, kept apart from the plant."),
]

# link id -> (fields to set, reason)
CHANGES = {
    **{i: ({"process_id": ""}, "a list of the materials of UK alcohol making does not say which still used them; "
           "moved to the trade (patent and pot stills both)") for i in ("R1538", "R1539", "R1540", "R1541", "R1542")},
    "R2121": ({"process_id": ""}, "unmalted grain entered \"the distilleries\": the passage does not say pot or patent "
              "still; moved to the trade"),
    "R2347": ({"process_id": ""}, "flour bought to blend with flour milled is a purchase of the milling establishment, "
              "not wheat milling consuming its own product; moved to the trade"),
    "R0872": ({"process_id": ""}, "the department used paper for maps; the passage does not say by which printing "
              "technique; moved to the trade"),
    "R1282": ({"evidence_kind": "foreign_practice", "place_scope": "France and Flanders (hand-scutching)"},
              "the fibre praised is produced \"there\", under the French and Flemish system: foreign practice"),
    "R0942": ({"place_scope": ""}, "the places are where alum shale occurs, not where alum was made (material origin "
              "stays in the notes)"),
    "R1299": ({"process_id": "proc:upholstery", "trade_id": "trade:furniture_house_furnishings_and_upholstery"},
              "the waste is named as stuffing for mattresses, which is its use in upholstery; the passage says nothing "
              "of flock making"),
    "R2026": ({"quote": "Mr. Perkin's process involves the following operations:— 1. 1. Production of benzole from "
                        "coal tar by fractional distillation. 2. 2. Conversion of benzole into nitro-benzole by the "
                        "action of nitric acid."},
              "quote extended to the next operation, where benzole enters the dye works (converted to nitro-benzole)"),
    "R1770": ({"direction": "input", "relation": "uses_as_auxiliary", "yield_kind": "", "role_basis": ""},
              "spent bark is laid in the pit: reuse on the input side, not a yield"),
    "R1105": ({"material_ids": "mat:tarred_hemp_yarn"}, "the cable is covered with hempen yarn, tarred: the immediate "
              "form is tarred yarn, not tar bought by the cable maker"),
    "R1519": ({"material_ids": "mat:weld_extract"}, "paper-hangers used vegetable extracts such as weld's: the "
              "immediate form is the extract, not the plant"),
    "R1798": ({"process_id": "proc:woollen_weaving_milling", "trade_id": "trade:woollen_and_worsted",
               "relation": "uses_as_auxiliary"},
              "fulling with soap belongs to woollen milling, and the soap is washed out, not incorporated"),
    "R1584": ({"process_id": "proc:china_making", "material_ids": "mat:bone_ash"},
              "the porcelain body takes calcined bones in powder (bone ash): an input of china making, not bones "
              "entering grinding"),
    "R1585": ({"process_id": "proc:china_making", "material_ids": "mat:bone_ash"},
              "the porcelain body takes calcined bones in powder (bone ash): an input of china making, not bones "
              "entering grinding"),
    "R2156": ({"material_ids": "mat:spent_shale"}, "the residue left in the retort is compared with gas coke; it is "
              "not coke"),
    "R2168": ({"relation": "uses_as_auxiliary"}, "the glue composition carries the print to the japanned surface; it "
              "does not stay in the ware"),
    "R1091": ({"relation": "transforms"}, "the glue sets the knot in the stock and stays in the brush"),
    "R0955": ({"relation": "uses_as_auxiliary"}, "turpentine thins the medium and speeds drying, then evaporates"),
    "R1939": ({"relation": "uses_as_auxiliary", "year_scope": "text carried over from Thorpe 1893 iii (1893)"},
              "the same sentence as R0955 (Thorpe 1893); turpentine thins the medium and evaporates. Earlier "
              "printing: R0955"),
    "R0033": ({"quote": "Yeast ... | — | 689,000", "source_citation": CD_CIT, "yield_kind": "",
               "material_label": "Yeast (output of the spirit distillers' factories)"},
              "the old quote gave yeast returned by other trades; the distillers' own output statement lists yeast at "
              "£689,000 (the next sentence adds £16,000 from other trades). Rank left open"),
    "E959": ({"process_id": "proc:dyeing"}, "safflower \"cannot be applied to calico in figures\" but dyes pieces: "
             "dyeing, not printing (the limit on figured printing stays in the quote)"),
    "R0521": ({"direction": "input", "relation": "transforms", "yield_kind": "",
               "material_label": "Refined white arsenic (charged to make arsenic glass)"},
              "refined white arsenic is introduced into the pan: an input of the glass-making step, not the output"),
    "R0359": ({"material_ids": "mat:rape_oil", "material_label": "Rape oil (refined with sulphuric acid)"},
              "the oil is refined; the acid, the means of refining, is now its own auxiliary link (E1235)"),
    "R0305": ({"process_id": "proc:coke_making", "trade_id": "trade:coke_works_at_collieries", "direction": "output",
               "relation": "yields", "yield_kind": "by_product", "material_ids": "mat:lamp_black",
               "material_label": "Lampblack from coke-oven flues (inferior)"},
              "lampblack is obtained from coke-oven flues: a by-product of coking, not coke entering lampblack making"),
    "R0307": ({"process_id": "proc:printing_ink", "trade_id": "trade:ink_gum_and_sealing_wax", "direction": "input",
               "relation": "transforms", "yield_kind": "", "material_label": "Lampblack (for printer's ink)"},
              "the passage gives lampblack's use in printer's ink and paints, not its making; lampblack making's 1907 "
              "output stays open"),
    "R0171": ({"material_ids": "mat:sandalwood_oil"}, "the perfumer used santal oil, distilled from the wood"),
    "R0172": ({"material_ids": "mat:nutmeg_and_mace_oils"}, "the perfumer used the essential oils, not the spices"),
    "E032": ({"material_ids": "mat:cotton_seed; mat:rape_seed", "material_label": "Cotton seed, rape seed"},
             "linseed is not in the passage"),
    "R2395": ({}, "the receipts line names sorting, blending and dyeing, which this process covers; scouring itself "
              "is not named"),
    "R2399": ({}, "an estimate of the tops required, not a recorded quantity; it attests the input, not an amount"),
}
NEW = [dict(link_id="E1235", of="R0359", relation="uses_as_auxiliary", material_ids="mat:sulphuric_acid",
            material_label="Sulphuric acid (to refine rape oil)",
            notes=f"Split from R0359 (round-two review, {DATE}): the acid is the means of refining, consumed in the work.")]


def main():
    mats = rd(CUR / "curated_v5_materials.tsv"); have = {m["material_id"] for m in mats}
    for mid, label, kind, fam, note in MATERIALS:
        if mid not in have: mats.append({"material_id": mid, "material_label": label, "kind": kind, "family": fam, "note": note})
    with open(CUR / "curated_v5_materials.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, list(mats[0].keys()), delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(mats)
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys()); L = {l["link_id"]: l for l in links}
    n = 0
    for lid, (fields, why) in CHANGES.items():
        l = L[lid]; tag = f"Round-two review ({DATE}): {why}."
        if tag in l["notes"]: continue
        was = {k: l[k] for k in fields if l[k] != fields[k]}
        l.update(fields)
        if "quote" in was: tag += " Earlier quote: \"" + was.pop("quote")[:120] + "\"."
        if was: tag += " Was: " + "; ".join(f"{k} {v or '(blank)'}" for k, v in was.items()) + "."
        l["notes"] = (l["notes"] + " " + tag).strip(); n += 1
    for new in NEW:
        if new["link_id"] in L: continue
        row = {**L[new["of"]], **{k: v for k, v in new.items() if k != "of"}, "placement_basis": f"round-two review {DATE}"}
        links.append(row)
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    print(f"{n} links changed; {len(links)} links; {len(mats)} materials")


if __name__ == "__main__":
    main()
