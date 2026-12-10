"""TEST: can a ship's id be made from what the register prints about it, so the id does not depend on a run of the linker?
A ship's fixed facts are its name, the year and place it was built, and (less fixed) its tonnage.
Home port, owner and master change over a ship's life, so they are kept as a description, not put in the id.
  key = name + build year + place built (place reduced to its first four consonants, so "Gr'nck" = "Greenock")
This measures, on the linked ships:
  coverage    how many ships have the facts needed for a key
  uniqueness  how many keys are shared by two or more ships, and what tonnage adds
  stability   whether half of a ship's volumes give the same key as the other half
  per entry   how often one entry on its own gives its ship's key
Reads ship_entries_linked.tsv; writes ship_identity.tsv."""
import csv, re, collections, sys
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
def nkey(s):
    s = re.sub(r"\s(Wood|Iron|Steel|Comp)\s?\w*$|\s(Scw|Sew|Sow)\w*$", "", s)                    # a rig read onto the end of the name
    s = re.sub(r"\b(the|of|and)\b", "", s.lower().replace("&", " ")); s = re.sub(r"\bsaint\b|\bst\.", "st ", s)
    return norm(s).replace("z", "s")
def place(s):
    """First four consonants of the place built, notes after it left off."""
    s = re.sub(r"<[^>]+>", "", s)
    out = []
    for t in re.split(r"[ ,]+", s.strip()):
        if not t or re.search(r"\d", t) or (out and t[0].islower()) or re.fullmatch(r"(Drp|Srp|Srprs|ND|len|lrp|trp|rp|pt|Klsn|Kl|N ?Klsn)\W*", t, re.I): break
        out.append(t)
        if len(out) == 2: break
    w = norm("".join(out))
    w = re.sub(r"^peisl\w*|^princeed\w*|^pei$|^pedw\w*", "peisland", w)
    if not w: return ""
    k = w[0] + re.sub(r"[aeiouy]", "", w[1:]); k = re.sub(r"(.)\1+", r"\1", k)
    return PC.get(k[:4], k[:4])
PC = {}
def mode(vals, min_share=0.0):
    c = collections.Counter(v for v in vals if v)
    if not c: return "", 0, 0
    v, n = c.most_common(1)[0]
    return (v, n, sum(c.values()))
def best_name(entries):
    c = collections.Counter()
    for e in entries:
        k = nkey(e["ship_name"])
        if k: c[k] += 2 if e["name_basis"] == "printed" else 1
    # a short name that is the tail of a longer one is the longer name with its carried-down first word lost
    for s in sorted(c, key=len):
        longer = [k for k in c if k != s and len(k) > len(s) + 1 and k.endswith(s) and len(s) >= 3]
        if longer: t = max(longer, key=lambda k: c[k]); c[t] += c[s]; c[s] = 0
    return max(c, key=lambda k: (c[k], len(k))) if c else ""
def key_of(entries):
    name = best_name(entries)
    # a printed build year is preferred to one worked out from the age the Underwriters' books give
    yr = mode([e["built_year"] for e in entries if not e["vol"].endswith("U")])[0] or mode([e["built_year"] for e in entries])[0]
    pl = mode([place(e["built_where"]) for e in entries])[0]
    return (name, yr, pl) if name and yr and pl else None
ships = collections.defaultdict(list)
for r in csv.DictReader(open("ship_entries_linked.tsv", encoding="utf-8"), delimiter="\t"): ships[r["ship_id"]].append(r)
# place spellings that turn up for the same ship in different volumes are one place: learn those classes from the links
co = collections.Counter(); tot = collections.Counter()
for es in ships.values():
    ks = {place(e["built_where"]) for e in es} - {""}
    for k in ks: tot[k] += 1
    if 2 <= len(ks) <= 3:
        for a in ks:
            for b in ks:
                if a < b: co[a, b] += 1
par = {}
def fnd(x):
    par.setdefault(x, x)
    while par[x] != x: par[x] = par[par[x]]; x = par[x]
    return x
for (a, b), n in co.items():
    if n >= 5 and n >= 0.08 * min(tot[a], tot[b]) and (a[0] == b[0]): par[fnd(a)] = fnd(b)
grp = collections.defaultdict(list)
for k in list(par): grp[fnd(k)].append(k)
for g in grp.values():
    head = max(g, key=lambda k: tot[k])
    for k in g: PC[k] = head
