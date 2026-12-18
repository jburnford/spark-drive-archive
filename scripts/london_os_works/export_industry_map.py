"""Export the map data, organised by the draft industry list.

OS works and directory sites are classified with the draft list's words (the same matcher as
scripts/test_draft_industry_list.py). A directory site matches an OS works that shares a draft
industry, within 100 m (house number), 150 m (junction) or 40 m of its street line (mid-street):
strict when placed by house number or junction, loose when placed only to the street. Nearness
alone, or a shared sector (saw mills and steam printers are both "wood, paper and print"), is
not a match: the two must make the same kind of thing.
"""
OCR1_COMMIT = '358f2d845e366726104ec551a6943f943f8ad8e6'   # ocr_1 v1.1.1: cite raw OCR at a fixed commit
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import csv, json, math, os, re, sys
from collections import Counter, defaultdict

import geopandas as gpd
import pandas as pd
import pyproj
from shapely import STRtree
from shapely.geometry import Point, shape

from compare_directory_industry import norm_trade  # noqa: E402
from test_draft_industry_list import matcher  # noqa: E402

tr = pyproj.Transformer.from_crs(27700, 4326, always_xy=True)
fwd = pyproj.Transformer.from_crs(4326, 27700, always_xy=True)
r5 = lambda v: round(v, 5)

# ---- draft list
T = pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False)
match = matcher(T)
sectors = list(dict.fromkeys(T.sector))
iid = {i: n for n, i in enumerate(T.industry_id)}
sector_of = {i: sectors.index(s) for i, s in zip(T.industry_id, T.sector)}
inds_out = [[r.industry_id, sectors.index(r.sector), r.label, r.scope_note,
             '' if r.oe18 == 'none' else r.oe18.replace('oe:ind_', ''), r.oe18_relation]
            for r in T.itertuples()]

# ---- OS works: the label decides; then a directory entry that names the works; then the coder's type
from os_label_text import os_text  # noqa: E402
R = pd.read_csv(f'{LDN}/london_industry_records.tsv', sep='\t', keep_default_na=False, dtype=str)
R['text'] = [os_text(n, p) for n, p in zip(R.map_name, R.products_field)]
R['inds'] = R.text.map(match)
by_type = defaultdict(Counter)
for r in R[R.inds.map(len) > 0].itertuples():
    for i in r.inds:
        by_type[r.map_type][i] += 1
default = {t: c.most_common(1)[0][0] for t, c in by_type.items()
           if c.most_common(1)[0][1] >= 0.6 * sum(c.values())}
type_sector = {}
for t, c in by_type.items():
    sc = Counter()
    for i, n in c.items():
        sc[sector_of[i]] += n
    s_, n_ = sc.most_common(1)[0]
    if n_ >= 0.6 * sum(sc.values()):
        type_sector[t] = s_
RES = pd.read_csv(f'{ST}/os_first/unplaced_resolved.tsv', sep='\t', keep_default_na=False, dtype=str)
RES = RES[RES.industry != '']
dir_ind = dict(zip(RES.record_id, RES.industry))
from graces import graces_name  # noqa: E402
dir_ev = {r.record_id: [r.firm, r.trade, r.how, r.dist_m, r.src, graces_name(r.firm)] for r in RES.itertuples()}
HAND = pd.read_csv(f'{LDN}/curated_os_works_readings.tsv',
                   sep='\t', keep_default_na=False, dtype=str)
hand_ind = dict(zip(HAND.record_id, HAND.industry))
hand_ev = {r.record_id: [r.reading, r.source, r.note] for r in HAND.itertuples()}
via, inds = [], []
for rid, i, t in zip(R.record_id, R.inds, R.map_type):
    if i:
        via.append(0); inds.append(i)
    elif rid in hand_ind:
        via.append(5); inds.append([hand_ind[rid]])
    elif rid in dir_ind:
        via.append(3); inds.append([dir_ind[rid]])
    elif default.get(t):
        via.append(1); inds.append([default[t]])
    elif t in type_sector:
        via.append(4); inds.append([])
    else:
        via.append(2); inds.append([])
