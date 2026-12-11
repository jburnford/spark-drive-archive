"""Ship registry: an id minted once for each ship and kept, so ids survive new volumes and new runs of the linker.

  python3 registry.py            create the registry, or update it from the current linking
  python3 registry.py --test     check how well the facts alone find a ship again (no files written)

Reads   ship_entries_linked.tsv   the linker's current grouping of entries into ships
Writes  ship_registry.tsv         one row per id: the ship's facts as most entries give them
        ship_registry_entries.tsv which id each register entry belongs to
        place_classes.tsv         spellings of a place built that count as one place (learned once, then only added to)

How a ship in a new run gets its id, in this order:
  1. by its entries: most of its entries already belong to one id
  2. by its facts: exactly one id agrees on name, build year (a year either way), place built and tons (3% either way)
  3. otherwise a new id is minted
Two old ids found to be one ship: the one with more entries is kept, the other is marked merged_into.
An entry is known by volume, hundred-page block, number as printed, name and tons, which does not depend on a run.
Ids are provisional until the links behind them are checked against the pages."""
import csv, re, collections, difflib, os, sys, glob

PREFIX = "LRS"
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())


def nkey(s):
    s = re.sub(r"\s(Wood|Iron|Steel|Comp)\s?\w*$|\s(Scw|Sew|Sow)\w*$", "", s)
    s = re.sub(r"\b(the|of|and)\b", "", s.lower().replace("&", " ")); s = re.sub(r"\bsaint\b|\bst\.", "st ", s)
    return norm(s).replace("z", "s")


def place_raw(s):
    """First four consonants of the place built, notes after it left off."""
    out = []
    for t in re.split(r"[ ,]+", re.sub(r"<[^>]+>", "", s).strip()):
        if not t or re.search(r"\d", t) or (out and t[0].islower()) or re.fullmatch(r"(Drp|Srp|Srprs|ND|len|lrp|trp|rp|pt|Klsn|Kl|N ?Klsn)\W*", t, re.I): break
        out.append(t)
        if len(out) == 2: break
    w = norm("".join(out))
    if not w: return ""
    w = re.sub(r"^peisl\w*|^princeed\w*|^pei$|^pedw\w*", "peisland", w)
    k = w[0] + re.sub(r"[aeiouy]", "", w[1:])
    return re.sub(r"(.)\1+", r"\1", k)[:4]


PC = {}
def place(s):
    k = place_raw(s)
    return PC.get(k, k)


def learn_places(ships):
    """Spellings that turn up for the same ship in different volumes are one place. Classes already on file are kept."""
    if os.path.exists("place_classes.tsv"):
        for r in csv.DictReader(open("place_classes.tsv", encoding="utf-8"), delimiter="\t"): PC[r["spelling_key"]] = r["place_key"]
    co = collections.Counter(); tot = collections.Counter()
    for es in ships.values():
        ks = {place_raw(e["built_where"]) for e in es} - {""}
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
        if n >= 5 and n >= 0.08 * min(tot[a], tot[b]) and a[0] == b[0]: par[fnd(a)] = fnd(b)
    grp = collections.defaultdict(list)
    for k in list(par): grp[fnd(k)].append(k)
    new = 0
    for g in grp.values():
        known = [PC[k] for k in g if k in PC]
        head = collections.Counter(known).most_common(1)[0][0] if known else max(g, key=lambda k: tot[k])
        for k in g:
            if k not in PC: PC[k] = head; new += 1
    with open("place_classes.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t"); w.writerow(["spelling_key", "place_key"]); w.writerows(sorted(PC.items()))
    return new


def mode(vals):
    c = collections.Counter(v for v in vals if v)
    return c.most_common(1)[0] if c else ("", 0)


def best_name(entries):
    c = collections.Counter(); show = collections.defaultdict(collections.Counter)
    for e in entries:
        k = nkey(e["ship_name"])
        if k: w = 2 if e["name_basis"] == "printed" else 1; c[k] += w; show[k][e["ship_name"]] += w
    for s in sorted(c, key=len):
        longer = [k for k in c if k != s and len(k) > len(s) + 1 and k.endswith(s) and len(s) >= 3]
        if longer: t = max(longer, key=lambda k: c[k]); c[t] += c[s]; c[s] = 0
    if not c: return "", ""
    k = max(c, key=lambda k: (c[k], len(k)))
    return k, show[k].most_common(1)[0][0]


def facts(entries):
    """(name key, build year, place key, tons) as most entries give them; printed years and tons before the Underwriters' books."""
    notu = [e for e in entries if not e["vol"].endswith("U")]
    yr = mode([e["built_year"] for e in notu])[0] or mode([e["built_year"] for e in entries])[0]
    tn = mode([e["tons"] for e in notu if e["tons"].isdigit()])[0] or mode([e["tons"] for e in entries if e["tons"].isdigit()])[0]
    return best_name(entries)[0], yr, mode([place(e["built_where"]) for e in entries])[0], tn


