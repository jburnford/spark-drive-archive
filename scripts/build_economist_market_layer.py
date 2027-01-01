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
# "COTTON CAKES", "COTTON.—... Russian, £8 10s. Cotton, Egyptian, £4 17s": oil cakes read under the word COTTON
CAKES, OIL_CAKE = re.compile(r'\bCotton, Egyptian|\bLondon made\b|\bcakes\b', re.I), ('htc:0166', 'Oil Cake')
NOT_AFTER = re.compile(r'^(?:[- ]?rubber|-RUBBER| Tinto)', re.I)          # as in link_economist_places.py
# the place is only part of a longer name (British America, Rio Plate, Paraíba), or fruit that has no concept of its own follows it
PART_OF = re.compile(r"^(?:[à-ÿ]|\s+(?:North )?America\b|\s+(?:Plate|Grande?|Nu[nñ]ez|Hache)\b|\s+(?:pine[- ]?apples?|pines|apples|melons|tomatoes|potatoes)\b)", re.I)

VIA = re.compile(r'\b(?:via|viâ|vid|round|for)\s+(?:the\s+)?$', re.I)     # "to arrive, via Cape", "sold for Bristol": not an origin
# an uncurated heading run into a paragraph ("HORNS.—Ceylon deer were..."): what follows is another article
NEXT_HEADING = re.compile(r"(?<=[.;:] )(?!POSTSCRIPT)[A-Z][A-Z'’-]{3,}(?:[ ,&'’.-]+[A-Zc][A-Zc.'’-]*){0,4}\.?\s*[—–]")
BREAK = re.compile(r'[.;]\s+(?=[A-Z])')
MAX_BREAKS = 1      # in a mixed paragraph a good is carried on to the next sentence, no further


# Words that show a printed place is a buyer, a market, a destination, a unit or a firm, and not where the goods came from
# (read from the words printed around every nationality name in the reports, 1843-1916).
ACCOUNT = re.compile(r"^(?:\s+(?:and|or)\s+[A-Z][a-z]+)?\s+accounts?\b|^\s+(?:buyers|buying|orders|consumers|consumption|demand|operators|"
                     r"speculators|requirements|lbs?\b|pounds?\b|kilos?|guilders|florins|francs|currency|money|cents|advices|"
                     r"telegrams|cables?\b|mail\b|Government|Company|Trading|Museum|dut(?:y|ies)|treaty|Assembly|Parliament|Chambers?|tariffs?|laws?|possessions|ports|quotations)", re.I)
CONSUMING = re.compile(r'^(?:England|English|Great Britain|British|United Kingdom|U\.K\.|Holland|Dutch|France|French|Germany|German|Belgium|'
                       r'Belgian|Europe|European|United States|America|American|Italy|Italian|Austria|Austrian|Russia|Russian)$')
MARKET = re.compile(r'^\s+(?:markets?|sales?|stocks?|refiners|refineries|manufacturers|fabricants|mills|holders|trade)\b', re.I)
NOUNS = re.compile(r'^(?:England|Great Britain|United Kingdom|U\.K\.|Holland|France|Germany|Belgium|Europe|United States|America|Italy|Austria|Russia)$')
AT = re.compile(r'\b(?:in|into|to|for|on|between|than|both|against)\s+(?:the\s+)?$', re.I)
DEST = re.compile(r'(?:\bto\s+(?:the\s+)?|\bi\.?,?\s+(?:to\s+)?|\bfor\s+(?:the\s+)?|\bc\.? ?(?:and|&) ?f\.?,?\s+|\bc\. ?i\. ?f\.,?\s+|\bsold (?:in|at)\s+)$')
# "Bombay to Hull", "c.f. and i., Levant", "c. and f., Japan", "the Billiton Company sold in Singapore"


MEETING = re.compile(r'\bmeetings? (?:held )?(?:in|at)\s+(?:the\s+)?$')          # 'the quarterly meeting held in Staffordshire'


