"""Why is a ship in volume A not in volume B, the next year?   python3 trace_missing.py A B [N] [SEED]

Takes N ships (default 60) that have an entry in A, none in B, and an entry in a later volume, so they should be in B
(a ship that skips a year and comes back). For each, looks for it in B and sorts it:
  link_miss      B has a parsed entry with the same name (or one letter apart) and a build year within 2: the
                 linker left it out (the reason is shown: tons, place, year)
  ocr_not_parsed the name is in B's OCR text but in no parsed entry of B: the parser dropped the row
  not_in_ocr     the name is nowhere in B's OCR text: the page is missing, the row was not read, or the name was
                 misread beyond recognition. The page it should be on is estimated from its alphabetical
                 neighbours in B, for checking against the image.
Writes trace_<A>_<B>.tsv."""
import csv, re, glob, sys, random, collections, difflib, os
csv.field_size_limit(10**9)
A, B = sys.argv[1], sys.argv[2]
N = int(sys.argv[3]) if len(sys.argv) > 3 else 60
random.seed(int(sys.argv[4]) if len(sys.argv) > 4 else 1)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_entry as L

norm = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())
ships = collections.defaultdict(list)
for r in csv.DictReader(open("ship_entries_linked.tsv", encoding="utf-8"), delimiter="\t"): ships[r["ship_id"]].append(r)
order = [r[0] for r in L.__dict__.get("ORDER", [])]
vols_year = lambda v: int(v[:4])
cand = []
for s, es in ships.items():
    vs = {e["vol"] for e in es}
    if A in vs and B not in vs and any(vols_year(v) > vols_year(B) and v[4:] == B[4:] for v in vs):
        a = next(e for e in es if e["vol"] == A)
        if norm(a["ship_name"]) and len(norm(a["ship_name"])) >= 4: cand.append((s, a, es))
print(f"{A}->{B}: {len(cand):,} ships skip {B} and come back later; sampling {min(N, len(cand))}")
sample = random.sample(cand, min(N, len(cand)))

Bent = list(csv.DictReader(open(f"entries_{B}.tsv", encoding="utf-8"), delimiter="\t"))
byname = collections.defaultdict(list)
for e in Bent: byname[norm(e["ship_name"])].append(e)
d = L.vdir(B)
ocr = {}
for f in sorted(glob.glob(f"{d}/p*/*/*.md")): ocr[f.split("/")[1]] = re.sub(r"<[^>]+>", " ", open(f, encoding="utf-8").read())
ocr_norm = {c: norm(t) for c, t in ocr.items()}
sid_of = {e["entry_id"]: s for s, es in ships.items() for e in es}
# B entries in book order, to place a missing ship between its alphabetical neighbours
Bsorted = sorted((norm(e["ship_name"]), i) for i, e in enumerate(Bent) if norm(e["ship_name"]))
keys = [k for k, i in Bsorted]
import bisect
out = []; cnt = collections.Counter()
for s, a, es in sample:
    n = norm(a["ship_name"]); y = a["built_year"] or a["built_when"]
    hits = [e for k in [n] + [k for k in difflib.get_close_matches(n, byname.keys(), n=5, cutoff=.85) if k != n] for e in byname.get(k, [])]
    def yr(e):
        m = re.search(r"1[678]\d\d", e["built_when"] or ""); return int(m.group()) if m else None
    ya = int(y) if y and y.isdigit() else None
    near = [e for e in hits if not ya or not yr(e) or abs(yr(e) - ya) <= 2]
    later = next(e for e in sorted(es, key=lambda e: e["year"]) if vols_year(e["vol"]) > vols_year(B))
    row = {"ship": s, "name": a["ship_name"], "built": y, "tons_A": a["tons"], "place_A": a["built_where"], "tons_later": later["tons"], "later_vol": later["vol"]}
    if near:
        e = near[0]; other = sid_of.get(e["entry_id"])
        row.update(kind="link_miss", B_entry=e["entry_id"], B_name=e["ship_name"], B_tons=e["tons"], B_place=e["built_where"], B_built=e["built_when"],
                   B_ship_vols=" ".join(sorted({x["vol"] for x in ships.get(other, [])})))
    else:
        chunks = [c for c, t in ocr_norm.items() if n in t]
        if chunks:
            row.update(kind="ocr_not_parsed", B_chunk=" ".join(chunks))
            t = ocr[chunks[0]]; m = re.search(re.escape(a["ship_name"].split()[0]), t)
            row["B_ocr_context"] = re.sub(r"\s+", " ", t[m.start() - 80:m.start() + 220]) if m else ""
        else:
            row["kind"] = "not_in_ocr"
            j = bisect.bisect_left(keys, n)
            nb = [Bent[Bsorted[k][1]] for k in (j - 1, j) if 0 <= k < len(Bsorted)]
            locs = []
            for e in nb:
                try:
                    l = L.locate(e["entry_id"])
                    if l: locs.append(f"{e['ship_name']}@p{l[2]}")
                except Exception as ex: locs.append(f"{e['ship_name']}@?")
            row["B_neighbours"] = " | ".join(locs)
    cnt[row["kind"]] += 1; out.append(row)
cols = ["kind", "ship", "name", "built", "tons_A", "place_A", "later_vol", "tons_later", "B_entry", "B_name", "B_tons", "B_place", "B_built", "B_ship_vols", "B_chunk", "B_ocr_context", "B_neighbours"]
with open(f"trace_{A}_{B}.tsv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, cols, delimiter="\t", extrasaction="ignore"); w.writeheader(); w.writerows(out)
print(dict(cnt))
