"""OS-first matching, Silvertown pilot.

For each 1893 OS works label, find directory entries (all sections, already limited to the area) that name it.
Rules, strongest first:
  premises  - the label's named premises ('Clyde Wharf', 'Cairn Mills', 'Tay Wharf') is in the entry
  firm      - the label's firm surname(s) are in the entry's name, and the entry's industry agrees or it names premises
  company   - the label reads as a company name ('India Rubber, Gutta Percha and Telegraph Works') found in the entry
  sole      - the label is generic ('Gas Works'); exactly one firm in the same place has that industry
Output: candidates.tsv (every hit) and matches.tsv (one line per OS works and firm).
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import re, sys
import pandas as pd
from test_draft_industry_list import matcher  # noqa: E402
from compare_directory_industry import norm_trade  # noqa: E402

HERE = f'{ST}/os_first/pilot_silvertown'
match = matcher(pd.read_csv(f'{LDN}/draft_industry_list.tsv', sep='\t', keep_default_na=False))


def inds_of(text):
    return set(match(norm_trade(text.lower())))


A = pd.read_csv(f'{HERE}/dir_area.tsv', sep='\t', keep_default_na=False, dtype=str)
A = A[~A.kind.isin(['street_heading', 'notice', 'front_matter'])].copy()
EXPAND = [(r'\bwks?\b\.?', 'works'), (r'\bwhrf\b\.?', 'wharf'), (r"\b(\w+)s'", r'\1s'), (r"'s\b", 's'), (r'\s+', ' ')]


def canon(t):
    t = t.lower()
    for a, b in EXPAND:
        t = re.sub(a, b, t)
    return t


A['low'] = A.entry_text.apply(canon)
A['firm'] = A.name.where(A.name != '', A.entry_text.str.split(',').str[0]).apply(canon)
A['inds'] = A.entry_text.apply(inds_of)

R = pd.read_csv(f'{LDN}/london_industry_records.tsv', sep='\t', keep_default_na=False, dtype=str)
R['lon'] = R.lon.astype(float); R['lat'] = R.lat.astype(float)
S = R[(R.lon > 0.005) & (R.lon < 0.075) & (R.lat > 51.494) & (R.lat < 51.512) & (R.edition == '1893')].copy()
# south bank (East Greenwich, Charlton, Woolwich) shares the box; the river runs about 51.4995-51.503 here
S['bank'] = ['south' if (la < 51.4965 or (lo < 0.013 and la < 51.5005)) else 'north' for lo, la in zip(S.lon, S.lat)]

GEN = set('''works work wharf wharves mill mills factory yard company co ltd limited and sons son the of for
chemical chemicals manure sugar refinery oil iron brass foundry ship shipbuilding building gas engine telegraph
electric cable india rubber gutta percha saw stone flour jam composition dry dock color colour varnish soap
paving malt grinding etc guano petroleum district house asphalte'''.split())
FORENAMES = set('john james henry abram william thomas george charles joseph h b'.split())
PLACE_WORDS = {'thames', 'plaistow', 'silvertown', 'victoria', 'albert', 'royal', 'north', 'south', 'west',
               'east', 'london', 'metropolitan', 'woolwich', 'canning'}
PREM = r'(wharf|works|mills?|refinery|foundry|factory|yard)'


def premises(label):
    """'Clyde Wharf (Sugar refinery)' -> ['clyde wharf']; 'Loders & Nucoline Cairn Mills' -> ['cairn mill']."""
    out = []
    for m in re.finditer(r"([a-z]+(?: [a-z]+)?) " + PREM + r"\b", canon(label)):
        words = [w for w in m.group(1).split() if w not in GEN and w not in FORENAMES]
        if words:
            out.append((words[-1], m.group(2).rstrip('s')))
    return out


def firm_tokens(label):
    t = re.findall(r'[a-z]+', canon(re.sub(r'\(.*?\)', '', label)))
    return [w for w in t if w not in GEN and w not in FORENAMES and w not in PLACE_WORDS and len(w) > 2]


rows = []
for r in S.itertuples():
    lab = r.map_name.strip('` ')
    oi = inds_of(f'{lab} {r.products_field}') or inds_of(r.map_type)
    prem = premises(lab)
    ft = [w for w in firm_tokens(lab) if not any(w == p[0] for p in prem)]
    words = re.findall(r'[a-z]+', canon(lab))
    for a in A.itertuples():
        how = None
        agree = bool(oi & a.inds)
        if prem and any(re.search(rf'\b{p}s? {k}s?\b', a.low) for p, k in prem):
            how = 'premises'
        elif ft and all(re.search(rf'\b{w}', a.firm) for w in ft) and (agree or re.search(PREM, a.low)):
            how = 'firm'
        elif len(words) >= 4 and sum(w in a.firm for w in words) >= 0.8 * len(words):
            how = 'company'
        if how:
            rows.append(dict(record_id=r.record_id, bank=r.bank, os_label=lab, how=how, agree=agree, src=a.src,
                             firm=a.firm[:60], entry=a.entry_text[:200], dir_row=a.row_id))
C = pd.DataFrame(rows)
C.to_csv(f'{HERE}/candidates.tsv', sep='\t', index=False)

# one line per OS works and firm (first 3 words of the firm name), best rule first
C['firm_key'] = C.firm.str.replace(r'[^a-z ]', '', regex=True).str.split().str[:2].str.join(' ')
order = {'premises': 0, 'firm': 1, 'company': 2}
C['o'] = C.how.map(order)
M = (C.sort_values(['record_id', 'o']).groupby(['record_id', 'firm_key'], as_index=False)
     .agg(bank=('bank', 'first'), os_label=('os_label', 'first'), how=('how', 'first'), agree=('agree', 'max'),
          n=('src', 'size'), srcs=('src', lambda s: ','.join(sorted(set(s)))), entry=('entry', 'first')))
M.to_csv(f'{HERE}/matches.tsv', sep='\t', index=False)
for r in S.sort_values('lon').itertuples():
    m = M[M.record_id == r.record_id]
    tag = '' if r.bank == 'north' else ' [south bank]'
    print(f'{r.record_id} {r.map_name.strip("` ")}{tag}')
    for x in m.itertuples():
        print(f'     {x.how:8} agree={int(x.agree)} n={x.n} {x.srcs:28} | {x.entry[:110]}')
