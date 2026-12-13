"""One firm table from the 1895 Post Office London Directory's commercial and trades sections,
matched to the 1893 OS works by works address.

The street section lists a firm where it has a door, often a City office. The commercial and
trades sections also print where it makes things: 'works, Grove crescent road, Stratford E',
'Atlas works, Hackney wick E', 'Ranelagh works, 122 King's road, Chelsea'. This script reads
those clauses, places each on the 1890s street layer, and looks for the OS works there.

For each entry:
  firm      the printed name, with partners the parser cut at the first comma put back
  headings  the trades-section headings the firm is listed under (joined by name and street)
  clauses   each address: premises name ('Atlas works'), role ('works', 'office', 'wharf'),
            house number and street
A clause is placed at its house number when the street section places that number, else on the
street line, else at an OS label or an OSM place of that name (works_lists.locate).

A clause matches an OS works when either
  premises  its premises name's distinctive words are in the OS label, within 1,000 m; or
  industry  the firm's trade or headings share a draft industry with the works, and the works is
            within 100 m of the house-number point or 40 m of the street line.
'both' is premises and industry together. A works can draw several firms: the table keeps all,
ranked, and counts rivals of the same rank.

Writes os_first/po_firm_clauses.tsv (every placed production clause) and
os_first/po_firm_matches.tsv (one line per OS works and firm).
"""
from paths import HERE, LDN, ST, DIRS  # noqa: F401
import re
import sys
from collections import defaultdict

import geopandas as gpd
import pandas as pd
from shapely import STRtree
from shapely.geometry import Point

from compare_directory_industry import norm_trade
from firm_names import full_firm
from parse_po_directory_street import street_key
from test_draft_industry_list import matcher
from wd_keys import key
import works_lists as WL

match = matcher(pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False))
PREMISES = (r"works|wks|mills?|wharf|whf|wf|brewery|distillery|foundry|factory|manufactory|tannery|"
            r"refinery|yard|dock|saw ?mills|chemical works|soap works|ironworks|iron works")
PREM_RE = re.compile(r"((?:(?:[A-Z][\w'’.-]*|of|&)\s+){1,5}?)(" + PREMISES + r")\b\.?", re.I)
ROLE_RE = re.compile(r"^\s*(?:&\s*)?(?:also\s+(?:at\s+)?)?(offices?|city office|works?|wks|factory|factories|manufactory|mills?|"
                     r"wharf|wharves|brewery|distillery|foundry|tannery|refinery|yard|depot|warehouses?|stores?|"
                     r"show ?rooms?|branch(?:es)?|stables|counting house|chief office|head office|registered office|"
                     r"[a-z ]{0,30}?(?:works|factory|mills?))\b[\s,:]*", re.I)
PRODUCTION = re.compile(r"works|wks|factory|manufactory|mills?|brewery|distillery|foundry|tannery|refinery|yard|dock", re.I)
GENERIC = set(('works wks mills mill wharf whf wf brewery distillery foundry factory manufactory tannery refinery yard dock '
               'saw chemical soap iron of the & and new old london steam patent east west north south general').split())
DISTRICT_M = 1500
TA = re.compile(r'\s*[—-]?\s*\(?\s*T\s*[AN]\b.*$|\s*See advertisement.*$', re.I)


def clauses(text, name):
    """Split an entry into address clauses after the name and trade."""
    body = TA.sub('', text)
    if body.startswith(name):
        body = body[len(name):]
    parts = re.split(r';|\s&\s(?=\d|[A-Z][a-z]+\s(?:works|wharf|mills?|st|street|road|rd)\b)|,\s+also\s+(?:at\s+)?', body)
    return [p.strip(' ,.') for p in parts if p.strip(' ,.')]


