#!/usr/bin/env python3
"""Split each weekly issue of The Economist (ocr_13, Chandra 2 OCR) into its articles.

An issue of 1908-15 prints a table of contents: the leaders, the Notes on Business and Finance, the
Foreign and Colonial Correspondence, letters, reviews, company meetings and the Commercial Times
reports, each with its printed page. The contents table is the editors' own list of what counts as an
article, so it decides which headings start one:

- a heading that matches a title in the contents table starts an article;
- a section heading (Notes on Business and Finance, Company Meetings...) sets the section;
- in the Notes and the Correspondence, a run-in bold title (**The Tin Market.**—) starts an article;
- in Company Meetings, a heading naming a company starts a meeting report;
- any other heading is kept as a subhead of the article it falls in;
- after the Postscript to the produce report, the rest of the issue (prospectuses, notices,
  advertisements) is section 'back_matter'. The produce report itself is better read from
  parse_economist.py, which skips the advertisements printed inside it.

An issue with no contents table (the 1870 issue) falls back to: every heading starts an article.

The text before the contents table (advertisements) is skipped. The Bankers' Gazette and the stock and
price lists are kept as section 'statistics' and their tables are not read: the figures are Chandra's
and are not trusted (README). Tables inside articles are replaced by "[table]" and counted.

Usage:
  python3 scripts/parse_economist_articles.py --ocr-root /path/to/ocr_13 [--out build/economist]

Output (build/economist/, not committed):
  economist_articles.tsv.gz        one row per article
  economist_article_issues.tsv     one row per weekly issue: articles found, contents titles matched
"""
import argparse
import collections
import csv
import difflib
import gzip
import os
import re
import sys

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from parse_economist import LEADS_TSV, PAGE, issue_kind, load_leads, match_lead, printed_page  # noqa: E402

TOC_HEAD = re.compile(r'^(#{1,4}\s*)?\**\s*(TABLE OF )?CONTENTS\.?\**\s*$', re.I)
TD = re.compile(r'<td[^>]*>(.*?)</td>', re.S)
# Running heads, alone or glued to the heading that follows them on the page:
# "April 2, 1910.]THE ECONOMIST.713THE AUTONOMY OF FINLAND."  "714THE ECONOMIST.[April 2, 1910."
GLUED_HEAD = re.compile(r'^(?:\[?[A-Z][a-z]+\.? \d{1,2},? \d{4}\.?\]?\s*)?(?:\d{1,4}\s*)?THE ECONOMIST[.,]?\s*'
                        r'(?:\d{1,4})?\s*(?:\[?[A-Z][a-z]+\.? \d{1,2},? \d{4}\.?\]?)?\s*')
DATE_ONLY = re.compile(r'^\[?[A-Z][a-z]+\.? \d{1,2},? \d{4}\.?\]?$|^\d{1,4}$')
MD_HEAD = re.compile(r'^#{1,6}\s+(.+?)\s*$')
BOLD_LINE = re.compile(r'^\*\*([^*]{3,160}?)\*\*\s*[.:]?\s*$')
CAPS_LINE = re.compile(r'^([A-Z][A-Z0-9 ,.&\'’—–()\-]{7,159})\s*$')
RUN_IN = re.compile(r'^\*\*([^*]{3,140}?)\*\*\s*[.:]?\s*[—–]+\s*(.*)$')

SECTIONS = [
    ('notes', re.compile(r'^(NOTES ON BUSINESS AND FINANCE|BUSINESS NOTES)')),
    ('correspondence', re.compile(r'^(FOREIGN (AND|&) COLONIAL CORRESPONDENCE|FOREIGN CORRESPONDENCE|'
                                  r'COLONIAL CORRESPONDENCE)')),
    ('letters', re.compile(r'^LETTERS TO THE EDITOR')),
    ('reviews', re.compile(r'^(REVIEWS OF BOOKS|BOOKS RECEIVED)')),
    ('company_meetings', re.compile(r'^(COMPANY )?MEETINGS\b')),
    ('statistics', re.compile(r'^(THE )?BANKERS.? GAZETTE|^BANK RETURNS AND MONEY MARKET|^STOCK MARKET PRICES|'
                              r'^PRICES OF ENGLISH STOCKS|^BANKERS.? PRICE CURRENT')),
    ('commercial', re.compile(r'^(THE )?(WEEKLY )?COMMERCIAL TIMES')),
]
COMPANY = re.compile(r'\b(COMPANY|COMPANIES|LIMITED|LTD|BANK|BANKING|CORPORATION|RAILWAY|INSTITUTION|ASSOCIATION|'
                     r'SOCIETY|TRUST|ESTATES|PLANTATIONS|SYNDICATE|& CO)\b')


