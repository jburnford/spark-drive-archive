"""TEST: ground Quebec City arrivals (1817-1847, hist496 labs data) to ships linked from the 1830s Lloyd's registers.
PROVISIONAL. The Quebec data has no tonnage, so evidence is ship name, master, rig, a Quebec voyage in the register,
and the port sailed from against the register's home port.

A candidate is a Lloyd's ship of the same name whose master (in some volume) has the arrival's master's surname (exact, one letter apart, contracted, or loosely alike).
Each candidate falls in an evidence class (how common the name is, how many years between the arrival and the
register entry with that master, exact or near surname, rig, supporting evidence). The chance rate of each class is
measured by shuffling the masters among the arrivals; a class is accepted when chance matches are at most
MAX_CHANCE of real ones.
  grounded          accepted class, one candidate or one clearly best
  weak              a master match in a class that is not accepted (NOT grounded)
  ambiguous         two or more candidates and nothing separates them
  name_only         the name is in Lloyd's, the master is not
  name_not_found    no Lloyd's ship of that name
Rig: the Shipowners books print "S" for barques (Barbadoes is S in 1830, Bk in the 1833 Underwriters book), so a bark agrees with S.
Usage: link_quebec.py            (measures classes, writes quebec_arrivals_lloyds_test.tsv and quebec_class_rates.tsv)
"""
import csv, re, collections, difflib, random
SRC = "/home/jic823/Quebec/quebec_ships_arrival_consolidated.csv"
MAX_CHANCE, SHUFFLES, MIN_CLASS = 0.05, 10, 20
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
def nname(s): return norm(re.sub(r"\b(the|of|and)\b", "", s.lower().replace("&", " ")))
RIGS = {"brig": {"Bg","Sw","Bn"}, "bark": {"Bk","Bq","S"}, "barque": {"Bk","Bq","S"}, "ship": {"S"}, "schooner": {"Sr"}, "schr": {"Sr"},
        "brigantine": {"Bn","Bg","Sr"}, "brigt": {"Bn","Bg","Sr"}, "sloop": {"Sp"}}
def surnames(s):
    out = set()
    for part in re.split(r"/| or ", s):
        t = [w for w in re.findall(r"[A-Za-z']+", part) if len(w) > 2 and w.lower() not in ("capt", "jun", "junr", "sen")]
        if t: out.add(norm(t[-1]))
    return out
def skel(a):
    """First letter plus consonants, doubles collapsed (lyel, lyall, lyle -> lyl)."""
    t = a[:1] + re.sub(r"[aeiou]", "", a[1:]); return re.sub(r"(.)\1+", r"\1", t)
def close(a, b):
    """3 exact; 2 one letter apart; 1.5 the register contracts the name (Thompsn, Arrwsmth); 1 loose: same consonant
    skeleton, or 80% alike once u and n (confused in the reading) are treated as one letter. 0 otherwise."""
    if a == b: return 3
    if len(a) >= 5 and len(b) >= 5 and abs(len(a)-len(b)) <= 1 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85: return 2
    if len(a) >= 4 and len(b) >= 4:
        s_, l_ = sorted((a, b), key=len); it = iter(l_)
        if s_[0] == l_[0] and len(s_) >= 4 and len(l_) - len(s_) <= 4 and all(ch in it for ch in s_): return 1.5
        if len(skel(a)) >= 3 and skel(a) == skel(b): return 1
        if difflib.SequenceMatcher(None, a.replace("u", "n"), b.replace("u", "n")).ratio() >= 0.8: return 1
    return 0
MLAB = {3: "master", 2: "master_close", 1.5: "master_abbrev", 1: "master_loose"}
def contr(a, b):
    if not a or not b or a[0] != b[0]: return False
    s, l = sorted((a, b), key=len); it = iter(l)
    return len(s) >= 3 and all(ch in it for ch in s)
ships = collections.defaultdict(list)
for r in csv.DictReader(open("ship_entries_linked.tsv", encoding="utf-8"), delimiter="\t"):
    t = re.findall(r"[A-Za-z']+", r["master"]); r["_m"] = norm(t[-1]) if t else ""; r["_p"] = norm(r["port_belonging_to"]); r["_y"] = int(r["year"])
    ships[r["ship_id"]].append(r)
byname = collections.defaultdict(set)
for sid, es in ships.items():
    # a ship answers to its consensus name and to any name actually printed on an entry, not to rebuilt carried-down names
    byname[nname(es[0]["ship_name_consensus"])].add(sid)
    for e in es:
        if e["name_basis"] != "carried_part_inferred" and e["ship_name"]: byname[nname(e["ship_name"])].add(sid)
# names one letter apart (one letter dropped, added or changed), used only when the arrival's name is not in the register
def dels(n): return {n[:i] + "_" + n[i + 1:] for i in range(len(n))} | {n[:i] + n[i + 1:] for i in range(len(n))} | {n}
nearname = collections.defaultdict(set)
for n in list(byname):
    if len(n) >= 5:
        for d in dels(n): nearname[d].add(n)
def close_names(n):
    if len(n) < 5: return set()
    out = set()
    for d in dels(n) | {n[:i] + "_" + n[i:] for i in range(len(n) + 1)}:
        for d2 in (d, d.replace("_", "")): out |= nearname.get(d2, set())
    return {m for m in out if m != n and abs(len(m) - len(n)) <= 1}
