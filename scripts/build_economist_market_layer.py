#!/usr/bin/env python3
"""The Economist's weekly market reports as a layer for the graph: which goods were on the London market, from where, when.

Reads build/economist/economist_produce_paragraphs.tsv.gz (parse_economist.py) with the curated lead, place and goods
tables in layer2_llm/economist/, and writes

  layer2_llm/economist/economist_market_reports.tsv.gz   commodity x place x year, with issues, mentions and an example
  (issues_produce: the issues that do so in the produce report itself, leaving out the Commercial Epitome of 1849-1878;
  compare years on that column, since the Epitome ends)
  layer2_llm/economist/economist_market_years.tsv        commodity x year: issues that report on it (with or without a place),
                                                         and all issues read that year

Rerun it whenever parse_economist.py has read more OCR: nothing here is kept by hand.

A paragraph on one commodity (SUGAR, SALTPETRE) gives its places to that commodity. A mixed paragraph (OILS, METALS, DRUGS)
is read good by good with curated_economist_group_goods.tsv: a place goes to the good it is printed with ("Ceylon
cocoa-nut"), else to the last good named before it.

The Commercial Epitome (1849-1878), a weekly summary without headings, is read the same way with a stricter rule: the place
and the good must stand in one sentence (epitome_good).

What a row says: in so many weekly reports of that year, the place was printed in the report on that commodity, as a growth
or a port of shipment. It is not a quantity, not an import total, and not proof of a sale: a week with no sale can still
name the place. An absence may be a page not yet read. Market places (London, Hull, Hamburg) are left out.
"""
import collections
import csv
import gzip
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SRC = os.path.join(REPO, 'layer2_llm', 'economist')
BUILD = os.path.join(REPO, 'build', 'economist')
SECTIONS = {
    'OILS': 'OILS|OIL', 'METALS': 'METALS|TIN|ZINC', 'DRUGS': 'DRUGS', 'CHEMICALS': 'CHEMICALS', 'GUMS': 'GUMS|GUM',
    'FRUIT': 'FRUIT|GREEN FRUIT|DRY FRUIT|DRIED FRUIT', 'SPICES': 'SPICE|SPICES|OTHER SPICE|OTHER SPICES', 'SEEDS': 'SEEDS',
    'DRYSALTERY': 'DRYSALTERY GOODS|OTHER DRYSALTERY GOODS|DRYSALTERIES|DRYSALTRY GOODS|OTHER DRYSALTRY GOODS|'
                  'OTHER DRYSALTARY GOODS|OTHER DRY-SALTERY GOODS|DYESTUFFS|DYE-STUFFS|DYE STUFFS|OTHER DYESTUFFS|'
                  'OTHER DYE STUFFS|OTHER DYE-STUFFS',
    'DYEWOODS': 'DYEWOODS|DYE WOODS', 'LEATHER': 'LEATHER AND HIDES|HIDES AND LEATHER', 'TIMBER': 'TIMBER',
    'TURPENTINE': 'TURPENTINE', 'EPITOME': 'COMMERCIAL EPITOME'}
SECTION_OF = {lead: s for s, leads in SECTIONS.items() for lead in leads.split('|')}
# After about 1870 a TURPENTINE paragraph that names no kind quotes spirits; before, rough turpentine (its own lead concept).
SPIRITS_FROM, SPIRITS = 1870, ('htc:0578', 'Turpentine Oil')
NOT_AFTER = re.compile(r'^(?:[- ]?rubber|-RUBBER| Tinto)', re.I)          # as in link_economist_places.py

VIA = re.compile(r'\b(?:via|viâ|vid|round|for)\s+(?:the\s+)?$', re.I)     # "to arrive, via Cape", "sold for Bristol": not an origin
# an uncurated heading run into a paragraph ("HORNS.—Ceylon deer were..."): what follows is another article
NEXT_HEADING = re.compile(r"(?<=[.;:] )(?!POSTSCRIPT)[A-Z][A-Z'’-]{3,}(?:[ ,&'’.-]+[A-Zc][A-Zc.'’-]*){0,4}\s*[—–]")
BREAK = re.compile(r'[.;]\s+(?=[A-Z])')
MAX_BREAKS = 1      # in a mixed paragraph a good is carried on to the next sentence, no further


