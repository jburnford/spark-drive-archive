#!/usr/bin/env python3
"""Link London Gazette partnership notices that concern the same firm.

Reads build/firms/lg_partnership_records.tsv.gz (scripts/firms_gazette_partnerships.py) and
layer2_llm/firms/curated_firm_links.tsv; writes

  build/firms/firm_notices.tsv.gz   one row per notice: firm_id, printing_of, how it joined
  build/firms/firms.tsv.gz          one row per firm: styles, partners, trades, streets, towns, years
  build/firms/firm_link_pairs.tsv.gz  every accepted link with its evidence
  build/firms/firm_link_queue.tsv   pairs held back for review (rule 2 of PLAN.md and shared-partner moves)

Rules (layer2_llm/firms/PLAN.md, "Identity"):
  0. The same notice printed twice (same partners, same dissolution or dating date, within a year): one notice.
  1. Same firm style and same town, plus a shared partner, the same street, or (for a style that is not a bare
     "Surname and Co") the same trade within 40 years: the same firm.
  2. Same firm style and town with none of these: kept apart and queued.
  3. A different town: never linked.
  4. A partner named in full (forename and surname) in both notices, at the same street: the same firm, whatever
     its style (a dissolution keeps the firm with its continuing partners).
     The same partner with the same trade but no shared street: queued (a move, or a namesake).
  5. A notice with no style, no street and no full partner name: never linked by rule.
Curated decisions (same / different) override the rules.
"""
import collections
import csv
import gzip
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REC = ROOT / 'build/firms/lg_partnership_records.tsv.gz'
CURATED = ROOT / 'layer2_llm/firms/curated_firm_links.tsv'
REGISTER = ROOT / 'layer2_llm/firms/firm_id_register.tsv'
OUT = ROOT / 'build/firms'

csv.field_size_limit(sys.maxsize)

# ---------- people ----------
FORENAME_ABBREV = {
    'wm': 'william', 'will': 'william', 'jno': 'john', 'thos': 'thomas', 'chas': 'charles', 'geo': 'george',
    'jas': 'james', 'saml': 'samuel', "sam'l": 'samuel', 'robt': 'robert', 'richd': 'richard', 'edw': 'edward',
    'edwd': 'edward', 'benj': 'benjamin', 'benjn': 'benjamin', 'jos': 'joseph', 'fredk': 'frederick',
    'fred': 'frederick', 'hy': 'henry', 'danl': 'daniel', 'dan': 'daniel', 'alexr': 'alexander',
    'alex': 'alexander', 'nathl': 'nathaniel', 'nath': 'nathaniel', 'w m': 'william', 'xtopher': 'christopher',
    'chris': 'christopher', 'abm': 'abraham', 'isc': 'isaac', 'josh': 'joshua', 'andw': 'andrew', 'and': 'andrew',
    'michl': 'michael', 'matt': 'matthew', 'mattw': 'matthew', 'phil': 'philip', 'steph': 'stephen',
}
TITLES = re.compile(r"^(?:sir|dr|rev|mr|mrs|messrs|captain|capt|colonel|col|major|lieut|lieutenant|the|hon|honourable)\.?\s+", re.I)
SUFFIX = re.compile(r"\s*,?\s*\b(?:the\s+)?(junior|senior|younger|elder|jun|sen|jr|sr|junr|senr)\b\.?\s*$", re.I)
SUFFIX_NORM = {'junior': 'jun', 'jun': 'jun', 'jr': 'jun', 'junr': 'jun', 'younger': 'jun',
               'senior': 'sen', 'sen': 'sen', 'sr': 'sen', 'senr': 'sen', 'elder': 'sen'}
NOT_PERSON = re.compile(r"(?i)\b(?:company|estate|affairs|lottery|reward|hall|history|pounds|bank|society)\b")


