#!/usr/bin/env python3
"""Build a static reading site for the public-domain Economist (ocr_13): each article's clean text beside
the scan of its page.

Inputs (build/economist/, from parse_economist.py, parse_economist_articles.py, tag_economist_articles.py)
and the ocr_13 manifest. Output: a static site (plain HTML, CSS and a little JavaScript; no build tools,
no external fonts or scripts) for GitHub Pages or any web server. Scans are not copied: each page image
is loaded from the Internet Archive item the OCR was made from.

The full run (about 8,000 items) is too big for one GitHub Pages site (1 GB) and one search index, so the
site is split: a hub, and one site per period (PERIODS), each in its own repository and served from the same
host, so every link is root-relative (/the_economist_1908_1925/a/...).

Hub (the_economist/):
  index.html                     the run, issue by issue (links into the period sites)
  search.html                    full-text search: the period sites' Pagefind indexes, merged in the browser
  commodities.html, commodity/<concept>.html   articles naming each commodity
  places.html, place/<qid>.html  articles naming each place (growths, ports, markets, countries)
  about.html, 404.html           (404 sends old /the_economist/a/... addresses to their period site)
  assets/                        CSS and JavaScript for every site
Period site (the_economist_<start>_<end>/):
  index.html                     the period's issues
  issues/<date>.html             one issue's contents, by section
  404.html                       sends an article address a later parse no longer makes to its issue
  a/<date>/<slug>.html           one article: text, details, tags, citation; scan on the right
  pagefind/                      the period's search index (with --pagefind)

An article's address is its period, issue date and a slug of its title and printed page, so it does not
change when the parser is improved (unless the title or page it reads changes). Period boundaries are part
of every address: never change them.

Usage:
  python3 scripts/build_economist_site.py --ocr-root /path/to/ocr_13 [--build build/economist]
                                          [--out build/economist_sites] [--pagefind]
Each site is written to <out>/<site name>/; copy each into its repository. Serve <out> itself to test
(python3 -m http.server -d build/economist_sites), since links are root-relative.
"""
import argparse
import collections
import csv
import datetime
import gzip
import html
import json
import os
import re
import shutil
import subprocess
import sys

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

SITE_TITLE = 'The Economist: a reading edition'
SITE_SUB = 'The public-domain issues of The Economist, article by article, with each page’s scan beside its text'
HOST = 'https://jimclifford.ca'
HUB = 'the_economist'
# Period sites. Every article address contains its period's site name: never move a boundary.
PERIODS = [(1843, 1869), (1870, 1889), (1890, 1907), (1908, 1925)]
PAGEFIND = 'pagefind@1.6.0'


def period_site(year):
    year = int(year)
    for s, e in PERIODS:
        if s <= year <= e:
            return f'{HUB}_{s}_{e}'
    raise ValueError(f'no period for {year}')


def u(site, path=''):
    """Root-relative address of a page in one of the sites."""
    return f'/{site}/{path}'
SECTIONS = [
    ('leader', 'Leading articles'),
    ('notes', 'Notes on Business and Finance'),
    ('correspondence', 'Foreign and Colonial Correspondence'),
    ('letters', 'Letters to the Editor'),
    ('reviews', 'Reviews of Books'),
    ('new_issues', 'New Loans and Capital Issues'),
    ('company_meetings', 'Company Meetings'),
    ('commercial', 'The Commercial Times'),
    ('statistics', "Bankers' Gazette, stock and traffic returns"),
    ('back_matter', 'Notices and prospectuses'),
    ('supplement', 'Supplement (with its own contents)'),
]
SECTION_NAME = dict(SECTIONS)
SMALL = {'a', 'an', 'and', 'as', 'at', 'but', 'by', 'for', 'from', 'in', 'into', 'of', 'on', 'or', 'the', 'to',
         'with', 'its', 'v', 'vs', 'de', 'la', 'du'}
BOILERPLATE = re.compile(r'^\W*(TERMS OF SUBSCRIPTION|TABLE OF CONTENTS)', re.I)
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']


def esc(s):
    return html.escape(s or '', quote=True)


def title_case(s):
    """THE YEAR'S REVENUE AND THE DEFICIT. -> The Year's Revenue and the Deficit"""
    s = s.strip().rstrip('.').strip()
    if sum(c.isupper() for c in s) < 0.6 * max(1, sum(c.isalpha() for c in s)):
        return s
    out = []
    for k, w in enumerate(re.split(r'(\s+|—|–|-)', s.lower())):
        if not w.strip() or w in '—–-':
            out.append(w)
            continue
        prev = ''.join(out).rstrip()
        if re.fullmatch(r'[(\[]*([a-z]\.){2,}[)\],]*', w):            # (W.A.), U.S.
            out.append(w.upper())
        elif k and w in SMALL and not prev.endswith(('—', '–', ':')):
            out.append(w)
        elif re.fullmatch(r'(i{1,3}|iv|v|vi{1,3}|ix|x|u\.s\.|w\.a\.|l\.c\.c\.)\.?', w):
            out.append(w.upper())
        elif w.startswith(('mc', "o'")) and len(w) > 2:
            out.append(w[:2].capitalize() + w[2:].capitalize())
        else:
            lead = re.match(r'^[(\[‘"“]*', w).end()
            out.append(w[:lead] + w[lead:lead + 1].upper() + w[lead + 1:])
    t = ''.join(out)
    return t[:1].upper() + t[1:]