def read_clause(c):
    """(premises, role, address) from one clause; address is what locate() reads."""
    premises, role = '', ''
    m = ROLE_RE.match(c)
    if m and not re.match(r'^\s*[A-Z][a-z]+\s+(?:works|mills?|wharf)\b', c):
        role = m.group(1).lower()
        c = c[m.end():]
    pm = PREM_RE.search(c)
    if pm and not re.search(r'\b(?:road|street|st|lane|la|rd)\.?\s*$', pm.group(1).strip(), re.I):
        name = (pm.group(1) + pm.group(2)).strip(' ,.')
        words = {w.lower().strip(".'’") for w in name.split()} - GENERIC
        if words and name[0].isupper():
            premises, role = name, role or pm.group(2).lower()
            rest = c[pm.end():].strip(' ,.')
            before = c[:pm.start()].strip(' ,.')
            # the trade often runs into the premises name: keep only the capitalised words just before it
            c = rest or before
    # drop a leading trade phrase (lower case) before the first house number or capitalised street
    m2 = re.search(r'(\d+[a-z]?\b|[A-Z][a-z])', c)
    addr = c[m2.start():] if m2 else c
    return premises, role, addr.strip(' ,.')


# ---- source entries
rows = []
C = pd.read_csv(f'{DIRS}/parsed/po_london_1895_commercial.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3)
C = C[(C.kind == 'entry') & (C.flag != 'front_matter') & (C.name != '')]
for r in C.itertuples():
    firm = full_firm(r.name, r.entry_text.strip('"'))
    rows.append(('po_comm', r.row_id, firm, r.trade, '', r.entry_text.strip('"')))
T = pd.read_csv(f'{DIRS}/parsed/po_london_1895_trades.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3)
T = T[(T.flag != 'front_matter') & (T.name != '') & (T.trade != '')]
for r in T.itertuples():
    firm = full_firm(r.name, r.entry_text.strip('"'))
    rows.append(('po_trades', r.row_id, firm, r.detail, r.trade.title(), r.entry_text.strip('"')))
E = pd.DataFrame(rows, columns=['src', 'row_id', 'firm', 'trade', 'heading', 'text'])
E['firm'] = [re.split(r'\s*[;(]', f)[0].strip(' ,') or f for f in E.firm]
E['fkey'] = E.firm.map(key)
E = E[E.fkey.str.len() > 2]
heads = E[E.heading != ''].groupby('fkey').heading.agg(lambda s: '; '.join(sorted(set(s))))
E['inds'] = [set(match(norm_trade(f'{f} {t} {h}'))) for f, t, h in zip(E.firm, E.trade, E.heading)]
FIRM_INDS = E.groupby('fkey').inds.agg(lambda s: set().union(*s))
print('entries', len(E), 'firms', E.fkey.nunique(), 'with headings', len(heads), file=sys.stderr)

# ---- house-number points from the street section
P = pd.read_csv(f'{ST}/entries_placed.tsv', sep='\t', keep_default_na=False, dtype=str,
                usecols=['src', 'street_key', 'area', 'house_no', 'x', 'y', 'precision'])
P = P[(P.src == 'po1895') & P.precision.isin(['house_number', 'between_junctions', 'at_junction'])]
HOUSE = {(k, h.strip()): Point(float(x), float(y)) for k, h, x, y in zip(P.street_key, P.house_no, P.x, P.y)}

# ---- OS works, 1893
W = gpd.read_file(f'{LDN}/london_industry_sites.geojson').to_crs(27700)
W = W[W.edition == '1893'].reset_index(drop=True)
REC = pd.read_csv(f'{LDN}/london_industry_records.tsv', sep='\t', keep_default_na=False, dtype=str).set_index('record_id')
W['inds'] = [set(match(f"{n} {REC.products_field.get(rid, '')}".lower())) or set(match(str(t).lower()))
             for rid, n, t in zip(W.record_id, W.map_name, W.map_type)]
W['words'] = [{w for w in re.findall(r"[a-z]+", n.lower())} - GENERIC for n in W.map_name]
TREE = STRtree(W.geometry.values)


def place(addr):
    m = re.match(r"(\d+[a-z]?)(?:\s*(?:&|to|-)\s*\d+[a-z]?)*\s+(.*)", addr)
    if m:
        k = street_key(re.split(r',', m.group(2))[0])
        k = re.sub(r'^st ', 'saint ', k)
        if (k, m.group(1)) in HOUSE:
            return [HOUSE[(k, m.group(1))]], f'house:{m.group(1)} {k}', 100
    g, how = WL.locate(addr)
    if not g:
        return None, how, 0
    k = how.split(':', 1)[1].split(' ')[0] if how.startswith('street') else ''
    if how.startswith('place') or (k and k in WL.PLACES and ' ' not in k):
        return g, 'district:' + how.split(':', 1)[1], DISTRICT_M   # 'Battersea SW', 'Beckton': a district, not a street
    return g, how, (40 if how.startswith('street') else 300)


out, cl_out = [], []
cache = {}
for e in E.itertuples():
    inds = FIRM_INDS[e.fkey]
    for c in clauses(e.text, e.firm.split(',')[0]):
        prem, role, addr = read_clause(c)
        productive = bool(prem) or bool(PRODUCTION.search(role))
        if not (productive or inds) or len(addr) < 4:
            continue
        if re.search(r'\b(?:E ?C|W ?C)\s*$', addr) and not productive:
            continue                       # a City office with no works named
        if addr not in cache:
            cache[addr] = place(addr)
        geoms, how, lim = cache[addr]
        if not geoms:
            continue
        cl_out.append((e.src, e.row_id, e.firm, prem, role, addr, how, ';'.join(sorted(inds))))
        pw = {w.lower().strip(".'’") for w in prem.split()} - GENERIC if prem else set()
        reach = max(lim, 1000 if pw else 0)
        seen = set()
        for g in geoms:
            for j in TREE.query(g, predicate='dwithin', distance=reach):
                if j in seen:
                    continue
                seen.add(j)
                d = min(gg.distance(W.geometry[j]) for gg in geoms)
                by_prem = bool(pw) and pw <= W.words[j] and d <= 1000
                by_ind = bool(inds & W.inds[j]) and d <= lim
                if not (by_prem or by_ind):
                    continue
                ev = 'both' if by_prem and bool(inds & W.inds[j]) else 'premises' if by_prem else 'industry'
                out.append(dict(record_id=W.record_id[j], os_label=W.map_name[j], firm=e.firm, fkey=e.fkey,
                                evidence=ev, located=how, dist_m=round(d), premises=prem, role=role,
                                address=addr, src=e.src, row_id=e.row_id, trade=(e.trade or e.heading)[:120],
                                headings=heads.get(e.fkey, '')[:200]))

CL = pd.DataFrame(cl_out, columns=['src', 'row_id', 'firm', 'premises', 'role', 'address', 'located', 'industries'])
CL.to_csv(f'{ST}/os_first/po_firm_clauses.tsv', sep='\t', index=False)
M = pd.DataFrame(out)
RANK = {'both': 0, 'premises': 1, 'industry': 2}
LOC = lambda h: 0 if h.startswith('house') else 1 if h.startswith('street') else 2 if h.startswith('os label') else 3
M['rank'] = M.evidence.map(RANK) * 10 + M.located.map(LOC)
# one line per works and firm: its best clause, and every source that gave it
agg = M.sort_values(['rank', 'dist_m']).groupby(['record_id', 'fkey'], as_index=False).agg(
    os_label=('os_label', 'first'), firm=('firm', 'first'), evidence=('evidence', 'first'), rank=('rank', 'first'),
    located=('located', 'first'), dist_m=('dist_m', 'first'), premises=('premises', 'first'), role=('role', 'first'),
    address=('address', 'first'), trade=('trade', 'first'), headings=('headings', 'first'),
    srcs=('src', lambda s: ','.join(sorted(set(s)))), row_ids=('row_id', lambda s: ','.join(sorted(set(s))[:4])))
best = agg.groupby('record_id')['rank'].transform('min')
agg['rivals'] = agg.groupby('record_id')['rank'].transform(lambda s: (s == s.min()).sum()) - 1
agg['top'] = agg['rank'] == best
agg = agg.sort_values(['record_id', 'rank', 'dist_m'])
agg.to_csv(f'{ST}/os_first/po_firm_matches.tsv', sep='\t', index=False)
top = agg[agg.top]
print('clauses placed', len(CL), '; pairs', len(agg), '; works with a top firm', top.record_id.nunique(),
      'of', len(W), '; sole top firm', (top.rivals == 0).sum(), file=sys.stderr)
print(top[top.rivals == 0].evidence.value_counts().to_string(), file=sys.stderr)
