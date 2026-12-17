"""Decisions on the 36 material discrepancies of the round-two review (Astra, lod_material_mapping_review.tsv).
Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/round2_materials.py

Each discrepancy is a link whose recorded material and the gazetteer's reading of the printed word point to different
customs concepts. Reading every quote again, most links are right and the crosswalk lacked the narrower, period or
aggregate heading the printed word names; those headings are added to the crosswalk. Seven links name the wrong
material and are corrected, one is withdrawn, and five materials are promoted from the draft (or minted) so that a
link can name a form the passage supports, including "leather" with no form stated. Gazetteer readings that are wrong
(shellac read as Gum Lac; "linseed" or "rape" read as seed when the noun "oils" is shared across a list; "Pig" read
without its parent heading Lead) are recorded in the review table as extraction rules, not changed here.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
REVIEW = Path("/home/jic823/spark-drive-archive/reviews/2026-12-13/industry_ontology/astra_round2_20261216/"
              "lod_material_mapping_review.tsv")
DATE = "2026-12-16"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def wr(p, rows, cols=None):
    cols = cols or list(rows[0].keys())
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)


MATERIALS = [   # (id, label, kind, family, note)
    ("mat:coir_fibre", "Coir fibre (coconut fibre)", "substance", "raw_fibres",
     f"Promoted from the draft ({DATE}): the raw fibre, kept apart from coir cordage and matting (the products)."),
    ("mat:corrosive_sublimate", "Corrosive sublimate (mercuric chloride)", "substance", "alkali_acid",
     f"Promoted from the draft ({DATE}): not calomel (mercurous chloride), a different salt of mercury."),
    ("mat:flint_glass", "Flint glass", "substance", "minerals_clays",
     f"Promoted from the draft ({DATE}): lead crystal glass; as a glaze ingredient it is ground flint glass."),
    ("mat:leather", "Leather (form not stated)", "substance", "hides_skins",
     f"Minted {DATE} for passages that name leather without saying whether it is dressed (round-two review: allow an "
     "unspecified form rather than guess one)."),
    ("mat:beet_sugar", "Beet sugar (refining state not stated)", "substance", "starch_grain",
     f"Promoted from the draft ({DATE}) without its \"(raw)\": a passage that names beet sugar as against cane sugar "
     "gives the plant, not the refining state."),
]
RELABEL = {"mat:myrabolans": ("Myrobalans", "Label spelled as the period sources print it (the customs heading has "
                                            "\"Myrabolans\"; the id keeps that spelling).")}
CROSSWALK = [   # (material, concept, relation, basis)
    ("mat:nitric_acid", "htc:led_aquafortis", "same_goods", 'ledger-tier concept "Aquafortis" (the period name of nitric acid)'),
    ("mat:aloes", "htc:doc_cape_aloes", "narrower", 'document-tier concept "Cape Aloes" (a variety)'),
    ("mat:coir_fibre", "htc:1543", "same_goods", 'heading "Coir Fibre"'),
    ("mat:varnish", "htc:doc_copal_varnish", "narrower", 'document-tier concept "Copal Varnish" (a named varnish)'),
    ("mat:corrosive_sublimate", "htc:doc_corrosive_sublimate", "same_goods", 'document-tier concept "Corrosive Sublimate"'),
    ("mat:flint_glass", "htc:0702", "same_goods", 'heading "Flint Glass"'),
    ("mat:leather", "htc:0106", "same_goods", 'heading "Leather" (no form stated)'),
    ("mat:myrabolans", "htc:doc_myrobalans", "same_goods", 'document-tier concept "Myrobalans" (spelling variant)'),
    ("mat:margarine", "htc:0976", "joint_heading", 'heading "Oleo Margarine or Oleo Oil" (the product and a fat input under one heading)'),
    ("mat:pearl_and_pot_ashes", "htc:0150", "narrower", 'heading "Pearl Ashes" (the purified form)'),
    ("mat:shellac", "htc:0983", "aggregate", 'heading "Gum Lac" (stick, seed and shell lac)'),
    ("mat:mineral_pigment_iron_oxides_ochres_c", "htc:doc_red_ochre", "narrower", 'document-tier concept "Red Ochre"'),
    ("mat:superphosphate", "htc:0854", "aggregate", 'heading "Fertilizers"'),
    ("mat:beet_sugar", "htc:0776", "narrower", 'heading "Sugar Unrefined Beetroot" (the unrefined part)'),
]
LINKS = {   # link: (old material, new material, reason)
    "R1626": ("mat:cordage_and_cables_coir", "mat:coir_fibre", "coir is listed among the raw materials of rope; the fibre, not coir cordage"),
    "R2059": ("mat:calomel", "mat:corrosive_sublimate", "corrosive sublimate is mercuric chloride, not calomel"),
    "R2289": ("mat:calomel", "mat:corrosive_sublimate", "corrosive sublimate is mercuric chloride, not calomel"),
    "R1239": ("mat:glass", "mat:flint_glass", "the glaze takes flint glass, not window, plate or bottle glass"),
    "R2099": ("mat:leather_dressed", "mat:leather", "the passage does not say whether the bellows leather is dressed"),
    "R2101": ("mat:leather_dressed", "mat:leather", "the passage does not say whether the bellows leather is dressed"),
    "R0925": ("mat:refined_sugar", "mat:beet_sugar", "the passage sets beet against cane sugar; it does not give the refining state"),
}
WITHDRAW = {"R1397": "A general definition of weaving (flax, cotton, wool, silk) cannot place cotton yarn in linen weaving "
                     "(round-two review: assignment error)."}
KEEP = {   # links whose material stands, with the reason (for the review table)
    "R1578": "aquafortis is nitric acid; crosswalk gains the ledger concept Aquafortis",
    "R1838": "Cape aloes is a variety of aloes; crosswalk gains Cape Aloes as narrower",
    "R2167": "copal varnish is a varnish; crosswalk gains Copal Varnish as narrower (process is japanned goods)",
    "R1769": "tanning makes leather not yet curried or dressed: undressed leather by definition",
    "R0957": "\"linseed or poppy oil\": the oil, the noun shared across the list",
    "R1712": "\"linseed, poppy, and hempseed oils\": the oil, the noun shared across the list",
    "R1774": "myrobalans and myrabolans are spellings of one material; label respelled, crosswalk gains the document concept",
    "R1427": "the finished product is placed on the market; crosswalk gains the joint heading Oleo Margarine or Oleo Oil",
    "R2159": "pearl ash is the purified form of pot ash; crosswalk gains Pearl Ashes as narrower",
    "R2300": "pearl ash is the purified form of pot ash; crosswalk gains Pearl Ashes as narrower",
    "R2383": "the parent heading of the census table is Lead: pig lead (output rank stays open)",
    "R1482": "\"rape and linseed oils\": the oil, the noun shared across the list",
    "R1711": "\"vegetable and animal oils, as rape\": rape oil",
    "R1440": "red ochre is an iron-oxide pigment; crosswalk gains Red Ochre as narrower",
    "R1767": "superphosphate as printed; crosswalk gains the broad heading Fertilizers as aggregate",
}
SHELLAC = "shellac is shell lac; its heading is Gum Shellac, and Gum Lac (the broader heading) joins the crosswalk as aggregate"
GAZ = {"shellac": "gazetteer form \"shellac\" should point to Gum Shellac (htc:0900), not Gum Lac",
       "linseed": "extraction rule: distribute a shared noun (\"oils\") across a coordinated list before the gazetteer lookup",
       "rape": "extraction rule: distribute a shared noun (\"oils\") across a coordinated list before the gazetteer lookup",
       "Pig": "extraction rule: read a census row with its parent heading (Lead) before the gazetteer lookup"}


def main():
    mats = rd(CUR / "curated_v5_materials.tsv"); have = {m["material_id"] for m in mats}
    for mid, label, kind, fam, note in MATERIALS:
        if mid not in have:
            mats.append({"material_id": mid, "material_label": label, "kind": kind, "family": fam, "note": note})
    for m in mats:
        if m["material_id"] in RELABEL and m["material_label"] != RELABEL[m["material_id"]][0]:
            m["material_label"], why = RELABEL[m["material_id"]]
            m["note"] = (m["note"] + " " + why).strip()
    wr(CUR / "curated_v5_materials.tsv", mats)
    xw = rd(CUR / "curated_v5_material_commodity_crosswalk.tsv"); seen = {(x["material_id"], x["concept_id"]) for x in xw}
    for mid, cid, rel, basis in CROSSWALK:
        if (mid, cid) not in seen:
            xw.append({"material_id": mid, "concept_id": cid, "relation": rel, "basis": basis + f" (round-two review, {DATE})"})
    wr(CUR / "curated_v5_material_commodity_crosswalk.tsv", xw)
    lp = CUR / "curated_v5_links.tsv"; links = rd(lp); cols = list(links[0].keys())
    wp = CUR / "curated_v5_withdrawn_links.tsv"
    wd = rd(wp) if wp.exists() else []
    gone = {w["link_id"] for w in wd}
    keep = []
    for l in links:
        lid = l["link_id"]
        if lid in WITHDRAW:
            if lid not in gone: wd.append({"link_id": lid, "withdrawn_on": DATE, "reason": WITHDRAW[lid], **{c: l[c] for c in cols if c != "link_id"}})
            continue
        if lid in LINKS and l["material_ids"] == LINKS[lid][0]:
            old, new, why = LINKS[lid]
            l["material_ids"] = new
            l["notes"] = (l["notes"] + f" Material was {old} ({DATE}): {why}.").strip()
        keep.append(l)
    wr(lp, keep, cols)
    wr(wp, wd, ["link_id", "withdrawn_on", "reason"] + [c for c in cols if c != "link_id"])
    # the review table: decision and rationale on each row
    rv = rd(REVIEW)
    for r in rv:
        lid, lab = r["link_id"], r["recorded_label"]
        if lid in WITHDRAW: r["decision"], r["rationale"] = "withdraw link", WITHDRAW[lid]
        elif lid in LINKS: r["decision"], r["rationale"] = f"material -> {LINKS[lid][1]}", LINKS[lid][2]
        elif lab.lower() == "shellac": r["decision"], r["rationale"] = "keep; crosswalk added", SHELLAC
        else: r["decision"], r["rationale"] = "keep" + ("; crosswalk added" if "crosswalk gains" in KEEP[lid] else ""), KEEP[lid]
        g = GAZ.get(lab) or GAZ.get(lab.lower())
        if g and g not in r["rationale"]: r["rationale"] += f"; {g}"
    wr(REVIEW, rv)
    print(f"materials {len(mats)}; crosswalk {len(xw)}; links {len(keep)}; withdrawn {len(wd)}; review rows decided "
          f"{sum(bool(r['decision']) for r in rv)}/{len(rv)}")


if __name__ == "__main__":
    main()
