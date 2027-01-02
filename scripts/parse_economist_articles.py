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
from parse_economist import LEADS_TSV, PAGE, PRODUCE_TITLE, issue_kind, load_leads, match_lead, norm_lead, printed_page  # noqa: E402

TOC_HEAD = re.compile(r'^(#{1,4}\s*)?\**\s*(TABLE OF )?CONTENTS[.,:]*\**\s*$', re.I)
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

# Department headings. The names changed on 18 November 1916 (Notes on Business and Finance became Business Notes;
# Foreign and Colonial, Overseas Correspondence; the Commercial Times, Commercial Reports) and on 14 January 1922
# (Business Notes became Notes of the Week).
SECTIONS = [
    ('notes', re.compile(r'^(NOTES ON BUSINESS AND FINANCE|BUSINESS NOTES|NOTES OF THE WEEK$)')),
    ('correspondence', re.compile(r'^(FOREIGN (AND|&) COLONIAL CORRESPONDENCE|FOREIGN CORRESPONDENCE|'
                                  r'COLONIAL CORRESPONDENCE|OVERSEAS CORRESPONDENCE)')),
    ('letters', re.compile(r'^LETTERS TO THE EDITOR')),
    ('reviews', re.compile(r'^(REVIEWS OF BOOKS|BOOKS RECEIVED|BOOKS AND PUBLICATIONS$)')),
    ('company_meetings', re.compile(r'^(COMPANY )?MEETINGS\b')),
    ('new_issues', re.compile(r'^(NEW CAPITAL ISSUES|NEW LOANS AND NEW (COS?|COMPANIES)|NEW ISSUES)$')),
    ('statistics', re.compile(r'^(THE )?BANKERS.? GAZETTE|^BANK RETURNS AND MONEY MARKET|^STOCK MARKET PRICES|'
                              r'^PRICES OF ENGLISH STOCKS|^BANKERS.? PRICE CURRENT|^PUBLIC INCOME AND EX|^GOVERNMENT RETURNS')),
    ('commercial', re.compile(r'^(THE )?(WEEKLY )?COMMERCIAL TIMES|^COMMERCIAL REPORTS$')),
]
COMPANY = re.compile(r'\b(COMPANY|COMPANIES|LIMITED|LTD|BANK|BANKING|CORPORATION|RAILWAY|INSTITUTION|ASSOCIATION|'
                     r'SOCIETY|TRUST|ESTATES|PLANTATIONS|SYNDICATE|& CO)\b')


GLUED_MEETINGS = re.compile(r'^[#*\s]*(COMPANY MEETINGS,?\s*(?:&c\.?|&C\.?|etc\.?)?)\**\s*[—–.:-]?\s*(.*)$')
# department headings that are both a section and the article printed under it
OPENS_ARTICLE = re.compile(r'^((NEW CAPITAL ISSUES|NEW LOANS AND NEW (COS?|COMPANIES)|NEW ISSUES|BOOKS RECEIVED)$'
                           r'|PUBLIC INCOME AND EX)')
# subheads inside a chairman's speech, not new meetings ("BANK PREMISES ACCOUNT", "THE COMPANY'S INVESTMENTS")
SPEECH_SUB = re.compile(r"\b(ACCOUNTS?|INVESTMENTS?|RESERVES?|DIVIDENDS?|PROFITS?|BALANCE|PREMISES|DEPOSITS|BUSINESS|"
                        r"PROSPECTS|POSITION|RESULTS|OUTLOOK|FINANCES?|EXPENDITURE|COMPANY['’]S|BANK['’]S|"
                        r"CORPORATION['’]S|SOCIETY['’]S|INSTITUTION['’]S|ASSETS|LIABILITIES|OPERATIONS|OUTPUT|"
                        r"REVENUE|EARNINGS|PROGRESS|DEVELOPMENTS?|SUBSIDIARY|OF THE (COMPANY|BANK|CORPORATION|SOCIETY))\b")
NAMED_CO = re.compile(r'\b(LIMITED|LTD)\b')
HELD = re.compile(r'(?i)(general meeting|meeting of the (share|stock)holders|meeting of the proprietors|'
                  r'\bpresid(ed|ing)\b|in the chair\b)')
