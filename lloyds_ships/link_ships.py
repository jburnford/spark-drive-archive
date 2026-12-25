"""Link ship entries across the Lloyd's Register volumes into ships. PROVISIONAL.

    python3 link_ships.py [--entries DIR] [--out FILE] [--vols 1838,1839,1840] [--workers N] [--no-repeats] [--no-offno] [--no-guard] [--no-gapfill]

Two entries in different volumes are the same ship when they carry the same name (or a name one letter apart)
and enough else agrees. Name alone never links. Evidence, scored per pair:
  tons         same +3, within 3% +2, within 10% +1, more than 25% apart -3   (tonnage was re-measured from 1836)
  built year   same +3, one year apart +2, more than two apart -4            (the Underwriters' books print age: year = book year - age, +-1)
  built where  same place as printed or as a contraction of it +2, different -2
  master       same surname +2          (masters change, so a different master costs nothing)
  owner        same +1
  home port    same +2                  (printed from 1834 only)
  official no. same +4, one digit off +1, otherwise -2 (printed from 1872; British and US numbers are separate series,
               so numbers count only when the flags do not disagree)
Tons and build year alone link only when the tons are identical. A pair is a link at 5 or more with two kinds of
evidence (or the same name and the same official number) and the best score for both entries by a margin of 1; a
ship has at most one entry per volume, apart from copies of one entry in one volume (below).

Changes made in the link review of 2026-12-09 (each can be switched off to measure it):
  repeats   the same entry read twice in one volume (same 100-page block, tons, build year, a like name, and place,
            master or owner agreeing) is one ship: the copies are joined first and only the first copy is compared.
            The 1873 Google scan repeats whole pages, which left two equal candidates and so no link at all.
  offno     official numbers as evidence (above), and a pass on the number alone that links renamed ships: same
            number of 4+ digits in two volumes, flags not in conflict, build year within one, and tons within 10%
            or the same place built. The number must occur once in each of the two volumes.
  guard     two groups are not joined when their build years (median of each, 2+ readings a side) differ by more than
            3 AND their tonnages (median) differ by more than 25% or their commonest places built disagree; or when
            each group has an official number read alike twice under one flag and the numbers differ. (A first
            version refused on build years alone; checked against the pages it split real ships whose printed build
            year changed between editions - Melampus of Carron 1805/1816, Ludwig Wilhelm of Stettin 1800/1818.)
  gapfill   a ship found in the volume before and the volume after but not in the one between takes a one-volume
            entry of the middle volume when it is the only one with tons within 3%, build year within 1, place built
            not disagreeing, place built or master agreeing, and either a like name or (the same place in the
            alphabetical run and two of place built, master, owner, home port agreeing); and the ship is the only one
            that entry could fill. (A first version let the home port alone do; on the pages it joined the iron
            steamer Constance, Stockton 1858, to the ship Indemnity, Sunderland 1858.)
  slips     (2026-12-11) a tons, build year or place built that conflicts but equals the figure on a neighbouring row
            (two entries either side in the same 100-page block, of another name) counts as no evidence instead of
            evidence against, when the masters (or official numbers) agree. Chandra often lets a single column slip a row against the names: between consecutive
            books, 55-75% of the tons and year conflicts of ships with one name and one master in both match a
            neighbour's figure, against about 10% by chance. Checked on the page images (1858 p.504, 1850 p.457).
Scoring runs on several processes; the result does not depend on their number.
"""
import csv, re, collections, difflib, itertools, sys, os, argparse, statistics, time, zlib
from functools import lru_cache
from multiprocessing import Pool

ALL_VOLS = ("1830S", "1830U", "1831S", "1831U", "1832S", "1832U", "1833S", "1833U", "1834", "1835", "1836", "1837", "1838", "1839", "1840", "1841", "1842", "1844", "1845", "1846", "1847", "1848", "1849", "1850", "1851", "1852", "1853", "1854", "1855", "1856", "1857", "1858", "1859", "1860", "1861", "1862", "1863", "1864", "1865", "1866", "1867", "1868", "1869", "1870", "1871", "1872", "1873", "1874", "1875", "1876", "1877", "1878", "1879", "1880", "1881", "1882", "1883", "1884", "1885", "1886", "1887", "1888", "1888UR", "1889", "1890", "1892SV", "1892St", "1893St", "1893SV", "1894SV", "1894St", "1895St", "1896SV", "1897SV", "1897St", "1898SV", "1898St", "1899SV", "1899St", "1900SV", "1900St")
# volume runs for the gap pass: a ship in the volumes either side of one should be in it
SERIES = [["1830S", "1831S", "1832S", "1833S", "1834", "1835", "1836", "1837", "1838", "1839", "1840", "1841", "1842", "1844", "1845", "1846", "1847", "1848", "1849", "1850", "1851", "1852", "1853", "1854", "1855", "1856", "1857", "1858", "1859", "1860", "1861", "1862", "1863", "1864", "1865", "1866", "1867", "1868", "1869", "1870", "1871", "1872", "1873", "1874", "1875", "1876", "1877", "1878", "1879", "1880", "1881", "1882", "1883", "1884", "1885", "1888", "1889", "1892SV", "1893SV", "1894SV", "1896SV", "1897SV", "1898SV", "1899SV", "1900SV"],
          ["1830U", "1831U", "1832U", "1833U", "1834"], ["1877", "1878", "1879", "1880", "1881", "1882", "1883", "1884", "1885", "1888", "1889", "1892St", "1893St", "1894St", "1895St", "1897St", "1898St", "1899St", "1900St"],
          ["1886", "1887", "1888UR", "1890"]]
