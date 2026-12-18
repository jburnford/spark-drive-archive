"""PROVISIONAL working table: every place named in the Lloyd's Register ship entries of 1830-1900 (81 volumes,
from jburnford/lloyds_register data/), by role, linked to the port gazetteer where a rule or an earlier
decision allows it.

Roles: port_belonging_to (from 1834), destined_voyage (to the 1880s), built_where.

A printed name is decided, in this order, by:
  curated_*            a hand decision: ports/curated_lloyds_places.tsv (all volumes), then
                       ports/curated_lloyds_1830s_places.tsv. Kinds: port; place_in_port (a yard or district
                       within a gazetteer port); place (a place not in the gazetteer, by its Wikidata QID);
                       region, country, sea (a QID, not a port); trade; not_a_place; undecided
  earlier_lloyds       the same printed form already linked to a gazetteer port by the 1889-90 Lloyd's table
  exact                the same name as a gazetteer port, ignoring case and punctuation
  apostrophe           the letters before and after an apostrophe begin and end the name (Liverp'l = Liverpool)
  cut_short            a form ending in a full stop that begins the name, five letters or more (Jamai. = Jamaica)
  vowels_dropped       the name with only vowels left out (Sndrlnd = Sunderland); a four-letter form that keeps a
                       vowel is only a candidate (short_vowels_dropped: Berm. fits Bierum)
  begins_the_name, letters_in_order   looser rules, one-word ports only: candidates, not links
A rule counts only when one port fits, or one far better attested than the others (as in places_1830s.py).
Where nothing fits, the same rules are tried on the name with its region cut off ("Machias,Me." -> Machias;
basis + "_without_region") and with digits the OCR put for letters (Liverp'1 -> Liverp'l; basis + "_ocr_digit").
Names used fewer than MIN times are counted but not linked.

Output: OUT_DIR/lloyds_register_places.tsv, one row per role and printed name used MIN times or more (or decided
by hand), with its basis; the coverage of all uses, rare ones included, is printed.
scripts/build_port_gazetteer.py reads it from ports/: rule links and hand decisions only, not same-ships links.

usage: python3 scripts/lloyds_places_all.py LLOYDS_DATA_DIR ports
   or, in jburnford/lloyds_register: GHOST_ACRES_REPO=/path/to/spark-drive-archive python3 places_all.py data OUT_DIR
"""
import csv, re, gzip, glob, os, sys, collections, unicodedata
csv.field_size_limit(10**7)
DATA, OUT = sys.argv[1], sys.argv[2]
# the port gazetteer and the hand decisions live in the Global Ghost Acres repository (spark-drive-archive, ports/);
# this script is also kept in jburnford/lloyds_register as places_all.py, run there with GHOST_ACRES_REPO set
HERE = os.environ.get("GHOST_ACRES_REPO") or os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAZ = os.path.join(HERE, "ports", "port_gazetteer.tsv")
MIN = 3
ROLES = ("port_belonging_to", "destined_voyage", "built_where")
LLOYDS = {"lloyds_register_1830s", "lloyds_register_1889_90", "lloyds_register_1830_1900"}
STRONG = ("exact", "apostrophe", "cut_short", "vowels_dropped")
LETTERS = str.maketrans({"ø": "o", "æ": "ae", "ß": "ss", "ð": "d", "þ": "th", "ł": "l"})
# accented letters are read as plain ones (Åland = aland, Méans = means), not dropped (Åland was "land", and matched Luanda)
norm = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s.lower().translate(LETTERS)).encode("ascii", "ignore").decode())
rd = lambda p: csv.DictReader((gzip.open if p.endswith(".gz") else open)(p, "rt", encoding="utf-8"), delimiter="\t")

