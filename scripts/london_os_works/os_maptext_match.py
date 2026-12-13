"""Ground OS works to directory firms through the names written on the OS sheet.

For each 1890s OS works, take the map text inside or within BUF_M of its shape (EPFL text layer, internal) plus
its own label, and pull out premises names: 'Southampton Wharf', 'Stratford Works', 'Belmont Works'.
A directory entry (any section) that gives the same name with its premises word ('Southampton wharf') and is
located within NEAR_M of the works is a hit. The firm whose trade fits the works' industry (or sector) is the
works' firm; other firms at the same premises are listed as occupants.
Output: os_first/maptext_matches.tsv (one line per works and firm).
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import re, sys
from collections import defaultdict
import pandas as pd
import geopandas as gpd
import resolve_unplaced as RU   # noqa: E402  (reuses its directory frame, locator and matcher)

ST = RU.ST
BUF_M, NEAR_M = 25, 450
PREM = r'(wharf|works|mills?|yard|dock|brewery|distillery|foundry|refinery|granary|factory|manufactory|tannery|pottery)'
FAM = {'mill': 'mills?', 'mills': 'mills?', 'works': 'works', 'factory': '(factory|manufactory|works)',
       'manufactory': '(factory|manufactory|works)'}
BAD = set('''chy crane cranes offices urinal site of the and saw soap candle oil iron engine carriage timber coal
lime chemical color colour paint varnish glass lead copper brass gas water steam new old great little upper lower
north south east west back front white red black dry wet graving private public'''.split())


def names(text):
    """'(Oil Works) Manhattan Wharf' -> [('manhattan', 'wharf')]; keeps one or two name words before the premises word."""
    t = re.sub(r"[`’]", "'", text.lower()).replace("'s ", 's ').replace("s' ", 's ')
    out = []
    for m in re.finditer(r"([a-z][a-z.']+(?: [a-z][a-z.']+)?) " + PREM + r'\b', t):
        ws = [w.strip(".'") for w in m.group(1).split()]
        ws = [w for w in ws if w not in BAD and len(w) > 2 and not RU.match(f'{w} works')]
        if ws and ws[-1] not in RU.GEN:
            out.append((' '.join(ws[-2:]) if len(ws) > 1 else ws[-1], m.group(2)))
    return out


# premises phrases in the directories, indexed once
D = RU.D
idx = defaultdict(set)
for i, low in enumerate(D.low):
    for m in re.finditer(r"([a-z][a-z.']+) " + PREM + r'\b', low):
        idx[(m.group(1).strip(".'"), re.sub('s$', '', m.group(2)) if m.group(2) == 'mills' else m.group(2))].add(i)
print('premises phrases indexed', len(idx))

L = pd.read_parquet(f'{ST}/label_groups.parquet')
L = L[L.types.map(lambda t: not set(t) & {'street', 'road', 'lane', 'mews', 'terrace', 'gardens', 'grove', 'square', 'court', 'place'})]
G = gpd.GeoDataFrame(L, geometry=gpd.points_from_xy(L.x, L.y), crs=27700)
W = RU.W[RU.W.edition == '1893'].copy()
SEC = RU.SECTOR
rows = []
for w in W.itertuples():
    near = G.iloc[list(G.sindex.query(w.geometry.buffer(BUF_M), predicate='intersects'))]
    inside = set(near[near.within(w.geometry)].text)
    texts = [w.map_name] + sorted(set(near.text))
    cands = {}
    for t in texts:
        where_t = 'label' if t == w.map_name else 'inside' if t in inside else 'edge'
        for nm, prem in names(t):
            if (nm, prem) not in cands or where_t == 'label':
                cands[(nm, prem)] = (t, where_t)
    wind = set(w.inds); wsec = {SEC[i] for i in w.inds} or ({RU.type_sector[w.map_type]} if w.map_type in RU.type_sector else set())
    for (nm, prem), (src_text, where_t) in cands.items():
        last = nm.split()[-1]
        p1 = 'mill' if prem in ('mill', 'mills') else prem
        hit_rows = idx.get((last, p1), set())
        if prem in ('works', 'factory', 'manufactory'):
            for alt in ('works', 'factory', 'manufactory'):
                hit_rows = hit_rows | idx.get((last, alt), set())
        if len(nm.split()) > 1:    # two-word names: the first word must be in the entry too
            hit_rows = {i for i in hit_rows if re.search(r'\b' + re.escape(nm.split()[0]) + r'\b', D.low.iat[i])}
        for i in hit_rows:
            c = D.iloc[i]
            g, loc = RU.where(c)
            if not g:
                continue
            d = min(gg.distance(w.geometry) for gg in g)
            if d > NEAR_M:
                continue
            trade = c.trade or c.entry_text
            ti = RU.match(RU.norm_trade(trade.lower()))
            fit = 'industry' if set(ti) & wind else 'sector' if {SEC[i] for i in ti} & wsec else 'other' if ti else 'no trade'
            rows.append(dict(record_id=w.record_id, os_label=w.map_name, map_text=src_text, text_at=where_t, premises=f'{nm} {prem}',
                             firm=(c['name'] or c.entry_text.split(',')[0])[:80], trade=trade[:160], fit=fit,
                             dist_m=round(d), loc=loc, src=c.src, row_id=c.row_id))
O = pd.DataFrame(rows).drop_duplicates(['record_id', 'firm', 'premises'])
O.to_csv(f'{ST}/os_first/maptext_matches.tsv', sep='\t', index=False)
print('hits', len(O), 'works with a hit', O.record_id.nunique(), 'of', len(W))
print(O.groupby('record_id').fit.agg(lambda s: 'industry' if 'industry' in set(s) else 'sector' if 'sector' in set(s) else 'other').value_counts())