OWN = re.compile(r"^(THE )?(COMPANY|BANK|CORPORATION|SOCIETY)['’]S\b")   # "THE COMPANY'S GARDENS" is a subhead
# The produce report's dateline ("Mincing Lane, February 21."), sometimes after "For Reports of To-Day's
# Business ... see Postscript". Where the OCR lost the report's heading, the dateline starts it.
MINCING = re.compile(r"^\W*(?:For Reports of To-?Day.{0,90}?)?Mincing\s+lane,?\s+[A-Za-z]+\.?\s+\d{1,2}", re.I)
AFTER_PRODUCE_OK = re.compile(r'^(POSTSCRIPT|FRIDAY)', re.I)


def norm(s):
    s = s.upper().replace('&AMP;', 'AND').replace('&', 'AND').replace('’', "'")
    s = re.sub(r'\.{2,}.*$', '', s)          # contents dot leaders
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'^(THE|A|AN|MR|OUR) ', '', re.sub(r'\s+', ' ', s).strip())
    return s.strip()


TR = re.compile(r'<tr[^>]*>(.*?)</tr>', re.S)
STOP = {'THE', 'A', 'AN', 'AND', 'OF', 'IN', 'ON', 'TO', 'FOR', 'ITS', 'AT', 'BY', 'WITH', 'C'}


def parse_toc(lines, start):
    """Titles and printed pages from the contents table that follows line `start`.

    The table runs two or three columns of (title, page) side by side, so each column is read top to
    bottom. A title cell with no page and no bold is the first line of a title wrapped onto the next row.
    """
    i = start + 1
    while i < len(lines) and '<table' not in lines[i] and i < start + 8:
        i += 1
    if i >= len(lines) or '<table' not in lines[i]:
        return [], start
    buf = []
    while i < len(lines):
        buf.append(lines[i])
        if '</table>' in lines[i]:
            break
        i += 1
    rows = [TD.findall(r) for r in TR.findall('\n'.join(buf))]
    width = max((len(r) for r in rows), default=0)
    out = []
    for col in range(0, width - 1, 2):
        section, carry = '', ''
        for r in rows:
            if len(r) < col + 2:
                continue
            raw_title, page = r[col], re.sub(r'<[^>]+>', '', r[col + 1]).strip()
            bold = '<b>' in raw_title
            title = re.sub(r'<[^>]+>', '', raw_title).replace('&amp;', '&').strip()
            if not title:
                continue
            title = re.sub(r'\s*\.{2,}\s*\d*\s*$', '', title).strip()
            if not re.search(r'\d', page):
                if bold or title.endswith(('—', '–')):
                    section, carry = title.rstrip('—–- '), ''
                    out.append({'title': title, 'page': '', 'header': True, 'section': section})
                elif title.endswith('-'):                    # "Naval Ex-" / "penditure"
                    carry = (carry + ' ' + title[:-1]).strip() + '\u0000'
                else:
                    carry = (carry + ' ' + title).strip()
                continue
            joined = (carry.replace('\u0000', '') + title) if carry.endswith('\u0000') else (carry + ' ' + title)
            out.append({'title': joined.strip(), 'page': re.sub(r'\D', '', page),
                        'header': False, 'section': section})
            carry = ''
    return out, i


def stem(w):
    """MARKETS -> MARKET, so "Produce Markets" (contents) meets "PRODUCE MARKET" (heading)."""
    return w[:-1] if len(w) > 4 and w.endswith('S') and not w.endswith(('SS', 'US', 'IS')) else w


def tokens(s):
    return {stem(w) for w in norm(s).split() if w not in STOP}


def toc_match(heading, toc_norms, used=()):
    h = norm(heading)
    if len(h) < 4:
        return None
    first = norm(re.split(r'\s*[—–]+\s*', heading.strip('*# '))[0])   # "FRANCE—THE TARIFF LAW—..."
    ht = tokens(heading)
    best, score = None, 0.0
    for idx, t in toc_norms:
        if not t or idx in used:
            continue
        if h == t or first == t or (len(t) >= 12 and (h.startswith(t) or t.startswith(h) and len(h) >= 12)):
            return idx
        tt = {stem(w) for w in t.split() if w not in STOP}
        if len(tt) >= 2 and tt <= ht:
            return idx
        r = difflib.SequenceMatcher(None, h, t).ratio()
        if r > score:
            best, score = idx, r
    return best if score >= 0.82 else None