def not_origin(name, before, after):
    """True when the words around a printed place show that the goods were bought, sold, measured or sent there."""
    if ACCOUNT.match(after) or DEST.search(before) or MEETING.search(before) or name == 'United Kingdom':
        return True
    if name == 'Nicaragua' and before.endswith('Lima '):          # "218 tons Lima Nicaragua": the wood's trade name, shipped from Lima
        return True
    return bool(CONSUMING.match(name) and MARKET.match(after) or NOUNS.match(name) and AT.search(before))


# Goods named inside a paragraph on one commodity: LINSEED runs on to palm and cocoa-nut oil, SUGAR to coffee, JUTE to Manila
# hemp. A place printed after another good belongs to that good, so it is not counted here (its own paragraph has it).
OTHER = ['coco', 'linseed oil', 'linseed cakes?', 'cakes?', 'cocoa[- ]?nuts?', 'cocoa powder', 'cocoa butter', 'cocoa essence', 'palm', 'olive', 'rape',
         'fish oils?', 'petroleum(?: oil)?', 'spirits', 'turpentine', 'coffee', 'cocoa', 'tea', 'teas', 'sugars?', 'molasses', 'rum', 'manill?a hemp',
         'hemp', 'jute', 'tallow', 'raw silk', 'silk', 'cotton', 'wool', 'flax', 'indigo', 'hides', 'skins', 'doubloons', 'apples', 'pine ?apples',
         'melons', 'exchange', 'freights?', 'bank', 'shares', 'debentures', 'shells?', 'wheat', 'flour', 'corn', 'maize', 'copper', 'tin', 'lead',
         'iron', 'ivory', 'bees ?wax', 'cloves', 'cassia', 'ginger', 'pepper', 'nutmegs', 'mace', 'pimento', 'cinnamon', 'saltpetre', 'rice', 'sago',
         'tapioca', 'opium', 'camphor', 'tobacco', 'timber', 'coal', 'seeds?', 'linseed', 'rapeseed', 'cotton ?seed', 'copra', 'rubber', 'cochineal',
         'shellac', 'cutch', 'gambier', 'turmeric', 'safflower', 'logwood', 'fustic', 'currants', 'raisins', 'nuts', 'oranges', 'lemons', 'grapes',
         'onions', 'butter', 'beef(?= in )', 'pork', 'specie', 'mercury', 'quicksilver', 'spelter', 'zinc', 'steel', 'beet', 'beetroot', 'glucose', 'tar',
         'lard', 'sperm', 'seal', 'whale', 'castor', 'soya', 'galls', 'myrabolanes', 'gum', 'aloes', 'quinine', 'bark', 'guano']
