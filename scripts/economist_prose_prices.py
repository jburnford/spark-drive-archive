#!/usr/bin/env python3
"""Weekly prices quoted in the prose of The Economist's market reports, for a few standard goods (a trial).

    python3 scripts/economist_prose_prices.py

Reads build/economist/economist_produce_paragraphs.tsv.gz and writes layer2_llm/economist/economist_prose_prices.tsv: per
good and issue, the first price or range printed with the standard quality, in pence, with the words it was read from.

The figures are Chandra's, unchecked. `flag` says which to leave out or send to a second reading:
  outlier    more than TOLERANCE away from the median of the weeks around it (WINDOW each side)
  few_near   too few quotations near it to judge
  (blank)    agrees with its neighbours: which shows it is not a gross misreading, not that every digit is right
A price is one quotation in a market report, not an average for the week.
"""
import collections
import csv
import datetime
import gzip
import os
import re
import statistics

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, 'build', 'economist', 'economist_produce_paragraphs.tsv.gz')
OUT = os.path.join(REPO, 'layer2_llm', 'economist', 'economist_prose_prices.tsv')
WINDOW, NEAR_DAYS, TOLERANCE = 5, 90, 0.20
F = r'(?: ?(\d{1,2})?[ -]?([½¼¾]|[1357]/[248])?d)?'
PRICE = re.compile(r'(?<![\d/£,])(\d{1,3})s' + F + r'(?: (?:to|@|and) (\d{1,3})s' + F + r')?')
FRAC = {'½': .5, '¼': .25, '¾': .75, '1/2': .5, '1/4': .25, '3/4': .75, '1/8': .125, '3/8': .375, '5/8': .625, '7/8': .875}
# series: leads, words that must open the quotation, unit, plausible range in shillings, words that spoil it
SERIES = {
    'Scotch pig iron': (('METALS',), r'Scotch (?:pig(?: iron)?|iron)', 'per ton', (30, 160), r'charter|stock|ship'),
    'Spirits of turpentine, American': (('TURPENTINE', 'SPIRITS TURPENTINE', 'SPIRITS OF TURPENTINE', 'OILS'),
                                        r'(?:American spirits?|[Ss]pirits(?: of turpentine| turpentine)?[^.;]{0,40}American|American)', 'per cwt', (18, 160),
                                        r'brl|barrel|rough|petroleum|refined|rosin|gall'),
    'Tallow, Petersburg yellow candle': (('TALLOW',), r'(?:Petersburg|P\.? ?Y\.? ?C|[Yy]ellow [Cc]andle|Y\.? ?C\.?)', 'per cwt', (30, 80), r'Australian|town'),
    'Linseed, Calcutta': (('LINSEED',), r'Calcutta', 'per quarter', (28, 90), r'cake|oil'),
}


def pence(s, d, f):
    return int(s) * 12 + int(d or 0) + FRAC.get(f, 0)


def main():
    rows = collections.defaultdict(dict)
    with gzip.open(SRC, 'rt', encoding='utf-8') as fh:
        for p in csv.DictReader(fh, delimiter='\t'):
            for name, (leads, words, unit, (lo, hi), spoil) in SERIES.items():
                if p['lead'] not in leads or p['volume_id'] in rows[name]:
                    continue
                for m in re.finditer(words, p['text']):
                    span = p['text'][m.end(): m.end() + 110]
                    span = re.split(r'(?<!cwt)(?<!viz)\. (?=[A-Z])', span)[0]
                    q = PRICE.search(span)
                    if not q or re.search(spoil, span[:q.start()]):
                        continue
                    a = pence(*q.group(1, 2, 3))
                    b = pence(*q.group(4, 5, 6)) if q.group(4) else a
                    if not (lo * 12 <= a <= hi * 12) or not (a <= b <= a * 1.25):
                        continue
                    day = datetime.datetime.strptime(p['date'], '%d %B %Y').date()
                    rows[name][p['volume_id']] = [name, day, p['volume_id'], p['scan_page'], unit, a, b,
                                                  re.sub(r'\s+', ' ', p['text'][m.start(): m.end() + q.end()])]
                    break
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write('series\tdate\tvolume_id\tscan_page\tunit\tlow_pence\thigh_pence\tflag\tas_printed\n')
        for name in SERIES:
            s = sorted(rows[name].values(), key=lambda r: r[1])
            mid = [(r[5] + r[6]) / 2 for r in s]
            flags = collections.Counter()
            for i, r in enumerate(s):
                near = [mid[j] for j in range(max(0, i - WINDOW), min(len(s), i + WINDOW + 1))
                        if j != i and abs((s[j][1] - r[1]).days) <= NEAR_DAYS]
                flag = 'few_near' if len(near) < 4 else 'outlier' if abs(mid[i] / statistics.median(near) - 1) > TOLERANCE else ''
                flags[flag or 'agrees'] += 1
                fh.write('\t'.join(map(str, [r[0], r[1], r[2], r[3], r[4], f'{r[5]:g}', f'{r[6]:g}', flag, r[7]])) + '\n')
            print(name, len(s), 'issues', s[0][1].year, s[-1][1].year, dict(flags))


if __name__ == '__main__':
    main()
