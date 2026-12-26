"""Butter and cheese as the products of butter and cheese making (2026-12-26). Idempotent; run after baking_links.py.

usage: python3 industry_ontology/migration/dairy_links.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)

Both processes had milk and salt going in and nothing but whey or butter-milk coming out. Six passages read by Claude;
the two for s1840 are the passages of R1098 and R1140, which name the product as well as the milk. s1797 is left alone:
its links all come from one frozen claims file.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON, TRADE = "dairy_20261226", "2026-12-26", "trade:butter_cheese_and_margarine"
EB7 = "Britannica 7th (1842) vol. 7 s.v. Dairy (part 2 of 6) (scan p. 601) [EB.15 193819043]"
T1 = "T. E. Thorpe, A Dictionary of Applied Chemistry, 1st ed., vol. 1 (London, 1890), s.v. {} [b21713595_0001]"
T2 = "T. E. Thorpe, A Dictionary of Applied Chemistry, 2nd ed., vol. 1 (London, 1912), s.v. CHEESE, p. 745 (scan 754) [dictionaryofappl01thoruoft]"
EB11 = "Encyclopaedia Britannica, 11th ed. (Cambridge, 1911), vol. 7, s.v. DAIRY AND DAIRY-FARMING, p. 750 [encyclopaediabrit07chisrich]"
# claim, product, slice, year, citation, quote, grade, place, year scope, note
CLAIMS = [
    ("d1", "butter", "s1840", "1842", EB7,
     "In Renfrewshire, where nearly all the milk is employed in the manufacture of butter and butter-milk", "B", "Renfrewshire",
     "text carried over from Britannica Supplement to the 4th-6th eds. (1824)", "Same passage as R1098. Earlier printing: Britannica Supplement to the 4th-6th eds. (1824), vol. 3, s.v. CYANOMETER, article from p. 459 [EB.12 192016360] (not linked separately)."),
    ("d2", "butter", "s1890", "1890", T1.format("BUTTER, p. 389 (scan 402)"),
     "Butter is obtained from cream by agitation or churning, which causes the fat globules to aggregate in the milk fluid.", "T", "", "", ""),
    ("d3", "butter", "s1907", "1911", EB11,
     "The following rules for butter-making, issued by the Royal Agricultural Society sufficiently indicate the nature of the operation",
     "T", "", "", "The rules follow, from filling the churn to taking out the butter."),
    ("d4", "cheese", "s1840", "1842", EB7,
     "The cheese of Cheshire and Gloucester are made of the whole milk and cream", "B", "Cheshire and Gloucester, England", "current",
     "Same passage as R1140."),
    ("d5", "cheese", "s1890", "1890", T1.format("CHEESE (scan 515)"),
     "Cheese may be prepared from the milk of any animal, but it is usually obtained from that of cows.", "T", "", "", ""),
    ("d6", "cheese", "s1907", "1912", T2,
     "With hard-pressed cheeses such as Cheddar, Cheshire, Derby, Leicester, Gloucester, Ementhaler, Gruyère, and Edam, the curd is cut up "
     "by means of a curd knife or apparatus of wire meshes", "T", "", "", "Kinds of cheese, not places of making."),
]


def main():
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in
            ("materials", "definitions", "material_commodity_crosswalk", "links", "link_reviews")}
    rows = {n: v[1] for n, v in tabs.items()}
    if "mat:cheese" not in {r["material_id"] for r in rows["materials"]}:
        rows["materials"].append(dict(material_id="mat:cheese", material_label="Cheese", kind="substance", family="foods",
                                      note="Added as the product of cheese making (2026-12-26)."))
        rows["definitions"].append(dict(
            concept_id="mat:cheese", definition="The curd of milk, separated from the whey, salted, pressed and usually ripened for food.",
            scope_note="Cheese of all kinds, hard and soft, home-made and imported.",
            exclusion_note="Not the curd used as a material of glue or size (casein). Not the making (proc:cheese_making).",
            alt_labels="", hidden_labels="", definition_basis="proposed (knowledge); Thorpe 1890"))
        rows["material_commodity_crosswalk"].append(dict(material_id="mat:cheese", concept_id="htc:0011", relation="same_goods",
                                                         basis='heading "Cheese"'))
    links, tag = rows["links"], f"reading pass {ROUND}, claim "
    have = {l["placement_basis"] for l in links}
    n = max(int(l["link_id"][1:]) for l in links + read(CUR / "curated_v5_withdrawn_links.tsv")[1] if l["link_id"][0] == "R")
    added = 0
    for c, m, sl, yr, cit, q, g, place, scope, note in CLAIMS:
        if tag + c in have:
            continue
        n, added = n + 1, added + 1
        row = dict.fromkeys(tabs["links"][0], "")
        row.update(link_id=f"R{n}", process_id=f"proc:{m}_making", trade_id=TRADE, direction="output", relation="yields", yield_kind="main",
                   material_ids="mat:" + m, material_label=m.capitalize(), slice=sl, source_year=yr, source_citation=cit, quote=q,
                   evidence_kind="works_practice", quote_checked="ocr_exact_dairy_20261226", place_scope=place, year_scope=scope,
                   placement_basis=tag + c, notes=note)
        links.append(row)
        rows["link_reviews"].append(dict(
            link_id=f"R{n}", process_id=f"proc:{m}_making", review_round=ROUND, reviewer="Claude (claude-opus-5-6)", reviewed_on=ON, grade=g,
            finding="British practice in the passage" if g == "B" else "describes the technique; no British place for this step",
            action="", method="model_reviewed", target_version=f"R{n}; R{n}__q1"))
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added")


if __name__ == "__main__":
    main()
