#!/usr/bin/env python3
"""Parse London Gazette partnership notices, 1789–1914, into dated records of firms and partners.

Input: the notices firms_gazette_notices.py --partnerships pulls from ocr_11 (every notice that names a
partnership in its opening). Kept as partnership notices: those the step-0 classifier types
partnership_dissolution, and other notices (never bankruptcy, insolvency, estate or Chancery notices) that say
a partnership was dissolved, determined, expired or ceased.

Fields, read by rule from the notice's own wording (the forms run from "the Partnership between Edmund Stock
and Edward Holder, of this City, Grocers" in the 1790s to "carrying on business as Engineers at Central-street,
Leicester, under the style or firm of W. ALLEN AND COMPANY" in the 1910s):
  partners      after "between (us) (the undersigned)"; when the notice names none there, its signatures
  firm          after "under the (style or) firm (or name) of"
  trade         after "as", "in the trade or business of", "carrying on business as"; in older notices the
                capitalised description after the place ("of Farnham, in the County of Surrey, Victuallers")
  address       after "at" or "of", up to the city, county or town
  retiring      "so far as regards / relates to / concerns X"
  continuing    "by whom the (said) business will (in future) be carried on"
  dissolved_on  the date given for the dissolution; dated = the date the notice was signed
  london        yes (city of London, Westminster, Southwark, "county of London", a London street in Middlesex,
                or a metropolitan parish in Surrey or Kent), outer (a Middlesex town outside the metropolis),
                no, or unknown (no place read)
Every field is as printed. A record is a finding aid: cite the issue and page (source_url), and check the
notice before using a field.

Usage: python3 scripts/firms_gazette_partnerships.py [--notices build/firms/lg_partnerships_1789_1914.jsonl.gz]
           [--out build/firms/lg_partnership_records.tsv.gz]
"""
import argparse
import csv
import gzip
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

NOT_PARTNERSHIP = ('bankruptcy_', 'insolvent', 'deceased', 'chancery', 'sequestration', 'company_winding_up')
ENDED = re.compile(r'(?i)partnership\b.{0,700}?\b(?:dissolv|determin|expir|ceased|terminat|put an end)|'
                   r'(?:dissolution|determination)\s+of\s+(?:the\s+)?(?:said\s+)?(?:co-?)?partnership')
OPENING = re.compile(r'(?:\*\*)?(?:N\*\*)?(?:NOTICE|Notice|N\s?OTICE|THE\s+Partnership|The\s+Partnership|TAKE\s+notice|'
                     r'WE,?\s+the\s+undersigned|We,?\s+the\s+undersigned|THIS\s+is\s+to\s+certify|This\s+is\s+to\s+certify|'
                     r'WHEREAS|Whereas|THE\s+Copartnership|The\s+Copartnership|PARTNERSHIP)')
NAME_WORD = r"(?:[A-Z][a-zA-Z'’-]+|[A-Z]\.|Mc[A-Z][a-z]+|Mac[A-Z][a-z]+|de|De|la|Le|van|Van|von|St\.)"
NAME = re.compile(rf"^(?:{NAME_WORD})\.?(?:\s+(?:{NAME_WORD}\.?|the\s+(?:younger|elder)|junior|senior|Junior|Senior|jun\.|sen\.))+$")
BETWEEN = re.compile(r'(?i)(?:(?:subsisting|subsisted|existing|carried\s+on|partnership)\s+(?:\w+\s+){0,3}?(?:between|betwixt)|'
                     r'(?:carried\s+on|entered\s+into|subsisting|conducted)\s+by)\s+(?:us,?\s+)?(?:the\s+undersigned,?\s+)?')
NAMES_END = re.compile(r',?\s+(?:of|as|carrying|in|at|under|trading|lately|late|both|all|who|was|were|has|have|hath|had|'
                       r'heretofore|formerly|now|residing|surviving|do|did|is|are|the said|in the|for|and carrying|'
                       r'Grocers?|Merchants?)\b|[;:(]')
