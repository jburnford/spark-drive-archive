"""Second pass: BHO firms not matched to an OS works, found in the 1890s directories
(PO London 1895 commercial, Kelly's Suburban Northern 1896 p1/p2, Kelly's Essex 1894),
then placed by the street in the directory address and matched to an OS works on that
street whose name or type fits the trade (or whose name the directory address gives).

Writes os_first/bho_dir_matches.tsv (same columns as bho_matches.tsv plus the directory
evidence); bho_match.py's helpers are reused.
"""
from paths import HERE, LDN, ST, DIRS, TEST, WD  # noqa: E402,F401  (also puts scripts/ on sys.path)
import csv, math, re, runpy, collections
G = runpy.run_path(str(HERE / 'bho_match.py'))
rows, works, streets, firmset, stems, street_in, district_in, DIST, edition_ok, toks, GENERIC = (
    G[k] for k in 'rows works streets firmset stems street_in district_in DIST edition_ok toks GENERIC'.split())
ST = G['ST']
matched = {r['bho_row'] for r in csv.DictReader(open(f'{ST}/os_first/bho_matches.tsv'), delimiter='\t')}
REJ = {(r['record_id'], r['bho_row']) for r in csv.DictReader(open(f'{ST}/os_first/bho_rejects.tsv'), delimiter='\t')}

dirs = []  # (src, row_id, name, trade, address_text)
for r in csv.DictReader(open(f'{DIRS}/parsed/po_london_1895_commercial.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE):
    if r['name']:
        dirs.append(('PO 1895 commercial', r['row_id'], r['name'], r['trade'], f"{r['address']} {r['district']}"))
for f, lab in [('kellys_suburban_north_1896_p1', "Kelly's Suburban 1896 p1"), ('kellys_suburban_north_1896_p2', "Kelly's Suburban 1896 p2"),
               ('kellys_essex_1894', "Kelly's Essex 1894")]:
    for r in csv.DictReader(open(f'{DIRS}/parsed_kelly_draft/{f}.tsv'), delimiter='\t', quoting=csv.QUOTE_NONE):
        if r['name'] and r['kind'] == 'entry':
            dirs.append((lab, r['row_id'], r['name'], r['trade'], f"{r['street']}, {r['address']}"))
idx = collections.defaultdict(list)
for d in dirs:
    fs = firmset(d[2])
    for t in fs:
        idx[t].append((fs, d))

def find_dir(fs):
    if not fs: return []
    rare = min(fs, key=lambda t: len(idx.get(t, [])))
    hits = []
    for ds, d in idx.get(rare, []):
        if ds == fs or (len(fs) >= 2 and fs <= ds and len(ds - fs) <= 2):
            hits.append(d)
    return hits

PLACEW = {t for k in DIST for t in k.split()} | {'road', 'street', 'lane', 'wharf', 'works', 'office', 'east', 'west', 'north', 'south'}
def caps(s):
    return {t.lower() for t in re.findall(r"\b[A-Z][a-z]{2,}", s or '')} - GENERIC

out = []
for r in rows:
    if r['bho_row'] in matched or not r['firm']: continue
    fs = firmset(re.sub(r'\(.*?\)', '', r['firm']))
    hits = find_dir(fs)
    if not hits: continue
    dk = district_in(r['place'], r['parish']) or district_in(r['chapter_title'], '')
    rs = stems(r['activity'], r['works_name'], r['products'])
    seen = set()
    for src, rid, name, trade, addr in hits:
        if len(fs) == 1 and not (rs & stems(trade)):  # a lone surname needs the same trade
            continue
        st = street_in(addr)
        ts = rs | stems(trade)
        # works names the address gives ("The London Spinning mills"), less places, streets and the firm's own words
        wn = caps(addr) - caps(name) - PLACEW - set((st or '').split())
        if not dk: continue
        for w in works:
            if math.hypot(DIST[dk][0][0] - w['xy'][0], DIST[dk][0][1] - w['xy'][1]) > 3000: continue
            if not edition_ok(r, w['ed']): continue
            by_name = bool(wn & caps(w['name'])) and bool(ts & w['stems'] or wn & G['distinctive'](w['name']))
            d = G['dist_to'](streets[st], w['xy']) if st else 9999
            if not by_name and (d > 150 or not ts & w['stems']): continue
            key = (w['rid'], r['bho_row'])
            if key in seen or key in REJ: continue
            seen.add(key)
            out.append(dict(w=w, r=r, src=src, drow=rid, dname=name, dtrade=trade, st=st or '', d=round(d) if d < 9999 else '', by_name=by_name, dk=dk))

# keep pairs where a BHO row reaches at most 2 works sites (else the street is too busy to say)
per = collections.defaultdict(set)
for o in out: per[o['r']['bho_row']].add(o['w']['xy'])
hdr = ['record_id', 'edition', 'os_label', 'how', 'check', 'where', 'dist_m', 'source', 'chapter_title', 'para', 'bho_row', 'firm',
       'works_name', 'place', 'activity', 'year_text', 'event', 'chapter_url', 'printed_page', 'quote', 'directory', 'dir_row', 'dir_name', 'dir_trade']
n = 0
with open(f'{ST}/os_first/bho_dir_matches.tsv', 'w', newline='') as fo:
    wr = csv.writer(fo, delimiter='\t', lineterminator='\n'); wr.writerow(hdr)
    for o in out:
        if len(per[o['r']['bho_row']]) > 2: continue
        r, w = o['r'], o['w']
        m = re.search(r'BHO para (p\d+)', r['note'] or '')
        check = 'yes' if o['by_name'] or (len(per[r['bho_row']]) == 1 and o['d'] != '' and o['d'] <= 60) else 'probable'
        wr.writerow([w['rid'], w['ed'], w['name'], 'directory address' + (' and works name' if o['by_name'] else ' and trade'), check,
                     f"{o['st']}{', ' + o['dk'] if o['dk'] else ''}", o['d'], r['source'], r['chapter_title'], m.group(1) if m else '',
                     r['bho_row'], r['firm'], r['works_name'], r['place'], r['activity'], r['year_text'], r['event'], r['chapter_url'],
                     r['printed_page'], r['quote'], o['src'], o['drow'], o['dname'], o['dtrade']]); n += 1
print(n, 'pairs written;', len({o['r']['bho_row'] for o in out}), 'BHO rows reached a works before the busy-street filter')
