"""Check po_firm_matches.tsv against the hand-checked firm links (1893 works)."""
from paths import LDN, ST  # noqa: F401
import sys
import pandas as pd
from measure_tiers import agree  # noqa: E402

F = pd.read_csv(f'{LDN}/curated_os_works_firms.tsv', sep='\t', dtype=str, keep_default_na=False)
F = F[F.record_id.str.startswith('os1893') & (F.firm != '')]
M = pd.read_csv(f'{ST}/os_first/po_firm_matches.tsv', sep='\t', dtype=str, keep_default_na=False)
rows = []
for g in F.itertuples():
    c = M[M.record_id == g.record_id]
    hit = c[[agree(f, g.firm) for f in c.firm]]
    top = c[c.top == 'True']
    rows.append(dict(record_id=g.record_id, check=g.check, gold=g.firm, n_cand=len(c),
                     found=len(hit) > 0, top=bool(len(hit) and (hit.top == 'True').any()),
                     sole_top=len(top) == 1 and len(hit) > 0 and (hit.top == 'True').any(),
                     top_firm=' | '.join(top.firm[:3]), hit_ev=hit.evidence.iloc[0] if len(hit) else ''))
O = pd.DataFrame(rows)
for chk in ('yes', 'probable'):
    Q = O[O.check == chk]
    print(chk, len(Q), 'gold works; any candidate', (Q.n_cand.astype(int) > 0).sum(), '; gold firm found', Q.found.sum(),
          '; gold among top', Q.top.sum(), '; gold is sole top', Q.sole_top.sum())
# precision of the sole-top firm where gold exists
S = O[O.top_firm.ne('') & ~O.top_firm.str.contains(r' \| ')]
print('works with a sole top firm and a gold firm:', len(S), '; agree', sum(agree(a, b) for a, b in zip(S.top_firm, S.gold)))
if '-v' in sys.argv:
    print(O[~O.top].to_string(index=False, max_colwidth=45))
