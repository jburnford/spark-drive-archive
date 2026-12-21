#!/usr/bin/env python3
"""Firms pilot: the people named in matched partnership and bankruptcy notices, London only.

For each digest entry matched to its London Gazette notice (firms_pilot_match.py), take the people from the
Gazette's fuller text: the partners after "between us the undersigned," (or "between"), the bankrupts after
"issued forth against". The Gazette prints full forenames where the Economist gives initials. London is
decided by the Gazette's own words (city of London, Westminster, Southwark, Middlesex, Surrey with a street),
not by the digest's address, which leaves the town out.

One row per person and notice: name as the Gazette prints it, role (partner or bankrupt), the firm and
trade as the digest prints them, the Gazette's address phrase, the event and its date, and both sources.
Wikidata columns are filled by firms_ground_persons.py.

Writes build/firms/pilot_persons.tsv.

Usage: python3 scripts/firms_pilot_persons.py [--build build]
"""
import argparse
import csv
import hashlib
import os
import re
import sys

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LONDON = re.compile(r'city of London|London(?![-\s]?(?:street|road|lane|place|terrace))|city of Westminster|Southwark|county of Middlesex|county of Surrey')  # not London-street, Reading
OPEN = {'partnership_dissolved': re.compile(r'(?:undersigned|between us|between)[,;:]?\s+(?!us\b|the\b)'),
        'bankrupt': re.compile(r'issued forth against,?\s+')}
END = re.compile(r',?\s+(?:of|as|carrying|in|at|under|trading|lately|late|both|all|who|was|were|have|has|heretofore|'
                 r'formerly|now|residing|surviving|do|did|is|are|in the|the said)\b|[;:(]')
NAME = re.compile(r"^(?:[A-Z][a-z'’]+\.?|[A-Z]\.|Wm\.|Jas\.|Thos\.|Chas\.|Geo\.)"
                  r"(?:\s+(?:[A-Z][A-Za-z'’-]+|[A-Z]\.|de|la|van|von|Mac|the younger|the elder|junior|senior))+$")
ADDRESS = re.compile(r'\b(?:of|at|in)\s+((?:No[s]?\.\s*)?[^;]{0,160}?(?:city of London|London|Westminster|Southwark|'
                     r'county of Middlesex|county of Surrey))')


def people(kind, text):
    t = re.sub(r'\*', '', text)
    m = OPEN[kind].search(t)
    if not m:
        return [], ''
    rest = t[m.end():m.end() + 400]
    e = END.search(rest)
    span = rest[:e.start()] if e else rest
    tail = rest[e.start():] if e else ''
    am = ADDRESS.search(tail[:260])                     # the address follows the names ("..., of No. 3, Cross-lane, ...")
    address = am.group(1).strip() if am else ''
    out = []
    for p in re.split(r',\s*(?:and\s+)?|\s+and\s+', span):
        p = re.sub(r'\s+', ' ', p).strip(' ,.')
        p = re.sub(r'^(?:Mr\.?|Mrs\.?|Messrs\.?)\s+', '', p)
        if NAME.match(p) and not re.search(r'\b(?:Company|Co|Street|Lane|Road)\b', p):
            out.append(p)
    return out, address


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--build', default=os.path.join(REPO, 'build'))
    a = ap.parse_args()
    d = os.path.join(a.build, 'firms')
    cols = ['person_row', 'name', 'role', 'firm_printed', 'trade_printed', 'lg_address', 'event', 'lg_date', 'lg_issue',
            'lg_url', 'econ_date', 'econ_entry', 'econ_raw', 'wd_qid', 'wd_label', 'wd_description', 'wd_check']
    n = skipped = 0
    with open(os.path.join(d, 'pilot_matches.tsv'), encoding='utf-8') as fh, \
            open(os.path.join(d, 'pilot_persons.tsv'), 'w', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for r in csv.DictReader(fh, delimiter='\t'):
            if not r['how'] or not LONDON.search(r['lg_text']):
                continue
            ps, address = people(r['list'], r['lg_text'])
            if not ps:
                skipped += 1
                continue
            for p in ps:
                n += 1
                key = f"{r['lg_issue']}|{r['lg_start']}|{p}"
                w.writerow({'person_row': 'pr_' + hashlib.sha1(key.encode()).hexdigest()[:10], 'name': p,
                            'role': 'partner' if r['list'] == 'partnership_dissolved' else 'bankrupt',
                            'firm_printed': r['name'], 'trade_printed': r['trade'],
                            'lg_address': address,
                            'event': 'partnership dissolved' if r['list'] == 'partnership_dissolved' else 'fiat in bankruptcy',
                            'lg_date': r['lg_date'], 'lg_issue': r['lg_issue'], 'lg_url': r['lg_url'],
                            'econ_date': r['date'], 'econ_entry': r['entry_id'], 'econ_raw': r['raw'][:200]})
    print(f'{n} person rows; {skipped} London notices with no names read')


if __name__ == '__main__':
    main()