MEETING_WORDS = re.compile(r'(?i)\b(meeting|chairman|presid(ed|ing)|shareholders|proprietors|stockholders)\b')
OWN = re.compile(r"^(THE )?(COMPANY|BANK|CORPORATION|SOCIETY)['’]S\b")   # "THE COMPANY'S GARDENS" is a subhead
# The produce report's dateline ("Mincing Lane, February 21."), sometimes after "For Reports of To-Day's
# Business ... see Postscript". Where the OCR lost the report's heading, the dateline starts it.
MINCING = re.compile(r"^\W*(?:For Reports of To-?Day.{0,90}?)?Mincing\s+lane,?\s+[A-Za-z]+\.?\s+\d{1,2}", re.I)
AFTER_PRODUCE_OK = re.compile(r'^(POSTSCRIPT|FRIDAY)', re.I)
# a notice or advertisement heading printed inside the produce report's pages
AD_HEAD = re.compile(r'\b(LIMITED|LTD|BANK|BANKING|ASSURANCE|INSURANCE|CORPORATION|COMPANY|SOCIETY|PROSPECTUS|'
                     r'NOTICE|DIRECTORS|DIVIDEND|LOAN|BONDS|DEBENTURES?|TRUST|REGISTERED|OFFICES?)\b', re.I)
CONT_FROM = re.compile(r'^\W*\(?\s*Continued\s+from\s+page\s+\d+', re.I)
# market reports printed after the produce report are still the Commercial Times, not back matter
AFTER_MARKET = re.compile(r'MARKET|PROVISIONS|CATTLE|\bTRADES?\b|METALS|CORPORATION STOCKS|STOCK EXCHANGE|LONDON,\s+FRIDAY', re.I)
# The produce report's Postscript, often a plain line ("POSTSCRIPT.", "POSTSCRIPT. Friday Evening. SUGAR.—...")
POSTSCRIPT_LINE = re.compile(r'^\W*POSTSCRIPT\b\.?\**\s*(?:\([^)]{0,30}\)\.?)?\s*(?:Friday,?\s+Evening\.?)?\**\s*(.*)$', re.I)


def norm(s):
    s = s.upper().replace('&AMP;', 'AND').replace('&', 'AND').replace('’', "'")
    s = re.sub(r'\.{2,}.*$', '', s)          # contents dot leaders
    s = re.sub(r'[^A-Z0-9 ]', ' ', s)
    s = re.sub(r'^(THE|A|AN|MR|OUR) ', '', re.sub(r'\s+', ' ', s).strip())
    return s.strip()


TR = re.compile(r'<tr[^>]*>(.*?)</tr>', re.S)
STOP = {'THE', 'A', 'AN', 'AND', 'OF', 'IN', 'ON', 'TO', 'FOR', 'ITS', 'AT', 'BY', 'WITH', 'C'}


EMBED_PAGE = re.compile(r'^(.*?\S)(?:\s*\.{2,}\s*|\s+)(\d{1,4})\s*$', re.S)
CELL_BREAK = re.compile(r'<br\s*/?>|</p>\s*<p[^>]*>', re.I)


def toc_cell(c):
    """(text, page, bold, ended) for one contents cell; page is '' when the cell prints none.

    `ended` marks a title that runs into its dotted leader with the page lost ("War .....").
    """
    bold = '<b>' in c
    c = re.sub(r'(\w)-\s*<br\s*/?>\s*([a-z])', r'\1\2', c)          # "Com-<br/>peting"
    c = re.sub(r'(\w)-\s*<br\s*/?>\s*([A-Z])', r'\1-\2', c)         # "South-<br/>Eastern"
    text = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', c).replace('&amp;', '&')).strip()
    m = EMBED_PAGE.match(text)
    if m and not re.fullmatch(r'\d{1,4}', text):
        return m.group(1).strip(), m.group(2), bold, True
    return text, '', bold, bool(re.search(r'\.{3,}\s*$', text))


LEADER = re.compile(r'[-–—.·\s]+')


