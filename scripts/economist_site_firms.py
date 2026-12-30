"""Firm pages for the Economist reading site (used by build_economist_site.py).

The firms come from the London Gazette's partnership notices, 1789-1914 (layer2_llm/firms/: PARTNERSHIPS.md,
LINKING.md, TRADES.md). A page is made for every London firm with two or more notices, and for every firm an
Economist Gazette-list entry links to (firms_economist_tags.py). Each page lists the firm's names, partners, trades
and streets with their years, every notice with a passage and a link to its Gazette issue, and the Economist
articles that print it. Firms are found by rule: the pages say so.

Inputs, all in build/firms/ (if they are missing the site is built without firms):
  firms.tsv.gz, firm_notices.tsv.gz, notice_trades.tsv.gz, economist_firm_tags.tsv, lg_partnership_records.tsv.gz
and layer2_llm/firms/firm_id_register.tsv (retired ids get a page that sends the reader on).
"""
import collections
import csv
import gzip
import os
import re
import sys

csv.field_size_limit(sys.maxsize)
PASSAGE = 600


def _tsv(path):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt', encoding='utf-8', newline='') as f:
        yield from csv.DictReader(f, delimiter='\t')


def load(repo):
    d = os.path.join(repo, 'build', 'firms')
    need = ['firms.tsv.gz', 'firm_notices.tsv.gz', 'notice_trades.tsv.gz', 'economist_firm_tags.tsv',
            'lg_partnership_records.tsv.gz']
    if not all(os.path.exists(os.path.join(d, n)) for n in need):
        print('firms: inputs missing in build/firms; site built without firms')
        return None
    tags = collections.defaultdict(list)          # (volume_id, art_no) -> [firm_id]
    tagged = set()
    for r in _tsv(os.path.join(d, 'economist_firm_tags.tsv')):
        if r['firm_id']:
            tags[(r['volume_id'], r['art_no'])].append(r['firm_id'])
            tagged.add(r['firm_id'])
    # curated links of other articles (a successor company's meetings, say) to a firm, by one of its notices
    cur = os.path.join(repo, 'layer2_llm', 'firms', 'curated_economist_firm_articles.tsv')
    if os.path.exists(cur):
        firm_of = {r['notice_id']: r['firm_id'] for r in _tsv(os.path.join(d, 'firm_notices.tsv.gz'))}
        for r in _tsv(cur):
            f = firm_of.get(r['notice_id'])
            if f:
                tags[(r['volume_id'], r['art_no'])].append(f)
                tagged.add(f)
            else:
                print(f"firms: curated article link {r['volume_id']} {r['art_no']}: notice {r['notice_id']} has no firm")
    # the firm's entry in the Post Office London Directory, 1895 (scripts/firms_directory_1895.py)
    directory = {}
    dpath = os.path.join(d, 'firm_directory_links.tsv')
    if os.path.exists(dpath):
        for r in _tsv(dpath):
            directory[r['firm_id']] = r
    # works on the OS London maps (scripts/firms_os_works.py)
    works = collections.defaultdict(list)
    wpath = os.path.join(d, 'firm_os_works.tsv')
    if os.path.exists(wpath):
        for r in _tsv(wpath):
            works[r['firm_id']].append(r)
    firms = {}
    for r in _tsv(os.path.join(d, 'firms.tsv.gz')):
        if (r['london'] == 'yes' and (int(r['n_notices']) > 1 or r['firm_id'] in directory or r['firm_id'] in works)) \
                or r['firm_id'] in tagged:
            firms[r['firm_id']] = r
    notices = collections.defaultdict(list)
    want = set()
    for r in _tsv(os.path.join(d, 'firm_notices.tsv.gz')):
        if r['firm_id'] in firms:
            notices[r['firm_id']].append(r)
            want.add(r['notice_id'])
    text = {}
    for r in _tsv(os.path.join(d, 'lg_partnership_records.tsv.gz')):
        if r['notice_id'] in want:
            text[r['notice_id']] = r['text']
    trades = collections.defaultdict(dict)        # firm -> heading -> (process, commodity, activity)
    nf = {n: f for f, ns in notices.items() for n in (x['notice_id'] for x in ns)}
    for r in _tsv(os.path.join(d, 'notice_trades.tsv.gz')):
        f = nf.get(r['notice_id'])
        if f:
            trades[f][r['heading']] = (r['process_id'], r['commodity_id'], r['activity'])
    retired = {}
    reg = os.path.join(repo, 'layer2_llm', 'firms', 'firm_id_register.tsv')
    if os.path.exists(reg):
        for r in _tsv(reg):
            if r['status'] == 'retired' and r['replaced_by'] in firms:
                retired[r['firm_id']] = r['replaced_by']
    for f in firms:
        notices[f].sort(key=lambda r: (int(r['year']), r['notice_id']))
    names = {f: name_of(firms[f], notices[f]) for f in firms}
    print(f'firms: {len(firms)} firm pages ({sum(1 for f in firms if f in tagged)} named in the Economist), '
          f'{sum(len(v) for v in tags.values())} Economist entries linked, {len(retired)} retired ids, '
          f'{sum(1 for f in firms if f in directory)} in the 1895 directory, {sum(1 for f in firms if f in works)} with '
          f'works on the OS maps')
    return {'firms': firms, 'notices': notices, 'text': text, 'trades': trades, 'tags': tags, 'names': names,
            'retired': retired, 'directory': {f: v for f, v in directory.items() if f in firms},
            'works': {f: v for f, v in works.items() if f in firms}}


