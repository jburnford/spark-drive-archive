#!/usr/bin/env python3
"""Cut the prose of The Economist's annual "Commercial History and Review" into sections for Qwen.

    python3 industry_ontology/reading/qwen/build_econ_history.py --ocr-root <ocr_13 tree> [--ocr-root <another>]

Reads the issues that parse_economist.py marks `commercial_history` in build/economist/economist_issues.tsv.
Tables are left out (they are for a table reader). A paragraph is kept when it is running prose and stands in a
section that names goods: the money market, bank and company sections are dropped by the test on goods, not by heading,
because the headings are often lost. Writes build/econ_history/sections.jsonl, one line per section:
section_id, volume_id, review_year, issue_date, heading, first and last scan page, words, text (each page marked [p. N]).
"""
import argparse, csv, glob, gzip, json, multiprocessing, re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PAGE = re.compile(r"^(\d+)-{20,}\s*$")
# goods, raw materials and works: a section must name several to be sent
GOODS = re.compile(r"\b(cotton|wool|woollen|worsted|flax|linen|jute|hemp|silk|sugar|tea|coffee|cocoa|rice|spices?|pepper|ginger|"
    r"cinnamon|cloves|nutmegs|pimento|cassia|corn|wheat|barley|oats|maize|flour|cattle|meat|provisions|butter|cheese|bacon|wines?|spirits|"
    r"brandy|rum|tobacco|oils?|oil-?seeds?|linseed|rape|cottonseed|palm|kernels|copra|olive|tallow|petroleum|paraffin|turpentine|rosin|resin|tar|"
    r"hides|skins|leather|bark|valonia|gambier|sumach|cutch|myrobalams|indigo|cochineal|madder|dyes?|dyewoods?|logwood|alizarine?|saltpetre|nitrate|"
    r"soda|alkali|bleaching|potash|sulphur|brimstone|pyrites|sulphate|ammonia|guano|phosphates?|manures?|timber|deals|teak|mahogany|oak|pine|"
    r"iron|steel|ores?|copper|tin|lead|spelter|zinc|quicksilver|coals?|colliery|rubber|caoutchouc|gutta|gums?|shellac|lac|bones|ivory|"
    r"paper|rags|esparto|wood ?pulp|soap|glass|drugs|quinine|cinchona|opium|camphor|alpaca|mohair|coir|bristles|feathers|furs?|ships?|shipbuilding)\b", re.I)
SMALL = re.compile(r"\b(the|of|and|in|to|a|has|have|been|was|were|is|for|from|by|with|on|at|which|that|than|as)\b", re.I)


def paragraphs(text):
    """(page, heading, paragraph) for each prose paragraph; tables, captions and lists of names are skipped."""
    page, head, buf, table = 0, "", [], 0
    def flush():
        p = re.sub(r"\s+", " ", " ".join(buf)).strip(); buf.clear()
        n = len(p.split())
        # prose has small words; captions, adverts and lists of figures have few
        if n >= 15 and len(SMALL.findall(p)) >= 0.18 * n and sum(c.isdigit() for c in p) < 0.12 * len(p):
            return p
    for line in text.splitlines():
        s = line.strip()
        m = PAGE.match(s)
        opens, closes = len(re.findall(r"<table", s, re.I)), len(re.findall(r"</table", s, re.I))
        if m or not s or s.startswith("#") or opens or table or s.startswith("|"):
            p = flush()
            if p:
                yield page, head, p
            if m:
                page, table = int(m.group(1)), 0   # a table never runs past its page
            elif s.startswith("#"):
                head = s.strip("#* ").strip()[:120]
            table = max(0, table + opens - closes)
            continue
        buf.append(s)
    p = flush()
    if p:
        yield page, head, p


def sections(paras, size):
    """Join paragraphs in order up to `size` words; a new section carries the last heading seen."""
    cur, n = [], 0
    for x in paras:
        w = len(x[2].split())
        if cur and n + w > size:
            yield cur
            cur, n = [], 0
        cur.append(x); n += w
    if cur:
        yield cur


def one(job):
    v, roots, size = job
    f = next((g for root in roots for g in glob.glob(f"{root}/**/{v['volume_id']}/*.md.gz", recursive=True)), None)
    if f is None:
        return None
    rows = []
    for i, sec in enumerate(sections(paragraphs(gzip.open(f, "rt", encoding="utf-8").read()), size)):
        body, last = [], None
        for pg, head, p in sec:
            if (pg, head) != last:
                body.append(f"[p. {pg}]" + (f" {head}" if head else ""))
                last = (pg, head)
            body.append(p)
        t = "\n".join(body); w = len(t.split())
        hits = GOODS.findall(t)
        kept = len(hits) >= max(3, 0.002 * w) and len({h.lower() for h in hits}) >= 2
        rows.append((kept, {"section_id": f"{v['volume_id']}#{i}", "volume_id": v["volume_id"], "review_year": int(v["year"]) - 1,
                    "issue_date": v["date"], "heading": sec[0][1], "page_from": sec[0][0], "page_to": sec[-1][0], "words": w, "text": t}))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ocr-root", action="append", required=True)
    ap.add_argument("--words", type=int, default=1100)
    ap.add_argument("--out", default=str(ROOT / "build" / "econ_history" / "sections.jsonl"))
    a = ap.parse_args()
    vols = [r for r in csv.DictReader(open(ROOT / "build/economist/economist_issues.tsv", encoding="utf-8"), delimiter="\t")
            if r["kind"] == "commercial_history"]
    c = Counter()
    with multiprocessing.get_context("fork").Pool(min(8, multiprocessing.cpu_count())) as pool, \
            open(a.out, "w", encoding="utf-8") as out, open(a.out + ".dropped", "w", encoding="utf-8") as drop:
        for v, rows in zip(vols, pool.imap(one, [(v, a.ocr_root, a.words) for v in vols])):   # imap keeps the order
            if rows is None:
                print("NO OCR", v["volume_id"]); c["missing"] += 1; continue
            for kept, r in rows:
                c["sections" if kept else "dropped sections"] += 1
                c["words" if kept else "dropped words"] += r["words"]
                (out if kept else drop).write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"{v['volume_id']}: {sum(r['words'] for _, r in rows):,} words of prose, "
                  f"{sum(r['words'] for k, r in rows if k):,} sent")
    print(dict(c))


if __name__ == "__main__":
    main()
