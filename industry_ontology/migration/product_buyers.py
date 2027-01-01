"""Which trades bought what other trades made: input links for finished and half-finished products (2027-01-01).

usage: python3 industry_ontology/migration/product_buyers.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Drafted at the user's direction, 2027-01-01.

Why: process_products.py gave every process a product, and most of those products stopped at their maker. These links carry them on to the
trades that used them (type to printers, chains to shipbuilders, engines to cotton mills), so a chain can be followed past the first maker.
inputs/product_buyers_20270101.tsv holds one row per link with its quote and citation. The 1907 census names the buying trade where it
warns that goods sold from one trade to another are counted twice; the rest come from the dictionaries and encyclopaedias.
Role: `transforms` where the product stays in the finished article, `uses_as_auxiliary` where it is a tool, a container, a machine or is used up.
Grade: B where the passage states British practice, otherwise T. Goods sold straight to households have no buying trade and get no link.
"""
import csv
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON, FIRST_ID = "product_buyers_20270101", "2027-01-01", 4201
WHO = "Claude (claude-opus-5-6)"


def main():
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in ("processes", "materials", "links", "link_reviews")}
    rows = {n: v[1] for n, v in tabs.items()}
    home = {r["process_id"]: r["home_trade_id"] for r in rows["processes"]}
    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    byid = {l["link_id"]: l for l in rows["links"]}
    held = json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"]
    reserved = {(byid[i]["process_id"], m) for i in held if i in byid for m in byid[i]["material_ids"].split("; ")}
    have, added, left = {l["placement_basis"] for l in rows["links"]}, 0, 0

    def add(table, **row):
        rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    for i, r in enumerate(csv.DictReader(open(HERE / "inputs" / f"{ROUND}.tsv", encoding="utf-8"), delimiter="\t"), 1):
        pid, mid, tag = "proc:" + r["process"], "mat:" + r["material"], f"reading pass {ROUND}, claim {i}"
        if (pid, mid) in reserved:   # kept for the held-out test
            left += 1
            continue
        if tag in have:
            continue
        added += 1
        lid = f"R{FIRST_ID + i - 1}"
        assert lid not in byid, lid
        add("links", link_id=lid, process_id=pid, trade_id=home[pid], direction="input", relation=r["role"], material_ids=mid, material_label=label[mid], slice=r["slice"],
            source_year=r["source_year"], source_citation=r["citation"], quote=r["quote"], evidence_kind="census_return" if "Cd. 6320" in r["citation"] else "works_practice",
            quote_checked=f"ocr_exact_{ROUND}", place_scope=r["place_scope"], year_scope=r["year_scope"], practice=r["practice"], placement_basis=tag, notes=r["note"])
        add("link_reviews", link_id=lid, process_id=pid, review_round=ROUND, reviewer=WHO, reviewed_on=ON, grade=r["grade"],
            finding="British practice in the passage" if r["grade"] == "B" else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")
    for name in ("links", "link_reviews"):
        write(CUR / f"curated_v5_{name}.tsv", tabs[name][0], rows[name])
    print(f"{added} links added, {left} left out")


if __name__ == "__main__":
    main()
