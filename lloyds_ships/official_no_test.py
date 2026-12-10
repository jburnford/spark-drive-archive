"""TEST: join the 1898, 1899 and 1900 sailing-vessel volumes on the printed official number (and, separately,
on the signal letters) and see how often the other columns agree. The number is the register's own identifier,
so this measures the reading without leaning on our own linking. Official numbers are national series
(British and United States numbers overlap), so a join also needs the flags not to disagree."""
import csv, re, collections, random
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
D = {y: list(csv.DictReader(open(f"ships_{y}_sv.tsv", encoding="utf-8"), delimiter="\t")) for y in (1898, 1899, 1900)}
F = ["name", "material_rig", "tons", "built_year", "built_where", "owners", "port"]
def table(key):
    for a, b in ((1898, 1899), (1899, 1900), (1898, 1900)):
        ia = collections.defaultdict(list); ib = collections.defaultdict(list)
        for r in D[a]:
            if r[key]: ia[r[key]].append(r)
        for r in D[b]:
            if r[key]: ib[r[key]].append(r)
        c = collections.Counter(); pairs = []
        for k in set(ia) & set(ib):
            if len(ia[k]) > 1 or len(ib[k]) > 1: c["key_twice_in_a_volume"] += 1; continue
            x, z = ia[k][0], ib[k][0]
            if x["flag"] and z["flag"] and x["flag"] != z["flag"]: c["flags_differ"] += 1; continue
            c["pairs"] += 1; pairs.append((x, z))
            for f in F:
                u, v = (x[f], z[f]) if f in ("tons", "built_year") else (norm(x[f]), norm(z[f]))
                c[f, "blank" if not u or not v else "same" if u == v else "differs"] += 1
        n = c["pairs"]
        print(f"{a}-{b} on {key}: {len(ia):,} / {len(ib):,} keys, {n:,} joined, {c['key_twice_in_a_volume']} left out as seen twice, {c['flags_differ']} flags differ")
        for f in F: print(f"    {f:13} same {100*c[f,'same']/n:5.1f}%   differs {100*c[f,'differs']/n:5.1f}%   blank {100*c[f,'blank']/n:5.1f}%")
    return pairs
P = table("official_no"); table("signal")
random.seed(4)
print("\nsample of joins on official number where the name differs (1898 vs 1900):")
bad = [(x, z) for x, z in P if norm(x["name"]) and norm(z["name"]) and norm(x["name"]) != norm(z["name"])]
for x, z in random.sample(bad, 14): print("  ", x["official_no"], "|", x["name"], "|", x["built_year"], x["tons"], "  <>  ", z["name"], "|", z["built_year"], z["tons"])
print("\nsample where the build year differs:")
bad = [(x, z) for x, z in P if x["built_year"] and z["built_year"] and x["built_year"] != z["built_year"]]
print(len(bad)); 
for x, z in random.sample(bad, 10): print("  ", x["official_no"], "|", x["name"], "|", x["built_year"], x["tons"], x["flag"], "  <>  ", z["name"], "|", z["built_year"], z["tons"], z["flag"])
