#!/usr/bin/env python3
"""Sitemaps for jimclifford.ca/the_economist, for Google Search Console (submit the_economist/sitemap.xml).

    python3 scripts/build_economist_sitemap.py SITES [OUT]

Reads the built sites under SITES (the hub and the period sites) and writes, into OUT (default SITES/the_economist), one sitemap index,
sitemap.xml, and the sitemaps it lists: the hub's own pages, commodities, places, firms, and each period's issues and articles, so that
Search Console reports on each kind of page by itself. Every address is a page that exists in SITES. Google allows 50,000 addresses and
50 MB a file. Files hold no dates: a rebuild touches every page, so a date would tell Google nothing true. The sitemaps sit in the hub, not in
the period sites, because Search Console accepts a sitemap for the whole of a verified site from any folder, and because a new file in a
period site would make the builder index that period again.
"""
import glob, os, sys
from urllib.parse import quote
from xml.sax.saxutils import escape

BASE, MAX = 'https://jimclifford.ca/', 45000
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
SKIP = {'404.html'}


def pages(site, sub):
    top = os.path.join(site, sub)
    if not sub:
        return sorted(os.path.join(site, f) for f in os.listdir(site) if f.endswith('.html') and f not in SKIP)
    return sorted(os.path.join(d, f) for d, _, fs in os.walk(top) for f in fs if f.endswith('.html'))


def main():
    sites = sys.argv[1]
    hub = os.path.join(sites, 'the_economist')
    out = sys.argv[2] if len(sys.argv) > 2 else hub
    groups = [('pages', pages(hub, '')), ('commodities', pages(hub, 'commodity')), ('places', pages(hub, 'place'))]
    periods = sorted(d for d in glob.glob(os.path.join(sites, 'the_economist_*')) if not d.endswith('_search'))
    for d in periods:
        p = os.path.basename(d)[len('the_economist_'):]
        groups += [(f'issues_{p}', pages(d, 'issues')), (f'articles_{p}', pages(d, 'a'))]
    groups.append(('firms', pages(hub, 'firm')))
    if len(periods) < 4 or any(not g for _, g in groups):
        sys.exit('STOP: a group of pages is empty or a period is missing: ' + ', '.join(f'{n} {len(g)}' for n, g in groups))
    for f in glob.glob(os.path.join(out, 'sitemap*.xml')):
        os.remove(f)
    names, total = [], 0
    for name, files in groups:
        for i in range(0, len(files), MAX):
            fn = f'sitemap_{name}{"" if len(files) <= MAX else "_" + str(i // MAX + 1)}.xml'
            urls = []
            for f in files[i:i + MAX]:
                u = os.path.relpath(f, sites)
                u = u[:-len('index.html')] if u.endswith('/index.html') else u
                urls.append(f'<url><loc>{escape(BASE + quote(u))}</loc></url>')
            with open(os.path.join(out, fn), 'w', encoding='utf-8') as h:
                h.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset {NS}>\n' + '\n'.join(urls) + '\n</urlset>\n')
            names.append(fn); total += len(urls)
            print(f'{fn}: {len(urls):,}')
    with open(os.path.join(out, 'sitemap.xml'), 'w', encoding='utf-8') as h:
        h.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex {NS}>\n'
                + '\n'.join(f'<sitemap><loc>{BASE}the_economist/{n}</loc></sitemap>' for n in names) + '\n</sitemapindex>\n')
    print(f'sitemap.xml: {len(names)} sitemaps, {total:,} pages')


if __name__ == '__main__':
    main()
