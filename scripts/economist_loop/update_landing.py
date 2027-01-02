#!/usr/bin/env python3
"""Rebuild the OCR landing page, jimclifford.ca/ocr, and publish it if anything changed.

Run by run_scheduled.sh after each update. The page (repository jburnford/ocr) is made from the manifests on GitHub
of every ocr_N repository; its text is in that repository's collections.tsv. Prints one line; exits 1 if it failed,
leaving the clone clean for the next run. Release numbers and DOIs are still entered by hand in collections.tsv.

  python3 update_landing.py [--dry-run]
"""
import os, re, subprocess, sys, time

CLONE = '/mnt/data/jic823/ocr_releases/ocr'
DOCS = ['docs/index.html', 'docs/all_volumes.tsv']

def run(*cmd, **kw):
    return subprocess.run(cmd, cwd=CLONE, check=True, text=True, capture_output=True, **kw).stdout.strip()

def volumes():
    with open(os.path.join(CLONE, DOCS[1]), encoding='utf-8') as fh:
        return sum(1 for _ in fh) - 1

def main():
    if run('git', 'status', '--porcelain', '--untracked-files=no'):
        sys.exit('landing page: STOP: the clone has uncommitted changes')
    run('git', 'pull', '-q', '--ff-only', 'origin', 'main', timeout=300)
    before = volumes()
    try:
        run(sys.executable, 'scripts/build_index.py', timeout=600)
        after = volumes()
        page = open(os.path.join(CLONE, DOCS[0]), encoding='utf-8').read()
        if after < before:
            raise RuntimeError(f'items would fall from {before} to {after}')
        if re.search(r'\{\{|\{first\}|\{last\}', page) or 'data-goatcounter' not in page:
            raise RuntimeError('the page has an unfilled field, or lacks the visitor counter')
    except BaseException:
        run('git', 'checkout', '-q', '--', 'docs')
        raise
    changed = run('git', 'status', '--porcelain', '--', 'docs')
    if changed and '--dry-run' in sys.argv:
        run('git', 'checkout', '-q', '--', 'docs')
        print(f'landing page: would change ({before:,} to {after:,} items)'); return
    if changed:
        run('git', 'add', '--', 'docs')
        run('git', 'commit', '-q', '-m', f'List the items added to the OCR repositories: {after:,} (was {before:,})')
    if run('git', 'rev-list', '--count', 'origin/main..HEAD') == '0':
        print(f'landing page: no change ({after:,} items)'); return
    for wait in (30, 120, 300, None):
        try:
            run('git', 'push', '-q', 'origin', 'HEAD:main', timeout=600); break
        except subprocess.SubprocessError:
            if wait is None:
                raise
            time.sleep(wait)
    print(f'landing page: published, {after:,} items (was {before:,})')

try:
    main()
except (subprocess.SubprocessError, OSError, RuntimeError) as e:
    err = (getattr(e, 'stderr', None) or str(e) or '?').strip().splitlines()
    sys.exit('landing page: STOP: ' + (err[-1] if err else '?')[:200])
