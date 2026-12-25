"""Build grading items for a model: one per link, with its quote and the page text around it, never its grade.

usage: python3 -I industry_ontology/reading/qwen/grade/build_grade_items.py OUT.jsonl [--set pilot|LIST.txt]

--set pilot   every link with a review event (the adjudicated regression set), less those citing Cd. 6320 (a ProQuest
              text: never sent to OpenRouter) and those held out for the students (benchmark/holdout_v1.json).
The item is a "section" for reviews/.../or/run_extract.py: {section_id: link id, headings, text}. Its text gives the
process (label, definition and scope where written), trade, direction and role, material, period, citation, printing
year, the quote, and up to CONTEXT characters of the page on either side of it (OCR relay, or the Britannica article).
Grades, review notes, place and period notes are left out, so the model reads the passage, not our reading of it.
Items carry OCR excerpts: write OUT outside the repository.
"""
import argparse
import csv
import json
import re
import sys
from functools import lru_cache
from pathlib import Path

ONT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ONT)); sys.path.insert(0, str(ONT / "reading"))
from check_quotes import RELAY, EB, loose, volume_pages  # noqa: E402
import reviews as review_log  # noqa: E402
from eligibility import dating  # noqa: E402

CONTEXT = 1500
rd = lambda p: list(csv.DictReader(open(ONT / "curated" / p, encoding="utf-8"), delimiter="\t"))
SLICE = {"s1840": "1820-1869", "s1890": "1870-1899", "s1907": "1900-1912"}
ROLE = {("input", "transforms"): "input, transformed into the product",
        ("input", "uses_as_auxiliary"): "input, auxiliary to the work (not part of the product)",
        ("output", "main"): "output, the main product", ("output", "by_product"): "output, a by-product",
        ("output", ""): "output (rank not stated)"}


def mapped(text):
    """loose() of text, with the index in text of every loose character."""
    out, idx = [], []
    low = text.lower()
    for i, ch in enumerate(low):
        if ch.isalnum() and ch.isascii():
            out.append(ch); idx.append(i)
    return "".join(out), idx


def excerpt(text, quote):
    lt, idx = mapped(text)
    lq = loose(quote)
    for probe in (lq, lq[:60], lq[-60:]):
        if len(probe) >= 20 and (k := lt.find(probe)) >= 0:
            a, b = idx[k], idx[min(k + len(lq), len(idx)) - 1]
            lo, hi = max(0, a - CONTEXT), b + CONTEXT
            if "\n\n" in text[lo:hi]:     # the OCR keeps paragraphs: mark the quote's own
                p0 = text.rfind("\n\n", lo, a); p1 = text.find("\n\n", b, hi)
                p0 = lo if p0 < 0 else p0; p1 = hi if p1 < 0 else p1
                return (text[lo:p0].strip() + "\n\n<<PARAGRAPH OF THE QUOTE>>\n" + text[p0:p1].strip()
                        + "\n<<END OF PARAGRAPH>>\n\n" + text[p1:hi].strip()).strip()
            return text[lo:hi].strip()
    return ""


@lru_cache(maxsize=1)
def volume_index():
    """loose quote -> OCR relay volume, from the reading passes that proposed the links (citations of hand-added
    links often carry no volume id)."""
    csv.field_size_limit(10 ** 9)
    idx = {}
    for fp in sorted((ONT / "reading").glob("**/*.tsv")):
        for r in csv.DictReader(open(fp, encoding="utf-8"), delimiter="\t"):
            if r.get("source_volume_id") and r.get("quote"):
                idx[loose(r["quote"])[:80]] = r["source_volume_id"].strip()
    return idx


@lru_cache(maxsize=32)
def eb_articles(ident):
    arts = []
    for fp in EB.glob(f"*_{ident}.jsonl"):
        arts += [json.loads(l) for l in open(fp, encoding="utf-8")]
    return arts


