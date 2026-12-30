#!/usr/bin/env python3
"""Tag the Economist articles with the commodities and places their text names.

Reads build/economist/economist_articles.tsv.gz (parse_economist_articles.py) and writes
build/economist/economist_article_tags.tsv.gz: one row per article and commodity concept or place, with
the number of mentions and the printed forms found.

- Commodities: forms from the commodity gazetteer (grounding/commodity_gazetteer.tsv), matched case-
  insensitively on word boundaries. Forms flagged ambiguous_alone, forms under four letters and the
  forms in curated_economist_article_skip_forms.tsv (words that mostly mean something else in The
  Economist's prose: "China" the country, "Bank" the institution) are left out.
  A skip form with scope "prose" is left out of ordinary articles only: in the produce report it is
  the trade heading ("PROVISIONS", "MACE", "BARK").
- Places: the names in curated_economist_places.tsv with a QID (growths, ports of shipment and
  markets), matched case-sensitively as in link_economist_places.py. Outside the produce report a
  name is not tagged after a title (Mr Hull, Sir R. Para), as part of a longer name (New South Wales,
  South American, Cape Breton, Cape Verde, Straits of Magellan, Baltic Exchange), and the trade names
  that mean a grade or a market in the produce report (Gulf currants, Para rubber) are not tagged,
  nor a name joined by a hyphen to another capitalised word (Anglo-Japan); Santos Dumont, the aviator,
  is neither Santos nor the Dumont estates.
- The produce report is tagged from its paragraphs as parse_economist.py reads them (produce_report_text),
  so the advertisements and notices printed among its pages are not tagged as the report.

A tag says a name is printed in the article. It is a finding aid: read the article before using it.

Usage:
  python3 scripts/tag_economist_articles.py [--build build/economist]
"""
import argparse
import collections
import csv
import gzip
import os
import re
import sys

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
GAZ = os.path.join(REPO, 'human_trade', 'layer1_human', 'grounding', 'commodity_gazetteer.tsv')
PLACES = os.path.join(REPO, 'layer2_llm', 'economist', 'curated_economist_places.tsv')
SKIP = os.path.join(REPO, 'layer2_llm', 'economist', 'curated_economist_article_skip_forms.tsv')
sys.path.insert(0, HERE)
from parse_economist import LEADS_TSV, load_leads, produce_report_text  # noqa: E402
PRODUCE_TITLE = re.compile(r'PRODUCE\s+MARKET')


def read_tsv(path):
    with open(path, encoding='utf-8') as fh:
        return list(csv.DictReader([l for l in fh if not l.startswith('#')], delimiter='\t'))


WORD = re.compile(r"[A-Za-z][A-Za-z'’]*")


def hyphen_joined(text, spans, i, j):
    """Words i..j-1 are joined by a hyphen to a capitalised word before or after (Santos-Dumont)."""
    a, b = spans[i][0], spans[j - 1][1]
    before = re.search(r"[A-Z][A-Za-z'’]*-$", text[max(0, a - 30):a])
    after = re.match(r"-[A-Z]", text[b:b + 2])
    return bool(before or after)


def key(s, lower):
    """A form as the tuple of its words ("India-rubber" -> india rubber)."""
    w = WORD.findall(s.replace('’', "'"))
    return tuple(x.lower() for x in w) if lower else tuple(w)