ap = argparse.ArgumentParser()
ap.add_argument("--entries", default="."); ap.add_argument("--out", default="ship_entries_linked.tsv"); ap.add_argument("--links", default=None)
ap.add_argument("--vols", default=""); ap.add_argument("--workers", type=int, default=max(1, min(16, (os.cpu_count() or 2) - 2)))
for f in ("repeats", "offno", "guard", "gapfill", "renames", "slips"): ap.add_argument(f"--no-{f}", action="store_true")
ap.add_argument("--holdout", action="store_true", help="hide half the official numbers (those evaluate_links.py checks against)")
A = ap.parse_args() if __name__ == "__main__" else ap.parse_args([])
VOLS = tuple(v for v in ALL_VOLS if not A.vols or v in A.vols.split(","))
VI = {v: i for i, v in enumerate(ALL_VOLS)}

norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
def nname(s): return norm(re.sub(r"\b(the|of)\b", "", s.lower()).replace("&", "and"))
def surname(s):
    t = [w for w in re.findall(r"[A-Za-z']+", s) if len(w) > 2]
    return norm(t[-1]) if t else ""
@lru_cache(maxsize=2_000_000)
def contr(a, b):
    """True if a and b read as the same word, one possibly a contraction of the other (Sndrld / Sunderland)."""
    if not a or not b: return None
    if a == b: return True
    if a[0] != b[0]: return False
    s, l = sorted((a, b), key=len)
    it = iter(l)
    if len(s) >= 3 and all(ch in it for ch in s): return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.8
def year_of(r):
    w = r["built_when"].strip()
    if r["vol"].endswith("U"): return (int(r["vol"][:4]) - int(w)) if re.fullmatch(r"\d{1,2}", w) else None
    if re.fullmatch(r"1[678]\d\d", w): return int(w)
    return None
def flag_of(s):
    s = s.lower()
    return "" if not s else "gb" if s.startswith("brit") else "us" if s.startswith(("united", "americ")) else s[:5]
def numrel(a, b):
    if a == b: return "same"
    if len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1: return "one_off"
    if abs(len(a) - len(b)) == 1:
        s, l = sorted((a, b), key=len)
        if any(l[:k] + l[k+1:] == s for k in range(len(l))): return "one_off"
    if len(a) == len(b) and sorted(a) == sorted(b) and sum(x != y for x, y in zip(a, b)) == 2: return "one_off"     # two digits swapped
    return "different"
def on_rel(a, b):
    """How the official numbers of two entries compare, or None when they cannot be compared."""
    if not (a["_on"] and b["_on"]) or (a["_fl"] and b["_fl"] and a["_fl"] != b["_fl"]): return None
    return numrel(a["_on"], b["_on"])

E = []
def load():
    for y in VOLS:
        for r in csv.DictReader(open(os.path.join(A.entries, f"entries_{y}.tsv"), encoding="utf-8"), delimiter="\t"):
            if not r["ship_name"]: continue
            r["_n"] = nname(r["ship_name"]); r["_t"] = int(r["tons"]) if r["tons"].isdigit() and int(r["tons"]) > 0 else None; r["_y"] = year_of(r)
            g = r.get("tons_gross", "") or ""; r["_g"] = int(g) if g.isdigit() and int(g) > 0 else None
            r["_w"] = norm(r["built_where"]); r["_m"] = surname(r["master"]); r["_o"] = norm(re.sub(r"&.*", "", r["owners"])); r["_p"] = norm(r["port_belonging_to"])
            if r["_o"] in ("capt", "captain", "cap"): r["_o"] = ""
            on = r.get("official_no", "") or ""
            r["_on"] = on if (not A.no_offno and re.fullmatch(r"\d{3,6}", on) and not (A.holdout and zlib.crc32(r["entry_id"].encode()) % 2 == 0)) else ""; r["_fl"] = flag_of(r.get("flag", "") or "")
            r["_rep"] = True
            E.append(r)
    # the figures of the rows round each entry, for the slips rule
    K = 2
    for k, r in enumerate(E):
        nb = [E[j] for j in range(max(0, k - K), min(len(E), k + K + 1)) if j != k and E[j]["vol"] == r["vol"] and E[j]["chunk"] == r["chunk"] and E[j]["_n"] != r["_n"]]
        r["_nt"] = tuple(x["_t"] for x in nb if x["_t"]); r["_ng"] = tuple(x["_g"] for x in nb if x["_g"])
        r["_ny"] = tuple(x["_y"] for x in nb if x["_y"]); r["_nw"] = tuple(x["_w"] for x in nb if len(x["_w"]) > 2)

