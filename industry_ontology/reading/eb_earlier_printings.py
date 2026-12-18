"""Find the earliest Britannica edition that already printed the passage a v5 link quotes.

    python3 industry_ontology/reading/eb_earlier_printings.py --cited EB.11     # links quoting the 6th ed. (1823)

Text was carried from edition to edition, often unchanged, so a passage quoted from the 1823 printing may describe
the trade of 1797 or 1810. eligibility.why_not() does not count carried text for a slice; this tool finds it.

Two searches, over every edition earlier than the cited one (EB.1 1771 to the cited edition):
  - exact: 40-character probes of the quote (letters and digits only) in every article; the earlier article must then
    hold at least 90% of the quote's characters, matched block by block;
  - trigram: word trigrams of the quote against the same headword in each earlier edition, which survives the
    transcription differences between editions (Alicant / Alicante, sour / four); 0.6 or more counts.
The earliest edition passing either search is reported, and the earliest exact match beside it. Trigram matches
should be read by eye before use: a shared formula ("dissolved in a sufficient quantity of") can pass 0.6, and a
revised passage can pass while naming a different material.

Reads the Britannica article data in ARTICLES (not in the repository) and writes only pointers and scores:
reading/eb_earlier_printings_<code>.tsv. No text from the articles is written.
"""
import argparse
import csv
import glob
import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from check_quotes import loose  # noqa: E402

ARTICLES = "/home/jic823/encyclopedia2-26/article_data"
LINKS = HERE.parent / "curated" / "curated_v5_links.tsv"
EDITIONS = [("EB.1", "1st ed. (1771)"), ("EB.4", "2nd ed. (1778-83)"), ("EB.5", "3rd ed. (1797)"),
            ("EB.7", "Supplement to the 3rd ed. (1801)"), ("EB.9", "4th ed. (1810)"), ("EB.10", "5th ed. (1817)"),
            ("EB.11", "6th ed. (1823)"), ("EB.12", "Supplement to the 4th-6th eds. (1824)"), ("EB.15", "7th ed. (1842)"),
            ("EB.16", "8th ed. (1853-60)")]
PROBE, EXACT_MIN, TRIGRAM_MIN = 40, 0.9, 0.6

parts = lambda q: [p for p in re.split(r"\.\.\.|…", re.sub(r"<[^>]+>", " ", q)) if loose(p)]
words = lambda s: re.findall(r"[a-z]+|\d+", re.sub(r"<[^>]+>", " ", s).lower())
trigrams = lambda w: {tuple(w[i:i + 3]) for i in range(len(w) - 2)}
same_head = lambda a, b: re.sub(r"[^A-Z]", "", a.upper()) == re.sub(r"[^A-Z]", "", b.upper())


def articles(code):
    for f in sorted(glob.glob(f"{ARTICLES}/{code}_*.jsonl")):
        for line in open(f, encoding="utf-8"):
            yield json.loads(line)


def probes(quote):
    out = []
    for p in parts(quote):
        t = loose(p)
        out += [t[:PROBE], t[len(t) // 2 - PROBE // 2:len(t) // 2 + PROBE // 2], t[-PROBE:]] if len(t) > 3 * PROBE \
            else [t[:PROBE]]
    return list(dict.fromkeys(p for p in out if p))


def coverage(quote, text):
    """Share of the quote's characters found in text, each '...' part matched as a block."""
    ps = [loose(p) for p in parts(quote)]
    total, got = sum(map(len, ps)), 0
    for p in ps:
        if p in text:
            got += len(p)
            continue
        i = text.find(p[:30])
        if i < 0:
            j = text.find(p[-30:])
            i = j - len(p) + 30 if j >= 0 else -1
        if i >= 0:
            window = text[max(0, i - 50):i + len(p) + 50]
            got += sum(b.size for b in SequenceMatcher(None, p, window, autojunk=False).get_matching_blocks())
    return got / total if total else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cited", default="EB.11")
    a = ap.parse_args()
    codes = [c for c, _ in EDITIONS]
    earlier = codes[:codes.index(a.cited)]
    links = [l for l in csv.DictReader(open(LINKS, encoding="utf-8"), delimiter="\t")
             if re.search(rf"\[?{re.escape(a.cited)}[ \]/]", l["source_citation"])]
    head = {l["link_id"]: re.search(r"s\.v\. ([^,;\[]+)", l["source_citation"]).group(1).strip() for l in links}
    P = {l["link_id"]: probes(l["quote"]) for l in links}
    Q = {l["link_id"]: l["quote"] for l in links}
    T = {lid: trigrams(words(q)) for lid, q in Q.items()}
    best = {lid: {} for lid in Q}           # code -> (score, method, headword, volume, page, identifier)
    exact = {lid: {} for lid in Q}          # the same, exact matches only
    for code in earlier:
        for d in articles(code):
            body = d.get("body_text") or ""
            if len(body) < 40:
                continue
            lt, tg = None, None
            where = (d["headword"], d.get("volume_num"), d.get("printed_page_start"), d["identifier"])
            for lid in Q:
                if any((lt := lt or loose(body)) and p in lt for p in P[lid]):
                    c = coverage(Q[lid], lt)
                    if c >= EXACT_MIN and c > exact[lid].get(code, (0,))[0]:
                        exact[lid][code] = (round(c, 2), "exact", *where)
                    if c >= EXACT_MIN and c > best[lid].get(code, (0,))[0]:
                        best[lid][code] = (round(c, 2), "exact", *where)
                if same_head(d["headword"], head[lid]) and T[lid]:
                    tg = tg or trigrams(words(body))
                    c = len(T[lid] & tg) / len(T[lid])
                    if c >= TRIGRAM_MIN and c > best[lid].get(code, (0,))[0] and \
                            best[lid].get(code, (0, ""))[1] != "exact":
                        best[lid][code] = (round(c, 2), "trigram", *where)
        print("searched", code, file=sys.stderr)
    label = dict(EDITIONS)
    out = HERE / f"eb_earlier_printings_{a.cited.replace('.', '')}.tsv"
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["link_id", "cited", "cited_headword", "earliest_code", "earliest_edition", "headword", "volume",
                    "article_page", "identifier", "method", "score", "all_earlier",
                    "exact_code", "exact_edition", "exact_headword", "exact_volume", "exact_article_page",
                    "exact_identifier", "exact_score"])
        for l in links:
            b = best[l["link_id"]]
            first = next((c for c in earlier if c in b), None)
            row = [l["link_id"], a.cited, head[l["link_id"]]]
            if first:
                s, m, hw, vol, page, ident = b[first]
                row += [first, label[first], hw, vol or "", page or "", ident, m, s]
            else:
                row += [""] * 8
            row.append("; ".join(f"{c} {b[c][1]} {b[c][0]}" for c in earlier if c in b))
            e = exact[l["link_id"]]
            fe = next((c for c in earlier if c in e), None)
            if fe:
                s, _, hw, vol, page, ident = e[fe]
                row += [fe, label[fe], hw, vol or "", page or "", ident, s]
            else:
                row += [""] * 7
            w.writerow(row)
    n = sum(1 for l in links if best[l["link_id"]])
    print(f"{out.name}: {n} of {len(links)} quotes were printed in an earlier edition")


if __name__ == "__main__":
    main()