R['via'] = via
R['inds'] = inds
R['sec_only'] = [type_sector.get(t, -1) if v == 4 else -1 for v, t in zip(via, R.map_type)]
print('OS works placed by', Counter(via))
rec = R.set_index('record_id')

W = gpd.read_file(f'{LDN}/london_industry_sites.geojson').to_crs(27700)
W['edition'] = W.edition.astype(str)
W['inds'] = [rec.inds.get(r, []) for r in W.record_id]
W['secs'] = [{sector_of[i] for i in ii} for ii in W.inds]

G = gpd.read_file(f'{ST}/streets_1890s_from_labels.geojson').set_crs(27700, allow_override=True)
line_of = {(r.src, r.street_key, r.area): r.geometry for r in G.itertuples()}
gtree = STRtree(G.geometry.values)
W['reachable'] = [len(gtree.query(g, predicate='dwithin', distance=40)) > 0 for g in W.geometry]

# ---- directory sites
S = pd.read_csv(f'{ST}/directory_industry_sites.tsv', sep='\t', keep_default_na=False, low_memory=False)
S['text'] = [norm_trade(t) + (' ' + norm_trade(e) if tier == 'works' else '')
             for t, e, tier in zip(S.trade, S.entry_text, S.tier)]
S['inds'] = S.text.map(match)
S['secs'] = [{sector_of[i] for i in ii} for ii in S.inds]

# ---- match directory sites to OS works by shared industry / sector
work_hits = defaultdict(list)   # record_id -> [(strict, site index, distance m)]
site_res = {}
for ed in ('1893', '1865'):
    E = W[W.edition == ed].reset_index(drop=True)
    wt = STRtree(E.geometry.values)
    for r in S.itertuples():
        if r.precision == 'street':
            geom, radius = line_of.get((r.src, r.street_key, r.area)), 40
            if geom is None:
                geom, radius = Point(r.x, r.y), 150
        else:
            geom, radius = Point(r.x, r.y), (150 if r.precision == 'at_junction' else 100)
        best = None
        for j in wt.query(geom, predicate='dwithin', distance=radius):
            if not set(r.inds) & set(E.inds[j]):
                continue   # near is not enough: the entry must make what the works makes
            strict = r.precision != 'street'
            d = geom.distance(E.geometry[j])
            key = (not strict, d)
            if best is None or key < best[0]:
                best = (key, j, strict, round(d))
        if best:
            _, j, strict, d = best
            rid = E.record_id[j]
            if ed == '1893':
                work_hits[rid].append((strict, r.Index, d))
            site_res.setdefault(r.Index, {})[ed] = (rid, E.map_name[j], d, strict)
        if ed == '1865' and best:
            work_hits[E.record_id[best[1]]].append((best[2], r.Index, best[3]))

# ---- streets, entries and tests (unchanged from the street map)
g = G.copy()
R2 = pd.read_csv(f'{ST}/street_matches.tsv', sep='\t', keep_default_na=False)
src_of = {(r.src, r.street_key, r.area): (r.source, r.osm_check, r.label_text) for r in R2.itertuples()}
g['geometry'] = g.geometry.simplify(2)
g = g.to_crs(4326)
streets = []
for row in g.itertuples():
    s, chk, lab = src_of.get((row.src, row.street_key, row.area), ('', '', ''))
    streets.append([row.street_key, row.area, row.src, s, chk, lab[:80],
                    [[r5(x), r5(y)] for x, y in row.geometry.coords]])

P = pd.read_csv(f'{ST}/entries_placed.tsv', sep='\t', keep_default_na=False)
P = P[P.trade != ''].reset_index(drop=True)
lon, lat = tr.transform(P.x.values, P.y.values)
PREC = {'house_number': 0, 'between_junctions': 1, 'at_junction': 2, 'street': 3}
entries = [[r5(a), r5(b), n, t, h, k, ar, PREC[p], 0 if s == 'po1895' else 1] for a, b, n, t, h, k, ar, p, s in
           zip(lon, lat, P.name, P.trade, P.house_no, P.street_key, P.area, P.precision, P.src)]

