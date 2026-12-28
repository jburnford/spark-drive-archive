#!/usr/bin/env python3
"""Join the Board of Trade Journal's news items on goods into sections for Qwen.

    python3 industry_ontology/reading/qwen/build_botj_sections.py [--from 1886] [--to 1914]

Reads build/botj/botj_items.jsonl.gz (scripts/parse_board_of_trade_journal.py). Only class `read` is sent: openings, tariffs, returns and
notices are not. An item must name goods at least twice. Items keep their order and are never mixed across issues; a long item is split
between paragraphs. Each item starts with a line "[p. N] country | title", where N is the scan page on which the item begins.
Writes build/botj/sections.jsonl: section_id, volume_id, issue_date, intro, page_from, page_to, words, text, items (the line each starts on).
"""
import argparse, gzip, json, re
from collections import Counter
from itertools import groupby
from pathlib import Path

from build_econ_history import GOODS, ROOT

BOTJ = ROOT / "build" / "botj"


def pieces(item, size):
    """The item's paragraphs in runs of up to `size` words; a single longer paragraph is cut between sentences."""
    paras = [re.sub(r"\s+", " ", p).strip() for p in item["text"].split("\n")]
    paras = [p for p in paras if p and p != "---"]
    units = [u for p in paras for u in (re.split(r"(?<=[.;]) (?=[A-Z])", p) if len(p.split()) > size else [p])]
    cur, n = [], 0
    for u in units:
        w = len(u.split())
        if cur and n + w > size:
            yield cur
            cur, n = [], 0
        cur.append(u); n += w
    if cur:
        yield cur


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--from", dest="y0", type=int, default=1886); ap.add_argument("--to", type=int, default=1914)
    ap.add_argument("--words", type=int, default=1100); ap.add_argument("--out", default=str(BOTJ / "sections.jsonl"))
    a = ap.parse_args()
    c = Counter()

    def wanted():
        with gzip.open(BOTJ / "botj_items.jsonl.gz", "rt", encoding="utf-8") as fh:
            for d in map(json.loads, fh):
                if d["class"] != "read" or not a.y0 <= int(d["date"][:4]) <= a.to:
                    continue
                keep = len(GOODS.findall(d["text"])) >= 2
                c["items sent" if keep else "items without goods"] += 1
                if keep:
                    yield d

    with open(a.out, "w", encoding="utf-8") as out:
        for vol, group in groupby(wanted(), key=lambda d: d["volume_id"]):
            k, lines, marks, n, pages, date = 0, [], [], 0, [], ""

            def close():
                nonlocal k, lines, marks, n, pages
                if lines:
                    t = "\n".join(lines); w = len(t.split()); c["sections"] += 1; c["words"] += w
                    out.write(json.dumps({"section_id": f"{vol}#s{k}", "volume_id": vol, "issue_date": date, "intro": f"Board of Trade Journal, {date}.",
                                          "page_from": min(pages), "page_to": max(pages), "words": w, "text": t, "items": marks}, ensure_ascii=False) + "\n")
                    k += 1
                lines, marks, n, pages = [], [], 0, []

            for d in group:
                date = d["date"]
                head = f"[p. {d['page_from']}] " + " | ".join(x for x in (d["place"], d["title"]) if x)   # not the sorted source: Qwen copied it even when wrong
                for run in pieces(d, a.words):
                    w = sum(len(u.split()) for u in run)
                    if n and n + w > a.words:
                        close()
                    marks.append({"line": len(lines), "item_id": d["item_id"], "place": d["place"], "quoted_from": d["quoted_from"]})
                    lines += [head.strip()] + run; n += w; pages += [d["page_from"], d["page_to"]]
            close()
    print(dict(c)); print(a.out)


if __name__ == "__main__":
    main()