FIRM = re.compile(r'(?i:(?:under|in|by)\s+the\s+(?:(?:name|style|firm|title)(?:,?\s+(?:or|and)\s+|\s*,\s*|\s+))+(?:of\s+)?)'
                  r'["“]?(.{2,120}?)["”]?(?=,?\s+(?:was|were|has|have|had|hath|is|are|and\s+that|at|in\s+the|in\s+[A-Z]|carried|'
                  r'dissolved|as\s|so\s+far|which|No\.|expires?|expired|will|shall|by\s+mutual)\b|;|'
                  r'\.\s+(?=(?:All|The|And|Dated|As|Witness|Any|Such|This|It|Debts|NOTICE|Notice)\b)|\.$|—)')
# "the Partnership ... between us the undersigned, John Knight and Sons, so far as regards ...": the firm printed
# where the partners' names usually are
FIRM_AS_PARTNERS = re.compile(r'(?:between|betwixt)\s+(?:us\s+)?(?:the\s+undersigned,?\s+)?((?:[A-Z][A-Za-z\'’.-]+\s+){1,4}'
                              r'(?:and|&)\s+(?:Sons?|Co\.?|Company|Brothers))(?=,?\s+(?:so\s+far|as\s+far|carrying|of\s+|at\s+|in\s+))')
TRADE = re.compile(r'(?:(?i:in\s+the\s+)(?:[Tt]rades?|[Bb]usiness(?:es)?|[Pp]rofession|trade\s+or\s+business|business\s+or\s+trade|'
                   r'business\s+or\s+businesses|trades\s+or\s+businesses)\s+of|carrying\s+on\s+(?:the\s+)?(?:trade|business|'
                   r'businesses|trade\s+or\s+business|business\s+or\s+trade|practice|profession)\s+(?:together\s+)?(?:of|as)|carrying\s+on\s+business\s+(?:together\s+)?as|trading\s+as|'
                   r'(?<=,)\s*as|\bas)\s+(?:an?\s+)?((?:[A-Z][A-Za-z\'’-]*|and|&|of|in|or|General|the)(?:[\s,]+(?:[A-Z][A-Za-z\'’-]*|and|&|of|or|in|'
                   r'General|Wholesale|Retail))*)')
OLD_TRADE = re.compile(r'(?:County|county|City|city|Town|town|Borough|borough|Parish|parish)\s+of\s+[A-Z][A-Za-z\s-]+?,\s+'
                       r'((?:[A-Z][A-Za-z\'’-]+)(?:[\s,]+(?:[A-Z][A-Za-z\'’-]+|and|&|of|in))*?)'
                       r'(?=,?\s+(?:and\s+)?(?:Copartners|Partners|was|were|is|are|has|have|hath|had|under|carrying|carried|'
                       r'trading|at|in\s+the|of\s+the\s+firm)\b)')
TOWN_TRADE = re.compile(r'(?:London|Westminster|Southwark|No\.\s*\d+[^,]{0,40}|[A-Z][a-z]+(?:-[a-z]+-[A-Z][a-z]+)?),\s+'
                        r'((?!London\b|Westminster\b|Southwark\b|Middlesex\b)(?:[A-Z][a-z\'’-]+)(?:[\s,]+(?:[A-Z][a-z\'’-]+|and|&|of|in))*?)'
                        r'(?=,?\s+(?:and\s+)?(?:Copartners|was|were|is|are|has|have|hath|had|under|carrying|carried|of\s+the\s+firm)\b)')
TRADE_WORD = re.compile(r'(?:ers|ors|ists|ants|ians|smiths?|men|wrights?|Makers?|Dealers?|Merchants?|Brokers?|Agents?|'
                        r'Manufacturers?|Keepers?|Builders?|Founders?|Spinners?|Printers?|Drapers?|Grocers?)\b')
