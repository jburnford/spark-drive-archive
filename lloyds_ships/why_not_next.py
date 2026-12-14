"""Why do ships of volume A not continue into volume B (the next year)?   python3 why_not_next.py A B [A B ...]

For every ship with an entry in A and none in B, looks in B under the same name (exact, or one letter apart):
  B_same_tons_unlinked   B has an entry of that name with tons within 3%, sitting in another ship id: the linker
                         left them apart. Split further by what disagrees (build year > 2 apart, place built,
                         master), or "nothing disagrees" (too little shared evidence to reach the threshold).
  B_same_name_tons_off   B has the name, but every such entry's tons differ by more than 3%
  name_in_B_ocr_only     no parsed entry of that name in B, but the name is in B's OCR text (row lost in parsing,
                         or name read differently in the entry)
  not_found_in_B         the name is nowhere in B: the ship left the register, the page is missing, or the name was
                         misread beyond a letter
Also reports how many A ships are 'one-entry stubs' (an id holding only that A entry)."""
import csv, re, sys, collections, glob, difflib, os
csv.field_size_limit(10**9)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import locate_entry as L
norm = lambda s: re.sub(r"[^a-z]", "", (s or "").lower())
def surname(s):
    t = [w for w in re.findall(r"[A-Za-z']+", s or "") if len(w) > 2]; return norm(t[-1]) if t else ""
def contr(a, b):
    if not a or not b: return None
    if a == b: return True
    if a[0] != b[0]: return False
    s, l = sorted((a, b), key=len); it = iter(l)
    if len(s) >= 3 and all(ch in it for ch in s): return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= .8
def yr(e):
    m = re.fullmatch(r"1[678]\d\d", (e.get("built_when") or "").strip()); return int(m.group()) if m else None
def tons(e):
    t = e.get("tons") or ""; return int(t) if t.isdigit() and int(t) > 0 else None
ships = collections.defaultdict(list); sid = {}
for r in csv.DictReader(open("ship_entries_linked.tsv", encoding="utf-8"), delimiter="\t"): ships[r["ship_id"]].append(r); sid[r["entry_id"]] = r["ship_id"]
args = sys.argv[1:]
for A, B in zip(args[::2], args[1::2]):
    Aent = {e["entry_id"]: e for e in csv.DictReader(open(f"entries_{A}.tsv", encoding="utf-8"), delimiter="\t")}
    Bent = list(csv.DictReader(open(f"entries_{B}.tsv", encoding="utf-8"), delimiter="\t"))
    byB = collections.defaultdict(list)
    for e in Bent: byB[norm(e["ship_name"])].append(e)
    Bkeys = list(byB)
    ocr = " ".join(norm(re.sub(r"<[^>]+>", " ", open(f, encoding="utf-8").read())) for f in glob.glob(f"{L.vdir(B)}/p*/*/*.md"))
    inA = [s for s, es in ships.items() if any(e["vol"] == A for e in es)]
    miss = [s for s in inA if not any(e["vol"] == B for e in ships[s])]
    c = collections.Counter(); sub = collections.Counter()
    for s in miss:
        a = Aent[next(e["entry_id"] for e in ships[s] if e["vol"] == A)]
        n = norm(a["ship_name"])
        if len(n) < 3: c["A name unreadable"] += 1; continue
        names = [n] + [k for k in difflib.get_close_matches(n, Bkeys, n=4, cutoff=.88) if k != n] if len(n) >= 5 else [n]
        cands = [e for k in names for e in byB.get(k, [])]
        ta = tons(a)
        close = [e for e in cands if ta and tons(e) and abs(tons(e) - ta) <= .03 * max(ta, tons(e))]
        if close:
            c["B_same_tons_unlinked"] += 1
            e = close[0]; why = []
            if yr(a) and yr(e) and abs(yr(a) - yr(e)) > 2: why.append("year")
            if len(norm(a["built_where"])) > 2 and len(norm(e["built_where"])) > 2 and contr(norm(a["built_where"]), norm(e["built_where"])) is False: why.append("place")
            ma, mb = surname(a["master"]), surname(e["master"])
            if ma and mb and not contr(ma, mb): why.append("master")
            if len(close) > 1: why.append("several_in_B")
            sub[" + ".join(why) or "nothing disagrees"] += 1
        elif cands: c["B_same_name_tons_off"] += 1
        elif n in ocr: c["name_in_B_ocr_only"] += 1
        else: c["not_found_in_B"] += 1
    stubs = sum(1 for s in miss if len(ships[s]) == 1)
    print(f"\n{A} -> {B}: {len(inA):,} ships in {A}; {len(miss):,} ({100*len(miss)/len(inA):.0f}%) not in {B}; of those {stubs:,} are one-entry ids")
    for k, v in c.most_common(): print(f"   {k:24} {v:6,}  ({100*v/len(inA):.1f}% of {A})")
    print("   B_same_tons_unlinked, what disagrees:", ", ".join(f"{k} {v:,}" for k, v in sub.most_common(8)))
