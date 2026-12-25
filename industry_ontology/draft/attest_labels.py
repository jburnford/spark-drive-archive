"""Check drafted alternative and hidden labels against the period texts the v5 links read.

    python3 industry_ontology/draft/attest_labels.py DEFS_DIR

A label is attested when it occurs (case-insensitive, whole words, OCR line-end hyphens joined, hyphen and space
treated alike) in one of the OCR volumes the v5 links cite (the relay copy), in the Britannica 7th or 8th
edition (EB.15, EB.16), or in a census occupation heading. Writes DEFS_DIR/label_attestation.tsv: concept, column,
label, hits, the volumes it was found in. Labels drafted from knowledge are kept only when attested.
"""
import csv
import glob
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import ahocorasick

HERE = Path(__file__).resolve().parents[1]
RELAY = Path("/home/jic823/ocr_relay_all")
EB = Path("/home/jic823/encyclopedia2-26/article_data")


def norm(s):
    s = s.replace("’", "'").replace("ſ", "s").replace("—", " ").replace("–", " ")
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)       # OCR line-end hyphen
    s = re.sub(r"[-_*#`|\\]", " ", s)
    return " " + re.sub(r"\s+", " ", s).strip().lower() + " "


PUNCT = re.compile(r"[,.;:()\[\]'\"!?]")


def key(label):
    return re.sub(r" +", " ", PUNCT.sub(" ", norm(label))).strip()


def corpus():
    vols = set()
    with open(HERE / "curated" / "curated_v5_links.tsv", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
            vols |= set(re.findall(r"\[([^\]\s]+)\]", r["source_citation"]))
    for v in sorted(vols):
        for md in sorted(glob.glob(str(RELAY / v / "*.md")) + glob.glob(str(RELAY / v / "*" / "*.md"))):
            yield v, norm(open(md, encoding="utf-8", errors="replace").read())
    for fp in sorted(EB.glob("EB.1[56]_*.jsonl")):
        buf = []
        for line in open(fp, encoding="utf-8"):
            d = json.loads(line)
            buf.append(d.get("body_text") or "")
        yield Path(fp).name.split("_")[0], norm("\n".join(buf))
    with open(HERE / "curated" / "curated_v5_census_headings.tsv", newline="") as f:
        yield "census_headings", norm("\n".join(r["heading"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)))


def main(d):
    d = Path(d)
    rows = []
    for fp in sorted((d / "drafts").glob("*.tsv")):
        with open(fp, newline="") as f:
            for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE):
                for col in ("alt_labels", "hidden_labels"):
                    for lab in filter(None, (x.strip() for x in r[col].split(";"))):
                        rows.append((r["concept_id"], col, lab))
    labels = {key(l) for _, _, l in rows if key(l)}
    A = ahocorasick.Automaton()
    for k in labels:
        for form in (k, k + "s", k + "es"):
            A.add_word(" " + form + " ", k)
    A.make_automaton()
    hits, where = defaultdict(int), defaultdict(set)
    for vol, text in corpus():
        text = PUNCT.sub(" ", text)
        text = re.sub(r" +", " ", text)
        for _, k in A.iter(text):
            hits[k] += 1
            where[k].add(vol)
    with open(d / "label_attestation.tsv", "w") as f:
        f.write("concept_id\tcolumn\tlabel\thits\tvolumes\n")
        for cid, col, lab in rows:
            k = key(lab)
            f.write(f"{cid}\t{col}\t{lab}\t{hits.get(k, 0)}\t{';'.join(sorted(where.get(k, ())))}\n")
    att = sum(1 for _, _, l in rows if hits.get(key(l)))
    print(f"{len(rows)} labels, {att} attested, {len(rows) - att} not found")


if __name__ == "__main__":
    main(sys.argv[1])
