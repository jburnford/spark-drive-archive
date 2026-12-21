#!/usr/bin/env python3
"""Split the printed trades of the Gazette partnership notices into single trade headings, and join them to v5.

  "Nail, Chain, and Rivet Manufacturers"  -> nail manufacturer | chain manufacturer | rivet manufacturer
  "Wine and Spirit Merchants"             -> wine merchant | spirit merchant
  "Tailors and Drapers"                   -> tailor | draper

Reads build/firms/lg_partnership_records.tsv.gz and, if present, layer2_llm/firms/curated_trade_v5.tsv.
Writes
  build/firms/trade_headings.tsv          one row per heading: notices, London notices, years, an example as printed
  build/firms/notice_trades.tsv.gz        one row per notice and heading, with the curated v5 mapping
"""
import collections
import csv
import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / 'build/firms/lg_partnership_records.tsv.gz'
CURATED = ROOT / 'layer2_llm/firms/curated_trade_v5.tsv'
GAZ = ROOT / 'human_trade/layer1_human/grounding/commodity_gazetteer.tsv'
OUT = ROOT / 'build/firms'
csv.field_size_limit(sys.maxsize)

# Agent nouns that end a heading and can be shared by the words before them.
HEAD = (r"manufacturers?|merchants?|dealers?|makers?|brokers?|agents?|factors?|refiners?|spinners?|founders?|"
        r"builders?|printers?|dyers?|warehousem[ae]n|importers?|exporters?|sellers?|proprietors?|smiths?|wrights?|"
        r"workers?|carriers?|keepers?|masters?|traders?|finishers?|bleachers?|weavers?|doublers?|cutters?|"
        r"setters?|turners?|polishers?|grinders?|burners?|boilers?|distillers?|millers?|growers?|contractors?|"
        r"salesm[ae]n|chandlers?|mongers?|ers?")
HEAD_END = re.compile(rf"\b(?:{HEAD})$|(?:monger|wright|smith|maker|man|men)$")
TRAIL_PLACE = re.compile(r"(?i),?\s+(?:in|at|of|near|carrying on|on|under)\s+(?:the\s+)?[A-Z0-9].*$")
LEAD = re.compile(r"^(?:general|wholesale|retail|and|also|the|a|as|in|of)\s+")


def singular(h):
    w = h.split()
    if not w:
        return h
    x = w[-1]
    x = re.sub(r"men$", 'man', x)
    if x.endswith('ies') and len(x) > 5:
        x = x[:-3] + 'y'
    elif re.search(r"(?:ss|us|is)$", x):
        pass
    elif x.endswith('ers') or x.endswith('ors') or x.endswith('ists') or x.endswith('ants') or x.endswith('ents'):
        x = x[:-1]
    elif x.endswith('es') and re.search(r"(?:ches|shes|sses|xes)$", x):
        x = x[:-2]
    elif x.endswith('s') and not x.endswith('ss'):
        x = x[:-1]
    w[-1] = x
    return ' '.join(w)


def headings(trade):
    t = TRAIL_PLACE.sub('', trade or '')
    t = t.lower().replace('&', ' and ').replace('-', ' ')
    t = re.sub(r"[^a-z,;' ]+", ' ', t)
    t = re.sub(r"\s+", ' ', t).strip()
    if not t:
        return []
    parts = [p.strip() for p in re.split(r",|;|\band also\b|\band\b|\bor\b", t)]
    parts = [LEAD.sub('', LEAD.sub('', p)).strip() for p in parts]
    parts = [p for p in parts if p]
    out = [None] * len(parts)
    # A part with no agent noun takes the head of the next part that has one ("wine" + "spirit merchants").
    head = None
    for k in range(len(parts) - 1, -1, -1):
        p = parts[k]
        m = re.search(rf"\b({HEAD})$", p)
        if HEAD_END.search(p) and (m or len(p.split()) == 1):
            head = m.group(1) if m else None
            out[k] = p
        elif head and len(p.split()) <= 2 and not re.fullmatch(r"\w+(?:ers|ors|ists|ians|men|ies|ants|ents)", p):
            out[k] = f"{p} {head}"
        else:
            out[k] = p
    # A bare agent noun takes the material of the part before it ("cotton spinners and manufacturers").
    for k in range(1, len(out)):
        if re.fullmatch(rf"(?:{HEAD})", out[k]) and len(out[k - 1].split()) == 2:
            out[k] = out[k - 1].split()[0] + ' ' + out[k]
    res = []
    for h in out:
        h = singular(h.strip())
        if len(h) >= 3 and h not in res:
            res.append(h)
    return res


# The noun that names the trader, removed to leave the goods ("tea dealer" -> "tea").
AGENT = re.compile(r"\s+(?:merchant|dealer|broker|factor|importer|exporter|salesman|agent|seller|warehouseman|"
                   r"manufacturer|maker|refiner|spinner|weaver|grower|distiller|burner|founder|cutter|"
                   r"preserver|curer|roaster|grinder|crusher|presser|packer|carrier|trader|shipper|"
                   r"merchant's|dealers|merchants)$")