def section_of(heading):
    h = norm(heading)
    h = re.sub(r'^(THE )', '', h)
    for name, rx in SECTIONS:
        if rx.search(h) or rx.search('THE ' + h):
            return name
    return None


def clean_heading(line):
    s = line.strip()
    m = MD_HEAD.match(s)
    if m:
        s = m.group(1)
    s = re.sub(r'\\\*$', '', s).strip()
    s = s.strip('*').strip()
    return s


def heading_kind(line):
    """'md', 'bold', 'caps' for a standalone heading line, or None."""
    s = line.strip()
    if not s or s.startswith('<') or len(s) > 170:
        return None
    if MD_HEAD.match(s):
        return 'md'
    if BOLD_LINE.match(s):
        return 'bold'
    if CAPS_LINE.match(s) and sum(c.isalpha() for c in s) >= 6 and len(s.split()) >= 2:
        return 'caps'
    return None


LEADS = load_leads(LEADS_TSV)
# a produce paragraph's opening lead: "LINSEED.—", "**RAPESEED** quiet", "**COFFEE.**—"
LEAD_LINE = re.compile(r"^\**([A-Z][A-Z &'’-]{2,40}?)\.?\**\s*(?:[.]?\s*[—–]|\s+(?=[a-z]))")


def is_produce(title):
    """The Mincing Lane report ("Foreign and Colonial Produce Markets"), not a company with Produce in its name."""
    return bool(re.search(r'PRODUCE\s+MARKET', title.upper()))