def leader_cells(row):
    """Cells that hold only leader dashes (1843: "Spain | - | - | - | - | 196"), or leader and page ("- 281"):
    the page keeps only its number; a run of leader cells before a page number is dropped; a run before anything else stands for the page ("-", same page as above) and becomes
    one empty page cell, so title/page pairs keep their places."""
    out, k = [], 0
    plain = [re.sub(r'<[^>]+>', '', c).strip() for c in row]
    for i, c in enumerate(plain):
        m = re.fullmatch(r'[-–—.·\s]+(\d{1,4})', c)      # "- 281": leader and page in one cell
        if m:
            row = row[:i] + [m.group(1)] + row[i + 1:]
            plain[i] = m.group(1)
    while k < len(row):
        if plain[k] and LEADER.fullmatch(plain[k]):
            j = k
            while j < len(row) and plain[j] and LEADER.fullmatch(plain[j]):
                j += 1
            if not (j < len(row) and re.fullmatch(r'\d{1,4}', plain[j])):
                out.append('')
            k = j
            continue
        out.append(row[k])
        k += 1
    return out


def toc_slots(row):
    """The (title, page) entries of one contents row, by column slot.

    Rows come as title/page pairs ("The Port of London ....." | "1220"), as one cell holding both
    ("Tariff Reform..... 1207"), or as one cell holding a whole list split by <br/>.
    """
    slots, k, cells = [], 0, leader_cells(row)
    while k < len(cells):
        c = cells[k]
        segs = [s for s in CELL_BREAK.split(c) if re.sub(r'<[^>]+>', '', s).strip()]
        if len(segs) >= 3 and sum(bool(toc_cell(s)[1]) for s in segs) >= 2:
            # a whole column in one cell
            slots.append([toc_cell(s) for s in segs])
            k += 1
            continue
        text, page, bold, ended = toc_cell(re.sub(r'</p>\s*<p[^>]*>', ' ', c, flags=re.I))
        nxt = re.sub(r'<[^>]+>', '', cells[k + 1]).strip() if k + 1 < len(cells) else None
        if not text:
            if nxt == '' and k % 2 == 0:
                slots.append([])                    # an empty title/page pair keeps its column's place
                k += 2
                continue
            k += 1
            continue
        if re.fullmatch(r'\d{1,4}', text):          # a page cell with no title before it
            k += 1
            continue
        if nxt is not None and (re.fullmatch(r'\d{1,4}', nxt) or nxt == ''):
            if re.fullmatch(r'\d{1,4}', nxt) and not page:
                page = nxt
            slots.append([(text, page, bold, ended or bool(page))])
            k += 2
            continue
        slots.append([(text, page, bold, ended)])
        k += 1
    return slots


DOTTED = re.compile(r'^(.*?\S)\s*\.{3,}\s*(\d{1,4})\b')


def plain_toc(lines, start):
    """A contents list printed as lines ("Banking Accounts ..... 1077"), as in the Banking Numbers."""
    out, section, misses = [], '', 0
    for ln in lines[start + 1:start + 400]:
        s = ln.strip()
        if not s:
            continue
        m = DOTTED.match(s)
        if m:
            out.append({'title': m.group(1).strip(' .'), 'page': m.group(2), 'header': False, 'section': section})
            misses = 0
        elif s.startswith('#') and len(s) < 100:
            section = s.strip('#* ').rstrip('.')
            out.append({'title': section, 'page': '', 'header': True, 'section': section})
        else:
            misses += 1
            if misses >= 3:
                break
    return out if sum(not e['header'] for e in out) >= 3 else []


