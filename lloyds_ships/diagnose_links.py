"""Why are entries of one Shipowners volume not linked to the next? Finds a name-free twin (same tons, build year, built place)."""
import csv, re, collections, difflib, sys, random
A, B = sys.argv[1:3]
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
def nname(s): return norm(re.sub(r"\b(the|of)\b", "", s.lower()).replace("&", "and"))
def surname(s):
    t = [w for w in re.findall(r"[A-Za-z']+", s) if len(w) > 2]; return norm(t[-1]) if t else ""
def contr(a, b):
    if not a or not b: return False
    if a == b: return True
    if a[0] != b[0]: return False
    s, l = sorted((a, b), key=len); it = iter(l)
    return (len(s) >= 3 and all(ch in it for ch in s)) or difflib.SequenceMatcher(None, a, b).ratio() >= 0.8
ship = {}
for r in csv.DictReader(open("ship_entries_linked.tsv"), delimiter="\t"): ship[r["entry_id"]] = r["ship_id"]
def load(v): return list(csv.DictReader(open(f"entries_{v}.tsv"), delimiter="\t"))
EA, EB = load(A), load(B)
shipsB = {ship[e["entry_id"]] for e in EB if e["entry_id"] in ship}
key = lambda e: (e["tons"], e["built_when"].strip())
idxB = collections.defaultdict(list)
for e in EB:
    if e["tons"].isdigit() and re.fullmatch(r"1[678]\d\d", e["built_when"].strip()): idxB[key(e)].append(e)
st = collections.Counter(); ex = collections.defaultdict(list)
for e in EA:
    linked = e["entry_id"] in ship and ship[e["entry_id"]] in shipsB
    if linked: st["linked"] += 1; continue
    if not (e["tons"].isdigit() and re.fullmatch(r"1[678]\d\d", e["built_when"].strip())): st["unlinked: tons or build year not read in A"] += 1; continue
    tw = [b for b in idxB[key(e)] if contr(norm(e["built_where"]), norm(b["built_where"]))]
    tw2 = [b for b in tw if contr(surname(e["master"]), surname(b["master"])) or contr(norm(e["owners"]), norm(b["owners"]))]
    if not tw2:
        c = "unlinked: no twin in B (same tons, year, place" + (", but none shares master or owner)" if tw else ")"); st[c] += 1; ex[c].append((e, None)); continue
    b = tw2[0]; na, nb = nname(e["ship_name"]), nname(b["ship_name"])
    if not e["ship_name"] or not b["ship_name"]: c = "twin found: one side has no ship name"
    elif na == nb: c = "twin found: SAME name, still not linked"
    elif difflib.SequenceMatcher(None, na, nb).ratio() >= 0.8: c = "twin found: name slightly different"
    elif na in nb or nb in na: c = "twin found: one name is part of the other"
    else: c = "twin found: names differ"
    st[c] += 1; ex[c].append((e, b))
n = len(EA); print(A, "->", B, n, "entries")
for c, k in st.most_common(): print(f"  {k:6d} {100*k/n:5.1f}%  {c}")
random.seed(1)
for c in ex:
    print("==", c)
    for e, b in random.sample(ex[c], min(7, len(ex[c]))):
        f = lambda x: f'{x["entry_id"]} [{x["name_basis"]}] {x["ship_name"]!r} {x["rig"]} | {x["master"]} | {x["tons"]} | {x["built_where"]} {x["built_when"]} | {x["owners"]} || raw: {x["name_rig_master"]!r}'
        print("  A", f(e)); 
        if b: print("  B", f(b), "| B linked to A-vol?", "-")