# ---- gazetteer
ports, weight = {}, {}
other_names = collections.defaultdict(set); lloyds_form = collections.defaultdict(set)
for v in rd(os.path.join(HERE, "ports", "port_name_variants.tsv")):
    # earlier decisions reused: the 1889-90 table (made with the flag and hand checks); the 1830s table's hand-made
    # decisions come in through CUR, its rule-made ones are worked out again here (it could not see the ports it added)
    if v["source"] == "lloyds_register_1889_90": lloyds_form[v["name_as_recorded"]].add(v["port_id"])
    if v["source"] not in LLOYDS or v["name_form"] in ("as_printed", "as_recorded"): other_names[v["port_id"]].add(v["name_as_recorded"])
names = collections.defaultdict(set)
for r in rd(GAZ):
    if r["place_kind"] != "port": continue
    ports[r["port_id"]] = r
    # a port only the earlier Lloyd's tables added (hand-checked, or grounded in Wikidata) is a target by its proper
    # name only: its contracted spellings came from these registers and must not feed back into the rules
    weight[r["port_id"]] = int(r["lloyds_1889_90_ships"] or 0) + 5 * len(set(r["sources"].split()) - LLOYDS) + (30 if 49.5 < float(r["lat"] or 0) < 61 and -11 < float(r["lon"] or 0) < 2 else 0)
    for n in [r["port_name"]] + sorted(other_names[r["port_id"]]):
        n = re.sub(r"\s*[,(].*", "", n)
        if len(norm(n)) >= 3: names[norm(n)].add(r["port_id"])
allports = {r["port_id"]: r for r in rd(GAZ)}
by_letter = collections.defaultdict(list)
for n, ids in names.items(): by_letter[n[0]].append((n, ids))
one_word = {n: {i for i in ids if norm(re.sub(r"\s*[,(].*", "", ports[i]["port_name"])) == n and " " not in ports[i]["port_name"].strip()} for n, ids in names.items()}
CUR = {r["place_as_printed"]: r for r in rd(os.path.join(HERE, "ports", "curated_lloyds_1830s_places.tsv"))}
# an 1830s hand decision names a port by its meaning only: pin it to the port it was published with, so that a port
# added since with a like name (St. Andrew's, Florida, for St. Andrew, N.B.) cannot take it
PUB30 = {r["place_as_printed"]: r["gazetteer_port_id"] for r in csv.DictReader(
    (l for l in open(os.path.join(HERE, "ports", "lloyds_1830s_ports.tsv"), encoding="utf-8") if not l.startswith("#")), delimiter="\t")
    if r["link_basis"] == "curated_port"}
for k, r in CUR.items():
    if r["kind"] == "port" and not r.get("gazetteer_port_id") and PUB30.get(k): r["gazetteer_port_id"] = PUB30[k]
CUR.update({r["place_as_printed"]: r for r in rd(os.path.join(HERE, "ports", "curated_lloyds_places.tsv"))})   # the all-volume decisions win

V = set("aeiouy")
def vowels_dropped(a, n):
    """a is n with only vowels left out, at least one of them inside the word (not Ulverston for Ulverstone)."""
    if a[0] != n[0] or len(a) >= len(n) or len(a) < 4 or n.rstrip("aeiouy") == a: return False
    i = 0
    for ch in n:
        if i < len(a) and a[i] == ch: i += 1
        elif ch not in V: return False
    return i == len(a)
def in_order(a, n):
    if len(a) < 5 or a[0] != n[0] or a[-1] != n[-1] or len(a) >= len(n): return False
    it = iter(n); return all(ch in it for ch in a)
def rules(p):
    a = norm(p)
    if len(a) < 3: return "", []
    if a in names: return "exact", sorted(names[a])
    hit = collections.defaultdict(set)
    pre = post = None
    if "'" in p: pre, post = [norm(x) for x in p.split("'", 1)]
    for n, ids in by_letter[a[0]]:
        if pre is not None and len(pre) >= 2 and len(pre) + len(post) < len(n) and n.startswith(pre) and n.endswith(post) and (post or len(pre) >= 4): hit["apostrophe"] |= ids
        if p.endswith(".") and len(a) >= 5 and len(n) > len(a) and n.startswith(a): hit["cut_short"] |= ids
        # a form of four letters that keeps a vowel fits too many names (Berm. = Bierum, Lond = Loanda, Gray = Gouraya):
        # a candidate only, unless it is all consonants (Lndn, Bmby)
        if vowels_dropped(a, n): hit["vowels_dropped" if len(a) >= 5 or not set(a[1:]) & set("aeiou") else "short_vowels_dropped"] |= ids
        if not p.endswith(".") and len(a) >= 5 and len(n) > len(a) and n.startswith(a): hit["begins_the_name"] |= one_word[n]
        if 2 * len(a) >= len(n) and in_order(a, n): hit["letters_in_order"] |= one_word[n]
    for basis in ("apostrophe", "cut_short", "vowels_dropped", "short_vowels_dropped", "begins_the_name", "letters_in_order"):
        if hit[basis]: return basis, sorted(hit[basis])
    return "", []