def curated(name):
    with open(os.path.join(SRC, name), encoding='utf-8') as fh:
        return list(csv.DictReader([l for l in fh if not l.startswith('#')], delimiter='\t'))


def words(forms):
    return r'(?<![A-Za-z-])(' + '|'.join(re.escape(f) for f in sorted(forms, key=len, reverse=True)) + r')(?![A-Za-z])'


def goods_at(text, rx, goods):
    """[(start, end, good)] of the goods printed in a mixed paragraph."""
    return [(m.start(), m.end(), goods[m.group(1).lower()]) for m in rx.finditer(text)] if rx else []


def good_for(a, b, text, named, default):
    """The good a place printed at text[a:b] belongs to."""
    last, at = default, None
    for s, e, g in named:
        if s <= a and b <= e or a <= s and e <= b:       # "Straits", "Gallipoli": place and good in one word
            return g
        if s >= b:
            if s - b <= 25 and not re.search(r'[.;:,\d]', text[b:s]):
                return g
            break
        last, at = g, e
    if at is not None and len(BREAK.findall(text[at:a + 1])) > MAX_BREAKS:
        return None
    return last


SENTENCE = re.compile(r'(?<=[.;?!])\s+(?=[A-Z"“])')
TO = re.compile(r'\b(?:to|for|than in|consumption of|imported into|imports into)\s+(?:the\s+)?$', re.I)     # a destination or a buyer


def epitome_good(a, b, text, named):
    """The good a place belongs to in the Commercial Epitome, whose notices run over many goods: only one named in the
    same sentence (the good next to the place, else the last before it, else the only one after it), or, where the sentence
    names none, the only good of the whole notice."""
    start = max([0] + [m.end() for m in SENTENCE.finditer(text) if m.end() <= a])
    end = min([len(text)] + [m.start() for m in SENTENCE.finditer(text) if m.start() >= b])
    here = [x for x in named if start <= x[0] < end]
    if not here:
        only = {g for _, _, g in named}
        return only.pop() if len(only) == 1 else None
    for s, e, g in here:
        if s <= a and b <= e or 0 <= s - b <= 25 and not re.search(r'[.;:,\d]| and ', text[b:s]):
            return g
    before = [g for _, e, g in here if e <= a]
    return before[-1] if before else here[0][2] if len({g for _, _, g in here}) == 1 else None