def parse_toc(lines, start):
    """Titles and printed pages from the contents table that follows line `start`.

    The table runs two or three columns side by side, so each column is read top to bottom. A title
    with no page and no bold is the first line of a title wrapped onto the next row.
    """
    i = start + 1
    while i < len(lines) and '<table' not in lines[i] and i < start + 8:
        i += 1
    if i >= len(lines) or '<table' not in lines[i]:
        return plain_toc(lines, start), start
    buf = []
    while i < len(lines):
        buf.append(lines[i])
        if '</table>' in lines[i]:
            break
        i += 1
    rows = [TD.findall(r) for r in TR.findall('\n'.join(buf))]
    cols = collections.defaultdict(list)
    for r in rows:
        for n, entries in enumerate(toc_slots(r)):
            cols[n].extend(entries)
    out = []
    for n in sorted(cols):
        section, carry, last_page = '', '', None
        for title, page, bold, ended in cols[n]:
            title = re.sub(r'\s*\.{2,}\s*\d*\s*$', '', title).strip(' .')
            if not title:
                continue
            if not page:
                if (bold or title.endswith(('—', '–'))) and out and out[-1]['header'] \
                        and not out[-1]['title'].endswith(('—', '–')) and not carry:
                    # "Notes on Business" / "and Finance—" printed over two rows
                    out[-1]['title'] = out[-1]['title'] + ' ' + title
                    section = out[-1]['section'] = out[-1]['title'].rstrip('—–- ')
                    continue
                if bold or title.endswith(('—', '–')):
                    section, carry = title.rstrip('—–- '), ''
                    out.append({'title': title, 'page': '', 'header': True, 'section': section})
                elif title.endswith('-'):                    # "Naval Ex-" / "penditure"; "South-" / "Eastern"
                    carry = (carry + ' ' + title[:-1]).strip() + '\u0000'
                elif ended:
                    joined = (carry.replace('\u0000', '') + ('-' if title[:1].isupper() else '') + title) if carry.endswith('\u0000') else (carry + ' ' + title)
                    out.append({'title': joined.strip(), 'page': '', 'header': False, 'section': section})
                    carry = ''
                else:
                    carry = (carry + ' ' + title).strip()
                continue
            joined = (carry.replace('\u0000', '') + ('-' if title[:1].isupper() else '') + title) if carry.endswith('\u0000') else (carry + ' ' + title)
            # a header covers the entries printed under it: it ends at a page jump or a department in capitals
            pg = int(page)
            if section and (last_page is not None and not -2 <= pg - last_page <= 8
                            or (joined.isupper() and not re.match(r'BOOKS RECEIVED', joined))):
                section = ''
            last_page = pg
            out.append({'title': joined.strip(), 'page': page, 'header': False, 'section': section})
            carry = ''
    # 1870: the contents run as several tables, each under its department's heading ("THE BANKERS'
    # GAZETTE AND COMMERCIAL TIMES.", "THE RAILWAY MONITOR."): read them all, each entry in its department
    nxt = [k for k in range(i + 1, min(i + 6, len(lines))) if lines[k].strip()]
    if nxt and MD_HEAD.match(lines[nxt[0]].strip()) and len(lines[nxt[0]].strip()) <= 80:
        h = nxt[0]
        after = [k for k in range(h + 1, min(h + 6, len(lines))) if lines[k].strip()]
        if after and lines[after[0]].lstrip().startswith('<table'):
            more, end = parse_toc(lines, h)
            if sum(bool(e['page']) for e in more) >= 2:
                header = clean_heading(lines[h]).rstrip('.: ')
                for e in more:
                    if not e['section']:
                        e['section'] = header
                out.extend(more)
                i = end
    return out, i


def stem(w):
    """MARKETS -> MARKET, so "Produce Markets" (contents) meets "PRODUCE MARKET" (heading)."""
    return w[:-1] if len(w) > 4 and w.endswith('S') and not w.endswith(('SS', 'US', 'IS')) else w


def tokens(s):
    return {stem(w) for w in norm(s).split() if w not in STOP}


def toc_match(heading, toc_norms, used=(), toc=None, page=None, section=None):
    """Index of the contents title that `heading` prints, or None.

    Exact and first-part matches always count. The loose ones (word subset, prefix, close spelling)
    must also agree with the printed page (within 3) and the section the contents put the title in.
    """
    def fits(idx):
        if toc is None:
            return True
        e = toc[idx]
        if page and e['page'] and abs(int(e['page']) - page) > 3:
            return False
        tsec = section_of(e['section']) if e['section'] else None
        if tsec and section and tsec != section:
            return False
        if not tsec and section in ('notes', 'correspondence', 'letters', 'reviews') and e['page'] and page is None:
            return False
        return True
    h = norm(heading)
    if len(h) < 4:
        return None
    first = norm(re.split(r'\s*[—–]+\s*', heading.strip('*# '))[0])   # "FRANCE—THE TARIFF LAW—..."
    ht = tokens(heading)
    best, score = None, 0.0
    hw = [stem(w) for w in norm(heading).split() if w not in STOP]
    for idx, t in toc_norms:
        if not t:
            continue
        tw = [stem(w) for w in t.split() if w not in STOP]
        if len(hw) >= 2 and len(tw) >= len(hw) + 2 and (tw[:len(hw)] == hw or tw[-len(hw):] == hw) and fits(idx):
            # two contents titles read as one where the first lost its page:
            # "Italian Budget & Consumer London's Electricity Supply"
            return idx
        if idx in used:
            continue
        if h == t or first == t:
            if not (toc is not None and page and toc[idx]['page'] and abs(int(toc[idx]['page']) - page) > 8):
                return idx
        if len(t) >= 12 and (h.startswith(t) or t.startswith(h) and len(h) >= 12) and fits(idx):
            return idx
        tt = {stem(w) for w in t.split() if w not in STOP}
        if len(tt) >= 2 and tt <= ht and fits(idx):
            return idx
        r = difflib.SequenceMatcher(None, h, t).ratio()
        if r > score and fits(idx):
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
    return bool(PRODUCE_TITLE.search(title))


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


