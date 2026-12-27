#!/usr/bin/env python3
"""Parse The Economist (ocr_13, Chandra 2 OCR) into the weekly produce-market paragraphs.

The Economist's "Foreign and Colonial Produce Markets" (Mincing Lane, Friday evening) reports each
week's London sales commodity by commodity: each paragraph opens with the commodity in bold
(**SUGAR.**—, **COFFEE.**—) and names the growths sold (Ceylon, Java, Mysore, Para...). This script
reads every issue in an ocr_13 tree and writes one row per paragraph, with its issue date, scan page,
printed page and the commodity its lead links to (curated_economist_produce_leads.tsv).

It also writes an index of the issue kinds (weekly, monthly trade supplement, other supplement,
volume index) and, with --leads-report, the bold leads that follow a produce heading but are not in
the curated table.

Usage:
  python3 scripts/parse_economist.py --ocr-root /path/to/ocr_13 [--out build/economist] [--leads-report]

Output (build/economist/, not committed: it is derived from ocr_13 and rebuilt as ocr_13 grows):
  economist_issues.tsv              one row per issue: kind, date, pages, produce paragraphs found
  economist_produce_paragraphs.tsv.gz  one row per paragraph
"""
import argparse
import collections
import csv
import gzip
import multiprocessing
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
LEADS_TSV = os.path.join(REPO, 'layer2_llm', 'economist', 'curated_economist_produce_leads.tsv')

PAGE = re.compile(r'^(\d+)-{20,}\s*$')
# The produce report's own heading, and the postscript that sometimes repeats a few markets on Friday.
PRODUCE = re.compile(r'(FOREIGN (AND|&|&AMP;) COLONIAL|COLONIAL (AND|&|&AMP;) FOREIGN) PRODUCE MARKET', re.I)
# The report's dateline, which starts it where the OCR lost the heading: "Mincing Lane, February 21."
MINCING = re.compile(r"^\W*(?:For Reports of To-?Day.{0,90}?)?Mincing\s+lane,?\s+[A-Za-z]+\.?\s+\d{1,2}", re.I)
POSTSCRIPT = re.compile(r'^(#{1,4}\s*)?\**POSTSCRIPT\b\.?\**\s*(?:\([^)]{0,30}\)\.?)?\s*'
                        r'(?:\**\s*Friday,?\s+Evening\.?\**)?\s*(.*)$', re.I)
# a contents entry ("Foreign and Colonial Produce Markets ..... 1061") or a table cell, not the report's heading
NOT_HEADING = re.compile(r'^<|\.{3,}\s*\d{1,4}\s*$')
CONT_FROM = re.compile(r'^\(?Continued from page (\d+)', re.I)
CONT_ON = re.compile(r'\(?Continued on page (\d+)', re.I)
LEAD = re.compile(r'^\*\*([^*]{2,60}?)\*\*\s*[.,:;]*\s*[—–-]*\s*(.*)$')
# Some issues print the lead unbolded: "SUGAR.—After opening the week..."
LEAD_PLAIN = re.compile(r'^([A-Z][A-Z &\'’-]{1,40}?)\.?\s*[—–]+\s*(.*)$')
# "Coffee.—The market...": lower case, taken only if the whole lead is curated
LEAD_TITLE = re.compile(r'^([A-Z][a-z]+(?:[ -][A-Za-z][a-z]+){0,2})\.\s*[—–]+\s*(.*)$')
# ... or with no dash at all: "RUM steady in value", "BLACK PEPPER quiet" (taken only if the whole lead is curated)
LEAD_BARE = re.compile(r"^([A-Z][A-Z'’-]{2,}(?:[ -][A-Z'’-]{2,}){0,2})\s+(?=[a-z(])(.*)$")
# A heading that is not a produce lead: markdown heading, or a line in capitals.
HEADING = re.compile(r'^(#{1,4}\s+\S.*|[A-Z][A-Z ,.&\'’—–-]{8,}\.?)\s*$')
RUNNING_HEAD = re.compile(r'(THE ECONOMIST|^\[?\s*[A-Z][a-z]+\.? \d{1,2}, \d{4}\.?\]?$|^\d{1,4}$)')
PRINTED_PAGE = [
    re.compile(r'^(\d{1,4})\s*\[?\s*THE ECONOMIST'),
    re.compile(r'THE ECONOMIST\.?\s*(\d{1,4})\s*$'),
    re.compile(r'^#*\s*(\d{1,4})\s*$'),
]


