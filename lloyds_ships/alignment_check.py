"""Do a ship's right-hand facts agree from one year to the next?   python3 alignment_check.py [dir] [A B ...]

Measured only on what the realignment does not touch: a ship name that occurs once in volume A and once in the next
volume B, with the same master's surname. Such a pair is nearly always one ship, and the facts printed beside it
(tons, where and when built, owners) seldom change in a year. When Chandra's right-hand block has drifted, the facts
belong to a neighbour and disagree. Prints, per pair of volumes, the share of such pairs whose facts agree.
dir: where the entries_*.tsv files are (default: here)."""
import csv, re, sys, collections, os
csv.field_size_limit(10**9)
args = sys.argv[1:]
D = args.pop(0) if args and os.path.isdir(args[0]) else "."
PAIRS = list(zip(args[::2], args[1::2])) or [("1834", "1835"), ("1835", "1836"), ("1837", "1838"), ("1838", "1839"), ("1840", "1841"), ("1844", "1845"), ("1845", "1846"),
    ("1849", "1850"), ("1851", "1852"), ("1853", "1854"), ("1856", "1857"), ("1857", "1858"), ("1858", "1859"), ("1860", "1861"), ("1863", "1864"), ("1864", "1865"),
    ("1866", "1867"), ("1867", "1868"), ("1868", "1869"), ("1869", "1870"), ("1870", "1871")]
norm = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())
def sur(m):
    w = re.findall(r"[A-Za-z']{3,}", m or "")
    return norm(w[-1])[:5] if w else ""
_c = {}
def load(v):
    if v in _c: return _c[v]
    by = collections.defaultdict(list)
    for r in csv.DictReader(open(f"{D}/entries_{v}.tsv", encoding="utf-8"), delimiter="\t"):
        if r["name_basis"] == "printed" or r["name_basis"] == "carried": by[norm(r["ship_name"])].append(r)
    _c[v] = {k: x[0] for k, x in by.items() if len(x) == 1 and len(k) >= 4}
    return _c[v]
def num(x):
    m = re.fullmatch(r"\d{2,5}", (x or "").strip()); return int(m.group()) if m else None
print(f"{'pair':11} {'ships':>6} {'tons≈':>6} {'year=':>6} {'where=':>7} {'owner=':>7}   (share of pairs with the fact on both sides)")
for a, b in PAIRS:
    A, B = load(a), load(b); n = 0; st = collections.Counter(); have = collections.Counter()
    for k, ra in A.items():
        rb = B.get(k)
        if not rb or not sur(ra["master"]) or sur(ra["master"]) != sur(rb["master"]): continue
        n += 1
        ta, tb = num(ra["tons"]), num(rb["tons"])
        if ta and tb: have["t"] += 1; st["t"] += abs(ta - tb) <= 0.03 * max(ta, tb)
        ya, yb = ra["built_when"], rb["built_when"]
        if re.fullmatch(r"1[678]\d\d", ya) and re.fullmatch(r"1[678]\d\d", yb): have["y"] += 1; st["y"] += ya == yb
        wa, wb = norm(ra["built_where"])[:3], norm(rb["built_where"])[:3]
        if wa and wb: have["w"] += 1; st["w"] += wa == wb
        oa, ob = norm(ra["owners"])[:4], norm(rb["owners"])[:4]
        if oa and ob: have["o"] += 1; st["o"] += oa == ob
    f = lambda k: f"{100 * st[k] / have[k]:5.1f}%" if have[k] else "    - "
    print(f"{a}→{b:6} {n:6} {f('t'):>6} {f('y'):>6} {f('w'):>7} {f('o'):>7}")