def slugify(s, n=7):
    w = re.findall(r'[a-z0-9]+', s.lower().replace("'", '').replace('’', ''))
    w = [x for x in w if x not in ('the', 'a', 'an')] or w
    return '-'.join(w[:n]) or 'untitled'


def iso_date(volume_id):
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', volume_id)
    return f'{m.group(1)}-{m.group(2)}-{m.group(3)}'


def nice_date(iso):
    y, m, d = map(int, iso.split('-'))
    return f'{d} {MONTHS[m - 1]} {y}'


def read_tsv_gz(path):
    with gzip.open(path, 'rt', encoding='utf-8') as fh:
        yield from csv.DictReader(fh, delimiter='\t')


# --------------------------------------------------------------------------------------------- templates

CSS = r'''
:root{--paper:#fbf8f1;--ink:#1d1b17;--muted:#6b655a;--rule:#ddd5c4;--accent:#1f4e5f;--mark:#f3e7c4;
--serif:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,serif;
--sans:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif}
*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink)}
body{font-family:var(--serif);font-size:18px;line-height:1.55}
a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:2px}
a:hover{text-decoration-thickness:2px}
header.site{border-bottom:1px solid var(--rule);padding:.7rem 1.4rem;display:flex;gap:1.4rem;align-items:baseline;
flex-wrap:wrap;font-family:var(--sans);font-size:.88rem;background:var(--paper);position:sticky;top:0;z-index:5}
header.site .brand{font-family:var(--serif);font-size:1.15rem;font-weight:600;color:var(--ink);text-decoration:none;
margin-right:auto}
header.site nav a{margin-left:1rem;color:var(--muted);text-decoration:none}
header.site nav a:hover{color:var(--accent)}
main.page{max-width:60rem;margin:0 auto;padding:1.6rem 1.4rem 4rem}
h1{font-size:2rem;line-height:1.2;margin:.3rem 0 .6rem;font-weight:600}
h2{font-size:1.3rem;margin:2rem 0 .6rem;border-bottom:1px solid var(--rule);padding-bottom:.25rem;font-weight:600}
h3{font-size:1.05rem;margin:1.4rem 0 .4rem;font-variant:small-caps;letter-spacing:.03em;font-weight:600}
.meta,.small{font-family:var(--sans);font-size:.85rem;color:var(--muted)}
.lede{font-size:1.1rem;color:var(--muted);margin-top:0}
ul.plain{list-style:none;padding:0;margin:0}ul.plain li{padding:.28rem 0;border-bottom:1px dotted var(--rule)}
.years{display:grid;grid-template-columns:repeat(auto-fill,minmax(15rem,1fr));gap:1.2rem}
.year h3{margin-top:0}.year .mo{display:flex;gap:.1rem;align-items:baseline}.year .mo .small{width:2.4rem}.year a{display:inline-block;margin:0 .5rem .2rem 0;font-family:var(--sans);font-size:.85rem}
.toc .sec{margin-top:1.4rem}.toc li{display:flex;gap:.8rem}.toc li .pg{margin-left:auto;font-family:var(--sans);
font-size:.8rem;color:var(--muted);white-space:nowrap}
.tags a{display:inline-block;font-family:var(--sans);font-size:.78rem;padding:.1rem .5rem;margin:0 .3rem .35rem 0;
border:1px solid var(--rule);border-radius:1rem;text-decoration:none;background:#fff8}
.tags a span{color:var(--muted)}
/* article: text left, scan right */
.reader{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);min-height:calc(100vh - 3rem)}
.reader .text{padding:1.6rem 2rem 5rem;max-width:44rem;justify-self:end;width:100%}
.reader .text p{margin:0 0 .95rem;text-align:justify;hyphens:auto}
.reader .scan{position:sticky;top:3rem;height:calc(100vh - 3rem);background:#2a2824;display:flex;flex-direction:column}
.scan .bar{display:flex;gap:.5rem;align-items:center;padding:.45rem .7rem;font-family:var(--sans);font-size:.8rem;
color:#e9e2d2;background:#1c1a17}
.scan .bar button{font:inherit;color:inherit;background:#3a362f;border:0;border-radius:.3rem;padding:.25rem .6rem;cursor:pointer}
.scan .bar button:hover{background:#4c473e}.scan .bar a{color:#cfe3ea;margin-left:auto}
.scan .view{flex:1;overflow:auto;text-align:center}
.scan img{max-width:100%;height:auto;display:block;margin:0 auto;background:#ece6d8;min-height:40vh}
.scan.zoom img{max-width:none;width:180%}
.pgmark{display:inline-block;font-family:var(--sans);font-size:.7rem;color:var(--muted);border:1px solid var(--rule);
border-radius:.25rem;padding:0 .35rem;margin:0 .2rem;cursor:pointer;vertical-align:.1em}
.pgmark.on{background:var(--mark);color:var(--ink)}
.table-note{font-family:var(--sans);font-size:.8rem;color:var(--muted);border-left:3px solid var(--rule);
padding:.3rem .7rem;margin:0 0 1rem;cursor:pointer}
.table-note:hover{border-color:var(--accent)}
.lead{font-variant:small-caps;font-weight:600;letter-spacing:.02em}
.details{margin:1.6rem 0;padding:1rem 1.1rem;background:#fff9;border:1px solid var(--rule);border-radius:.4rem;
font-family:var(--sans);font-size:.82rem;line-height:1.5}
.details dt{color:var(--muted);float:left;width:7.5rem;clear:left}.details dd{margin:0 0 .3rem 7.8rem}
.cite{font-family:var(--serif);font-size:.9rem;background:var(--paper);border:1px dashed var(--rule);padding:.5rem .7rem;
margin-top:.4rem;user-select:all}
.pager{display:flex;justify-content:space-between;gap:1rem;font-family:var(--sans);font-size:.85rem;margin-top:2rem;
border-top:1px solid var(--rule);padding-top:.8rem}
.search-box{display:flex;gap:.6rem;flex-wrap:wrap;margin:1rem 0}
.search-box input,.search-box select{font:inherit;font-family:var(--sans);font-size:.95rem;padding:.45rem .6rem;
border:1px solid var(--rule);border-radius:.3rem;background:#fff}
.search-box input[type=search]{flex:1;min-width:16rem}
.result{padding:.55rem 0;border-bottom:1px dotted var(--rule)}.result .small{display:block}
#search{--pagefind-ui-primary:var(--accent);--pagefind-ui-text:var(--ink);--pagefind-ui-background:#fff;
--pagefind-ui-border:var(--rule);--pagefind-ui-tag:var(--mark);--pagefind-ui-font:var(--sans);margin-top:1rem}
#search mark{background:var(--mark);color:inherit}
.warn{font-family:var(--sans);font-size:.82rem;background:var(--mark);padding:.5rem .8rem;border-radius:.3rem}
@media (max-width:900px){.reader{grid-template-columns:1fr}.reader .scan{position:relative;top:0;height:80vh}
.reader .text{justify-self:stretch;padding:1.2rem}}
'''