def person_key(raw):
    """(full_key, initial_key) or None. full_key needs a written-out forename."""
    s = raw.strip().strip(',.')
    if not s or NOT_PERSON.search(s):
        return None
    suffix = ''
    m = SUFFIX.search(s)
    if m:
        suffix = SUFFIX_NORM[m.group(1).lower()]
        s = s[:m.start()]
    while True:
        t = TITLES.sub('', s)
        if t == s:
            break
        s = t
    s = s.replace("M'", 'Mac').replace('Mc', 'Mac')
    words = [w for w in re.split(r"[\s.]+", s.lower()) if w]
    words = [w for w in words if re.fullmatch(r"[a-z'\-]+", w)]
    if len(words) < 2:
        return None
    sur = words[-1].replace("'", '')
    fore = [FORENAME_ABBREV.get(w, w) for w in words[:-1]]
    if len(sur) < 2:
        return None
    first = fore[0]
    initial = f"{first[0]} {sur}" + (f" {suffix}" if suffix else '')
    full = None
    if len(first) > 1:
        full = ' '.join(fore + [sur]) + (f" {suffix}" if suffix else '')
    return full, initial, sur


def partner_list(s):
    out, seen = [], set()
    for p in s.split('; '):
        # "Artley. James Light": a signature run into the next name
        for q in re.split(r"(?<=[a-z]{2})\.\s+(?=[A-Z][a-z])", p):
            k = person_key(q)
            # one person per full name ("Alfred Knight" and "Ambrose Knight" are two A. Knights); a bare
            # initial counts once
            key = k and (k[0] or k[1])
            if k and key not in seen:
                seen.add(key)
                out.append((q.strip(), k))
    return out


# ---------- firm styles ----------
STYLE_CUT = re.compile(r"(?i),?\s+(?:of|at|in)\s+(?:no\.|\d|the\s+(?:city|county|parish|borough|town)|[A-Z][a-z]+[-\s](?:street|road|lane|square|place|row|hill|yard|court|buildings|wharf))|,\s+(?:\d|no\.)")


def style_key(firm):
    s = firm.strip()
    if not s:
        return ''
    m = STYLE_CUT.search(s)
    if m:
        s = s[:m.start()]
    s = s.lower().replace('&', ' and ')
    s = re.sub(r"\bcompany\b|\bcomp\b", 'co', s)
    s = re.sub(r"\bbrothers\b|\bbros\b", 'bros', s)
    s = re.sub(r"\bsons\b", 'son', s)
    s = re.sub(r"\blimited\b|\bltd\b", '', s)
    s = re.sub(r"^the\s+", '', s)
    s = s.replace("m'", 'mac').replace('mc', 'mac')
    s = re.sub(r"[^a-z ]+", ' ', s)
    s = re.sub(r"\s+", ' ', s).strip()
    return s if len(s) >= 4 else ''


GENERIC_STYLE = re.compile(r"^(?:[a-z]+ )?(?:[a-z]\s)*[a-z]+ (?:and (?:co|son|bros)|bros)$")


def generic(style):
    """'smith and co', 'james smith and co', 'j smith and son': too common to link on trade alone."""
    return bool(GENERIC_STYLE.match(style))


# ---------- streets and towns ----------
STREET_WORDS = (r"street|st|road|lane|square|place|row|hill|yard|court|buildings|wharf|walk|terrace|gardens|"
                r"alley|passage|market|cheapside|strand|poultry|minories|cornhill|holborn|piccadilly|bishopsgate|"
                r"aldgate|houndsditch|broadway|crescent|parade|grove|green|rents|chambers|bridge|quay|dock|"
                r"wall|gate|hythe|circus|exchange|inn|close|mews|fields|park|steps|stairs")
STREET = re.compile(rf"(?i)\b((?:(?:saint|st\.?|great|little|upper|lower|old|new|north|south|east|west|high|"
                    rf"[a-z][a-z']+)[\s-]+){{0,3}}(?:{STREET_WORDS}))\b")
SKIP_STREET = re.compile(r"(?i)^(?:in the|of the|and|the|at|no|nos|in|of|on|near|county|city|parish|borough)\b")
SINGLE_STREETS = {'cheapside', 'strand', 'poultry', 'minories', 'cornhill', 'holborn', 'piccadilly', 'bishopsgate',
                  'aldgate', 'houndsditch', 'broadway'}