PLACE = r"[A-Z][A-Za-z.'’-]+(?:\s+(?:upon|on|under|in|le|de)?\s*[A-Z][A-Za-z.'’-]+){0,3}"
CH = r"(?:[^;:.]|\.(?=\s*\d)|(?<=\b[A-Z])\.|(?<=No)\.|(?<=Nos)\.|(?<=St)\.)"
ADDRESS = re.compile(r'\b(?:at|of|in)\s+(' + CH + r'{0,160}?(?:(?:in|of)\s+the\s+(?:[Cc]ity|[Cc]ounty|[Bb]orough|[Tt]own|[Pp]arish|'
                     r'[Tt]ownship|[Hh]amlet)\s+of\s+' + PLACE + r'|London\b(?![-\s]?(?:street|road|lane))|Westminster\b|Southwark\b|'
                     r'(?<=, )[A-Z][A-Za-z\'’-]+(?:[\s-]+(?:upon|on|under|[A-Z][A-Za-z\'’-]+))*(?=,?\s+(?:under\s+the|as\s+[A-Z]|in\s+the\s+(?:trade|business)))))')
LAST_AT = re.compile(r'(?:^|\s)(?:carried\s+on\s+(?:by\s+(?:us|them)\s+)?)?(?:at|in)\s+(?=No[s]?\.|\d|[A-Z])')
NOT_ADDRESS_BEFORE = re.compile(r'(?i)(?:business|trade|trades|firm|style|name|consent|day|month|year|behalf|partnership|'
                                r'profession|period|benefit|description|occupation)\s*$')
RETIRING = re.compile(r'(?:(?:so|as)\s+far\s+as\s+(?:regards|relates\s+to|respects|concerns|affects)|as\s+(?:to|regards)|'
                      r'(?:so|as)\s+far\s+as\s+the\s+same\s+(?:regards|relates\s+to))\s+(?:the\s+said\s+)?([A-Z][^,.;]{3,60})')
CONTINUING = re.compile(r'by\s+(?:the\s+said\s+)?([A-Z][^,;]{3,80}?),?\s+(?:by\s+whom|who)\s+(?:the\s+(?:said\s+)?business|the\s+same|'
                        r'such\s+business)\s+will')
CONTINUING2 = re.compile(r'(?:the\s+said\s+business\s+will\s+(?:in\s+future\s+|hereafter\s+)?be\s+carried\s+on\s+by\s+(?:the\s+said\s+)?)'
                         r'([A-Z][^,;.]{3,80})')
DAY = r'(\d{1,2})(?:st|nd|rd|th|d)?\s+(?:day\s+)?of\s+([A-Z][a-z]+),?\s+(?:in\s+the\s+year\s+)?(\d{4})'
DISSOLVED_ON = re.compile(r'(?:as\s+(?:on\s+and\s+)?from|on|upon|at|since)\s+the\s+' + DAY)
DATED = re.compile(r'(?:Dated|dated|witness\s+our\s+hands)[^.]{0,40}?(?:this\s+)?' + DAY)
SIGNATURE = re.compile(rf"((?:{NAME_WORD}\.?\s+){{1,4}}{NAME_WORD})\.")
LONDON = re.compile(r'(?i:city\s+of\s+London|county\s+of\s+London)|London(?![-\s]?(?:street|road|lane|place|terrace))|'
                    r'Westminster|Southwark|Middlesex')
METRO_SURREY_KENT = re.compile(r'Lambeth|Southwark|Bermondsey|Rotherhithe|Newington|Walworth|Kennington|Camberwell|Peckham|'
                               r'Battersea|Wandsworth|Clapham|Brixton|Stockwell|Vauxhall|Streatham|Tooting|Putney|Greenwich|'
                               r'Deptford|Woolwich|Lewisham|Blackheath|Charlton|Sydenham|Norwood|Dulwich|Blackfriars|Bankside|'
                               r'Kent[\s-]+road|Borough[\s-]+(?:road|market|High)|Waterloo')
