#!/usr/bin/env python3
"""Combine ocr_13 with the growing Colab Chandra run into one ocr_13-style root (manifest/ + text/).

Re-runnable: fetches what has landed on spark, takes items whose _validation.tsv row is PASS, and rewrites
the combined manifest. ocr_13 rows keep their text where it is (absolute text_path).

  python3 colab_to_ocr_root.py            # build ./ocr_plus
"""
import csv, datetime, glob, gzip, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OCR13 = os.path.join(HERE, 'ocr13')
RAW = '/mnt/data/jic823/tropical_cited/ocr/colab'   # read only; filled hourly by sync_colab_ocr.py
OUT = os.path.join(HERE, 'ocr_plus')
LAST_YEAR = 1931     # the public site runs to the end of 1931 (Jim Clifford, 2 January 2027): 1932 enters the US public domain in 2028

with open(os.path.join(OCR13, 'manifest', 'volumes.tsv'), encoding='utf-8') as fh:
    rd = csv.DictReader(fh, delimiter='\t')
    cols = rd.fieldnames
    rows = list(rd)
rows = [r for r in rows if int(r['volume_id'][:4]) <= LAST_YEAR]
for r in rows:
    r['text_path'] = os.path.join(OCR13, r['text_path'])
have = {r['volume_id'] for r in rows}

passed = set()
vt = os.path.join(RAW, '_validation.tsv')
if os.path.exists(vt):
    for line in open(vt, encoding='utf-8'):
        f = line.rstrip('\n').split('\t')
        if len(f) > 1 and f[0] == 'PASS':
            passed.add(f[1])
config = open(os.path.join(RAW, 'RUN_CONFIG'), encoding='utf-8').read().strip()

def nice(d):
    for fmt, out in (('%Y-%m-%d', '{d.day} {d:%B %Y}'), ('%Y-%m', '{d:%B %Y}')):
        try:
            return out.format(d=datetime.datetime.strptime(d, fmt))
        except ValueError:
            pass
    return d

added, waiting, later = 0, [], 0
for d in sorted(glob.glob(os.path.join(RAW, '*_sim_economist_*'))):
    vid = os.path.basename(d)
    if int(vid[:4]) > LAST_YEAR:
        later += 1; continue
    md = os.path.join(d, vid, vid + '.md')
    if vid in have or not os.path.exists(md):
        continue
    if vid not in passed:
        waiting.append(vid); continue
    ia = vid.split('_', 1)[1]
    meta = json.load(open(os.path.join(RAW, '_ia_meta', ia + '.json'), encoding='utf-8'))
    pages = json.load(open(os.path.join(d, vid, vid + '_metadata.json'), encoding='utf-8'))['num_pages']
    text = open(md, encoding='utf-8').read()
    decade = vid[:3] + '0s'
    rel = os.path.join('text', decade, vid, vid + '.md.gz')
    os.makedirs(os.path.join(OUT, os.path.dirname(rel)), exist_ok=True)
    with gzip.open(os.path.join(OUT, rel), 'wt', encoding='utf-8') as fo:
        fo.write(text)
    date = meta.get('date', '')
    rows.append(dict(volume_id=vid, ia_identifier=ia, publication='The Economist',
                     title=re.sub(r'\s+', ' ', meta.get('title', '')).strip(), volume=meta.get('volume', ''),
                     date=nice(date), date_note='', year=vid[:4], pages=pages, md_bytes=len(text.encode()),
                     near_empty_pages=0, contributor='Internet Archive', ocr_engine='Chandra 2 (datalab-to/chandra-ocr-2)',
                     ocr_config=config, ocr_date='', licence='CC0-1.0',
                     source_url=f'https://archive.org/details/{ia}', text_path=os.path.join(OUT, rel)))
    added += 1

os.makedirs(os.path.join(OUT, 'manifest'), exist_ok=True)
rows.sort(key=lambda r: r['volume_id'])
with open(os.path.join(OUT, 'manifest', 'volumes.tsv'), 'w', encoding='utf-8', newline='') as fh:
    w = csv.DictWriter(fh, cols, delimiter='\t', lineterminator='\n')
    w.writeheader(); w.writerows(rows)
print(f'{len(rows)} volumes ({added} from Colab); not yet validated: {len(waiting)}; after {LAST_YEAR}, kept off the site: {later}')
