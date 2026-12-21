#!/usr/bin/env python3
"""Parse the Economist's weekly digest of the London Gazette (1843 on) into dated attestations.

The Economist's "THE GAZETTE" section reprints the Gazette's lists in short form:
  PARTNERSHIPS DISSOLVED   "Gadd and Huskinson, Nottingham, lace manufacturers—..."
  BANKRUPTS                1843: "WOODWARD, W., Hammersmith, Middlesex, builder. [Bird, New inn, Strand."
                           1844 on: one per line, "Joseph Willett, Coggeshall, Essex, leather cutter, to surrender ..."
  DIVIDENDS, CERTIFICATES  "Nov. 12, Sturtevant, Church street, Bethnal green, soap manufacturer—..."
  DECLARATIONS OF INSOLVENCY, BANKRUPTCY ANNULLED / SUPERSEDED, SCOTCH SEQUESTRATIONS, INSOLVENTS
Each entry is split into name (firm or persons), address and trade, as printed; nothing is normalised
except whitespace. `london` says whether the address is in London (its streets and districts; the
digest leaves "London" out), `yes`, `no` or `unsure`.

Reads build/economist/economist_articles.tsv.gz (parse_economist_articles.py); writes
build/firms/economist_digest_entries.tsv. A finding aid: check an entry against its scan before use.

Usage: python3 scripts/firms_economist_digest.py [--build build]
"""
import argparse
import csv
import gzip
import os
import re
import sys

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

LISTS = [  # printed heading → list kind
    (r'PARTNERSHIPS?\s+DISSOLVED', 'partnership_dissolved'),
    (r'BANKRUPTS', 'bankrupt'),
    (r'BANKRUPTC(?:Y|IES)\s+ANNULLED', 'bankruptcy_annulled'),
    (r'BANKRUPTC(?:Y|IES)\s+SUPERSEDED', 'bankruptcy_superseded'),
    (r'(?:DECLARATIONS?\s+OF\s+)?DIVIDENDS?(?:\s+(?:DECLARED|TO\s+BE\s+DECLARED))?', 'dividend'),
    (r'CERTIFICATES', 'certificate'),
    (r'DECLARATIONS?\s+OF\s+INSOLVENCY', 'declaration_of_insolvency'),
    (r'INSOLVENTS', 'insolvent'),
    (r'SCOTCH\s+SEQUESTRATIONS?', 'scotch_sequestration'),
]
LIST_HEAD = re.compile(r'^(?:§\s*)?(?:\*\*)?(' + '|'.join(p for p, _ in LISTS) + r')\.?(?:\*\*)?(?:\s+|$)')
ANY_HEAD = re.compile(r"^(?:§\s*)?(?:\*\*)?[A-Z][A-Z'’ &-]{3,}[.:]?(?:\*\*)?(?:\s|$)")  # no comma: "WOODWARD, W." is an entry
STOP = re.compile(r"^(?:For last night's|ADVERTISEMENT|BIRTHS?\b|MARRIAGES?\b|DEATHS?\b)", re.I)
MONTH = r'(?:Jan|Feb|Mar|Apr|May|June?|July?|Aug|Sept?|Oct|Nov|Dec)[a-z]*\.?'
LEAD_DATE = re.compile(r'^(?:' + MONTH + r'\s+\d{1,2},\s*)')
TAIL = re.compile(r',\s*(?:to\s+surrender\b|' + MONTH + r'\s+\d{1,2}\b).*$|\s*\[.*$|[:;]\s*(?:solicitors?|official\s+assignee)\b.*$', re.S)
STREET = re.compile(r"\b(?:street|lane|road|square|court|yard|row|place|hill|alley|gardens?|terrace|walk|wharf|"
                    r"buildings|chambers|inn|passage|crescent|green|grove|market|mews|rents|wall|bridge|quay|"
                    r"dock|parade|circus|close|fields?|end|town|within|without)\b", re.I)