def norm_lead(s):
    s = s.upper().replace('’', "'")
    s = re.sub(r'[^A-Z &\'-]', '', s)
    return re.sub(r'\s+', ' ', s).strip(' -')


def load_leads(path):
    rows = {}
    with open(path, encoding='utf-8') as fh:
        lines = [l for l in fh if not l.startswith('#')]
    for r in csv.DictReader(lines, delimiter='\t'):
        rows[r['lead']] = r
    return rows


def issue_kind(volume_id, first_text):
    if volume_id.endswith('_index'):
        return 'volume_index'
    if volume_id.endswith('_preliminary-number'):   # August 1843 prospectus number: no day, not a weekly issue
        return 'preliminary_number'
    if volume_id.endswith('_supplement'):
        if re.search(r'MONTHLY TRADE SUPPLEMENT', first_text, re.I):
            return 'monthly_trade_supplement'
        if re.search(r'COMMERCIAL HISTORY', first_text, re.I):
            return 'commercial_history'
        return 'other_supplement'
    return 'weekly'


def split_pages(lines):
    """Yield (scan_page, [lines]) in order; page 0 is the text before the first marker."""
    page, buf = 0, []
    for ln in lines:
        m = PAGE.match(ln.strip())
        if m:
            yield page, buf
            page, buf = int(m.group(1)), []
        else:
            buf.append(ln.rstrip('\n'))
    yield page, buf


def printed_page(page_lines):
    head = [l.strip() for l in page_lines if l.strip()][:6]
    for l in head:
        for rx in PRINTED_PAGE:
            m = rx.search(l)
            if m:
                return m.group(1)
    return ''


# Headings that end the report: the stock lists, the meat and cattle markets, the Friday close.
HARD_STOP = re.compile(r'^(#{1,4}\s*)?\**\s*(CORPORATION STOCKS|CORPORATION BONDS|LONDON (MEAT|POTATO|CATTLE) MARKET|'
                       r'LONDON,? FRIDAY|RAILWAYS|BRITISH FUNDS|LONDON STOCK MARKETS|COMMERCIAL TIMES|PRICES CURRENT|'
                       r'THE (CORN|COTTON|WOOL) TRADE|BANKS? AND DISCOUNT|INSURANCE COMPANIES|PROVISIONS)\b', re.I)
# Chandra's prose description of a table it could not lay out: never part of a paragraph.
TABLE_PROSE = re.compile(r'^(Table (with|showing|listing)|(An? )?[Aa]dvertisement (for|of|from)|Market news (for|from|of)|'
                         r'(A|This|The) table (with|showing|lists|listing|of))\b')
# a Price Current row printed beside the report ("TEA—duty 5d per lb", "SHELLS—M.-O.-P. per cwt")
PRICE_ROW = re.compile(r'^\W*(duty\b|Timber\s*(&|and)\s*Hewn|[^.]{0,30}\bper (lb|cwt|ton|gal|gallon|cask|case|chest)\b[^.]{0,20}$)', re.I)
SUMMARY_IN_TEXT = re.compile(r'(?:(?<=[.;] )|^)(?:Market news|An? advertisement|Advertisement) (?:for|of|from) [^.]{0,200}\.')
PRICE_DOTS = re.compile(r'\.{2,}\s*(spot\s*)?\d+\s+\d')
PRICE_START = re.compile(r'^\W*(duty\b|Ref\.?,? con[td]|per (lb|cwt|ton|gal|gallon|load|standard)\b|Timber\s*(&|and)\s*Hewn)', re.I)
ETC = re.compile(r'(\b[A-Z][A-Z -]{2,}), ?&c(?=\.? ?(?:\*\*)?\.? ?[—–])')          # "DRUGS, &c.—"
# price columns run together: "Bengal 12 0 20 0 Madras 10 6 14 0"
PRICE_COLS = re.compile(r'(?<![\d,/])\d{1,3} \d{1,2}½? \d{1,3} \d{1,2}(?![\d,/])')
POUNDS_SLASH = re.compile(r'\b\d+/\d+/\d+\b')          # "27/0/0"