ARTICLE_JS = r'''
(function(){
  const scan=document.querySelector('.scan'); if(!scan) return;
  const img=scan.querySelector('img'), label=scan.querySelector('.label'), ext=scan.querySelector('a.ia');
  const ia=scan.dataset.ia, first=+scan.dataset.first, last=+scan.dataset.last, max=+scan.dataset.max;
  const printed=JSON.parse(scan.dataset.printed||'{}');
  let cur=first;
  function show(n){ if(n<0||n>max) return; cur=n;
    img.src='https://archive.org/download/'+ia+'/page/n'+n+'_w1200.jpg';
    img.alt='Scan page '+(n+1)+' of the issue';
    label.textContent='Scan '+(n+1)+(printed[n]?' · printed p. '+printed[n]:'')+(n<first||n>last?' (outside this article)':'');
    ext.href='https://archive.org/details/'+ia+'/page/n'+n+'/mode/1up';
    document.querySelectorAll('.pgmark').forEach(m=>m.classList.toggle('on',+m.dataset.page===n));
  }
  scan.querySelector('.prev').onclick=()=>show(cur-1);
  scan.querySelector('.next').onclick=()=>show(cur+1);
  scan.querySelector('.zoom').onclick=()=>scan.classList.toggle('zoom');
  document.querySelectorAll('[data-page]').forEach(m=>{ if(m.closest('.scan')) return;
    m.addEventListener('click',()=>show(+m.dataset.page)); });
  // the scan follows the text: when a page marker passes the top third of the screen, turn the page
  const marks=[...document.querySelectorAll('.pgmark')];
  if(marks.length && 'IntersectionObserver' in window){
    const io=new IntersectionObserver(es=>{ es.forEach(e=>{
      if(e.boundingClientRect.top<window.innerHeight*0.35){
        const n=+e.target.dataset.page; show(e.isIntersecting||e.boundingClientRect.top<0?n:Math.max(first,n-1)); }
    }); },{rootMargin:'0px 0px -65% 0px'});
    marks.forEach(m=>io.observe(m));
  }
  show(first);
})();
'''

SEARCH_JS = r'''
(function(){
  const el=document.getElementById('search'); if(!el || !window.PagefindUI) return;
  const b=JSON.parse(el.dataset.bundles);           // period sites with an index, latest first
  const ui=new PagefindUI({element:'#search', bundlePath:'/'+b[0]+'/pagefind/', baseUrl:'/'+b[0]+'/',
    mergeIndex:b.slice(1).map(s=>({bundlePath:'/'+s+'/pagefind/', baseUrl:'/'+s+'/'})),
    showImages:false, showSubResults:true, excerptLength:40, pageSize:10, resetStyles:false,
    translations:{placeholder:'Search the text of every article'}});
  const q=new URLSearchParams(location.search).get('q'); if(q) ui.triggerSearch(q);
})();
'''


