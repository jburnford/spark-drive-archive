"""Build Qwen reading packets for v5 processes that are not yet covered.

usage: python3 industry_ontology/reading/qwen/build_sections.py OUT.jsonl [--only proc:a,proc:b] [--max-chars 36000]

One section per process and slice. Each holds the passages most likely to describe that process, taken from the key
works of the slice, with a passage id the answer must cite:
  s1840  Britannica 7th (1842) and 8th (1853-60) articles; Ure 1839; Ure-Hunt 1861
  s1890  Ure-Hunt 1878; Spons 1879-82; Thorpe 1890-93
  s1907  Thorpe 1912; Cd. 6320 (the trade's own report pages)
Passages are found by search terms (reading/qwen/process_terms.tsv: written on first run from the process label and
the products Cd. 6320 prints, then edited by hand), scored by term rarity and by a term printed as a headword.
Written in the format run_extract.py reads: {section_id, volume_id, headings, text, meta}.
"""
import argparse, bisect, csv, json, math, re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ONT = HERE.parent.parent
RELAY = Path("/home/jic823/ocr_relay_all")   # OCR relay copied out of a session scratchpad (2026-12-16)
EB = Path("/home/jic823/encyclopedia2-26/article_data")
MARK = re.compile(r"^(\d+)-{6,}\s*$", re.M)
VOLS = {
    "s1840": [("b2930345x", 1839, "Ure 1839"), ("b21780559_0001", 1861, "Ure-Hunt 1861 i"),
              ("b21780559_0002", 1861, "Ure-Hunt 1861 ii"), ("b21780559_0003", 1861, "Ure-Hunt 1861 iii")],
    "s1890": [("b21780560_0002", 1878, "Ure-Hunt 1878 ii"), ("b21780560_0004", 1878, "Ure-Hunt 1878 iv"),
              ("b21780572_0001", 1882, "Spons i"), ("b21780572_0002", 1882, "Spons ii"),
              ("b21713595_0001", 1890, "Thorpe 1890 i"), ("b21713595_0002", 1891, "Thorpe 1891 ii"),
              ("b21713595_0003", 1893, "Thorpe 1893 iii")],
    "s1907": [("dictionaryofappl01thoruoft", 1912, "Thorpe 1912 i"), ("b31355080_0002", 1912, "Thorpe 1912 ii"),
              ("b31355080_0003", 1912, "Thorpe 1912 iii"), ("b31355080_0004", 1912, "Thorpe 1912 iv"),
              ("b31355080_0005", 1912, "Thorpe 1912 v")],
}
CD = "cd6320_1912_final_report_census_of_production_1907"
STOP = set("""and or of the a an in on for to with by from other including incl etc making manufacture manufacturing
works work trade trades building making articles goods products not elsewhere specified kinds all sorts parts
general various sundry miscellaneous returned such as their its into out over under preparing preparation dressing
production repairing repair process processes""".split())
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def words(s):
    return [w for w in re.findall(r"[a-z][a-z\-']{2,}", s.lower()) if w not in STOP]


@lru_cache(maxsize=None)
def pages(vol):
    d = RELAY / vol
    md = sorted(d.glob("*/*.md")) or sorted(d.glob("*.md"))
    text = md[0].read_text(encoding="utf-8", errors="replace")
    cuts = list(MARK.finditer(text))
    if not cuts:   # no page markers: fixed-size chunks, scan page unknown
        return [(None, text[i:i + 5000]) for i in range(0, len(text), 5000)]
    out = [(0, text[:cuts[0].start()])]
    for a, b in zip(cuts, cuts[1:] + [None]):
        out.append((int(a.group(1)), text[a.end(): b.start() if b else len(text)]))
    return out


@lru_cache(maxsize=None)
def eb_articles():
    arts = []
    for fp in sorted(EB.glob("EB.1[56]_*.jsonl")):
        ed = "7th (1842)" if "EB.15" in fp.name else "8th (1853-60)"
        for line in open(fp, encoding="utf-8"):
            d = json.loads(line)
            if d.get("is_cross_reference") or len(d.get("body_text") or "") < 400:
                continue
            arts.append((ed, d))
    return arts


