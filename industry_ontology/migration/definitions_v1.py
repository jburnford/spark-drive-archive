"""Definitions, scope and exclusion notes for every v5 process and material (2026-12-18). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/definitions_v1.py   (then build_v5.py, release_tests.py, export_rdf.py)

Input: migration/inputs/definitions_v1.tsv, made by draft/merge_defs.py from a knowledge-first draft (draft/
defs_packets.py, draft/defs_instructions.md; one drafter per Cd. 6320 sector or material family), checked by
draft/check_defs.py, reviewed independently (fable/*.review.tsv: fixes applied, modelling problems listed apart) and
with alternative labels kept only when found in the period corpus (draft/attest_labels.py: the OCR volumes the links
cite, Britannica 1842 and 1853-60, census headings).

Rows are added for concepts that have no definition; the 34 pilot definitions are never overwritten, except that five
pilot materials without a scope note get one (FILL_SCOPE, written only into an empty field). Alternative
labels not found in the corpus go to curated_v5_label_candidates.tsv (status unattested): candidates for a later
check against the larger corpus, not published.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CUR = HERE / "curated"
TABLE = CUR / "curated_v5_definitions.tsv"
CAND = CUR / "curated_v5_label_candidates.tsv"
INPUT = HERE / "migration" / "inputs" / "definitions_v1.tsv"


FILL_SCOPE = {
    "mat:valonia": "Valonia cups and their scales (beards), chiefly from Smyrna and the Greek islands, used whole or "
                   "ground in the tan-yard, often with oak bark, for sole and harness leather.",
    "mat:barilla": "Barilla from Alicante, Carthagena, Sicily and the Canaries, sold in hard porous lumps; used by "
                   "soap-makers and glass-makers until Leblanc soda displaced it.",
    "mat:kelp": "Kelp burnt from drift and cut weed in the Hebrides, Orkney, western Ireland and other coasts; sold to "
                "soap and glass makers for its soda and later to iodine makers for its iodine and potash salts.",
    "mat:black_ash": "Black ash (ball soda) as drawn from the balling furnace, a mixture of sodium carbonate, calcium "
                     "sulphide and unburnt coal; lixiviated to give soda liquor, the residue being alkali waste "
                     "(mat:alkali_waste).",
    "mat:rosin": "Rosin (colophony) left in the still when turpentine is distilled from crude pine resin, chiefly "
                 "American; yellow and dark grades used in yellow soap, paper size, varnish and sealing wax.",
}


def rd(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def main():
    lines = TABLE.read_text(encoding="utf-8").rstrip("\n").split("\n")
    cols = lines[0].split("\t")
    have = {l.split("\t")[0] for l in lines[1:]}
    for i, line in enumerate(lines[1:], 1):
        f = line.split("\t")
        r = dict(zip(cols, f))
        if r["concept_id"] in FILL_SCOPE and not r["scope_note"].strip():
            r["scope_note"] = FILL_SCOPE[r["concept_id"]]
            lines[i] = "\t".join(r[c] for c in cols)
    new = [r for r in rd(INPUT) if r["concept_id"] not in have]
    lines += ["\t".join(r[c] for c in cols) for r in new]
    TABLE.write_text("\n".join(lines) + "\n", encoding="utf-8")

    cand = {(r["concept_id"], r["label"]) for r in rd(CAND)} if CAND.exists() else set()
    for r in rd(INPUT):
        for x in filter(None, (s.strip() for s in r["unattested_labels"].split(";"))):
            cand.add((r["concept_id"], x))
    with open(CAND, "w", encoding="utf-8") as f:
        f.write("concept_id\tlabel\tstatus\tsource\n")
        for cid, lab in sorted(cand):
            f.write(f"{cid}\t{lab}\tunattested\tdefinitions_v1 draft 2026-12-18; not found in the v5 corpus\n")
    print(f"{len(new)} definitions added ({len(lines) - 1} in all); {len(cand)} unattested label candidates")


if __name__ == "__main__":
    main()
