"""Check drafted definitions (draft/defs_instructions.md) before they are merged.

    python3 industry_ontology/draft/check_defs.py DEFS_DIR

DEFS_DIR holds packets/ (from defs_packets.py) and drafts/<batch>.tsv. Reports, per batch: rows missing or extra,
malformed rows, ids named that do not exist, cited link ids that are unknown or held out for the students, hidden
labels not attested in the packet, over-length fields, and the drafters' flags. Writes DEFS_DIR/check_report.tsv
(one row per problem) and DEFS_DIR/flags.tsv.
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
CUR = HERE / "curated"
COLS = ["concept_id", "definition", "scope_note", "exclusion_note", "alt_labels", "hidden_labels",
        "definition_basis", "flag"]
LIMITS = {"definition": 35, "scope_note": 70, "exclusion_note": 80}
ID = re.compile(r"\b(?:proc|mat|matfam|trade):[a-z0-9_]+")
LINK = re.compile(r"\b[RE]\d{3,4}\b")


def ids(path, col):
    with open(path, newline="") as f:
        return {r[col] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}


def main(d):
    d = Path(d)
    procs = ids(CUR / "curated_v5_processes.tsv", "process_id")
    mats = ids(CUR / "curated_v5_materials.tsv", "material_id")
    trades = ids(CUR / "curated_v5_trades.tsv", "trade_id")
    links = ids(CUR / "curated_v5_links.tsv", "link_id")
    held = set(json.load(open(HERE / "benchmark" / "holdout_v1.json"))["held_out_links"])
    known = procs | mats | trades
    problems, flags, total = [], [], 0
    for packet in sorted((d / "packets").glob("[PM]*.md")):
        batch = packet.stem
        text = packet.read_text()
        want = re.findall(r"^## (\S+) — ", text, flags=re.M)
        draft = d / "drafts" / f"{batch}.tsv"
        if not draft.exists():
            problems.append((batch, "", "missing", "no draft file"))
            continue
        lines = draft.read_text().splitlines()
        head = lines[0].split("\t")
        if head != COLS:
            problems.append((batch, "", "header", "|".join(head)))
        got = []
        for n, line in enumerate(lines[1:], 2):
            f = line.split("\t")
            if len(f) != len(COLS):
                problems.append((batch, f[0] if f else "", "fields", f"line {n}: {len(f)} fields"))
                continue
            r = dict(zip(COLS, f))
            cid = r["concept_id"]
            got.append(cid)
            for c in COLS[1:4]:
                if not r[c].strip():
                    problems.append((batch, cid, "empty", c))
            for c, lim in LIMITS.items():
                if len(r[c].split()) > lim:
                    problems.append((batch, cid, "long", f"{c} {len(r[c].split())} words"))
            for c in ("definition", "scope_note", "exclusion_note"):
                for x in ID.findall(r[c]):
                    if x not in known:
                        problems.append((batch, cid, "unknown_id", f"{c}: {x}"))
                    elif x == cid:
                        problems.append((batch, cid, "self_ref", c))
            if not r["definition_basis"].startswith("proposed (knowledge)"):
                problems.append((batch, cid, "basis", r["definition_basis"][:60]))
            for x in LINK.findall(r["definition_basis"]):
                if x in held:
                    problems.append((batch, cid, "HELD_OUT_LINK", x))
                elif x not in links:
                    problems.append((batch, cid, "unknown_link", x))
                elif x not in text:
                    problems.append((batch, cid, "link_not_in_packet", x))
            for h in filter(None, (x.strip() for x in r["hidden_labels"].split(";"))):
                if h.lower() not in text.lower():
                    problems.append((batch, cid, "hidden_label_unattested", h))
            if r["flag"].strip():
                flags.append((batch, cid, r["flag"].strip()))
        total += len(got)
        for x in sorted(set(want) - set(got)):
            problems.append((batch, x, "missing_row", ""))
        for x in sorted(set(got) - set(want)):
            problems.append((batch, x, "extra_row", ""))
        dup = {x for x in got if got.count(x) > 1}
        for x in sorted(dup):
            problems.append((batch, x, "duplicate", ""))
        print(f"{batch}: {len(got)}/{len(want)} rows")
    with open(d / "check_report.tsv", "w") as f:
        f.write("batch\tconcept_id\tproblem\tdetail\n")
        for p in problems:
            f.write("\t".join(p) + "\n")
    with open(d / "flags.tsv", "w") as f:
        f.write("batch\tconcept_id\tflag\n")
        for p in flags:
            f.write("\t".join(p) + "\n")
    from collections import Counter
    print(f"{total} rows; problems: {dict(Counter(p[2] for p in problems))}; flags: {len(flags)}")


if __name__ == "__main__":
    main(sys.argv[1])