OTHER_RX = re.compile(r'(?<![A-Za-z-])(' + '|'.join(sorted(OTHER, key=len, reverse=True)) + r')(?![A-Za-z])', re.I)
# the words that name the paragraph's own commodity, by lead
OWN = {'SUGAR': 'castor|sugars?|beet|beetroot|molasses', 'BEET': 'sugars?|beet|beetroot', 'TEA': 'teas?', 'COCOA': 'cocoa', 'COFFEE': 'coffee', 'RUBBER': 'rubber',
       'LINSEED': 'linseed|seeds?', 'RAPESEED': 'rape|rapeseed|seeds?', 'COTTONSEED': 'cotton ?seed|seeds?|cotton', 'JUTE': 'jute', 'HEMP': 'hemp|manill?a hemp|jute(?= hemp)',
       'TALLOW': 'tallow|beef(?= in )', 'HIDES': 'hides|skins', 'LEATHER': 'leather|hides|skins', 'COTTON': 'cotton', 'SILK': 'silk|raw silk', 'WOOL': 'wool|skins',
       'OIL CAKES': 'cotton|cakes?|linseed cakes?|linseed|cotton ?seed|rape|seeds?', 'COPRA': 'copra|cocoa[- ]?nuts?', 'COCOANUT': 'cocoa[- ]?nuts?|nuts', 'BARK': 'bark',
       'GUTTA PERCHA': 'rubber', 'SAGO': 'sago|flour', 'TAPIOCA': 'tapioca|flour|seeds?', 'PEPPER': 'pepper', 'CASSIA': 'cassia|cinnamon', 'SHELLS': 'shells?',
       'TURPENTINE': 'turpentine|spirits', 'PETROLEUM': 'petroleum(?: oil)?|spirits', 'BUTTER': 'butter|cocoa(?: butter)?', 'LAC': 'shellac|gum', 'NITRATE': '',
       'REFINED': 'castor|sugars?|beet|beetroot', 'FOREIGN': 'sugars?|beet|beetroot', 'CAPSICUMS': 'pepper', 'CHILLIES': 'pepper', 'NUTMEGS': 'nutmegs|mace(?= nut)|shells?',
       'COPPER': 'copper', 'TIN': 'tin', 'QUININE': 'quinine|bark', 'RICE': 'rice|flour|meal', 'FLOUR': 'flour|wheat'}


def own_words(lead, label):
    keys = [k for k in OWN if k in lead.split() or k in lead]
    own = '|'.join(OWN[k] for k in keys if OWN[k])
    names = '|'.join(re.escape(w.lower()) + 's?' for w in re.findall(r'[A-Za-z]{3,}', lead + ' ' + label) if w.lower() not in
                     ('oil', 'spice', 'spices', 'and', 'raw', 'seeds', 'seed', 'foreign', 'cakes', 'dye', 'dyewoods', 'wood', 'woods'))
    if label == 'Sugar':
        own += '|sugars?|beet|beetroot'
    return re.compile(r'^(?:' + '|'.join(x for x in (own, names) if x) + r')$', re.I)


def another_good(lead, label, before, cache={}):
    """The other good named last before a place in a paragraph on one commodity, or None. A new sentence that opens with a number
    of packages does not clear it; the commodity's own name does."""
    rx = cache.get((lead, label)) or cache.setdefault((lead, label), own_words(lead, label))
    for m in reversed(list(OTHER_RX.finditer(before))):
        return None if rx.match(m.group(1)) else m.group(1).lower()
    return None


def AFTER_GOOD(lead, label, after):
    """"American apples", "West India pine apples": the good printed straight after the place."""
    m = re.match(r'^[ -]([a-z]+(?: ?[a-z]+)?)', after)
    m = m and OTHER_RX.match(m.group(1))
    return m.group(1).lower() if m and not own_words(lead, label).match(m.group(1)) else None


def at_place(heading, places):
    """True for a heading inside a report that is a place ("NEW ORLEANS.—" under SUGAR): the report goes on after it."""
    return re.sub(r'[\s.—–]+$', '', heading).title() in places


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


# Reports on raw fibres run on to the cloth trade (Manchester, Bradford, Dundee), whose places are buyers of goods or news.
# Hemp and flax were read too and do not need the rule.
FIBRES = {'htc:0308', 'htc:0021', 'htc:0050', 'htc:0263', 'htc:0529'}     # cotton, wool, sheep's wool, silk, jute
CLOTH = re.compile(r"\b(?:shirtings?|cloths?|yarns?|goods|prints|printers|fabrics|piece|domestics|twists?|madapol\w+|cambrics?|muslins?|calicoe?s?|"
                   r"T[- ]cloths?|drills|velvets?|manufactured|manufactures|manufacturing|plain cottons|hosiery|woollens?|linens?)\b", re.I)