def page(title, body, extra_head='', scripts=''):
    h = lambda path='': u(HUB, path)
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {esc(SITE_TITLE)}</title>
<link rel="stylesheet" href="{h('assets/site.css')}">{extra_head}
</head><body>
<header class="site"><a class="brand" href="{h()}">{esc(SITE_TITLE)}</a>
<nav><a href="{h()}">Issues</a><a href="{h('search.html')}">Search</a><a href="{h('commodities.html')}">Commodities</a>
<a href="{h('places.html')}">Places</a><a href="{h('about.html')}">About</a></nav></header>
{body}
{scripts}
</body></html>
'''


# --------------------------------------------------------------------------------------------- render

PAGE_TOKEN = re.compile(r'⟦p(\d+)⟧')

# Chandra writes fractions as LaTeX ($4\frac{3}{8}$) and dollar signs as \$. Show them as print does.
VULGAR = {'1/2': '½', '1/4': '¼', '3/4': '¾', '1/8': '⅛', '3/8': '⅜', '5/8': '⅝', '7/8': '⅞',
          '1/3': '⅓', '2/3': '⅔'}
SUP = str.maketrans('0123456789', '⁰¹²³⁴⁵⁶⁷⁸⁹')
SUB = str.maketrans('0123456789', '₀₁₂₃₄₅₆₇₈₉')
FRAC = re.compile(r'\\frac\s*\{\s*(\d{1,3})\s*\}\s*\{\s*(\d{1,3})\s*\}')
MATH = re.compile(r'\$([^$\n]{1,60}?)\$')


def _frac(m):
    a, b = m.group(1), m.group(2)
    return VULGAR.get(f'{a}/{b}') or f'{a.translate(SUP)}⁄{b.translate(SUB)}'


def tidy_math(s):
    if '$' not in s and '\\frac' not in s:
        return s
    s = s.replace('\\$', '\ue000')

    def span(m):
        if '\\' not in m.group(1) and '^' not in m.group(1):
            return m.group(0)          # plain dollar amounts: leave alone
        inner = FRAC.sub(_frac, m.group(1)).replace('\\,', '').replace('\\ ', ' ')
        inner = re.sub(r'\^\{?\\circ\}?', '°', inner)
        return m.group(0) if '\\' in inner or '{' in inner else inner.strip()

    s = MATH.sub(span, s)
    s = FRAC.sub(_frac, s)
    return s.replace('\ue000', '$')


# a produce paragraph opens with its lead in capitals: "LINSEED.—", "GLUCOSE quiet.", "**RAPESEED** firm"
LEAD_PARA = re.compile(r"^\**(?!TABLE )([A-Z][A-Z &'’-]{2,40}?)\**[.,]?\**\s*(?:[—–]|[a-z])")
sys.path.insert(0, HERE)
from parse_economist import LEADS_TSV, load_leads, match_lead  # noqa: E402
LEADS = load_leads(LEADS_TSV)


def produce_lead(x):
    m = LEAD_PARA.match(x)
    return bool(m) and match_lead(m.group(1), LEADS)[1] is not None


def squash(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def render_text(text, printed, ia):
    """Article text (paragraphs, § subheads, [table], ⟦pN⟧ page marks) to HTML."""
    out = []

    def marks(s):
        def rep(m):
            n = int(m.group(1))
            pp = printed.get(n, '')
            return (f'<span class="pgmark" data-page="{n}" data-pagefind-ignore title="Show this scan page">'
                    f'scan {n + 1}{" · p. " + esc(pp) if pp else ""}</span>')
        return PAGE_TOKEN.sub(rep, s)

    last_page = None
    for para in text.split('\n'):
        para = tidy_math(para.strip())
        if not para:
            continue
        m = PAGE_TOKEN.search(para)
        if m:
            last_page = int(PAGE_TOKEN.findall(para)[-1])
        if para.startswith('§ '):
            out.append(f'<h3>{marks(esc(title_case(para[2:])))}</h3>')
        elif para.endswith('[table]') and len(PAGE_TOKEN.sub('', para).strip()) == len('[table]'):
            pre = marks(esc(PAGE_TOKEN.sub(lambda m_: m_.group(0), para[:-7])))
            pg = f' data-page="{last_page}"' if last_page is not None else ''
            out.append(f'{pre}<div class="table-note" data-pagefind-ignore{pg}>Table: read it on the scan '
                       f'(the OCR\'s figures are not checked)</div>')
        else:
            s = esc(para)
            s = re.sub(r'(?<![\w*])\*([^*\n]{1,120}?)\*(?![\w*])', r'<em>\1</em>', s)
            s = s.replace('\\*', '*').replace('[table]', '<em>[table]</em>')
            out.append(f'<p>{marks(s)}</p>')
    return '\n'.join(out)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def calendar(dates):
    """Year / month grid of issue dates, each linking to its issue page in its period site."""
    years = collections.OrderedDict()
    for d in dates:
        years.setdefault(d[:4], collections.OrderedDict()).setdefault(int(d[5:7]), []).append(d)
    return '<div class="years">' + ''.join(
        f'<div class="year"><h3>{y}</h3>' + ''.join(
            f'<div class="mo"><span class="small">{MONTHS[mo - 1][:3]}</span>' + ''.join(
                f'<a href="{u(period_site(d[:4]), "issues/" + d + ".html")}">{int(d[8:])}</a>' for d in dd)
            + '</div>' for mo, dd in months.items()) + '</div>'
        for y, months in years.items()) + '</div>'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ocr-root', required=True)
    ap.add_argument('--build', default=os.path.join(REPO, 'build', 'economist'))
    ap.add_argument('--out', default=os.path.join(REPO, 'build', 'economist_sites'))
    ap.add_argument('--pagefind', action='store_true', help=f'index each period site with npx {PAGEFIND}')
    a = ap.parse_args()

    with open(os.path.join(a.ocr_root, 'manifest', 'volumes.tsv'), encoding='utf-8') as fh:
        manifest = {r['volume_id']: r for r in csv.DictReader(fh, delimiter='\t')}

    # issue -> scan page -> printed page, from the article rows and the produce paragraphs
    arts = list(read_tsv_gz(os.path.join(a.build, 'economist_articles.tsv.gz')))
    tags = collections.defaultdict(list)
    for t in read_tsv_gz(os.path.join(a.build, 'economist_article_tags.tsv.gz')):
        tags[(t['volume_id'], t['art_no'])].append(t)
    produce = collections.defaultdict(list)
    for p in read_tsv_gz(os.path.join(a.build, 'economist_produce_paragraphs.tsv.gz')):
        produce[p['volume_id']].append(p)

    printed = collections.defaultdict(dict)
    for r in arts:
        if r['printed_page']:
            printed[r['volume_id']].setdefault(int(r['scan_page']), r['printed_page'])
    for v, ps in produce.items():
        for p in ps:
            if p['printed_page']:
                printed[v].setdefault(int(p['scan_page']), p['printed_page'])
    # fill gaps by counting from a known page (printed pages run on through an issue)
    for v, m in printed.items():
        known = sorted((s, int(p)) for s, p in m.items() if p.isdigit())
        pages = int(manifest[v]['pages']) if v in manifest else 0
        for s in range(pages):
            if s in m or not known:
                continue
            ref = min(known, key=lambda k: abs(k[0] - s))
            m[s] = str(ref[1] + (s - ref[0])) if ref[1] + (s - ref[0]) > 0 else ''

    if os.path.exists(a.out):
        shutil.rmtree(a.out)
    hub = os.path.join(a.out, HUB)
    write(os.path.join(hub, 'assets', 'site.css'), CSS)
    write(os.path.join(hub, 'assets', 'article.js'), ARTICLE_JS)
    write(os.path.join(hub, 'assets', 'search.js'), SEARCH_JS)

    # ids
    by_issue = collections.defaultdict(list)
    used = set()
    for r in arts:
        v = r['volume_id']
        if v not in manifest or BOILERPLATE.match(r['title']):
            continue
        d = iso_date(v)
        t = title_case(r['title']) or 'Untitled'
        pp = r['printed_page'] or printed[v].get(int(r['scan_page']), '')
        slug = (f'p{pp}-' if pp else f's{int(r["scan_page"]) + 1}-') + slugify(t)
        base, k = f'{d}/{slug}', 2
        while f'{d}/{slug}' in used:
            slug = f'{base.split("/", 1)[1]}-{k}'
            k += 1
        used.add(f'{d}/{slug}')
        r['_id'], r['_title'], r['_page'], r['_date'] = f'{d}/{slug}', t, pp, d
        by_issue[v].append(r)

    commodity_idx = collections.defaultdict(list)
    place_idx = collections.defaultdict(list)
    labels = {}
    n_art = 0
    sites = collections.Counter()
    sec_order = {s: k for k, (s, _) in enumerate(SECTIONS)}

    issues = sorted(by_issue, key=iso_date)

    def issue_url(v):
        d = iso_date(v)
        return u(period_site(d[:4]), 'issues/' + d + '.html')
    for ii, v in enumerate(issues):
        m = manifest[v]
        ia = m['ia_identifier']
        d = iso_date(v)
        vol_iss = re.search(r'Vol (\d+) Iss (\d+)', m['title'])
        vol, iss = (vol_iss.group(1), vol_iss.group(2)) if vol_iss else (m['volume'], '')
        P = period_site(d[:4])
        sites[P] += 1
        rows = by_issue[v]
        for k, r in enumerate(rows):
            key = (v, r['art_no'])
            text = r['text']
            is_produce = bool(re.search(r'PRODUCE\s+MARKET', r['title'].upper())) and produce.get(v)
            if is_produce:
                paras, lastp = [], None
                for p in produce[v]:
                    sp = int(p['scan_page'])
                    mark = f'⟦p{sp}⟧' if sp != lastp and lastp is not None else ''
                    lastp = sp
                    if p['section'] == 'postscript' and (not paras or not paras[-1].startswith('§ Postscript')) \
                            and not any(x.startswith('§ Postscript') for x in paras):
                        paras.append('§ Postscript')
                    paras.append(f'{mark}**{p["lead"].title()}.**— {p["text"]}')
                # paragraphs of the report that the produce parser did not take (a lead it missed, a
                # paragraph printed beside the stock tables): keep them, before the Postscript
                covered = squash(' '.join(p['text'] for p in produce[v]))
                missed = [x for x in PAGE_TOKEN.sub('', text).split('\n')
                          if len(x) > 60 and produce_lead(x) and squash(x)[30:80] not in covered]
                if missed:
                    at = next((k for k, x in enumerate(paras) if x.startswith('§ Postscript')), len(paras))
                    paras[at:at] = missed
                text = '\n'.join(paras)
            first, last = int(r['scan_page']), int(r['last_scan_page'] or r['scan_page'])
            if is_produce:
                sps = [int(p['scan_page']) for p in produce[v]]
                first, last = min(sps), max(sps)
            body_html = render_text(text, printed[v], ia)
            if is_produce:
                body_html = re.sub(r'\*\*([^*]+?)\*\*', r'<span class="lead">\1</span>', body_html)
            tg = sorted(tags.get(key, []), key=lambda t: -int(t['n']))
            com = [t for t in tg if t['tag_type'] == 'commodity'][:20]
            plc = [t for t in tg if t['tag_type'] == 'place'][:20]
            for t in com:
                cid = t['tag_id']
                labels[('c', cid)] = t['label']
                commodity_idx[cid].append((d, r['_id'], r['_title'], r['section'], int(t['n'])))
            for t in plc:
                labels[('p', t['tag_id'])] = t['label']
                place_idx[t['tag_id']].append((d, r['_id'], r['_title'], r['section'], int(t['n'])))

            cite = (f'‘{r["_title"]}’, <i>The Economist</i>, vol. {esc(vol)}'
                    + (f', no. {esc(iss)}' if iss else '') + f' ({nice_date(d)})'
                    + (f', p. {esc(r["_page"])}' if r['_page'] else '') + '.')
            url = HOST + u(P, 'a/' + r['_id'] + '.html')
            sec_name = SECTION_NAME.get(r['section'], r['section'])
            prev_a = rows[k - 1] if k else None
            next_a = rows[k + 1] if k + 1 < len(rows) else None
            subs = r['subheads'].split(' | ') if r['subheads'] else []
            tag_html = ''
            if com:
                tag_html += '<dt>Commodities</dt><dd class="tags">' + ''.join(
                    f'<a href="{u(HUB, "commodity/" + t["tag_id"].replace(":", "-") + ".html")}">{esc(t["label"])} <span>{t["n"]}</span></a>'
                    for t in com) + '</dd>'
            if plc:
                tag_html += '<dt>Places</dt><dd class="tags">' + ''.join(
                    f'<a href="{u(HUB, "place/" + t["tag_id"] + ".html")}">{esc(t["label"])} <span>{t["n"]}</span></a>'
                    for t in plc) + '</dd>'
            pmap = {s: printed[v].get(s, '') for s in range(max(0, first - 2), min(int(m['pages']), last + 3))}
            body = f'''<div class="reader">