# West Ham and its docks, in Essex, were industrial London (the London industry map's Silvertown works)
METRO_ESSEX = re.compile(r'West\s+Ham|Stratford|Silvertown|Canning\s+Town|Plaistow|Forest\s+Gate|North\s+Woolwich|'
                         r'Victoria\s+Docks?|Custom\s+House|Bow\s+Creek|East\s+Ham|Leyton|Walthamstow|Barking|Old\s+Ford')
OUTER_MIDDLESEX = re.compile(r'Uxbridge|Enfield|Edmonton|Tottenham(?![\s-]+Court)|Harrow|Staines|Hounslow|Brentford|Isleworth|Twickenham|'
                             r'Teddington|Hampton|Hanwell|Ealing|Acton|Hendon|Finchley|Barnet|Southall|Hayes|Pinner|Edgware|'
                             r'Sunbury|Feltham|Ashford|Stanmore|Ruislip|West\s+Drayton|Cowley|Hillingdon')
# a street named after an outer place ("Edgware-road", "Hayes-court") is not that place
OUTER_MIDDLESEX = re.compile(r'(?:' + OUTER_MIDDLESEX.pattern + r')(?![\s-]+(?i:road|street|lane|place|square|terrace|court|row|grove|park|buildings|villas?)\b)')
NOT_NAME = re.compile(r'\b(?:Company|Co|Street|Lane|Road|Square|Notice|Partnership|Dated|Witness|County|City|London|'
                      r'Limited|Bank|Messrs|Brothers|Sons|Proprietors?|Merchants?|Manufacturers?|Makers?|Dealers?|Brokers?|'
                      r'Agents?|Drapers?|Grocers?|Builders?|Printers?|Spinners?|Founders?|Engineers?|Solicitors?|Surgeons?)\b')


def clean(t):
    t = re.sub(r'<[^>]+>', ' ', t)
    t = t.replace('**', '').replace('*', '')
    t = re.sub(r'\s+', ' ', t).strip()
    return re.sub(r'(\w)- ([a-z])', r'\1\2', t)                # "sub- sisting", "Sc- licitors": words broken at a line end


def trim_opening(t):
    """The segmenter sometimes leaves the previous notice's signatures at the head ("Joseph Starling. Benjamin
    Rankin. Notice is hereby given ..."): start at the notice's opening words when they come early."""
    m = OPENING.search(t[:300])
    return t[m.start():] if m and m.start() > 0 else t


def split_names(span):
    out = []
    for p in re.split(r',\s*(?:and\s+)?|\s+and\s+|\s*&\s*', span):
        p = re.sub(r'^(?:Mr\.?|Mrs\.?|Messrs\.?|Miss)\s+', '', p.strip(' ,.'))
        if NAME.match(p) and not NOT_NAME.search(p) and len(p.split()) >= 2:
            out.append(p)
    return out


ABBREV = re.compile(r'(?i)(?:Wm|Wn|Jno|Thos|Chas|Geo|Jas|Richd|Rd|Robt|Benj|Benjn|Saml|Edwd|Fh|Fras|Hy|Jos|Josh|Willm)\.?$')


def signatures(t):
    """Names signed at the foot: the text after the last year, split at full stops that end a word of two or more
    letters; a one-word piece ("Thos.", "Richd.", "GEO.") is an abbreviated forename and joins the next piece."""
    tail = t[-260:]
    d = list(re.finditer(r'\d{4}\.', tail))
    if d:
        tail = tail[d[-1].end():]
    pieces = [y.strip(' ,') for x in re.split(r'(?<=[A-Za-z]{2})\.\s+|(?<=[A-Za-z]{2})\.$', tail)
              for y in re.split(r',\s+(?=[A-Z][a-z]+\s+[A-Z])', x) if y.strip(' ,')]
    names, carry = [], ''
    for x in pieces:
        x = (carry + '. ' + x) if carry else x
        carry = ''
        if len(x.split()) == 1:
            carry = x
            continue
        x = re.sub(r',?\s+(?:junr?|JUNR?|Junr?)\.?$', ' junior', x)
        x = re.sub(r',?\s+(?:senr?|SENR?|Senr?)\.?$', ' senior', x)
        if NAME.match(x) and not NOT_NAME.search(x):
            names.append(x)
    return names[:8]


