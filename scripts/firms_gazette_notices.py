#!/usr/bin/env python3
"""Pull the London Gazette's partnership, bankruptcy and insolvency notices for a span of dates (runs on spark).

Reads ocr_11 (manifest/issues.tsv and text/<decade>/<stem>/<stem>.md.gz), splits each issue into notices and
types them with The_London_Gazette's step-0 segmenter and classifier (kg/step0/segment.py, classify.py, copied
beside this run with --step0), and keeps the notice families that name traders: partnership dissolutions,
every bankruptcy stage, insolvent debtors, and any other notice that
names a partnership in its opening (the classifier misses "hereby mutually agree to dissolve", "will expire"). Each notice keeps its issue, date and character span in the issue
text, so it can be cited by issue and found on its page (source_url).

Writes one JSON line per notice: issue, volume_id, date, type, start, end, text, source_url.

Usage (on spark):
  python3 -I firms_gazette_notices.py --ocr11 /mnt/data/jic823/ocr_releases/ocr_11 --step0 <dir> \
      --from 1843-08-01 --to 1846-05-01 --out notices.jsonl.gz
"""
import argparse
import csv
import datetime as dt
import gzip
import json
import os
import re
import sys
from multiprocessing import Pool

KEEP = ('partnership_dissolution', 'bankruptcy_', 'insolvent')
PARTNER = re.compile(r'(?i)partner|co-?partner')    # notices the classifier types otherwise ("hereby mutually agree to dissolve")
STEP0 = None


def day(s):
    return dt.datetime.strptime(s.strip(), '%d %B %Y').date()


ONLY_PARTNER = False


def work(row):
    sys.path.insert(0, STEP0)
    from segment import segment
    from classify import classify_issue
    with gzip.open(os.path.join(OCR11, row['text_path']), 'rt', encoding='utf-8', errors='replace') as fh:
        md = fh.read()
    ns = segment(md, int(row['issue']))
    out = []
    for n, (typ, _fam) in zip(ns, classify_issue(ns, int(row['year']))):
        partner = bool(PARTNER.search(n.text[:600]))
        if n.kind == 'notice' and (partner if ONLY_PARTNER else (typ.startswith(KEEP) or partner)):
            out.append({'issue': int(row['issue']), 'volume_id': row['volume_id'], 'date': row['date'], 'type': typ,
                        'start': n.start, 'end': n.end, 'section': n.section, 'text': n.text,
                        'source_url': row['source_url']})
    return out


def init(step0, ocr11, only_partner):
    global STEP0, OCR11, ONLY_PARTNER
    STEP0, OCR11, ONLY_PARTNER = step0, ocr11, only_partner


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ocr11', required=True)
    ap.add_argument('--step0', required=True, help='folder holding segment.py and classify.py')
    ap.add_argument('--from', dest='a', required=True)
    ap.add_argument('--to', dest='b', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--workers', type=int, default=8)
    ap.add_argument('--partnerships', action='store_true', help='keep only notices naming a partnership in their opening')
    a = ap.parse_args()
    lo, hi = dt.date.fromisoformat(a.a), dt.date.fromisoformat(a.b)
    with open(os.path.join(a.ocr11, 'manifest', 'issues.tsv'), encoding='utf-8') as fh:
        rows = [r for r in csv.DictReader(fh, delimiter='\t') if lo <= day(r['date']) < hi]
    n = 0
    with Pool(a.workers, initializer=init, initargs=(os.path.abspath(a.step0), a.ocr11, a.partnerships)) as pool, \
            gzip.open(a.out, 'wt', encoding='utf-8') as fo:
        for notices in pool.imap_unordered(work, rows, chunksize=4):
            for x in notices:
                fo.write(json.dumps(x, ensure_ascii=False) + '\n')
                n += 1
    print(f'{len(rows)} issues, {n} notices -> {a.out}')


if __name__ == '__main__':
    main()
