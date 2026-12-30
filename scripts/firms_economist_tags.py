#!/usr/bin/env python3
"""Link each partnership entry of the Economist's Gazette digest to its Gazette notice, and so to a firm.

The pilot (firms_pilot_match.py) matched entries to the Gazette notices of 1843-46 only. This runs over every
digest entry the Economist parse has (it grows with the Colab run), against all the partnership records
(firms_gazette_partnerships.py), with the pilot's rules: the notice is dated 0-10 days before the Economist's
issue and prints every surname of the entry (one letter of OCR slip allowed in names of five letters or more);
failing that, all but one surname exactly and the place and trade agree. An entry with two equally good notices
is left unlinked.

Reads build/firms/economist_digest_entries.tsv, lg_partnership_records.tsv.gz and firm_notices.tsv.gz.
Writes build/firms/economist_firm_tags.tsv: volume_id, art_no, entry_id, date, name, notice_id, firm_id, how.

Usage: python3 scripts/firms_economist_tags.py
"""
import collections
import csv
import datetime as dt
import gzip
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from firms_pilot_match import STOP, WORD, day, has, surnames  # noqa: E402

REPO = os.path.dirname(HERE)
D = os.path.join(REPO, 'build', 'firms')
csv.field_size_limit(sys.maxsize)


def main():
    entries = [r for r in csv.DictReader(open(os.path.join(D, 'economist_digest_entries.tsv'), encoding='utf-8'),
                                         delimiter='\t') if r['list'] == 'partnership_dissolved']
    years = {int(r['date'][-4:]) for r in entries}
    by_day = collections.defaultdict(list)
    with gzip.open(os.path.join(D, 'lg_partnership_records.tsv.gz'), 'rt', encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            if int(r['year']) not in years and int(r['year']) - 1 not in years:
                continue
            try:
                dd = day(r['date'])
            except ValueError:
                continue
            by_day[dd].append((r['notice_id'], {w.lower().strip("'’") for w in WORD.findall(r['text'])}))
    firm = {}
    with gzip.open(os.path.join(D, 'firm_notices.tsv.gz'), 'rt', encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            firm[r['notice_id']] = r['firm_id']
    stats = collections.Counter()
    with open(os.path.join(D, 'economist_firm_tags.tsv'), 'w', encoding='utf-8', newline='') as fo:
        w = csv.writer(fo, delimiter='\t', lineterminator='\n')
        w.writerow(['volume_id', 'art_no', 'entry_id', 'date', 'name', 'notice_id', 'firm_id', 'how'])
        for e in entries:
            e_day = day(e['date'])
            sn = surnames(e['name'])
            ctx = [x.lower() for x in WORD.findall(e['address'] + ' ' + e['trade']) if x.lower() not in STOP]
            window = [n for k in range(0, 11) for n in by_day.get(e_day - dt.timedelta(days=k), [])] if sn else []
            cands = [(sum(has(x, v) for x in ctx), nid) for nid, v in window if all(has(s, v) for s in sn)]
            how = 'strict' if cands else ''
            if not cands and ctx:
                for nid, v in window:
                    if sum(s in v for s in sn) >= len(sn) - 1 and all(has(s, v, True) for s in sn):
                        score = sum(has(x, v) for x in ctx)
                        if score >= max(1, (len(ctx) + 1) // 2):
                            cands.append((score, nid))
                how = 'loose' if cands else ''
            nid = fid = ''
            if cands:
                cands.sort(key=lambda c: -c[0])
                top = [c for c in cands if c[0] == cands[0][0]]
                # equally good notices of one firm (a notice and its reprint) are not a tie
                if len({firm.get(c[1]) for c in top}) == 1:
                    nid = top[0][1]
                    fid = firm.get(nid, '')
                else:
                    how = 'tied'
            stats[how or 'none'] += 1
            w.writerow([e['volume_id'], e['art_no'], e['entry_id'], e['date'], e['name'], nid, fid, how])
    print(len(entries), 'partnership entries:', dict(stats))


if __name__ == '__main__':
    main()
