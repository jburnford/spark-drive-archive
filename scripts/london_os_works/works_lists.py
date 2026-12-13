"""Firms with several works: read the 'works:' list in a directory entry and match each address to an OS works.

Each address is located on the 1890s street layer (street key) or at an OSM place node; the nearest
1893 OS works of the same draft industry within MAX_M is taken.
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import json, re, sys
import pandas as pd
from pyproj import Transformer
from shapely.geometry import shape, Point
from parse_po_directory_street import street_key  # noqa: E402
from test_draft_industry_list import matcher  # noqa: E402

MAX_M = 800
to_bng = Transformer.from_crs(4326, 27700, always_xy=True)
match = matcher(pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False))

G = json.load(open(f'{ST}/streets_1890s_from_labels.geojson'))
STREETS = {}
for f in G['features']:
    STREETS.setdefault(f['properties']['street_key'], []).append((f['properties']['area'], shape(f['geometry'])))
PL = pd.read_parquet(f'{ST}/osm_places.parquet')
PLACES = {}
for n, x, y in zip(PL.name, PL.x, PL.y):   # of same-named nodes keep the one nearest central London
    p = Point(x, y)
    if n.lower() not in PLACES or p.distance(Point(530000, 180500)) < PLACES[n.lower()].distance(Point(530000, 180500)):
        PLACES[n.lower()] = p
LAB = pd.read_parquet(f'{ST}/label_groups.parquet', columns=['c', 'x', 'y'])
LABELS = {}
for c, x, y in zip(LAB.c, LAB.x, LAB.y):
    LABELS.setdefault(c, []).append(Point(x, y))

R = pd.read_csv(f'{LDN}/london_industry_records.tsv', sep='\t', keep_default_na=False, dtype=str)
R = R[R.edition == '1893'].copy()
R['inds'] = [set(match(f'{n} {p}'.lower())) or set(match(t.lower())) for n, p, t in zip(R.map_name, R.products_field, R.map_type)]
R['pt'] = [Point(*to_bng.transform(float(lo), float(la))) for lo, la in zip(R.lon, R.lat)]

DISTRICT = re.compile(r'\b(?:[NSEW]{1,2}|[NSEW] ?C)\s*$')


def locate(addr):
    """Return (geometries, how) for an address like 'St. Leonard st. Bromley E' or 'Haggerston NE'."""
    m = re.search(r'\b([NSEW]{1,2}|[NSEW] ?C)\s*$', addr.strip(' .'))
    dist = '.'.join(m.group(1).replace(' ', '')) + '.' if m else None   # 'NE' -> 'N.E.'
    a = DISTRICT.sub('', re.sub(r'^\d[\d\w ,&]*?\s(?=[A-Z])', '', addr.strip(' .'))).strip(' ,.')
    a = re.sub(r'\bSt\.\s', 'Saint ', a)
    parts = [p.strip() for p in re.split(r',|\.\s(?=[A-Z])', a) if p.strip()]
    first = parts[0] if parts else ''
    k = street_key(first)
    if k in STREETS:
        g = [geo for ar, geo in STREETS[k] if dist is None or ar == dist or dist in ar]
        if g:
            return g, f'street:{k} {dist or ""}'.strip()
    for p in parts[1:]:
        k2 = street_key(p)
        g = [geo for ar, geo in STREETS.get(k2, []) if dist is None or ar == dist or dist in ar]
        if g:
            return g, f'street:{k2} {dist or ""}'.strip()
    for p in parts:
        c = re.sub(r'[^A-Z]', '', p.upper().replace('SAINT', 'ST'))
        c2 = re.sub(r'[^A-Z]', '', street_key(p).upper().replace('SAINT', 'ST'))
        for cc in (c, c2, c2.replace('STREET', 'SSTREET')):
            if cc in LABELS and len(cc) > 6:
                return LABELS[cc], f'os label:{cc} ({len(LABELS[cc])})'
    for p in parts:
        if p.lower() in PLACES:
            return [PLACES[p.lower()]], f'place:{p.lower()}'
    return None, 'not found' + (f' (street {k} not in {dist})' if k in STREETS else '')


def works_clauses(text):
    m = re.search(r'\bworks?\s*[:,]\s*(.*)', text, re.I)
    if not m:
        return []
    body = re.sub(r'\s*[—-]\s*T [AN]\b.*', '', m.group(1))
    out = []
    for c in re.split(r';|\s&\s(?=\d|[A-Z])', body):
        c = c.strip(' .')
        if c:
            out.append(c)
    return out


def match_works(text, inds):
    rows = []
    cand = R[R.inds.apply(lambda s: bool(s & inds))]
    for addr in works_clauses(text):
        geoms, how = locate(addr)
        if not geoms:
            rows.append(dict(address=addr, located=how))
            continue
        d = cand.pt.apply(lambda p: min(g.distance(p) for g in geoms))
        lim = MAX_M if how.startswith(('street', 'os label')) else 1500
        if len(d) and d.min() <= lim:
            r = cand.loc[d.idxmin()]
            rows.append(dict(address=addr, located=how, record_id=r.record_id, os_label=r.map_name,
                             dist_m=round(d.min())))
        else:
            rows.append(dict(address=addr, located=how, nearest_m=round(d.min()) if len(d) else None))
    return rows


if __name__ == '__main__':
    text = ' '.join(sys.argv[2:])
    for r in match_works(text, set(match(sys.argv[1].lower()))):
        print(r)
