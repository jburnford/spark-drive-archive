"""PROVISIONAL: built from one OCR reading (Chandra) of four volumes; later volumes are expected to correct it.

List every place named in the 1830s ship entries by role, and link the printed (mostly contracted) names
to the port gazetteer where a rule allows it.

Roles: port_belonging_to (1834 on), destined_voyage, built_where. Surveying-port codes are tallied apart.
A printed name is linked to a gazetteer port only when exactly one port fits, by one of:
  exact          the same name, ignoring case and punctuation
  vowels_dropped the printed form is the port's name with only vowels left out (Sndrlnd = Sunderland)
  apostrophe     the letters before and after an apostrophe begin and end the name (Liverp'l = Liverpool)
  cut_short      a form ending in a full stop that begins the name, four letters or more (Jamai. = Jamaica)
Anything else, and anything two ports fit, is left unlinked for a curated table. These are candidates from
one OCR reading, not checked by hand."""
import csv, re, glob, collections, sys
GAZ = sys.argv[1] if len(sys.argv) > 1 else "/home/jic823/spark-drive-archive/ports/port_gazetteer.tsv"
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
ports = {}; names = collections.defaultdict(set); weight = {}
CUR = {r["place_as_printed"]: r for r in csv.DictReader(open("curated_1830s_places.tsv", encoding="utf-8"), delimiter="\t")}
def in_order(a, n):
    """every letter of a appears in n in order, with the same first and last letter (Sndrld in Sunderland)."""
    if len(a) < 5 or a[0] != n[0] or a[-1] != n[-1] or len(a) >= len(n): return False
    it = iter(n); return all(ch in it for ch in a)
def pick(ids):
    """one port among several that fit: the same Wikidata entry under two gazetteer rows, or one far better attested
    (a British or Irish port counts for more: these are British registers)."""
    ids = sorted(ids, key=lambda i: -weight[i])
    if len(ids) == 1: return ids[0]
    q = {ports[i]["wikidata_qid"] for i in ids}
    if len(q) == 1 and "" not in q: return ids[0]
    return ids[0] if weight[ids[0]] >= 3 * weight[ids[1]] + 10 else ""
# names the gazetteer has from its other sources: this script's own earlier output (source lloyds_register_1830s)
# must not feed back into the linking
OWN = "lloyds_register_1830s"
other_names = collections.defaultdict(set)
for v in csv.DictReader(open(GAZ.replace("port_gazetteer.tsv", "port_name_variants.tsv"), encoding="utf-8"), delimiter="\t"):
    if v["source"] != OWN: other_names[v["port_id"]].add(v["name_as_recorded"])
for r in csv.DictReader(open(GAZ, encoding="utf-8"), delimiter="\t"):
    if r["place_kind"] != "port" or r["sources"].split() == [OWN]: continue
    r["names_as_recorded"] = " | ".join(sorted(other_names[r["port_id"]]))
    ports[r["port_id"]] = r
    weight[r["port_id"]] = int(r["lloyds_1889_90_ships"] or 0) + 5 * len([x for x in r["sources"].split() if x != OWN]) + (30 if 49.5 < float(r["lat"] or 0) < 61 and -11 < float(r["lon"] or 0) < 2 else 0)
    for n in [r["port_name"]] + r["names_as_recorded"].split(" | "):
        n = re.sub(r"\s*[,(].*", "", n)
        if len(norm(n)) >= 3: names[norm(n)].add(r["port_id"])
V = set("aeiouy")
def vowels_dropped(a, n):
    """a is n with only vowels removed (first letter kept)."""
    if not a or a[0] != n[0] or len(a) >= len(n) or len(a) < 3: return False
    i = 0
    for ch in n:
        if i < len(a) and a[i] == ch: i += 1
        elif ch not in V: return False
    return i == len(a)
def link(printed):
    p = printed.strip(); a = norm(p)
    if len(a) < 3: return "", []
    if a in names: return "exact", sorted(names[a])
    hit = collections.defaultdict(set)
    for n, ids in names.items():
        if n[0] != a[0]: continue
        if vowels_dropped(a, n): hit["vowels_dropped"] |= ids
        if "'" in p:
            pre, post = [norm(x) for x in p.split("'", 1)]
            if len(pre) >= 2 and len(pre) + len(post) < len(n) and n.startswith(pre) and n.endswith(post) and (post or len(pre) >= 4): hit["apostrophe"] |= ids
        if p.endswith(".") and len(a) >= 4 and n.startswith(a) and len(n) > len(a): hit["cut_short"] |= ids
        one_word = {i for i in ids if norm(re.sub(r"\s*[,(].*", "", ports[i]["port_name"])) == n and " " not in ports[i]["port_name"].strip()}
        if not p.endswith(".") and len(a) >= 5 and n.startswith(a) and len(n) > len(a): hit["begins_the_name"] |= one_word
        if in_order(a, n) and 2 * len(a) >= len(n): hit["letters_in_order"] |= one_word
    for basis in ("apostrophe", "cut_short", "vowels_dropped", "begins_the_name", "letters_in_order"):
        if hit[basis]: return basis, sorted(hit[basis])
    return "", []
