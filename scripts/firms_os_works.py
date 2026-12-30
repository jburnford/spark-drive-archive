#!/usr/bin/env python3
"""Link the Gazette's London firms to the works on the Ordnance Survey's London maps (c.1865-75 and 1893-95).

The works come from the London industry map (industry_sites/london/): one record per labelled works, with its
edition, type and position, and for about 200 works the firm that ran it (`curated_os_works_firms.tsv`, with
Grace's Guide pages and some Wikidata items). Three ways join a works to a Gazette firm (firms_link_notices.py):

  directory  the curated works firm's 1895 directory entry (named in its note, or the one entry printed with the
             same name) is linked to the Gazette firm by firms_directory_1895.py;
  name       the curated works firm has the same name words as one of the Gazette firm's styles (in any order,
             as in firms_directory_1895.py), and the firm's trades share a word (its first five letters:
             distillers ~ distillery) with the works' type, products or label;
  label      the map's own label names the firm's forename(s) and surname(s) ("Royal Primrose Soap Works John
             Knight Ltd.") and shares a trade word with it. Styles with one surname, and companies named for their
             trade or place ("the Eagle Chemical Company"), are not read this way.

Curated decisions in layer2_llm/firms/curated_firm_os_works.tsv (same or different, by one of the firm's notices)
override the rules.

Writes build/firms/firm_os_works.tsv and build/firms/firm_os_works_queue.tsv.
"""
import collections
import csv
import gzip
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from firms_directory_1895 import bag, entry_name, MARKERS  # noqa: E402
from firms_link_notices import trade_tokens, TRADE_HEADS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'firms')
LONDON = os.path.join(ROOT, 'industry_sites', 'london')
PO = os.path.join(os.environ.get('OE_SOURCES', '/home/jic823/oe_sources'),
                  'london_directories/parsed/po_london_1895_commercial.tsv')
csv.field_size_limit(10 ** 9)
YEARS = re.compile(r"\s*\(\d{4}(?:–\d{4})?\)$")
WORKS_WORDS = {'works', 'work', 'mill', 'mills', 'manufactory', 'factory', 'yard', 'wharf', 'general', 'error',
               'and', 'the', 'three', 'royal', 'london', 'new', 'old'}


def tsv(path):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt', encoding='utf-8', newline='') as f:
        yield from csv.DictReader(f, delimiter='\t')


def toks(*texts):
    """Trade words cut to five letters, so that distillers ~ distillery, potters ~ pottery, chemists ~ chemical."""
    out = set()
    for t in texts:
        out |= trade_tokens(re.sub(r'[()]', ' ', t or ''))
    return {w[:5] for w in out - TRADE_HEADS - WORKS_WORDS}


