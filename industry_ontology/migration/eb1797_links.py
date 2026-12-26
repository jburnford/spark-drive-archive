"""The Britannica 1797 pass: links for the first slice, s1797 (2026-12-25). Idempotent.

usage: python3 industry_ontology/migration/eb1797_links.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)

Claims: inputs/eb1797_claims_20261225.tsv. Found by Qwen in the 3rd edition (Edinburgh, 1797) and its Supplement (1801),
each quote matched in the text and every row read by Claude. A claim says what a process took in or gave, never why it was
thought to work: the chemistry of 1797 is belief and is not used. Prospects, experiments, hearsay and foreign practice were
left out. Grade B needs British practice in the passage; the rest are T (the technique, no place). Text already printed in
the 1st (1771) or 2nd (1778-83) edition says so in year_scope and is dated by that printing. The OCR reads long s as f in
places ("fize"); quotes keep it. No quantities or shares are recorded.
Role rule as in eb1911_links.py; dyes, and salts that stay in the product, are transformed.
"""
import csv
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON = "eb1797_20261225", "2026-12-25"
FIRST = {"1771": "text carried over from Britannica 1st ed. (1771)", "1783": "text carried over from Britannica 2nd ed. (1778-83)"}
EARLIER = {"1771": "Earlier printing: Britannica 1st ed. (1771), ", "1783": "Earlier printing: Britannica 2nd ed. (1778-83), "}


def main():
    _, claims = read(HERE / "inputs" / "eb1797_claims_20261225.tsv")
    trade = {r["process_id"]: r["home_trade_id"] for r in read(CUR / "curated_v5_processes.tsv")[1]}
    label = {r["material_id"]: r["material_label"] for r in read(CUR / "curated_v5_materials.tsv")[1]}
    lp, rp = (CUR / f"curated_v5_{n}.tsv" for n in ("links", "link_reviews"))
    lc, links = read(lp)
    rc, revs = read(rp)
    tag = "reading pass " + ROUND + ", claim "
    have = {l["placement_basis"] for l in links}
    n = max(int(l["link_id"][1:]) for l in links + read(CUR / "curated_v5_withdrawn_links.tsv")[1] if l["link_id"][0] == "R")
    assert len({c["claim"] for c in claims}) == len(claims)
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
                   material_label=label[c["material_id"]], slice="s1797", source_year=c["source_year"],
                   source_citation=c["source_citation"], quote=c["quote"], evidence_kind="works_practice",
                   quote_checked="ocr_exact_eb1797_20261225", place_scope=c["place_scope"], practice=c["practice"],
                   year_scope=FIRST.get(c["first_printed"], ""), placement_basis=basis,
                   notes=" ".join(filter(None, [
                       f"Printed as: {c['material_as_printed']}." if c["material_as_printed"] else "",
                       EARLIER[c["first_printed"]] + c["earlier_printing"] + "." if c["earlier_printing"] else ""])))
        links.append(row)
        revs.append(dict(link_id=lid, process_id=c["process_id"], review_round=ROUND, reviewer="Claude (claude-opus-5-6)",
                         reviewed_on=ON, grade=c["grade"], finding="British practice in the passage" if c["grade"] == "B"
                         else "describes the technique; no British place for this step", action="", method="model_reviewed",
                         target_version=f"{lid}; {lid}__q1"))
    write(lp, lc, links)
    write(rp, rc, revs)
    print(f"{added} links added")


if __name__ == "__main__":
    main()