<span hidden data-pagefind-filter="section">{esc(sec_name)}</span><span hidden data-pagefind-filter="year">{d[:4]}</span>
<span hidden data-pagefind-meta="date">{nice_date(d)}{(' · p. ' + esc(r['_page'])) if r['_page'] else ''}</span>
<article class="text" data-pagefind-body data-pagefind-sort="date:{d}">
<p class="meta" data-pagefind-ignore><a href="{u(P, 'issues/' + d + '.html')}">{nice_date(d)}</a> · {esc(sec_name)}
{(' · p. ' + esc(r['_page'])) if r['_page'] else ''}</p>
<h1>{esc(r['_title'])}</h1>
{body_html}
<dl class="details" data-pagefind-ignore>
<dt>Issue</dt><dd><a href="{u(P, 'issues/' + d + '.html')}">{nice_date(d)}</a>, vol. {esc(vol)}{(', no. ' + esc(iss)) if iss else ''}</dd>
<dt>Section</dt><dd>{esc(sec_name)}</dd>
{('<dt>Contents title</dt><dd>' + esc(r['toc_title']) + (', p. ' + esc(r['toc_page']) if r['toc_page'] else '') + '</dd>') if r['toc_title'] else ''}
<dt>Pages</dt><dd>scan {first + 1}{('–' + str(last + 1)) if last != first else ''}{(' · printed p. ' + esc(r['_page'])) if r['_page'] else ''}</dd>
{('<dt>Subheads</dt><dd>' + esc('; '.join(title_case(x) for x in subs[:12])) + '</dd>') if subs else ''}
{tag_html}
<dt>Cite as</dt><dd><div class="cite">{cite} {esc(url)}</div></dd>
<dt>Source</dt><dd><a href="https://archive.org/details/{esc(ia)}">Internet Archive scan</a> ·
OCR: Chandra 2, <a href="https://github.com/jburnford/ocr_13">ocr_13</a> (CC0) · text not corrected by hand</dd>
</dl>
<div class="pager" data-pagefind-ignore><span>{('← <a href="' + prev_a['_id'].split('/', 1)[1] + '.html">' + esc(prev_a['_title']) + '</a>') if prev_a else ''}</span>
<span>{('<a href="' + next_a['_id'].split('/', 1)[1] + '.html">' + esc(next_a['_title']) + '</a> →') if next_a else ''}</span></div>
</article>
<aside class="scan" data-ia="{esc(ia)}" data-first="{first}" data-last="{last}" data-max="{int(m['pages']) - 1}"
 data-printed="{esc(json.dumps(pmap))}">
