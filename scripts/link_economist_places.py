#!/usr/bin/env python3
"""Find the curated place names in The Economist's produce-market paragraphs.

Reads build/economist/economist_produce_paragraphs.tsv.gz (parse_economist.py) and
layer2_llm/economist/curated_economist_places.tsv, and writes
build/economist/economist_paragraph_places.tsv.gz: one row per place name printed in a paragraph,
with the paragraph's issue, commodity lead and concept, the name's role (growth, shipment, market)
and its Wikidata item, and the words around it.

A row says that the name was printed in that week's report on that commodity. Usually that is a
growth or a port of shipment sold that week ("Ceylon, 3,108 bags"), but it can also be news about
the place ("advices from Ceylon of bad weather"): read the context before using a row as a
finding. Names held for a decision are written with an empty QID; not_place names are skipped.
"""
import collections
import csv
import gzip
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, 'build', 'economist')
PLACES = os.path.join(REPO, 'layer2_llm', 'economist', 'curated_economist_places.tsv')

# Words after a name that make it something else: India-rubber, Rio Tinto (a mining company).
NOT_AFTER = re.compile(r'^(?:[- ]?rubber|-RUBBER| Tinto)', re.I)


def load_places():
    with open(PLACES, encoding='utf-8') as fh:
        rows = list(csv.DictReader([l for l in fh if not l.startswith('#')], delimiter='\t'))
    return {r['name_as_printed']: r for r in rows}


def main():
    places = load_places()
    names = sorted(places, key=len, reverse=True)
    rx = re.compile(r'(?<![A-Za-z])(' + '|'.join(re.escape(n) for n in names) + r')(?![A-Za-z])')
    out_rows = []
    paras_total = 0
    paras_with = collections.Counter()
    with gzip.open(os.path.join(BUILD, 'economist_produce_paragraphs.tsv.gz'), 'rt', encoding='utf-8') as fh:
        for p in csv.DictReader(fh, delimiter='\t'):
            paras_total += 1
            text = re.sub(r'\bSt\. ', 'St ', p['text'])
            if p['kind'] == 'subhead' and p['parent'] == 'SUGAR' and p['lead'].title() in places:
                text = f"{p['lead'].title()}: {text}"        # "MAURITIUS.—4,200 bags sold": the heading is the place
            roles = set()
            for m in rx.finditer(text):
                if NOT_AFTER.match(text[m.end():m.end() + 8]):
                    continue
                pl = places[m.group(1)]
                if pl['role'] == 'not_place':
                    continue
                roles.add(pl['role'])
                out_rows.append(dict(
                    volume_id=p['volume_id'], date=p['date'], year=p['year'], para_no=p['para_no'],
                    section=p['section'], scan_page=p['scan_page'], printed_page=p['printed_page'],
                    lead=p['lead'], concept_id=p['concept_id'], pref_label=p['pref_label'],
                    name_as_printed=m.group(1), role=pl['role'], qid=pl['qid'], wd_label=pl['wd_label'], port_id=pl['port_id'],
                    relation=pl['relation'],
                    context=text[max(0, m.start() - 70): m.end() + 70].strip()))
            for r in roles:
                paras_with[r] += 1
            if roles & {'growth', 'shipment'}:
                paras_with['growth_or_shipment'] += 1
    path = os.path.join(BUILD, 'economist_paragraph_places.tsv.gz')
    with gzip.open(path, 'wt', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_rows[0]), delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(out_rows)
    roles = collections.Counter(r['role'] for r in out_rows)
    print(f'{len(out_rows)} name mentions in {paras_total} paragraphs: {dict(roles)}')
    print(f'paragraphs naming a growth or port of shipment: {paras_with["growth_or_shipment"]} '
          f'({100 * paras_with["growth_or_shipment"] / paras_total:.0f}%)')
    print(f'wrote {path}')


if __name__ == '__main__':
    main()