def windows(text, terms, width=1400, cap=9000):
    """Paragraph windows around term hits, merged, up to cap characters."""
    low = text.lower(); spans = []
    for t in terms:
        for m in re.finditer(re.escape(t), low):
            spans.append((max(0, m.start() - width), min(len(text), m.end() + width)))
    spans.sort(); merged = []
    for a, b in spans:
        if merged and a <= merged[-1][1]: merged[-1][1] = max(merged[-1][1], b)
        else: merged.append([a, b])
    out, n = [], 0
    for a, b in merged:
        if n >= cap: break
        piece = text[a:b][: cap - n]; out.append(piece); n += len(piece)
    return " […] ".join(out)


TOK = re.compile(r"[a-z][a-z']+")


class Index:
    """Inverted word index over one slice's documents (pages, or Britannica articles)."""

    def __init__(self, docs):
        self.docs, inv = docs, defaultdict(dict)
        for i, d in enumerate(docs):
            for w, c in Counter(TOK.findall(d["text"][:20000].lower())).items():
                inv[w][i] = c
        self.inv, self.vocab, self.cache = inv, sorted(inv), {}

    def postings(self, term):
        """{doc: count}; a word matches by prefix (ship -> ships, shipbuilding), a phrase by substring."""
        if term not in self.cache:
            out = Counter()
            if " " in term or "-" in term:
                for i, d in enumerate(self.docs):
                    c = d["text"].lower().count(term)
                    if c: out[i] = c
            else:
                j = bisect.bisect_left(self.vocab, term)
                while j < len(self.vocab) and self.vocab[j].startswith(term):
                    for i, c in self.inv[self.vocab[j]].items(): out[i] += c
                    j += 1
            self.cache[term] = out
        return self.cache[term]

    def search(self, terms, heads, top=40):
        N, sc = len(self.docs), Counter()
        for t in terms:
            p = self.postings(t)
            if not p: continue
            idf = math.log(N / (1 + len(p)))
            for i, c in p.items(): sc[i] += idf * min(c, 6)
        best = sc.most_common(top)
        out = []
        for i, s in best:
            d = self.docs[i]
            hw = d.get("headword", "").lower()
            if any(h and (hw == h or hw.startswith(h)) for h in heads): s += 40
            elif any(re.search(r"(^|\n)\s*\**" + re.escape(h.upper()), d["text"]) for h in heads if h): s += 25
            out.append((s, d))
        return sorted(out, key=lambda x: -x[0])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--only"); ap.add_argument("--max-chars", type=int, default=36000)
    a = ap.parse_args()
    procs = {p["process_id"]: p for p in rd(ONT / "curated/curated_v5_processes.tsv")}
    trades = {t["trade_id"]: t for t in rd(ONT / "curated/curated_v5_trades.tsv")}
    places = defaultdict(list)
    for x in rd(ONT / "curated/curated_v5_process_trades.tsv"): places[x["process_id"]].append(x)
    cov = {c["process_id"]: c for c in rd(ONT / "build/v5_coverage.tsv") if c["process_id"]}
    links = defaultdict(list)
    for l in rd(ONT / "curated/curated_v5_links.tsv"): links[l["process_id"]].append(l)
    leads = defaultdict(list)
    for r in rd(ONT / "curated/curated_v5_reading_list.tsv"):
        for c in r["process_candidates"].split(";"):
            if c.strip(): leads[c.strip()].append(r)

    # search terms: hand-edited table, seeded on first run
    tpath = HERE / "process_terms.tsv"
    if not tpath.exists():
        with open(tpath, "w", encoding="utf-8") as f:
            f.write("process_id\tprocess_label\tterms\theadwords\n")
            for pid, p in procs.items():
                prod = " ".join(x["printed_products"] for x in places[pid])
                ws = list(dict.fromkeys(words(p["process_label"])))
                extra = [w for w, _ in Counter(words(prod)).most_common(6) if w not in ws]
                f.write(f"{pid}\t{p['process_label']}\t{'; '.join(ws + extra)}\t{'; '.join(ws[:2])}\n")
    terms = {r["process_id"]: ([t.strip().lower() for t in r["terms"].split(";") if t.strip()],
                               [t.strip().lower() for t in r["headwords"].split(";") if t.strip()]) for r in rd(tpath)}

    want = [pid for pid, c in cov.items() if c["covered"] != "yes"]
    if a.only: want = [x for x in a.only.split(",") if x in procs]
    idx = {}
    for sl, vols in VOLS.items():
        docs = [{"volume": v, "year": yr, "work": short, "scan": sp, "text": tx} for v, yr, short in vols for sp, tx in pages(v)]
        if sl == "s1840":
            for ed, d in eb_articles():
                docs.append({"volume": f"EB.{'15' if ed.startswith('7') else '16'} {d['identifier']}", "year": 1842 if ed.startswith("7") else 1860,
                             "work": f"Britannica {ed} vol. {d['volume_num']} s.v. {d['headword']} p. {d['printed_page_start']}",
                             "scan": d["image_page_start"], "text": d["body_text"], "headword": d["headword"]})
        idx[sl] = Index(docs)
        print(sl, len(docs), "documents indexed", flush=True)

    # Cd. 6320: scan page of each trade's report, from the heading printed nearest its report page
    cdp = pages(CD)
    def cd_pages(tid):
        t = trades.get(tid)
        if not t or not t["report_page"].isdigit(): return []
        lab = re.sub(r"\s+", " ", t["trade_label"].upper())[:40]
        hits = [i for i, (sp, tx) in enumerate(cdp) if lab in re.sub(r"\s+", " ", tx.upper())]
        rp = int(t["report_page"])
        if not hits: return []
        i = min(hits, key=lambda i: abs((cdp[i][0] or 0) - rp - 8))
        return [i, i + 1, i + 2]

    n_sec = 0
    with open(a.out, "w", encoding="utf-8") as out:
        for pid in want:
            p, c = procs[pid], cov[pid]
            ts, hs = terms.get(pid, ([], []))
            if not ts: continue
            tid = p["home_trade_id"]
            for sl, vols in VOLS.items():
                if c.get(sl + "_expected") == "no": continue
                if int(c.get(sl + "_inputs") or 0) and int(c.get(sl + "_outputs") or 0): continue
                cands = [(sc, d) for sc, d in idx[sl].search(ts, hs) if sc > 8]
                passages, n = [], 0
                if sl == "s1907":
                    for i in cd_pages(tid):
                        if 0 <= i < len(cdp):
                            passages.append({"id": f"P{len(passages)+1}", "volume": CD, "year": 1912, "work": "Cd. 6320 (1912), Census of Production 1907",
                                             "scan": cdp[i][0], "text": cdp[i][1][:7000]}); n += len(passages[-1]["text"])
                for sc, d in cands:
                    if n >= a.max_chars or len(passages) >= 9: break
                    w = windows(d["text"], ts) or d["text"][:6000]
                    passages.append({"id": f"P{len(passages)+1}", "volume": d["volume"], "year": d["year"], "work": d["work"], "scan": d["scan"], "text": w})
                    n += len(w)
                if not passages: continue
                known = [f"{l['slice']} {l['direction']} {l['material_label']}" for l in links[pid]]
                lead = [f"{r['reading_id']}: {r['direction']} {r['relation']} {r['material_label']}" for r in leads[pid]]
                head = [f"PROCESS {pid}: {p['process_label']}",
                        f"TRADE {tid}: {trades.get(tid, {}).get('trade_label', '')}",
                        f"SLICE {sl}",
                        "PRODUCTS PRINTED IN CD. 6320: " + "; ".join(x["printed_products"] for x in places[pid] if x["printed_products"])[:600],
                        "ALREADY LINKED (do not repeat): " + ("; ".join(known) if known else "none"),
                        "LEADS TO DECIDE: " + ("; ".join(lead) if lead else "none")]
                body = "\n\n".join(f"=== {q['id']} | {q['volume']} | {q['work']} | printed {q['year']} | scan page {q['scan']} ===\n{q['text']}" for q in passages)
                sec = {"section_id": f"{pid}:{sl}", "volume_id": pid, "headings": [p["process_label"]], "text": "\n".join(head) + "\n\nPASSAGES\n\n" + body,
                       "meta": {"process_id": pid, "trade_id": tid, "slice": sl,
                                "passages": {q["id"]: {k: q[k] for k in ("volume", "year", "work", "scan")} for q in passages}}}
                out.write(json.dumps(sec, ensure_ascii=False) + "\n"); n_sec += 1
    print(f"{n_sec} sections for {len(want)} processes -> {a.out}")


if __name__ == "__main__":
    main()