RAW = re.compile(r"\b(?:cotton|wools?|silks?|flax|hemp|jute|bales?|bls|ballots|bags|serons|tons|cwt|per lb|staples?|crops?|clip|fleeces?|fair|middling|ordinary|sawginned|"
                 r"growths?|descriptions|sorts|quality|qualities|arrivals|shipments?|receipts|import(?:s|ed)?|candy|d|rains?|monsoon|produce|grades|parcels|sold|growers|planters|deliveries|kuppas|cocoons|harvest|plants|sales|clean|washed|greasy|skin)\b", re.I)
FIBRE = r"(?:raw |sea island |sheep's )?(?:cottons?|wools?|silks?|flax|hemp|jute)\b"
RAW_BEFORE = re.compile(r"(?:\b(?:bales?|bls|bags|tons|ballots|serons|cwt)\b(?: of)?|" + FIBRE + r"(?: \w+){0,2} from|\bcrops? (?:of|in))\s+(?:\w+ )?$|[\d,]{2,} $", re.I)
RAW_AFTER = re.compile(r"\s+(?:and \w+ |\w+ )?" + FIBRE + r"(?! (?:goods|yarns?|cloths?|manufactur\w+|fabrics|piece))", re.I)
NEWS = re.compile(r"\b(?:war|hostilities|famine|exchanges?|merchants|trade|inquiry|enquiry|advices|telegrams|factories|mills|mail|orders|shippers|money|intelligence)\b", re.I)
SENT_TO = re.compile(r"\b(?:exports?|exported|shipments?|shipped)\b(?:(?!\bfrom\b)[^.;:])*\b(?:to|for)\s(?!(?:the )?(?:date|that|this|same|end|present|\d|\w+ ult|\w+ inst|arriv))(?:(?!\bfrom\b)[^.;])*$|\bfor Liverpool,? [\d,]+(?:(?!\bfrom\b)[^.;])*$", re.I)


def cloth_trade(a, b, text, headed):
    """True when a place in a report on a raw fibre is named for the trade in cloth, or as where the fibre was sent.
    Under the fibre's own heading ("Manila quiet") the wording must say so; in the Commercial Epitome, which has no headings,
    a sentence of trade news (war, exchange, orders) with no fibre, crop, price or quantity in it is left out too."""
    if text[b:b + 5].lower() == ' red ' or text[b:b + 5].lower() == ' red,':       # Turkey red: a dye and the cloth dyed with it
        return True
    start = max([0] + [m.end() for m in SENTENCE.finditer(text) if m.end() <= a])
    end = min([len(text)] + [m.start() for m in SENTENCE.finditer(text) if m.start() >= b])
    before, after = text[start:a], text[b:end]
    if SENT_TO.search(before):
        return True
    if RAW_BEFORE.search(before) or RAW_AFTER.match(after):
        return False
    sentence = text[start:end]
    return bool(CLOTH.search(sentence)) or not headed and NEWS.search(sentence) and not RAW.search(sentence) and not re.search(r'\d', sentence)