def squash(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def load_produce_keys(path):
    """volume_id -> the opening of each produce-market paragraph that parse_economist.py found. The report
    runs on in columns beside the stock tables, so its later paragraphs can fall under a table's heading."""
    keys = collections.defaultdict(list)
    if os.path.exists(path):
        with gzip.open(path, 'rt', encoding='utf-8') as fh:
            for r in csv.DictReader(fh, delimiter='\t'):
                k = squash(r['text'])[:50]
                if len(k) >= 40:
                    keys[r['volume_id']].append(k)
    return keys


def parse_issue(path, volume_id, produce_keys=()):
    with gzip.open(path, 'rt', encoding='utf-8') as fh:
        raw = fh.read().split('\n')
    # page of each line, printed page of each scan page
    page_of, pages, cur, buf = [], {}, 0, []
    for ln in raw:
        m = PAGE.match(ln.strip())
        if m:
            pages[cur] = buf
            cur, buf = int(m.group(1)), []
            page_of.append(None)
            continue
        buf.append(ln)
        page_of.append(cur)
    pages[cur] = buf
    printed = {p: printed_page(v) for p, v in pages.items()}

    toc, start = [], 0
    for i, ln in enumerate(raw[:600]):
        if TOC_HEAD.match(ln.strip()):
            toc, end = parse_toc(raw, i)
            start = end + 1 if toc else i + 1
            break
    toc_norms = [(k, norm(t['title'])) for k, t in enumerate(toc) if not t['header']]
    has_toc = bool(toc_norms)

    arts, art, section = [], None, 'leader'
    in_table = False
    produce_seen = False
    matched = set()

    def add(a, part, i):
        """Append a line to article a, with a page marker where a new scan page begins."""
        p = page_of[i]
        if p is not None and p != a['last_page']:
            a['parts'].append(PAGE_MARK.format(p))
            a['last_page'] = p
        a['parts'].append(part)

    def new_article(title, kind, i, toc_idx):
        nonlocal art
        p = page_of[i] or 0
        art = {'title': title, 'section': section, 'heading_kind': kind, 'scan_page': p,
               'printed_page': printed.get(p, ''), 'last_page': p,
               'toc_title': toc[toc_idx]['title'] if toc_idx is not None else '',
               'toc_page': toc[toc_idx]['page'] if toc_idx is not None else '',
               'subheads': [], 'parts': [], 'n_tables': 0}
        arts.append(art)

    for i in range(start, len(raw)):
        ln = raw[i]
        if page_of[i] is None:
            continue
        s = ln.strip()
        if in_table:
            if '</table>' in s:
                in_table = False
            continue
        if s.startswith('<table'):
            if art is not None:
                art['n_tables'] += 1
                add(art, '[table]', i)
            in_table = '</table>' not in s
            continue
        if not s:
            continue
        if 'THE ECONOMIST' in s:
            rest = GLUED_HEAD.sub('', s, count=1).strip()
            if rest == s or not rest:
                if rest == s and len(s) > 60:
                    pass  # prose that mentions the paper
                else:
                    continue
            else:
                s = rest
        if DATE_ONLY.match(s):
            continue
        if (produce_keys and len(s) > 60 and section in ('commercial', 'statistics', 'company_meetings', 'back_matter')
                and (art is None or not is_produce(art['title']))):
            q = squash(s)[:400]
            pa = next((x for x in reversed(arts) if is_produce(x['title'])), None)
            lm = LEAD_LINE.match(s)
            by_lead = pa is not None and lm and match_lead(lm.group(1), LEADS)[1] is not None
            if by_lead or any(k in q for k in produce_keys):
                if pa is None:
                    keep = art
                    idx = next((k for k, n in toc_norms if 'PRODUCE MARKET' in n and k not in matched), None)
                    if idx is not None:
                        matched.add(idx)
                    new_article('FOREIGN AND COLONIAL PRODUCE MARKET', 'produce_paragraph', i, idx)
                    pa, art = art, keep if keep is not None else art
                add(pa, s, i)
                continue
        if (MINCING.match(s) and section in ('commercial', 'statistics') and not produce_seen
                and (art is None or not is_produce(art['title']))):
            idx = next((k for k, n in toc_norms if 'PRODUCE MARKET' in n and k not in matched), None)
            if idx is not None:
                matched.add(idx)
            new_article('FOREIGN AND COLONIAL PRODUCE MARKET', 'dateline', i, idx)
            add(art, s, i)
            continue
        kind = heading_kind(s)
        run_in = RUN_IN.match(s) if not kind else None
        if kind:
            title = clean_heading(s)
            sec = section_of(title)
            idx = toc_match(title, toc_norms, matched) if has_toc else None
            if sec:
                if idx is not None:
                    matched.add(idx)
                section = sec
                # the section heading may itself be a contents title (Notes on Business and Finance—)
                art = None
                continue
            if re.match(r'^POSTSCRIPT', title, re.I) and section == 'commercial':
                produce_seen = True
                # the produce report's Postscript, printed after the Price Current tables, belongs to it
                pa = next((x for x in reversed(arts) if is_produce(x['title'])), None)
                if pa is not None:
                    art = pa
            elif produce_seen and idx is None and section != 'back_matter' and not AFTER_PRODUCE_OK.match(title):
                # after the produce report: prospectuses, notices and advertisements
                section = 'back_matter'
                new_article(title, kind, i, None)
                continue
            if section in ('commercial', 'statistics', 'back_matter'):
                # Commercial Times reports and the statistics: a contents title starts a report,
                # other headings are subheads (the produce report's leads stay inside it).
                if idx is not None or not has_toc:
                    if idx is not None:
                        matched.add(idx)
                    new_article(title, kind, i, idx)
                elif art is not None:
                    art['subheads'].append(title)
                    add(art, '§ ' + title, i)
                else:
                    new_article(title, kind, i, None)
                continue
            if section == 'company_meetings':
                if (COMPANY.search(title.upper()) and not OWN.match(title.upper())) or idx is not None or art is None:
                    if idx is not None:
                        matched.add(idx)
                    new_article(title, kind, i, idx)
                else:
                    art['subheads'].append(title)
                    add(art, '§ ' + title, i)
                continue
            if idx is not None or not has_toc or art is None:
                if idx is not None:
                    matched.add(idx)
                new_article(title, kind, i, idx)
            else:
                art['subheads'].append(title)
                add(art, '§ ' + title, i)
            continue
        if run_in and section in ('notes', 'correspondence', 'letters', 'reviews', 'leader'):
            title = run_in.group(1).strip().rstrip('.')
            idx = toc_match(title, toc_norms, matched) if has_toc else None
            if section in ('notes', 'correspondence') or idx is not None:
                if idx is not None:
                    matched.add(idx)
                new_article(title, 'run_in', i, idx)
                add(art, run_in.group(2), i)
                continue
        if art is None:
            continue
        add(art, s.replace('**', ''), i)

    # recall of the contents table: (index, title) of each title that is not a section header
    toc_titles = [(k, t['title']) for k, t in enumerate(toc) if not t['header']]
    return arts, toc_titles, matched


PAGE_MARK = '⟦p{}⟧'
END_SENT = re.compile(r'[.?!:;"”’)\]]$')


def join_paragraphs(parts):
    """One paragraph per line of text. A line that runs on across a page break (no closing stop, next
    line in lower case) is joined to it, a hyphen at the break closed up. Subheads start with '§ ',
    tables are '[table]', and ⟦pN⟧ marks where scan page N begins (inline when mid-paragraph)."""
    paras, pending = [], ''
    for part in parts:
        part = re.sub(r'\s+', ' ', part).strip()
        if not part:
            continue
        if part.startswith('⟦p'):
            pending += part
            continue
        if paras and pending and not paras[-1].startswith(('§ ', '[table]')) and \
                not END_SENT.search(paras[-1]) and part[:1].islower():
            sep = '' if paras[-1].endswith('-') else ' '
            paras[-1] = (paras[-1][:-1] if sep == '' else paras[-1]) + sep + pending + part
        elif paras and not paras[-1].startswith(('§ ', '[table]')) and not END_SENT.search(paras[-1]) \
                and part[:1].islower():
            paras[-1] += ' ' + part
        else:
            paras.append(pending + part if pending else part)
        pending = ''
    return '\n'.join(paras)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ocr-root', required=True)
    ap.add_argument('--out', default=os.path.join(os.path.dirname(HERE), 'build', 'economist'))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    # run parse_economist.py first: its produce paragraphs tell which lines belong to the produce report
    produce_keys = load_produce_keys(os.path.join(a.out, 'economist_produce_paragraphs.tsv.gz'))
    with open(os.path.join(a.ocr_root, 'manifest', 'volumes.tsv'), encoding='utf-8') as fh:
        vols = list(csv.DictReader(fh, delimiter='\t'))
    cols = ['volume_id', 'date', 'year', 'art_no', 'section', 'title', 'toc_title', 'toc_page', 'heading_kind',
            'scan_page', 'last_scan_page', 'printed_page', 'n_subheads', 'subheads', 'n_tables', 'chars', 'text']
    icols = ['volume_id', 'date', 'year', 'has_toc', 'toc_titles', 'toc_matched', 'articles', 'articles_in_toc',
             'unmatched_toc_titles']
    n_art = 0
    with gzip.open(os.path.join(a.out, 'economist_articles.tsv.gz'), 'wt', encoding='utf-8', newline='') as fo, \
            open(os.path.join(a.out, 'economist_article_issues.tsv'), 'w', encoding='utf-8', newline='') as fi:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n')
        wi = csv.DictWriter(fi, icols, delimiter='\t', lineterminator='\n')
        w.writeheader()
        wi.writeheader()
        for v in vols:
            path = os.path.join(a.ocr_root, v['text_path'])
            if not os.path.exists(path):
                continue
            with gzip.open(path, 'rt', encoding='utf-8') as fh:
                first = fh.read(4000)
            if issue_kind(v['volume_id'], first) != 'weekly':
                continue
            arts, toc_titles, matched = parse_issue(path, v['volume_id'], produce_keys.get(v['volume_id'], ()))
            for k, art in enumerate(arts, 1):
                text = join_paragraphs(art['parts'])
                w.writerow({'volume_id': v['volume_id'], 'date': v['date'], 'year': v['year'], 'art_no': k,
                            'section': art['section'], 'title': art['title'], 'toc_title': art['toc_title'],
                            'toc_page': art['toc_page'], 'heading_kind': art['heading_kind'],
                            'scan_page': art['scan_page'], 'last_scan_page': art['last_page'],
                            'printed_page': art['printed_page'], 'n_subheads': len(art['subheads']),
                            'subheads': ' | '.join(art['subheads'])[:2000], 'n_tables': art['n_tables'],
                            'chars': len(text), 'text': text})
            n_art += len(arts)
            wi.writerow({'volume_id': v['volume_id'], 'date': v['date'], 'year': v['year'],
                         'has_toc': int(bool(toc_titles)), 'toc_titles': len(toc_titles),
                         'toc_matched': len(matched), 'articles': len(arts),
                         'articles_in_toc': sum(1 for x in arts if x['toc_title']),
                         'unmatched_toc_titles': ' | '.join(t for k, t in toc_titles if k not in matched)})
    print(f'wrote {n_art} articles to {a.out}')


if __name__ == '__main__':
    main()