def pick(ids):
    ids = sorted(ids, key=lambda i: -weight[i])
    if len(ids) == 1: return ids[0]
    q = {ports[i]["wikidata_qid"] for i in ids}
    if len(q) == 1 and "" not in q: return ids[0]
    return ids[0] if weight[ids[0]] >= 3 * weight[ids[1]] + 10 else ""
# a region printed after a name ("Machias, Me.") must be named in the port's Wikidata description
REGIONS = {"me": "Maine", "mass": "Massachusetts", "ma": "Massachusetts", "nh": "New Hampshire", "ct": "Connecticut", "conn": "Connecticut", "ri": "Rhode Island",
           "ny": "New York", "nj": "New Jersey", "pa": "Pennsylvania", "del": "Delaware", "md": "Maryland", "va": "Virginia", "nc": "North Carolina", "sc": "South Carolina",
           "ga": "Georgia", "fla": "Florida", "ala": "Alabama", "la": "Louisiana", "tex": "Texas", "cal": "California", "or": "Oregon", "wash": "Washington", "mich": "Michigan",
           "ohio": "Ohio", "wis": "Wisconsin", "ill": "Illinois", "ns": "Nova Scotia", "nb": "New Brunswick", "pei": "Prince Edward Island", "pe": "Prince Edward Island",
           "que": "Quebec", "q": "Quebec", "ont": "Ontario", "nf": "Newfoundland", "nfd": "Newfoundland", "bc": "British Columbia", "nsw": "New South Wales"}
COUNTRY = {"us": "United States", "usa": "United States"}
def region_ok(p):
    return bool(region_of(p))
def region_of(p):
    r = norm(p.split(",", 1)[1])
    return REGIONS.get(r) or COUNTRY.get(r) or ""
def pick_in_region(p, ids):
    reg = region_of(p)
    return [i for i in ids if reg and reg.lower() in (ports[i]["wd_description"] + " " + ports[i]["port_name"]).lower()]
