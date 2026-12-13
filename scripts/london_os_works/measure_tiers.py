"""How often does each automatic tier name the firm the hand-checked table names?

Gold: curated_os_works_firms.tsv rows with check = yes (and, separately, probable).
Candidates: os_first/tier_candidates.tsv, every tier's own firm for each works (written by
export_industry_map.py before the priority order picks one).

A tier agrees when the two names share a distinctive word: a surname or the first word of a
company name, ignoring Co., Ltd, & Sons and the like. Agreement on a surname alone can be wrong
(two Smiths), so the disagreements and a sample of agreements are written out for reading.

Writes os_first/tier_precision.tsv (one line per tier) and os_first/tier_pairs.tsv (every pair).
"""
from paths import LDN, ST  # noqa: F401
import re
import sys

import pandas as pd

from wd_keys import key

GENERIC = set('and sons son brothers bros nephew nephews partners works mills mill company london '
              'east west north south new old royal british english patent general manufacturing '
              'gas light coke railway wharf steam john william james thomas george henry charles edward joseph robert '
              'richard samuel frederick alfred arthur walter jno chas thos geo jas jos edw fredk robt saml benj'.split())


def words(name):
    return {t for t in key(name).split() if len(t) > 2 and t not in GENERIC}


def agree(a, b):
    wa, wb = words(a), words(b)
    if not wa or not wb:
        return key(a) == key(b)
    return bool(wa & wb)


F = pd.read_csv(f'{LDN}/curated_os_works_firms.tsv', sep='\t', dtype=str, keep_default_na=False)
T = pd.read_csv(f'{ST}/os_first/tier_candidates.tsv', sep='\t', dtype=str, keep_default_na=False)
G = F[F.firm != ''].set_index('record_id')
P = T[T.record_id.isin(G.index)].copy()
P['gold_firm'] = P.record_id.map(G.firm)
P['gold_check'] = P.record_id.map(G.check)
P['gold_how'] = P.record_id.map(G.how)
P['agrees'] = [agree(a, b) for a, b in zip(P.firm, P.gold_firm)]
P.to_csv(f'{ST}/os_first/tier_pairs.tsv', sep='\t', index=False)

rows = []
order = ['map text', 'named', 'directory names it', 'strict match', 'directory neighbours', 'loose match']
for tier in order:
    for chk in ('yes', 'probable'):
        Q = P[(P.tier == tier) & (P.gold_check == chk)]
        R = Q[Q.gold_how == 'research']   # gold found by research agents, not by reading the directory tier
        rows.append(dict(tier=tier, gold=chk, pairs=len(Q), agree=int(Q.agrees.sum()),
                         share=round(Q.agrees.mean(), 2) if len(Q) else None,
                         research_pairs=len(R), research_agree=int(R.agrees.sum())))
    rows.append(dict(tier=tier, gold='all works', pairs=int((T.tier == tier).sum())))
O = pd.DataFrame(rows)
O.to_csv(f'{ST}/os_first/tier_precision.tsv', sep='\t', index=False)
print(O.to_string(index=False))
if '-v' in sys.argv:
    for r in P[~P.agrees].sort_values('tier').itertuples():
        print(f'{r.tier:22} {r.record_id} | {r.firm[:40]:40} | gold {r.gold_firm[:40]} ({r.gold_check}, {r.gold_how})')
