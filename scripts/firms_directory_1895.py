#!/usr/bin/env python3
"""Link the Gazette's London firms to their entries in the Post Office London Directory, 1895.

The directory's Commercial part lists a firm once, by its style, with its trades and addresses:
  Knight John & Sons, hard & soft soap makers, candle makers, ... Silvertown, Victoria docks E;
  city office, 17 Billiter st E C ...
A Gazette firm (built by firms_link_notices.py from partnership notices) is linked to an entry when

  style   the entry's name has the same words as one of the firm's styles, in any order
          ("Knight John & Sons" = "John Knight and Sons"; "Limited" and "(The)" ignored; son = sons,
          company = co.; a style with one surname, "Buckler & Co.", needs a shared street), and
  check   the entry and the firm share a street, or their trades share a word beyond "maker", "merchant" and
          the like. A style of three or more words that is printed once in the directory and is one firm's
          alone in the Gazette is linked on the style alone, marked so.

Two trades with no word in common and no shared street refuse the link. When several entries fit a firm equally
well, none is linked. Firms whose last notice is before 1860 are left out: few would still trade in 1895.

The entry's name, streets and trades are read from its printed text (`entry_text`), because the parsed `name`
splits firm names with several surnames wrongly ("Burton | Yeates & Hart, solicitors").

The directory scans are CC BY-NC (University of Leicester), so the entries stay in build/ and out of the
repository; the link table carries the part and page so that each fact can be cited.

Usage: python3 scripts/firms_directory_1895.py [--dir /home/jic823/oe_sources/london_directories/parsed]
Writes build/firms/firm_directory_links.tsv and build/firms/firm_directory_queue.tsv.
"""
import argparse
import collections
import csv
import gzip
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from firms_link_notices import street_key, trade_tokens, TRADE_HEADS  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'build', 'firms')
csv.field_size_limit(10 ** 9)

CONNECT = {'&', 'and', 'de', 'van', 'von', 'la', 'le', 'du', 'da', 'del', 'der', 'den', 'ten', 'mac'}
DROP = {'and', '&', 'the', 'lim', 'limited', 'ltd', 'mrs', 'miss', 'jun', 'sen', 'junior',
        'senior', 'the younger', 'messrs'}
ENDING = re.compile(r"(?i)^(?:co\.?|company|sons?|bros\.?|brothers|lim\.?|limited|ltd\.?|\(the\)),?$")
ABBREV = [(r"\bmanuf(?:ac)?(?:tu)?r?s?\b\.?", 'manufacturers'), (r"\bmakrs?\b\.?", 'makers'),
          (r"\bmerchts?\b\.?", 'merchants'), (r"\bmers\b\.?", 'merchants'), (r"\bwhol\b\.?", 'wholesale'),
          (r"\bagts?\b\.?", 'agents'), (r"\bdlrs?\b\.?", 'dealers'), (r"\bwarehousemn\b\.?", 'warehousemen')]
STREET_ABBREV = [(r"\brd\b\.?", 'road'), (r"\bst\b\.?(?=\s*(?:[,;&]|$|[A-Z]{1,2}\b|E C|W C|N W|S E|S W))", 'street'),
                 (r"\bsq\b\.?", 'square'), (r"\bter\b\.?", 'terrace'), (r"\bpl\b\.?", 'place'),
                 (r"\bgdns\b\.?", 'gardens'), (r"\bGt\b\.?", 'Great'), (r"\bUpr\b\.?", 'Upper'),
                 (r"\bLr\b\.?", 'Lower'), (r"\bla\b\.(?=\s*[,;&]|\s*$)", 'lane'), (r"\bbldgs\b\.?", 'buildings'),
                 (r"\bct\b\.?", 'court'), (r"\byd\b\.?", 'yard')]


def norm_word(w):
    w = w.lower().strip(".,;:()'’")
    w = w.replace("’", "'")
    if w in ('co', 'company', 'coy'):
        return 'co'
    if w in ('son', 'sons'):
        return 'son'
    if w in ('bros', 'brothers', 'brother'):
        return 'brothers'
    return w


MARKERS = {'co', 'son', 'brothers'}


def bag(name):
    """The words of a firm's name, in no order, without the endings that vary between printings."""
    name = name.replace("M'", 'Mac').replace('Mc', 'Mac')
    ws = [norm_word(w) for w in re.split(r"[\s,]+", name)]
    return frozenset(w for w in ws if w and w not in DROP and re.fullmatch(r"[a-z'\-]+", w))


def entry_name(text):
    """The printed name: capitalised words from the start, to the first lower-case word, figure, or the comma
    after a firm ending ("Knight John & Sons, hard & soft soap makers")."""
    out = []
    for w in text.split():
        bare = w.rstrip(',;')
        if re.match(r"\d", bare):
            break
        if not (bare[:1].isupper() or bare[:1] in '(&' or bare.lower() in CONNECT):
            break
        out.append(bare)
        if w.endswith((',', ';')) and ENDING.match(bare):
            break
    return ' '.join(out)


def expand(s, table):
    for a, b in table:
        s = re.sub(a, b, s)
    return s


def entry_streets(text):
    t = expand(text, STREET_ABBREV)
    keys = set()
    for seg in re.split(r"[;,&]|—", t):
        k = street_key(seg)
        if k:
            keys.add(k)
    return keys


def entry_trade(text, name):
    rest = text[len(name):]
    rest = re.split(r"—\s*T\s*[AN]\b", rest)[0]
    rest = re.split(r"\d", rest)[0]            # trades come before the first house number
    return trade_tokens(expand(rest.lower(), ABBREV)) - {'street', 'road', 'lane', 'office', 'city', 'works'}


