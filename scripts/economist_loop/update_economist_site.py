#!/usr/bin/env python3
"""One update of jimclifford.ca/the_economist from ocr_13 + the growing Colab run.

1. colab_to_ocr_root.py: fetch new Colab items from spark, rebuild the combined OCR root.
2. If no item was added since the last publish (stamp file), stop.
3. Run the parse pipeline and the site build with Pagefind.
4. Checks: build exit 0; no site over 950 MB; no period's article count shrinks by more than 2%.
5. Publish each site to its repository (creating it, with Pages on main, if new):
   search sites first, then period sites, then the hub.

  python3 update_economist_site.py [--force] [--dry-run] [--build-only | --publish-built]
  --build-only     steps 1-4, then stop, to look at the pages (python3 -m http.server -d build/economist_sites)
  --publish-built  steps 4-5 with the pages the last build made; reads no new OCR
"""
import json, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
WT = '/mnt/data/jic823/ghost_acres/worktrees/economist-parse'
SITES = os.path.join(WT, 'build', 'economist_sites')
CLONES = '/mnt/data/jic823/ghost_acres/sites'
STAMP = os.path.join(HERE, 'last_publish.json')
OWNER = 'jburnford'
DRY = '--dry-run' in sys.argv
BUILD_ONLY, BUILT = '--build-only' in sys.argv, '--publish-built' in sys.argv

def sh(cmd, **kw):
    print('+', cmd if isinstance(cmd, str) else ' '.join(cmd), flush=True)
    return subprocess.run(cmd, shell=isinstance(cmd, str), check=True, text=True, **kw)

def out(cmd, cwd=None):
    return subprocess.run(cmd, shell=True, check=True, text=True, capture_output=True, cwd=cwd).stdout.strip()

def site_bytes(d):
    return int(out(f"du -sb --apparent-size {d}").split()[0])

def article_counts():
    c = {}
    for s in os.listdir(SITES):
        a = os.path.join(SITES, s, 'a')
        if os.path.isdir(a):
            c[s] = int(out(f"find {a} -name '*.html' | wc -l"))
    return c

def readme(name):
    hub = 'https://jimclifford.ca/the_economist/'
    tail = ('This repository holds only built pages. The code and data that make them are part of\n'
            '[Global Ghost Acres](https://github.com/jburnford/spark-drive-archive) (`scripts/build_economist_site.py`).\n'
            'The text is machine OCR (Chandra 2), not corrected by hand; figures in tables are not reproduced. The OCR\n'
            'text is dedicated to the public domain under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/).\n'
            'Not affiliated with or endorsed by The Economist Group.\n')
    if name.endswith('_search'):
        P = name[len('the_economist_'):-len('_search')]
        y = P.replace('_', '–')
        return (f'# The Economist, {y}: search index\n\nPart of the reading edition at **{hub}**: the full-text search\n'
                f'index ([Pagefind](https://pagefind.app/)) for the issues printed in {y}, whose pages are in\n'
                f'[jburnford/the_economist_{P}](https://github.com/jburnford/the_economist_{P}). It is kept in its own\n'
                'repository so that pages and index each stay under the 1 GB GitHub Pages limit.\n\n' + tail)
    P = name[len('the_economist_'):]
    y = P.replace('_', '–')
    return (f'# The Economist, {y}: a reading edition\n\nPart of the reading edition at **{hub}**: this repository holds\n'
            f'the issues of *The Economist* printed in {y}, each article\'s text beside the Internet Archive scan of its\n'
            f'page. The period\'s search index is in [jburnford/{name}_search](https://github.com/jburnford/{name}_search).\n'
            'Search, the issue calendar, and the commodity and place pages are on the hub site\n'
            '([jburnford/the_economist](https://github.com/jburnford/the_economist)).\n\n' + tail)