# register notation printed where a place is expected: bulkheads ("4 Blk Hds"), anchors and chain cables proved
# ("A&CP", "Lloyd's A&CP"), and the survey codes the 1830s script left out ("Srprs 48")
NOTATION = re.compile(r"^\d+\s*Blk\.?\s*Hds|\bA\.?\s*&\s*C\.?\s*P\b|^(?:Lloyd's\s+)?C\.?P\.?$|^(?:Srprs|lrp|Drp|trp|len)\b\.? ?\d")
FIRM = re.compile(r"&|\bCo\b\.?|\bBros\b\.?|\bSons\b|\bLim\b|\bLtd\b|\bMgrs\b")
FIRM_ONLY = re.compile(r"(?:Sons|Bros\.?|Mgrs\.?\)?|[A-Z][a-z]+ & Co\.?)")
def decide(p):
    """-> (basis, port_id or '', [ports that fit])"""
    if p in CUR:
        c = CUR[p]
        if c["kind"] == "place_in_port": return "curated_place_in_port", c["gazetteer_port_id"], []
        if c["kind"] != "port": return "curated_" + c["kind"], "", []
        pin = c.get("gazetteer_port_id", "")
        ids = [pin] if pin else sorted(names.get(norm(c["means"]), []), key=lambda i: (not ports[i]["lat"], -weight[i]))
        return ("curated_port", ids[0], []) if ids else ("curated_port_not_in_gazetteer", "", [])
    if len(lloyds_form.get(p, ())) == 1: return "earlier_lloyds", next(iter(lloyds_form[p])), []
    if NOTATION.search(p): return "register_notation", "", []
    tries = [(p, "")]
    if "," in p and region_ok(p): tries.append((p.split(",")[0].strip(), "_without_region"))
    if re.search(r"[A-Za-z']\d|\d[A-Za-z']", p): tries.append((re.sub(r"(?<=[A-Za-z'])1|1(?=[a-z])", "l", re.sub(r"(?<=[A-Za-z'])0|0(?=[a-z])", "o", p)), "_ocr_digit"))
    first = None
    for q, suffix in tries:
        basis, ids = rules(q)
        if suffix == "_without_region": ids = pick_in_region(p, ids)
        if not ids: continue
        best = pick(ids)
        if best and basis in STRONG: return basis + suffix, best, ids
        first = first or (basis + suffix, best, ids)
    # a place of build printed with its builder (1881-1900: "Newcastle C. Mitchell & Co.", "Short Bros. Sunderland"):
    # a port's whole name at the start or the end, and the rest a firm
    if FIRM.search(p) or len(p.split()) >= 2:
        w = p.replace(",", " ").split()
        for k in range(min(3, len(w) - 1), 0, -1):
            for part in (" ".join(w[:k]), " ".join(w[-k:])):
                a = norm(part)
                if len(a) >= 4 and a in names and FIRM.search(p.replace(part, "", 1)):
                    best = pick(names[a])
                    if best: return "place_with_builder", best, sorted(names[a])
    if FIRM_ONLY.fullmatch(p.strip()): return "builder_not_place", "", []
    if first:
        basis, best, ids = first
        return (basis, best, ids) if best else ("several_ports_fit", "", ids)
    return "", "", []

# ---- gather
reg = {}
p = os.path.join(DATA, "entry_ids.tsv.gz")
if os.path.exists(p): reg = {r["entry_id"]: r["registry_id"] for r in rd(p)}
T = collections.defaultdict(collections.Counter); SH = collections.defaultdict(set); VOLS = collections.defaultdict(set)
SV = collections.defaultdict(collections.Counter)      # (registry id, role) -> names printed for that ship in that role
for f in sorted(glob.glob(os.path.join(DATA, "entries", "entries_*.tsv*"))):
    for r in rd(f):
        for role in ROLES:
            v = (r.get(role) or "").strip()
            if not v or not re.search(r"[A-Za-z]{2}", v): continue
            k = (role, v); T[k][r["year"]] += 1; VOLS[k].add(r["vol"])
            if r["entry_id"] in reg: SH[k].add(reg[r["entry_id"]]); SV[(reg[r["entry_id"]], role)][v] += 1
print(f"{len(T):,} role-name pairs", file=sys.stderr)

# ---- decide each distinct name once
D = {}
todo = sorted({v for (role, v), c in T.items() if sum(c.values()) >= MIN or v in CUR})
for n, v in enumerate(todo):
    D[v] = decide(v)
    if n % 5000 == 0: print(n, len(todo), file=sys.stderr)

# ---- the same ships: a name no rule decides takes the port the same ships' other entries are linked to in the same
# role, when most of them agree and the printed letters fit that port's name. A ship's place of build never changes;
# its port of registry can, so that role needs more ships.
LINKED = lambda b: b in ("curated_port", "curated_place_in_port", "earlier_lloyds", "place_with_builder") or b.split("_without")[0].split("_ocr")[0] in STRONG
pnames = collections.defaultdict(set)
for n, ids in names.items():
    for i in ids: pnames[i].add(n)
for v, (b, pid, ids) in D.items():
    if LINKED(b) and pid in allports: pnames[pid].add(norm(re.sub(r"\s*[,(].*", "", allports[pid]["port_name"])))
