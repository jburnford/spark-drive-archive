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
Search site (the_economist_<start>_<end>_search/), with --pagefind:
  pagefind/                      the period's search index, kept out of the period site so that the pages and
                                 the index each stay under the 1 GB GitHub Pages limit; its results link back
                                 to the period site
  index.html                     a note pointing to the hub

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
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import economist_site_firms  # noqa: E402
import economist_site_concepts  # noqa: E402

csv.field_size_limit(sys.maxsize)
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)

SITE_TITLE = 'The Economist: a reading edition'
FONT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'economist_site_fonts')
FONT_FILES = ['AtkinsonHyperlegibleNext-Regular.woff', 'AtkinsonHyperlegibleNext-Bold.woff', 'OFL.txt']
SITE_SUB = 'The public-domain issues of The Economist, article by article, with each page’s scan beside its text'
HOST = 'https://jimclifford.ca'
HUB = 'the_economist'
SEARCH_SUFFIX = '_search'   # a period's index is published as its own site: <period site>_search
# Period sites. Every article address contains its period's site name: never move a boundary.
PERIODS = [(1843, 1869), (1870, 1889), (1890, 1907), (1908, 1925), (1926, 1931)]
PAGEFIND = 'pagefind@1.6.0'
PAGEFIND_MIRROR = '/mnt/data/jic823/economist_pagefind'   # --pagefind-host: period sites copied there to index;
# spark (aarch64, no Node) runs the release binary of the same version: bin/pagefind, from
# github.com/CloudCannon/pagefind/releases v1.6.0, pagefind-v1.6.0-aarch64-unknown-linux-musl.tar.gz (sha256 checked)
HAS_FIRMS = False   # set in main() when the firm tables are built
BIG_TAG_PAGE = 600
PLACES_TSV = os.path.join(REPO, 'layer2_llm', 'economist', 'curated_economist_places.tsv')
ADJECTIVE = re.compile(r'(?<!st)(an|ish|ese|ch|ic)$')     # American, British, Chinese, Dutch, Baltic; not Afghanistan      # a commodity or place page with more articles than this is split by year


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
# the names the paper printed after it was redesigned (first issue with the name, newest first); the search filter
# keeps the names above, so that one choice covers every year
LATER_NAMES = {
    'notes': [('1922-01-14', 'Notes of the Week'), ('1916-11-18', 'Business Notes')],
    'correspondence': [('1916-11-18', 'Overseas Correspondence')],
    'reviews': [('1916-11-18', 'Books and Publications')],
    'new_issues': [('1916-11-18', 'New Issues')],
    'commercial': [('1916-11-18', 'Commercial Reports')],
}