def main():
    places = {r['name_as_printed']: r for r in curated('curated_economist_places.tsv')}
    prx = re.compile(r'(?<![A-Za-z])(' + '|'.join(re.escape(n) for n in sorted(places, key=len, reverse=True)) + r')(?![A-Za-z])')
    goods = collections.defaultdict(dict)
    for r in curated('curated_economist_group_goods.tsv'):
        goods[r['section']][r['form']] = (r['concept_id'], r['pref_label'] or r['form'])
    grx = {s: re.compile(words(g), re.I) for s, g in goods.items()}

    market_only = {(r['section'], r['name_as_printed'], r['concept_id']) for r in curated('curated_economist_not_origins.tsv')}

    issues_read = collections.defaultdict(set)
    years = collections.defaultdict(set)                    # (concept, year) -> issues
    produce = collections.defaultdict(set)                  # the same without the Commercial Epitome (1849-1878)
    cells = {}                                              # (concept, qid, port, role, year) -> cell
    no_concept, paras, unplaced = collections.Counter(), 0, 0
    with gzip.open(os.path.join(BUILD, 'economist_produce_paragraphs.tsv.gz'), 'rt', encoding='utf-8') as fh:
        for p in csv.DictReader(fh, delimiter='\t'):
            if p['kind'] == 'note':
                continue
            paras += 1
            year, issue = int(p['year']), p['volume_id']
            issues_read[year].add(issue)
            text = re.sub(r'\bSt\. ', 'St ', p['text'])
            if p['kind'] == 'subhead' and p['parent'] == 'SUGAR' and p['lead'].title() in places:
                text = f"{p['lead'].title()}: {text}"       # "MAURITIUS.—4,200 bags sold": the heading is the place
            text = text[:m.start()] if (m := NEXT_HEADING.search(text)) else text
            sec = SECTION_OF.get(p['lead'])
            default = (p['concept_id'], p['pref_label']) if p['concept_id'] else None
            if sec == 'TURPENTINE' and year >= SPIRITS_FROM:
                default = SPIRITS
            named = goods_at(text, grx.get(sec), goods.get(sec))
            for g in {g for _, _, g in named} | ({default} if default and not named else set()):
                if g[0]:
                    years[(g, year)].add(issue)
                    if sec != 'EPITOME':
                        produce[(g, year)].add(issue)
                else:
                    no_concept[g[1]] += 1
            for m in prx.finditer(text):
                pl = places[m.group(1)]
                if pl['role'] not in ('growth', 'shipment') or not pl['qid'] or NOT_AFTER.match(text[m.end():m.end() + 8]) \
                        or VIA.search(text[max(0, m.start() - 12):m.start()]):
                    continue
                if sec == 'EPITOME':
                    if TO.search(text[max(0, m.start() - 20):m.start()]) or text[max(0, m.start() - 8):m.start()] == 'Bank of ':
                        continue
                    g = epitome_good(m.start(), m.end(), text, named)
                else:
                    g = good_for(m.start(), m.end(), text, named, default)
                if g and (('', m.group(1), g[0]) in market_only or (sec, m.group(1), g[0]) in market_only):
                    continue
                if not g or not g[0]:
                    unplaced += 1
                    continue
                years[(g, year)].add(issue)
                if sec != 'EPITOME':
                    produce[(g, year)].add(issue)
                k = (g, pl['qid'], pl['port_id'], pl['role'], year)
                c = cells.get(k)
                if c is None:
                    c = cells[k] = dict(issues=set(), produce=set(), mentions=0, names=collections.Counter(), pl=pl, date=p['date'],
                                        page=p['scan_page'], volume=issue,
                                        example=text[max(0, m.start() - 70): m.end() + 90].strip())
                c['issues'].add(issue)
                if sec != 'EPITOME':
                    c['produce'].add(issue)
                c['mentions'] += 1
                c['names'][m.group(1)] += 1

    pair = collections.Counter()                            # issues of all years that print the place with the commodity
    for (g, qid, *_), c in cells.items():
        pair[(g, qid)] += len(c['issues'])
    out = os.path.join(SRC, 'economist_market_reports.tsv.gz')
    cols = ['concept_id', 'pref_label', 'year', 'role', 'qid', 'wd_label', 'port_id', 'relation', 'names_as_printed',
            'issues', 'issues_produce', 'mentions', 'pair_issues', 'example_date', 'example_scan_page', 'example_volume', 'example']
    # mtime=0: the same rows give the same file
    with open(out, 'wb') as raw, gzip.GzipFile(fileobj=raw, mode='wb', mtime=0, filename='') as gz:
        gz.write(('\t'.join(cols) + '\n').encode())
        for (g, qid, port, role, year), c in sorted(cells.items()):
            names = '; '.join(n for n, _ in sorted(c['names'].items(), key=lambda x: (-x[1], x[0])))
            row = [g[0], g[1], year, role, qid, c['pl']['wd_label'], port, c['pl']['relation'], names, len(c['issues']),
                   len(c['produce']), c['mentions'], pair[(g, qid)], c['date'], c['page'], c['volume'], re.sub(r'["\t\n]', ' ', c['example'])]
            gz.write(('\t'.join(map(str, row)) + '\n').encode())
    with open(os.path.join(SRC, 'economist_market_years.tsv'), 'w', encoding='utf-8') as fh:
        fh.write('concept_id\tpref_label\tyear\tissues\tissues_produce\tissues_read\n')
        for (g, year), i in sorted(years.items()):
            fh.write(f'{g[0]}\t{g[1]}\t{year}\t{len(i)}\t{len(produce[(g, year)])}\t{len(issues_read[year])}\n')
    print(f'{paras} paragraphs -> {len(cells)} commodity-place-years, {len({k[0] for k in cells})} commodities, '
          f'{len({k[1] for k in cells})} places, {min(issues_read)}-{max(issues_read)}; {len(years)} commodity-years')
    print(f'place names left out because no good was named with them: {unplaced}')
    print('goods without a concept:', dict(no_concept.most_common()))


if __name__ == '__main__':
    main()
