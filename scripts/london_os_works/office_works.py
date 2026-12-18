"""Link directory entries in the City and W.C. (mostly offices) to the OS works of the same firm.

The 1895 street section lists a firm at its door, which for many makers is a City office:
2,521 of the directory's factory-trade sites are in E.C. or W.C. The commercial and trades
sections print the same firm once with all its addresses ('29 Mincing lane E C & Atlas chemical
works, Hackney wick E'). A street-section entry is linked to a works when one directory entry
of a firm already tied to that works prints the office's own address.

1. Each City/W.C. street entry finds the firm's own commercial or trades entries: same first
   name word, and the entry prints the office's street and house number ('29 Mincing lane'; the
   street alone only when the office has no number and the entry prints the street once).
2. That entry is tied to a works (1893 edition only: the offices are 1895) when
   - a hand-checked row in curated_os_works_firms.tsv (yes or probable) cites it; or
   - the curated firm's name agrees with it (two shared name words, or one when both names
     have only one) and the entry also prints an address that po_firm_table places at the
     works; a name alone is not enough ('Young & Son' is not Young & Co.); or
   - its works clause names the OS label's premises ('Atlas works'; po_firm_matches evidence
     premises with the same kind of premises, or both): one entry prints both the office and
     the works. 'Poplar wharf' does not reach the Poplar Brewery. A premises name that also
     agrees in industry beats one that does not, and a works whose hand-checked firm is another
     firm is skipped.
Offices within 200 m of the works are not links (same premises).

Writes os_first/office_works_links.tsv: one line per office entry and works.
"""
from paths import LDN, ST, DIRS  # noqa: F401
import re
import sys

import pandas as pd

from parse_po_directory_street import street_key
from wd_keys import key

GENERIC = set('the and co company limited lim ltd sons son brothers bros london british'.split())
ROW_RE = re.compile(r'po_london_1895_p\d_(?:commercial|trades)_\d{5,}')


def first_word(name):
    w = [t for t in key(name).split() if t not in GENERIC and len(t) > 1]
    return w[0] if w else ''


def norm_text(t):
    """Entry text as street keys: '29 Mincing la. E C' -> '29 mincing lane e c'."""
    return ' ' + street_key(t.replace('&', ' & ')) + ' '


def prints_address(text_n, house, skey):
    """Does the normalised entry text print this street (and house number)?"""
    if not skey or f' {skey} ' not in text_n:
        return None
    if house:
        # the number, maybe in a list ('27 & 28 mincing lane', '29-31 ...'), just before the street
        if re.search(rf'(?<![\d]){re.escape(house)}(?:\s*(?:&|to|and)\s*\d+[a-z]?)*\s+{re.escape(skey)} ', text_n):
            return 'house number and street'
        if re.search(rf'\d+[a-z]?(?:\s*(?:&|to|and)\s*\d+[a-z]?)*\s+{re.escape(skey)} ', text_n):
            return None          # the entry prints another number on this street
        return None
    return 'street' if text_n.count(f' {skey} ') == 1 else None


