#!/usr/bin/env python3
"""List the scan pages of The Economist that hold tables of commodity prices, for a second reading from the scans.

Chandra's text of these tables is not checked: a digit can be misread or a row can slip. This list says where the tables
are, so that a model reading the page image (Gemini Neon) can be given those pages and no others.

    python3 scripts/economist_price_tables.py --ocr-root /path/to/ocr_13

Writes layer2_llm/economist/economist_price_pages.tsv, one row per scan page:
  table    price_current   the weekly Price Current of the London markets (Ashes, Cocoa, Coffee ... Wool)
           shipping_stocks the weekly comparison of imports, deliveries and stocks (some issues print it beside)
  chandra  whether the OCR has the page's figures; on many pages of the 1860s to 1890s it left the table out
  goods    how many of the Price Current's goods the page prints; score_basis: how it was recognised
A page is price_current when it prints at least MIN_GOODS of the goods and is dense in figures, or carries the table's
heading. Issues for which none was found are listed in the run's report.
"""
import argparse
import collections
import csv
import gzip
import multiprocessing
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'layer2_llm', 'economist', 'economist_price_pages.tsv')
PAGE = re.compile(r'^(\d+)-{20,}\s*$')
GOODS = ('ashes|cocoa|coffee|cotton|cochineal|turmeric|gambier|cutch|logwood|fustic|currants|figs|raisins|oranges|flax|hemp|jute|'
         'hides|indigo|leather|copper|iron|lead|spelter|tin plates|molasses|linseed|rape|olive|palm|butter|bacon|lard|pork|beef|'
         'cheese|rice|sago|saltpetre|clover|silk|pepper|pimento|cinnamon|cassia|cloves|ginger|nutmegs|mace|rum|brandy|geneva|'
         'sugar|tallow|tar|tea|timber|deals|staves|tobacco|turpentine|wool|shellac|safflower|sumac|shumac')
GOOD = re.compile(r'(?<![A-Za-z])(' + GOODS + r')(?![A-Za-z])', re.I)
HEAD = re.compile(r"^(?!.*Bankers)(?!.*Stock Market).{0,40}(COMMERCIAL TIMES.{0,12}WEEKLY PRICE CURRENT|WEEKLY PRICE CURRENT)", re.I)
STOCKS = re.compile(r'COMPARATIVE STATEMENT OF IMPORTS|imports?, (exports|deliveries).{0,40}stocks', re.I)
FIGS = re.compile(r'\d+')
MIN_GOODS = 22
MIN_FIGURES = 330


def pages(path):
    n, buf = 0, []
    with gzip.open(path, 'rt', encoding='utf-8') as fh:
        for l in fh:
            m = PAGE.match(l.strip())
            if m:
                yield n, buf
                n, buf = int(m.group(1)), []
            else:
                buf.append(l)
    yield n, buf


def scan(job):
    v, path = job
    found = []
    for n, buf in pages(path):
        text = ''.join(buf)
        figs = len(FIGS.findall(text))
        head = any('PRICE CURRENT' in l.upper() and '<td>' not in l and HEAD.search(l[:200]) for l in buf)
        if not head and figs < MIN_FIGURES:
            continue                                         # most pages: nothing to look for
        figs = len(FIGS.findall(re.sub(r'(col|row)span="\d+"', '', text)))
        goods = len({g.lower() for g in GOOD.findall(text)})
        if goods >= MIN_GOODS and figs >= MIN_FIGURES and figs * 9 > len(re.findall(r'[A-Za-z]{3,}', text)) * 5:
            found.append((n, 'price_current', goods, figs, 'heading and goods' if head else 'goods'))
        elif head and n > 3 and goods >= 8:
            found.append((n, 'price_current', goods, figs, 'heading'))
        elif goods >= 8 and STOCKS.search(text) and figs >= MIN_FIGURES:
            found.append((n, 'shipping_stocks', goods, figs, 'heading'))
    if any(t == 'price_current' and b != 'goods' for _, t, _, _, b in found):      # the heading settles which page it is
        found = [f for f in found if f[4] != 'goods']
    return v, found


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ocr-root', required=True)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--every', type=int, default=1, help='read one issue in N (for a trial)')
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    with open(os.path.join(a.ocr_root, 'manifest', 'volumes.tsv'), encoding='utf-8') as fh:
        vols = [v for v in csv.DictReader(fh, delimiter='\t')
                if not re.search('supplement|_index|preliminary', v['volume_id'])][::a.every]
    with multiprocessing.Pool(a.jobs) as pool:
        res = pool.map(scan, [(v, os.path.join(a.ocr_root, v['text_path'])) for v in vols], chunksize=10)
    by, none = collections.defaultdict(collections.Counter), []
    for v, found in res:
        dec = v['year'][:3] + '0s'
        by[dec]['issues'] += 1
        got = {t for _, t, *_ in found}
        for t in got:
            by[dec][t] += 1
        by[dec]['issues with figures read'] += any(t == 'price_current' and f >= MIN_FIGURES for _, t, _, f, _ in found)
        by[dec]['price pages'] += sum(t == 'price_current' for _, t, *_ in found)
        if 'price_current' not in got:
            none.append(v['volume_id'])
    for d, c in sorted(by.items()):
        print(d, dict(c))
    print(len(none), 'issues with no Price Current found, e.g.', none[::max(1, len(none) // 12)])
    if a.dry_run:
        for v, f in res[::max(1, len(res) // 25)]:
            print(v['volume_id'], v['pages'], f)
        return
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write('volume_id\tdate\tyear\tscan_page\ttable\tgoods\tfigures\tscore_basis\tchandra\tsource_url\n')
        for v, found in res:
            for n, t, g, f, b in found:
                fh.write(f"{v['volume_id']}\t{v['date']}\t{v['year']}\t{n}\t{t}\t{g}\t{f}\t{b}\t{'figures read' if f >= MIN_FIGURES else 'few or no figures'}\t{v['source_url']}\n")
    print('wrote', OUT)


if __name__ == '__main__':
    main()