def partners_of(t):
    """Partners named after "between (us) (the undersigned)", completed from the signatures when a partner is
    named further on ("Simeon Jewell, of Jersey, and Maurice Jewell, of No. 194, Whitechapel"): a signature is
    added only if its surname is already among the partners. With no names in the opening, the signatures."""
    sig = signatures(t)
    m = BETWEEN.search(t[:500])
    if m:
        rest = t[m.end():m.end() + 500]
        e = NAMES_END.search(rest)
        names = split_names(rest[:e.start()] if e else rest[:200])
        if names:
            key = lambda n: (re.sub(r'^(?:Sir|Dr\.?|Rev\.?)\s+', '', n)[0], n.split()[-1].lower().strip('.'))
            have = {key(n) for n in names}
            body = t[:m.end() + 700].lower()               # a partner named further on ("..., of Jersey, and Maurice Jewell, of ...")
            extra = [g for g in sig if key(g) not in have and not ABBREV.match(g.split()[-1]) and re.search(r'\b' + re.escape(g.split()[-1].lower().strip('.')) + r'\b', body)]
            return names + extra, 'opening+signatures' if extra else 'opening'
    return sig, 'signatures' if sig else ''


def first(rx, t, group=1):
    m = rx.search(t)
    return re.sub(r'\s+', ' ', m.group(group)).strip(' ,.') if m else ''


def trade_of(t):
    for rx in (TRADE, OLD_TRADE, TOWN_TRADE):
        for m in rx.finditer(t[:900]):
            s = m.group(1).strip(' ,.')
            s = re.sub(r'[\s,]+(?:at|in|of|and|or)$', '', s).strip(' ,.')
            if len(s) >= 4 and not re.match(r'(?:Partners?|Copartners?|Witness|Executors?|Administrat|Trustees?|aforesaid|'
                                             r'from|on|the|and|such|witness|mutual|Dated|Witness|aforesaid)\b', s) \
                    and (rx is TRADE or TRADE_WORD.search(s)):
                return s
    return ''


PLACE_WORD = re.compile(r'(?i)(?:city|county|borough|town|liberty)\s+of|London|Middlesex|Surrey|Kent|Essex')
PREMISES_END = re.compile(r'(?i)\b(?:ha(?:s|th|ve)|is|are|was|were)\s+(?:this\s+day\s+|been\s+|by\s+)*(?:dissolved|determined|expired)|'
                          r'\bdissolved\b|—|\bDated\b')


def london_of(address, t, premises=''):
    # judge on all the premises named before "dissolved" (a firm's London house is often printed second:
    # "at Holland-street, Blackfriars-road, Surrey, and at Greenwich, Kent"); an address that names no county
    # ("in the parish of Saint James") is judged on the notice's opening instead
    if not address and not re.search(r'(?i)(?:city|county|borough|town)\s+of|London', t[:700]):
        return 'unknown'
    head = address if PLACE_WORD.search(address) else re.split(r'(?i)—?\s*(?:dated|as\s+witness|witness\s+our)', t[:700])[0]
    found = {_london(x) for x in (premises if PLACE_WORD.search(premises) else '', head) if x}
    return next(k for k in ('yes', 'outer', 'no') if k in found or k == 'no')