def main():
    places = {r['name_as_printed']: r for r in curated('curated_economist_places.tsv')}
    prx = re.compile(r'(?<![A-Za-z])(' + '|'.join(re.escape(n) for n in sorted(places, key=len, reverse=True)) + r')(?![A-Za-z])')
    goods = collections.defaultdict(dict)
    for r in curated('curated_economist_group_goods.tsv'):
        goods[r['section']][r['form']] = (r['concept_id'], r['pref_label'] or r['form'])
    grx = {s: re.compile(words(g), re.I) for s, g in goods.items()}

    dated = collections.defaultdict(list)                   # qid -> rows: the place's item in earlier years
    for r in curated('curated_economist_dated_places.tsv'):
        dated[r['qid']].append(r)
    market_only = collections.defaultdict(list)             # (section, name, concept) -> years left out (blank: every year)
    for r in curated('curated_economist_not_origins.tsv'):
        market_only[r['section'], r['name_as_printed'], r['concept_id']].append((int(r.get('from_year') or 0), int(r.get('to_year') or 9999)))

    issues_read = collections.defaultdict(set)
    years = collections.defaultdict(set)                    # (concept, year) -> issues
    produce = collections.defaultdict(set)                  # the same without the Commercial Epitome (1849-1878)
    cells = {}                                              # (concept, qid, port, role, year) -> cell
    run_on, cloth = collections.Counter(), collections.Counter()
    no_concept, paras, unplaced = collections.Counter(), 0, 0
    with gzip.open(os.path.join(BUILD, 'economist_produce_paragraphs.tsv.gz'), 'rt', encoding='utf-8') as fh:
        for p in csv.DictReader(fh, delimiter='\t'):
            if p['kind'] == 'note':
                continue
            paras += 1
            year, issue = int(p['year']), p['volume_id']
            issues_read[year].add(issue)
            text = re.sub(r'\bnew (?=Gr[ae]nada)', 'New ', re.sub(r'\bSt\. ', 'St ', p['text']))
            text = re.sub(r'\bN\.? ?S\.? Wales\b', 'New South Wales', text)
            text = re.sub(r'Cochin-?china\b', 'Cochin', text)     # the page prints Cochin; the OCR (Chandra 2) wrote Cochinchina, 635 times
            if p['kind'] == 'subhead' and p['parent'] == 'SUGAR' and p['lead'].title() in places:
                text = f"{p['lead'].title()}: {text}"       # "MAURITIUS.—4,200 bags sold": the heading is the place
            text = next((text[:m.start()] for m in NEXT_HEADING.finditer(text) if not at_place(m.group(), places)), text)
            sec = SECTION_OF.get(p['lead'])
            default = (p['concept_id'], p['pref_label']) if p['concept_id'] else None
            if p['lead'] == 'COTTON' and CAKES.search(text):
                default = OIL_CAKE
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
                        or PART_OF.match(text[m.end():m.end() + 16]) and m.group(1) not in ('Central', 'South') \
                        or VIA.search(text[max(0, m.start() - 12):m.start()]):
                    continue
                if not_origin(m.group(1), text[max(0, m.start() - 30):m.start()], text[m.end():m.end() + 40]):
                    continue
                if sec == 'EPITOME':
                    if TO.search(text[max(0, m.start() - 20):m.start()]) or text[max(0, m.start() - 8):m.start()] == 'Bank of ':
                        continue
                    g = epitome_good(m.start(), m.end(), text, named)
                else:
                    g = good_for(m.start(), m.end(), text, named, default)
                    if g and g[1] == 'Spirits Rum' and re.search(r'\d bags\s+$', text[max(0, m.start() - 12):m.start()]):
                        continue                            # rum comes in casks and puncheons: bags are the cocoa or coffee run on after it
                    if not sec and g and (x := another_good(p['lead'], g[1], text[:m.start()]) or AFTER_GOOD(p['lead'], g[1], text[m.end():m.end() + 22])):
                        run_on[g[1], x] += 1
                        continue
                if g and any(y0 <= year <= y1 for s in {'', sec} for y0, y1 in market_only.get((s, m.group(1), g[0]), ())):
                    continue
                if not g or not g[0]:
                    unplaced += 1
                    continue
                if g[0] in FIBRES and cloth_trade(m.start(), m.end(), text, sec != 'EPITOME'):
                    cloth[g[1], m.group(1)] += 1
                    continue
                years[(g, year)].add(issue)
                if sec != 'EPITOME':
                    produce[(g, year)].add(issue)
                for d in dated.get(pl['qid'], ()):
                    if int(d['from_year']) <= year <= int(d['to_year']):
                        pl = {**pl, 'qid': d['qid_then'], 'wd_label': d['wd_label_then'], 'relation': d['relation']}
                        break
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
    print(f'places in fibre reports left out as cloth trade or destination: {sum(cloth.values())}')
    print('goods without a concept:', dict(no_concept.most_common()))


if __name__ == '__main__':
    main()