def main():
    recs = {r['record_id']: r for r in tsv(os.path.join(LONDON, 'london_industry_records.tsv'))}
    curated = list(tsv(os.path.join(LONDON, 'curated_os_works_firms.tsv')))

    # Gazette firms (London, with a style) and their 1895 directory links
    firms, style_owner = {}, collections.defaultdict(set)
    for r in tsv(os.path.join(OUT, 'firms.tsv.gz')):
        if r['london'] != 'yes' or not r['styles']:
            continue
        bags = {bag(YEARS.sub('', s)) for s in r['styles'].split(' | ')}
        bags = {b for b in bags if len(b) >= 2}
        if not bags:
            continue
        r['_bags'] = bags
        r['_trade'] = toks(*[YEARS.sub('', t) for t in r['trades'].split(' | ')])
        firms[r['firm_id']] = r
        for b in bags:
            style_owner[b].add(r['firm_id'])
    dir_firm = collections.defaultdict(set)
    for r in tsv(os.path.join(OUT, 'firm_directory_links.tsv')):
        dir_firm[r['row_id']].add(r['firm_id'])

    # directory entries by name (for curated works firms whose note names no entry)
    by_bag = collections.defaultdict(list)
    for r in tsv(PO):
        if r['kind'] == 'entry':
            b = bag(entry_name(r['entry_text']))
            if len(b) >= 2:
                by_bag[b].append(r['row_id'])

    links, queue = {}, []

    def add(fid, rid, via, ev, c=None):
        key = (fid, rid)
        if key in links:
            return
        rec = recs.get(rid, {})
        links[key] = {'firm_id': fid, 'record_id': rid, 'edition': rec.get('edition', ''),
                      'os_label': rec.get('map_name', ''), 'map_type': rec.get('map_type', ''),
                      'lon': rec.get('lon', ''), 'lat': rec.get('lat', ''), 'via': via, 'evidence': ev,
                      'works_firm': (c or {}).get('firm', ''), 'graces_page': (c or {}).get('graces_page', ''),
                      'qid': (c or {}).get('qid', '')}

    # 1-2: the curated works firms
    for c in curated:
        rid = c['record_id']
        rec = recs.get(rid, {})
        rows = re.findall(r"po_london_1895_p3_commercial_\d+", c['note'])
        b = bag(c['firm'])
        if not rows and len(by_bag.get(b, [])) == 1:
            rows = by_bag[b]
        hit = False
        for row in rows:
            for fid in dir_firm.get(row, ()):
                add(fid, rid, 'directory', f'1895 entry {row}', c)
                hit = True
        if hit or len(b - MARKERS) < 2:
            continue
        # the curated works firm's name, as one of its Gazette styles; every Gazette firm of that name whose trade fits
        for fid in style_owner.get(b, set()):
            shared = firms[fid]['_trade'] & toks(rec.get('map_type'), rec.get('products_field'), rec.get('map_name'))
            if shared:
                add(fid, rid, 'name', 'same name; trade ' + ', '.join(sorted(shared)), c)
            else:
                queue.append((fid, rid, 'same name, no trade in common', c['firm']))

    # curated decisions (layer2_llm/firms/curated_firm_os_works.tsv), by one of the firm's notices
    firm_of = {}
    for r in tsv(os.path.join(OUT, 'firm_notices.tsv.gz')):
        firm_of[r['notice_id']] = r['firm_id']
    same, diff = [], set()
    cur = os.path.join(ROOT, 'layer2_llm', 'firms', 'curated_firm_os_works.tsv')
    for r in (tsv(cur) if os.path.exists(cur) else []):
        fid = firm_of.get(r['notice_id'])
        if not fid:
            print(f"curated works link: notice {r['notice_id']} has no firm")
            continue
        (same.append((fid, r)) if r['decision'] == 'same' else diff.add((fid, r['record_id'])))
    cmap = {c['record_id']: c for c in curated}

    # 3: the map's own labels
    by_word = collections.defaultdict(set)
    for fid, r in firms.items():
        if all(re.match(r'(?i)the\b', YEARS.sub('', x)) for x in r['styles'].split(' | ')):
            continue           # "the British Vinegar Company": a company named for its trade, not its people
        for b in r['_bags']:
            core = b - MARKERS
            if len(core) >= 2:
                for w in core:
                    by_word[w].add((fid, b))
    for rid, rec in recs.items():
        words = {w for w in re.split(r"[\s,.()&']+", rec['map_name'].lower()) if w}
        words |= {w[:-1] for w in words if w.endswith('s')}          # "Knight's" -> "knight"
        seen = set()
        for w in words:
            for fid, b in by_word.get(w, ()):
                core = b - MARKERS
                if (fid, rid) in seen or not core <= words:
                    continue
                seen.add((fid, rid))
                shared = firms[fid]['_trade'] & toks(rec['map_type'], rec.get('products_field'), rec['map_name'])
                if shared:
                    add(fid, rid, 'label', 'label names ' + ' '.join(sorted(core)) + '; trade ' + ', '.join(sorted(shared)))
                else:
                    queue.append((fid, rid, 'label names the firm, no trade in common', rec['map_name']))

    for key in diff:
        links.pop(key, None)
    queue = [q for q in queue if (q[0], q[1]) not in diff and (q[0], q[1]) not in {(f, r['record_id']) for f, r in same}]
    for fid, r in same:
        links.pop((fid, r['record_id']), None)
        add(fid, r['record_id'], 'curated', r['rationale'], cmap.get(r['record_id']))

    cols = ['firm_id', 'record_id', 'edition', 'os_label', 'map_type', 'lon', 'lat', 'via', 'evidence', 'works_firm',
            'graces_page', 'qid']
    with open(os.path.join(OUT, 'firm_os_works.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(sorted(links.values(), key=lambda x: (x['firm_id'], x['edition'], x['record_id'])))
    with open(os.path.join(OUT, 'firm_os_works_queue.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['firm_id', 'record_id', 'reason', 'name'])
        w.writerows(queue)
    via = collections.Counter(x['via'] for x in links.values())
    print(f'works links: {len(links)} {dict(via)}; firms: {len({x["firm_id"] for x in links.values()})}; '
          f'queue: {len(queue)}')


if __name__ == '__main__':
    main()