def gazette_trade(trades):
    toks = set()
    for t in trades.split(' | '):
        toks |= trade_tokens(re.sub(r"\s*\(\d{4}(?:–\d{4})?\)$", '', t))
    return toks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', default=os.path.join(os.environ.get('OE_SOURCES', '/home/jic823/oe_sources'), 'london_directories/parsed'))
    a = ap.parse_args()

    # directory entries
    ents = []
    for r in csv.DictReader(open(os.path.join(a.dir, 'po_london_1895_commercial.tsv'), encoding='utf-8'),
                            delimiter='\t'):
        if r['kind'] != 'entry' or r['flag'] == 'front_matter':
            continue
        name = entry_name(r['entry_text'])
        b = bag(name)
        if len(b) < 2:
            continue
        ents.append({'row_id': r['row_id'], 'page': r['printed_page'], 'name': name, 'bag': b,
                     'streets': entry_streets(r['entry_text'][len(name):]),
                     'trade': entry_trade(r['entry_text'], name), 'text': r['entry_text']})
    by_bag = collections.defaultdict(list)
    for i, e in enumerate(ents):
        by_bag[e['bag']].append(i)
    print(f'{len(ents)} directory entries with a name of two or more words; {len(by_bag)} distinct names')

    # Gazette firms
    firms = []
    for r in csv.DictReader(gzip.open(os.path.join(OUT, 'firms.tsv.gz'), 'rt', encoding='utf-8'), delimiter='\t'):
        if r['london'] != 'yes' or int(r['last_year']) < 1860:
            continue
        styles = [re.sub(r"\s*\(\d{4}(?:–\d{4})?\)$", '', s) for s in r['styles'].split(' | ') if s]
        bags = {bag(s) for s in styles} - {frozenset()}
        bags = {b for b in bags if len(b) >= 2}   # one surname + "& Co." is allowed, but needs a shared street
        if not bags:
            continue
        streets = {re.sub(r"\s*\(\d{4}(?:–\d{4})?\)$", '', s) for s in r['streets'].split(' | ') if s}
        firms.append({'firm_id': r['firm_id'], 'bags': bags, 'streets': streets, 'trade': gazette_trade(r['trades']),
                      'years': f"{r['first_year']}–{r['last_year']}", 'n': r['n_notices'],
                      'style': styles[-1] if styles else ''})
    gaz_bag_n = collections.Counter(b for f in firms for b in f['bags'])
    print(f'{len(firms)} London Gazette firms with a style, last notice 1860 or later')

    links, queue = [], []
    for f in firms:
        scored = []
        for b in f['bags']:
            for i in by_bag.get(b, []):
                e = ents[i]
                ev, score = [], 0
                st = f['streets'] & e['streets']
                if st:
                    score += 2
                    ev.append('street ' + sorted(st)[0])
                shared = (f['trade'] & e['trade']) - TRADE_HEADS
                if shared:
                    score += 1
                    ev.append('trade ' + ', '.join(sorted(shared)[:3]))
                sa, sb = f['trade'] - TRADE_HEADS, e['trade'] - TRADE_HEADS
                conflict = bool(sa and sb and not (sa & sb))
                if len(b - MARKERS) < 2 and not st:
                    continue                      # "Buckler & Co.", "Smith & Sons": only with a shared street
                if conflict and not st:
                    queue.append((f, e, 'same style, different trades'))
                    continue
                if not score:
                    if len(b - MARKERS) >= 2 and len(b) >= 3 and len(by_bag[b]) == 1 and gaz_bag_n[b] == 1:
                        ev.append('style printed once in both')
                        score = 0.5
                    else:
                        queue.append((f, e, 'same style, nothing else shared'))
                        continue
                scored.append((score, i, '; '.join(ev)))
        if not scored:
            continue
        scored.sort(key=lambda x: -x[0])
        best = [s for s in scored if s[0] == scored[0][0]]
        if len({ents[i]['bag'] for _, i, _ in best}) == 1 and len({ents[i]['row_id'] for _, i, _ in best}) > 1 \
                and len(best) > 1:
            for _, i, _ in best:
                queue.append((f, ents[i], 'tied: several entries fit equally'))
            continue
        s, i, ev = best[0]
        e = ents[i]
        rule = 'style+street' if 'street' in ev else ('style+trade' if 'trade' in ev else 'style_unique')
        links.append({'firm_id': f['firm_id'], 'row_id': e['row_id'], 'part': 'Commercial', 'printed_page': e['page'],
                      'rule': rule, 'evidence': ev, 'firm_style': f['style'], 'firm_years': f['years'],
                      'entry_name': e['name'], 'entry_text': e['text']})

    cols = ['firm_id', 'row_id', 'part', 'printed_page', 'rule', 'evidence', 'firm_style', 'firm_years', 'entry_name',
            'entry_text']
    with open(os.path.join(OUT, 'firm_directory_links.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.DictWriter(fh, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(links)
    with open(os.path.join(OUT, 'firm_directory_queue.tsv'), 'w', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh, delimiter='\t', lineterminator='\n')
        w.writerow(['firm_id', 'row_id', 'reason', 'firm_style', 'firm_years', 'firm_trade', 'firm_streets',
                    'entry_text'])
        for f, e, why in queue:
            w.writerow([f['firm_id'], e['row_id'], why, f['style'], f['years'], ' '.join(sorted(f['trade'])),
                        '; '.join(sorted(f['streets'])), e['text']])
    print(f"links: {len(links)} {dict(collections.Counter(l['rule'] for l in links))}; queue: {len(queue)}")
    entries_used = collections.Counter(l['row_id'] for l in links)
    print(f'directory entries linked: {len(entries_used)}; entries linked to two or more firms: '
          f'{sum(1 for v in entries_used.values() if v > 1)}')


if __name__ == '__main__':
    main()