LONDON = {w.lower() for w in (
    "London City Westminster Southwark Lambeth Bermondsey Rotherhithe Chelsea Kensington Islington Hackney Stepney "
    "Whitechapel Shoreditch Spitalfields Clerkenwell Holborn Marylebone Paddington Pimlico Limehouse Poplar Wapping "
    "Shadwell Ratcliff Bow Hammersmith Fulham Battersea Vauxhall Kennington Brixton Clapham Camberwell "
    "Peckham Deptford Greenwich Woolwich Newington Walworth Hoxton Haggerston Dalston Homerton Clapton Stoke-Newington "
    "Highgate Hampstead Pentonville Camden Brompton Knightsbridge Belgravia Mayfair Soho Bloomsbury "
    "Smithfield Cheapside Cornhill Poultry Strand Minories Aldgate Bishopsgate Moorfields Finsbury "
    "Piccadilly Haymarket Charing Threadneedle Aldersgate Cripplegate Barbican Blackfriars Ludgate "
    "Billingsgate Eastcheap Lombard Mincing Fenchurch Leadenhall Houndsditch Bethnal Lewisham "
    "Tottenham Kilburn Bayswater Notting Chiswick Putney Wandsworth Tooting Stockwell Norwood Dulwich "
    "Sydenham Blackheath Charlton Plaistow Mortlake Hornsey "
    "Holloway Barnsbury Canonbury Kingsland Horsleydown Chancery Pancras Giles James Martin Luke Botolph Clement Dunstan Olave Saviour Sepulchre Marylebone Mary-le-bone Fleet Regent Goswell Gray Lincoln Furnival Cripplegate "
    "Covent Westbourne Lisson Portman Cavendish Grosvenor Belgrave Eaton Doctors' Austinfriars Aldermanbury Guildhall "
    "Coleman Basinghall Moorgate Lothbury Watling Cannon Queenhithe Upper-Thames Lower-Thames "
    ).split()}
NOT_LONDON = re.compile(r'\b(?:Surrey|Kent|Essex|Herts|\w+shire|Devon|Cornwall|'
                        r'Wales|Scotland|Ireland|Dublin|Glasgow|Edinburgh|Liverpool|Manchester|Birmingham|Bristol|'
                        r'Leeds|Sheffield|Bath|Newcastle)\b')
NAME_TOKEN = re.compile(r"^(?:[A-Z][A-Za-z'’.-]*|[A-Z]\.)(?:\s+(?:[A-Z][A-Za-z'’.-]*|[A-Z]\.|de|la|van|von|and|&))*$")
INITIALS = re.compile(r'(?:[A-Z]\.\s*)+(?:(?:and|&)\s+(?:[A-Z]\.\s*)+)?')


def blocks(text):
    """(kind, heading, block text) for each list in an article."""
    out, cur = [], None
    for line in text.split('\n'):
        s = line.strip()
        m = LIST_HEAD.match(s)
        if m:
            kind = next(k for p, k in LISTS if re.fullmatch(p, m.group(1)))
            cur = [kind, m.group(1), [s[m.end():]]]
            out.append(cur)
        elif cur and (STOP.match(s) or (ANY_HEAD.match(s) and not re.match(r"^[A-Z][A-Z'’-]+,", s))):
            cur = None
        elif cur:
            cur[2].append(s)
    return [(k, h, '\n'.join(b).strip()) for k, h, b in out]


def entries(kind, block):
    """Split a block into entries: one per line when the list prints them so, else at dashes or new names."""
    lines = [l for l in block.split('\n') if l.strip()]
    if kind == 'bankrupt' and len(lines) > 1 and sum(bool(re.search(r',\s', l)) for l in lines) > len(lines) / 2:
        return lines
    flat = ' '.join(lines)
    if kind == 'bankrupt' and re.search(r'\[', flat):        # 1843: "WOODWARD, W., ..., builder. [Bird, New inn."
        return [e for e in re.split(r"(?<=\.)\s+(?=[A-Z][A-Z'’-]+,\s)", flat) if e.strip()]
    return [e for e in re.split(r'\s*—\s*', flat) if e.strip()]