def context(l):
    c = l["source_citation"]
    m = re.search(r"\[EB\.\d+\s+(\d{6,})\]", c)
    if m:
        for a in eb_articles(m.group(1)):
            if (x := excerpt(a["body_text"], l["quote"])):
                return x, f"Britannica article {a['headword']}"
        return "", "Britannica article not found"
    m = re.search(r"\[([^\]\s;]+)", c)
    vol = m.group(1) if m else volume_index().get(loose(l["quote"])[:80])
    pages = volume_pages(vol) if vol else None
    if not pages:
        return "", "no OCR for this source"
    sp = re.search(r"(?:scan p\.|scan|OCR scan p\.)\s*(\d+)", c)
    order = sorted(pages, key=lambda p: (str(p[0]) != (sp.group(1) if sp else ""),))
    for i, (scan, text) in enumerate(order):
        if (x := excerpt(text, l["quote"])):
            return x, f"scan page {scan}"
    return "", "quote not found in the OCR"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--set", default="pilot")
    a = ap.parse_args()
    links = {l["link_id"]: l for l in rd("curated_v5_links.tsv")}
    held = set(json.load(open(ONT / "benchmark" / "holdout_v1.json", encoding="utf-8"))["held_out_links"])
    if a.set == "pilot":
        ids = sorted(review_log.current())
    else:
        ids = [x.strip() for x in open(a.set) if x.strip()]
    ids = [i for i in ids if i in links and "6320" not in links[i]["source_citation"] and i not in held]
    procs = {p["process_id"]: p for p in rd("curated_v5_processes.tsv")}
    trades = {t["trade_id"]: t for t in rd("curated_v5_trades.tsv")}
    mats = {m["material_id"]: m for m in rd("curated_v5_materials.tsv")}
    defs = {d["concept_id"]: d for d in rd("curated_v5_definitions.tsv")}
    n_ctx = 0
    with open(a.out, "w", encoding="utf-8") as f:
        for i in ids:
            l = links[i]
            ctx, where = context(l)
            n_ctx += bool(ctx)
            lines = []
            if l["process_id"]:
                p = procs[l["process_id"]]; d = defs.get(l["process_id"], {})
                lines.append(f"PROCESS: {p['process_label']}")
                for k, lab in (("definition", "Definition"), ("scope_note", "Includes"), ("exclusion_note", "Excludes")):
                    if d.get(k):
                        lines.append(f"  {lab}: {d[k]}")
            if l["trade_id"]:
                lines.append(f"TRADE: {trades[l['trade_id']]['trade_label']}"
                             + ("" if l["process_id"] else " (the claim is made of the trade as a whole)"))
            role = ROLE.get((l["direction"], l["yield_kind"] if l["direction"] == "output" else l["relation"]), l["relation"])
            if l["role_basis"] == "draft":
                role += " (role proposed, not read in the source)"
            lines.append(f"DIRECTION AND ROLE: {role}")
            for m in [m.strip() for m in l["material_ids"].split(";") if m.strip() in mats]:
                d = defs.get(m, {})
                lines.append(f"MATERIAL: {mats[m]['material_label']}")
                for k, lab in (("definition", "Definition"), ("scope_note", "Includes"), ("exclusion_note", "Excludes")):
                    if d.get(k):
                        lines.append(f"  {lab}: {d[k]}")
            if l["material_label"] and l["material_label"].lower() not in {mats[m.strip()]["material_label"].lower()
                                                                          for m in l["material_ids"].split(";") if m.strip() in mats}:
                lines.append(f"  Named in the link as: {l['material_label']}")
            lines.append(f"PERIOD CLAIMED: {SLICE[l['slice']]}")
            lines.append(f"SOURCE: {l['source_citation']}")
            lines.append(f"PRINTED: {l['source_year']}")
            dt = dating(l)
            if dt["first_work"] and dt["first_from"] and dt["printed_from"] and dt["first_from"] < dt["printed_from"]:
                lines.append(f"FIRST PRINTED: {dt['first_from']} ({dt['first_work']}); this printing repeats that text")
            lines.append(f"QUOTE: {l['quote']}")
            lines.append(f"CONTEXT ({where}):\n{ctx}" if ctx else f"CONTEXT: none available ({where})")
            f.write(json.dumps({"section_id": i, "headings": [l["process_id"] or l["trade_id"]],
                                "text": "\n".join(lines)}, ensure_ascii=False) + "\n")
    print(f"{len(ids)} items, {n_ctx} with page context -> {a.out}")


if __name__ == "__main__":
    main()
