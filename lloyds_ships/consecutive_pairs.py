"""How many ships of each volume are found again in the next volume of its series?   python3 consecutive_pairs.py [linked.tsv] [other_linked.tsv]

With one file: per consecutive pair of volumes, the ships of the first that the linker also finds in the second, as a
share of the first. With two files: both, side by side (before / after)."""
import csv, sys, collections
csv.field_size_limit(10**9)
sys.argv += [] if len(sys.argv) > 1 else ["ship_entries_linked.tsv"]
import importlib.util
spec = importlib.util.spec_from_file_location("ev", "evaluate_links.py")
SER = None
try:
    src = open("link_ships.py", encoding="utf-8").read()
    ns = {}; exec(src[src.index("ALL_VOLS ="):src.index("ap = argparse")], ns); SER = ns["SERIES"]
except Exception as e: sys.exit(f"cannot read SERIES from link_ships.py: {e}")
def stats(path):
    ships = collections.defaultdict(set)
    for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"): ships[r["vol"]].add(r["ship_id"])
    out = {}
    for ser in SER:
        for a, b in zip(ser, ser[1:]):
            if a in ships and b in ships: out[(a, b)] = (len(ships[a]), len(ships[a] & ships[b]))
    return out
files = sys.argv[1:3]
S = [stats(f) for f in files]
tot = [0] * len(S)
for k in S[0]:
    row = f"{k[0]:>7}→{k[1]:7}"
    for i, s in enumerate(S):
        n, c = s.get(k, (0, 0)); tot[i] += c; row += f"  {c:6,} of {n:6,} ({100 * c / max(n, 1):4.1f}%)"
    if len(S) == 2: row += f"  {S[1].get(k, (0, 0))[1] - S[0][k][1]:+6,}"
    print(row)
print("total ship links between consecutive volumes:", "  ".join(f"{t:,}" for t in tot))