# ---- OS-first matches, checked by hand: the Silvertown pilot and firms' works lists
NAMED = {}
for f in ('silvertown_pilot.tsv', 'works_lists.tsv', 'named_other.tsv'):
    for r in pd.read_csv(f'{ST}/os_first/{f}', sep='\t', keep_default_na=False).itertuples():
        gg = graces_name(r.firm) if r.verdict in ('yes', 'probable') and ' or ' not in r.firm and ';' not in r.firm else ''
        NAMED[r.record_id] = [r.verdict, r.firm, r.rule, r.sources, r.note, gg]

# ---- works out
TYPES = sorted(set(W.map_type))
Wll = W.to_crs(4326)
GEO = pd.read_csv(f'{LDN}/curated_os_works_geometry.tsv',
                  sep='\t', keep_default_na=False, dtype=str)
DROP = dict(zip(GEO.record_id[GEO.action == 'drop'], GEO.keep_instead[GEO.action == 'drop']))
Wll = Wll.set_index('record_id', drop=False)
for r in GEO[GEO.action == 'add_part'].itertuples():     # a block the outline left out, taken from another shape
    Wll.at[r.record_id, 'geometry'] = Wll.at[r.record_id, 'geometry'].union(Wll.at[r.keep_instead, 'geometry'])
    print('OS outline', r.record_id, 'takes in', r.keep_instead)
Wll = Wll.reset_index(drop=True)
PARTNER = r"(?:,\s+[A-Z][A-Za-z'.-]+(?:\s+[A-Z][A-Za-z'.-]+)?)*(?:\s*&\s*(?:Co\.?|Sons?|Brothers|Bros\.?|[A-Z][A-Za-z'.-]+(?:\s+[A-Z][A-Za-z'.-]+)?))?(?:\s+(?:Ltd|Lim|Limited)\.?)?"


def full_firm(name, text):
    """The parser cuts a partnership at its first comma ('Peek' for 'Peek, Frean & Co.'): take the partners back."""
    if not name or ',' in name:
        return name
    m = re.match(r'\s*(?:\d[\dA-Za-z&, ]*?\s)?' + re.escape(name) + PARTNER, text or '')
    extra = m.group(0)[m.group(0).find(name) + len(name):] if m else ''
    return m.group(0).strip().lstrip('0123456789& ,') if extra.startswith(',') and '&' in extra else name


works = []
for r in Wll.itertuples():
    geom = r.geometry.simplify(0.000005)
    polys = [geom] if geom.geom_type == 'Polygon' else list(geom.geoms)
    hits = work_hits.get(r.record_id, [])
    if r.edition == '1893':
        st = 0 if any(h[0] for h in hits) else 1 if hits else 2 if r.reachable else 3
    else:
        st = 0 if any(h[0] for h in hits) else 1 if hits else 2 if r.reachable else 3
    # the firm: strict before loose, a works-tier entry (manufacturer) before others, then nearest
    first = min(hits, key=lambda h: (not h[0], S.tier[h[1]] != 'works', h[2]))[1] if hits else None
    firm = full_firm(S.name[first], S.entry_text[first]) if first is not None else ''
    trade = S.trade[first] if first is not None else ''
    works.append([r.edition, r.map_name, r.map_type, rec.products_field.get(r.record_id, ''),
                  [[[r5(x), r5(y)] for x, y in pl.exterior.coords] for pl in polys],
                  r.record_id, [iid[i] for i in r.inds], int(rec.via.get(r.record_id, 2)),
                  st, firm, trade, len(hits), NAMED.get(r.record_id) if r.edition == '1893' else None,
                  int(rec.sec_only.get(r.record_id, -1)), dir_ev.get(r.record_id), hand_ev.get(r.record_id)])

# ---- neighbours on the directory page: the entries before and after on the same street
DIR_FILES = {'po1895': f'{DIRS}/parsed/po_london_1895_street.tsv',
        'kelly1896': f'{DIRS}/parsed_kelly_draft/kellys_suburban_north_1896_p1.tsv'}
