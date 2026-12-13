"""Give OS works whose label names no product an industry from the directories.

For each OS works the draft list can't place from its label, look for directory entries, in any section,
that name it, and keep those located within NEAR_M of the works:
  premises - the label's works/mills name ('Grove Works', 'Crayford Mills') is in the entry
  firm     - the label's firm name ('Howard & Sons', 'Eltringham') is the entry's firm
  on_site  - (fallback) a placed directory factory sits within 30 m of the works shape
An entry's location: its placed street position (street sections), else its address located on the 1890s
street layer (see works_lists.locate). The industry is the draft list's reading of the entry's trade.
Output: os_first/unplaced_resolved.tsv (one line per works: chosen industry and the evidence).
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import re, sys
from collections import Counter
import pandas as pd
from shapely.geometry import Point
from works_lists import locate, to_bng, PLACES  # noqa: E402
from test_draft_industry_list import matcher  # noqa: E402
from compare_directory_industry import norm_trade  # noqa: E402
import geopandas as gpd  # noqa: E402
from os_label_text import os_text  # noqa: E402

NEAR_M = 700
match = matcher(pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False))


W = gpd.read_file(f'{LDN}/london_industry_sites.geojson').to_crs(27700)
W['edition'] = W.edition.astype(str)
W['inds'] = [match(os_text(n, p)) for n, p in zip(W.map_name, W.products.fillna(''))]
T = pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False)
SECTOR = dict(zip(T.industry_id, T.sector))
# the coder's type -> sector, where at least 60% of that type's label-placed works fall in one sector
type_sector = {}
for t, g in W[W.inds.map(len) > 0].groupby('map_type'):
    c = Counter(SECTOR[i[0]] for i in g.inds)
    sec, n = c.most_common(1)[0]
    if n >= 0.6 * len(g):
        type_sector[t] = sec
U = W[W.inds.map(len) == 0].copy()
print('works with no industry from the label:', len(U), U.edition.value_counts().to_dict())

GEN = set('''works work mills mill manufactory factory factories yard company co ltd limited and sons son the of for
steam wharf depot depôt warehouse stores premises patent new old great little'''.split())


def keys(label):
    """Distinctive name words: 'Eltringham Works' -> ['eltringham']; 'Howard & Sons' -> ['howard']."""
    t = re.sub(r'\(.*?\)', '', label.lower().replace("'s", '').replace('`s', ''))
    return [w for w in re.findall(r'[a-z]+', t) if w not in GEN and len(w) > 2 and not match(f'{w} works')
            and w not in STOP and w not in PLACES]


STOP = set('''iron cloth leather oil steam road railway station car tyre noiseless dock dockyard yard house laundry
carpet beating stone tank cistern hardware mathematical instrument sports plastic decoration screw stopper deep
stamping enamelling commercial castle line mould marble power storage electric japanning cleaning mast block'''.split())


# directory text, all sections
frames = []
for f, src in [('parsed/po_london_1895_street.tsv', 'po_street'), ('parsed/po_london_1895_commercial.tsv', 'po_comm'),
               ('parsed/po_london_1895_trades.tsv', 'po_trades'),
               ('parsed_kelly_draft/kellys_suburban_north_1896_p1.tsv', 'kelly_p1'),
               ('parsed_kelly_draft/kellys_suburban_north_1896_p2.tsv', 'kelly_p2'),
               ('parsed_kelly_draft/kellys_essex_1894.tsv', 'essex')]:
    d = pd.read_csv(f'{DIRS}/{f}', sep='\t', keep_default_na=False, dtype=str, low_memory=False)
    cols = [c for c in ('row_id', 'entry_text', 'name', 'trade', 'address', 'district', 'street', 'detail') if c in d]
    d = d[cols].copy(); d['src'] = src
    frames.append(d)
D = pd.concat(frames, ignore_index=True).fillna('')
D['low'] = D.entry_text.str.lower().str.replace(r"'s\b|s'", 's', regex=True)
P = pd.read_csv(f'{ST}/entries_placed.tsv', sep='\t', keep_default_na=False, low_memory=False, usecols=['row_id', 'x', 'y'])
placed = {r: (x, y) for r, x, y in zip(P.row_id, P.x, P.y)}
F = pd.read_csv(f'{ST}/directory_industry_sites.tsv', sep='\t', keep_default_na=False, dtype=str)
F['x'] = F.x.astype(float); F['y'] = F.y.astype(float)


def where(row):
    if row.row_id in placed:
        x, y = placed[row.row_id]
        return [Point(x, y)], 'placed'
    addr = row.address or row.detail or ''
    if not addr:
        m = re.search(r',\s*((?:\d[\d&, ]*\s)?[A-Z][^,;]*(?:st|street|rd|road|la|lane|pl|place|wharf|works)\b[^;]*)', row.entry_text)
        addr = m.group(1) if m else ''
    for part in re.split(r';|\s&\s(?=\d)', addr):
        g, how = locate(part)
        if g and not how.startswith('os label'):   # an OS label would find the works itself
            return g, how
    return None, 'not located'


def main():
    out = []
    for w in U.itertuples():
        ks = keys(w.map_name)
        hits = []
        if ks:
            pat = r'\b' + r's?\W+'.join(ks[:3]) + r's?\b'
            prem = re.search(r'\b(works|mills?|manufactory|factory|wharf)\b', w.map_name, re.I)
            fam = {'works': r'(works|wks)', 'mill': r'mills?', 'mills': r'mills?', 'manufactory': r'(manufactory|factory|works)',
                   'factory': r'(factory|manufactory|works)', 'wharf': r'wharf'}.get(prem.group(1).lower()) if prem else None
            cand = D[D.low.str.contains(pat, regex=True)]
            if prem:     # a works name: the entry must give it with its premises word ('Grove works')
                cand = cand[cand.low.str.contains(pat + r'\W+' + fam, regex=True)]
            else:        # a firm name: the entry must start with it ('Howards & Sons, manufacturing chemists')
                cand = cand[cand.low.str.match(r'\W*(?:\d[\d&, ]*\s)?' + pat)]
            for c in cand.itertuples():
                how = 'premises' if prem else 'firm'
                g, loc = where(c)
                if not g:
                    continue
                d = min(gg.distance(w.geometry) for gg in g)
                if d <= (NEAR_M if how == 'firm' else 450):
                    trade = c.trade or c.entry_text
                    hits.append(dict(how=how, d=round(d), loc=loc, src=c.src, row=c.row_id,
                                     firm=(c.name or c.entry_text.split(',')[0])[:60], trade=trade[:160],
                                     inds=match(norm_trade(trade.lower()))))
        sec = type_sector.get(w.map_type)
        for h in hits:     # a trade that contradicts the coder's sector is not this works
            if sec:
                h['inds'] = [i for i in h['inds'] if SECTOR[i] == sec]
        votes = Counter(i for h in hits for i in set(h['inds']))
        best = votes.most_common(1)[0] if votes else None
        ev = [h for h in hits if best and best[0] in h['inds']]
        order = {'premises': 0, 'firm': 1, 'on_site': 2}
        ev.sort(key=lambda h: (order[h['how']], h['d']))
        top = ev[0] if ev else None
        out.append(dict(record_id=w.record_id, edition=w.edition, os_label=w.map_name, coder_type=w.map_type,
                        coder_sector=sec or '',
                        industry=best[0] if best else '', votes=best[1] if best else 0,
                        other=';'.join(f'{i}:{n}' for i, n in votes.most_common()[1:3]),
                        how=top['how'] if top else '', firm=top['firm'] if top else '', trade=top['trade'] if top else '',
                        dist_m=top['d'] if top else '', src=','.join(sorted({h['src'] for h in ev})),
                        rows=';'.join(h['row'] for h in ev[:4]), n_hits=len(hits)))
    O = pd.DataFrame(out)
    O.to_csv(f'{ST}/os_first/unplaced_resolved.tsv', sep='\t', index=False)
    r = O[O.industry != '']
    print('resolved', len(r), 'of', len(O), r.how.value_counts().to_dict())
    print('type -> sector', type_sector)
    for x in O.itertuples():
        if x.industry: print(f'{x.edition} {x.os_label[:42]:42} {x.coder_type[:12]:12} -> {x.industry[6:]:22} {x.how:8} {str(x.dist_m):>4} | {x.firm[:30]} | {x.trade[:50]}')


if __name__ == '__main__':
    main()