def tpair(a, b):
    """Tonnages to compare. From 1892 the books print gross as well as net (register) tonnage; tons holds net, the figure
    the earlier books give. Two entries that both print gross are compared on gross: a third of steamer entries lost
    their net line in the OCR."""
    return (a["_g"], b["_g"]) if a["_g"] and b["_g"] else (a["_t"], b["_t"])

def slipped(a, b, f):
    """Does the conflicting figure f of a and b equal a figure on a neighbouring row of the other (a column slipped a row)?
    Only when the masters agree or the official numbers are the same: the master sits in the left-hand block with the
    name and does not slip, so the excuse rests on evidence the slip cannot have touched. (Without this, 2026-12-11,
    Durham B. Child, Inverness 1838, joined Durham of 1829 through an 1840 entry that had itself slipped.)"""
    if A.no_slips: return False
    if not ((a["_m"] and b["_m"] and contr(a["_m"], b["_m"])) or on_rel(a, b) == "same"): return False
    if f == "t":
        g = bool(a["_g"] and b["_g"]); ta, tb = tpair(a, b); na, nb = (a["_ng"], b["_ng"]) if g else (a["_nt"], b["_nt"])
        return any(abs(x - ta) <= .03 * ta for x in nb) or any(abs(x - tb) <= .03 * tb for x in na)
    if f == "y": return a["_y"] in b["_ny"] or b["_y"] in a["_ny"]
    return any(contr(a["_w"], x) for x in b["_nw"]) or any(contr(b["_w"], x) for x in a["_nw"])
def score(a, b):
    s = 0; ev = []
    ta, tb = tpair(a, b)
    if ta and tb:
        d = abs(ta - tb) / max(ta, tb)
        s += 3 if d == 0 else 2 if d <= .03 else 1 if d <= .10 else (0 if slipped(a, b, "t") else -3) if d > .25 else 0
        if d <= .10: ev.append("tons")
    if a["_y"] and b["_y"]:
        d = abs(a["_y"] - b["_y"]); slack = 1 if (a["vol"] + b["vol"]).count("U") else 0
        s += 3 if d <= slack else 2 if d <= slack + 1 else (0 if slipped(a, b, "y") else -4) if d > 2 + slack else 0
        if d <= slack + 1: ev.append("built_year")
    c = contr(a["_w"], b["_w"]) if len(a["_w"]) > 2 and len(b["_w"]) > 2 else None
    if c is not None: s += 2 if c else (0 if slipped(a, b, "w") else -2); ev += ["built_where"] if c else []
    if a["_m"] and b["_m"] and contr(a["_m"], b["_m"]): s += 2; ev.append("master")
    if a["_o"] and b["_o"] and len(a["_o"]) > 3 and contr(a["_o"], b["_o"]): s += 1; ev.append("owner")
    if a["_p"] and b["_p"] and contr(a["_p"], b["_p"]): s += 2; ev.append("home_port")
    o = on_rel(a, b)
    if o == "same": s += 4; ev.append("official_no")
    elif o == "one_off": s += 1
    elif o == "different": s -= 2
    return s, ev

def score_set(job):
    """All cross-volume pairs of one candidate set (one name, or names one letter apart)."""
    idx, exact = job
    out = []
    by_y = collections.defaultdict(list)
    for i in idx: by_y[E[i]["vol"]].append(i)
    for ya, yb in itertools.combinations(sorted(by_y, key=VI.get), 2):
        for i in by_y[ya]:
            for j in by_y[yb]:
                if not exact and E[i]["_n"] == E[j]["_n"]: continue
                if not exact and ("carried_part" in E[i]["name_basis"] or "carried_part" in E[j]["name_basis"]): continue   # a rebuilt two-part name is too unsure for a near match
                s, ev = score(E[i], E[j])
                if not exact: s -= 1
                if ev == ["tons", "built_year"] and len(set(tpair(E[i], E[j]))) != 1: continue      # too little for a common name
                if s >= 5 and (len(ev) >= 2 or (exact and ev == ["official_no"])): out.append((s, i, j, ev, exact))
    return out