def street_key(addr):
    if not addr:
        return ''
    a = re.split(r"(?i),?\s+in the (?:city|county|parish|borough)|,\s*london\b", addr)[0]
    for m in STREET.finditer(a):
        s = m.group(1).lower().replace('-', ' ')
        s = re.sub(r"\bst\.?\s*$", 'street', s)
        s = re.sub(r"^st\.?\s+", 'saint ', s)
        s = re.sub(r"\s+", ' ', s).strip()
        words = s.split()
        while words and SKIP_STREET.match(words[0]):
            words = words[1:]
        if not words:
            continue
        if len(words) == 1 and words[0] not in SINGLE_STREETS:
            continue
        if words[-1] in ('street', 'road', 'lane', 'place') and len(words) < 2:
            continue
        return ' '.join(words)
    return ''


PLACE_NAME = r"[A-Z][A-Za-z'\-]+(?:[\s-](?:le|upon|on|in|under|de|la)?[\s-]?[A-Z][A-Za-z'\-]+){0,2}"
TOWN_OF = re.compile(rf"\bin the (?:[Cc]ity|[Tt]own|[Bb]orough) of ({PLACE_NAME})")
PARISH_OF = re.compile(rf"\bin the (?:[Pp]arish|[Tt]ownship) of ({PLACE_NAME})")
TOWN_BEFORE_COUNTY = re.compile(rf"(?:^|,\s*|\bin\s+|\bat\s+|\bof\s+)({PLACE_NAME}),?\s+(?:near\s+{PLACE_NAME},?\s+)?in the (?:(?:[Ww]est|[Ee]ast|[Nn]orth) [Rr]iding of the )?[Cc]ounty\b")
LAST_PIECE = re.compile(rf"(?:^|,\s*)({PLACE_NAME})\s*$")
STREETISH = re.compile(rf"(?i)\b(?:{STREET_WORDS}|mills?|works|farm|colliery|saint|st)\b")


def town_key(rec):
    if rec['london'] == 'yes':
        return 'london'
    if rec['london'] == 'outer':
        return 'outer middlesex'
    a = rec['address']
    if not a:
        return ''
    for rx in (TOWN_OF, TOWN_BEFORE_COUNTY, PARISH_OF, LAST_PIECE):
        hits = [h for h in rx.findall(a) if not STREETISH.search(h)]
        if hits:
            t = hits[-1].lower()
            if t in ('london', 'westminster', 'southwark', 'middlesex'):
                return ''
            return t
    return ''


# ---------- trades ----------
TRADE_STOP = {'and', 'of', 'the', 'in', 'or', 'a', 'as', 'general', 'at', 'co', 'company', 'their', 'business',
              'trade', 'trades', 'carrying', 'on', 'with', 'to', 'for', 'by'}


def trade_tokens(t):
    w = re.findall(r"[a-z]+", t.lower())
    out = set()
    for x in w:
        if x in TRADE_STOP or len(x) < 3:
            continue
        x = re.sub(r"(?:ers|ors|es|s)$", lambda m: {'ers': 'er', 'ors': 'or', 'es': 'e', 's': ''}[m.group(0)], x)
        out.add(x)
    return out


# Words that say what kind of trader, not what trade: ignored when deciding that two trades conflict.
TRADE_HEADS = {'manufacturer', 'merchant', 'dealer', 'maker', 'agent', 'wholesale', 'retail', 'warehouseman',
               'warehousemen', 'factor', 'broker', 'proprietor', 'importer', 'exporter', 'commission', 'seller',
               'manufacturing', 'trader', 'shopkeeper', 'keeper', 'contractor', 'worker'}