def load_gazetteer():
    """Gazetteer forms -> concepts, and the substance groups the working graph lets a bare word reach."""
    import json
    sys.path.insert(0, str(ROOT / 'scripts'))
    from build_graph import BROAD_SUBSTANCES, GROUND, ck
    g = {}
    with open(GAZ, newline='') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            g.setdefault(r['surface_norm'], set()).add((r['concept_id'], r['pref_label'], r['ambiguous_alone']))
    ext = json.load(open(GROUND / 'commodities_skos_extended.jsonld', encoding='utf-8'))
    sub_label = {}
    for n in ext['@graph'] if isinstance(ext, dict) else ext:
        i = n.get('@id', '')
        if i.startswith('htc:sub/'):
            lab = n.get('skos:prefLabel')
            sub_label['htc:' + i.split('/')[1]] = lab.get('@value') if isinstance(lab, dict) else (lab or '')
    sub_of = {}
    with open(GROUND / 'commodities_concepts.jsonl', encoding='utf-8') as f:
        for line in f:
            c = json.loads(line)
            b = (c.get('ontology') or {}).get('broader_id') or ''
            if b.startswith('htc:sub_'):
                sub_of[c['concept_id']] = b
    subs = {}
    for sid in set(sub_of.values()):
        full = sub_label.get(sid, sid)
        name = re.sub(r"\s*\((substance )?group\)$", '', full)
        if full.endswith('(substance group)') and ck(name) not in BROAD_SUBSTANCES:
            subs.setdefault(ck(name), (sid, name))
    return {'forms': g, 'sub_of': sub_of, 'subs': subs, 'sub_label': sub_label}


def commodity_of(heading, gaz):
    """The commodity concept the heading's goods words name, by the gazetteer; '' when none or several."""
    m = AGENT.search(heading)
    if not m:
        return '', ''
    goods = heading[:m.start()].strip()
    forms = [goods, goods + 's', goods + 'es', re.sub(r"y$", 'ies', goods), re.sub(r"s$", '', goods)]
    for form in forms:
        hits = gaz['forms'].get(form)
        if hits and len({h[0] for h in hits}) == 1:
            cid, label, amb = sorted(hits)[0]
            return cid, label + (' (ambiguous alone)' if amb else '')
    # Failing one concept: the substance group, as the working graph does for text claims.
    for form in forms:
        hits = gaz['forms'].get(form)
        if hits:
            groups = {gaz['sub_of'].get(h[0]) for h in hits}
            if len(groups) == 1 and None not in groups:
                sid = groups.pop()
                if any(sid == v[0] for v in gaz['subs'].values()):
                    return sid, gaz['sub_label'].get(sid, sid)
        if form in gaz['subs']:
            sid, name = gaz['subs'][form]
            return sid, name + ' (substance group)'
    return '', ''


def load_curated():
    m = {}
    if CURATED.exists():
        with open(CURATED, newline='') as f:
            for r in csv.DictReader(f, delimiter='\t'):
                m[r['heading']] = r
    return m


def main():
    cur = load_curated()
    gaz = load_gazetteer()
    stats = collections.defaultdict(lambda: {'n': 0, 'london': 0, 'lo': 9999, 'hi': 0, 'ex': collections.Counter()})
    rows = []
    with gzip.open(REC, 'rt', newline='') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            if not r['trade']:
                continue
            y = int(r['year'])
            for h in headings(r['trade']):
                s = stats[h]
                s['n'] += 1
                s['london'] += r['london'] == 'yes'
                s['lo'] = min(s['lo'], y)
                s['hi'] = max(s['hi'], y)
                if len(s['ex']) < 50:
                    s['ex'][r['trade']] += 1
                rows.append((r['notice_id'], y, r['london'], r['trade'], h))
    cols = ['activity', 'process_id', 'trade_id', 'material_id', 'match']
    comm = {}
    for h in stats:
        c = cur.get(h, {})
        over = c.get('commodity_id', '')
        if over == '-':
            comm[h] = ('', '')
        elif over:
            comm[h] = (over, 'curated')
        else:
            comm[h] = commodity_of(h, gaz)
    with open(OUT / 'trade_headings.tsv', 'w', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['heading', 'n_notices', 'n_london', 'first_year', 'last_year', 'example', 'commodity_id',
                    'commodity_label'])
        for h, s in sorted(stats.items(), key=lambda kv: -kv[1]['n']):
            w.writerow([h, s['n'], s['london'], s['lo'], s['hi'], s['ex'].most_common(1)[0][0]] + list(comm[h]))
    with gzip.open(OUT / 'notice_trades.tsv.gz', 'wt', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['notice_id', 'year', 'london', 'trade_printed', 'heading'] + cols + ['commodity_id'])
        for nid, y, lon, tr, h in rows:
            c = cur.get(h, {})
            w.writerow([nid, y, lon, tr, h] + [c.get(k, '') for k in cols] + [comm[h][0]])
    n_notices = len({r[0] for r in rows})
    mapped = {r[0] for r in rows if r[4] in cur and cur[r[4]].get('activity')}
    print(f'{len(rows)} headings in {n_notices} notices; {len(stats)} distinct; {len(cur)} curated; '
          f'notices with a curated heading: {len(mapped)}')


if __name__ == '__main__':
    main()