# Second pass, without the name. Carried-down names are often rebuilt wrongly ("Rio Renown" for Renown), so the same
# row in two volumes can carry two names. Two entries are twins when the tons are identical, they sit at the same
# place in the alphabetical run of their volumes (within POS), and either (a) build year and built place agree and
# master agrees (or owner, when the volumes are within three years or the home port agrees), or (b) master and home port agree (the 1834+ books often print no build details).
# A twin links only when it is the only twin of each entry in the other volume. The link is marked name_differs.
POS = 0.04
def twin(a, b):
    if abs(a["_pos"] - b["_pos"]) > POS: return None
    if on_rel(a, b) == "different": return None
    mo = bool(a["_m"] and b["_m"] and contr(a["_m"], b["_m"])); ow = bool(a["_o"] and b["_o"] and len(a["_o"]) > 3 and contr(a["_o"], b["_o"]))
    if a["_y"] and b["_y"] and len(a["_w"]) > 2 and len(b["_w"]) > 2:
        slack = 1 if (a["vol"] + b["vol"]).count("U") else 0
        near_yrs = abs(int(a["year"]) - int(b["year"])) <= 3; hp = bool(a["_p"] and b["_p"] and contr(a["_p"], b["_p"]))
        if abs(a["_y"] - b["_y"]) <= slack and contr(a["_w"], b["_w"]) and (mo or (ow and (near_yrs or hp))): return ["tons", "built_year", "built_where"] + ["master"] * mo + ["owner"] * ow
    if mo and a["_p"] and b["_p"] and contr(a["_p"], b["_p"]) and len(a["_m"]) >= 4: return ["tons", "master", "home_port"]
    return None
def twins_of(bv):
    """Twin pairs among entries of one tonnage ({vol: [entry]}); only entries within POS of each other in the alphabet are compared."""
    import bisect
    out = []
    srt = {v: sorted(idx, key=lambda i: E[i]["_pos"]) for v, idx in bv.items()}
    key = {v: [E[i]["_pos"] for i in s] for v, s in srt.items()}
    for va, vb in itertools.combinations(sorted(bv, key=VI.get), 2):
        kb, sb = key[vb], srt[vb]
        for i in srt[va]:
            p = E[i]["_pos"]
            for j in sb[bisect.bisect_left(kb, p - POS):bisect.bisect_right(kb, p + POS)]:
                if E[i]["_n"] == E[j]["_n"]: continue
                ta, tb = tpair(E[i], E[j])
                if ta != tb: continue          # 1892+: the pair is compared on gross when both print it
                ev = twin(E[i], E[j])
                if ev: out.append((i, j, ev))
    return out

# ---------------------------------------------------------------- union-find with what each group holds
parent = []; vols = []; gy = []; gt = []; gon = []; gw = []
def find(x):
    while parent[x] != x: parent[x] = parent[parent[x]]; x = parent[x]
    return x
_med = {}
def med(kind, r):
    if (kind, r) not in _med: _med[kind, r] = statistics.median(gy[r] if kind == "y" else gt[r])
    return _med[kind, r]
def conflict(a, b):
    """Reason two groups cannot be one ship, or None."""
    if vols[a] & vols[b]: return "would_put_two_entries_of_one_volume_in_a_ship"
    if A.no_guard: return None
    if len(gy[a]) >= 2 and len(gy[b]) >= 2:
        d = abs(med("y", a) - med("y", b))
        # a printed build year can change between editions (rebuilt, re-dated), so years alone never refuse:
        # they must be backed by tonnage or place built disagreeing too
        if d > 3:
            tons_off = len(gt[a]) >= 2 and len(gt[b]) >= 2 and abs(med("t", a) - med("t", b)) > .25 * max(med("t", a), med("t", b))
            wa = gw[a].most_common(1)[0][0] if gw[a] else ""; wb = gw[b].most_common(1)[0][0] if gw[b] else ""
            place_off = len(wa) > 2 and len(wb) > 2 and contr(wa, wb) is False
            if tons_off: return "guard_years_and_tons"
            if place_off: return "guard_years_and_place"
    # official numbers are national series: compare only numbers under one flag (or none printed, as 1872-75)
    na = [n for n, k in gon[a].items() if k >= 2]; nb = [n for n, k in gon[b].items() if k >= 2]
    if any(numrel(x[0], z[0]) == "different" and x[1] == z[1] for x in na for z in nb) and not any(numrel(x[0], z[0]) != "different" for x in na for z in nb):
        return "guard_official_numbers"
    return None
def union(a, b):
    for k in ("y", "t"): _med.pop((k, a), None)
    parent[b] = a; vols[a] |= vols[b]; gy[a] += gy[b]; gt[a] += gt[b]; gon[a].update(gon[b]); gw[a].update(gw[b])
    vols[b] = set(); gy[b] = []; gt[b] = []; gon[b] = collections.Counter(); gw[b] = collections.Counter()

