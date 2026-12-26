"""Materials that a link's own quote names but that were never linked to the process (2026-12-26). Idempotent.

usage: python3 industry_ontology/migration/same_quote_links.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)

Lead: butter, named in Ure-Hunt's fur-dressing passage (R0787) and linked nowhere. Every quote was scanned for the names of
materials and of CUST 4 headings without a material; Claude read the candidates and kept those below. Each new link takes
its passage, citation and place from the link it comes from (`FROM`); no new source was opened.
Grade: B only where the quote itself says British practice ("in this country"), otherwise T.
Left out: s1797, whose links all come from one frozen claims file; names that are not the material (essence of lemons for
lemons, petroleum spirit for petroleum, orange peel for candied peel); feathers for brushes, which have no clear heading.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON = "same_quote_20261226", "2026-12-26"
T, A = "transforms", "uses_as_auxiliary"
# id: label, family, definition, scope, exclusion, alt labels, [(concept, relation, heading)]
NEW = {
    "ultramarine": ("Ultramarine", "dyestuffs_pigments", "A blue pigment, first ground from lapis lazuli and later made by heating clay, soda and sulphur.",
                    "Natural and artificial ultramarine.", "Not Prussian blue or cobalt blue.", "", [("0564", "same_goods", "Ultramarine")]),
    "potatoes": ("Potatoes", "foods", "The tuber of Solanum tuberosum, used as food and as a material of spirit and starch.",
                 "Fresh potatoes.", "Not potato flour or farina (mat:starch).", "", [("0040", "same_goods", "Potatoes")]),
    "angelica_root": ("Angelica root", "spices_aromatics", "The aromatic root of Angelica archangelica, used to flavour gin and cordials.",
                      "The dried root.", "Not the candied stem.", "angelica", [("led_angelica", "same_goods", "Angelica")]),
    "orris_root": ("Orris root", "spices_aromatics", "The dried violet-scented root-stock of Iris florentina and its kin, used in spirits and perfumery.",
                   "Whole or powdered root.", "Not calamus root (mat:calamus_root), from another plant.", "orrice root; iris root", [("led_orrice_root", "same_goods", "Orrice Root")]),
    "calamus_root": ("Calamus root", "spices_aromatics", "The aromatic root-stock of the sweet flag, Acorus calamus, used to flavour gin.",
                     "The dried root.", "Not orris root (mat:orris_root), from another plant.", "calamus aromaticus; sweet flag root", [("led_calamus_aromaticus", "same_goods", "Calamus Aromaticus")]),
    "sago": ("Sago", "starch_grain", "Starch from the pith of the sago palm, used as food, for size and as a material of glucose.",
             "Pearl sago, sago meal and sago flour.", "Not tapioca. Not other starches (mat:starch).", "sago flour; sago meal",
             [("0699", "same_goods", "Sago"), ("1223", "same_goods", "Sago Sago Meal and Flour"), ("1093", "same_goods", "Sago and Sago Flour")]),
    "cow_hair": ("Cow and ox hair", "animal_fibres_hair", "Hair of cattle removed from hides by the tanner or imported, used to bind loam and plaster and for felt.",
                 "Cow, ox and bull hair.", "Not horse hair (mat:horse_hair).", "cattle hair", [("0338", "same_goods", "Cow Ox Bull or Elk Hair")]),
    "felspar": ("Felspar", "minerals_clays", "A mineral silicate of alumina and potash or soda, the fusible part of porcelain bodies and glazes.",
                "Ground and lump felspar.", "Not Cornish stone (mat:cornish_stone).", "feldspar", [("1402", "same_goods", "Felspar")]),
    "deer_skins": ("Deer and elk skins", "hides_skins", "Skins of deer and elk, dressed for gloves and other soft leather.",
                   "Undressed deer, doe and elk skins.", "Not chamois or kid skins (mat:kid_skins).", "buck skins; doe skins; elk skins",
                   [("0214", "same_goods", "Skins Furs Pelts Deer"), ("0703", "same_goods", "Skins Furs and Pelts Deer Undressed"), ("0646", "narrower", "Skins Elk")]),
    "gutta_percha": ("Gutta-percha", "latexes", "The coagulated latex of Palaquium trees of the Malay archipelago, the insulator of submarine cables.",
                     "Raw and cleaned gutta-percha.", "Not caoutchouc (mat:caoutchouc). Not balata.", "gutta percha", [("0696", "same_goods", "Gutta Percha")]),
}
# headings of goods that an existing material already covers by its definition: (material, concept, relation, heading)
COVERED = [("spices_nutmegs", "0980", "narrower", "Mace"), ("cochineal", "doc_carmine", "narrower", "Carmine"),
           ("starch", "1778", "narrower", "Potato Flour"), ("starch", "1572", "joint_heading", "Starch and Farina")]
# link the passage comes from, relation, [(material, as printed)], grade
FROM = [
    ("R0037", T, [("angelica_root", "Angelica root"), ("calamus_root", "calamus root"), ("orris_root", "orris root")], "T"),
    ("R0054", T, [("ginger", "race ginger")], "T"),
    ("R0068", T, [("sago", "sago")], "B"),
    ("R0080", T, [("cardamom", "cardamoms"), ("spices_nutmegs", "nutmeg")], "T"),
    ("R0082", T, [("arrowroot", "arrowroot"), ("starch", "potato flour")], "T"),
    ("R0165", T, [("camphor_refined", "camphor")], "T"),
    ("R0455", A, [("clay", "clay"), ("wood_charcoal", "powdered charcoal"), ("cow_hair", "cow-hair")], "T"),
    ("R0644", T, [("cornish_stone", "Cornish stone")], "T"),
    ("R0655", T, [("felspar", "felspar")], "T"),
    ("R0658", T, [("felspar", "felspar"), ("lime", "lime"), ("gypsum", "gypsum")], "T"),
    ("R0660", T, [("cornish_stone", "Cornish stone"), ("flints", "flint")], "T"),
    ("R0727", A, [("salt", "salt"), ("alum", "alum")], "T"),
    ("R0768", A, [("sandarac", "sandarach"), ("gum_mastic", "mastic")], "T"),
    ("R0774", A, [("rosin", "rosin")], "T"),
    ("R0787", A, [("butter", "unsalted butter")], "T"),
    ("R0803", T, [("deer_skins", "doe, elk")], "T"),
    ("R0887", T, [("antimony", "antimony")], "T"),
    ("R0889", T, [("antimony", "antimony")], "B"),
    ("R0973", T, [("rice", "rice flour")], "T"),
    ("R0983", T, [("copperas", "sulphate of iron")], "T"),
    ("R1065", A, [("eggs", "whites of 10 eggs")], "T"),
    ("R1085", T, [("raisins", "crushed raisins")], "T"),
    ("R1245", T, [("blue_vitriol", "sulphate of copper")], "T"),
    ("R1303", T, [("pimento", "bruised pimento")], "T"),
    ("R1443", T, [("antimony_ore", "grey antimony sulphide"), ("wood_charcoal", "charcoal")], "T"),
    ("R1444", T, [("manganese_ore", "manganese peroxide")], "T"),
    ("R1543", T, [("potatoes", "potatoes"), ("currants", "currants")], "T"),
    ("R1601", T, [("spices_nutmegs", "pounded mace")], "T"),
    ("R1613", T, [("caraway_seeds", "caraway seeds"), ("angelica_root", "angelica root"), ("orris_root", "iris root")], "T"),
    ("R1965", T, [("vermillion", "vermilion"), ("ultramarine", "ultramarine blue")], "T"),
    ("R2089", T, [("boracic_acid", "boracic acid")], "T"),
    ("R2188", A, [("orpiment", "realgar (red sulphide of arsenic)")], "T"),
    ("R2224", T, [("blue_vitriol", "sulphate of copper")], "T"),
    ("R2226", T, [("blue_vitriol", "copper sulphate"), ("cochineal", "carmine")], "T"),
    ("R2593", A, [("shellac", "seed-lac"), ("spirits", "spirit")], "T"),
    ("R2601", T, [("whale_fins", "whalebone"), ("caoutchouc", "rubber"), ("coir_fibre", "coir")], "T"),
    ("R2603", A, [("methylated_spirit", "methylated spirit")], "T"),
    ("R2604", T, [("gutta_percha", "gutta-percha"), ("rosin", "rosin")], "T"),
    ("R2660", T, [("deer_skins", "deer")], "T"),
    ("R2666", T, [("manganese_ore", "manganese dioxide"), ("sulphate_of_zinc", "zinc sulphate")], "T"),
]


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
                                      note="Added because a quote already in the ontology names it (2026-12-26)."))
        rows["definitions"].append(dict(concept_id=mid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt,
                                        hidden_labels="", definition_basis="proposed (knowledge)"))
        rows["material_commodity_crosswalk"] += [dict(material_id=mid, concept_id="htc:" + c, relation=r, basis=f'heading "{h}"')
                                                 for c, r, h in heads]
    cw = rows["material_commodity_crosswalk"]
    pairs = {(r["material_id"], r["concept_id"]) for r in cw}
    cw += [dict(material_id="mat:" + m, concept_id="htc:" + c, relation=r, basis=f'heading "{h}"')
           for m, c, r, h in COVERED if ("mat:" + m, "htc:" + c) not in pairs]
    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    links, revs = rows["links"], rows["link_reviews"]
    byid = {l["link_id"]: l for l in links}
    held = set(json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"])
    reserved = {(byid[i]["process_id"], m) for i in held if i in byid for m in byid[i]["material_ids"].split("; ")}
    tag = f"reading pass {ROUND}, from "
    done = {l["placement_basis"] for l in links}
    linked = {(l["process_id"], l["slice"], m) for l in links for m in l["material_ids"].split("; ")}
    n = max(int(l["link_id"][1:]) for l in links + read(CUR / "curated_v5_withdrawn_links.tsv")[1] if l["link_id"][0] == "R")
    added = skipped = left_out = 0
    for src, rel, mats, grade in FROM:
        s = byid[src]
        assert src not in held and s["slice"] != "s1797" and s["direction"] == "input", src
        for m, printed in mats:
            mid = "mat:" + m
            assert mid in label and all(p.strip() in s["quote"] for p in printed.split(",")), (src, m, printed)
            if f"{tag}{src}, {m}" in done:
                continue
            if (s["process_id"], mid) in reserved:
                left_out += 1
                continue
            if (s["process_id"], s["slice"], mid) in linked:
                skipped += 1
                print("already linked", src, m)
                continue
            n, added = n + 1, added + 1
            row = dict.fromkeys(tabs["links"][0], "")
            row.update({k: s[k] for k in ("process_id", "trade_id", "slice", "source_year", "source_citation", "quote", "evidence_kind",
                                          "quote_checked", "place_scope", "year_scope", "practice")})
            pointer = [x for x in s["notes"].split("Earlier printing: ")[1:2]]
            row.update(link_id=f"R{n}", direction="input", relation=rel, material_ids=mid, material_label=label[mid],
                       placement_basis=f"{tag}{src}, {m}",
                       notes=" ".join([f"Printed as: {printed}. Same passage as {src}."] + ["Earlier printing: " + p for p in pointer]))
            links.append(row)
            linked.add((s["process_id"], s["slice"], mid))
            revs.append(dict(link_id=f"R{n}", process_id=s["process_id"], review_round=ROUND, reviewer="Claude (claude-opus-5-6)",
                             reviewed_on=ON, grade=grade, finding="British practice in the passage" if grade == "B"
                             else "describes the technique; no British place for this step", action="", method="model_reviewed",
                             target_version=f"R{n}; R{n}__q1"))
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added, {skipped} already linked, {left_out} left out")


if __name__ == "__main__":
    main()