def _london(s):
    if re.search(r'(?i)(?:city|county)\s+of\s+London', s):
        return 'yes'
    if LONDON.search(s) and not OUTER_MIDDLESEX.search(s):
        return 'yes'
    if re.search(r'Surrey|Kent', s) and METRO_SURREY_KENT.search(s):
        return 'yes'
    if re.search(r'Essex', s) and METRO_ESSEX.search(s):
        return 'yes'
    if OUTER_MIDDLESEX.search(s) and re.search(r'Middlesex', s):
        return 'outer'
    return 'no'


def iso(m):
    if not m:
        return ''
    try:
        import datetime as dt
        return dt.datetime.strptime(f'{m.group(1)} {m.group(2)} {m.group(3)}', '%d %B %Y').date().isoformat()
    except ValueError:
        return f'{m.group(3)}'


def parse(n):
    t = trim_opening(clean(n['text']))
    partners, how = partners_of(t)
    address, premises = '', ''
    head, pos = t[:900], 0
    while True:   # a rejected match must not swallow the address inside it ("of Soap Makers, at York-place, ...")
        m = ADDRESS.search(head, pos)
        if not m:
            break
        pos = m.start() + 1
        if not (m.group(0).startswith('of') and NOT_ADDRESS_BEFORE.search(t[max(0, m.start() - 25):m.start()])):
            address = re.sub(r'\s+', ' ', m.group(1)).strip(' ,.')
            end = PREMISES_END.search(t, m.start(1))
            premises = t[m.start(1):end.start() if end else m.start(1) + 400]
            cut = [x.end() for x in LAST_AT.finditer(address)]   # "the business of Importers ..., at No. 5, X-street": keep from "at"
            if cut and re.search(r'(?i)business|trade|profession', address[:cut[-1]]):
                address = address[cut[-1]:]
            break
    return {
        'notice_id': f"lg{n['issue']}_{n['start']}", 'issue': n['issue'], 'date': n['date'], 'year': n['date'][-4:],
        'lg_type': n['type'], 'partners': '; '.join(partners), 'n_partners': len(partners), 'partners_from': how,
        'firm': re.sub(r',?\s+(?:and|&)$', '', first(FIRM, t) or first(FIRM_AS_PARTNERS, t)), 'trade': trade_of(t), 'address': address, 'london': london_of(address, t, premises),
        'retiring': first(RETIRING, t), 'continuing': first(CONTINUING, t) or first(CONTINUING2, t),
        'dissolved_on': iso(DISSOLVED_ON.search(t)), 'dated': iso(DATED.search(t)),
        'source_url': n['source_url'], 'text': t[:1500],
    }


def keep(n):
    if n['type'] == 'partnership_dissolution':
        return True
    if n['type'].startswith(NOT_PARTNERSHIP):
        return False
    t = clean(n['text'])[:1200]
    if re.search(r'(?i)\bbankrupt|sequestrat|deceased|insolvent', t[:400]):
        return False
    return bool(ENDED.search(t))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--notices', default=os.path.join(REPO, 'build', 'firms', 'lg_partnerships_1789_1914.jsonl.gz'))
    ap.add_argument('--out', default=os.path.join(REPO, 'build', 'firms', 'lg_partnership_records.tsv.gz'))
    a = ap.parse_args()
    cols = ['notice_id', 'issue', 'date', 'year', 'lg_type', 'partners', 'n_partners', 'partners_from', 'firm', 'trade',
            'address', 'london', 'retiring', 'continuing', 'dissolved_on', 'dated', 'source_url', 'text']
    n_in = n_out = 0
    with gzip.open(a.notices, 'rt', encoding='utf-8') as fh, gzip.open(a.out, 'wt', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for line in fh:
            n = json.loads(line)
            n_in += 1
            if keep(n):
                w.writerow(parse(n))
                n_out += 1
    print(f'{n_in} notices read, {n_out} partnership records -> {a.out}')


if __name__ == '__main__':
    main()