<div class="bar"><button class="prev" title="Previous page">◀</button><span class="label"></span>
<button class="next" title="Next page">▶</button><button class="zoom" title="Zoom">⤢</button>
<a class="ia" target="_blank" rel="noopener">Open at the Internet Archive ↗</a></div>
<div class="view"><img loading="eager" alt=""></div>
</aside>
</div>'''
            write(os.path.join(a.out, P, 'a', r['_id'] + '.html'),
                  page(r['_title'], body, scripts=f'<script src="{u(HUB, "assets/article.js")}"></script>'))
            n_art += 1

        # issue page
        secs = collections.OrderedDict()
        for r in sorted(rows, key=lambda r: (sec_order.get(r['section'], 99), int(r['art_no']))):
            secs.setdefault(r['section'], []).append(r)
        toc = ''.join(
            f'<h2 class="sec">{esc(SECTION_NAME.get(s, s))}</h2><ul class="plain toc">' + ''.join(
                f'<li><a href="{u(P, "a/" + r["_id"] + ".html")}">{esc(r["_title"])}</a><span class="pg">'
                f'{("p. " + esc(r["_page"])) if r["_page"] else ""}</span></li>' for r in rs) + '</ul>'
            for s, rs in secs.items())
        prev_i = issues[ii - 1] if ii else None
        next_i = issues[ii + 1] if ii + 1 < len(issues) else None
        body = f'''<main class="page"><p class="meta">Vol. {esc(vol)}{(', no. ' + esc(iss)) if iss else ''} ·
{esc(m['pages'])} scan pages · <a href="https://archive.org/details/{esc(ia)}">scan at the Internet Archive</a></p>
<h1>The Economist, {nice_date(d)}</h1>
<div class="toc">{toc}</div>
<div class="pager"><span>{('← <a href="' + issue_url(prev_i) + '">' + nice_date(iso_date(prev_i)) + '</a>') if prev_i else ''}</span>
<span>{('<a href="' + issue_url(next_i) + '">' + nice_date(iso_date(next_i)) + '</a> →') if next_i else ''}</span></div></main>'''
        write(os.path.join(a.out, P, 'issues', d + '.html'), page(f'The Economist, {nice_date(d)}', body))

    dates = [iso_date(v) for v in issues]
    years = sorted({d[:4] for d in dates})
    live = [f'{HUB}_{s}_{e}' for s, e in reversed(PERIODS) if f'{HUB}_{s}_{e}' in sites]
    span = ', '.join(f'{nice_date(min(ds))} – {nice_date(max(ds))}' if len(ds) > 1 else nice_date(ds[0])
                     for ds in ([d for d in dates if period_site(d[:4]) == P] for P in reversed(live)))

    # hub index
    body = f'''<main class="page"><h1>{esc(SITE_TITLE)}</h1>