def same_ship(x, y):
    """All four facts agree, with the allowances in the heading."""
    if not (all(x) and all(y)): return False
    a, b = x[0], y[0]; s, l = sorted((a, b), key=len)
    if not (a == b or (len(s) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85) or (len(s) >= 4 and l.endswith(s))): return False
    if abs(int(x[1]) - int(y[1])) > 1 or x[2] != y[2]: return False
    t, u = int(x[3]), int(y[3])
    return abs(t - u) <= max(1, 0.03 * max(t, u))


def entry_key(e):
    return "|".join([e["vol"], e["chunk"], e["no_as_printed"], nkey(e["ship_name"])[:12], e["tons"], norm(e["master"])[:6]])


def load_clusters():
    ships = collections.defaultdict(list)
    for r in csv.DictReader(open("ship_entries_linked.tsv", encoding="utf-8"), delimiter="\t"): ships[r["ship_id"]].append(r)
    return ships


def official_numbers():
    """entry_id -> (official number, flag), for the volumes whose parser keeps them (1889 on)."""
    out = {}
    import glob
    for f in glob.glob("entries_*.tsv"):
        with open(f, encoding="utf-8") as fh:
            rd = csv.DictReader(fh, delimiter="\t")
            if "official_no" not in rd.fieldnames: continue
            for r in rd:
                if r["official_no"]: out[r["entry_id"]] = (r["official_no"], r.get("flag", ""))
    return out


class Finder:
    """Find the registry ids whose facts agree with a ship's."""
    def __init__(self, reg):
        self.f = {i: (r["name_key"], r["built_year"], r["place_key"], r["tons"]) for i, r in reg.items() if not r["merged_into"]}
        self.idx = collections.defaultdict(list)
        for i, f in self.f.items():
            if all(f):
                for y in (int(f[1]) - 1, int(f[1]), int(f[1]) + 1): self.idx[y, f[2]].append(i)
    def find(self, f):
        if not all(f): return []
        return [i for i in self.idx.get((int(f[1]), f[2]), ()) if same_ship(f, self.f[i])]


COLS = ["id", "name", "name_key", "built_year", "place_key", "built_where_as_printed", "tons", "official_no", "official_no_agree", "flag", "first_volume", "last_volume",
        "volumes", "entries", "facts_complete", "first_owner", "first_home_port", "minted_in_run", "found_by", "merged_into"]


