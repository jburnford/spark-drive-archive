"""Measures of a ship linking, to be rerun after every change.   python3 evaluate_links.py ship_entries_linked.tsv [label]

Reads the linked file (entry_id -> ship_id) plus the entries_*.tsv files and official_nos_1870s.tsv beside it.
What each measure can and cannot show is said where it is printed. None of them is a check against the page."""
import csv, re, sys, glob, collections, statistics, json, zlib
HIDDEN = lambda e: zlib.crc32(e.encode()) % 2 == 0     # the half of the official numbers a linker run with --holdout never sees
VOLS = ("1830S", "1830U", "1831S", "1831U", "1832S", "1832U", "1833S", "1833U", "1834", "1835", "1836", "1837", "1838", "1839", "1840", "1841", "1842", "1844", "1845", "1846", "1847", "1848", "1849", "1850", "1851", "1852", "1853", "1854", "1855", "1856", "1857", "1858", "1859", "1860", "1861", "1862", "1863", "1864", "1865", "1866", "1867", "1868", "1869", "1870", "1871", "1872", "1873", "1874", "1875", "1876", "1877", "1878", "1879", "1880", "1881", "1882", "1883", "1884", "1885", "1886", "1887", "1888", "1888UR", "1889", "1890", "1892SV", "1892St", "1893St", "1893SV", "1894SV", "1894St", "1895St", "1896SV", "1897SV", "1897St", "1898SV", "1898St", "1899SV", "1899St", "1900SV", "1900St")
VI = {v: i for i, v in enumerate(VOLS)}
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
def nname(s): return norm(re.sub(r"\b(the|of)\b", "", s.lower()).replace("&", "and"))
def offnos():
    out = {}
    for f in glob.glob("entries_*.tsv"):
        with open(f, encoding="utf-8") as fh:
            rd = csv.DictReader(fh, delimiter="\t")
            if "official_no" not in rd.fieldnames or f.startswith("entries_187"): continue
            for r in rd:
                if r["official_no"]: out[r["entry_id"]] = (r["official_no"], r.get("flag", ""))
    for r in csv.DictReader(open("official_nos_1870s.tsv", encoding="utf-8"), delimiter="\t"): out[r["entry_id"]] = (r["official_no"], "")
    return {e: v for e, v in out.items() if HIDDEN(e)}
def numrel(a, b):
    if a == b: return "same"
    if len(a) == len(b) and sum(x != y for x, y in zip(a, b)) == 1: return "one_digit_off"
    if abs(len(a) - len(b)) == 1:
        s, l = sorted((a, b), key=len)
        if any(l[:k] + l[k+1:] == s for k in range(len(l))): return "one_digit_off"
    return "different"
