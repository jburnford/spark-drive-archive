#!/usr/bin/env python3
"""List the place-like names in The Economist's produce paragraphs, with the places they already match.

Reads build/economist/economist_produce_paragraphs.tsv.gz (from parse_economist.py) and writes
build/economist/economist_name_candidates.tsv: one row per capitalised name (one to three words),
with how often and under which commodity leads it is printed, and its match, if any, in

  - layer2_llm/cust4/cust4_origins.tsv   (CUST 4 origins, linked to the polity of their year)
  - ports/port_gazetteer.tsv + port_name_variants.tsv   (ports, with their QID)

This is a finding aid for curating the names into places (curated_economist_places.tsv, not yet
written). It decides nothing: a name in the produce paragraphs can be a growth (Ceylon tea, Mysore
coffee), a port of shipment (Santos, Para), a market (Hamburg, Hull, London) or not a place at all.
"""
import collections
import csv
import gzip
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, 'build', 'economist')

STOP = set('''The A An At In On Of For To From By With And Or But No Do Ditto Market Markets Imports Deliveries Stock
Spot Futures Fair Good Fine Common Medium Ordinary Middling Bold Small Large Old Mid Low Best Finest Extra Prime
January February March April May June July August September October November December Jan Feb Mar Apr Jun Jul Aug Sep Sept Oct Nov Dec
Monday Tuesday Wednesday Thursday Friday Saturday Sunday Messrs Mr Co Ltd Limited Total Table Item Includes Quantity
Price Prices Current Business Ready Privately Private Sales Sale Public Auction Auctions There This It Only Nothing After
Without Near Due Lists Unit Name Shipments Prices Continued Con Pcs Div Cl Eng Raw Crude Standard Yellow Orange Pekoe
Broken Pearl Flake Seed Cubes Crystals Scoured Greasy Washed Unwashed Plantation Native'''.split())
NAME = re.compile(r"\b([A-Z][a-z'’]+(?:[ -](?:[A-Z][a-z'’]+|de|da|do|la|del)){0,2})\b")


def norm(s):
    s = s.lower().replace('’', "'")
    s = re.sub(r'\bst\.? ', 'saint ', s)
    s = re.sub(r'[^a-z ]', ' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def load_places():
    places = {}
    with open(os.path.join(REPO, 'layer2_llm', 'cust4', 'cust4_origins.tsv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            if r['link'] == 'place' and r['place_id']:
                places.setdefault(norm(r['origin_as_printed']), {})['cust4'] = f"{r['place_id']} {r['place_label']} ({r['relation']})"
    ports = {}
    with open(os.path.join(REPO, 'ports', 'port_gazetteer.tsv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            ports[r['port_id']] = r
            if r['wikidata_qid']:
                places.setdefault(norm(r['port_name']), {}).setdefault('port', f"{r['port_id']} {r['wikidata_qid']} {r['wd_label']}")
    with open(os.path.join(REPO, 'ports', 'port_name_variants.tsv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            p = ports.get(r['port_id'])
            if p and p['wikidata_qid']:
                places.setdefault(norm(r['name_as_recorded']), {}).setdefault('port', f"{r['port_id']} {p['wikidata_qid']} {p['wd_label']}")
    return places


def main():
    places = load_places()
    paras = collections.Counter()
    issues = collections.defaultdict(set)
    leads = collections.defaultdict(collections.Counter)
    years = collections.defaultdict(set)
    example = {}
    with gzip.open(os.path.join(BUILD, 'economist_produce_paragraphs.tsv.gz'), 'rt', encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            seen = set()
            for m in NAME.finditer(r['text']):
                words = m.group(1).replace('-', ' ').split()
                while words and words[0] in STOP:
                    words = words[1:]
                while words and words[-1] in STOP:
                    words = words[:-1]
                if not words:
                    continue
                name = ' '.join(words)
                if name in seen or len(name) < 3:
                    continue
                seen.add(name)
                paras[name] += 1
                issues[name].add(r['volume_id'])
                leads[name][r['lead']] += 1
                years[name].add(r['year'])
                if name not in example:
                    i = r['text'].find(m.group(1))
                    example[name] = (r['volume_id'], r['scan_page'], r['text'][max(0, i - 60): i + 80])
    out = os.path.join(BUILD, 'economist_name_candidates.tsv')
    with open(out, 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['name', 'paragraphs', 'issues', 'years', 'top_leads', 'cust4_origin_match', 'port_match',
                    'example_volume', 'example_scan_page', 'example'])
        for name, n in paras.most_common():
            if n < 3:
                continue
            hit = places.get(norm(name), {})
            ys = sorted(years[name])
            w.writerow([name, n, len(issues[name]), f'{ys[0]}-{ys[-1]}' if len(ys) > 1 else ys[0],
                        '; '.join(f'{k} {v}' for k, v in leads[name].most_common(4)),
                        hit.get('cust4', ''), hit.get('port', ''), *example[name][:2],
                        re.sub(r'\s+', ' ', example[name][2])])
    rows = [r for r in csv.DictReader(open(out, encoding='utf-8'), delimiter='\t')]
    matched = [r for r in rows if r['cust4_origin_match'] or r['port_match']]
    print(f'{len(rows)} names printed in 3+ paragraphs; {len(matched)} match a CUST 4 origin or a port')
    print(f'paragraph-mentions covered by a match: {sum(int(r["paragraphs"]) for r in matched)} of {sum(int(r["paragraphs"]) for r in rows)}')
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