def main(test=False):
    ships = load_clusters()
    new_places = learn_places(ships)
    reg = {}; ent = {}; run = 1
    if os.path.exists("ship_registry.tsv") and not test:
        for r in csv.DictReader(open("ship_registry.tsv", encoding="utf-8"), delimiter="\t"): reg[r["id"]] = r
        for r in csv.DictReader(open("ship_registry_entries.tsv", encoding="utf-8"), delimiter="\t"): ent[r["entry_key"]] = r["id"]
        run = 1 + max(int(r["minted_in_run"]) for r in reg.values())
    F = {s: facts(es) for s, es in ships.items()}
    if test: return test_facts(ships, F)
    nxt = 1 + max((int(i[len(PREFIX):]) for i in reg), default=0)
    finder = Finder(reg); offno = official_numbers()
    order = sorted(ships, key=lambda s: (min(e["year"] for e in ships[s]), F[s][0], F[s][1], F[s][3], s))
    # 1. by entries
    claim = {}; how = {}
    # an entry whose name or master reading changed (the name cleaning of the 2026-12-09 link review) no longer matches
    # its old key: it is then known by volume, block, printed number and tons, when exactly one old id holds those
    loose_ids = collections.defaultdict(set)
    for k, i in ent.items():
        p = k.split("|")
        if len(p) == 6 and p[2] not in ("", "0") and p[4]: loose_ids["|".join((p[0], p[1], p[2], p[4]))].add(i)
    loose = {k: next(iter(v)) for k, v in loose_ids.items() if len(v) == 1}
    # from 2026-12-10 tons in the 1892-1900 books is net (register) tonnage, as in 1830-1890; before, it was the first
    # figure printed, gross. An entry whose key held gross is found again by it.
    gross = {}
    for f in glob.glob("entries_*.tsv"):
        rd = csv.DictReader(open(f, encoding="utf-8"), delimiter="\t")
        if "tons_gross" in (rd.fieldnames or []):
            for r in rd: gross[r["entry_id"]] = r["tons_gross"]
    def old_id(e):
        for t in dict.fromkeys([e["tons"], gross.get(e["entry_id"], e["tons"])]):
            x = dict(e, tons=t); k = entry_key(x)
            if k in ent: return ent[k]
        for t in dict.fromkeys([e["tons"], gross.get(e["entry_id"], e["tons"])]):
            i = loose.get("|".join((e["vol"], e["chunk"], e["no_as_printed"], t))) if e["no_as_printed"] not in ("", "0") and t else None
            if i: return i
        return None
    for s in order:
        votes = collections.Counter(i for i in (old_id(e) for e in ships[s]) if i)
        if votes:
            i, n = votes.most_common(1)[0]
            while reg[i]["merged_into"]: i = reg[i]["merged_into"]
            claim[s] = (i, n, votes); how[s] = "entries"
    # an id claimed by two ships of this run stays with the one holding more of its entries
    best = {}
    for s, (i, n, _) in claim.items():
        if i not in best or n > claim[best[i]][1]: best[i] = s
    assigned = {s: i for i, s in best.items()}
    taken = set(assigned.values())
    # 2. by facts
    for s in order:
        if s in assigned: continue
        c = [i for i in finder.find(F[s]) if i not in taken]
        if len(c) == 1: assigned[s] = c[0]; taken.add(c[0]); how[s] = "facts"
    # 3. mint
    st = collections.Counter()
    for s in order:
        if s not in assigned:
            assigned[s] = f"{PREFIX}{nxt:07d}"; nxt += 1; how[s] = "minted"
        st[how[s]] += 1
    # ids of earlier runs now inside another ship
    # (an id held by a ship of this run, including one minted just now, is never retired; a chain stops at a new id)
    in_use = set(assigned.values())
    for s, (i, n, votes) in claim.items():
        keep = assigned[s]
        for old in votes:
            while old in reg and reg[old]["merged_into"]: old = reg[old]["merged_into"]
            if old != keep and old not in in_use and old in reg: reg[old]["merged_into"] = keep; st["merged_into_another"] += 1
    newent = {}
    for s in order:
        es = sorted(ships[s], key=lambda e: e["year"]); i = assigned[s]; f = F[s]
        on = collections.Counter(offno[e["entry_id"]] for e in es if e["entry_id"] in offno)
        o = on.most_common(1)[0] if on else (("", ""), 0)
        old = reg.get(i, {})
        reg[i] = {"id": i, "name": best_name(es)[1], "name_key": f[0], "built_year": f[1], "place_key": f[2], "built_where_as_printed": mode([e["built_where"] for e in es])[0], "tons": f[3],
                  "official_no": o[0][0], "official_no_agree": f"{o[1]}/{sum(on.values())}" if on else "", "flag": o[0][1], "first_volume": es[0]["vol"], "last_volume": es[-1]["vol"],
                  "volumes": len({e["vol"] for e in es}), "entries": len(es), "facts_complete": "yes" if all(f) else "no",
                  "first_owner": next((e["owners"] for e in es if e["owners"]), ""), "first_home_port": next((e["port_belonging_to"] for e in es if e["port_belonging_to"]), ""),
                  "minted_in_run": old.get("minted_in_run", run), "found_by": how[s], "merged_into": ""}
        for e in es: newent[entry_key(e)] = (i, e)
    with open("ship_registry.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, COLS, delimiter="\t"); w.writeheader()
        for i in sorted(reg): w.writerow({c: reg[i].get(c, "") for c in COLS})
    with open("ship_registry_entries.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t"); w.writerow(["entry_key", "id", "vol", "year", "ship_name", "master", "tons", "owners", "port_belonging_to"])
        for k in sorted(newent):
            i, e = newent[k]; w.writerow([k, i, e["vol"], e["year"], e["ship_name"], e["master"], e["tons"], e["owners"], e["port_belonging_to"]])
    live = [r for r in reg.values() if not r["merged_into"]]
    print(f"run {run}: {len(ships):,} ships in this linking -> {dict(st)}")
    print(f"registry: {len(reg):,} ids, {len(live):,} live, {len(reg)-len(live):,} merged into another | new place spellings: {new_places}")
    print(f"  live ids with all four facts: {sum(r['facts_complete']=='yes' for r in live):,} | in 3+ volumes: {sum(int(r['volumes'])>=3 for r in live):,} | with an official number: {sum(bool(r['official_no']) for r in live):,}")
    print(f"  entry keys: {len(newent):,} for {sum(len(v) for v in ships.values()):,} entries (keys shared by two entries: {sum(len(v) for v in ships.values())-len(newent):,})")


def test_facts(ships, F):
    """Would the facts alone find each ship again? Each ship in four or more volumes is cut in two (odd and even volumes);
    a registry is made from the first halves and the second halves are looked up in it by facts only."""
    halves = {}
    for s, es in ships.items():
        vols = sorted({e["vol"] for e in es})
        if len(vols) < 4: continue
        halves[s] = (facts([e for e in es if vols.index(e["vol"]) % 2 == 0]), facts([e for e in es if vols.index(e["vol"]) % 2 == 1]))
    reg = {s: {"name_key": a[0], "built_year": a[1], "place_key": a[2], "tons": a[3], "merged_into": ""} for s, (a, b) in halves.items()}
    finder = Finder(reg); c = collections.Counter()
    for s, (a, b) in halves.items():
        if not all(b) or not all(a): c["a half lacks a fact"] += 1; continue
        hit = finder.find(b)
        c["found, and only its own id" if hit == [s] else "found among several ids" if s in hit else "found a wrong id only" if hit else "not found (would mint a new id)"] += 1
    t = sum(c.values()); print(f"ships in 4+ volumes: {t:,}")
    for k, v in c.most_common(): print(f"  {v:7,}  {100*v/t:5.1f}%  {k}")


if __name__ == "__main__":
    main(test="--test" in sys.argv)