want = set(S.row_id)
neigh, heading, ocr_ref = {}, {}, {}
OCR_PIECES = []          # [volume_id, piece, first_pdf_page]: the ocr_1 file each entry was read from
for src, f in DIR_FILES.items():
    Dd = pd.read_csv(f, sep='\t', keep_default_na=False, low_memory=False,
                     usecols=lambda c: c in ('row_id', 'kind', 'street_key', 'entry_text', 'street_full', 'street', 'place', 'pdf_page', 'piece'))
    pos = {r: i for i, r in enumerate(Dd.row_id)}
    txt, key, kind = Dd.entry_text.values, Dd.street_key.values, Dd.kind.values
    head = (Dd.street_full if 'street_full' in Dd else Dd.street).values
    page = Dd.pdf_page.values
    piece = Dd.piece.values
    for rid in want & set(pos):
        i = pos[rid]
        out = []
        for j in range(max(0, i - 5), min(len(Dd), i + 6)):
            if key[j] != key[i] or kind[j] in ('street_heading', 'front_matter'):
                continue
            t = re.sub(r'\s+', ' ', str(txt[j]))[:80]
            out.append([1 if j == i else 0, t])
        neigh[rid] = out
        heading[rid] = f"{str(head[i])[:90]} (p. {page[i]})"
        m = re.fullmatch(r'(.+)_p(\d{5})', str(piece[i]))
        if m:
            ref = [m.group(1), str(piece[i]), int(m.group(2))]
            if ref not in OCR_PIECES:
                OCR_PIECES.append(ref)
            ocr_ref[rid] = [OCR_PIECES.index(ref), int(page[i])]
# ---- directory sites out
TIERS = ['works', 'process', 'workshop', 'light']
slon, slat = tr.transform(S.x.values, S.y.values)
sites = []
for a, b, r in zip(slon, slat, S.itertuples()):
    res = site_res.get(r.Index, {})
    if '1893' in res:
        rid, wn, d, strict = res['1893']; st = 0 if strict else 1
    elif '1865' in res:
        rid, wn, d, strict = res['1865']; st = 2
    else:
        rid, wn, d, st = '', '', '', 3
    sites.append([r5(a), r5(b), r.name, r.trade, TIERS.index(r.tier), [iid[i] for i in r.inds],
                  PREC[r.precision], 0 if r.src == 'po1895' else 1, st,
                  1 if r.area in ('E.C.', 'W.C.') else 0, r.street_key, r.area, r.house_no,
                  rid, wn, d, 1 if str(r.in_os_area) == 'True' else 0,
                  heading.get(r.row_id, ''), neigh.get(r.row_id, []), ocr_ref.get(r.row_id)])

# ---- test works
sample = {r['test_id']: r for r in csv.DictReader(open(f'{TEST}/sample50.tsv'), delimiter='\t')}
def norm(t):
    t = re.sub(r"\b(?:lim(?:ited)?|ltd|co|company|and|the|sons?)\b\.?", " ", t.lower())
    return re.sub(r"[^a-z]", "", t)
Pall = pd.read_csv(f'{ST}/entries_placed.tsv', sep='\t', keep_default_na=False)
Pall['n'] = Pall.name.map(norm)
tests = []
for v in csv.DictReader(open(f'{TEST}/verdicts50.tsv'), delimiter='\t'):
    s = sample[v['test_id']]
    lo, la = float(s['lon']), float(s['lat'])
    wx, wy = fwd.transform(lo, la)
    link = None
    if v['verdict'] in ('match', 'probable') and v['firm']:
        best = None
        for f in re.split(r';|\bor\b', v['firm']):
            nf = norm(re.split(r',\s+(?=[a-z(])|\s+\(', f.strip())[0])
            if len(nf) < 4:
                continue
            for r in Pall[Pall.n.str.startswith(nf[:12])].itertuples():
                d = math.hypot(r.x - wx, r.y - wy)
                if best is None or d < best[0]:
                    best = (d, r)
        if best:
            d, r = best
            plo, pla = tr.transform(r.x, r.y)
            link = [r5(plo), r5(pla), round(d), r.street_key, r.precision, r.name]
    tests.append([v['test_id'], r5(lo), r5(la), s['map_name'], v['verdict'], v['firm'], v['evidence'][:300], link])