<p class="lede">{esc(SITE_SUB)}. Now {len(issues):,} issues ({esc(span)}), {n_art:,} articles: leaders, notes on
business and finance, foreign and colonial correspondence, letters, reviews, company meetings and the commercial
reports. More years follow as their OCR is finished.</p>
<form class="search-box" action="{u(HUB, 'search.html')}"><input type="search" name="q" placeholder="Search the text of every article…">
<button>Search</button></form>
{calendar(dates)}
<p class="small" style="margin-top:2rem">An independent reading edition made from public-domain scans for the
Global Ghost Acres project. Not affiliated with The Economist Group. <a href="{u(HUB, 'about.html')}">About the text and its limits</a>.</p>
</main>'''
    write(os.path.join(hub, 'index.html'), page('Issues', body))

    # period indexes
    for s, e in PERIODS:
        P = f'{HUB}_{s}_{e}'
        if P not in sites:
            continue
        pd = [d for d in dates if period_site(d[:4]) == P]
        body = f'''<main class="page"><p class="meta"><a href="{u(HUB)}">{esc(SITE_TITLE)}</a></p>
<h1>The Economist, {s}–{e}</h1>
<p class="lede">{len(pd):,} issues read so far. <a href="{u(HUB, 'search.html')}">Search every period</a>.</p>
{calendar(pd)}</main>'''
        write(os.path.join(a.out, P, 'index.html'), page(f'{s}–{e}', body))
        write(os.path.join(a.out, P, '.nojekyll'), '')
        # an article address that a later parse no longer makes: send the reader to its issue's contents
        body = f'''<main class="page"><h1>Page not found</h1>