def find(words, table, maxlen):
    """Longest-first matches of table keys in a word list: yields (start, end, key)."""
    i = 0
    while i < len(words):
        for n in range(min(maxlen, len(words) - i), 0, -1):
            k = tuple(words[i:i + n])
            if k in table:
                yield i, i + n, k
                i += n
                break
        else:
            i += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--build', default=os.path.join(REPO, 'build', 'economist'))
    a = ap.parse_args()

    skip_rows = read_tsv(SKIP) if os.path.exists(SKIP) else []
    skip = {r['surface_norm'].lower() for r in skip_rows if (r.get('scope') or 'all') == 'all'}
    prose_skip = {key(r['surface_norm'], True) for r in skip_rows if r.get('scope') == 'prose'}
    com = {}
    gaz = read_tsv(GAZ)
    taxon_concepts = collections.defaultdict(set)
    for r in gaz:
        if r['form_type'] == 'latin_binomial' and r['concept_id']:
            taxon_concepts[r['surface_norm'].strip().lower()].add(r['concept_id'])
    for r in gaz:
        f = r['surface_norm'].strip().lower()
        if (len(f) < 4 or r['ambiguous_alone'].strip().lower() in ('true', '1', 'yes') or f in skip
                or not r['concept_id']
                # the ontology's source taxa: a binomial that yields one heading names it precisely (Phormium
                # tenax, Piper nigrum); a genus alone is too often something else (Phoenix Park, malus animus,
                # Ficus the rubber tree), and a plant that yields several headings (Cocos nucifera) names none
                or (r['form_type'] == 'latin_binomial' and (len(f.split()) < 2 or len(taxon_concepts[f]) > 1))):
            continue
        k = key(f, True)
        if k and len(''.join(k)) >= 4:
            com.setdefault(k, (r['concept_id'], r['pref_label'], r['commodity_group'], f))
    com_max = max(len(k) for k in com)

    places = {}
    for r in read_tsv(PLACES):
        if r['role'] in ('growth', 'shipment', 'market') and r['qid']:
            k = key(r['name_as_printed'].replace('St.', 'St'), False)
            if k:
                places[k] = (r['qid'], r['wd_label'], r['role'], r['name_as_printed'])
    place_max = max(len(k) for k in places)
    not_after = {'rubber', 'tinto'}
    # outside the produce report
    titles = {'Mr', 'Mrs', 'Messrs', 'Sir', 'Lord', 'Lady', 'Dr', 'M', 'Mme', 'Capt', 'Captain', 'Col',
              'Colonel', 'General', 'Admiral', 'Herr', 'Senor', 'Signor', 'Baron', 'Count', 'Professor', 'Prof'}
    longer_before = {'Wales': {('New', 'South')}, 'American': {('South',), ('Central',), ('Latin',)},
                     'Dumont': {('Santos',)}}
    longer_after = {'Cape': {'Breton', 'Verd', 'Verde', 'Cod', 'Horn'}, 'Straits': {'of'},
                    'Baltic': {'Exchange', 'Provinces'}, 'Santos': {'Dumont'}}
    prose_never = {('Gulf',), ('Para',)}

    leads = load_leads(LEADS_TSV)
    produce = collections.defaultdict(list)
    with gzip.open(os.path.join(a.build, 'economist_produce_paragraphs.tsv.gz'), 'rt', encoding='utf-8') as fh:
        for p in csv.DictReader(fh, delimiter='\t'):
            produce[p['volume_id']].append(p)

    src = os.path.join(a.build, 'economist_articles.tsv.gz')
    out = os.path.join(a.build, 'economist_article_tags.tsv.gz')
    cols = ['volume_id', 'art_no', 'tag_type', 'tag_id', 'label', 'group', 'n', 'forms']
    n_rows = 0
    with gzip.open(src, 'rt', encoding='utf-8') as fi, gzip.open(out, 'wt', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for art in csv.DictReader(fi, delimiter='\t'):
            prose = not PRODUCE_TITLE.search(art['title'].upper())
            body = art['text']
            if not prose and produce.get(art['volume_id']):
                body = produce_report_text(body, produce[art['volume_id']], leads, concept_leads=True)[0].replace('**', '')
            text = (art['title'] + ' . ' + body).replace('’', "'")
            spans = [(m.start(), m.end()) for m in WORD.finditer(text)]
            words = [text[x:y] for x, y in spans]
            lower = [x.lower() for x in words]
            tags = collections.defaultdict(lambda: [0, collections.Counter(), None])
            for i, j, k in find(lower, com, com_max):
                if prose and k in prose_skip:
                    continue
                cid, label, grp, form = com[k]
                t = tags[('commodity', cid)]
                t[0] += 1
                t[1][form] += 1
                t[2] = (label, grp)
            for i, j, k in find(words, places, place_max):
                if j < len(lower) and lower[j] in not_after:      # India-rubber, Rio Tinto
                    continue
                if prose:
                    if k in prose_never or (i > 0 and words[i - 1] in titles):
                        continue
                    if any(tuple(words[max(0, i - len(b)):i]) == b for b in longer_before.get(k[-1], ())):
                        continue
                    if j < len(words) and words[j] in longer_after.get(k[0], ()):
                        continue
                    if hyphen_joined(text, spans, i, j):
                        continue
                qid, label, role, form = places[k]
                t = tags[('place', qid)]
                t[0] += 1
                t[1][form] += 1
                t[2] = (label, '')
            for (kind, tid), (n, forms, (label, grp)) in sorted(tags.items(), key=lambda x: -x[1][0]):
                w.writerow({'volume_id': art['volume_id'], 'art_no': art['art_no'], 'tag_type': kind,
                            'tag_id': tid, 'label': label, 'group': grp, 'n': n,
                            'forms': '; '.join(f for f, _ in forms.most_common(5))})
                n_rows += 1
    print(f'wrote {n_rows} tags to {out}')


if __name__ == '__main__':
    main()
