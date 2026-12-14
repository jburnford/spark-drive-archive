"""Match BHO-extracted works rows (VCH Essex 6, Old and New London) to OS works.

Candidates by firm name (token sets, directory word order ignored) or by the works'
distinctive name, then checked against the printed place: when the place names a
street we know, the works must lie within 300 m of it. Dates must not rule out the
edition. Output: os_first/bho_matches.tsv (candidates for review).
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import csv, glob, json, math, re, sys
from wd_keys import key

D = json.load(open(f'{ST}/map/map_data.json'))
INDS = D['inds']

def xy(lon, lat):
    return (lon * 69400.0, lat * 111200.0)

GENERIC = set('''works work mill mills brewery breweries distillery factory manufactory wharf wharfs yard yards
  dock docks gas iron ironworks chemical soap sugar refinery refineries the and of company co new old great
  little upper lower street road lane s london'''.split())
FIRM_GEN = {'sons', 'son', 'brothers', 'bros', 'messrs', 'mr', 'and', 'nephew', 'nephews', 'partners', 'mrs'}

def toks(s):
    return [t for t in key(s or '').split() if t]

# ---- OS works
works = []
for w in D['works']:
    polys = w[4]
    pts = [p for ring in polys for p in ring] if polys and isinstance(polys[0][0], list) else polys
    if pts and isinstance(pts[0][0], list):
        pts = [p for ring in pts for p in ring]
    cx = sum(p[0] for p in pts) / len(pts); cy = sum(p[1] for p in pts) / len(pts)
    firms = set()
    if w[16] and w[16][6] != 'loose': firms.add(w[16][0])  # firm links the map stands behind, not loose neighbours
    if w[12]: firms.add(str(w[12]))
    works.append(dict(rid=w[5], ed=w[0], name=w[1], type=w[2], inds=[INDS[i][2] for i in (w[6] or []) if isinstance(i, int) and i < len(INDS)],
                      firms=firms, xy=xy(cx, cy)))

# ---- streets
streets = {}
for s in D['streets']:
    k = s[0]
    coords = s[6] if len(s) > 6 else None
    if not coords: continue
    if isinstance(coords[0][0], list): coords = [p for part in coords for p in part]
    streets.setdefault(k, []).extend(xy(*p) for p in coords)
SKEYS = sorted(streets, key=len, reverse=True)

# districts: Wikidata items typed as an area of London (Q2755753), from the local snapshot extract
DIST = {}
for r in csv.DictReader(open(f'{WD}/wd_london_coords.tsv'), delimiter='\t'):
    if 'Q2755753' in (r['p31'] or '').split(';') and r['label'] and len(r['label']) > 2:
        DIST.setdefault(r['label'].lower(), (xy(float(r['lon']), float(r['lat'])), r['qid']))
DKEYS = sorted(DIST, key=len, reverse=True)

def district_in(place, parish):
    p = ' ' + re.sub(r'[^a-z ]', ' ', f"{place} {parish}".lower()) + ' '
    for k in DKEYS:
        if f' {k} ' in p:
            return k
    return None

def street_in(place):
    p = ' ' + re.sub(r'[^a-z ]', ' ', (place or '').lower().replace('&', ' and ')) + ' '
    p = re.sub(r'\bst\b', 'street', p); p = re.sub(r'\brd\b', 'road', p)
    for k in SKEYS:
        if len(k) > 6 and ' ' in k and f' {k} ' in p:
            return k
    return None

def dist_to(pts, q):
    return min(math.hypot(a - q[0], b - q[1]) for a, b in pts)

def distinctive(s):
    return frozenset(t for t in toks(s) if t not in GENERIC and len(t) > 2)

ABBR = {'wm': 'william', 'wn': 'william', 'jno': 'john', 'jn': 'john', 'chas': 'charles', 'thos': 'thomas', 'geo': 'george',
        'jas': 'james', 'jos': 'joseph', 'jsph': 'joseph', 'hy': 'henry', 'edw': 'edward', 'edwd': 'edward', 'fredk': 'frederick',
        'fdk': 'frederick', 'robt': 'robert', 'rd': 'richard', 'richd': 'richard', 'saml': 'samuel', 'benj': 'benjamin',
        'danl': 'daniel', 'alexr': 'alexander', 'alfd': 'alfred', 'wltr': 'walter', 'arthr': 'arthur'}
def firmset(s):
    return frozenset(ABBR.get(t, t) for t in toks(s) if t not in FIRM_GEN and len(ABBR.get(t, t)) > 1)

def edition_ok(r, ed):
    try: f = int(r['year_from'])
    except: f = None
    try: t = int(r['year_to'])
    except: t = None
    lo, hi = (1865, 1875) if ed == '1865' else (1893, 1895)
    if r['event'] in ('closed', 'moved_out') and f and f < lo: return False
    if t and t < lo: return False
    if f and f > hi and r['event'] in ('founded', 'moved_in', 'operating'): return False
    return True

rows = []
for f in sorted(glob.glob(f'{ST}/bho_extract/*.tsv')):
    for i, r in enumerate(csv.DictReader(open(f), delimiter='\t', quoting=csv.QUOTE_NONE)):
        r['bho_row'] = f"{f.rsplit('/', 1)[1][:-4]}:{i + 1}"
        rows.append(r)

# index works by firm tokens and distinctive name
by_firm = {}
for w in works:
    for fn in w['firms']:
        fs = firmset(fn)
        if fs: by_firm.setdefault(fs, []).append(w)
by_name = {}
for w in works:
    dn = distinctive(w['name'])
    if dn: by_name.setdefault(dn, []).append(w)

TRADE_GEN = GENERIC | set('manufacture manufacturer manufacturers manufacturing making maker makers trade other general and with for from'.split())
def stems(*texts):
    return {t[:5] for x in texts for t in toks(x) if t not in TRADE_GEN and len(t) > 3}
for w in works:
    w['stems'] = stems(w['name'], w['type'])

REJ = {(r['record_id'], r['bho_row']) for r in csv.DictReader(open(f'{ST}/os_first/bho_rejects.tsv'), delimiter='\t')}
out = []
for r in rows:
    cands = {}
    fs = firmset(r['firm'])
    if len(fs) >= 1:
        for k, ws in by_firm.items():
            # same tokens, or every BHO firm token is in the directory name and it has 2+ tokens
            if k == fs or (len(fs) >= 2 and fs <= k) or (len(k) >= 2 and k <= fs):
                for w in ws: cands.setdefault(w['rid'], (w, 'firm'))
    dn = distinctive(r['works_name'])
    caps = {t.lower() for t in re.findall(r"\b[A-Z][a-z]+", r['works_name'] or '')}
    if dn and dn & caps:
        for w in by_name.get(dn, []):
            cands.setdefault(w['rid'], (w, 'works name'))
    st = street_in(r['place'])
    dk = district_in(r['place'], r['parish']) or district_in(r['chapter_title'], '')
    def in_district(w, lim=3000):
        return dk and math.hypot(DIST[dk][0][0] - w['xy'][0], DIST[dk][0][1] - w['xy'][1]) <= lim
    if st and not cands:
        rs = stems(r['activity'], r['works_name'], r['products'])
        near = [w for w in works if rs & w['stems'] and in_district(w) and dist_to(streets[st], w['xy']) <= 150]
        if 0 < len({w['xy'] for w in near}) <= 2:
            for w in near: cands[w['rid']] = (w, 'street and trade')
    for rid, (w, how) in cands.items():
        if not edition_ok(r, w['ed']): continue
        if st and dk and in_district(w):
            d = round(dist_to(streets[st], w['xy']));  where = f'{st}, {dk}'
            if d > (150 if how == 'street and trade' else 300): continue
        elif dk:
            d = round(math.hypot(DIST[dk][0][0] - w['xy'][0], DIST[dk][0][1] - w['xy'][1])); where = dk + ' (district)'
            if d > 2000: continue
        else:
            continue
        m = re.search(r'BHO para (p\d+)', r['note'] or '')
        check = 'yes' if (st and how != 'street and trade') or (how == 'firm' and d <= 500) or (how == 'works name' and d <= 500) else 'probable'
        if (w['rid'], r['bho_row']) in REJ: continue
        out.append([w['rid'], w['ed'], w['name'], how, check, where, d, r['source'], r['chapter_title'], m.group(1) if m else '', r['bho_row'], r['firm'], r['works_name'], r['place'],
                    r['activity'], r['year_text'], r['event'], r['chapter_url'], r['printed_page'], r['quote']])

hdr = ['record_id', 'edition', 'os_label', 'how', 'check', 'where', 'dist_m', 'source', 'chapter_title', 'para', 'bho_row', 'firm', 'works_name', 'place', 'activity',
       'year_text', 'event', 'chapter_url', 'printed_page', 'quote']
with open(f'{ST}/os_first/bho_matches.tsv', 'w', newline='') as fo:
    wr = csv.writer(fo, delimiter='\t', lineterminator='\n'); wr.writerow(hdr); wr.writerows(out)
import collections
print(len(rows), 'BHO rows;', len(out), 'candidate pairs;', len({o[0] for o in out}), 'works;', len({o[6] for o in out}), 'BHO rows matched')
print(collections.Counter((o[3], o[4]) for o in out))