T = collections.defaultdict(lambda: collections.Counter()); S = collections.Counter()
def without_repeats(rows):
    """Leave out rows Chandra repeated: three or more identical rows running keep only the first (as in ships_split.py)."""
    sig = [(r["name_rig_master"].replace("—", "").strip(), r["tons"], r["built_where"], r["owners"]) for r in rows]
    i = 0
    while i < len(rows):
        j = i
        while j + 1 < len(rows) and sig[j + 1] == sig[i]: j += 1
        yield rows[i]
        if j - i < 2: yield from rows[i + 1:j + 1]
        i = j + 1
for f in sorted(glob.glob("ships_*.tsv")):
    for r in without_repeats(list(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"))):
        for role in ("port_belonging_to", "destined_voyage", "built_where"):
            v = r[role].strip()
            if v and re.search(r"[A-Za-z]{2}", v) and not re.fullmatch(r"[\d. ]+", v): T[(role, v)][r["year"]] += 1
        if r["survey_port"]: S[(r["year"], r["survey_port"])] += 1
rows = []; st = collections.defaultdict(collections.Counter)
for (role, v), yrs in T.items():
    n = sum(yrs.values())
    if v in CUR and CUR[v]["kind"] == "undecided":
        rows.append([role, v, n, " ".join(f"{y}:{c}" for y, c in sorted(yrs.items())), "", "", "", "", "", "", ""]); st[role]["names"] += 1; st[role]["entries"] += n; continue
    if v in CUR and CUR[v]["kind"] == "port":
        # a curated contraction: the port of that name in the gazetteer, the best attested if several share it
        pin = CUR[v].get("gazetteer_port_id", "")
        if pin and pin not in ports: sys.exit(f"curated row {v}: {pin} is not a port in the gazetteer")
        ids = [pin] if pin else sorted(names.get(norm(CUR[v]["means"]), []), key=lambda i: (not ports[i]["lat"], -weight[i])); g = ports[ids[0]] if ids else None
        rows.append([role, v, n, " ".join(f"{y}:{c}" for y, c in sorted(yrs.items())), "curated_port" if g else "curated_port_not_in_gazetteer",
                     ids[0] if g else "", g["port_name"] if g else CUR[v]["means"], g["wikidata_qid"] if g else "", g["lat"] if g else "", g["lon"] if g else "", ""])
        st[role]["names"] += 1; st[role]["entries"] += n
        if g: st[role]["names_linked"] += 1; st[role]["entries_linked"] += n
        else: st[role]["entries_port_not_in_gazetteer"] += n
        continue
    if v in CUR or re.match(r"(Srprs|lrp|Drp|trp|len)\b\.? ?\d", v):
        k = CUR[v]["kind"] if v in CUR else "not_a_place"
        rows.append([role, v, n, " ".join(f"{y}:{c}" for y, c in sorted(yrs.items())), "curated_" + k, "", CUR[v]["means"] if v in CUR else "", "", "", "", ""])
        st[role]["names"] += 1; st[role]["entries"] += n; st[role]["entries_not_a_port"] += n; continue
    basis, ids = link(v)
    best = pick(ids) if ids else ""
    one = bool(best); ids = [best] + [i for i in ids if i != best] if best else ids
    g = ports[best] if one else None
    rows.append([role, v, n, " ".join(f"{y}:{c}" for y, c in sorted(yrs.items())), basis if one else ("several_ports_fit" if ids else ""),
                 ids[0] if one else "", g["port_name"] if g else "", g["wikidata_qid"] if g else "", g["lat"] if g else "", g["lon"] if g else "",
                 " | ".join(ports[i]["port_name"] for i in ids[:6]) if len(ids) > 1 and not one else ""])
    st[role]["names"] += 1; st[role]["entries"] += n
    if one: st[role]["names_linked"] += 1; st[role]["entries_linked"] += n
rows.sort(key=lambda r: (r[0], -r[2]))
with open("places_1830s.tsv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, delimiter="\t", lineterminator="\n")
    w.writerow("role place_as_printed entries entries_by_year link_basis gazetteer_port_id linked_name wikidata_qid lat lon ports_that_fit".split()); w.writerows(rows)
with open("survey_port_codes_1830s.tsv", "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(["year", "code_as_printed", "entries"])
    w.writerows([y, c, n] for (y, c), n in sorted(S.items(), key=lambda x: (x[0][0], -x[1])))
for role, c in st.items(): print(role, dict(c), f"{c['entries_linked']/c['entries']:.0%} of entries linked, {c['entries_not_a_port']/c['entries']:.0%} not a port, {c['entries_port_not_in_gazetteer']/c['entries']:.1%} a port not in the gazetteer")
bb = collections.Counter(); 
for r in rows: bb[r[4]] += r[2]
print(dict(bb))
for role in ("port_belonging_to", "destined_voyage", "built_where"):
    R = [r for r in rows if r[0] == role]
    print("==", role, "linked:", [(r[1], r[6], r[4][:5]) for r in R if r[5]][:14])
    print("   letters_in_order:", [(r[1], r[6], r[2]) for r in R if r[4] == "letters_in_order"][:25])
    print("   begins:", [(r[1], r[6], r[2]) for r in R if r[4] == "begins_the_name"][:12])
    print("   unlinked:", [(r[1], r[2], r[10][:40]) for r in R if not r[5] and not r[4].startswith("curated")][:24])
