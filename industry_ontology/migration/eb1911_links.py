"""The Britannica 1911 pass: links, two role corrections and definitions (2026-12-25). Idempotent.

usage: python3 industry_ontology/migration/eb1911_links.py   (then iri_register.py, build_v5.py, release_tests.py)

Claims: inputs/eb1911_claims_20261225.tsv. Found by Qwen in the 11th edition's articles, each quote matched in the text,
read by Claude, then read blind by Gemini Neon; disagreements were settled from the passage. A claim says what a process
took in or gave, as printed in 1910-11. It does not carry the book's explanation of why. Grade B needs British practice
in the passage; the rest are T (the technique, no place).

Role rule: a salt, acid or drier that stays in the finished product is transformed, not used as an auxiliary (salt in
butter and pickles, litharge in boiled oil, the acid in superphosphate). A mordant, flux, fuel or bleach stays auxiliary.
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUR = HERE.parent / "curated"
ROUND, ON = "eb1911_neon_20261225", "2026-12-25"

ROLE_FIX = ["R0629", "R0309", "R0311", "R0312", "R2073", "R2089", "R1460", "R2091", "R1461", "R2090", "E059", "R1900",
            "R1100", "R1144", "R1281", "R1534", "R1567", "R1568", "R2372"]

DEFS = {
    "mat:camwood": {"definition": "A hard red dyewood from West Africa (Baphia nitida), used ground, chiefly for browns on wool and "
                                  "for reds on wool and cotton; its colours are fugitive to light."},
    "mat:prussiate_of_potash": {"definition": "Yellow prussiate, potassium ferrocyanide, used for Prussian blue and calico printing; "
                                              "long made from animal matter and potash, and by 1911 mostly from the by-products of gas works."},
    "mat:wood_and_timber_dye_woods_brazil_wood": {
        "definition": "The red heartwood of Caesalpinia and related trees (Peltophorum) of Brazil, other parts of South America and "
                      "the West Indies, used chipped or as extract for reds and pinks and in red ink.",
        "scope_note": "Includes Brazil wood, Pernambuco wood, Lima wood and braziletto, in logs and chips; used in dyeing, calico "
                      "printing, red ink and lakes. The 1911 Britannica also counts Nicaragua or peach wood as a kind of Brazil "
                      "wood; here peachwood stays with sapan wood (mat:sapan_wood)."},
    "mat:sarsaparilla": {
        "definition": "The dried roots of several Smilax species of Central and South America, from Mexico to Peru, used in medicine "
                      "as a tonic and for flavouring.",
        "scope_note": "Includes the Jamaica, Honduras, Lima, Guatemala, Guayaquil and Mexican sorts and the extract, used in drugs "
                      "and flavoured drinks. The Jamaica sort was named from the island it was traded through, not where most of it "
                      "grew."},
    "mat:nutmeg_and_mace_oils": {"definition": "The oils of nutmeg and mace: the essential oils distilled from them, and the solid "
                                               "expressed fat (nutmeg butter), also sold as \"oil of mace\"; used by perfumers."},
    "mat:arsenic": {"definition": "White arsenic (arsenious oxide), made by roasting arsenical pyrites or recovered in roasting copper "
                                  "and tin ores, used in glass, dyes and sheep dip."},
    "mat:calf_skins": {
        "definition": "Skins of calves, and kips (the light hides of yearling or small cattle), untanned, taken for tanning, vellum "
                      "and fine leather.",
        "scope_note": "Includes calf skins and kips, imported or home-taken, fresh, dried or salted. Kips are not calf skins: East "
                      "Indian hides were known as kips, and their leather was reckoned less soft than calf. This entry holds both, "
                      "as its label says."},
}
DAMMER = "The 1911 Britannica gives conifers of the genus Agathis (Dammara) as its source."


def read(p):
    with open(p, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter="\t")
        return r.fieldnames, list(r)


def write(p, cols, rows):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main():
    _, claims = read(HERE / "inputs" / "eb1911_claims_20261225.tsv")
    trade = {r["process_id"]: r["home_trade_id"] for r in read(CUR / "curated_v5_processes.tsv")[1]}
    label = {r["material_id"]: r["material_label"] for r in read(CUR / "curated_v5_materials.tsv")[1]}
    lp, rp, dp = (CUR / f"curated_v5_{n}.tsv" for n in ("links", "link_reviews", "definitions"))
    lc, links = read(lp)
    rc, revs = read(rp)
    dc, defs = read(dp)

    held = set(json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"])
    assert not held & set(ROLE_FIX)      # held-out links do not change before they are graded
    by = {l["link_id"]: l for l in links}
    fixed = 0
    for i in ROLE_FIX:
        if by[i]["relation"] == "uses_as_auxiliary":
            by[i]["relation"] = "transforms"
            by[i]["notes"] = (by[i]["notes"] + " " if by[i]["notes"] else "") + \
                "Role corrected 2026-12-25: it stays in the product, so transformed, not auxiliary."
            fixed += 1

    tag = "reading pass " + ROUND + ", claim "
    have = {l["placement_basis"] for l in links}
    n = max(int(l["link_id"][1:]) for l in links if l["link_id"][0] == "R")
    n = max([n] + [int(r["link_id"][1:]) for r in read(CUR / "curated_v5_withdrawn_links.tsv")[1] if r["link_id"][0] == "R"])
    added = 0
    for c in claims:
        basis = tag + c["claim"]
        if basis in have:
            continue
        n += 1
        added += 1
        lid, out = f"R{n}", c["relation"] in ("main", "by_product")
        row = dict.fromkeys(lc, "")
        row.update(link_id=lid, process_id=c["process_id"], trade_id=trade[c["process_id"]],
                   direction="output" if out else "input", relation="yields" if out else c["relation"],
                   yield_kind=c["relation"] if out else "", material_ids=c["material_id"],
                   material_label=label[c["material_id"]], slice="s1907", source_year="1911",
                   source_citation=c["source_citation"], quote=c["quote"], evidence_kind="works_practice",
                   quote_checked="ocr_exact_eb1911_20261225", place_scope="Britain" if c["grade"] == "B" else "",
                   placement_basis=basis, notes=f"Printed as: {c['material_as_printed']}.")
        links.append(row)
        revs.append(dict(link_id=lid, process_id=c["process_id"], review_round=ROUND,
                         reviewer="Claude (claude-opus-5-6), after a blind reading by Gemini Neon", reviewed_on=ON,
                         grade=c["grade"], finding="British practice in the passage" if c["grade"] == "B"
                         else "describes the technique; no British place for this step", action="", method="model_reviewed",
                         target_version=f"{lid}; {lid}__q1"))

    ds = 0
    for d in defs:
        new = dict(DEFS.get(d["concept_id"], {}))
        if d["concept_id"] == "mat:dammer" and DAMMER not in d["scope_note"]:
            new = {"scope_note": (d["scope_note"] + " " + DAMMER).strip()}
        if any(d[k] != v for k, v in new.items()):
            d.update(new)
            d["definition_basis"] += "; revised 2026-12-25 against the Britannica 1911"
            ds += 1
    write(lp, lc, links)
    write(rp, rc, revs)
    write(dp, dc, defs)
    print(f"{added} links added, {fixed} roles corrected, {ds} definitions revised")


if __name__ == "__main__":
    main()