# ---- firm links: hand-checked Wikidata/Grace's rows first, then a Grace's search on the firm
# named for the works (OS-first match, a directory entry naming it, or a strict directory match)
FL = pd.read_csv(f'{LDN}/curated_os_works_firms.tsv',
                 sep='\t', keep_default_na=False, dtype=str)
FLINK = {r.record_id: [r.firm, r.graces_name, r.graces_page, r.qid, r.qid_label, r.qid_is, r.check, r.note]
         for r in FL.itertuples()}
byid = {w[5]: w for w in works}
for gone, keep in DROP.items():
    g, k = byid.get(gone), byid.get(keep)
    if g and k and not k[9] and g[9]:
        k[9], k[10], k[11] = g[9], g[10], g[11]
        k[8] = min(k[8], g[8])
works = [w for w in works if w[5] not in DROP]
print('OS outlines dropped by the curated geometry table:', sorted(DROP))
MT = pd.read_csv(f'{ST}/os_first/maptext_firms.tsv', sep='\t', keep_default_na=False, dtype=str)
MTL = {r.record_id: [r.firm, r.graces_name, '', '', '', '', r.check,
                     f'Named on the OS sheet ({r.map_text}) and in the directory ({r.src}, {r.dist_m} m): {r.trade[:90]}']
       for r in MT.itertuples()}
WQ = pd.read_csv(f'{LDN}/curated_os_works_wikidata.tsv',
                 sep='\t', keep_default_na=False, dtype=str)
WQL = {r.record_id: [r.works_qids, r.works_label, r.check, r.note] for r in WQ.itertuples()}
NB = pd.read_csv(f'{ST}/os_first/neighbour_matches.tsv', sep='\t', keep_default_na=False, dtype=str)
RULE = {'numbered_neighbours': 'placed between its numbered neighbours on the directory page',
        'sole_on_street': 'the only firm of this industry the directory lists on the street, and the only such works the OS draws along it',
        'trade_word': "its trade word matches this works' label, and no other firm's on the street does"}
NBL = {}
for r in NB[NB.rule != 'street_group'].itertuples():
    NBL.setdefault(r.record_id, [r.firm, graces_name(r.firm), '', '', '', '', r.check,
                                 f'{r.street} ({r.dist_m} m): {RULE[r.rule]}. Directory: {r.trade[:80]}'])
NBG = {r.record_id: [r.street, r.evidence] for r in NB[NB.rule == 'street_group'].itertuples()}
# histories from British History Online (VCH Essex 6, Old and New London): matched rows, cited by chapter
import csv as _csv
BHO = {}
for r in _csv.DictReader(open(f'{ST}/os_first/bho_matches.tsv'), delimiter='\t'):
    BHO.setdefault(r['record_id'], []).append([r['source'], r['chapter_title'], r['chapter_url'], r['para'], r['printed_page'],
        r['firm'], r['works_name'], r['activity'], r['year_text'], r['event'], r['quote'], r['check'], r['how']])
# every tier's own firm for each works, before the priority order picks one (for measure_tiers.py)
TIERS = []
for w in works:
    rid = w[5]
    if rid in MTL: TIERS.append((rid, w[0], 'map text', MTL[rid][0]))
    if w[12] and w[12][1]: TIERS.append((rid, w[0], 'named', w[12][1]))
    if w[14] and w[14][0]: TIERS.append((rid, w[0], 'directory names it', w[14][0]))
    if w[8] == 0 and w[9]: TIERS.append((rid, w[0], 'strict match', w[9]))
    if rid in NBL: TIERS.append((rid, w[0], 'directory neighbours', NBL[rid][0]))
    if w[8] == 1 and w[9]: TIERS.append((rid, w[0], 'loose match', w[9]))
pd.DataFrame(TIERS, columns=['record_id', 'edition', 'tier', 'firm']).to_csv(
    f'{ST}/os_first/tier_candidates.tsv', sep='\t', index=False)