def price_current(text):
    """True for Price Current rows that ran into the report's text: "duty 5d per lb—Congou—Common... 0 4 1/2 0 5",
    "Per ton St. Petersburg, layer 50 15 0 0", "Para, fine, hard... spot 8 4.", "Manila, boid... 27/0/0 11/0/0"."""
    if PRICE_START.match(text) or len(POUNDS_SLASH.findall(text)) >= 2 or len(PRICE_COLS.findall(text[:1500])) >= 3:
        return True
    dots = len(PRICE_DOTS.findall(text))
    return dots >= 2 or (dots == 1 and len(text) < 200)
# a short notice heading in title case ("Insurance.", "Head Office.")
TITLE_LINE = re.compile(r"^([A-Z][a-z'’]+[,.]?\s+){0,3}[A-Z][a-z'’]+\.$")
# words that make a heading something other than the market paragraph its first word names
# ("RUBBER PLANTING IN CEYLON", "PETROLEUM PROPERTIES IN JAVA"): no shortening past them
NOT_MARKET = {'PLANTING', 'PLANTED', 'PLANTATION', 'PLANTATIONS', 'TREES', 'PROPERTIES', 'BROKERS', 'DUTIES',
              'COMPANY', 'COMPANIES', 'SHARES', 'ESTATES', 'INDUSTRY', 'CULTIVATION', 'CONCESSIONS', 'TRADE'}
INLINE_LEAD = re.compile(r'(?<=[.;:)\d] )(?:\*\*)?([A-Z][A-Z\'’ -]{2,30}?)\.?(?:\*\*)?\s*[—–]+\s*'
                         r'|(?<=[.;:)\d] )([A-Z][a-z]+(?:[ -][A-Za-z][a-z]+){0,2})\.\s*[—–]+\s*'     # "Coffee.—The quiet tone"
                         r'|(?<=[.;] )(?:\*\*)?([A-Z]{3,}(?:[- ][A-Z]{3,})?)(?:\*\*)?\s+(?=[a-z])')
PAUSE_PAGES = 1   # an advertisement may interrupt the report; give up after this many scan pages without a lead


def match_lead(raw, leads):
    """The curated lead for a printed lead, trying shorter word-prefixes ("BRITISH REFINED STEADY")."""
    words = norm_lead(raw).split()
    for k in range(len(words), 0, -1):
        if k < len(words) and NOT_MARKET & set(words[k:]):
            continue
        info = leads.get(' '.join(words[:k]))
        if info:
            return ' '.join(words[:k]), info
    return norm_lead(raw), None


def split_inline(p, leads):
    """OCR sometimes runs two paragraphs together ("100 cases bought in. TEA.—Indian ..."): split them."""
    out, text = [], ETC.sub(r'\1', p['text'])
    pieces = []
    for m in INLINE_LEAD.finditer(text):
        printed = m.group(1) or m.group(2) or m.group(3)
        lead, info = match_lead(printed, leads)
        if not info or info['kind'] in ('skip', 'caption', 'sugar_subhead') or lead != norm_lead(printed):
            continue
        pieces.append((m.start(), m.end(), lead, info))
    if not pieces:
        return [p]
    head = dict(p, text=text[:pieces[0][0]].strip())
    out.append(head)
    for j, (a, b, lead, info) in enumerate(pieces):
        stop = pieces[j + 1][0] if j + 1 < len(pieces) else len(text)
        out.append(dict(p, lead=lead, kind=info['kind'], parent=info['parent'], concept_id=info['concept_id'],
                        pref_label=info['pref_label'], text=text[b:stop].strip(), split_inline=1, n_tables=0))
    return out