def _first(spans):
    """'Smith and Co (1843–1850) | SMITH AND CO (1902)' -> the most used name, as printed."""
    best, n = '', -1
    for part in spans.split(' | '):
        m = re.match(r'^(.*) \((\d{4})(?:–(\d{4}))?\)$', part)
        if not m:
            continue
        span = int(m.group(3) or m.group(2)) - int(m.group(2))
        if span > n:
            best, n = m.group(1), span
    return best


def _case(x):
    return x.title().replace(' And ', ' and ').replace(' Of ', ' of ') if x.isupper() else x


def name_of(firm, notices):
    """The name the firm's notices print most often (the latest printing of it); else its partners' surnames."""
    keys = collections.Counter(n['style_key'] for n in notices if n['style_key'])
    if keys:
        top = keys.most_common(1)[0][1]
        best = [n for n in notices if n['style_key'] and keys[n['style_key']] == top][-1]['style']
        best = re.split(r'(?i),?\s+(?:of|at|in)\s+(?:no\.|\d|the\s)', best)[0]
        return _case(re.sub(r'(?i)^the\s+', '', best.strip(' ,.)(')))
    people = []
    for r in notices:
        for p in r['partners'].split('; '):
            if p and p not in people:
                people.append(p)
    surn = []
    for p in people:
        s = p.split()[-1].strip('.,')
        if s.lower() in ('younger', 'elder', 'junior', 'senior', 'jun', 'sen'):
            s = p.split()[-3] if len(p.split()) > 2 else s
        if s not in surn:
            surn.append(s)
    return ' and '.join(surn[:3]) + (' and others' if len(surn) > 3 else '') if surn else firm['firm_id']


def article_tags(data, key):
    """(firm_id, name, entries) for one article, most entries first."""
    if not data:
        return []
    c = collections.Counter(f for f in data['tags'].get(key, []) if f in data['firms'])
    return [(f, data['names'][f], n) for f, n in c.most_common()]


PO1895 = 'https://leicester.contentdm.oclc.org/digital/collection/p16445coll4/id/8848'
LONDON_MAP = 'https://jimclifford.ca/spark-drive-archive/london_industry/'
OS_EDITION = {'1865': 'OS first series, c.1865–75', '1893': 'OS revision, 1893–95'}
WORKS_VIA = {'directory': 'the works firm’s 1895 directory entry is this firm’s',
             'name': 'the works firm has this firm’s name and trade', 'label': 'the map label names the firm',
             'curated': 'checked by hand'}


def works_html(ws, esc):
    if not ws:
        return ''
    items = []
    for w in sorted(ws, key=lambda x: (x['edition'], x['os_label'])):
        bits = [f'<b>{esc(w["os_label"])}</b>']
        if w['map_type'] and w['map_type'] not in ('General', 'Error'):
            bits.append(esc(w['map_type']))
        bits.append(OS_EDITION.get(w['edition'], esc(w['edition'])))
        if w['lat'] and w['lon']:
            bits.append(f'<a href="https://www.openstreetmap.org/?mlat={esc(w["lat"])}&amp;mlon={esc(w["lon"])}'
                        f'#map=17/{esc(w["lat"])}/{esc(w["lon"])}">where</a>')
        if w['graces_page']:
            bits.append(f'<a href="https://www.gracesguide.co.uk/{esc(w["graces_page"])}">Grace’s Guide</a>')
        if w['qid']:
            bits.append(f'<a href="https://www.wikidata.org/wiki/{esc(w["qid"])}">Wikidata</a>')
        items.append(f'<li>{" · ".join(bits)} <span class="small">({WORKS_VIA.get(w["via"], esc(w["via"]))})</span></li>')
    return ('<h2>Works on the Ordnance Survey’s London maps</h2><ul class="plain">' + ''.join(items) + '</ul>'
            f'<p class="small">From the <a href="{LONDON_MAP}">London industry map</a>, which digitises the works the '
            'OS maps label. A works is linked to this firm by rule; read the label and the firm’s trades together.</p>')





