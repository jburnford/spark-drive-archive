#!/usr/bin/env python3
"""Firms pilot: find the London Gazette notice behind each entry of the Economist's Gazette digest.

The Economist (Saturdays) reprints the week's Gazettes (Tuesdays and Fridays) in short form. For every
partnership and bankrupt entry, look among the Gazette notices of the right kind dated up to ten days
before the Economist's issue. Keep the notice that prints every surname of the entry (one letter of OCR
slip allowed in names of five letters or more), scored by how many of the entry's place and trade words it
also prints. Two separate OCRs of one notice: where both are found, their differences show what each
misread.

Reads build/firms/economist_digest_entries.tsv (firms_economist_digest.py) and
build/firms/lg_notices_1843_1846.jsonl.gz (firms_gazette_notices.py, run on spark).
Writes build/firms/pilot_matches.tsv: one row per digest entry, with the matched notice (issue, date, span,
source_url), its score, the number of equally good candidates, and the notice text.

Usage: python3 scripts/firms_pilot_match.py [--build build]
"""
import argparse
import collections
import csv
import datetime as dt
import gzip
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
KINDS = {'partnership_dissolved': lambda n: n['type'] == 'partnership_dissolution' or re.search(r'(?i)partner', n['text'][:600]),
         'bankrupt': lambda n: n['type'].startswith('bankruptcy_') and re.search(r'surrender\s+himself|surrender\s+themselves|surrender\s+herself', n['text'])}
NOT_SURNAME = {'and', 'co', 'company', 'son', 'sons', 'brothers', 'bros', 'jun', 'sen', 'junior', 'senior', 'de', 'la',
               'van', 'von', 'the', 'late', 'of', 'mrs', 'miss', 'mr'}
STOP = {'and', 'the', 'of', 'in', 'street', 'road', 'lane', 'late', 'now', 'county', 'city', 'dealer', 'dealers',
        'chapman', 'chapmen', 'st', 'square', 'place'}
WORD = re.compile(r"[A-Za-z][A-Za-z'’]+")


def day(s):
    return dt.datetime.strptime(s.strip(), '%d %B %Y').date()


def surnames(name):
    """The family names in a printed firm or person name: capitalised words that are not initials."""
    out = []
    for w in WORD.findall(name):
        lw = w.lower().strip("'’")
        if lw in NOT_SURNAME or len(lw) < 2:
            continue
        out.append(lw)
    return out


def near(a, b, shortest=5):
    """Same word, or one letter different (substitution, insertion or deletion) when `shortest` letters or more."""
    if a == b:
        return True
    if max(len(a), len(b)) < shortest or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b)) == 1
    s, l = (a, b) if len(a) < len(b) else (b, a)
    return any(l[:i] + l[i + 1:] == s for i in range(len(l)))


def has(word, vocab, loose=False):
    """Strict: exact, or one letter off in a name of five letters or more with the same first letter.
    Loose (second pass): one letter off anywhere in a name of four letters or more ("Rouse"/"House", "Quay"/"Quy")."""
    if word in vocab:
        return True
    if loose:
        return any(near(word, v, 4) for v in vocab if abs(len(v) - len(word)) <= 1)
    return any(near(word, v) for v in vocab if abs(len(v) - len(word)) <= 1 and v[:1] == word[:1])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--build', default=os.path.join(REPO, 'build'))
    a = ap.parse_args()
    d = os.path.join(a.build, 'firms')
    notices = [json.loads(l) for l in gzip.open(os.path.join(d, 'lg_notices_1843_1846.jsonl.gz'), 'rt', encoding='utf-8')]
    by_kind = collections.defaultdict(list)
    for n in notices:
        n['_day'] = day(n['date'])
        n['_vocab'] = {w.lower().strip("'’") for w in WORD.findall(n['text'])}
        for k, f in KINDS.items():
            if f(n):
                by_kind[k].append(n)
    rows = [r for r in csv.DictReader(open(os.path.join(d, 'economist_digest_entries.tsv'), encoding='utf-8'), delimiter='\t')
            if r['list'] in KINDS]
    cols = list(rows[0].keys()) + ['surnames', 'how', 'n_candidates', 'score', 'lg_issue', 'lg_date', 'lg_type', 'lg_start',
                                    'lg_end', 'lg_url', 'lg_text']
    stats = collections.Counter()
    with open(os.path.join(d, 'pilot_matches.tsv'), 'w', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for r in rows:
            e_day = day(r['date'])
            sn = surnames(r['name'])
            ctx = [x.lower() for x in WORD.findall(r['address'] + ' ' + r['trade']) if x.lower() not in STOP]
            best, cands, how = None, [], ''
            window = [n for n in by_kind[r['list']] if 0 <= (e_day - n['_day']).days <= 10] if sn else []
            for n in window:
                if all(has(s, n['_vocab']) for s in sn):
                    cands.append((sum(has(x, n['_vocab']) for x in ctx), n))
            how = 'strict' if cands else ''
            if not cands and ctx:                   # one surname misread in one of the two OCRs: the place and trade must agree
                for n in window:
                    exact = sum(s in n['_vocab'] for s in sn)
                    if exact >= len(sn) - 1 and all(has(s, n['_vocab'], True) for s in sn):
                        score = sum(has(x, n['_vocab']) for x in ctx)
                        if score >= max(1, (len(ctx) + 1) // 2):
                            cands.append((score, n))
                how = 'loose' if cands else ''
            if cands:
                cands.sort(key=lambda c: -c[0])
                top = cands[0][0]
                best = cands[0][1]
                tied = sum(1 for c in cands if c[0] == top)
            out = dict(r, surnames=' '.join(sn), how=how, n_candidates=len(cands))
            if best:
                out.update(score=f'{top}/{len(ctx)}', lg_issue=best['issue'], lg_date=best['date'], lg_type=best['type'],
                           lg_start=best['start'], lg_end=best['end'], lg_url=best['source_url'],
                           lg_text=re.sub(r'\s+', ' ', best['text'])[:900])
                out['n_candidates'] = f'{len(cands)} ({tied} tied)'
            w.writerow(out)
            stats[(r['list'], r['london'] != 'no', how or 'none')] += 1
    for k in sorted(stats):
        print(k, stats[k])


if __name__ == '__main__':
    main()