def repeated_lines(raw, page_of, long=200):
    """Line numbers to drop because the microfilm repeats them: the same page filmed twice. On a page where
    at least half the long paragraphs (two or more) were already read earlier in the issue, everything but its
    unseen long paragraphs is dropped (its headings would start duplicate articles); elsewhere, a long
    paragraph read before is dropped. Where only the second filming read a heading ("LOANS OF LATIN-AMERICA.—II",
    "POSTSCRIPT."), the second filming is kept and the first dropped."""
    by_page = collections.defaultdict(list)
    for i, ln in enumerate(raw):
        if page_of[i] is not None:
            by_page[page_of[i]].append(i)
    key = lambda ln: squash(ln)[:150]

    def heads(idx):
        return {squash(raw[i]) for i in idx
                if len(raw[i].strip()) < 120 and (heading_kind(raw[i].strip()) or POSTSCRIPT_LINE.match(raw[i].strip()))
                and squash(raw[i])}

    seen, skip, page_of_key = set(), set(), {}
    for p in sorted(by_page):
        idx = by_page[p]
        longs = [i for i in idx if len(raw[i]) >= long and not raw[i].lstrip().startswith('<')]
        dup = [i for i in longs if key(raw[i]) in seen]
        if longs and len(dup) >= max(2, 0.5 * len(longs)):
            q = collections.Counter(page_of_key[key(raw[i])] for i in dup).most_common(1)[0][0]
            q_longs = [i for i in by_page[q] if len(raw[i]) >= long and not raw[i].lstrip().startswith('<')]
            p_keys = {key(raw[i]) for i in longs}
            if heads(idx) - heads(by_page[q]) and q_longs and \
                    sum(key(raw[i]) in p_keys for i in q_longs) >= 0.7 * len(q_longs):
                skip.update(by_page[q])          # keep the filming that read the heading
            else:
                keep = {i for i in longs if key(raw[i]) not in seen}
                skip.update(i for i in idx if i not in keep)
        else:
            skip.update(dup)
        for i in longs:
            seen.add(key(raw[i]))
            page_of_key.setdefault(key(raw[i]), p)
    return skip


# The front page: masthead ("WEEKLY COMMERCIAL TIMES, / Bankers' Gazette, and Railway Monitor:") and contents
MASTHEAD = re.compile(r"^(A POLITICAL,? LITERARY,? AND GENERAL NEWSPAPER|(MON|TUES|WEDNES|THURS|FRI|SATUR)DAY,? [A-Z]+\.? "
                      r"\d{1,2},? \d{4}|(TABLE OF )?CONTENTS)\W*$", re.I)
CONTENTS_LINE = re.compile(r"^[^<]*[A-Za-z)][^<]*?(?:[\s.…:—-]+)\d{1,4}\s*(?:\|.*)?$")
NOT_CONTENTS = re.compile(r"^\W*(No\.?|Vol\.?)\s*[\d,]+|\b(January|February|March|April|May|June|July|August|September|"
                          r"October|November|December)\.? \d{1,2},? \d{4}\W*$", re.I)
CONTENTS_TABLE = re.compile(r"Mails?\b|Corn Returns|Price Current|Share (?:List|Market)|Traffic Returns|Bank Returns|Postscript|"
                            r"Commercial Epitome|Gazette|Imports and Exports|Produce Markets|Cattle Market|"
                            r"Business Notes|Notices of Books|Notices and Reports", re.I)
LEADERS_HEAD = re.compile(r"^\W*The Political Economist\W*$", re.I)