def push(clone, force=False):
    """Push main; spark loses its connection now and then, so try for about 20 minutes before giving up."""
    cmd = 'timeout 900 git push -q ' + ('-f ' if force else '') + '-u origin main'
    for wait in (30, 120, 300, 600, None):
        r = subprocess.run(cmd, shell=True, cwd=clone)
        if r.returncode == 0:
            return
        if wait is None:
            raise SystemExit(f'STOP: could not push {os.path.basename(clone)}; the next run tries again')
        print(f'{os.path.basename(clone)}: push failed (exit {r.returncode}), trying again in {wait} s', flush=True)
        time.sleep(wait)

def catch_up(clone):
    """Take in commits made on GitHub by someone else (the visitor counter, 31 December 2026), under ours: a push is
    refused while GitHub has commits this clone lacks. Every build replaces all the pages, so where both changed a
    page ours is kept; a change made on GitHub to a built page lasts only if the builder makes it too."""
    subprocess.run('timeout 300 git fetch -q origin main', shell=True, cwd=clone)
    n = out('git rev-list --count main..origin/main 2>/dev/null || echo 0', cwd=clone)
    if n not in ('', '0'):
        print(f'{os.path.basename(clone)}: {n} commit(s) on GitHub that this clone lacked:')
        print(out('git log --format="  %h %an %s" main..origin/main && git diff --stat main...origin/main | tail -5', cwd=clone), flush=True)
        sh(['git', 'merge', '-q', '-X', 'ours', '-m', 'Merge changes made on GitHub', 'origin/main'], cwd=clone)

def unpushed(clone):
    """True when an earlier run committed main but its push failed."""
    return not DRY and out('git rev-parse main', cwd=clone) != out('git rev-parse -q --verify origin/main || true', cwd=clone)

def publish(name, msg):
    clone = os.path.join(CLONES, name)
    new = not os.path.isdir(clone)
    if new:
        kind = 'Search index for' if name.endswith('_search') else 'The Economist,'
        if not DRY:
            sh(['gh', 'repo', 'create', f'{OWNER}/{name}', '--public', '--description',
                f'{kind} {name[14:].replace("_search", "")} (years), a reading edition: part of jimclifford.ca/the_economist'])
        os.makedirs(clone)
        sh(f'git init -q -b main && git remote add origin git@github.com:{OWNER}/{name}.git', cwd=clone)
        open(os.path.join(clone, 'README.md'), 'w').write(readme(name))
    elif name.endswith('_search'):
        # a search repo holds only a generated index, whose files Pagefind renames on every build: publish it as
        # one commit with no parent, force-pushed, so the repository never accumulates old indexes (the
        # 1843-1869 index reached 1.09 GB of history in 18 commits; user agreed 23 December 2026)
        old_tree = out('git rev-parse -q --verify main^{tree} || true', cwd=clone)
        sh('(git update-ref -d refs/heads/fresh || true) && git symbolic-ref HEAD refs/heads/fresh'
           ' && git rm -rq --cached --ignore-unmatch .', cwd=clone)
        sh(['rsync', '-a', '--delete', '--exclude', '.git', '--exclude', 'README.md',
            os.path.join(SITES, name) + '/', clone + '/'])
        sh('git add -A', cwd=clone)
        if out('git write-tree', cwd=clone) == old_tree:
            sh('git symbolic-ref HEAD refs/heads/main && git reset -q', cwd=clone)
            if unpushed(clone):
                print(f'{name}: pushing the commit an earlier run could not'); push(clone, force=True); return
            print(f'{name}: unchanged'); return
        sh(['git', 'commit', '-q', '-m', msg], cwd=clone)
        sh('git branch -M fresh main', cwd=clone)
        if DRY:
            print(f'{name}: committed, not pushed (dry run)'); return
        push(clone, force=True)
        sh('git reflog expire --expire=now --all && git gc -q --prune=now', cwd=clone)
        return
    else:
        if not DRY:
            catch_up(clone)
        sh("git ls-files -z | grep -zv '^README.md$' | xargs -0 -r git rm -q --", cwd=clone)
    sh(['rsync', '-a', os.path.join(SITES, name) + '/', clone + '/'])
    sh('git add -A', cwd=clone)
    if not out('git status --porcelain', cwd=clone):
        if unpushed(clone):
            print(f'{name}: pushing the commit an earlier run could not'); push(clone); return
        print(f'{name}: unchanged'); return
    sh(['git', 'commit', '-q', '-m', msg], cwd=clone)
    if DRY:
        print(f'{name}: committed, not pushed (dry run)'); return
    push(clone)
    if new:
        sh(['gh', 'api', '-X', 'POST', f'repos/{OWNER}/{name}/pages', '-f', 'source[branch]=main', '-f', 'source[path]=/'])

