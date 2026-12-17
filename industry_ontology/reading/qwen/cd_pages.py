"""Pick the Cd. 6320 pages of each trade: its report text and its output and materials tables.

The report text runs from the trade's printed report page (curated_v5_trades.tsv report_page) to the page before the
next trade's. Printed pages are mapped to scan pages through the page numbers the OCR prints at the head of each
page (the offset is read locally, since the front matter and plates shift it). The tables are found by the trade's
name in capitals over a TABLE heading; Tables I and II (output, materials) are kept, the engine, power and employment
tables are not.
"""
import re
from collections import Counter

SKIP = re.compile(r"PERSONS EMPLOYED|CAPACITY OF ENGINES|HORSE-POWER|AVERAGE NUMBERS AT WORK|ELECTRICITY PURCHASED", re.I)


def offsets(cdp):
    """scan index -> printed page, from leading page numbers that agree with their neighbours."""
    raw = {}
    for i, (sp, tx) in enumerate(cdp):
        m = re.match(r"\s*(\d{1,4})", tx or "")
        if m: raw[i] = m.group(1)
    off = {}
    for i, s in raw.items():   # the head number may run into a second number ("457465"): try each prefix
        for k in range(len(s), 0, -1):
            off.setdefault(i, []).append(int(s[:k]) - i)
    out = {}
    for i in range(len(cdp)):
        near = Counter(o for j in range(i - 6, i + 7) for o in off.get(j, [])[:4])
        if near:
            o, n = near.most_common(1)[0]
            if n >= 4: out[i] = o
    return out   # printed = i + out[i]


def trade_pages(trades, cdp, cap_text=6, cap_tables=3):
    off = offsets(cdp)
    printed = {i + o: i for i, o in off.items()}
    order = sorted((int(t["report_page"]), tid) for tid, t in trades.items() if t["report_page"].isdigit())
    res = {}
    for k, (rp, tid) in enumerate(order):
        nxt = next((p for p, _ in order[k + 1:] if p > rp), rp + cap_text)
        span = [printed[p] for p in range(rp, min(nxt, rp + cap_text)) if p in printed]
        if rp in printed and nxt == rp:   # two trades share a report page
            span = [printed[rp]]
        lab = re.sub(r"\s+", " ", trades[tid]["trade_label"].upper())[:30]
        tabs = []
        for i, (sp, tx) in enumerate(cdp):
            if i in span: continue
            head = re.sub(r"\s+", " ", (tx or "")[:400]).upper()
            if lab in head and "TABLE" in head and not SKIP.search((tx or "")[:600]):
                tabs.append(i)
        res[tid] = span + tabs[:cap_tables]
    return res