def split_entry(kind, raw):
    """name, persons, address, trade, note."""
    e = LEAD_DATE.sub('', raw.strip())
    note = ''
    m = re.search(r';\s*(as far as regards .*)$', e)
    if m:
        note, e = m.group(1), e[:m.start()]
    e = TAIL.sub('', e).strip().rstrip('.;,')
    parts = [p.strip() for p in re.split(r',\s*', e) if p.strip()]
    if not parts:
        return '', '', '', '', note
    if kind == 'bankrupt' and re.fullmatch(r"[A-Z][A-Z'’-]+", parts[0]) and len(parts) > 1 and INITIALS.fullmatch(parts[1]):
        name_parts = parts[:2]                                # "WOODWARD, W."
        k = 2
    else:
        k = 1
        firm_end = next((j for j in range(min(len(parts), 5))      # "Whitehead, Kay and Co., Rawtenstall, and Montreal"
                         if re.search(r'(?:\b(?:and|&)\s+(?:Co\.?|Sons?|Brothers)|\bCo\.?)$', parts[j])
                         and all(NAME_TOKEN.match(p) and not STREET.search(p) for p in parts[:j + 1])), None)
        for j in ([] if firm_end is not None else range(1, min(len(parts), 6))):                # "Pickard, Earl, and Dickenson", "Boucher, Bowden, Linnington, and Co."
            if re.match(r'(?:and|&)\s', parts[j]) and all(NAME_TOKEN.match(p) and not STREET.search(p) for p in parts[:j]):
                k = j + 1
                break
        if firm_end is not None:
            k = firm_end + 1
        name_parts = parts[:k]
    while k < len(parts) and re.fullmatch(r'(?:jun|sen|junior|senior)\.?|(?:[A-Z]\.\s*)+', parts[k]):
        name_parts.append(parts[k]); k += 1
    rest = parts[k:]
    trade = ''
    lower = [i for i, p in enumerate(rest) if p[:1].islower() and not re.match(r'(?:late|now|and|of|both|all)\b', p)]
    if lower:                                                 # the trade is the last part in lower case ("linen dealer, Redditch")
        trade = rest.pop(lower[-1])
    elif len(rest) > 1:
        trade = rest.pop()
    name = ', '.join(name_parts)
    persons = [p.strip() for p in re.split(r',\s*(?:and\s+)?|\s+and\s+|\s*&\s*', name)
               if p.strip() and not re.fullmatch(r'(?:Co\.?|Company|Sons?|Brothers|jun\.?|sen\.?)', p.strip())]
    return name, '; '.join(persons), ', '.join(rest), trade, note


def london(address):
    if not address:
        return 'unsure'
    parts = [p.strip() for p in address.split(',')]
    town_parts = [p for p in parts if not STREET.search(p)]  # "Cornwall road" is a street, "Cornwall" a county
    if any(NOT_LONDON.search(p) for p in town_parts) and 'London' not in address:
        return 'no'
    words = {re.sub(r"['’]s$", '', w.lower()).strip("'’.") for p in parts for w in re.split(r'[\s-]+', p)}
    if words & LONDON:
        return 'yes'
    if any(re.search(r'\b(?:Surrey|Kent|Essex|Middlesex)\b', p) for p in parts) and STREET.search(address):
        return 'unsure'                                       # "Cornwall road, Surrey": Lambeth, or a Surrey town
    if STREET.search(address):
        return 'unsure'                                       # a street, town not printed: usually London, not always
    return 'no'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--build', default=os.path.join(REPO, 'build'))
    a = ap.parse_args()
    src = os.path.join(a.build, 'economist', 'economist_articles.tsv.gz')
    os.makedirs(os.path.join(a.build, 'firms'), exist_ok=True)
    out = os.path.join(a.build, 'firms', 'economist_digest_entries.tsv')
    cols = ['entry_id', 'volume_id', 'date', 'art_no', 'scan_page', 'list', 'heading', 'name', 'persons', 'address',
            'trade', 'note', 'london', 'raw']
    n = 0
    with gzip.open(src, 'rt', encoding='utf-8') as fh, open(out, 'w', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for art in csv.DictReader(fh, delimiter='\t'):
            if int(art['year']) >= 1870:
                continue
            for b, (kind, head, block) in enumerate(blocks(art['text'])):
                for i, raw in enumerate(entries(kind, block)):
                    name, persons, address, trade, note = split_entry(kind, raw)
                    if not name:
                        continue
                    n += 1
                    w.writerow({'entry_id': f"{art['volume_id']}_{art['art_no']}_{b}_{i}", 'volume_id': art['volume_id'],
                                'date': art['date'], 'art_no': art['art_no'], 'scan_page': art['scan_page'],
                                'list': kind, 'heading': head, 'name': name, 'persons': persons, 'address': address,
                                'trade': trade, 'note': note, 'london': london(address),
                                'raw': re.sub(r'\s+', ' ', raw)[:600]})
    print(f'wrote {n} entries to {out}')


if __name__ == '__main__':
    main()