def trade_sim(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


# ---------- union-find ----------
class UF:
    """Union-find that refuses to join two firms placed in different towns."""
    def __init__(self, towns):
        self.p = list(range(len(towns)))
        self.towns = [{t} if t else set() for t in towns]

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b, force=False):
        a, b = self.find(a), self.find(b)
        if a == b:
            return True
        if not force and self.towns[a] and self.towns[b] and self.towns[a] != self.towns[b]:
            return False
        lo, hi = min(a, b), max(a, b)
        self.p[hi] = lo
        self.towns[lo] |= self.towns[hi]
        return True


def assign_ids(groups, recs):
    """Keep a firm's id from build to build (firm pages are published under it).

    firm_id_register.tsv lists every id given to a firm of two or more notices, with its notices. A firm keeps the
    registered id it shares most notices with. A new firm takes the id of its earliest notice (firm_lg<issue>_<offset>).
    An id whose notices have all gone to firms with other ids is kept as retired, with the id that took most of them,
    so an old address can be sent on. The register only grows: never edit or reorder it by hand.
    """
    reg = []
    if REGISTER.exists():
        with open(REGISTER, newline='') as f:
            reg = list(csv.DictReader(f, delimiter='\t'))
    notice_reg = collections.defaultdict(list)
    for r in reg:
        if r['status'] == 'live':
            for nid in r['notices'].split():
                notice_reg[nid].append(r['firm_id'])
    used, firm_id, members = set(), {}, {}
    order = sorted(groups.values(), key=lambda ids: -len(ids))   # bigger firms choose first
    for ids in order:
        votes = collections.Counter(f for i in ids for f in notice_reg.get(recs[i]['notice_id'], []))
        fid = next((f for f, _ in votes.most_common() if f not in used), None)
        if fid is None:
            fid = 'firm_' + recs[ids[0]]['notice_id']
            k = 2
            while fid in used or any(r['firm_id'] == fid for r in reg if r['status'] == 'retired'):
                fid = f"firm_{recs[ids[0]]['notice_id']}_{k}"
                k += 1
        used.add(fid)
        members[fid] = [recs[i]['notice_id'] for i in ids]
        for i in ids:
            firm_id[i] = fid
    # update the register: live ids with their notices now; retired ids with the id that took most of their notices
    by_notice = {recs[i]['notice_id']: f for i, f in firm_id.items()}
    out, seen = [], set()
    for r in reg:
        f = r['firm_id']
        seen.add(f)
        if f in members and len(members[f]) > 1:
            out.append({'firm_id': f, 'status': 'live', 'replaced_by': '', 'notices': ' '.join(members[f])})
        elif f in members:   # now a firm of one notice: still live under the same id
            out.append({'firm_id': f, 'status': 'live', 'replaced_by': '', 'notices': ' '.join(members[f])})
        else:
            took = collections.Counter(by_notice.get(n) for n in r['notices'].split() if by_notice.get(n))
            out.append({'firm_id': f, 'status': 'retired', 'notices': r['notices'],
                        'replaced_by': took.most_common(1)[0][0] if took else r.get('replaced_by', '')})
    # firms of one notice are registered too once a page is made for them (an Economist entry links to them)
    published = set()
    tags = ROOT / 'build/firms/economist_firm_tags.tsv'
    if tags.exists():
        with open(tags, newline='') as f:
            published = {r['notice_id'] for r in csv.DictReader(f, delimiter='\t') if r['notice_id']}
    for f, ns in members.items():
        if f not in seen and (len(ns) > 1 or published.intersection(ns)):
            out.append({'firm_id': f, 'status': 'live', 'replaced_by': '', 'notices': ' '.join(ns)})
    with open(REGISTER, 'w', newline='') as f:
        w = csv.DictWriter(f, ['firm_id', 'status', 'replaced_by', 'notices'], delimiter='\t', lineterminator='\n')
        w.writeheader()
        w.writerows(out)
    return firm_id


def load_curated():
    same, diff = [], set()
    if not CURATED.exists():
        return same, diff
    with open(CURATED, newline='') as f:
        for r in csv.DictReader(f, delimiter='\t'):
            if r['decision'] == 'same':
                same.append((r['notice_a'], r['notice_b']))
            elif r['decision'] == 'different':
                diff.add(frozenset((r['notice_a'], r['notice_b'])))
    return same, diff