def _years(r, in_dir):
    first, last = int(r['first_year']), int(r['last_year'])
    if in_dir:
        first, last = min(first, 1895), max(last, 1895)
    return first, last


def write_pages(data, hub, articles, h):
    """articles: firm_id -> [(iso date, article url, title)]. h: helpers (write, page, esc, u, nice_date, HUB, commodity_pages)."""
    if not data:
        return
    esc, u, HUB = h['esc'], h['u'], h['HUB']
    firms, names = data['firms'], data['names']
    com_pages = h['commodity_pages']
    note = ('<p class="small">This firm is read by rule from the <i>London Gazette</i>’s partnership notices: its '
            'notices are linked by name, partner, street and trade (about nine links in ten are right when checked). '
            'Read the notices before relying on it.</p>')
    for f, r in firms.items():
        ns = data['notices'][f]
        own = [n for n in ns if not n['printing_of']]
        where = 'London' if r['london'] == 'yes' else (r['town'].title() if r['town'] else 'place not read')
        years = r['first_year'] if r['first_year'] == r['last_year'] else f"{r['first_year']}–{r['last_year']}"

        def spans(s, people=False):
            # a partner "name" of more than six words is a run of signatures the parser could not split: left out
            xs = [x for x in s.split(' | ') if x and not (people and len(x.split()) > 8)] if s else []
            return ''.join(f'<li>{esc(_case(x))}</li>' for x in xs)
        trade_items = []
        for head, (proc, com, act) in sorted(data['trades'][f].items()):
            bits = []
            if com and com.replace(':', '-') in com_pages:
                bits.append(f'<a href="{u(HUB, "commodity/" + com.replace(":", "-") + ".html")}">commodity</a>')
            if proc:
                bits.append('v5 ' + esc(proc.replace('proc:', '').replace('_', ' ')))
            trade_items.append(f'<li>{esc(head)}' + (f' <span class="small">({"; ".join(bits)})</span>' if bits else '')
                               + '</li>')
        econ = sorted(set(articles.get(f, [])))
        econ_html = ''
        if econ:
            econ_html = '<h2>In The Economist</h2><ul class="plain">' + ''.join(
                f'<li><a href="{url}">{esc(t)}</a> <span class="small">{h["nice_date"](d)}</span></li>'
                for d, url, t in econ) + '</ul>'
        dir_html = ''
        de = data['directory'].get(f)
        if de:
            dir_html = (f'<h2>Post Office London Directory, 1895</h2><blockquote class="small">{esc(de["entry_text"])}'
                        f'</blockquote><p class="small">Commercial part, p. {esc(de["printed_page"])} '
                        f'(<a href="{PO1895}">scan</a>, University of Leicester Special Collections, CC BY-NC). '
                        f'Linked by rule: the same name, and {esc(de["evidence"])}. Read the entry against the '
                        f'notices: a firm of the same name may be another firm.</p>')
        items = []
        for n in ns:
            txt = re.sub(r'\s+', ' ', data['text'].get(n['notice_id'], ''))
            if len(txt) > PASSAGE:
                txt = txt[:PASSAGE].rsplit(' ', 1)[0] + ' …'
            facts = ' · '.join(esc(x) for x in (n['style'], n['trade'], n['address']) if x)
            rep = ' <span class="small">(printed again)</span>' if n['printing_of'] else ''
            items.append(f'''<li><p><b>{esc(n['date'])}</b>{rep} · <a href="{esc(n['source_url'])}">Gazette issue
{esc(n['source_url'].rsplit('/', 1)[-1])}</a></p><p class="small">{facts}</p>
<p class="small">Partners: {esc(n['partners'])}{(' · retiring: ' + esc(n['retiring'])) if n['retiring'] else ''}</p>
<blockquote class="small">{esc(txt)}</blockquote></li>''')
        body = f'''<main class="page"><p class="meta"><a href="{u(HUB, 'firms.html')}">Firms</a> · {esc(where)} · {years}
· {len(own)} notice{'s' if len(own) != 1 else ''}{' · in the 1895 directory' if de else ''}</p>
<h1>{esc(names[f])}</h1>{note}
{('<h2>Names</h2><ul class="plain">' + spans(r['styles']) + '</ul>') if r['styles'] else ''}
<h2>Partners</h2><ul class="plain">{spans(r['partners'], True)}</ul>
{('<h2>Trades</h2><ul class="plain">' + ''.join(trade_items) + '</ul>') if trade_items else ''}
{('<h2>Streets</h2><ul class="plain">' + spans(r['streets']) + '</ul>') if r['streets'] else ''}
{econ_html}
{dir_html}
{works_html(data['works'].get(f, []), esc)}
<h2>Notices</h2><ol class="plain notices">{''.join(items)}</ol>
<p class="small">Firm {esc(f)}. The notices are from the <i>London Gazette</i> OCR
(<a href="https://github.com/jburnford/ocr_11">ocr_11</a>, CC0); each links to its issue on thegazette.co.uk.</p></main>'''
        h['write'](os.path.join(hub, 'firm', f + '.html'), h['page'](names[f], body))
    for old, new in data['retired'].items():
        body = f'''<main class="page"><h1>Firm moved</h1><p>This firm is now
<a href="{u(HUB, 'firm/' + new + '.html')}">{esc(names[new])}</a>.</p></main>
<script>location.replace('{u(HUB, 'firm/' + new + '.html')}');</script>'''
        h['write'](os.path.join(hub, 'firm', old + '.html'), h['page']('Firm moved', body))
    def span(f):   # years attested, the 1895 directory included
        a, b = _years(firms[f], f in data['directory'])
        return b - a

    def n_own(f):
        return int(firms[f]['n_notices'])
    n_art = {f: len({x[1] for x in articles.get(f, [])}) for f in firms}
    # ranked by notices (each a change of partners), then by years attested, then by name
    order = sorted(firms, key=lambda f: (-n_own(f), -span(f), names[f].lower().lstrip("'\""), f))
    rows = []
    for k, f in enumerate(order, 1):
        r = firms[f]
        yrs = r['first_year'] if r['first_year'] == r['last_year'] else f"{r['first_year']}–{r['last_year']}"
        where = 'London' if r['london'] == 'yes' else r['town'].title()
        econ = f' · in {n_art[f]} Economist article{"s" if n_art[f] != 1 else ""}' if n_art[f] else ''
        econ += ' · in the 1895 directory' if f in data['directory'] else ''
        nw = len({w['record_id'] for w in data['works'].get(f, [])})
        econ += f' · {nw} works on the OS maps' if nw else ''
        rows.append(f'<li data-n="{n_own(f)}" data-span="{span(f)}" data-econ="{n_art[f]}" data-name="{esc(names[f].lower())}">'
                    f'<span class="rank">{k}.</span> <a href="{u(HUB, "firm/" + f + ".html")}">{esc(names[f])}</a> '
                    f'<span class="small">{n_own(f)} notice{"s" if n_own(f) != 1 else ""} · {esc(where)} · {yrs}{econ}</span></li>')
    lst = '<ul class="plain filtered ranked" id="firms">' + ''.join(rows) + '</ul>'
    n_econ = sum(1 for f in firms if n_art[f])
    sort_js = """<script>(function(){
  const ul=document.getElementById('firms'), sel=document.getElementById('rank-by'); if(!ul||!sel) return;
  const items=[...ul.children];
  const by={n:(a,b)=>b.dataset.n-a.dataset.n||b.dataset.span-a.dataset.span,
            span:(a,b)=>b.dataset.span-a.dataset.span||b.dataset.n-a.dataset.n,
            econ:(a,b)=>b.dataset.econ-a.dataset.econ||b.dataset.n-a.dataset.n,
            name:(a,b)=>a.dataset.name.localeCompare(b.dataset.name)};
  sel.addEventListener('change',()=>{ const s=[...items].sort(by[sel.value]);
    s.forEach((li,k)=>{ li.querySelector('.rank').textContent=(k+1)+'.'; ul.appendChild(li); }); });
})();</script>"""
    body = f'''<main class="page"><h1>Firms</h1>
<p class="small">{len(firms):,} firms read from the <i>London Gazette</i>’s partnership notices, 1789–1914: every London
firm with two or more notices or an entry in the 1895 <i>Post Office London Directory</i>
({len(data['directory']):,} are found there), and every firm the Economist’s Gazette lists name ({n_econ:,}).
{len(data['works']):,} are linked to works on the Ordnance Survey’s London maps.
Ranked by the number of
their notices: each notice records a change of partners, so a high rank means a long-lived firm that changed hands
often, not a large one. The firms are found by rule, not by hand: read the notices.</p>
<div class="search-box"><input type="search" id="filter" placeholder="Filter firms…" aria-label="Filter firms"></div>
<p class="small"><label for="rank-by">Rank by</label> <select id="rank-by">
<option value="n">most notices</option><option value="span">longest span of years (directory included)</option>
<option value="econ">most Economist articles</option><option value="name">name, A–Z</option></select></p>
{lst}</main>'''
    h['write'](os.path.join(hub, 'firms.html'), h['page']('Firms', body,
               scripts=f'<script src="{u(HUB, "assets/filter.js")}"></script>' + sort_js))