def contents_end(raw, begin):
    """The line after the last contents entry printed from line `begin` on. The contents run on as plain lines
    ("The Independence of the Council of India 757") or as further tables under the department names; read as
    text, those names ("THE BANKERS' GAZETTE AND COMMERCIAL TIMES.") would put the leaders in that department."""
    end, misses, i = begin, 0, begin
    while i < min(begin + 500, len(raw)) and misses < 12:
        s = raw[i].strip()
        if s.startswith('<table'):
            j = i
            while j < len(raw) and '</table>' not in raw[j]:
                j += 1
            if len(CONTENTS_TABLE.findall(' '.join(raw[i:j + 1]))) >= 2:
                end, misses = j + 1, 0
            i = j + 1
            continue
        if LEADERS_HEAD.match(s) or len(s) >= 250:
            break
        if s and not PAGE.match(s):
            t = re.sub(r'[*#]', '', s).strip()          # "**Postscript ..... 1318**"
            if len(t) <= 140 and CONTENTS_LINE.match(t) and not NOT_CONTENTS.search(t):
                end, misses = i + 1, 0
            else:
                misses += 1
        i += 1
    return end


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
    skip = repeated_lines(raw, page_of)

    def page_no(p):
        """Printed page of scan page p, counted on from the nearest page before it that prints one."""
        for back in range(0, 4):
            v = printed.get(p - back, '') if p is not None else ''
            if v and v.isdigit():
                return int(v) + back
        return None

    toc, start, toc_line = [], 0, None
    for i, ln in enumerate(raw[:2500]):
        if TOC_HEAD.match(ln.strip()):
            toc_line = i if toc_line is None else toc_line
            toc, end = parse_toc(raw, i)
            if toc:
                start = end + 1
                break
    if toc or toc_line is not None:
        start = contents_end(raw, start if toc else toc_line + 1)
    # the front page: until its first real paragraph, a department's name is the masthead or the contents
    front_page = next((page_of[i] for i in range(start, len(raw)) if page_of[i] is not None and raw[i].strip()), 0)
    front = True
    toc_norms = [(k, norm(t['title'])) for k, t in enumerate(toc) if not t['header']]
    has_toc = bool(toc_norms)
    # a later contents table: a supplement (the Banking Number) or the next issue bound into the same volume
    later_toc = {}
    k = start
    while k < len(raw):
        if TOC_HEAD.match(raw[k].strip()):
            entries, end = parse_toc(raw, k)
            if entries:
                first_titles = {norm(e['title']) for e in toc}
                same = sum(norm(e['title']) in first_titles for e in entries)
                if same < 0.6 * len(entries):
                    later_toc[k] = (entries, end)
                else:
                    later_toc[k] = (None, end)       # the same contents page filmed twice: skip it
                k = end + 1
                continue
        k += 1
    toc_skip_to = -1
    in_supplement = False

    arts, art, section = [], None, 'leader'
    in_table = False
    produce_seen = False
    produce_name = 'FOREIGN AND COLONIAL PRODUCE MARKET' if volume_id[:4] < '1921' else 'OVERSEAS PRODUCE MARKETS'
    after_post = set()     # ids of articles begun after the produce Postscript
    last_page = None       # scan page of the last text line read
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
        art = {'title': title, 'section': 'supplement' if in_supplement else section, 'heading_kind': kind,
               'scan_page': p,
               'printed_page': printed.get(p, ''), 'last_page': p,
               'toc_title': toc[toc_idx]['title'] if toc_idx is not None else '',
               'toc_page': toc[toc_idx]['page'] if toc_idx is not None else '',
               'subheads': [], 'parts': [], 'n_tables': 0}
        arts.append(art)

    for i in range(start, len(raw)):
        ln = raw[i]
        if i <= toc_skip_to:
            continue
        if i in later_toc and later_toc[i][0] is None:
            toc_skip_to = later_toc[i][1]
            continue
        if i in later_toc:
            entries, toc_skip_to = later_toc[i]
            base = len(toc)
            toc.extend(entries)
            toc_norms.extend((base + n, norm(e['title'])) for n, e in enumerate(entries) if not e['header'])
            section, art, in_supplement = 'supplement', None, True
            continue
        if page_of[i] is None or i in skip:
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
        if front:
            if page_of[i] > front_page or len(s) >= 300:
                front = False
            elif MASTHEAD.match(clean_heading(s)) or len(s) < 100 and section_of(clean_heading(s)) \
                    or re.search(r'WEEKLY COMMERCIAL TIMES\W*$', s, re.I):
                continue
        first_on_page, last_page = page_of[i] != last_page, page_of[i]
        if CONT_FROM.match(s) and len(s) < 60:
            # "(Continued from page 915.)" before a curated lead: the produce report resumes after the stock tables
            pa = next((x for x in reversed(arts) if is_produce(x['title'])), None)
            nxt = [raw[j].strip() for j in range(i + 1, min(i + 80, len(raw)))
                   if raw[j].strip() and not raw[j].lstrip().startswith('<')][:4]
            led = any((lm := LEAD_LINE.match(n)) and match_lead(lm.group(1), LEADS)[1] is not None for n in nxt)
            if pa is not None and art is not pa and led:
                art = pa
                continue
        if (first_on_page and art is not None and id(art) in after_post
                and re.match(r'^[a-z]', s) and not re.match(r'^[ivxlc]+\.?$', s) and len(s) > 20):
            # the Postscript runs on after an advertisement page: a sentence carried over goes back to it,
            # if the report stopped mid-sentence
            pa = next((x for x in reversed(arts) if is_produce(x['title'])), None)
            last = next((x for x in reversed(pa['parts']) if not x.startswith(('⟦', '§', '['))), '') if pa else ''
            if pa is not None and last and not END_SENT.search(last.strip()):
                art = pa
                add(art, s, i)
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
                    idx = next((k for k, n in toc_norms if PRODUCE_TITLE.search(n) and k not in matched), None)
                    if idx is not None:
                        matched.add(idx)
                    new_article(produce_name, 'produce_paragraph', i, idx)
                    pa, art = art, keep if keep is not None else art
                elif art is not None and art['section'] in ('commercial', 'statistics', 'back_matter'):
                    # the report runs on after the Price Current or the stock tables: follow it
                    art = pa
                add(pa, s, i)
                continue
        pm = POSTSCRIPT_LINE.match(s) if not produce_seen and len(s) < 400 else None
        if pm:
            pa = next((x for x in reversed(arts) if is_produce(x['title'])), None)
            if pa is not None:
                # the Postscript closes the produce report: what follows it is notices and advertisements
                produce_seen, art = True, pa
                art['subheads'].append('Postscript')
                add(art, '§ Postscript', i)
                if pm.group(1).strip():
                    add(art, pm.group(1).strip(), i)
                continue
        if (MINCING.match(s) and section in ('commercial', 'statistics') and not produce_seen
                and (art is None or not is_produce(art['title']))):
            idx = next((k for k, n in toc_norms if PRODUCE_TITLE.search(n) and k not in matched), None)
            if idx is not None:
                matched.add(idx)
            new_article(produce_name, 'dateline', i, idx)
            add(art, s, i)
            continue
        gm = GLUED_MEETINGS.match(s)
        if gm and gm.group(2).strip():
            # "COMPANY MEETINGS, &c.BUENOS AYRES AND PACIFIC RAILWAY COMPANY, LIMITED."
            section, art = 'company_meetings', None
            s = gm.group(2).strip()
        if len(s) < 50 and not heading_kind(s) and re.match(r'^[A-Z][A-Za-z ,&\'’.—–-]+$', s):
            sec = section_of(clean_heading(s))
            if sec == 'new_issues' and section == 'leader':
                sec = None
            if sec and len(norm(s).split()) <= 6:
                # a section heading printed as plain text ("The Commercial Times."): its text is held under
                # the section's name until a heading starts an article (dropped if none comes)
                section = sec
                new_article(clean_heading(s), 'plain' if OPENS_ARTICLE.match(norm(s)) else 'section', i, None)
                continue
        kind = heading_kind(s)
        run_in = RUN_IN.match(s) if not kind else None
        if kind and not front and 'LITERARY' in s.upper() and MASTHEAD.match(clean_heading(s)):
            # the advertisement covers, filmed after the issue (1918 on): the masthead again, then notices
            section = 'back_matter'
            new_article('COVER AND ADVERTISEMENTS', 'masthead', i, None)
            continue
        if kind:
            title = clean_heading(s)
            sec = section_of(title)
            if sec == 'new_issues' and section == 'leader':
                sec = None          # a leading article on new issues, not the department
            idx = toc_match(title, toc_norms, matched, toc, page_no(page_of[i]), section) if has_toc else None
            if sec:
                if idx is not None:
                    matched.add(idx)
                section = sec
                # the section heading may itself be a contents title (Notes on Business and Finance—)
                art = None
                if OPENS_ARTICLE.match(norm(title)):
                    new_article(title, kind, i, idx)
                continue
            if re.match(r'^POSTSCRIPT', title, re.I) and any(is_produce(x['title']) for x in arts):
                produce_seen = True
                # the produce report's Postscript, printed after the Price Current tables, belongs to it
                pa = next((x for x in reversed(arts) if is_produce(x['title'])), None)
                if pa is not None:
                    art = pa
            elif produce_seen and idx is None and section != 'back_matter' and not AFTER_PRODUCE_OK.match(title) \
                    and not (match_lead(title, LEADS)[1] and match_lead(title, LEADS)[0] == norm_lead(title)):
                # after the produce report: prospectuses, notices and advertisements
                section = 'back_matter'
                new_article(title, kind, i, None)
                after_post.add(id(art))
                if AFTER_MARKET.search(title):
                    art['section'] = 'commercial'
                continue
            if (not produce_seen and idx is None and art is not None and is_produce(art['title'])
                    and section in ('commercial', 'statistics') and AD_HEAD.search(title)
                    and match_lead(title, LEADS)[1] is None):
                # an advertisement page inside the produce report: kept apart, the report resumes after it
                keep_section, section = section, 'back_matter'
                new_article(title, kind, i, None)
                section = keep_section
                after_post.add(id(art))
                continue
            if (section == 'back_matter' and art is not None and is_produce(art['title'])
                    and not (match_lead(title, LEADS)[1] and match_lead(title, LEADS)[0] == norm_lead(title))):
                # back to the notices after a stretch of the produce report
                new_article(title, kind, i, None)
                after_post.add(id(art))
                if AFTER_MARKET.search(title):
                    art['section'] = 'commercial'
                continue
            if (section == 'back_matter' and idx is None and art is not None and id(art) in after_post
                    and art['section'] == 'commercial' and not AFTER_MARKET.search(title)
                    and match_lead(title, LEADS)[1] is None):
                # notices printed after the meat, cattle and potato markets
                new_article(title, kind, i, None)
                after_post.add(id(art))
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
            if section in ('company_meetings', 'new_issues'):
                T = title.upper()
                is_co = COMPANY.search(T) and not OWN.match(T) and (NAMED_CO.search(T) or not SPEECH_SUB.search(T))
                if is_co or idx is not None or art is None:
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
            idx = toc_match(title, toc_norms, matched, toc, page_no(page_of[i]), section) if has_toc else None
            lead, info = match_lead(title, LEADS)
            if idx is None and art is not None and info is not None and lead == norm_lead(title):
                # a market quotation in a correspondent's letter ("FLOUR.—At Paris, yesterday, ..."):
                # a paragraph of the letter, not an article
                add(art, s.replace('**', ''), i)
                continue
            if section in ('notes', 'correspondence') or idx is not None:
                if idx is not None:
                    matched.add(idx)
                new_article(title, 'run_in', i, idx)
                add(art, run_in.group(2), i)
                continue
        if art is None:
            continue
        add(art, s.replace('**', ''), i)

    for a in arts:
        if a['section'] == 'new_issues' and not OPENS_ARTICLE.match(norm(a['title'])) \
                and HELD.search(' '.join(a['parts'])):
            a['section'] = 'company_meetings'     # a meeting report printed after the new issues
        if a['section'] == 'company_meetings' and not MEETING_WORDS.search(' '.join(a['parts'])):
            # no meeting reported: a standing return (Bank of France) or an insurance notice; other pieces
            # (a speech's later pages, a company's report) stay with the meetings
            if a['n_tables'] and sum(map(len, a['parts'])) < 2000:
                a['section'] = 'statistics'
            elif re.search(r'ASSURANCE|INSURANCE|PROSPECTUS|NOTICE', a['title'].upper()):
                a['section'] = 'back_matter'
    # drop headings with nothing under them: empty department holders, and a group heading of the Banking
    # Number ("PRIVATE BANKS OF ENGLAND AND WALES") whose banks each start their own article
    arts[:] = [a for a in arts if any(x.strip() and not x.startswith(('⟦', '§')) for x in a['parts'])]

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