def main():
    import fcntl
    global _lock
    _lock = open(os.path.join(HERE, 'update.lock'), 'w')
    try:
        fcntl.flock(_lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print('ALREADY RUNNING: another update holds the lock; nothing done'); return
    before = article_counts()
    # the hourly Colab sync (cron) takes this lock without waiting: wait for one in progress, and keep the next one
    # out, until both steps that read its folder are done (an issue's text lands before its metadata)
    sync = open('/mnt/data/jic823/tropical_cited/_work/colab/.sync.lock', 'a')
    fcntl.flock(sync, fcntl.LOCK_EX)
    if not DRY and not BUILT and '--skip-ocr13' not in sys.argv:   # ocr_13 on GitHub: new items on main, no release (Zenodo waits for the run to end)
        r = subprocess.run(f'timeout 1800 python3 {os.path.join(HERE, "spark_ocr13_update.py")}',
                           shell=True, text=True, capture_output=True)
        print(r.stdout.strip(), r.stderr.strip()[-500:], sep='\n')
        if r.returncode:
            sys.exit('STOP: ocr_13 step failed (see above); site not rebuilt')
    if not BUILT:
        print(out(f'python3 {os.path.join(HERE, "colab_to_ocr_root.py")}'))
    sync.close()
    vols = out(f"cut -f1 {os.path.join(HERE, 'ocr_plus', 'manifest', 'volumes.tsv')} | tail -n +2").split('\n')
    last = json.load(open(STAMP)) if os.path.exists(STAMP) else {'volumes': []}
    added = sorted(set(vols) - set(last['volumes']))
    if not added and '--force' not in sys.argv:
        print('no new volumes since the last publish'); return
    if not BUILT:
        sh(f'PAGEFIND="--pagefind --published /mnt/data/jic823/ghost_acres/sites" PAGEFIND_BIN=/mnt/data/jic823/economist_pagefind/bin/pagefind OE_SOURCES=/mnt/data/jic823/ghost_acres/oe_sources bash {os.path.join(HERE, "run_pipeline.sh")}')
    after = article_counts()
    for s, n in before.items():
        if s in after and after[s] < 0.98 * n:
            sys.exit(f'STOP: {s} articles fell from {n} to {after[s]}')
    for s in os.listdir(SITES):
        b = site_bytes(os.path.join(SITES, s))
        print(f'{s}: {b / 1e6:.0f} MB, {after.get(s, "-")} articles')
        if b > 950e6:
            sys.exit(f'STOP: {s} is {b / 1e6:.0f} MB, near the 1 GB Pages limit')
    # weekly issues that split into few articles (a contents table the parser could not read): report, not stop
    thin = out(f"awk -F'\\t' 'NR>1 && $7<8 {{print $1, $7}}' {os.path.join(WT, 'build', 'economist', 'economist_article_issues.tsv')}")
    print('issues with fewer than 8 articles:\n' + (thin or '(none)'))
    if BUILD_ONLY:
        print(f'built, not published: {len(added)} new items'); return
    head = out('git rev-parse --short HEAD', cwd=WT)
    years = sorted({v[:4] for v in added})
    msg = (f'Update from ocr_13 + Colab OCR ({len(added)} new items, {years[0]}–{years[-1]}); '
           f'built by feat/economist-parse {head}') if added else f'Rebuild from feat/economist-parse {head}'
    names = sorted(os.listdir(SITES))
    order = [n for n in names if n.endswith('_search')] + \
            [n for n in names if n != 'the_economist' and not n.endswith('_search')] + ['the_economist']
    for n in order:
        publish(n, msg)
    if not DRY:
        json.dump({'volumes': vols}, open(STAMP, 'w'))
    print(f'published: {len(added)} new items')

main()