def main(path, label=""):
    L = list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"))
    ships = collections.defaultdict(list)
    for r in L: ships[r["ship_id"]].append(r)
    sid = {r["entry_id"]: r["ship_id"] for r in L}
    R = {}
    print(f"==== {label or path}")
    # ---- counts
    n = len(L); multi = [v for v in ships.values() if len({e['vol'] for e in v}) > 1]
    R["entries"] = n; R["ships"] = len(ships); R["ships_one_volume"] = len(ships) - len(multi)
    R["entries_linked_pct"] = round(100 * sum(len(v) for v in multi) / n, 1)
    print(f"COUNTS  {n:,} entries -> {len(ships):,} ship ids; {R['ships_one_volume']:,} ids ({100*R['ships_one_volume']/len(ships):.0f}%) in one volume only; {R['entries_linked_pct']}% of entries linked to another volume")
    per = collections.Counter(); tot = collections.Counter()
    for v in ships.values():
        m = len({e["vol"] for e in v}) > 1
        for e in v: tot[e["vol"]] += 1; per[e["vol"]] += m
    R["linked_by_vol"] = {v: round(100 * per[v] / tot[v]) for v in VOLS if tot[v]}
    print("   linked % by volume: " + " ".join(f"{v}:{R['linked_by_vol'][v]}" for v in VOLS if tot[v]))
    # ---- 1. official numbers
    off = offnos()
    c = collections.Counter(); bad = []
    for s, v in ships.items():
        w = sorted((e for e in v if e["entry_id"] in off), key=lambda e: VI[e["vol"]])
        for a, b in zip(w, w[1:]):                      # consecutive numbered entries of a ship
            if a["vol"] == b["vol"]: continue
            (na, fa), (nb, fb) = off[a["entry_id"]], off[b["entry_id"]]
            rel = numrel(na, nb); c[rel] += 1
            if rel == "different": bad.append((a, b, na, nb))
    t = sum(c.values()) or 1
    R["offno_link_same"] = c["same"]; R["offno_link_one_off"] = c["one_digit_off"]; R["offno_link_different"] = c["different"]
    R["offno_link_different_pct"] = round(100 * c["different"] / t, 2)
    print(f"1. OFFICIAL NUMBERS ON LINKS (1872-1900; the held-out half of the numbers only): of {t:,} links between entries that both carry a number: same {c['same']:,} ({100*c['same']/t:.1f}%), one digit off {c['one_digit_off']:,} ({100*c['one_digit_off']/t:.1f}%), different {c['different']:,} ({100*c['different']/t:.2f}%)")
    print("   'different' = wrong link, or a number misread in two or more digits, or (1872-75) another number in the notes taken for it. An upper bound on wrong links among numbered ships.")
    # recall: the same number in two volumes, flags not in conflict, names alike -> are they one ship?
    byno = collections.defaultdict(list)
    ent = {r["entry_id"]: r for r in L}
    for e, (no, fl) in off.items():
        if e in ent and len(no) >= 4: byno[no].append(e)
    rc = collections.Counter(); miss = []
    for no, es in byno.items():
        es = sorted(es, key=lambda e: VI[ent[e]["vol"]])
        for a, b in zip(es, es[1:]):
            if ent[a]["vol"] == ent[b]["vol"]: continue
            fa, fb = off[a][1], off[b][1]
            if fa and fb and fa != fb: continue
            x, y = nname(ent[a]["ship_name"]), nname(ent[b]["ship_name"])
            ty = ent[a]["built_year"] == ent[b]["built_year"] and ent[a]["built_year"] != ""
            alike = x == y or (len(x) > 4 and (x in y or y in x))
            if not (alike or ty): rc["skipped: neither name nor build year agree (number clash or misreading)"] += 1; continue
            k = "name_same" if alike else "name_differs_year_same"
            rc[k, sid[a] == sid[b]] += 1
            if sid[a] != sid[b]: miss.append((a, b, no))
    for k in ("name_same", "name_differs_year_same"):
        tt = rc[k, True] + rc[k, False]
        R[f"offno_recall_{k}"] = round(100 * rc[k, True] / max(1, tt), 1); R[f"offno_pairs_{k}"] = tt
        print(f"   SAME NUMBER, TWO VOLUMES ({k}): {tt:,} pairs, {rc[k, True]:,} in one ship ({100*rc[k, True]/max(1,tt):.1f}%), {rc[k, False]:,} left apart")
    print("   Shows missed links among ships with a number read alike twice. Says nothing about 1830-1871 or about ships without numbers (most foreign ships).")
    # ---- 2. missing between
    series = [("1830-33 Shipowners", ["1830S", "1831S", "1832S", "1833S"]), ("1830-33 Underwriters", ["1830U", "1831U", "1832U", "1833U"]),
              ("1834-1850", ["1833S", "1834", "1835", "1836", "1837", "1838", "1839", "1840", "1841", "1842", "1844", "1845", "1846", "1847", "1848", "1849", "1850", "1851"]),
              ("1851-1863", ["1850", "1851", "1852", "1853", "1854", "1855", "1856", "1857", "1858", "1859", "1860", "1861", "1862", "1863", "1864"]),
              ("1864-1889 Lloyd's", ["1863", "1864", "1865", "1866", "1867", "1868", "1869", "1870", "1871", "1872", "1873", "1874", "1875", "1876", "1877", "1878", "1879", "1880", "1881", "1882", "1883", "1884", "1885", "1888", "1889", "1892SV"]),
              ("1886-1890 Universal", ["1886", "1887", "1888UR", "1890"]),
              ("1892-1900 steamers", ["1892St", "1893St", "1894St", "1895St", "1897St", "1898St", "1899St", "1900St"]),
              ("1892-1900 sailing", ["1892SV", "1893SV", "1894SV", "1896SV", "1897SV", "1898SV", "1899SV", "1900SV"])]
    sv = {s: {e["vol"] for e in v} for s, v in ships.items()}
    inv = collections.defaultdict(set)
    for s, vs in sv.items():
        for v in vs: inv[v].add(s)
    R["gap"] = {}; gapv = {}
    print("2. MISSING BETWEEN: ships in the volume before and the volume after, but not in the one between")
    for name, seq in series:
        both = missing = 0
        for a, b, d in zip(seq, seq[1:], seq[2:]):
            x = inv[a] & inv[d]; m = len(x - inv[b]); both += len(x); missing += m; gapv[b] = round(100 * m / max(1, len(x)), 1)
        R["gap"][name] = round(100 * missing / max(1, both), 1)
        print(f"   {name:22} {missing:6,} of {both:7,}  {100*missing/max(1,both):5.1f}%")
    R["gap_by_vol"] = gapv
    print("   worst volumes: " + ", ".join(f"{v} {p}%" for v, p in sorted(gapv.items(), key=lambda x: -x[1])[:10]))
    print("   A missed link, a ship truly left out for a year, a page not scanned or an entry not parsed all count here. Wrong merges can lower it, so read it with 3.")
    # ---- 3. conflicts inside ships
    cy = ct = cb = nm = 0; ny = nt = 0
    for v in multi:
        nm += 1
        ys = [int(e["built_year"]) for e in v if e["built_year"] and not e["vol"].endswith("U")]
        ts = [int(e["tons"]) for e in v if e["tons"].isdigit() and int(e["tons"]) > 0]
        yb = tb = False
        if len(ys) >= 2:
            ny += 1; my = statistics.median(ys); yb = any(abs(y - my) > 2 for y in ys)
        if len(ts) >= 2:
            nt += 1; mt = statistics.median(ts); tb = any(abs(x - mt) > .25 * mt for x in ts)
        cy += yb; ct += tb
        # an entry off on both counts at once is very unlikely to be a misreading
        if len(ys) >= 2 and len(ts) >= 2:
            for e in v:
                if e["built_year"] and e["tons"].isdigit() and not e["vol"].endswith("U") and abs(int(e["built_year"]) - my) > 2 and abs(int(e["tons"]) - mt) > .25 * mt: cb += 1; break
    R["ships_multi"] = nm; R["conflict_year_pct"] = round(100 * cy / max(1, ny), 2); R["conflict_tons_pct"] = round(100 * ct / max(1, nt), 2); R["conflict_both"] = cb
    print(f"3. CONFLICTS INSIDE SHIPS ({nm:,} ships in 2+ volumes): build years more than 2 from the ship's median {cy:,} ({R['conflict_year_pct']}%); a tonnage more than 25% from the median {ct:,} ({R['conflict_tons_pct']}%); an entry off on BOTH at once {cb:,}")
    print("   Year or tons alone mixes wrong merges with misreadings and real re-measurement. 'Both at once' is close to a count of ships holding a wrong entry, but misses wrong merges of similar ships.")
    # ---- 4. same-volume duplicates
    k = collections.defaultdict(set)
    for r in L:
        if r["tons"].isdigit() and r["built_when"]: k[r["vol"], nname(r["ship_name"]), r["tons"], r["built_when"], norm(r["master"])[-5:]].add(r["ship_id"])
    d = sum(len(s) - 1 for s in k.values() if len(s) > 1)
    R["dup_ids"] = d
    print(f"4. SAME-VOLUME REPEATS: {d:,} extra ship ids that are a second copy of an entry in the same volume (same name, tons, build year, master)")
    # ---- 5. names
    junk = re.compile(r"\d|\b(Iron|Scw|Sew|Stm|YM|I\.B|Bk|Bg|Sr|Sw|Bn)\b")
    diff = sum(1 for v in multi for e in v if nname(e["ship_name"]) != nname(e["ship_name_consensus"]))
    tm = sum(len(v) for v in multi)
    R["name_differs_from_consensus_pct"] = round(100 * diff / max(1, tm), 1)
    R["junk_names"] = sum(1 for r in L if junk.search(r["ship_name"]))
    R["junk_consensus_names"] = sum(1 for v in ships.values() if junk.search(v[0]["ship_name_consensus"]))
    print(f"5. NAMES: {R['name_differs_from_consensus_pct']}% of entries in multi-volume ships carry a name other than their ship's consensus name; "
          f"{R['junk_names']:,} entries and {R['junk_consensus_names']:,} ship ids have a name holding a digit or a rig/material word (Iron, Scw, Bk, Sr ...)")
    print("   The first is not an error rate: renamings and spelling variants are real. The second counts plainly broken names.")
    json.dump(R, open(re.sub(r"\.tsv$", "", path) + ".eval.json", "w"), indent=1)
    return R, bad, miss
if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "")