<p>This article may have been re-split since the address was made. Try the <a href="{u(P)}">issues of {s}–{e}</a>
or <a href="{u(HUB, 'search.html')}">search</a>.</p></main>
<script>(function(){{const m=location.pathname.match(/^\\/{P}\\/a\\/(\\d{{4}}-\\d{{2}}-\\d{{2}})\\//);
if(m) location.replace('/{P}/issues/'+m[1]+'.html');}})();</script>'''
        write(os.path.join(a.out, P, '404.html'), page('Page not found', body))

    # tag pages
    def tag_pages(idx, kind, folder, index_name, heading):
        items = sorted(idx.items(), key=lambda kv: -len(kv[1]))
        for tid, rows in items:
            lab = labels[(kind, tid)]
            rows = sorted(rows)
            by_year = collections.OrderedDict()
            for row in rows:
                by_year.setdefault(row[0][:4], []).append(row)
            lst = ''.join(f'<h2>{y}</h2><ul class="plain">' + ''.join(
                f'<li><a href="{u(period_site(dd[:4]), "a/" + uu + ".html")}">{esc(t)}</a> <span class="small">{nice_date(dd)} · '
                f'{esc(SECTION_NAME.get(s, s))} · {n} mention{"s" if n > 1 else ""}</span></li>'
                for dd, uu, t, s, n in yr) + '</ul>' for y, yr in by_year.items())
            ext = (f'<a href="https://www.wikidata.org/wiki/{tid}">Wikidata {tid}</a>' if kind == 'p'
                   else f'concept {esc(tid)} in the Global Ghost Acres vocabulary')
            body = f'''<main class="page"><p class="meta">{heading} · {ext}</p><h1>{esc(lab)}</h1>
<p class="small">{len(rows)} articles print a name for this {'commodity' if kind == 'c' else 'place'}. A name is a
finding aid, not a finding: read the article.</p>{lst}</main>'''
            write(os.path.join(hub, folder, tid.replace(':', '-') + '.html'), page(lab, body))
        lst = '<ul class="plain">' + ''.join(
            f'<li><a href="{u(HUB, folder + "/" + tid.replace(":", "-") + ".html")}">{esc(labels[(kind, tid)])}</a> '
            f'<span class="small">{len(rows)} articles</span></li>' for tid, rows in items) + '</ul>'
        write(os.path.join(hub, index_name), page(heading, f'<main class="page"><h1>{heading}</h1>{lst}</main>'))

    tag_pages(commodity_idx, 'c', 'commodity', 'commodities.html', 'Commodities')
    tag_pages(place_idx, 'p', 'place', 'places.html', 'Places')

    # search: every period's Pagefind index, merged in the browser
    pf = live[0] + '/pagefind/'
    body = f'''<main class="page"><h1>Search</h1>
<p class="small">Searches the full text of every article ({n_art:,}), with filters for section and year. Words are
matched as the OCR read them: try other spellings, and read the scan.</p>
<div id="search" data-bundles="{esc(json.dumps(live))}"></div>
<noscript><p class="warn">Search needs JavaScript.</p></noscript></main>'''
    write(os.path.join(hub, 'search.html'), page('Search', body,
          extra_head=f'\n<link rel="stylesheet" href="/{pf}pagefind-ui.css">',
          scripts=f'<script src="/{pf}pagefind-ui.js"></script><script src="{u(HUB, "assets/search.js")}"></script>'))

    # old single-site addresses (/the_economist/a/..., /issues/...) -> their period site
    periods_js = json.dumps([[s, e, f'{HUB}_{s}_{e}'] for s, e in PERIODS])
    body = f'''<main class="page"><h1>Page not found</h1>
<p>Try the <a href="{u(HUB)}">list of issues</a> or <a href="{u(HUB, 'search.html')}">search</a>.</p></main>
<script>(function(){{const m=location.pathname.match(/^\\/{HUB}\\/(a|issues)\\/(\\d{{4}})(.*)$/); if(!m) return;
for(const [s,e,p] of {periods_js}) if(+m[2]>=s&&+m[2]<=e){{location.replace('/'+p+'/'+m[1]+'/'+m[2]+m[3]); return;}}}})();</script>'''
    write(os.path.join(hub, '404.html'), page('Page not found', body))

    built = datetime.date.today().isoformat()
    sites_list = ''.join(f'<li><a href="{u(P)}">{P}</a>: {sites[P]:,} issues</li>' for P in reversed(live))
    body = f'''<main class="page"><h1>About this edition</h1>
<p>This site reads the issues of <i>The Economist</i> that are in the public domain and scanned at the
<a href="https://archive.org/">Internet Archive</a>: now {esc(span)}. More years will follow as their OCR is
finished. It is an independent reading edition, not affiliated with The Economist Group.</p>
<h2>How the text was made</h2>
<p>Each page was read by Chandra 2 OCR (the text is published as <a href="https://github.com/jburnford/ocr_13">ocr_13</a>,
CC0). The issue is split into articles at the headings its own table of contents lists; other headings are kept as
subheads. Running heads, advertisements before the contents and page furniture are removed, and paragraphs broken
by a page turn are joined. The text has not been corrected by hand. When in doubt, read the scan beside it, which
follows the text as you scroll.</p>
<h2>Figures</h2>
<p class="warn">The OCR's figures are not checked. Tables are not reproduced: each is marked in the text and read on
the scan. Prices and quantities quoted in the prose may carry OCR errors.</p>
<h2>Commodities and places</h2>
<p>Each article lists the commodities and places it names, matched against the Global Ghost Acres commodity
gazetteer and a curated table of growths, ports and markets linked to Wikidata as the places were at the time. A tag
says a name is printed in the article; it is a finding aid, not a finding.</p>
<h2>Search</h2>
<p>Search covers the full text of every article. Each period below is its own site with its own index
(<a href="https://pagefind.app/">Pagefind</a>); the search page asks all of them at once.</p>
<ul>{sites_list}</ul>
<h2>Citing</h2>
<p>Each article has a fixed address and a citation to the printed page. Cite the printed issue and page; the
address helps others find the text.</p>
<p class="small">Built {built} from ocr_13 by <code>scripts/build_economist_site.py</code> in the
<a href="https://github.com/jburnford/spark-drive-archive">Global Ghost Acres</a> repository.</p></main>'''
    write(os.path.join(hub, 'about.html'), page('About', body))
    write(os.path.join(hub, '.nojekyll'), '')

    if a.pagefind:
        for P in live:
            subprocess.run(['npx', '-y', PAGEFIND, '--site', os.path.join(a.out, P)], check=True)
    print(f'wrote {len(issues)} issues, {n_art} articles, {len(commodity_idx)} commodities, '
          f'{len(place_idx)} places; sites: {HUB}, ' + ', '.join(f'{P} ({sites[P]} issues)' for P in live)
          + f' in {a.out}')

if __name__ == '__main__':
    main()
