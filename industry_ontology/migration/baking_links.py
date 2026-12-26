"""Biscuit and cake ingredients from three baking manuals (2026-12-26). Idempotent.

usage: python3 industry_ontology/migration/baking_links.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)

Claims: inputs/baking_claims_20261226.tsv, one row per material and passage, chosen and read by Claude in the Internet
Archive page text of Read 1855 (s1840), Wells 1896 (s1890) and Kirkland [1911] (s1907). Quotes keep the OCR as it is:
fractions are often misread, and no quantity is recorded. The Kirkland volumes carry no date; 1911 is the holding
library's. Wells reprints some recipes of Read's, so his quotes were compared with Read's text and copied ones left out.
Recipes of the trade, but a recipe names no place: grade T, except where the paragraph places the sale in London (B).
Role rule as in eb1911_links.py: what stays in the biscuit is transformed, raising salts and acids included; yeast and
carbonate of ammonia, which bakes off, are auxiliaries.
Lead: a gap in the ontology (biscuit making had flour, sugar and almonds, and no butter, eggs, milk or fruit).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON = "baking_20261226", "2026-12-26"
PROC, TRADE = "proc:biscuit_cake_making", "trade:bread_and_biscuit"
BASIS = "proposed (knowledge); Read 1855; Wells 1896; Kirkland [1911]"
# id: label, family, definition, scope, exclusion, alt labels, [(concept, relation, heading)]
NEW = {
    "butter": ("Butter", "foods", "The fat of milk, churned from cream and usually salted, used in baking and as food.",
               "Fresh and salt butter as bought by bakers.", "Not margarine or butterine (mat:margarine). Not the making (proc:butter_making).",
               "", [("0002", "same_goods", "Butter")]),
    "eggs": ("Eggs", "foods", "Hens' eggs in the shell, broken by the baker and used whole or as separate yolks and whites.",
             "Eggs in the shell, including imported eggs.", "Not egg yolks (mat:egg_yolks) or albumen (mat:albumen) bought separately.",
             "", [("0014", "same_goods", "Eggs"), ("0042", "same_goods", "Eggs in Shell")]),
    "currants": ("Currants", "foods", "The small dried seedless grape of Greece, used in cakes, buns and puddings.",
                 "Dried currants of the grocer and baker.", "Not raisins or sultanas (mat:raisins). Not the fresh black, red or white currant.",
                 "zante currants", [("0377", "same_goods", "Currants"), ("0797", "same_goods", "Currants Dried")]),
    "raisins": ("Raisins", "foods", "Dried grapes larger than the currant, including the seedless sultana.",
                "Raisins of all sorts, and sultanas.", "Not currants (mat:currants).", "sultanas; sultana raisins",
                [("0178", "same_goods", "Raisins")]),
    "ginger": ("Ginger", "spices_aromatics", "The dried root-stock of Zingiber officinale, ground as a spice for gingerbread and biscuits.",
               "Dried ginger, whole or ground.", "Not ginger preserved in syrup.", "ground ginger",
               [("0671", "same_goods", "Ginger Spice"), ("0591", "narrower", "Ginger Raw"), ("1829", "narrower", "Ginger Dry")]),
    "caraway_seeds": ("Caraway seeds", "spices_aromatics", "The aromatic fruits of Carum carvi, used whole or ground in seed cakes and biscuits.",
                      "Whole and ground seed.", "Not coriander (mat:coriander) or aniseed (mat:aniseed). Not the oil distilled from them.",
                      "caraways; carraway seeds", [("1385", "same_goods", "Seeds Carraway")]),
    "pimento": ("Pimento (allspice)", "spices_aromatics", "The dried berry of Pimenta dioica, grown chiefly in Jamaica, ground as a spice.",
                "Whole and ground berries.", "Not pepper. Not mixed spice.", "allspice; jamaica pepper",
                [("1001", "same_goods", "Pimento"), ("1437", "same_goods", "Spices Pimento")]),
    "coconut": ("Coconut", "foods", "The kernel of the coconut, grated, shredded or dried for cakes and confectionery.",
                "Fresh grated kernel and desiccated coconut.",
                "Not coconut oil (mat:coconut_oil). Not coir (mat:coir_fibre). Not cocoa (mat:cocoa), often printed cocoa where coconut is meant.",
                "cocoanut; desiccated coconut", [("0843", "same_goods", "Cocoa nuts")]),
    "arrowroot": ("Arrowroot", "starch_grain", "The starch of the rhizome of Maranta arundinacea and similar plants, used in biscuits and invalid foods.",
                  "Arrowroot as sold by the grocer.", "Not other starches (mat:starch).", "", [("0451", "same_goods", "Arrowroot")]),
    "candied_citrus_peel": ("Citron, orange and lemon peel, preserved", "foods",
                            "The peel of citrons, oranges and lemons preserved in sugar, cut up for cakes and gingerbread.",
                            "Citron, orange and lemon peel, separate or mixed.",
                            "Not the fresh fruit (mat:lemons_oranges). Not the preserving (proc:jam_fruit_preserving).",
                            "mixed peel; citron peel",
                            [("0755", "aggregate", "Succades including all Fruits and Vegetables preserved in Sugar"), ("0464", "aggregate", "Succades")]),
    "lemons_oranges": ("Lemons and oranges", "foods", "Fresh lemons and oranges, whose rind and juice flavour cakes and biscuits.",
                       "The fresh fruit, and rind grated or juice pressed by the user.",
                       "Not lemon juice as an article of trade (mat:lime_juice). Not preserved peel (mat:candied_citrus_peel). Not essence of lemon.",
                       "lemons; oranges", [("0385", "same_goods", "Lemons and Oranges"), ("1553", "narrower", "Lemons"), ("0659", "narrower", "Oranges")]),
    "carbonate_of_ammonia": ("Carbonate of ammonia", "alkali_acid",
                             "A volatile salt of ammonia, used by bakers to raise biscuits and cakes because it turns wholly to gas in the oven.",
                             "Bakers' volatile salt, volatile or 'vol'.", "Not sal ammoniac (mat:sal_ammoniac) or sulphate of ammonia (mat:sulphate_of_ammonia).",
                             "volatile salt; volatile salts", [("led_carbonate_of_ammonia", "same_goods", "Carbonate of Ammonia")]),
    "oatmeal": ("Oatmeal", "starch_grain", "Meal ground from oats, used for oatcakes, parkins and porridge.",
                "Coarse, medium and fine oatmeal.", "Not wheat flour (mat:flour). Not the milling (proc:oatmeal_milling).", "",
                [("0073", "same_goods", "Oatmeal"), ("1121", "joint_heading", "Oatmeal and Groats")]),
}


def main():
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in
            ("materials", "definitions", "material_commodity_crosswalk", "links", "link_reviews")}
    rows = {n: v[1] for n, v in tabs.items()}
    has = {r["material_id"] for r in rows["materials"]}
    for k, (lab, fam, d, sc, ex, alt, heads) in NEW.items():
        mid = "mat:" + k
        if mid in has:
            continue
        rows["materials"].append(dict(material_id=mid, material_label=lab, kind="substance", family=fam,
                                      note="Added from the baking manuals (2026-12-26)."))
        rows["definitions"].append(dict(concept_id=mid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt,
                                        hidden_labels="", definition_basis=BASIS))
        rows["material_commodity_crosswalk"] += [dict(material_id=mid, concept_id="htc:" + c, relation=r, basis=f'heading "{h}"')
                                                 for c, r, h in heads]
    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    links, revs = rows["links"], rows["link_reviews"]
    tag = f"reading pass {ROUND}, claim "
    have = {l["placement_basis"] for l in links}
    n = max(int(l["link_id"][1:]) for l in links + read(CUR / "curated_v5_withdrawn_links.tsv")[1] if l["link_id"][0] == "R")
    added = 0
    for c in read(HERE / "inputs" / "baking_claims_20261226.tsv")[1]:
        if tag + c["claim"] in have:
            continue
        n, added = n + 1, added + 1
        row = dict.fromkeys(tabs["links"][0], "")
        row.update(link_id=f"R{n}", process_id=PROC, trade_id=TRADE, direction="input", relation=c["relation"],
                   material_ids=c["material_id"], material_label=label[c["material_id"]], slice=c["slice"],
                   source_year=c["source_year"], source_citation=c["source_citation"], quote=c["quote"],
                   evidence_kind="works_practice", quote_checked="ocr_exact_baking_20261226", place_scope=c["place_scope"],
                   practice=c["practice"], placement_basis=tag + c["claim"],
                   notes=" ".join(filter(None, [f"Printed as: {c['material_as_printed']}.", c["note"]])))
        links.append(row)
        revs.append(dict(link_id=f"R{n}", process_id=PROC, review_round=ROUND, reviewer="Claude (claude-opus-5-6)", reviewed_on=ON,
                         grade=c["grade"], finding="British practice in the passage" if c["grade"] == "B"
                         else "describes the technique; no British place for this step", action="", method="model_reviewed",
                         target_version=f"R{n}; R{n}__q1"))
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added")


if __name__ == "__main__":
    main()
