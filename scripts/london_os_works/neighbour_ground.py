"""Use a directory entry's neighbours on the page to ground OS works.

Two rules, both on the PO 1895 street section (page order = order along the street):
  numbered_neighbours - an unnumbered factory entry ('placed mid-street') sits between numbered entries on the same
      street and side; place it between them, then look for an OS works of the same industry within NEAR_M.
  street pairing - per street and industry, the directory factory firms vs the OS works drawn along that street
      (within ALONG_M of the street line): one firm and one works pair ('sole_on_street'); otherwise a firm whose
      trade word matches one works' label word pairs ('trade_word'); the rest are a 'street_group' (listed, not paired).
Output: os_first/neighbour_matches.tsv
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import re, sys
from collections import defaultdict
import pandas as pd
import geopandas as gpd
from shapely.geometry import Point
from test_draft_industry_list import matcher  # noqa: E402
from compare_directory_industry import norm_trade  # noqa: E402
from os_label_text import os_text  # noqa: E402

NEAR_M, ALONG_M, WINDOW = 40, 40, 6
match = matcher(pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False))

W = gpd.read_file(f'{LDN}/london_industry_sites.geojson').to_crs(27700)
W = W[W.edition.astype(str) == '1893'].copy()
W['inds'] = [match(os_text(n, p)) for n, p in zip(W.map_name, W.products.fillna(''))]
W = W[W.inds.map(len) > 0]
S = pd.read_csv(f'{ST}/directory_industry_sites.tsv', sep='\t', keep_default_na=False, low_memory=False)
S = S[S.src == 'po1895'].copy()
S['inds'] = [match(norm_trade(t.lower())) for t in S.trade]
S = S[S.inds.map(len) > 0]
Pl = pd.read_csv(f'{ST}/entries_placed.tsv', sep='\t', keep_default_na=False, low_memory=False)
placed = {r: (x, y, p) for r, x, y, p in zip(Pl.row_id, Pl.x, Pl.y, Pl.precision)}
St = pd.read_csv(f'{DIRS}/parsed/po_london_1895_street.tsv', sep='\t', dtype=str,
                 keep_default_na=False, low_memory=False, usecols=['row_id', 'street_key', 'side', 'house_no', 'entry_text'])
pos = {r: i for i, r in enumerate(St.row_id)}
STREETS = gpd.read_file(f'{ST}/streets_1890s_from_labels.geojson')
STREETS = STREETS[STREETS.src == 'po1895'].dissolve('street_key')


def stem(w):
    return re.sub(r'(ers?|ery|eries|ing|s)$', '', w)


def words(t):
    return {stem(w) for w in re.findall(r'[a-z]{4,}', t.lower())} - {'work', 'manufactor', 'factor', 'mill', 'compan', 'limit'}


rows = []
# rule 1: unnumbered entries placed between numbered neighbours
for s in S[S.precision == 'street'].itertuples():
    i = pos.get(s.row_id)
    if i is None:
        continue
    key, side = St.street_key.iat[i], St.side.iat[i]
    nb = []
    for step in (-1, 1):
        for j in range(i + step, i + step * (WINDOW + 1), step):
            if not 0 <= j < len(St) or St.street_key.iat[j] != key:
                break
            p = placed.get(St.row_id.iat[j])
            if St.side.iat[j] == side and p and p[2] == 'house_number':
                nb.append((p[0], p[1], St.entry_text.iat[j][:40]))
                break
    if len(nb) < 2:
        continue
    pt = Point((nb[0][0] + nb[1][0]) / 2, (nb[0][1] + nb[1][1]) / 2)
    if Point(nb[0][:2]).distance(Point(nb[1][:2])) > 250:     # neighbours too far apart to pin it
        continue
    c = W[(W.distance(pt) <= NEAR_M) & W.inds.map(lambda x: bool(set(x) & set(s.inds)))]
    if len(c) == 1:
        w = c.iloc[0]
        rows.append(dict(record_id=w.record_id, os_label=w.map_name, firm=s.name, trade=s.trade, industry=s.inds[0],
                         rule='numbered_neighbours', check='yes', dist_m=round(w.geometry.distance(pt)),
                         street=key, evidence=f'between "{nb[0][2]}" and "{nb[1][2]}"', row_id=s.row_id))

# rule 2: pair firms and works along the same street
for key, g in S.groupby('street_key'):
    if key not in STREETS.index:
        continue
    line = STREETS.loc[key, 'geometry']
    along = W[W.distance(line) <= ALONG_M]
    if along.empty:
        continue
    by_ind = defaultdict(lambda: ([], []))
    for s in g.itertuples():
        for i in set(s.inds):
            by_ind[i][0].append(s)
    for w in along.itertuples():
        for i in set(w.inds):
            by_ind[i][1].append(w)
    for ind, (fs, ws) in by_ind.items():
        fs = list({f.row_id: f for f in fs}.values())
        if not fs or not ws:
            continue
        group = '; '.join(f'{f.name}, {f.trade}' for f in fs)[:300]
        if len(fs) == 1 and len(ws) == 1:
            pairs = [(fs[0], ws[0], 'sole_on_street', 'yes')]
        else:
            pairs = []
            for f in fs:
                hit = [w for w in ws if words(f.trade) & words(w.map_name)]
                if len(hit) == 1 and sum(1 for f2 in fs if words(f2.trade) & words(hit[0].map_name)) == 1:
                    pairs.append((f, hit[0], 'trade_word', 'probable'))
            paired = {p[1].record_id for p in pairs}
            for w in ws:
                if w.record_id not in paired:
                    rows.append(dict(record_id=w.record_id, os_label=w.map_name, firm='', trade='', industry=ind,
                                     rule='street_group', check='', dist_m='', street=key, evidence=group, row_id=''))
        for f, w, rule, chk in pairs:
            d = w.geometry.distance(Point(f.x, f.y))
            if not (d <= 150 or (f.precision == 'street' and line.length <= 400)):
                rows.append(dict(record_id=w.record_id, os_label=w.map_name, firm='', trade='', industry=ind,
                                 rule='street_group', check='', dist_m='', street=key, evidence=group, row_id=''))
                continue
            rows.append(dict(record_id=w.record_id, os_label=w.map_name, firm=f.name, trade=f.trade, industry=ind,
                             rule=rule, check=chk, dist_m=round(w.geometry.distance(Point(f.x, f.y))), street=key,
                             evidence=group, row_id=f.row_id))
O = pd.DataFrame(rows)
order = {'numbered_neighbours': 0, 'sole_on_street': 1, 'trade_word': 2, 'street_group': 3}
O['o'] = O.rule.map(order)
O = O.sort_values(['record_id', 'o']).drop_duplicates(['record_id', 'firm', 'rule']).drop(columns='o')
O.to_csv(f'{ST}/os_first/neighbour_matches.tsv', sep='\t', index=False)
print(O.rule.value_counts().to_dict(), 'works', O.record_id.nunique())
paired = O[O.rule != 'street_group']
print('works paired with a firm', paired.record_id.nunique())
