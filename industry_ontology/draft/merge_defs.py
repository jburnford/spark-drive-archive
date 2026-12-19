"""Merge drafted definitions with the independent review and the label attestation into one migration input.

    python3 industry_ontology/draft/merge_defs.py DEFS_DIR [--editor EDITS.tsv]

DEFS_DIR holds drafts/*.tsv (defs_packets.py + drafters), fable/*.review.tsv (the review) and
label_attestation.tsv (attest_labels.py). An optional editor table (same columns as a review file) is applied
last and overrides the review. Writes:

  migration/inputs/definitions_v1.tsv   one row per concept: the curated definitions columns, plus
                                         `unattested_labels` (alt labels not found in the period corpus, kept as
                                         candidates, not published)
  DEFS_DIR/model_issues.tsv             drafters' flags and the review's `model` findings, for the editor
  DEFS_DIR/applied_review.tsv           every review row and what was done with it

Rules: a `fix` replaces the whole field; `drop_labels` removes the named labels; a fix that names an unknown id or
breaks a length limit is refused and logged. Alt labels are published only when attested (attest_labels.py) and
not the concept's own label; the rest go to `unattested_labels`. Hidden labels must be attested in the drafting packet
(check_defs.py) and are kept.
"""
import argparse
import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CUR = HERE / "curated"
OUT = HERE / "migration" / "inputs" / "definitions_v1.tsv"
COLS = ["concept_id", "definition", "scope_note", "exclusion_note", "alt_labels", "hidden_labels", "definition_basis"]
LIMITS = {"definition": 35, "scope_note": 70, "exclusion_note": 80}
ID = re.compile(r"\b(?:proc|mat|matfam|trade):[a-z0-9_]+")


def rd(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))


