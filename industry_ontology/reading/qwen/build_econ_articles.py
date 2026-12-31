#!/usr/bin/env python3
"""Cut whole issues of The Economist (every article, not only the market reports) into sections for a first reading by Qwen.

    python3 build_econ_articles.py articles.jsonl --out sections.jsonl [--first "4 October 1856,21 May 1898"]

Input: rows of economist_articles.tsv.gz as JSON lines. The table's own section label is kept but never used to choose: in about one
issue in ten the leaders are filed as "statistics". A paragraph is kept when it is running prose; a section when it names goods, works,
crops or ways of carriage. Price lists, tables and adverts fall out by those tests. Each paragraph's page is marked [p. N].
"""
import argparse, json, re
from collections import Counter

SMALL = re.compile(r"\b(the|of|and|in|to|a|has|have|been|was|were|is|are|for|from|by|with|on|at|which|that|than|as|per|sold|quoted)\b", re.I)
GOODS = re.compile(r"\b(cotton|wool\w*|worsteds?|flax|linens?|jute|hemp|silks?|sugar|beet\w*|canes?|molasses|tea|coffee|cocoa|rice|spices?|pepper|ginger|"
    r"corn|wheat|barley|oats|maize|flour|grain|cattle|sheep|meat|mutton|provisions|butter|cheese|bacon|cod|fish\w*|wines?|spirits|rum|hops|tobacco|"
    r"oils?|linseed|rape\w*|cotton ?seed|palm|copra|olives?|tallow|petroleum|naphtha|paraffin|turpentine|rosin|tar|hides|skins|leather|bark|gambier|"
    r"cutch|indigo|cochineal|madder|dye\w*|logwood|saltpetre|nitrates?|soda|alkali|sulph\w+|pyrites|guano|phosphates?|manures?|timber|deals|teak|"
    r"mahogany|pine|iron|steel|ores?|copper|tin|lead|spelter|zinc|quicksilver|gold|silver|coals?|coke|collier\w+|rubber|gutta|gums?|shellac|bones|"
    r"ivory|paper|rags|esparto|pulp|soap|glass|drugs|quinine|cinchona|opium|camphor|mohair|crops?|harvests?|plantations?|mines?|railways?|canals?|"
    r"harbours?|factor(?:y|ies)|mills?|furnaces?|freights?|shipments|drought|cultivation|land|emigra\w+|coolies|labour|duties|tariffs?)\b", re.I)

ap = argparse.ArgumentParser(); ap.add_argument("articles"); ap.add_argument("--out", required=True)
ap.add_argument("--first", default=""); ap.add_argument("--words", type=int, default=1100)
a = ap.parse_args(); first = [x.strip() for x in a.first.split(",") if x.strip()]
c, out = Counter(), []
for line in open(a.articles, encoding="utf-8"):
    r = json.loads(line); page = int(r["scan_page"] or 0); keep = []
    for para in re.sub(r"<table.*?</table>", " ", r["text"], flags=re.S | re.I).split("\n"):
        start = page
        marks = re.findall(r"⟦p(\d+)⟧", para)
        if marks:
            start = int(marks[0]) if para.lstrip().startswith("⟦") else page
            page = int(marks[-1])
        p = re.sub(r"\s+", " ", re.sub(r"⟦p\d+⟧", "", para)).strip()
        w = p.split(); n = len(w)
        if n < 14 or p.startswith(("|", "[table]", "Table with", "Large table")) or len(SMALL.findall(p)) < 0.12 * n:
            c["paragraphs left out"] += 1; continue
        keep.append((start, p, n))
    chunk, size, k = [], 0, 0
    def flush():
        global out
        if not chunk: return
        text = "\n".join(f"[p. {s}]\n{p}" for s, p, _ in chunk)
        g = len(GOODS.findall(text))
        if g < 3: c["sections without goods"] += 1; return
        out.append({"section_id": f"{r['volume_id']}#{r['art_no']}.{k}", "volume_id": r["volume_id"], "issue_date": r["date"], "review_year": r["year"],
                    "heading": r["title"], "label": r["section"], "page_from": chunk[0][0], "words": sum(x[2] for x in chunk), "text": text,
                    "intro": f"The Economist, {r['date']}. Article: {r['title']}"})
    for x in keep:
        if chunk and size + x[2] > a.words:
            flush(); chunk, size, k = [], 0, k + 1
        chunk.append(x); size += x[2]
    flush()
out.sort(key=lambda s: (first.index(s["issue_date"]) if s["issue_date"] in first else 99))
with open(a.out, "w", encoding="utf-8") as h:
    for s in out: h.write(json.dumps(s, ensure_ascii=False) + "\n")
print(len(out), "sections", sum(s["words"] for s in out), "words", dict(c)); print(Counter(s["label"] for s in out))
print({d: sum(s["issue_date"] == d for s in out) for d in first})