# Shared with tag_economist_articles.py and build_economist_site.py: the produce report as read here
# (clean paragraphs, without the advertisements and notices printed among them), as article text.
PAGE_TOKEN = re.compile(r'⟦p(\d+)⟧')
# a produce paragraph opens with its lead in capitals: "LINSEED.—", "GLUCOSE quiet.", "**RAPESEED** firm"
LEAD_PARA = re.compile(r"^\**(?!TABLE )([A-Z][A-Z &'’-]{2,40}?)\**[.,]?\**\s*(?:[—–]|[a-z])")


def squash(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def produce_report_text(article_text, paras, leads, concept_leads=False):
    """The produce report's text from its paragraphs (rows of economist_produce_paragraphs.tsv.gz):
    "**Lead.**— text" per paragraph, ⟦pN⟧ where a new scan page begins, [table] after a paragraph that
    had tables, "§ Postscript" before the Postscript. Paragraphs of the article that the produce parser
    did not take (a lead it missed, a paragraph printed beside the stock tables) are kept, before the
    Postscript. concept_leads: write a commodity paragraph's lead as its curated concept's label, so that a
    misread lead (COCA for COCOA, ROBIN for ROSIN) is tagged as the goods it names. Returns (text, leads in order)."""
    out, lastp, names = [], None, []
    for p in paras:
        sp = int(p['scan_page'])
        mark = f'⟦p{sp}⟧' if sp != lastp and lastp is not None else ''
        lastp = sp
        if p['section'] == 'postscript' and not any(x.startswith('§ Postscript') for x in out):
            out.append('§ Postscript')
        lead = p['pref_label'] if concept_leads and p['kind'] == 'commodity' and p['pref_label'] else p['lead'].title()
        out.append(f'{mark}**{lead}.**— {p["text"]}')
        if int(p.get('n_tables') or 0):
            out.append('[table]')
        if p['lead'].title() not in names:
            names.append(p['lead'].title())
    covered = squash(' '.join(p['text'] for p in paras))

    def has_lead(x):
        m = LEAD_PARA.match(x)
        return bool(m) and match_lead(m.group(1), leads)[1] is not None
    missed = [x for x in PAGE_TOKEN.sub('', article_text).split('\n')
              if len(x) > 60 and has_lead(x) and squash(x)[30:80] not in covered]
    if missed:
        at = next((k for k, x in enumerate(out) if x.startswith('§ Postscript')), len(out))
        out[at:at] = missed
    return '\n'.join(out), names


# A good with a section of its own, outside the produce report: "INDIGO." on a line, its report below (1846-1857).
CAPS_LINE = re.compile(r"^[A-Z][A-Z ,.&'’()—–-]{3,}$")
OWN_LEADS = {'INDIGO'}
OWN_MIN = 80            # the first paragraph below the heading must be prose of at least this many characters


def unspace(s):
    """"I N D I G O" (letterspaced heading) -> "INDIGO"."""
    return s.replace(' ', '') if re.fullmatch(r'(?:[A-Z] )+[A-Z]', s) else s


# "COMMERCIAL EPITOME. FRIDAY NIGHT.", the editor's summary of the week's trade: short notices on one or several goods, without
# headings. Printed in nearly every issue from 1849 to 1878 (as COMMERCIAL REVIEW from 1877). It ends at the next report.
EPITOME = re.compile(r'^\W*COMMERCIAL (EPITOME|REVIEW)\W*((FRIDAY|THURSDAY) (NIGHT|EVENING)\W*)?$')
EPITOME_DAY = re.compile(r'^\W*[A-Z]+DAY (NIGHT|EVENING)\W*$')
EPITOME_END = re.compile(r"^\W*(INDIGO|THE COTTON TRADE|COTTON|CORN|COFFEE|SPIRIT OF THE TRADE|EXTRACTS FROM TRADE|"
                         r"(LONDON |LIVERPOOL )?MARKETS\b|(ANNUAL|MONTHLY) (REVIEW|INDIGO|COTTON)|"
                         r"AMERICAN (GRAIN|CORN)|STATE OF THE CORN|LIVERPOOL|POSTSCRIPT|THE GAZETTE|INSURANCE|"
                         r"(COLONIAL|FOREIGN) (AND|&) (FOREIGN|COLONIAL) PRODUCE|TRANSACTIONS OF THE WEEK|FOREIGN CORR|"
                         r"THE RAILWAY MONITOR|MAILS|FOREIGN MAILS|TO READERS|NOTICES)")
EPITOME_PAGES = 3       # it never runs longer: past this the end was missed


def epitome(lines, have):
    """Paragraphs of the Commercial Epitome."""
    out, start = [], None
    for scan_page, plines in split_pages(lines):
        if start is not None and scan_page >= start + EPITOME_PAGES:
            break
        ppage = printed_page(plines)
        for i, raw in enumerate(plines):
            s = raw.strip()
            if not s:
                continue
            if start is None:
                if EPITOME.match(s):
                    start = scan_page
                continue
            head = unspace(norm_lead(s)) if len(s) < 60 else ''
            if head and CAPS_LINE.match(s.strip('*# ')) and EPITOME_END.match(head):
                return out
            if (i < 8 and len(s) < 60 and RUNNING_HEAD.search(s)) or EPITOME_DAY.match(s) or s.startswith(('<', '#')) \
                    or CAPS_LINE.match(s.strip('* ')) or TABLE_PROSE.match(s) or LEAD.match(s) or LEAD_PLAIN.match(s) \
                    or price_current(s):
                continue
            if out and out[-1]['scan_page'] == scan_page - 1 and s[:1].islower() and not out[-1]['text'].endswith('.'):
                out[-1]['text'] += ' ' + s          # run on from the page before
                out[-1]['run_on'] = 1
                continue
            if len(s) < 40 or para_key('COMMERCIAL EPITOME', s) in have:
                continue
            have.add(para_key('COMMERCIAL EPITOME', s))
            out.append(dict(section='epitome', lead='COMMERCIAL EPITOME', kind='group', parent='', concept_id='', pref_label='',
                            scan_page=scan_page, printed_page=ppage, text=s, continued=0, n_tables=0, split_inline=0, run_on=0))
    return out


def para_key(lead, text):
    return lead, re.sub(r'[^a-z]', '', text.lower())[:150]


def own_sections(lines, leads, have):
    """Paragraphs printed under a good's own heading that the produce report did not take (have: their keys)."""
    out = []
    for scan_page, plines in split_pages(lines):
        rows = [r.strip() for r in plines if r.strip()]
        for i, s in enumerate(rows[:-1]):
            if len(s) > 40 or not CAPS_LINE.match(s.strip('*# ')) or (lead := unspace(norm_lead(s))) not in OWN_LEADS:
                continue
            info, text = leads[lead], []
            for t in rows[i + 1:]:
                if t.startswith(('<', '#', '**')) or CAPS_LINE.match(t) or TABLE_PROSE.match(t) or LEAD_PLAIN.match(t) \
                        or len(t) < (40 if text else OWN_MIN) or price_current(t):
                    break
                text.append(t)
            text = ' '.join(text)
            if not text or para_key(lead, text) in have:
                continue
            have.add(para_key(lead, text))
            out.append(dict(section='own', lead=lead, kind=info['kind'], parent=info['parent'],
                            concept_id=info['concept_id'], pref_label=info['pref_label'], scan_page=scan_page,
                            printed_page=printed_page(plines), text=text, continued=0, n_tables=0, split_inline=0, run_on=0))
    return out


def parse_issue(path, leads, unlisted, trace=None):
    """Return the paragraphs of the produce report(s) in one issue. trace: a list to which (line text, event)
    is appended where the report stops or pauses, for diagnosis."""
    with gzip.open(path, 'rt', encoding='utf-8') as fh:
        lines = fh.readlines()
    paras = []
    section = None          # 'produce' | 'postscript' | None
    paused = None           # scan page where an interruption (advertisement, other heading) began
    cur = None              # current paragraph
    pending_cont = None     # (section, lead fields) waiting for "(Continued from page N)"
    seen_lead = False
    started = False         # the report's heading or dateline has been seen
    # The report runs on in columns beside the Price Current and stock tables, past "Continued on page" notes
    # and advertisements. Where it stops or gives up, it is suspended, not ended: the next paragraph that opens
    # with a curated lead takes it up again.
    suspended = None
    in_sugar = False        # the last lead taken was SUGAR or one of its sub-markets
    LEAD_FIELDS = ('section', 'lead', 'kind', 'parent', 'concept_id', 'pref_label')

    def close():
        nonlocal cur
        if cur:
            cur['text'] = re.sub(r'\s+', ' ', ' '.join(cur['text'])).strip()
            # Chandra's summary of a block it did not transcribe, run into the text
            cur['text'] = SUMMARY_IN_TEXT.sub(' ', cur['text']).strip()
            for q in split_inline(cur, leads):
                if price_current(q['text']):
                    note('price current text', q['text'])   # "duty 5d per lb—Congou—Common... 0 4 1/2 0 5"
                    continue
                paras.append(q)
        cur = None

    def lead_of(s):
        """(match, lead, info) for a line opening with a lead, else None."""
        m = LEAD.match(s) or LEAD_PLAIN.match(s)
        bare = False
        if not m:
            m, bare = LEAD_BARE.match(s) or LEAD_TITLE.match(s), True
        if not m:
            return None
        lead, info = match_lead(m.group(1), leads)
        if info and info['kind'] == 'sugar_subhead':
            # "MAURITIUS.—" or "REFINED.—" is sugar only inside the sugar report, and only as the whole lead
            if not in_sugar or lead != norm_lead(m.group(1)):
                info = None
            else:
                info = dict(info, kind='subhead')
        if bare and (not info or lead != norm_lead(m.group(1))):
            return None
        return m, lead, info

    def stop(event, s):
        nonlocal section, paused, suspended
        note(event, s)
        close()
        if section:
            suspended = section
        section, paused = None, None

    def note(event, s):
        if trace is not None:
            trace.append((s[:100], event))

    def pause(scan_page):
        nonlocal paused
        close()
        if paused is None:
            paused = scan_page

    for scan_page, plines in split_pages(lines):
        ppage = printed_page(plines)
        if section and paused is not None and scan_page > paused + PAUSE_PAGES:
            stop('gave up after pause', f'page {scan_page}')
        first_content = True
        for i, raw in enumerate(plines):
            s = ETC.sub(r'\1', raw.strip())
            if not s:
                continue
            if (PRODUCE.search(s[:60]) and not NOT_HEADING.search(s)) or (not started and MINCING.match(s)):
                close(); section, paused, seen_lead, started, suspended = 'produce', None, False, True, None
                continue
            pm = POSTSCRIPT.match(s)
            if pm and len(s) < 600:
                close(); section, paused, seen_lead, suspended = 'postscript', None, False, None
                s = pm.group(2).strip()          # "POSTSCRIPT. Friday Evening. SUGAR.—Home refined ..."
                if not s:
                    continue
            m = CONT_FROM.match(s)
            if m and pending_cont:
                section, fields = pending_cont
                pending_cont, paused = None, None
                cur = dict(fields, scan_page=scan_page, printed_page=ppage, text=[], continued=1,
                           n_tables=0, split_inline=0, run_on=0)
                rest = s[m.end():].lstrip(' .)')
                if rest:
                    cur['text'].append(rest)
                continue
            if section is None:
                lm = lead_of(s) if suspended else None
                if not (lm and lm[2] and lm[2]['kind'] not in ('skip', 'caption') and len(lm[0].group(2)) >= 20
                        and not PRICE_ROW.match(lm[0].group(2))):
                    continue
                note('resumed', s)
                section, suspended, paused = suspended, None, None
            if i < 8 and RUNNING_HEAD.search(s) and len(s) < 60:
                continue                     # running head at the top of a page
            if HARD_STOP.match(s):
                stop('hard stop', s); continue
            lm = lead_of(s)
            if lm and lm[2] and PRICE_ROW.match(lm[0].group(2)):
                note('price current row', s)
                continue
            if not lm and HEADING.match(s) and not s.startswith(('<', '#')):
                full = match_lead(s, leads)
                if full[1] and full[0] == norm_lead(s) and full[1]['kind'] != 'sugar_subhead':
                    if full[1]['kind'] in ('skip', 'caption'):
                        continue             # "SANTOS COFFEE." over its futures table
                    # the lead printed on a line of its own, its paragraph below
                    close(); seen_lead = True; paused = None
                    info = full[1]
                    in_sugar = 'SUGAR' in (full[0], info['parent'])
                    cur = dict(section=section, lead=full[0], kind=info['kind'], parent=info['parent'],
                               concept_id=info['concept_id'], pref_label=info['pref_label'],
                               scan_page=scan_page, printed_page=ppage, text=[],
                               continued=0, n_tables=0, split_inline=0, run_on=0)
                    first_content = False
                    continue
            if lm:
                m, lead, info = lm
                if info and info['kind'] == 'skip':
                    continue
                if info and info['kind'] == 'caption':
                    continue                 # a table caption inside a paragraph
                if info:
                    close(); seen_lead = True; paused = None
                    in_sugar = 'SUGAR' in (lead, info['parent'])
                    cur = dict(section=section, lead=lead, kind=info['kind'], parent=info['parent'],
                               concept_id=info['concept_id'], pref_label=info['pref_label'],
                               scan_page=scan_page, printed_page=ppage, text=[m.group(2)],
                               continued=0, n_tables=0, split_inline=0, run_on=0)
                    first_content = False
                    if CONT_ON.search(s):        # "RAPESEED quiet ... (Continued on page 869)."
                        pending_cont = (section, {k: cur[k] for k in LEAD_FIELDS})
                        stop('continued on', s)
                    continue
                if s.startswith('**'):       # an unlisted bold lead: an advertisement or notice
                    unlisted[lead] += 1
                    note('pause: unlisted bold lead', s)
                    pause(scan_page); first_content = False; continue
            if TABLE_PROSE.match(s) or (HEADING.match(s) and not s.startswith('<')) or TITLE_LINE.match(s):
                if cur is None and not seen_lead:
                    continue                 # "TRANSACTIONS OF THE WEEK", "MINCING LANE, FRIDAY EVENING"
                note('pause: heading or table prose', s)
                pause(scan_page); first_content = False; continue
            if paused is not None or cur is None:
                first_content = False
                continue
            if s.startswith('<'):
                if s.startswith('<table'):
                    cur['n_tables'] += 1
                first_content = False
                continue
            if first_content and scan_page != cur['scan_page']:
                # first text on a new page: a run-on only if the paragraph stopped mid-sentence
                prev = (cur['text'][-1] if cur['text'] else '').rstrip()
                if prev.endswith(('.', ':', '!', '?', ')')) and s[:1].isupper():
                    note('pause: new page, sentence ended', s)
                    pause(scan_page); first_content = False; continue
                cur['run_on'] = 1
                cur['text'].append(s)
                note('pause: run-on at new page', s)
                pause(scan_page); first_content = False
                continue                     # the next lines may belong to another report: wait for a lead
            first_content = False
            if CONT_ON.search(s):
                cur['text'].append(s)
                pending_cont = (section, {k: cur[k] for k in LEAD_FIELDS})
                stop('continued on', s)
                continue
            cur['text'].append(s)
    close()
    # Microfilm sometimes repeats a page (the same printed page filmed twice): keep the first reading.
    kept, seen = [], set()
    for p in paras:
        key = para_key(p['lead'], p['text'])
        if not key[1]:
            continue        # a lead whose text was read on a repeated page ("Continued from page 711")
        if key in seen and len(key[1]) > 20:
            continue
        seen.add(key)
        kept.append(p)
    return kept + own_sections(lines, leads, seen) + epitome(lines, seen)


def read_issue(job):
    """(kind, paragraphs, unlisted leads) of one issue, for the worker pool."""
    path, volume_id, leads = job
    with gzip.open(path, 'rt', encoding='utf-8') as fh:
        first = fh.read(400)
    kind, unlisted = issue_kind(volume_id, first), collections.Counter()
    return kind, parse_issue(path, leads, unlisted) if kind == 'weekly' else [], unlisted


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ocr-root', required=True, help='an ocr_13 tree (manifest/ and text/)')
    ap.add_argument('--out', default=os.path.join(REPO, 'build', 'economist'))
    ap.add_argument('--leads-report', action='store_true')
    ap.add_argument('--jobs', type=int, default=4, help='worker processes')
    a = ap.parse_args()

    leads = load_leads(LEADS_TSV)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.ocr_root, 'manifest', 'volumes.tsv'), encoding='utf-8') as fh:
        vols = list(csv.DictReader(fh, delimiter='\t'))

    unlisted = collections.Counter()
    issues_out, para_rows = [], []
    with multiprocessing.Pool(a.jobs) as pool:
        parsed = pool.map(read_issue, [(os.path.join(a.ocr_root, v['text_path']), v['volume_id'], leads) for v in vols],
                          chunksize=20)
    for v, (kind, paras, missed) in zip(vols, parsed):
        unlisted.update(missed)
        issues_out.append(dict(volume_id=v['volume_id'], kind=kind, date=v['date'], year=v['year'],
                               volume=v['volume'], pages=v['pages'], produce_paragraphs=len(paras),
                               produce_commodities=len({p['lead'] for p in paras if p['section'] == 'produce'})))
        for n, p in enumerate(paras, 1):
            para_rows.append(dict(volume_id=v['volume_id'], date=v['date'], year=v['year'], para_no=n,
                                  section=p['section'], scan_page=p['scan_page'], printed_page=p['printed_page'],
                                  lead=p['lead'], kind=p['kind'], parent=p['parent'], concept_id=p['concept_id'],
                                  pref_label=p['pref_label'], continued=p['continued'], run_on=p['run_on'],
                                  split_inline=p.get('split_inline', 0), n_tables=p['n_tables'],
                                  chars=len(p['text']), check_long=int(len(p['text']) > 2500), text=p['text']))

    with open(os.path.join(a.out, 'economist_issues.tsv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(issues_out[0]), delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(issues_out)
    with gzip.open(os.path.join(a.out, 'economist_produce_paragraphs.tsv.gz'), 'wt', newline='', encoding='utf-8') as fh:
        w = csv.DictWriter(fh, fieldnames=list(para_rows[0]), delimiter='\t', lineterminator='\n')
        w.writeheader(); w.writerows(para_rows)

    kinds = collections.Counter(i['kind'] for i in issues_out)
    weekly = [i for i in issues_out if i['kind'] == 'weekly']
    found = sum(1 for i in weekly if i['produce_paragraphs'])
    print(f'issues: {dict(kinds)}')
    print(f'weekly issues with a produce report: {found}/{len(weekly)}; paragraphs: {len(para_rows)}')
    missing = [i['volume_id'] for i in weekly if not i['produce_paragraphs']]
    if missing:
        print('weekly issues without one:', ' '.join(missing))
    if a.leads_report:
        print('unlisted bold leads that ended a produce report (count):')
        for k, n in unlisted.most_common(150):
            print(f'  {n:4d}  {k}')


if __name__ == '__main__':
    sys.exit(main())