print("place classes learned:", len(grp), "covering", len(PC), "spellings; largest:", sorted(((PC[k], len(g)) for g in grp.values() for k in g[:1]), key=lambda x: -x[1])[:12])
K = {}; rows = []
for sid, es in ships.items():
    k = key_of(es); K[sid] = k
    tons = mode([e["tons"] for e in es if e["tons"].isdigit()])
    es.sort(key=lambda e: e["year"])
    rows.append({"ship_id_this_run": sid, "key": "-".join(k) if k else "", "name": es[0]["ship_name_consensus"], "built_year": k[1] if k else mode([e["built_year"] for e in es])[0],
                 "built_place_key": k[2] if k else "", "built_where_as_printed": mode([e["built_where"] for e in es])[0], "tons": tons[0], "tons_agree": f"{tons[1]}/{tons[2]}",
                 "first_volume": es[0]["vol"], "last_volume": es[-1]["vol"], "volumes": len({e["vol"] for e in es}),
                 "first_owner": next((e["owners"] for e in es if e["owners"]), ""), "first_home_port": next((e["port_belonging_to"] for e in es if e["port_belonging_to"]), "")})
n = len(ships); multi = {s for s, es in ships.items() if len({e["vol"] for e in es}) >= 2}
print(f"ships {n:,} | in two or more volumes {len(multi):,}")
have = [s for s in ships if K[s]]
print(f"coverage: key can be made for {len(have):,} ({100*len(have)/n:.0f}%) of all, {sum(1 for s in multi if K[s]):,} ({100*sum(1 for s in multi if K[s])/len(multi):.0f}%) of multi-volume ships")
bykey = collections.defaultdict(list)
for s in have: bykey[K[s]].append(s)
shared = {k: v for k, v in bykey.items() if len(v) > 1}
print(f"uniqueness: {len(bykey):,} keys; {len(shared):,} shared, covering {sum(len(v) for v in shared.values()):,} ships ({100*sum(len(v) for v in shared.values())/len(have):.0f}%)")
# does tonnage separate the sharers, or are they one ship split by the linker?
sep = same = 0
for k, v in shared.items():
    t = [mode([e["tons"] for e in ships[s] if e["tons"].isdigit()])[0] for s in v]
    ti = sorted(int(x) for x in t if x)
    if len(ti) >= 2 and all(b - a > 0.1 * a for a, b in zip(ti, ti[1:])): sep += 1
    elif len(ti) >= 2: same += 1
print(f"   shared keys where every ship's tonnage differs by over 10%: {sep:,} (different ships) | where some tonnages are within 10%: {same:,} (probably one ship the linker split)")
# stability: odd against even volumes
st = collections.Counter(); part = collections.Counter()
for s in multi:
    es = ships[s]; vols = sorted({e["vol"] for e in es})
    if len(vols) < 4: continue
    a = key_of([e for e in es if vols.index(e["vol"]) % 2 == 0]); b = key_of([e for e in es if vols.index(e["vol"]) % 2 == 1])
    if not a or not b: st["a half lacks the facts"] += 1; continue
    st["same key" if a == b else "different key"] += 1
    if a != b:
        for i, f in enumerate(("name", "build year", "place")):
            if a[i] != b[i]: part[f] += 1
print("stability (ships in 4+ volumes, odd volumes against even):", dict(st), "| what differed:", dict(part))
pe = collections.Counter()
for s in multi:
    if not K[s]: continue
    for e in ships[s]:
        k = (nkey(e["ship_name"]), e["built_year"], place(e["built_where"]))
        pe["entry lacks a fact" if not all(k) else "entry gives the ship's key" if k == K[s] else "entry gives another key"] += 1
t = sum(pe.values()); print("per entry:", {k: f"{100*v/t:.0f}%" for k, v in pe.items()})
with open("ship_identity.tsv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, list(rows[0]), delimiter="\t"); w.writeheader(); w.writerows(rows)
import random; random.seed(7)
print("sample keys:"); [print("  ", r["key"], "|", r["tons"], "t |", r["first_volume"], "-", r["last_volume"], "|", r["first_owner"][:20], "|", r["first_home_port"][:14]) for r in random.sample([r for r in rows if r["key"] and r["volumes"] >= 6], 10)]
print("sample shared keys:")
for k in random.sample(sorted(shared), 8): print("  ", "-".join(k), [(mode([e["tons"] for e in ships[s]])[0], ships[s][0]["vol"], ships[s][-1]["vol"], len(ships[s])) for s in shared[k]][:5])