nlink = Counter()
for w in works:
    rid = w[5]
    if rid in FLINK:
        w.append(FLINK[rid]); nlink['curated'] += 1
    elif rid in MTL:
        w.append(MTL[rid]); nlink['map text'] += 1
    elif w[12] and w[12][5]:
        w.append([w[12][1], w[12][5], '', '', '', '', 'search', '']); nlink['named'] += 1
    elif w[14] and w[14][5]:
        w.append([w[14][0], w[14][5], '', '', '', '', 'search', '']); nlink['directory names it'] += 1
    elif w[8] == 0 and w[9]:
        w.append([w[9], graces_name(w[9]), '', '', '', '', 'search', '']); nlink['strict match'] += 1
    elif rid in NBL:
        w.append(NBL[rid]); nlink['directory neighbours'] += 1
    elif w[8] == 1 and w[9]:
        w.append([w[9], graces_name(w[9]), '', '', '', '', 'loose', '']); nlink['loose match'] += 1
    else:
        w.append(None)
    w.append(WQL.get(rid))
    w.append(NBG.get(rid) if (not w[16] or w[16][6] == 'loose') else None)
    w.append(BHO.get(rid))
print('firm links', nlink, 'of', len(works), '; works with a Wikidata building/site', sum(1 for w in works if w[17]))

# ---- City and W.C. offices linked to the works of the same firm (office_works.py)
offices = []
OWF = f'{ST}/os_first/office_works_links.tsv'
if os.path.exists(OWF):
    OW = pd.read_csv(OWF, sep='\t', dtype=str, keep_default_na=False)
    kof = {w[5]: k for k, w in enumerate(works)}
    for orow, g in OW.groupby('office_row_id', sort=False):
        r0 = g.iloc[0]
        olon, olat = tr.transform(float(r0.office_x), float(r0.office_y))
        ws = [[kof[r.record_id], r.basis, r.firm_row_id] for r in g.drop_duplicates('record_id').itertuples()
              if r.record_id in kof]
        if ws:
            offices.append([r5(olon), r5(olat), r0.office_name, r0.office_trade, r0.office_address, ws])
print('City/W.C. offices linked to works', len(offices), '; links', sum(len(o[5]) for o in offices))

data = dict(sectors=sectors, inds=inds_out, works=works, sites=sites, streets=streets,
            entries=entries, tests=tests, offices=offices,
            ocr=dict(repo='https://github.com/jburnford/ocr_1', commit=OCR1_COMMIT, pieces=OCR_PIECES))
out = f'{ST}/map/map_data.json'
os.makedirs(f'{ST}/map', exist_ok=True)
json.dump(data, open(out, 'w'), separators=(',', ':'), ensure_ascii=False)
print({k: len(v) for k, v in data.items()}, os.path.getsize(out) // 1024, 'KB')
w93 = [w for w in works if w[0] == '1893']
print('OS 1893 status', Counter(w[8] for w in w93), 'via', Counter(w[7] for w in w93))
fs = [s for s in sites if s[4] <= 1 and s[16]]
print('directory factory sites in OS area', len(fs), 'status', Counter(s[8] for s in fs))

# ---- page: the template with the data inlined (python3 export_industry_map.py [vNN] [--web])
args = [a for a in sys.argv[1:] if not a.startswith('--')]
ver = args[0] if args else 'latest'
def page_for(d):
    return open(HERE / 'industry_template.html').read().replace(
        '__DATA__', json.dumps(d, separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/'), 1)
html = f'{ST}/map/london_industry_1890s_map_{ver}.html'
open(html, 'w').write(page_for(data))
print('wrote', html, os.path.getsize(html) // 1024, 'KB')
if '--web' in sys.argv:
    # the public copy at jimclifford.ca/spark-drive-archive/london_industry/: the Victoria County
    # History is in copyright, so its histories keep the citation and link but not the quotation
    for w in data['works']:
        for b in (w[19] or []):
            if b[0].startswith('vch'):
                b[10] = ''
    web = HERE.parents[1] / 'docs' / 'london_industry' / 'index.html'
    web.parent.mkdir(parents=True, exist_ok=True)
    web.write_text(page_for(data))
    print('wrote', web, web.stat().st_size // 1024, 'KB')