Q = list(csv.DictReader(open(SRC, encoding="utf-8-sig")))
PRE = []
for q in Q:
    v = re.sub(r"[\[\]]", "", q["Vessel"]).strip(); w = v.split()
    rig = RIGS.get(w[0].lower().rstrip(".") if w else ""); name = " ".join(w[1:]) if rig else v
    n = nname(name); PRE.append((n if len(n) >= 3 else "", rig, int(q["Year"]), norm(q["From"])))
def candidates(i, master):
    """Lloyd's ships of the arrival's name with that master: (class, ship_id, evidence, gap), best first; and the count of ships of the name."""
    n, rig, year, frm = PRE[i]; ms = surnames(master); sids = byname.get(n, ()) if n else ()
    k = len(sids); common = "name_1" if k == 1 else "name_2-5" if k <= 5 else "name_6+"
    if n and not sids:
        sids = set().union(*[byname[m] for m in close_names(n)]) if close_names(n) else ()
        k = len(sids); common = "name_close"
    out = []
    for sid in sids:
        es = ships[sid]; best = 0; gap = None
        for e in es:
            if not e["_m"]: continue
            c = max((close(m, e["_m"]) for m in ms), default=0); g = abs(e["_y"] - year)
            if c and (c > best or (c == best and g < gap)): best, gap = c, g
        if not best: continue
        lr = {e["rig"] for e in es if e["rig"]}
        rg = "rig_unknown" if not (rig and lr) else "rig" if rig & lr else "rig_differs"
        sup = []
        if any(re.match(r"Qu.?b", e["destined_voyage"]) for e in es): sup.append("quebec_voyage")
        if frm and any(contr(frm, e["_p"]) for e in es): sup.append("from_is_home_port")
        gp = "gap_0-2" if gap <= 2 else "gap_3-5" if gap <= 5 else "gap_6+"
        cls = " ".join([common, MLAB[best], gp, rg, f"support_{len(sup)}"])
        rank = best * 2 + (rg == "rig") - (rg == "rig_differs") + len(sup) - (gap > 2) - (gap > 5)
        out.append((rank, cls, sid, " ".join([MLAB[best], rg] + sup), gap))
    out.sort(key=lambda c: (-c[0], c[2]))
    return out, k
def pick(i, master):
    c, k = candidates(i, master)
    if not c: return ("name_only" if k else "name_not_found"), None, k, 0
    if len(c) > 1 and c[0][0] == c[1][0]: return "ambiguous", c[0], k, len(c)
    return "match", c[0], k, len(c)
real = [pick(i, q["Master"]) for i, q in enumerate(Q)]
rc = collections.Counter(p[1][1] for p in real if p[0] == "match")
sc = collections.Counter(); random.seed(11); ms = [q["Master"] for q in Q]
for _ in range(SHUFFLES):
    random.shuffle(ms)
    for i, m in enumerate(ms):
        p = pick(i, m)
        if p[0] == "match": sc[p[1][1]] += 1
rate = {c: (sc[c] / SHUFFLES) / rc[c] for c in rc}
ok = {c for c in rc if rc[c] >= MIN_CLASS and rate[c] <= MAX_CHANCE}
with open("quebec_class_rates.tsv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, delimiter="\t"); w.writerow(["evidence_class", "real_matches", "chance_matches_mean", "chance_share", "accepted"])
    for c in sorted(rc, key=lambda c: -rc[c]): w.writerow([c, rc[c], f"{sc[c]/SHUFFLES:.1f}", f"{rate[c]:.3f}", "yes" if c in ok else "no"])
st = collections.Counter(); by_year = collections.defaultdict(collections.Counter); out = []; exp = 0.0
for i, (q, (s, c, k, nm)) in enumerate(zip(Q, real)):
    status = s if s != "match" else "grounded" if c[1] in ok else "weak"
    if status == "grounded": exp += rate[c[1]]
    st[status] += 1; by_year[int(q["Year"])][status] += 1
    out.append([i + 2, q["Year"], q["Date"], q["Vessel"], q["Master"], q["From"], status, c[2] if c else "", c[3] if c else "", c[1] if c else "",
                f"{rate[c[1]]:.3f}" if c and s == "match" else "", c[4] if c else "", k, nm,
                "; ".join(f'{e["vol"]}: {e["ship_name"]} {e["rig"]} | {e["master"]} | {e["tons"]}t | {e["built_where"]} {e["built_when"]} | {e["owners"]} | {e["port_belonging_to"]} | {e["destined_voyage"]}' for e in ships[c[2]]) if c else ""])
with open("quebec_arrivals_lloyds_test.tsv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, delimiter="\t"); w.writerow("csv_line year date vessel master sailed_from status lloyds_ship_id evidence evidence_class class_chance_share years_from_register_entry lloyds_ships_of_that_name of_those_with_master lloyds_entries".split())
    w.writerows(out)
print(len(out), "arrivals", dict(st)); print("classes", len(rc), "accepted", len(ok), "| expected chance matches among grounded: %.0f" % exp)
keys = ["grounded", "weak", "ambiguous", "name_only", "name_not_found"]
print("year     n " + " ".join(k.rjust(14) for k in keys))
for y in sorted(by_year):
    t = sum(by_year[y].values()); print(y, str(t).rjust(5), " ".join(f"{100*by_year[y][k]/t:13.0f}%" for k in keys))
g = [o for o in out if o[6] == "grounded"]
print("grounded arrivals", len(g), "| distinct Lloyd's ships", len({o[7] for o in g}))
print("largest classes:"); 
for c in sorted(rc, key=lambda c: -rc[c])[:22]: print(f"  {rc[c]:5d} real {sc[c]/SHUFFLES:7.1f} chance {100*rate[c]:5.1f}%  {'ACCEPT' if c in ok else 'no    '} {c}")