# ---- directory entries by row id
C = pd.read_csv(f'{DIRS}/parsed/po_london_1895_commercial.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3)
C = C[(C.kind == 'entry') & (C.name != '')]
T = pd.read_csv(f'{DIRS}/parsed/po_london_1895_trades.tsv', sep='\t', dtype=str, keep_default_na=False, quoting=3)
T = T[T.name != '']
ENT = {r: (n, t.strip('"')) for r, n, t in zip(C.row_id, C.name, C.entry_text)}
ENT.update({r: (n, t.strip('"')) for r, n, t in zip(T.row_id, T.name, T.entry_text)})

# ---- 1. each City/W.C. entry of the street section -> the firm's own entries that print its address
P = pd.read_csv(f'{ST}/entries_placed.tsv', sep='\t', keep_default_na=False, dtype=str)
O = P[(P.src == 'po1895') & P.area.isin(['E.C.', 'W.C.']) & (P.name != '')].copy()
O['fw'] = O.name.map(first_word)
O['house'] = O.house_no.str.extract(r'^(\d+[a-z]?)', expand=False).fillna('')
O = O[O.fw != '']
ENTS = pd.DataFrame([(r, n, t) for r, (n, t) in ENT.items()], columns=['row_id', 'name', 'text'])
ENTS['fw'] = ENTS.name.map(first_word)
ENTS = ENTS[ENTS.fw.isin(set(O.fw))]
ENTS['text_n'] = ENTS.text.map(norm_text)
by_fw = {k: g for k, g in ENTS.groupby('fw')}
own = []    # (office row, firm entry row, matched_on)
for o in O.itertuples():
    g = by_fw.get(o.fw)
    if g is None:
        continue
    for e in g.itertuples():
        how = prints_address(e.text_n, o.house, o.street_key)
        if how:
            own.append((o.row_id, e.row_id, how))
OWN = pd.DataFrame(own, columns=['office_row_id', 'firm_row_id', 'matched_on'])
print('City/W.C. street entries', len(O), '; with their firm entry found', OWN.office_row_id.nunique(), file=sys.stderr)


# ---- 2. firm entries -> OS works (1893 edition: the offices are 1895)
def toks(name):
    return {t[:5] for t in key(re.sub(r'\(.*?\)', '', name)).split() if t not in GENERIC and len(t) > 2}


def same_firm(a, b):
    ta, tb = toks(a), toks(b)
    if not ta or not tb:
        return False
    n = len(ta & tb)
    return n >= 2 or (n == 1 and len(ta) == len(tb) == 1)   # 'Dove Brothers' is not 'Dove John'


KIND = {'whf': 'wharf', 'wf': 'wharf', 'wharves': 'wharf', 'wks': 'works', 'mill': 'mills', 'ironworks': 'works'}


def same_kind(premises, label):
    """'Poplar wharf' is not the Poplar Brewery: the premises word must be in the OS label."""
    w = [KIND.get(t, t) for t in re.findall(r"[a-z]+", premises.lower())]
    lw = {KIND.get(t, t) for t in re.findall(r"[a-z]+", label.lower())}
    return bool(w) and w[-1] in lw


REC = pd.read_csv(f'{LDN}/london_industry_records.tsv', sep='\t', dtype=str, keep_default_na=False).set_index('record_id')
F = pd.read_csv(f'{LDN}/curated_os_works_firms.tsv', sep='\t', dtype=str, keep_default_na=False)
F = F[F.check.isin(['yes', 'probable']) & F.record_id.str.startswith('os1893')]
F['cited'] = [set(ROW_RE.findall(n)) for n in F.note]
M = pd.read_csv(f'{ST}/os_first/po_firm_matches.tsv', sep='\t', dtype=str, keep_default_na=False)
M = M[M.record_id.str.startswith('os1893')]
CUR_FIRMS = F.groupby('record_id').firm.agg(list)


def prem_in_label(premises, label):
    pw = {t for t in re.findall(r"[a-z]+", premises.lower())} - set(KIND) - {'works', 'mills', 'wharf', 'the', 'and', 'of'}
    return bool(pw) and pw <= set(re.findall(r"[a-z]+", label.lower())) and same_kind(premises, label)


AT_WORKS, cand = {}, {}
for r in M.itertuples():
    named = r.premises != '' and prem_in_label(r.premises, r.os_label)
    rank = 0 if (r.evidence == 'both' or (r.evidence == 'industry' and named)) else 1 if (r.evidence == 'premises' and named) else None
    for rid in r.row_ids.split(','):
        AT_WORKS.setdefault(rid, set()).add(r.record_id)      # this entry prints an address at the works
        if rank is not None:
            cand.setdefault(rid, []).append((rank, r.record_id, r.firm))
PREM = {}
for rid, cs in cand.items():
    best = min(c[0] for c in cs)          # 'Victoria works' + linoleum beats 'Victoria works' alone
    for rank, rec, firm in cs:
        if rank != best:
            continue
        if rec in CUR_FIRMS and not any(same_firm(firm, c) for c in CUR_FIRMS[rec]):
            continue                      # the works has a hand-checked firm, and it is another
        PREM.setdefault(rid, []).append((rec, firm))
FW_CUR = {}
for r in F.itertuples():
    FW_CUR.setdefault(first_word(re.sub(r'\(.*?\)', '', r.firm)), []).append(r)

import geopandas as gpd  # noqa: E402
W = gpd.read_file(f'{LDN}/london_industry_sites.geojson').to_crs(27700).set_index('record_id')
OI = O.set_index('row_id')
out = []
for x in OWN.itertuples():
    name, text = ENT[x.firm_row_id]
    hits = []
    for c in FW_CUR.get(first_word(name), []):
        if x.firm_row_id in c.cited:
            hits.append((c.record_id, c.firm, f'curated ({c.check}); the note cites this entry'))
        elif same_firm(name, c.firm) and c.record_id in AT_WORKS.get(x.firm_row_id, ()):
            hits.append((c.record_id, c.firm, f'curated ({c.check}); this entry also prints an address at the works'))
    for rec, firm in PREM.get(x.firm_row_id, []):
        hits.append((rec, firm, 'works name in the OS label'))
    o = OI.loc[x.office_row_id]
    for rec, firm, basis in hits:
        g = W.geometry.get(rec)
        d = round(g.distance(gpd.points_from_xy([float(o.x)], [float(o.y)])[0])) if g is not None else -1
        if 0 <= d < 200:
            continue          # the office is at the works
        out.append(dict(office_row_id=x.office_row_id, office_name=o['name'], office_trade=o.trade,
                        office_address=f"{o.house_no} {o.street_key} {o.area}".strip(), office_x=o.x, office_y=o.y,
                        record_id=rec, os_label=REC.map_name.get(rec, ''), firm=firm, basis=basis,
                        matched_on=x.matched_on, firm_row_id=x.firm_row_id, dist_m=d))
L = pd.DataFrame(out)
if len(L):
    L['brank'] = L.basis.str.startswith('curated').map({True: 0, False: 1})
    L = (L.sort_values(['office_row_id', 'record_id', 'brank'])
          .drop_duplicates(['office_row_id', 'record_id']).drop(columns='brank'))
L.to_csv(f'{ST}/os_first/office_works_links.tsv', sep='\t', index=False)
print('office-works links', len(L), '; offices', L.office_row_id.nunique() if len(L) else 0,
      '; works', L.record_id.nunique() if len(L) else 0, file=sys.stderr)
if len(L):
    print(L.basis.value_counts().to_string(), '\n', L.matched_on.value_counts().to_string(), file=sys.stderr)
