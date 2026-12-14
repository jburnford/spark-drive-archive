"""How many of the easy year-to-year pairs does the linker join?   python3 easy_pairs.py A B [A B ...]

An easy pair: a name that occurs once in volume A and once in volume B (the next year), with tons within 3%.
Such pairs are almost always one ship. For those left apart, prints which facts each side carries, and a sample."""
import csv, re, sys, collections, random
csv.field_size_limit(10**9)
norm = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())
sid = {}
for r in csv.DictReader(open("ship_entries_linked.tsv", encoding="utf-8"), delimiter="\t"): sid[r["entry_id"]] = r["ship_id"]
def load(v):
    es = list(csv.DictReader(open(f"entries_{v}.tsv", encoding="utf-8"), delimiter="\t"))
    by = collections.defaultdict(list)
    for e in es:
        if len(norm(e["ship_name"])) >= 4: by[norm(e["ship_name"])].append(e)
    return by
def t(e):
    return int(e["tons"]) if (e.get("tons") or "").isdigit() and int(e["tons"]) > 0 else None
args = sys.argv[1:]
random.seed(3)
for A, B in zip(args[::2], args[1::2]):
    a, b = load(A), load(B)
    pairs = []
    for n, xs in a.items():
        ys = b.get(n, [])
        if len(xs) == 1 and len(ys) == 1 and t(xs[0]) and t(ys[0]) and abs(t(xs[0]) - t(ys[0])) <= .03 * max(t(xs[0]), t(ys[0])): pairs.append((xs[0], ys[0]))
    apart = [(x, y) for x, y in pairs if sid.get(x["entry_id"]) != sid.get(y["entry_id"])]
    has = lambda e, k: bool((e.get(k) or "").strip())
    c = collections.Counter()
    for x, y in apart:
        c["B has year" if has(y, "built_when") else "B no year"] += 1
        c["A has year" if has(x, "built_when") else "A no year"] += 1
        c["tons identical" if t(x) == t(y) else "tons 1-3% apart"] += 1
    print(f"{A}->{B}: easy pairs {len(pairs):,}; joined {len(pairs) - len(apart):,} ({100 * (len(pairs) - len(apart)) / max(1, len(pairs)):.0f}%); left apart {len(apart):,}  {dict(c)}")
    for x, y in random.sample(apart, min(6, len(apart))):
        f = lambda e: f'{e["ship_name"][:16]:16} {e["tons"]:>5} m={e["master"][:12]:12} w={e["built_where"][:10]:10} y={e["built_when"][:6]:6} p={e.get("port_belonging_to","")[:9]}'
        print("    ", f(x), "|", f(y))