def fits(a, pid):
    """the printed letters, all but one at most, appear in order in one of the port's names, with the same first letter"""
    for n in pnames[pid]:
        if not n or n[0] != a[0]: continue
        it = iter(n); hit = sum(ch in it for ch in a)
        if hit >= len(a) - (1 if len(a) >= 5 else 0): return True
    return False
NEED = {"built_where": 2, "port_belonging_to": 3}   # destinations change from voyage to voyage: no vote
VOTE = {}
for (role, v), ships in SH.items():
    b = D.get(v, ("rare", "", []))[0]
    if role not in NEED or LINKED(b) or b.startswith("curated_"): continue
    a = norm(v)
    if len(a) < 3: continue
    votes = collections.Counter(); voters = 0
    for sh in ships:
        c = collections.Counter()
        for w, k in SV[(sh, role)].items():
            if w == v: continue
            bw, pw, _ = D.get(w, ("rare", "", []))
            if LINKED(bw): c[pw] += k
        if c: voters += 1; votes[c.most_common(1)[0][0]] += 1
    if not votes: continue
    top, k = votes.most_common(1)[0]
    if k >= NEED[role] and k >= .75 * voters and fits(a, top): VOTE[(role, v)] = (top, f"{k}/{voters}")
print(f"same-ships links: {len(VOTE):,}", file=sys.stderr)

os.makedirs(OUT, exist_ok=True)
rows = []
for (role, v), yrs in T.items():
    n = sum(yrs.values())
    basis, pid, ids = D.get(v, ("rare", "", []))
    vote = ""
    if (role, v) in VOTE: pid, vote = VOTE[(role, v)]; basis = "same_ships"
    g = allports.get(pid)
    ys = sorted(yrs)
    c = CUR.get(v, {}) if basis.startswith("curated_") else {}
    name, qid = (g["port_name"], g["wikidata_qid"]) if g else (c.get("means", ""), c.get("wikidata_qid", ""))
    if basis == "curated_place_in_port": name = f'{c["means"]} (in {g["port_name"]})'
    rows.append([role, v, n, len(SH[(role, v)]) or "", len(VOLS[(role, v)]), ys[0], ys[-1], basis, pid, name, qid,
                 " | ".join(allports[i]["port_name"] for i in ids[:6]) if len(ids) > 1 else "", vote,
                 c.get("wd_description", "") if basis == "curated_place" else "", c.get("lat", "") if basis == "curated_place" else "",
                 c.get("lon", "") if basis == "curated_place" else ""])
rows.sort(key=lambda r: (r[0], -r[2], r[1]))
with open(os.path.join(OUT, "lloyds_register_places.tsv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh, delimiter="\t", lineterminator="\n")
    w.writerow(["role", "place_as_printed", "entries", "ships", "volumes", "first_year", "last_year", "link_basis", "gazetteer_port_id", "linked_name",
                "wikidata_qid", "ports_that_fit", "same_ships_vote", "wd_description", "lat", "lon"])
    w.writerows(r for r in rows if r[7] != "rare")

# ---- coverage
def group(b):
    if LINKED(b) or b.split("_without")[0].split("_ocr")[0] in STRONG: return "linked"
    if b == "curated_place": return "new_place"
    if b in ("register_notation", "builder_not_place"): return "not_a_port"
    if b == "same_ships": return "same_ships"
    if b.startswith("curated_") and b != "curated_undecided": return "not_a_port"
    if b in ("begins_the_name", "letters_in_order", "several_ports_fit") or b.startswith(("begins", "letters", "short_vowels")): return "candidate"
    if b == "rare": return "rare"
    return "unlinked"
for role in ROLES:
    c = collections.Counter(); tot = 0
    for r in rows:
        if r[0] == role: c[group(r[7])] += r[2]; tot += r[2]
    print(role, f"{tot:,} uses:", " ".join(f"{k} {100*c[k]/tot:.1f}%" for k in ("linked", "new_place", "same_ships", "not_a_port", "candidate", "unlinked", "rare")))
bb = collections.Counter()
for r in rows: bb[r[7]] += r[2]
print({k: v for k, v in bb.most_common()})