def main():
    with gzip.open(REC, 'rt', newline='') as f:
        recs = list(csv.DictReader(f, delimiter='\t'))
    recs.sort(key=lambda r: (r['date'] and r['year'], int(r['issue']), int(r['notice_id'].split('_')[1])))
    n = len(recs)
    idx = {r['notice_id']: i for i, r in enumerate(recs)}
    for r in recs:
        r['_partners'] = partner_list(r['partners'])
        r['_full'] = {k[0] for _, k in r['_partners'] if k[0]}
        r['_init'] = {k[1] for _, k in r['_partners']}
        r['_sur'] = {k[2] for _, k in r['_partners']}
        r['_style'] = style_key(r['firm'])
        r['_street'] = street_key(r['address'])
        r['_town'] = town_key(r)
        r['_trade'] = trade_tokens(r['trade'])
        r['_year'] = int(r['year'])

    uf = UF([r['_town'] for r in recs])
    same_cur, diff_cur = load_curated()
    pairs, queue = [], []
    printing_of = {}

    def blocked(i, j):
        return frozenset((recs[i]['notice_id'], recs[j]['notice_id'])) in diff_cur

    def towns_ok(a, b):
        return not a['_town'] or not b['_town'] or a['_town'] == b['_town']

    # Rule 0: the same notice printed again within the year (same partners, same dates, even if both empty)
    by_print = collections.defaultdict(list)
    for i, r in enumerate(recs):
        if len(r['_init']) >= 2:
            by_print[(frozenset(r['_init']), r['dissolved_on'], r['dated'])].append(i)
    for key, ids in by_print.items():
        for j in ids[1:]:
            first = ids[0]
            gap = abs(recs[j]['_year'] - recs[first]['_year'])
            if gap <= (1 if (key[1] or key[2]) else 0) and not blocked(first, j):
                uf.union(first, j, force=True)
                printing_of[j] = first
                pairs.append((first, j, 'reprint', 'same partners and dates', 9))
    reprint = set(printing_of)
    own = [i for i in range(n) if i not in reprint]

    # How common is each full name and each street?
    name_n = collections.Counter(p for i in own for p in recs[i]['_full'])
    street_towns = collections.defaultdict(set)
    street_n = collections.Counter()
    for i in own:
        r = recs[i]
        if r['_street']:
            street_n[r['_street']] += 1
            street_towns[r['_street']].add(r['_town'] or '?')
    generic_street = {s for s, t in street_towns.items() if len(t - {'?'}) >= 3}

    def evidence(a, b):
        """Score the evidence two notices share beyond their style."""
        ev, score = [], 0
        # A partner whose surname is in the firm's style says little ("W. Wright" in Wright Brothers),
        # unless the full name is rare.
        in_style = set((a['_style'] + ' ' + b['_style']).split())
        full = a['_full'] & b['_full']
        rare = [p for p in full if name_n[p] <= 6]
        common = [p for p in full if p not in rare and p.split()[-1] not in in_style]
        inits = [p for p in (a['_init'] & b['_init']) if p.split()[1] not in in_style]
        if rare:
            score += 2
            ev.append('partner ' + sorted(rare)[0])
        elif common:
            score += 1
            ev.append('common partner ' + sorted(common)[0])
        elif inits and not full:
            score += 1
            ev.append('partner initial ' + sorted(inits)[0])
        if a['_street'] and a['_street'] == b['_street']:
            g = a['_street'] in generic_street
            score += 1 if g else 2
            ev.append(('common street ' if g else 'street ') + a['_street'])
        ts = trade_sim(a['_trade'], b['_trade'])
        if ts >= 0.5:
            score += 1
            ev.append(f'trade {ts:.2f}')
        # Two printed trades with no word in common: a different business, unless at the same premises
        # under the same style (checked by the callers).
        sa, sb = a['_trade'] - TRADE_HEADS, b['_trade'] - TRADE_HEADS
        conflict = bool(sa and sb and not (sa & sb))
        return score, ev, bool(rare or common), ts, conflict

    cands = {}

    # Rules 1-2: the same style in the same town
    by_style = collections.defaultdict(list)
    for i in own:
        if recs[i]['_style']:
            by_style[recs[i]['_style']].append(i)
    for style, ids in by_style.items():
        if len(ids) < 2:
            continue
        sw = 1 if generic(style) else 2
        for x in range(len(ids)):
            a = recs[ids[x]]
            for y in range(x + 1, len(ids)):
                b = recs[ids[y]]
                if not towns_ok(a, b) or (not a['_town'] and not b['_town']) or blocked(ids[x], ids[y]):
                    continue
                gap = abs(a['_year'] - b['_year'])
                score, ev, full, ts, conflict = evidence(a, b)
                if gap > 40 and not full:
                    continue
                same_street = a['_street'] and a['_street'] == b['_street']
                if conflict and not same_street:
                    if gap <= 40:
                        queue.append((ids[x], ids[y], 'same style and town, different trades', '; '.join(ev) or '-'))
                    continue
                if sw + score >= 3:
                    cands[(ids[x], ids[y])] = ('style', '; '.join(['style'] + ev), sw + score, gap)
                elif gap <= 40:
                    queue.append((ids[x], ids[y], 'same style and town, too little else', '; '.join(ev) or '-'))

    # Rule 4: a partner named in full, with the same street
    by_person = collections.defaultdict(list)
    for i in own:
        for p in recs[i]['_full']:
            by_person[p].append(i)
    for p, ids in by_person.items():
        if len(ids) < 2 or len(ids) > 80:
            continue
        for x in range(len(ids)):
            a = recs[ids[x]]
            for y in range(x + 1, len(ids)):
                b = recs[ids[y]]
                if (ids[x], ids[y]) in cands or not towns_ok(a, b) or blocked(ids[x], ids[y]):
                    continue
                gap = abs(a['_year'] - b['_year'])
                if gap > 50:
                    continue
                score, ev, full, ts, conflict = evidence(a, b)
                has_street = a['_street'] and a['_street'] == b['_street']
                if has_street and score >= 3 and not conflict:
                    cands[(ids[x], ids[y])] = ('partner+street', '; '.join(ev), score, gap)
                elif ts >= 0.5 and a['_town'] and a['_town'] == b['_town']:
                    queue.append((ids[x], ids[y], 'same partner and trade, no shared street', '; '.join(ev)))

    refused = 0
    for (i, j), (how, ev, score, gap) in sorted(cands.items(), key=lambda kv: (-kv[1][2], kv[1][3])):
        if uf.union(i, j):
            pairs.append((i, j, how, ev, score))
        else:
            refused += 1

    for a, b in same_cur:
        if a in idx and b in idx:
            uf.union(idx[a], idx[b], force=True)
            pairs.append((idx[a], idx[b], 'curated', 'curated_firm_links.tsv', 9))
    print('links refused (would join two towns):', refused)

    # ---------- outputs ----------
    groups = collections.defaultdict(list)
    for i in range(n):
        groups[uf.find(i)].append(i)
    firm_id = assign_ids(groups, recs)
    joined_by = {}
    for a, b, how, ev, sc in pairs:
        joined_by.setdefault(b, how)
        joined_by.setdefault(a, how)

    with gzip.open(OUT / 'firm_notices.tsv.gz', 'wt', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['notice_id', 'firm_id', 'printing_of', 'joined_by', 'year', 'date', 'style', 'style_key',
                    'partners', 'trade', 'address', 'street_key', 'town_key', 'london', 'retiring', 'continuing',
                    'source_url'])
        for i, r in enumerate(recs):
            w.writerow([r['notice_id'], firm_id[i], recs[printing_of[i]]['notice_id'] if i in printing_of else '',
                        joined_by.get(i, ''), r['year'], r['date'], r['firm'], r['_style'], r['partners'],
                        r['trade'], r['address'], r['_street'], r['_town'], r['london'], r['retiring'],
                        r['continuing'], r['source_url']])

    with gzip.open(OUT / 'firm_link_pairs.tsv.gz', 'wt', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['notice_a', 'notice_b', 'rule', 'evidence', 'score', 'year_a', 'year_b', 'style_a', 'style_b',
                    'partners_a', 'partners_b', 'trade_a', 'trade_b', 'address_a', 'address_b'])
        for a, b, how, ev, sc in pairs:
            A, B = recs[a], recs[b]
            w.writerow([A['notice_id'], B['notice_id'], how, ev, sc, A['year'], B['year'], A['firm'], B['firm'],
                        A['partners'], B['partners'], A['trade'], B['trade'], A['address'], B['address']])

    with open(OUT / 'firm_link_queue.tsv', 'w', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['notice_a', 'notice_b', 'reason', 'evidence', 'year_a', 'year_b', 'style_a', 'style_b',
                    'partners_a', 'partners_b', 'trade_a', 'trade_b', 'address_a', 'address_b'])
        for a, b, why, ev in queue:
            if uf.find(a) == uf.find(b):
                continue
            A, B = recs[a], recs[b]
            w.writerow([A['notice_id'], B['notice_id'], why, ev, A['year'], B['year'], A['firm'], B['firm'],
                        A['partners'], B['partners'], A['trade'], B['trade'], A['address'], B['address']])

    with gzip.open(OUT / 'firms.tsv.gz', 'wt', newline='') as f:
        w = csv.writer(f, delimiter='\t', lineterminator='\n')
        w.writerow(['firm_id', 'n_notices', 'n_printings', 'first_year', 'last_year', 'town', 'london', 'styles',
                    'partners', 'trades', 'streets', 'notices'])
        for root, ids in sorted(groups.items(), key=lambda kv: kv[1][0]):
            rs = [recs[i] for i in ids]
            own = [recs[i] for i in ids if i not in printing_of]
            years = [r['_year'] for r in rs]

            def spans(vals):
                d = {}
                for v, y in vals:
                    if v:
                        lo, hi = d.get(v, (y, y))
                        d[v] = (min(lo, y), max(hi, y))
                return ' | '.join(f"{v} ({lo}{'' if lo == hi else '–' + str(hi)})" for v, (lo, hi) in d.items())
            persons = []
            for r in rs:
                for raw, k in r['_partners']:
                    persons.append((raw, r['_year']))
            pseen, pspan = {}, {}
            for raw, y in persons:
                k = person_key(raw)[1]
                if k not in pseen:
                    pseen[k] = raw
                lo, hi = pspan.get(k, (y, y))
                pspan[k] = (min(lo, y), max(hi, y))
            pstr = ' | '.join(f"{pseen[k]} ({lo}{'' if lo == hi else '–' + str(hi)})" for k, (lo, hi) in pspan.items())
            towns = collections.Counter(r['_town'] for r in rs if r['_town'])
            lon = collections.Counter(r['london'] for r in rs)
            london = 'yes' if lon['yes'] else ('outer' if lon['outer'] else ('no' if lon['no'] else 'unknown'))
            w.writerow([firm_id[ids[0]], len(own), len(rs) - len(own), min(years), max(years),
                        towns.most_common(1)[0][0] if towns else '', london,
                        spans((r['firm'], r['_year']) for r in rs), pstr,
                        spans((r['trade'], r['_year']) for r in rs),
                        spans((r['_street'], r['_year']) for r in rs),
                        ' '.join(r['notice_id'] for r in rs)])

    sizes = collections.Counter(len([i for i in ids if i not in printing_of]) for ids in groups.values())
    multi = sum(1 for ids in groups.values() if len([i for i in ids if i not in printing_of]) > 1)
    print(f'{n} notices, {len(reprint)} repeated printings, {len(groups)} firms, {multi} with 2+ notices')
    print('pairs by rule:', collections.Counter(p[2] for p in pairs))
    print('queue:', len(queue))
    print('largest:', sorted(sizes.items())[-8:])


if __name__ == '__main__':
    main()
