"""Crosswalk relations reread for the round-three review (Astra, 2026-12-17, blocker 8: mapping direction).
Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/mapping_direction.py

The crosswalk's relations read from the material to the customs heading:
  same_goods     the heading names the same goods as the material          -> skos:closeMatch
  narrower       the heading names one kind or form of the material        -> skos:narrowMatch
  aggregate      the heading names a wider class that holds the material   -> skos:broadMatch
  joint_heading  the heading prints the material with other goods          -> skos:relatedMatch
  related        the heading names goods made from, or close to, the material, not a kind of it -> skos:relatedMatch
The exporter mapped narrower to broadMatch, the wrong way round; it now maps it to narrowMatch. Rereading every
narrower and same_goods row against its printed heading, two same_goods rows name only one form of the material
(dry hides; pure linseed oil, beside "Not Pure" already narrower), and three narrower rows name something that is not
a kind of the material (pulp made from rags; plaster of Paris, which is burnt gypsum; steel scrap beside scrap iron).
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
XW = ONT / "curated" / "curated_v5_material_commodity_crosswalk.tsv"
TAG = "Mapping direction check (2026-12-17):"

CHANGES = {  # (material, concept): (old relation, new relation, reason)
    ("mat:hides", "htc:1347"): ("same_goods", "narrower", "the heading is dry hides only; wet hides are not in it"),
    ("mat:linseed_oil", "htc:1382"): ("same_goods", "narrower",
                                      'the heading is pure linseed oil only, beside "Linseed Oil Not Pure"'),
    ("mat:rags", "htc:1539"): ("narrower", "related", "pulp of rags is made from rags, not a kind of rag"),
    ("mat:gypsum", "htc:0896"): ("narrower", "related", "plaster of Paris is burnt gypsum, a product of it"),
    ("mat:scrap_iron", "htc:1721"): ("narrower", "related", "steel scrap is not a kind of scrap iron; close goods"),
}


def main():
    rows = list(csv.DictReader(open(XW, encoding="utf-8"), delimiter="\t"))
    cols = list(rows[0].keys())
    done = changed = 0
    for r in rows:
        k = (r["material_id"], r["concept_id"])
        if k not in CHANGES:
            continue
        old, new, why = CHANGES[k]
        if r["relation"] == new and TAG in r["basis"]:
            done += 1
            continue
        if r["relation"] != old:
            raise SystemExit(f"{k}: relation is {r['relation']!r}, expected {old!r} or {new!r}")
        r["relation"] = new
        r["basis"] = f"{r['basis']}; {TAG} {old} -> {new}, {why}"
        changed += 1
    missing = set(CHANGES) - {(r["material_id"], r["concept_id"]) for r in rows}
    if missing:
        raise SystemExit(f"rows not found: {sorted(missing)}")
    with open(XW, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"crosswalk relations changed {changed}, already done {done}")


if __name__ == "__main__":
    main()