def section_name(section, date):
    """A section's name as printed on that date (ISO)."""
    for since, name in LATER_NAMES.get(section, ()):
        if date >= since:
            return name
    return SECTION_NAME.get(section, section)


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
@font-face{font-family:"Atkinson Next";src:url("fonts/AtkinsonHyperlegibleNext-Regular.woff") format("woff");font-weight:400;font-display:swap}
@font-face{font-family:"Atkinson Next";src:url("fonts/AtkinsonHyperlegibleNext-Bold.woff") format("woff");font-weight:700;font-display:swap}
/* the design language of jimclifford.ca: its palette, type, dark mode, and lines with stations */
:root{--paper:#FDFCF9;--raised:#F6F4EE;--title:#22272B;--ink:#404040;--muted:#5C6166;--rule:#D9D5CB;--accent:#1F5F96;
--line:#2F8F4A;--line-t:#22753A;--station:#FDFCF9;--ring:#22272B;--mark:#F3E7C4;--field:#FFFFFF;
--sans:"Atkinson Next","Atkinson Hyperlegible",Arial,sans-serif;--serif:var(--sans)}
html.dark{--paper:#1C1B19;--raised:#24231F;--title:#E8DFCB;--ink:#C4C3C0;--muted:#9A9790;--rule:#3A3935;--accent:#6699D3;
--line:#6DBF7B;--line-t:#6DBF7B;--station:#1C1B19;--ring:#E8DFCB;--mark:#4A4230;--field:#24231F}
*{box-sizing:border-box}html,body{margin:0;background:var(--paper);color:var(--ink)}
body{font:18px/1.55 var(--sans)}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline;text-underline-offset:3px}
b,strong{color:var(--title);font-weight:700}
header.site{padding:.8rem 1.6rem .7rem;display:flex;gap:.6rem 1.6rem;align-items:center;flex-wrap:wrap;font-size:.9rem;
background:var(--paper);position:sticky;top:0;z-index:5;border-bottom:5px solid var(--line)}
header.site .brand{display:flex;align-items:center;gap:.7rem;font-size:1.15rem;font-weight:700;color:var(--title);margin-right:auto}
header.site .brand:hover{text-decoration:none}
header.site .brand i{width:19px;height:19px;flex:none;border-radius:50%;background:var(--station);border:3px solid var(--ring)}
header.site .brand small{display:block;font-size:.72rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
header.site nav{display:flex;flex-wrap:wrap;gap:.2rem 1.2rem;align-items:center}
header.site nav a{color:var(--muted);font-weight:700}
header.site nav a:hover{color:var(--title);text-decoration:none}
.mode{font:700 .72rem var(--sans);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);background:none;
border:2px solid var(--rule);border-radius:20px;padding:.3rem .8rem;cursor:pointer}
.mode:hover{color:var(--title);border-color:var(--title)}
main.page{max-width:62rem;margin:0 auto;padding:2rem 1.6rem 5rem}
h1{font-size:2.4rem;line-height:1.12;margin:.3rem 0 .8rem;font-weight:700;color:var(--title);letter-spacing:-.01em}
h2{font-size:1.5rem;line-height:1.2;margin:2.4rem 0 .8rem;font-weight:700;color:var(--title)}
h3{font-size:1.05rem;margin:1.4rem 0 .4rem;font-weight:700;color:var(--title)}
.meta,.small{font-size:.85rem;color:var(--muted)}
.aka{font-size:.85rem;font-style:italic;color:var(--muted)}
.onto{margin:.2rem 0 .6rem}
.lede{font-size:1.15rem;color:var(--ink);margin-top:0;max-width:64ch}
ul.plain{list-style:none;padding:0;margin:0}ul.ranked .rank{display:inline-block;min-width:3.2em;color:var(--muted,#666);font-variant-numeric:tabular-nums}ul.plain li{padding:.3rem 0;border-bottom:1px solid var(--rule)}
/* calendar: each year a line, each issue a stop on it */
.years{display:grid;grid-template-columns:repeat(auto-fill,minmax(16rem,1fr));gap:1.6rem 2rem;align-items:start}
.year{position:relative;padding-left:1.9rem}
.year::before{content:"";position:absolute;left:7px;top:.7rem;bottom:.2rem;width:5px;border-radius:3px;background:var(--line)}
.year h3{margin:0 0 .3rem;font-size:1.3rem;position:relative}
.year h3::before{content:"";position:absolute;left:calc(-1.9rem);top:.2rem;width:19px;height:19px;border-radius:50%;
background:var(--station);border:3px solid var(--ring);box-sizing:border-box}
.year .mo{display:flex;flex-wrap:wrap;gap:0 .1rem;align-items:baseline}
.year .mo .small{width:2.6rem;font-weight:700;letter-spacing:.08em;text-transform:uppercase;font-size:.72rem}
.year a{display:inline-block;margin:0 .45rem .2rem 0;font-size:.88rem;font-weight:700}
.year .gap{display:inline-block;margin:0 .45rem .2rem 0;font-size:.88rem;color:var(--rule);font-weight:700}
.year p a{display:inline;margin:0}.year p{margin:.1rem 0 .5rem}
.year a.sup{font-size:.62rem;margin-left:-.35rem;vertical-align:super}
.toc .sec{margin-top:1.6rem}.toc li{display:flex;gap:.8rem}.toc li .pg{margin-left:auto;font-size:.8rem;color:var(--muted);white-space:nowrap}
.toc h2,.label{font-size:.85rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--muted)}
/* tags as chips */
.tags a{display:inline-block;font-size:.8rem;font-weight:700;color:var(--title);padding:.15rem .7rem;margin:0 .3rem .4rem 0;
border:2px solid var(--rule);border-radius:22px}
.tags a:hover{border-color:var(--title);text-decoration:none}
.tags a span{color:var(--muted);font-weight:400}
.tags details.more{display:inline}.tags details.more summary{display:inline-block;cursor:pointer;font-size:.8rem;font-weight:700;
color:var(--accent);padding:.15rem .5rem;margin:0 .3rem .4rem 0}
.tags details.more[open] summary{display:block}
/* article: text left, scan right */
.reader{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);min-height:calc(100vh - 3.4rem)}
.reader .text{padding:1.8rem 2.2rem 5rem;max-width:44rem;justify-self:end;width:100%}
.reader .text p{margin:0 0 1rem}
.reader .scan{position:sticky;top:3.4rem;height:calc(100vh - 3.4rem);background:#2a2824;display:flex;flex-direction:column}
.scan .bar{display:flex;gap:.5rem;align-items:center;padding:.45rem .7rem;font-size:.8rem;color:#e9e2d2;background:#1c1a17}
.scan .bar button{font:inherit;font-weight:700;color:inherit;background:#3a362f;border:0;border-radius:20px;padding:.25rem .8rem;cursor:pointer}
.scan .bar button:hover{background:#4c473e}.scan .bar button[aria-pressed=true]{background:#6b6253}
.scan .busy{visibility:hidden;color:#e9c46a}.scan.loading .busy{visibility:visible}.scan.loading img{opacity:.55}
.scan .bar a{color:#a9c8ea;margin-left:auto}
.scan .view{flex:1;overflow:auto;text-align:center}
.scan img{max-width:100%;height:auto;display:block;margin:0 auto;background:#ece6d8;min-height:40vh}
.scan.zoom img{max-width:none;width:180%}
.pgmark{display:inline-block;font-size:.7rem;font-weight:700;color:var(--muted);border:2px solid var(--rule);
border-radius:20px;padding:0 .45rem;margin:0 .2rem;cursor:pointer;vertical-align:.1em}
.pgmark.on{background:var(--ring);border-color:var(--ring);color:var(--paper)}
.table-note{font-size:.82rem;color:var(--muted);border-left:5px solid var(--rule);border-radius:3px;padding:.3rem .8rem;margin:0 0 1rem;cursor:pointer}
.table-note:hover{border-color:var(--accent)}
.lead{font-weight:700;color:var(--title)}
.details{margin:1.8rem 0;padding:1.1rem 1.3rem;background:var(--raised);border-radius:4px;font-size:.85rem;line-height:1.5}
.details dt{color:var(--muted);float:left;width:7.5rem;clear:left;font-weight:700;font-size:.72rem;letter-spacing:.1em;
text-transform:uppercase;padding-top:.15rem}.details dd{margin:0 0 .35rem 7.8rem}
.cite{font-size:.9rem;background:var(--paper);border:1px dashed var(--rule);padding:.5rem .7rem;margin-top:.4rem;user-select:all}
.pager{display:flex;justify-content:space-between;gap:1rem;font-size:.88rem;font-weight:700;margin-top:2.2rem;
border-top:1px solid var(--rule);padding-top:.9rem}
.search-box{display:flex;gap:.6rem;flex-wrap:wrap;margin:1.2rem 0}
.search-box input,.search-box select{font:inherit;font-size:1rem;padding:.5rem .9rem;border:2px solid var(--rule);
border-radius:22px;background:var(--field);color:var(--title)}
.search-box input:focus{outline:none;border-color:var(--accent)}
.search-box button{font:700 .85rem var(--sans);letter-spacing:.08em;text-transform:uppercase;color:var(--paper);
background:var(--accent);border:0;border-radius:22px;padding:.5rem 1.1rem;cursor:pointer}
.search-box input[type=search]{flex:1;min-width:16rem}
.result{padding:.55rem 0;border-bottom:1px solid var(--rule)}.result .small{display:block}
#search{--pagefind-ui-primary:var(--accent);--pagefind-ui-text:var(--ink);--pagefind-ui-background:var(--field);
--pagefind-ui-border:var(--rule);--pagefind-ui-tag:var(--raised);--pagefind-ui-font:var(--sans);--pagefind-ui-border-radius:22px;margin-top:1rem}
#search mark{background:var(--mark);color:inherit}
.warn{font-size:.85rem;background:var(--raised);border-left:5px solid #C99700;padding:.55rem .9rem;border-radius:3px}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important}}
@media (max-width:900px){.reader{grid-template-columns:1fr}.reader .scan{position:relative;top:0;height:80vh}
.reader .text{justify-self:stretch;padding:1.2rem}header.site{position:static}}
'''

ARTICLE_JS = r'''
(function(){
  const scan=document.querySelector('.scan'); if(!scan) return;
  const img=scan.querySelector('img'), label=scan.querySelector('.label'), ext=scan.querySelector('a.ia');
  const ia=scan.dataset.ia, first=+scan.dataset.first, last=+scan.dataset.last, max=+scan.dataset.max;
  const printed=JSON.parse(scan.dataset.printed||'{}');
  const zoomBtn=scan.querySelector('.zoom');
  let cur=first;
  const src=(n,w)=>'https://archive.org/download/'+ia+'/page/n'+n+'_w'+w+'.jpg';
  const width=()=>scan.classList.contains('zoom')?2400:1200;
  // the Internet Archive makes each page image on request, so the first load can take a few seconds:
  // say so, and fetch the next page while the reader reads this one
  img.addEventListener('load',()=>{ scan.classList.remove('loading');
    if(cur<max){ const pre=new Image(); pre.src=src(cur+1,1200); } });
  img.addEventListener('error',()=>scan.classList.remove('loading'));
  function show(n){ if(n<0||n>max) return;
    const s=src(n,width()); if(n===cur && img.getAttribute('src')===s) return; cur=n;
    scan.classList.add('loading'); img.src=s;
    img.alt='Scan page '+(n+1)+' of the issue';
    label.textContent='Scan '+(n+1)+(printed[n]?' · printed p. '+printed[n]:'')+(n<first||n>last?' (outside this article)':'');
    ext.href='https://archive.org/details/'+ia+'/page/n'+n+'/mode/1up';
    document.querySelectorAll('.pgmark').forEach(m=>m.classList.toggle('on',+m.dataset.page===n));
  }
  scan.querySelector('.prev').onclick=()=>show(cur-1);
  scan.querySelector('.next').onclick=()=>show(cur+1);
  zoomBtn.onclick=()=>{ const on=scan.classList.toggle('zoom'); zoomBtn.setAttribute('aria-pressed',on);
    img.src=src(cur,width()); if(on) scan.classList.add('loading'); };
  document.addEventListener('keydown',e=>{
    if(e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    if(e.key==='ArrowLeft'){ show(cur-1); e.preventDefault(); }
    else if(e.key==='ArrowRight'){ show(cur+1); e.preventDefault(); } });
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
  cur=-1; show(first);
})();
'''

SEARCH_JS = r'''
(function(){
  const el=document.getElementById('search'); if(!el || !window.PagefindUI) return;
  const b=JSON.parse(el.dataset.bundles);           // period sites with an index, latest first
  const ui=new PagefindUI({element:'#search', bundlePath:'/'+b[0]+'_search/pagefind/', baseUrl:'/'+b[0]+'/',
    mergeIndex:b.slice(1).map(s=>({bundlePath:'/'+s+'_search/pagefind/', baseUrl:'/'+s+'/'})),
    showImages:false, showSubResults:true, excerptLength:40, pageSize:10, resetStyles:false,
    translations:{placeholder:'Search the text of every article'}});
  const q=new URLSearchParams(location.search).get('q'); if(q) ui.triggerSearch(q);
})();
'''


FILTER_JS = r'''
(function(){
  const box=document.getElementById('filter'); if(!box) return;
  const items=[...document.querySelectorAll('ul.filtered li')];
  const fold=s=>s.normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase();
  const keys=items.map(li=>fold(li.querySelector('a').textContent+' '+(li.dataset.names||'')));
  box.addEventListener('input',()=>{ const q=fold(box.value.trim());
    items.forEach((li,k)=>{ li.hidden=q!=='' && !keys[k].includes(q); }); });
})();
'''


def page(title, body, extra_head='', scripts=''):
    h = lambda path='': u(HUB, path)
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)} · {esc(SITE_TITLE)}</title>
<link rel="preload" href="{h('assets/fonts/AtkinsonHyperlegibleNext-Regular.woff')}" as="font" type="font/woff" crossorigin>
<link rel="stylesheet" href="{h('assets/site.css')}">{extra_head}
<script>{MODE_HEAD_JS}</script>
</head><body>
<header class="site"><a class="brand" href="{h()}"><i aria-hidden="true"></i><span>{esc(SITE_TITLE)}
<small>Global Ghost Acres</small></span></a>
<nav aria-label="Site"><a href="{h()}">Issues</a><a href="{h('search.html')}">Search</a><a href="{h('commodities.html')}">Commodities</a>
<a href="{h('places.html')}">Places</a>{('<a href="' + h('firms.html') + '">Firms</a>') if HAS_FIRMS else ''}<a href="{h('about.html')}">About</a><a href="https://jimclifford.ca/">jimclifford.ca</a>
<button class="mode" id="mode" type="button" aria-pressed="false">Dark mode</button></nav></header>
{body}
<script src="{h('assets/mode.js')}"></script>
{scripts}
</body></html>
'''


# dark mode: the same stored choice (and "d" key) as jimclifford.ca, which is the same origin
MODE_HEAD_JS = ("(function(){var s=null;try{s=localStorage.getItem('tube-mode')}catch(e){}"
                "if(s==='dark'||(!s&&matchMedia('(prefers-color-scheme: dark)').matches))"
                "document.documentElement.classList.add('dark')})();")
MODE_JS = r'''
(function(){
  const root=document.documentElement, btn=document.getElementById('mode'); if(!btn) return;
  function sync(){const d=root.classList.contains('dark'); btn.textContent=d?'Light mode':'Dark mode'; btn.setAttribute('aria-pressed',d?'true':'false');}
  function set(d){root.classList.toggle('dark',d); try{localStorage.setItem('tube-mode',d?'dark':'light')}catch(e){} sync();}
  sync(); btn.onclick=()=>set(!root.classList.contains('dark'));
  addEventListener('keydown',e=>{if(e.key==='d'&&!e.metaKey&&!e.ctrlKey&&!e.altKey&&!/INPUT|TEXTAREA|SELECT/.test(e.target.tagName)) set(!root.classList.contains('dark'));});
})();

/* Visitor counter: GoatCounter, no cookies. */
(function(){if(document.querySelector('script[data-goatcounter]'))return;const s=document.createElement('script');s.async=true;s.dataset.goatcounter='https://jimclifford.goatcounter.com/count';s.src='https://gc.zgo.at/count.js';document.head.append(s);})();
'''


# --------------------------------------------------------------------------------------------- render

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


sys.path.insert(0, HERE)
from parse_economist import LEADS_TSV, PAGE_TOKEN, PRODUCE_TITLE, load_leads, produce_report_text  # noqa: E402
LEADS = load_leads(LEADS_TSV)


def render_text(text, printed, first):
    """Article text (paragraphs, § subheads, [table], ⟦pN⟧ page marks) to HTML."""
    out = []

    def marks(s):
        def rep(m):
            n = int(m.group(1))
            pp = printed.get(n, '')
            return (f'<span class="pgmark" data-page="{n}" data-pagefind-ignore title="Show this scan page">'
                    f'scan {n + 1}{" · p. " + esc(pp) if pp else ""}</span>')
        return PAGE_TOKEN.sub(rep, s)

    last_page = first          # a table before the first page turn is on the article's first page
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
            pg = f' data-page="{last_page}"'
            out.append(f'{pre}<div class="table-note" data-pagefind-ignore{pg}>Table: read it on the scan '
                       f'(the OCR\'s figures are not checked)</div>')
        else:
            s = esc(para)
            s = re.sub(r'(?<![\w*])\*([^*\n]{1,120}?)\*(?![\w*])', r'<em>\1</em>', s)
            s = s.replace('\\*', '*').replace('[table]', '<em>[table]</em>')
            out.append(f'<p>{marks(s)}</p>')
    return '\n'.join(out)


def tag_list(items, shown=20):
    """Tag links (href, label, mentions), most mentioned first; past `shown`, folded under "n more"."""
    a = [f'<a href="{h}">{esc(lab)} <span>{n}</span></a>' for h, lab, n in items]
    if len(a) <= shown:
        return ''.join(a)
    return ''.join(a[:shown]) + f'<details class="more"><summary>{len(a) - shown} more</summary>{"".join(a[shown:])}</details>'


ABBREV = re.compile(r'\b[A-Za-z]\.')
TITLE_STOP = {'A', 'I', 'O', 'V', 'X'}


def damaged_heading(title, toc_title):
    """The heading lost letters that its contents title prints ("French F Traders" / "French Free
    Traders"): every word only the heading has is one or two letters (not an initial or a numeral) and
    begins a longer word only the contents title has. Elsewhere the heading is kept: where the two
    differ, the contents title is as often the one misread."""
    words = lambda x: re.findall(r"[A-Z0-9']+", ABBREV.sub(' ', x.upper().replace('&', ' AND ')))
    b, t = words(title), words(toc_title)
    only_b = [w for w in b if w not in t]
    only_t = [w for w in t if w not in b]
    return bool(only_b) and all(
        len(w) <= 2 and w not in TITLE_STOP and not w.isdigit()
        and any(x.startswith(w) and len(x) > len(w) + 1 for x in only_t) for w in only_b)


def squash(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]', '', s.lower())


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def missing_weeks(dates):
    """Saturdays inside a run of weekly issues with no issue within three days: weeks not in ocr_13."""
    ds = sorted(datetime.date.fromisoformat(d) for d in dates)
    out = []
    for a, b in zip(ds, ds[1:]):
        if not 7 < (b - a).days <= 60:
            continue
        x = a + datetime.timedelta(days=(5 - a.weekday()) % 7 or 7)
        while x < b:
            if min(abs((x - y).days) for y in (a, b)) > 3:
                out.append(x.isoformat())
            x += datetime.timedelta(days=7)
    return out


def calendar(dates, extras=None):
    """Year / month grid of issue dates, each linking to its issue page in its period site. Weeks missing
    from a run are shown greyed; extras (supplements and half-year indexes in ocr_13 that this edition does
    not read yet) link to their scans."""
    extras = extras or {'supplement': {}, 'index': {}, 'other': {}}
    years = collections.OrderedDict()
    for d in sorted(set(dates) | set(missing_weeks(dates))):
        years.setdefault(d[:4], collections.OrderedDict()).setdefault(int(d[5:7]), []).append(d)
    have = set(dates)

    def day(d):
        if d not in have:
            return (f'<span class="gap" title="{nice_date(d)}: no issue for this week in ocr_13 yet">'
                    f'{int(d[8:])}</span>')
        sup = ''.join(f'<a class="sup" href="https://archive.org/details/{esc(ia)}" title="Supplement of '
                      f'{nice_date(d)}: scan at the Internet Archive (not read in this edition yet)">S</a>'
                      for ia in extras['supplement'].get(d, []))
        return f'<a href="{u(period_site(d[:4]), "issues/" + d + ".html")}">{int(d[8:])}</a>{sup}'

    def index_links(y):
        xs = extras['index'].get(y, [])
        out = ('<p class="small">Index: ' + ', '.join(
            f'<a href="https://archive.org/details/{esc(ia)}">{esc(lab)}</a>' for lab, ia in xs) + '</p>') if xs else ''
        return out + ''.join(f'<p class="small"><a href="https://archive.org/details/{esc(ia)}">{esc(lab)}</a> '
                             '(scan; not read in this edition yet)</p>' for lab, ia in extras['other'].get(y, []))
    return '<div class="years">' + ''.join(
        f'<div class="year"><h3>{y}</h3>{index_links(y)}' + ''.join(
            f'<div class="mo"><span class="small">{MONTHS[mo - 1][:3]}</span>' + ''.join(day(d) for d in dd)
            + '</div>' for mo, dd in months.items()) + '</div>'
        for y, months in years.items()) + '</div>'


DETAILS = re.compile(r'<dl class="details" data-pagefind-ignore>.*?</dl>', re.S)


def same_pages(new, old):
    """True when Pagefind would index two builds of a site alike: the same files, and the same bytes in each but for
    the details list (commodity and place tags, citation), which it ignores. .git and README belong to the clone."""
    def files(root):
        return {os.path.relpath(os.path.join(d, f), root) for d, dirs, fs in os.walk(root)
                if not (d == root and dirs.remove('.git') if '.git' in dirs else False) for f in fs} - {'README.md'}
    if not os.path.isdir(old) or files(new) != files(old):
        return False
    for f in files(new):
        with open(os.path.join(new, f), 'rb') as x, open(os.path.join(old, f), 'rb') as y:
            x, y = x.read(), y.read()
        if x != y and not (f.endswith('.html') and DETAILS.sub('', x.decode()) == DETAILS.sub('', y.decode())):
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--ocr-root', required=True)
    ap.add_argument('--build', default=os.path.join(REPO, 'build', 'economist'))
    ap.add_argument('--out', default=os.path.join(REPO, 'build', 'economist_sites'))
    ap.add_argument('--pagefind', action='store_true', help=f'index each period site with npx {PAGEFIND}')
    ap.add_argument('--pagefind-host', default='',
                    help='run Pagefind on this ssh host (spark) instead of here: the 1843-1869 index needs more '
                         'memory than WSL has (44,409 articles stalled it on 22 December 2026)')
    ap.add_argument('--published', default='',
                    help='folder of the published site clones: a period whose pages are all identical to its clone '
                         'keeps its published index (indexing 1843-1869 again needs 17 GB of memory)')
    a = ap.parse_args()

    with open(os.path.join(a.ocr_root, 'manifest', 'volumes.tsv'), encoding='utf-8') as fh:
        manifest = {r['volume_id']: r for r in csv.DictReader(fh, delimiter='\t')}

    # supplements and half-year indexes: in ocr_13, not read by this edition yet (their tables are for a
    # later pass); the calendar links them to their scans
    extras = {'supplement': collections.defaultdict(list), 'index': collections.defaultdict(list),
              'other': collections.defaultdict(list)}
    for v, mrow in manifest.items():
        if v.endswith('_preliminary-number'):
            extras['other'][mrow['year']].append((f"Preliminary number, {mrow['date']}", mrow['ia_identifier']))
        elif re.search(r'\bSupplement\b', mrow['title']):
            m_ = re.search(r'(\d{4}-\d{2}-\d{2})', v)
            if m_:
                extras['supplement'][m_.group(1)].append(mrow['ia_identifier'])
        elif re.search(r'\bIndex\b', mrow['title']):
            lab = f"vol. {mrow['volume']}" if mrow['volume'] else mrow['year']
            extras['index'][mrow['year']].append((lab, mrow['ia_identifier']))

    # issue -> scan page -> printed page, from the article rows and the produce paragraphs
    arts = list(read_tsv_gz(os.path.join(a.build, 'economist_articles.tsv.gz')))
    global HAS_FIRMS
    firm_data = economist_site_firms.load(REPO)
    HAS_FIRMS = bool(firm_data)
    firm_articles = collections.defaultdict(list)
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
    write(os.path.join(hub, 'assets', 'filter.js'), FILTER_JS)
    write(os.path.join(hub, 'assets', 'mode.js'), MODE_JS)
    os.makedirs(os.path.join(hub, 'assets', 'fonts'), exist_ok=True)
    for f in FONT_FILES:                      # Atkinson Hyperlegible Next (SIL OFL 1.1), as on jimclifford.ca
        shutil.copy(os.path.join(FONT_DIR, f), os.path.join(hub, 'assets', 'fonts', f))

    # ids
    by_issue = collections.defaultdict(list)
    used = set()
    for r in arts:
        v = r['volume_id']
        if v not in manifest or BOILERPLATE.match(r['title']):
            continue
        d = iso_date(v)
        t = title_case(r['title']) or 'Untitled'
        if r['toc_title'] and damaged_heading(r['title'], r['toc_title']):
            t = title_case(r['toc_title'])
        pp = r['printed_page'] or printed[v].get(int(r['scan_page']), '')
        slug = (f'p{pp}-' if pp else f's{int(r["scan_page"]) + 1}-') + slugify(t)
        base, k = f'{d}/{slug}', 2
        while f'{d}/{slug}' in used:
            slug = f'{base.split("/", 1)[1]}-{k}'
            k += 1
        used.add(f'{d}/{slug}')
        r['_id'], r['_title'], r['_page'], r['_date'] = f'{d}/{slug}', t, pp, d
        by_issue[v].append(r)

    # a place is shown by the name The Economist prints for it, with the item's label after it if that differs:
    # "Bombay (Mumbai)", "Holland (Netherlands)". Adjectives (American, Italian, Cuban) and trade grades
    # (Brown Cawnpore) are not names: where only they are printed, the label alone is shown.
    relation = {}
    with open(PLACES_TSV, encoding='utf-8') as fh:
        for r in csv.DictReader((l for l in fh if not l.startswith('#')), delimiter='\t'):
            relation[r['name_as_printed'].replace('St.', 'St')] = r['relation']
    printed_forms = collections.defaultdict(collections.Counter)
    for ts in tags.values():
        for t in ts:
            if t['tag_type'] == 'place' and t['forms']:
                for k, f in enumerate(t['forms'].split('; ')):
                    printed_forms[t['tag_id']][f] += int(t['n']) if k == 0 else 1

    def place_label(t):
        lab, forms = t['label'], printed_forms[t['tag_id']]
        if any(squash(f) == squash(lab) for f in forms):
            return lab
        names = [f for f, _ in forms.most_common()
                 if relation.get(f, 'exact') != 'named_for' and not ADJECTIVE.search(f)]
        return f'{names[0]} ({lab})' if names else lab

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
            is_produce = bool(PRODUCE_TITLE.search(r['title'])) and produce.get(v)
            subs = r['subheads'].split(' | ') if r['subheads'] else []
            if is_produce:
                # the report as the produce parser reads it: its paragraphs, without the advertisements
                # and notices printed among its pages (the tags are made from the same text)
                text, subs = produce_report_text(text, produce[v], LEADS)
            first, last = int(r['scan_page']), int(r['last_scan_page'] or r['scan_page'])
            if is_produce:
                sps = [int(p['scan_page']) for p in produce[v]]
                first, last = min(sps), max(sps)
            body_html = render_text(text, printed[v], first)
            if is_produce:
                body_html = re.sub(r'\*\*([^*]+?)\*\*', r'<span class="lead">\1</span>', body_html)
            tg = sorted(tags.get(key, []), key=lambda t: -int(t['n']))
            com = [t for t in tg if t['tag_type'] == 'commodity']
            plc = [t for t in tg if t['tag_type'] == 'place']
            for t in com:
                cid = t['tag_id']
                labels[('c', cid)] = t['label']
                commodity_idx[cid].append((d, r['_id'], r['_title'], r['section'], int(t['n'])))
            for t in plc:
                labels[('p', t['tag_id'])] = place_label(t)
                place_idx[t['tag_id']].append((d, r['_id'], r['_title'], r['section'], int(t['n'])))

            cite = (f'‘{r["_title"]}’, <i>The Economist</i>, vol. {esc(vol)}'
                    + (f', no. {esc(iss)}' if iss else '') + f' ({nice_date(d)})'
                    + (f', p. {esc(r["_page"])}' if r['_page'] else '') + '.')
            url = HOST + u(P, 'a/' + r['_id'] + '.html')
            sec_name = section_name(r['section'], d)
            prev_a = rows[k - 1] if k else None
            next_a = rows[k + 1] if k + 1 < len(rows) else None
            tag_html = ''
            if com:
                tag_html += '<dt>Commodities</dt><dd class="tags">' + tag_list(
                    [(u(HUB, "commodity/" + t["tag_id"].replace(":", "-") + ".html"), t["label"], t["n"]) for t in com]) + '</dd>'
            if plc:
                tag_html += '<dt>Places</dt><dd class="tags">' + tag_list(
                    [(u(HUB, "place/" + t["tag_id"] + ".html"), labels[('p', t['tag_id'])], t["n"]) for t in plc]) + '</dd>'
            fl = economist_site_firms.article_tags(firm_data, key)
            if fl:
                tag_html += '<dt>Firms</dt><dd class="tags">' + tag_list(
                    [(u(HUB, 'firm/' + f + '.html'), nm, n) for f, nm, n in fl]) + '</dd>'
                for f, nm, n in fl:
                    firm_articles[f].append((d, u(P, 'a/' + r['_id'] + '.html'), r['_title']))
            pmap = {s: printed[v].get(s, '') for s in range(max(0, first - 2), min(int(m['pages']), last + 3))}
            body = f'''<div class="reader">
<span hidden data-pagefind-filter="section">{esc(SECTION_NAME.get(r['section'], r['section']))}</span><span hidden data-pagefind-filter="year">{d[:4]}</span>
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
{(('<dt>Paragraphs</dt><dd>' + esc('; '.join(subs)) + '</dd>') if is_produce else ('<dt>Subheads</dt><dd>' + esc('; '.join(title_case(x) for x in subs[:12])) + '</dd>')) if subs else ''}
{tag_html}
<dt>Cite as</dt><dd><div class="cite">{cite} {esc(url)}</div></dd>
<dt>Source</dt><dd><a href="https://archive.org/details/{esc(ia)}">Internet Archive scan</a> ·
OCR: Chandra 2, <a href="https://github.com/jburnford/ocr_13">ocr_13</a> (CC0) · text not corrected by hand</dd>
</dl>
<div class="pager" data-pagefind-ignore><span>{('← <a href="' + prev_a['_id'].split('/', 1)[1] + '.html">' + esc(prev_a['_title']) + '</a>') if prev_a else ''}</span>
<span>{('<a href="' + next_a['_id'].split('/', 1)[1] + '.html">' + esc(next_a['_title']) + '</a> →') if next_a else ''}</span></div>
</article>
<aside class="scan" aria-label="Scan of the printed page" data-ia="{esc(ia)}" data-first="{first}" data-last="{last}" data-max="{int(m['pages']) - 1}"
 data-printed="{esc(json.dumps(pmap))}">
<div class="bar"><button class="prev" title="Previous page (←)" aria-label="Previous scan page">◀</button><span class="label" aria-live="polite"></span>
<button class="next" title="Next page (→)" aria-label="Next scan page">▶</button><button class="zoom" title="Zoom" aria-label="Zoom the scan" aria-pressed="false">⤢</button>
<span class="busy">loading…</span>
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
            f'<h2 class="sec">{esc(section_name(s, d))}</h2><ul class="plain toc">' + ''.join(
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
reports. More years follow as their OCR is finished. A grey date is a week not in the OCR yet; <i>S</i> links
the scan of that week's supplement, and the half-year indexes are linked under each year (neither is read here yet).</p>
<form class="search-box" action="{u(HUB, 'search.html')}"><input type="search" name="q" placeholder="Search the text of every article…">
<button>Search</button></form>
{calendar(dates, extras)}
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
{calendar(pd, extras)}</main>'''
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
    onto = economist_site_concepts.load()
    kind_of = collections.defaultdict(set)
    for cid in commodity_idx:
        for k in onto(cid)['kinds']:
            kind_of[k].add(cid)

    def com_link(c):
        return (f'<a href="{u(HUB, "commodity/" + c.replace(":", "-") + ".html")}">{esc(labels[("c", c)])}</a>'
                if c in commodity_idx else '')

    def concept_html(cid):
        """The ontology's other names for a heading, the plants that yield it, and its other headings."""
        o, parts = onto(cid), []
        if o['aka']:
            parts.append('Also called ' + ', '.join(esc(n) for n in o['aka']) + '.')
        if o['taxa']:
            parts.append('From ' + ', '.join(
                (f'<a href="https://www.wikidata.org/wiki/{q}"><i>{esc(n)}</i></a>' if q else f'<i>{esc(n)}</i>')
                for n, q in o['taxa']) + '.')
        if o['qid']:
            parts.append(f'Wikidata: <a href="https://www.wikidata.org/wiki/{o["qid"]}">{esc(o["wd_label"] or o["qid"])}</a>.')
        for title, cs in (('The same goods under another heading', o['same']), ('Narrower kinds', o['kinds']),
                          ('A kind of', kind_of.get(cid, ()))):
            links = [com_link(c) for c in sorted(cs, key=lambda c: -len(commodity_idx.get(c, ())))]
            links = [x for x in links if x]
            if links:
                parts.append(f'{title}: ' + ', '.join(links) + '.')
        return f'<p class="onto">{" ".join(parts)}</p>\n' if parts else ''

    def list_names(kind, tid):
        if kind != 'c':
            return ''
        o = onto(tid)
        names = o['aka'] + [n for n, _ in o['taxa']]
        return f' data-names="{esc(" ".join(names))}"' if names else ''

    def tag_pages(idx, kind, folder, index_name, heading):
        items = sorted(idx.items(), key=lambda kv: -len(kv[1]))
        noun = 'commodity' if kind == 'c' else 'place'
        for tid, rows in items:
            lab = labels[(kind, tid)]
            rows = sorted(rows)
            by_year = collections.OrderedDict()
            for row in rows:
                by_year.setdefault(row[0][:4], []).append(row)
            name = tid.replace(':', '-')
            ext = (f'<a href="https://www.wikidata.org/wiki/{tid}">Wikidata {tid}</a>' if kind == 'p'
                   else f'concept {esc(tid)} in the Global Ghost Acres vocabulary')
            head = f'''<p class="meta"><a href="{u(HUB, index_name)}">{heading}</a> · {ext}</p><h1>{esc(lab)}</h1>
{concept_html(tid) if kind == 'c' else ''}<p class="small">{len(rows)} articles print a name for this {noun}. A name is a finding aid, not a finding: read
the article.</p>'''

            def year_list(yr):
                return '<ul class="plain">' + ''.join(
                    f'<li><a href="{u(period_site(dd[:4]), "a/" + uu + ".html")}">{esc(t)}</a> <span class="small">{nice_date(dd)} · '
                    f'{esc(section_name(s, dd))} · {n} mention{"s" if n > 1 else ""}</span></li>'
                    for dd, uu, t, s, n in yr) + '</ul>'
            if len(rows) > BIG_TAG_PAGE:
                # a name printed in thousands of articles (London): one page per year, so each loads quickly
                lst = '<ul class="plain">' + ''.join(
                    f'<li><a href="{u(HUB, folder + "/" + name + "/" + y + ".html")}">{y}</a> '
                    f'<span class="small">{len(yr)} articles</span></li>' for y, yr in by_year.items()) + '</ul>'
                for y, yr in by_year.items():
                    body = f'''<main class="page"><p class="meta"><a href="{u(HUB, folder + "/" + name + ".html")}">{esc(lab)}</a>, all years · {ext}</p>
<h1>{esc(lab)}, {y}</h1><p class="small">{len(yr)} articles of {y} print a name for this {noun}.</p>{year_list(yr)}</main>'''
                    write(os.path.join(hub, folder, name, y + '.html'), page(f'{lab}, {y}', body))
            else:
                lst = ''.join(f'<h2>{y}</h2>' + year_list(yr) for y, yr in by_year.items())
            write(os.path.join(hub, folder, name + '.html'), page(lab, f'<main class="page">{head}{lst}</main>'))
        lst = '<ul class="plain filtered">' + ''.join(
            f'<li{list_names(kind, tid)}><a href="{u(HUB, folder + "/" + tid.replace(":", "-") + ".html")}">{esc(labels[(kind, tid)])}</a> '
            + (f'<span class="aka">{esc(", ".join(onto(tid)["aka"][:3]))}</span> ' if kind == 'c' and onto(tid)['aka'] else '')
            + f'<span class="small">{len(rows)} articles</span></li>' for tid, rows in items) + '</ul>'
        body = f'''<main class="page"><h1>{heading}</h1>
<p class="small">{len(items):,} {heading.lower()} named in the articles, most often named first.{" Headings are named as the sources printed them (often the customs ledgers); the filter also matches the other names the ontology gives, such as rubber for Caoutchouc or cinchona for Bark Peruvian." if kind == "c" else ""}</p>
<div class="search-box"><input type="search" id="filter" placeholder="Filter {heading.lower()}…" aria-label="Filter {heading.lower()}"></div>
{lst}</main>'''
        write(os.path.join(hub, index_name), page(heading, body, scripts=f'<script src="{u(HUB, "assets/filter.js")}"></script>'))

    tag_pages(commodity_idx, 'c', 'commodity', 'commodities.html', 'Commodities')
    tag_pages(place_idx, 'p', 'place', 'places.html', 'Places')
    economist_site_firms.write_pages(firm_data, hub, firm_articles, {
        'write': write, 'page': page, 'esc': esc, 'u': u, 'nice_date': nice_date, 'HUB': HUB,
        'commodity_pages': {c.replace(':', '-') for c in commodity_idx}})

    # search: every period's Pagefind index (in its own search site), merged in the browser
    pf = live[0] + SEARCH_SUFFIX + '/pagefind/'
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
gazetteer and a curated table of growths, ports and markets linked to Wikidata as the places were at the time. A place
is shown by the name The Economist prints, with the Wikidata label after it where that differs: "Calcutta (Kolkata)",
"India (British Raj)". A tag says a name is printed in the article; it is a finding aid, not a finding. The produce
report is tagged from its paragraphs only, not from the advertisements printed among its pages.</p>
<h2>Firms</h2>
<p>The <a href="{u(HUB, 'firms.html')}">firm pages</a> come from the <i>London Gazette</i>'s notices of partnerships
dissolved, 1789–1914, read by rule: partners, firm name, trade and address from each notice, and notices of one firm
linked by name, partner, street and trade. There is a page for every London firm with two or more notices, and for
every firm named in The Economist's weekly Gazette lists, where each entry is matched to its Gazette notice. When
checked, about nine links in ten were right. Each page quotes its notices and links to the Gazette issue.</p>
<h2>Search</h2>
<p>Search covers the full text of every article. Each period below is its own site, with its index
(<a href="https://pagefind.app/">Pagefind</a>) published beside it as a site of its own; the search page asks all of
them at once.</p>
<ul>{sites_list}</ul>
<h2>Citing</h2>
<p>Each article has a fixed address and a citation to the printed page. Cite the printed issue and page; the
address helps others find the text.</p>
<p class="small">Built {built} from ocr_13 by <code>scripts/build_economist_site.py</code> in the
<a href="https://github.com/jburnford/spark-drive-archive">Global Ghost Acres</a> repository. Design after
<a href="https://jimclifford.ca/">jimclifford.ca</a>; set in Atkinson Hyperlegible Next (Braille Institute,
<a href="{u(HUB, 'assets/fonts/OFL.txt')}">SIL Open Font License</a>). Press <b>d</b> for dark mode.</p></main>'''
    write(os.path.join(hub, 'about.html'), page('About', body))
    write(os.path.join(hub, '.nojekyll'), '')

    if a.pagefind:
        for P in live:
            S = P + SEARCH_SUFFIX
            write(os.path.join(a.out, S, 'index.html'), page(f'Search index, {P}', f'''<main class="page">
<h1>Search index</h1><p>This site holds the search index for <a href="{u(P)}">{P}</a>. Search it from the
<a href="{u(HUB, 'search.html')}">search page</a>.</p></main>'''))
            write(os.path.join(a.out, S, '.nojekyll'), '')
            out_pf = os.path.abspath(os.path.join(a.out, S, 'pagefind'))
            if a.published and same_pages(os.path.join(a.out, P), os.path.join(a.published, P)) \
                    and os.path.exists(os.path.join(a.published, S, 'pagefind', 'pagefind.js')):
                shutil.copytree(os.path.join(a.published, S, 'pagefind'), out_pf)
                print(f'{S}: indexed text unchanged, published index reused', flush=True)
                continue
            if not a.pagefind_host:
                # PAGEFIND_BIN: a downloaded release binary, for a machine without Node (spark)
                binary = os.environ.get('PAGEFIND_BIN')
                subprocess.run([*([binary] if binary else ['npx', '-y', PAGEFIND]), '--site', os.path.join(a.out, P),
                                '--output-path', out_pf], check=True)
                continue
            # a mirror of the period site on the host, kept only for indexing: the sync makes it match this build
            # (and drops the last run's pagefind/, which this build never has), Pagefind writes <site>/pagefind
            # there, and the index comes back here
            remote = f'{PAGEFIND_MIRROR}/{P}'
            subprocess.run(['ssh', a.pagefind_host, f'mkdir -p {remote}'], check=True)
            subprocess.run(['rsync', '-a', '--delete', os.path.join(a.out, P) + '/',
                            f'{a.pagefind_host}:{remote}/'], check=True)
            subprocess.run(['ssh', a.pagefind_host, f'cd {remote} && {PAGEFIND_MIRROR}/bin/pagefind --site .'], check=True)
            os.makedirs(out_pf, exist_ok=True)
            subprocess.run(['rsync', '-a', f'{a.pagefind_host}:{remote}/pagefind/', out_pf + '/'], check=True)
    print(f'wrote {len(issues)} issues, {n_art} articles, {len(commodity_idx)} commodities, '
          f'{len(place_idx)} places; sites: {HUB}, ' + ', '.join(f'{P} ({sites[P]} issues)' for P in live)
          + f' in {a.out}')

if __name__ == '__main__':
    main()
