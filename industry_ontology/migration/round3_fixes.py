"""Over-claiming assertions of the round-three review (Astra, 2026-12-17, blockers 2 and 3). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/round3_fixes.py   (then iri_register.py, build_v5.py, export_rdf.py)

- E088 "manufacturers of soap from coal tar" (Post Office London Directory 1895) names coal tar, not carbolic acid,
  and not the kind of soap: carbolic acid is taken off (its assertion key is kept as withdrawn), and the link moves to
  the trade, as proc:soap_making's scope note asks of a passage that names neither the alkali nor the kind of soap.
- E627 "sugar and its equivalent of syrups, glucose, &c." (Cd. 6320) names sugar, not raw sugar: mat:sugar (form not
  stated) is minted, as mat:leather was, and replaces mat:raw_sugar on the link.
- E825 "resin" in yellow soap is kept as rosin, now with its justification: the same edition defines it ("RESIN, or
  ROSIN, is the name commonly applied in commerce to the colophony, or solid residuum, obtained by distilling common
  turpentine", Britannica 8th ed., vol. 19, 1859, s.v. RESIN, p. 87), and the soap article handles it as a solid
  reduced to coarse powder.
- E1253 (Ure 1839, "In this country all tanned leather is distinguished into two kinds") dates British terminology,
  not manufacture by the process: B is withdrawn (T). E1257 is the passage that joins product, place and method:
  Britannica 8th ed. (1857), s.v. LEATHER, p. 306, "the peculiar excellence of the sole leather of England is due in
  great measure to the superior oak-bark which we possess", first printed in 1857 (in no earlier edition).
Each change gets a review event in round round3_fixes_20261217.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
TAG = "Round-three review (2026-12-17):"
ROUND = "round3_fixes_20261217"
WHO = "claude-opus-5-5 (Claude)"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def wr(p, rows, cols):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)


SUGAR = ("mat:sugar", "Sugar (form not stated)", "substance", "starch_grain",
         "Minted 2026-12-17 for passages that name sugar without saying raw or refined (round-three review: keep the "
         "broader form the source prints).")
SUGAR_XW = [("mat:sugar", "htc:0360", "same_goods", 'heading "Sugar" (refined and unrefined not separated) (round-three review, 2026-12-17)'),
            ("mat:sugar", "htc:0103", "narrower", 'heading "Sugar Unrefined Total" (round-three review, 2026-12-17)'),
            ("mat:sugar", "htc:0412", "narrower", 'heading "Sugar Refined and Sugar Candy" (round-three review, 2026-12-17)')]
RESIN_NOTE = (f"{TAG} resin read as rosin: Britannica 8th ed., vol. 19 (1859), s.v. RESIN, p. 87 (NLS image 94) "
              "[EB.16 193322701]: \"RESIN, or ROSIN, is the name commonly applied in commerce to the colophony, or "
              "solid residuum, obtained by distilling common turpentine\"; the soap article has the resin \"reduced to "
              "coarse powder\" before use.")
E1257 = {
    "link_id": "E1257", "process_id": "proc:tanning", "trade_id": "trade:leather", "direction": "output",
    "relation": "yields", "yield_kind": "main", "role_basis": "", "material_ids": "mat:leather_undressed",
    "material_label": "Sole leather (tanned with oak bark)", "slice": "s1840", "source_year": "1857",
    "source_citation": "Encyclopaedia Britannica, 8th ed. (Edinburgh, 1857), vol. 13, s.v. LEATHER, p. 306 "
                       "(NLS image 319) [EB.16 193916150]",
    "quote": "There is no doubt that the peculiar excellence of the sole leather of England is due in great measure to "
             "the superior oak-bark which we possess.",
    "evidence_kind": "british_trade_statement", "quote_checked": "ocr_read_round3_20261217",
    "place_scope": "England", "year_scope": "printed 1857 (8th ed., vol. XIII); first printed 1857", "practice": "",
    "mix_varies": "", "placement_basis": "round-three review 2026-12-17",
    "notes": f"{TAG} added as tanning's 1820-69 output in place of E1253's B: product (sole leather), place (England) "
             "and method (oak bark) in one sentence. Not in any earlier Britannica (searched EB.1-EB.15).",
    "v4_process_id": ""}
EVENTS = [  # (link, grade, finding, action)
    ("E088", "B", "a London firm made soap from coal tar (1895); the kind of soap is not named", "carbolic acid taken off; moved to the trade"),
    ("E627", "B", "the 1907 return names sugar and its syrups, not raw sugar", "raw sugar replaced by sugar (form not stated)"),
    ("E825", "B", "resin in yellow soap is rosin by the same edition's definition (s.v. RESIN, 1859)", "rosin kept, justified in notes"),
    ("E1253", "T", "the phrase 'in this country' qualifies the classification; manufacture by the process is not stated", "B withdrawn; see E1257"),
    ("E1257", "B", "sole leather of England tanned with English oak bark, first printed 1857", "added"),
]


def main():
    mats = rd(CUR / "curated_v5_materials.tsv"); mcols = list(mats[0].keys())
    if SUGAR[0] not in {m["material_id"] for m in mats}:
        mats.append(dict(zip(mcols, SUGAR)))
    wr(CUR / "curated_v5_materials.tsv", mats, mcols)

    xw = rd(CUR / "curated_v5_material_commodity_crosswalk.tsv"); xcols = list(xw[0].keys())
    have = {(x["material_id"], x["concept_id"]) for x in xw}
    xw += [dict(zip(xcols, r)) for r in SUGAR_XW if r[:2] not in have]
    wr(CUR / "curated_v5_material_commodity_crosswalk.tsv", xw, xcols)

    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys())
    note = lambda l, s: l["notes"] if s in l["notes"] else f"{l['notes']} {s}".strip()
    for l in links:
        if l["link_id"] == "E088":
            l.update(process_id="", material_ids="mat:coal_tar", material_label="Coal tar",
                     placement_basis="trade: the passage names neither the alkali nor the kind of soap")
            l["notes"] = note(l, f"{TAG} carbolic acid taken off (the directory names coal tar); moved to the trade.")
        elif l["link_id"] == "E627":
            l.update(material_ids="mat:glucose; mat:sugar; mat:hops")
            l["notes"] = note(l, f"{TAG} raw sugar replaced by sugar (form not stated), as printed.")
        elif l["link_id"] == "E825":
            l["notes"] = note(l, RESIN_NOTE)
        elif l["link_id"] == "E1253":
            l["notes"] = note(l, f"{TAG} dates British terminology, not manufacture by the process; E1257 carries the output.")
    if "E1257" not in {l["link_id"] for l in links}:
        links.append({c: E1257.get(c, "") for c in cols})
    wr(CUR / "curated_v5_links.tsv", links, cols)

    rv = rd(CUR / "curated_v5_link_reviews.tsv"); rcols = list(rv[0].keys())
    done = {r["link_id"] for r in rv if r["review_round"] == ROUND}
    proc = {l["link_id"]: l["process_id"] for l in links}
    for lid, grade, finding, action in EVENTS:
        if lid not in done:
            rv.append({c: "" for c in rcols} | {"link_id": lid, "process_id": proc[lid], "review_round": ROUND,
                       "reviewer": WHO, "reviewed_on": "2026-12-17", "grade": grade, "finding": finding,
                       "action": action, "method": "model_reviewed", "target_version": ""})
    wr(CUR / "curated_v5_link_reviews.tsv", rv, rcols)
    print(f"materials {len(mats)}; crosswalk {len(xw)}; links {len(links)}; review events {len(rv)}")


if __name__ == "__main__":
    main()