def labels(s):
    return [x.strip() for x in s.split(";") if x.strip()]


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("defs_dir")
    ap.add_argument("--editor")
    a = ap.parse_args()
    d = Path(a.defs_dir)
    own = {r["process_id"]: r["process_label"] for r in rd(CUR / "curated_v5_processes.tsv")}
    own |= {r["material_id"]: r["material_label"] for r in rd(CUR / "curated_v5_materials.tsv")}
    known = set(own) | {r["trade_id"] for r in rd(CUR / "curated_v5_trades.tsv")}
    rows, flags = {}, []
    for fp in sorted((d / "drafts").glob("*.tsv")):
        for r in rd(fp):
            rows[r["concept_id"]] = r
            if r.get("flag", "").strip():
                flags.append((r["concept_id"], "drafter", r["flag"].strip()))
    attested = {}
    for r in rd(d / "label_attestation.tsv"):
        attested[(r["concept_id"], r["label"])] = int(r["hits"]) > 0

    applied = []
    reviews = []
    for fp in sorted((d / "fable").glob("*.review.tsv")):
        reviews += [dict(r, _src="review") for r in rd(fp)]
    if a.editor:
        reviews += [dict(r, _src="editor") for r in rd(a.editor)]
    for v in reviews:
        cid, field, verdict = v["concept_id"].strip(), v["field"].strip(), v["verdict"].strip()
        r = rows.get(cid)
        if r is None or field not in COLS[1:6]:
            applied.append((v["_src"], cid, field, verdict, "refused: unknown concept or field", v["reason"]))
            continue
        if verdict == "model":
            flags.append((cid, v["_src"], v["reason"]))
            applied.append((v["_src"], cid, field, verdict, "listed as model issue", v["reason"]))
        elif verdict == "drop_labels":
            drop = {norm(x) for x in labels(v["new_value"])}
            r[field] = "; ".join(x for x in labels(r[field]) if norm(x) not in drop)
            applied.append((v["_src"], cid, field, verdict, "dropped " + v["new_value"], v["reason"]))
        elif verdict == "fix":
            new = v["new_value"].strip()
            bad = [x for x in ID.findall(new) if x not in known]
            if field in LIMITS and len(new.split()) > LIMITS[field]:
                bad.append(f"over {LIMITS[field]} words")
            if bad or not new and field in LIMITS:
                applied.append((v["_src"], cid, field, verdict, "refused: " + ", ".join(bad or ["empty"]), v["reason"]))
                continue
            r[field] = new
            if field == "alt_labels":     # a label the reviewer adds is published only if already attested
                for x in labels(new):
                    attested.setdefault((cid, x), None)
            applied.append((v["_src"], cid, field, verdict, "applied", v["reason"]))
        else:
            applied.append((v["_src"], cid, field, verdict, "refused: unknown verdict", v["reason"]))

    # A label may name one concept only. Labels of the accepted (pilot) definitions and preferred labels stay
    # where they are; a label shared by a material and a process names the product, so it stays on the material.
    existing = rd(CUR / "curated_v5_definitions.tsv")
    taken = {norm(x): e["concept_id"] for e in existing for x in labels(e["alt_labels"])}
    taken |= {norm(lab): cid for cid, lab in own.items()}
    owners = {}
    for cid, r in rows.items():
        for x in labels(r["alt_labels"]):
            owners.setdefault(norm(x), set()).add(cid)
    shared = []
    for cid, r in rows.items():
        keep = []
        for x in labels(r["alt_labels"]):
            k = norm(x)
            if k in taken and taken[k] != cid:
                shared.append((cid, x, f"label of {taken[k]}"))
                continue
            others = owners[k] - {cid}
            if cid.startswith("proc:") and any(o.startswith("mat:") for o in others):
                shared.append((cid, x, "product name: kept on " + ", ".join(sorted(o for o in others if o.startswith("mat:")))))
                continue
            keep.append(x)
        r["alt_labels"] = "; ".join(keep)
    for cid, r in rows.items():           # still shared within one kind: the editor decides
        for x in labels(r["alt_labels"]):
            others = {o for o in owners[norm(x)] - {cid} if norm(x) in {norm(y) for y in labels(rows[o]["alt_labels"])}}
            if others:
                flags.append((cid, "label", f"alt label '{x}' also on {', '.join(sorted(others))}"))
    with open(d / "labels_moved.tsv", "w", encoding="utf-8") as f:
        f.write("concept_id\tlabel\treason\n")
        for x in shared:
            f.write("\t".join(x) + "\n")

    out = []
    for cid, r in rows.items():
        keep, cand = [], []
        for x in labels(r["alt_labels"]):
            if norm(x) == norm(own.get(cid, "")) or norm(x) in {norm(k) for k in keep}:
                continue
            (keep if attested.get((cid, x)) else cand).append(x)
        basis = r["definition_basis"].strip() or "proposed (knowledge)"
        if "draft 2026-12-18" not in basis:
            basis = basis.replace("proposed (knowledge)", "proposed (knowledge; draft 2026-12-18, reviewed)", 1)
        out.append({**{c: r[c] for c in COLS}, "alt_labels": "; ".join(keep), "definition_basis": basis,
                    "unattested_labels": "; ".join(cand)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        cols = COLS + ["unattested_labels"]
        f.write("\t".join(cols) + "\n")
        for r in out:
            f.write("\t".join(r[c].replace("\t", " ") for c in cols) + "\n")
    with open(d / "model_issues.tsv", "w", encoding="utf-8") as f:
        f.write("concept_id\tsource\tissue\n")
        for x in sorted(flags):
            f.write("\t".join(x) + "\n")
    with open(d / "applied_review.tsv", "w", encoding="utf-8") as f:
        f.write("source\tconcept_id\tfield\tverdict\toutcome\treason\n")
        for x in applied:
            f.write("\t".join(x) + "\n")
    unk = sum(1 for k, v in attested.items() if v is None)
    print(f"{len(out)} concepts -> {OUT.relative_to(HERE.parent)}; review rows {len(applied)} "
          f"({sum(1 for x in applied if x[4] == 'applied')} fixes applied, "
          f"{sum(1 for x in applied if x[4].startswith('refused'))} refused); model issues {len(flags)}; "
          f"reviewer labels to attest {unk}")


if __name__ == "__main__":
    main()