def consensus():
    """The name most entries of a ship agree on (a printed name counts double). Returns {root: (name key, name as printed)}."""
    g = collections.defaultdict(list)
    for i in range(len(E)): g[find(i)].append(i)
    out = {}
    for root, v in g.items():
        c = collections.Counter(); show = {}
        for i in v:
            k = nname(E[i]["ship_name"]); w = 2 if E[i]["name_basis"] == "printed" else 1
            c[k] += w; show.setdefault(k, collections.Counter())[E[i]["ship_name"]] += w
        # a short name that is the tail of a longer one in the same ship ("Wolfe" beside "General Wolfe") is the longer
        # name with its carried-down first word lost: its votes go to the longer name
        for s in sorted(c, key=len):
            longer = [k for k in c if k != s and len(k) > len(s) + 1 and k.endswith(s) and len(s) >= 3]
            if longer:
                t = max(longer, key=lambda k: c[k]); c[t] += c[s]; c[s] = 0
        k = max(c, key=lambda k: (c[k], len(k))); out[root] = (k, show[k].most_common(1)[0][0])
    return out

def main():
    t0 = time.time()
    load()
    n = len(E)
    parent.extend(range(n)); vols.extend({r["vol"]} for r in E)
    gy.extend([r["_y"]] if r["_y"] and not r["vol"].endswith("U") else [] for r in E)
    gt.extend([r["_t"]] if r["_t"] else [] for r in E)
    gon.extend(collections.Counter([(r["_on"], r["_fl"] if r["_fl"] not in ("gb", "") else "")] if len(r["_on"]) >= 4 else []) for r in E)
    gw.extend(collections.Counter([r["_w"][:6]] if len(r["_w"]) > 2 else []) for r in E)
    links = []; st = collections.Counter(); refused = []
    print(f"{n:,} entries loaded from {A.entries} ({len(VOLS)} volumes) in {time.time()-t0:.0f}s", flush=True)

    # ---- copies of one entry in one volume
    if not A.no_repeats:
        grp = collections.defaultdict(list)
        for i, r in enumerate(E):
            if r["_t"] and r["built_when"].strip(): grp[r["vol"], r["chunk"], r["_t"], r["built_when"].strip()].append(i)
        for key, idx in grp.items():
            if len(idx) < 2: continue
            for x, i in enumerate(idx):
                for j in idx[:x]:
                    a, b = E[i], E[j]
                    if not b["_rep"]: continue
                    nm = a["_n"] == b["_n"] or difflib.SequenceMatcher(None, a["_n"], b["_n"]).ratio() >= .8 or (len(a["_n"]) >= 4 and len(b["_n"]) >= 4 and (a["_n"].endswith(b["_n"]) or b["_n"].endswith(a["_n"])))
                    agree = bool(contr(a["_w"], b["_w"])) or (a["_m"] and b["_m"] and contr(a["_m"], b["_m"])) or (a["_o"] and b["_o"] and contr(a["_o"], b["_o"]))
                    if nm and agree:
                        ri, rj = find(i), find(j)
                        if ri != rj: union(rj, ri); E[i]["_rep"] = False; st["repeat_joined"] += 1; links.append((0, j, i, ["same_volume_repeat"], True))
                        break
        print(f"  repeats: {st['repeat_joined']:,} entries joined to an earlier copy in the same volume", flush=True)
    rep = [i for i in range(n) if E[i]["_rep"]]

    # Two rounds. The second blocks on each ship's consensus name from the first, so an entry whose own name was rebuilt
    # wrongly can still meet entries the name-free pass could not reach.
    for ROUND in (1, 2):
        if ROUND == 2:
            cn = consensus()
            for i, r in enumerate(E): r["_n"] = cn[find(i)][0]
        byname = collections.defaultdict(list)
        for i in rep:
            if len(E[i]["_n"]) >= 3: byname[E[i]["_n"]].append(i)
        # names one deletion apart share a key, so "Wetherhd"/"Wetherhed" style misreadings meet
        near = collections.defaultdict(set)
        for nm in byname:
            if len(nm) >= 6:
                for k in range(len(nm)): near[nm[:k] + nm[k+1:]].add(nm)
                near[nm].add(nm)
        jobs = [(idx, True) for idx in byname.values() if 1 < len(idx) <= 4000]
        jobs += [([i for nm in ns for i in byname[nm]], False) for ns in near.values() if len(ns) > 1]
        st["name_blocks_over_4000_skipped"] += sum(len(idx) > 4000 for idx in byname.values())
        jobs.sort(key=lambda j: -len(j[0]))
        pairs = {}
        with Pool(A.workers) as pool:
            for out in pool.imap_unordered(score_set, jobs, chunksize=8):
                for p in out:
                    k = (p[1], p[2])
                    if k not in pairs or p[0] > pairs[k][0]: pairs[k] = p
        pairs = list(pairs.values())
        # pairs on the official number alone (renamed ships keep their number)
        if not A.no_offno:
            byno = collections.defaultdict(lambda: collections.defaultdict(list))
            for i in rep:
                if len(E[i]["_on"]) >= 4: byno[E[i]["_on"]][E[i]["vol"]].append(i)
            have = {(p[1], p[2]) for p in pairs}
            for no, bv in byno.items():
                if len(bv) < 2 or any(len(v) > 1 for v in bv.values()): continue
                for va, vb in itertools.combinations(sorted(bv, key=VI.get), 2):
                    i, j = bv[va][0], bv[vb][0]; a, b = E[i], E[j]
                    if (i, j) in have or on_rel(a, b) != "same": continue
                    if not (a["_y"] and b["_y"] and abs(a["_y"] - b["_y"]) <= 1): continue
                    ta, tb = tpair(a, b); tn = bool(ta and tb and abs(ta - tb) <= .10 * max(ta, tb)); wh = bool(contr(a["_w"], b["_w"]))
                    if tn or wh: pairs.append((9, i, j, ["official_no", "built_year"] + ["tons"] * tn + ["built_where"] * wh, "number"))
        # keep a pair only if it is the best for both entries (towards that volume) by a margin of 1
        best = collections.defaultdict(list)
        for s, i, j, ev, ex in pairs:
            best[(i, E[j]["vol"])].append(s); best[(j, E[i]["vol"])].append(s)
        def clear(i, yr, s):
            v = sorted(best[(i, yr)], reverse=True)
            return v[0] == s and (len(v) == 1 or v[1] <= s - 1)
        for s, i, j, ev, ex in sorted(pairs, key=lambda p: (-p[0], p[1], p[2])):
            if not (clear(i, E[j]["vol"], s) and clear(j, E[i]["vol"], s)): st["ambiguous"] += 1; continue
            a, b = find(i), find(j)
            if a == b: st["already_joined"] += 1; continue
            why = conflict(a, b)
            if why:
                st[why] += 1
                if why.startswith("guard"): refused.append((s, i, j, ev, why))
                continue
            union(a, b); links.append((s, i, j, ev, ex)); st["linked" if ex != "number" else "linked_on_number_alone"] += 1
        print(f"  round {ROUND} name pass: {len(jobs):,} candidate sets, {len(pairs):,} scoring pairs, {time.time()-t0:.0f}s", flush=True)
        # Second pass, without the name. Carried-down names are often rebuilt wrongly ("Rio Renown" for Renown), so the same
        # row in two volumes can carry two names. Two entries are twins when the tons are identical, they sit at the same
        # place in the alphabetical run of their volumes (within POS), and either (a) build year and built place agree and
        # master agrees (or owner, when the volumes are within three years or the home port agrees), or (b) master and home port agree (the 1834+ books often print no build details).
        # A twin links only when it is the only twin of each entry in the other volume. The link is marked name_differs.
        cnt = collections.Counter(r["vol"] for r in E); seq = collections.Counter()
        for r in E: r["_pos"] = seq[r["vol"]] / cnt[r["vol"]]; seq[r["vol"]] += 1
        bytons = collections.defaultdict(lambda: collections.defaultdict(list))
        for i in rep:
            r = E[i]
            if r["_t"] and r["_t"] >= 20: bytons[r["_t"]][r["vol"]].append(i)
            if r["_g"] and r["_g"] >= 20: bytons["g", r["_g"]][r["vol"]].append(i)          # gross, 1892+
        tjobs = [dict(bv) for bv in bytons.values() if len(bv) > 1]
        tjobs.sort(key=lambda bv: -sum(len(v) for v in bv.values()))
        tw = []
        with Pool(A.workers) as pool:
            for out in pool.imap_unordered(twins_of, tjobs, chunksize=16): tw += out
        tw = list({(i, j): (i, j, ev) for i, j, ev in tw}.values())          # a pair found under net and gross counts once
        tc = collections.Counter()
        for i, j, ev in tw: tc[(i, E[j]["vol"])] += 1; tc[(j, E[i]["vol"])] += 1
        for i, j, ev in sorted(tw, key=lambda p: (-len(p[2]), p[0], p[1])):
            if tc[(i, E[j]["vol"])] != 1 or tc[(j, E[i]["vol"])] != 1: st["twin_ambiguous"] += 1; continue
            a, b = find(i), find(j)
            if a == b: st["twin_already_joined"] += 1; continue
            why = conflict(a, b)
            if why:
                st["twin_" + why] += 1
                if why.startswith("guard"): refused.append((len(ev) + 3, i, j, ev, "twin_" + why))
                continue
            union(a, b); links.append((len(ev) + 3, i, j, ev, None)); st["linked_by_twin"] += 1
        print(f"  round {ROUND} twin pass done, {time.time()-t0:.0f}s", flush=True)

    # ---- renamings: "(ex William D. Lawrence)", "(late Atlantic)", "Now named Joquina" (renamings.tsv, from renamings.py).
    # An entry joins the one ship that carried the other name in an earlier (former) or later (later) volume, if the
    # build year agrees within a year and the tonnage (within 10%) or the place built agrees, and the numbers do not differ.
    rn_file = os.path.join(A.entries, "renamings.tsv")
    if not A.no_renames and os.path.exists(rn_file):
        at = {r["entry_id"]: i for i, r in enumerate(E)}
        byn = collections.defaultdict(set)
        for i in rep:
            byn[nname(E[i]["ship_name"])].add(i); byn[E[i]["_n"]].add(i)
        def renamed_fits(a, b):
            if not (a["_y"] and b["_y"] and abs(a["_y"] - b["_y"]) <= 1): return None
            if on_rel(a, b) == "different": return None
            ta, tb = tpair(a, b)
            if ta and tb and abs(ta - tb) > .25 * max(ta, tb): return None
            ta, tb = tpair(a, b); tn = bool(ta and tb and abs(ta - tb) <= .10 * max(ta, tb))
            wh = bool(len(a["_w"]) > 2 and len(b["_w"]) > 2 and contr(a["_w"], b["_w"]))
            if contr(a["_w"], b["_w"]) is False and len(a["_w"]) > 2 and len(b["_w"]) > 2 and not tn: return None
            return (["tons"] * tn + ["built_where"] * wh + ["official_no"] * (on_rel(a, b) == "same")) if (tn or wh) else None
        for r in csv.DictReader(open(rn_file, encoding="utf-8"), delimiter="\t"):
            i = at.get(r["entry_id"]); key = nname(r["other_name"])
            if i is None or len(key) < 3: continue
            st["renaming_notes"] += 1
            vi = VI[E[i]["vol"]]
            hits = collections.defaultdict(list)
            for j in byn.get(key, ()):
                vj = VI[E[j]["vol"]]
                if (vj >= vi) if r["kind"] == "former" else (vj <= vi): continue
                if find(j) == find(i): continue
                ev = renamed_fits(E[i], E[j])
                if ev: hits[find(j)].append((len(ev), j, ev))
            if not hits: st["renaming_no_ship"] += 1; continue
            if len(hits) > 1: st["renaming_ambiguous"] += 1; continue
            root, cand = next(iter(hits.items()))
            k, j, ev = max(cand)
            a, b = find(i), find(j)
            if a == b: continue
            why = conflict(a, b)
            if why:
                st["renaming_" + why] += 1
                if why.startswith("guard"): refused.append((6, i, j, ["renamed", "built_year"] + ev, "renaming_" + why))
                continue
            union(a, b); links.append((6, i, j, ["renamed", "built_year"] + ev, "renamed")); st["linked_by_renaming"] += 1
        print(f"  renaming pass: {st['linked_by_renaming']:,} of {st['renaming_notes']:,} notes joined a ship, {time.time()-t0:.0f}s", flush=True)

    # ---- gaps: a ship in the volumes either side of one, missing from it
    if not A.no_gapfill:
        size = collections.Counter(find(i) for i in range(n))
        members = collections.defaultdict(dict)
        for i in rep: members[find(i)].setdefault(E[i]["vol"], i)
        lone = collections.defaultdict(lambda: collections.defaultdict(list))      # vol -> tons -> one-volume entries
        for i in rep:
            if size[find(i)] == 1:
                for t in {E[i]["_t"], E[i]["_g"]} - {None}: lone[E[i]["vol"]][t].append(i)
        def fits(x, e):
            tx, te = tpair(x, e)
            if not (tx and te and abs(tx - te) <= .03 * max(tx, te)): return False
            if x["_y"] and e["_y"] and abs(x["_y"] - e["_y"]) > 1 + bool((x["vol"] + e["vol"]).count("U")): return False
            if on_rel(x, e) == "different": return False
            k = [bool(contr(x["_w"], e["_w"])), bool(x["_m"] and e["_m"] and contr(x["_m"], e["_m"])), bool(x["_o"] and e["_o"] and len(x["_o"]) > 3 and contr(x["_o"], e["_o"])), bool(x["_p"] and e["_p"] and contr(x["_p"], e["_p"]))]
            if contr(x["_w"], e["_w"]) is False and len(x["_w"]) > 2 and len(e["_w"]) > 2: return 0          # places built disagree
            return (k[0] or k[1]) and sum(k)          # place built or master must agree; returns how many facts agree
        def named(x, e):
            a, b = x["_n"], nname(e["ship_name"])
            return a == b or difflib.SequenceMatcher(None, a, b).ratio() >= .75 or (len(b) >= 4 and (a.endswith(b) or b.endswith(a)))
        cand = []
        for ser in SERIES:
            ser = [v for v in ser if v in VOLS]
            for va, vb, vc in zip(ser, ser[1:], ser[2:]):
                for root, mv in members.items():
                    if va not in mv or vc not in mv or vb in mv: continue
                    x, z = E[mv[va]], E[mv[vc]]
                    if not (x["_y"] or z["_y"]): continue
                    found = set()
                    for ref in (x, z):
                      for rt in {ref["_t"], ref["_g"]} - {None}:
                        for t in range(int(rt * .97), int(rt * 1.03) + 2):
                            for e in lone[vb].get(t, ()):
                                er = E[e]
                                if not (fits(x, er) or fits(z, er)): continue
                                if not (er["_y"] and ((x["_y"] and abs(x["_y"] - er["_y"]) <= 1) or (z["_y"] and abs(z["_y"] - er["_y"]) <= 1))): continue
                                pos = (x["_pos"] + z["_pos"]) / 2
                                agree = max(fits(x, er) or 0, fits(z, er) or 0)
                                if named(x, er) or named(z, er) or (abs(er["_pos"] - pos) <= .02 and agree >= 2): found.add(e)
                    if found: cand.append((root, vb, sorted(found)))
        used = collections.Counter(e for root, vb, f in cand for e in f)
        for root, vb, found in cand:
            if len(found) != 1 or used[found[0]] != 1: st["gap_ambiguous"] += 1; continue
            e = found[0]; a, b = find(root), find(e)
            if a == b: continue
            why = conflict(a, b)
            if why: st["gap_" + why] += 1; continue
            union(a, b); links.append((5, root, e, ["gap_fill"], None)); st["linked_by_gap_fill"] += 1
        print(f"  gap pass: {st['linked_by_gap_fill']:,} entries placed, {time.time()-t0:.0f}s", flush=True)

    ships = collections.defaultdict(list)
    for i in range(n): ships[find(i)].append(i)
    print(n, "entries with a name |", len(ships), "ships |", dict(st))
    print("ships by number of volumes:", dict(sorted(collections.Counter(len({E[i]['vol'] for i in v}) for v in ships.values()).items())))
    for y in VOLS:
        k = sum(1 for r in E if r["vol"] == y); l = sum(1 for i, r in enumerate(E) if r["vol"] == y and vols[find(i)] - {y})
        if k: print(f"  {y}: {l:,} of {k:,} entries linked to another volume ({100*l/k:.0f}%)")
    print("links by evidence:", collections.Counter(" ".join(sorted(ev)) for s, i, j, ev, ex in links).most_common(12))
    print("links on names one letter apart:", sum(1 for l in links if l[4] is False), "| links without the name:", sum(1 for l in links if l[4] is None), "| on the official number alone:", sum(1 for l in links if l[4] == "number"))
    CN = consensus()
    order = sorted(ships.values(), key=lambda v: (E[v[0]]["_n"], E[v[0]]["entry_id"]))
    with open(A.out, "w", newline="", encoding="utf-8") as fh:
        cols = ["ship_id", "volumes_in_ship", "ship_name_consensus", "entry_id", "vol", "year", "ship_name", "name_basis", "rig", "master", "tons", "built_where", "built_when", "built_year", "owners", "port_belonging_to", "destined_voyage", "chunk", "no_as_printed"]
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(cols)
        for k, v in enumerate(order):
            nv = len({E[i]["vol"] for i in v})
            for i in sorted(v, key=lambda i: (VI[E[i]["vol"]], E[i]["entry_id"])):
                r = E[i]; w.writerow([f"s{k:06d}", nv, CN[find(i)][1], r["entry_id"], r["vol"], r["year"], r["ship_name"], r["name_basis"], r["rig"], r["master"], r["tons"], r["built_where"], r["built_when"], r["_y"] or "", r["owners"], r["port_belonging_to"], r["destined_voyage"], r["chunk"], r["no_as_printed"]])
    with open(A.links or (re.sub(r"ship_entries_linked", "ship_links", A.out) if "ship_entries_linked" in A.out else re.sub(r"\.tsv$", "", A.out) + "_links.tsv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(["score", "entry_a", "entry_b", "evidence", "name_match"])
        for s, i, j, ev, ex in links: w.writerow([s, E[i]["entry_id"], E[j]["entry_id"], " ".join(ev), "same" if ex is True else "name_differs" if ex is None else "official_number" if ex == "number" else "renamed" if ex == "renamed" else "one_letter_apart"])
    with open(re.sub(r"\.tsv$", "", A.out) + ".refused.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(["score", "entry_a", "entry_b", "evidence", "refused_because"])
        for s, i, j, ev, why in refused: w.writerow([s, E[i]["entry_id"], E[j]["entry_id"], " ".join(ev), why])
    print(f"done in {time.time()-t0:.0f}s")

if __name__ == "__main__":
    main()
