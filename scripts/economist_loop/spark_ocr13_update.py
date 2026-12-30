"""Run on spark (ssh spark python3 - < spark_ocr13_update.py): add newly read Economist items to the ocr_13
repository's main branch, without a release (Zenodo versions come only from releases).

Builds into ocr12/b13_loop/<stamp> (the builder refuses an existing folder), checks that nothing already
published is removed or changed, copies text/ and manifest/ into ocr_releases/ocr_13, updates the README's
Unreleased line, commits and pushes. Prints NO_CHANGE when there is nothing new.
"""
import csv, datetime, filecmp, re, subprocess, sys, time
from pathlib import Path

B = Path('/mnt/data/jic823/ocr_inventory_2026-12-16/ocr12')
REPO = Path('/mnt/data/jic823/ocr_releases/ocr_13')
REL = B / 'b13_v110'                      # the latest release (1.1.0, 23 December 2026), for the Unreleased line
stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
out = B / 'b13_loop' / stamp
out.parent.mkdir(exist_ok=True)

def run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, check=True, text=True, capture_output=True).stdout

def push():
    """Push, trying again when spark has lost its connection."""
    for wait in (30, 120, 300, None):
        try:
            return run(['timeout', '300', 'git', 'push', '-q', 'origin', 'HEAD'], cwd=REPO)
        except subprocess.CalledProcessError as e:
            if wait is None:
                sys.exit('STOP: could not push ocr_13; the next run tries again: ' + (e.stderr or '').strip()[-200:])
            time.sleep(wait)

def rows(p):
    with open(p) as fh:
        return {r['volume_id']: r for r in csv.DictReader(fh, delimiter='\t')}

# runs without a queue (Colab) bring their own archive.org metadata: add what the cache lacks
for meta in Path('/mnt/data/jic823/tropical_cited/ocr').glob('*/_ia_meta/*.json'):
    dest = B / 'ia_meta' / meta.name
    if not dest.exists():
        dest.write_bytes(meta.read_bytes())
r = subprocess.run(['python3', '-I', 'build_cited.py', str(out), '--include', 'The Economist', '--layout', 'decade'],
                   cwd=B, text=True, capture_output=True)
if r.returncode:
    sys.exit('STOP: build_cited.py failed: ' + (r.stderr.strip().splitlines() or ['?'])[-1])
new, cur = rows(out / 'manifest' / 'volumes.tsv'), rows(REPO / 'manifest' / 'volumes.tsv')
gone = sorted(set(cur) - set(new))
if gone:
    sys.exit(f'STOP: {len(gone)} published items missing from the new build, e.g. {gone[:3]}')
changed = [v for v in cur if not filecmp.cmp(REPO / cur[v]['text_path'], out / new[v]['text_path'], shallow=False)]
if changed:
    sys.exit(f'STOP: {len(changed)} published texts would change, e.g. {changed[:3]}')
added = sorted(set(new) - set(cur))
if not added:
    if run(['git', 'rev-parse', 'HEAD'], cwd=REPO) != run(['git', 'rev-parse', 'origin/main'], cwd=REPO):
        push()          # a commit an earlier run could not push
    print('NO_CHANGE'); sys.exit(0)

run(['rsync', '-a', str(out / 'text') + '/', str(REPO / 'text') + '/'])
for f in ('volumes.tsv', 'excluded.tsv'):
    run(['cp', str(out / 'manifest' / f), str(REPO / 'manifest' / f)])
run(['cp', str(B / 'build_cited.py'), str(REPO / 'scripts' / 'build_cited.py')])

rel = rows(REL / 'manifest' / 'volumes.tsv')
extra = sorted(set(new) - set(rel))
pages = sum(int(r['pages']) for r in new.values())
dates = sorted(new[v]['year'] for v in extra)
span = f'{dates[0]}–{dates[-1]}' if dates[0] != dates[-1] else dates[0]
s = (REPO / 'README.md').read_text()
line = re.compile(r'  under a DOI\. Now .*?\n  Cite a release', re.S)
assert line.search(s), 'README Unreleased line not found'
s = line.sub(f'  under a DOI. Now {len(new):,} issues and indexes, {pages:,} scan pages: 1.1.0 plus {len(extra):,} items\n'
             f'  read since ({span}).\n  Cite a release', s)
(REPO / 'README.md').write_text(s)

years = sorted({v[:4] for v in added})
msg = (f'Add {len(added)} Economist items ({years[0]}–{years[-1]}); unreleased, goes into the next release'
       if years[0] != years[-1] else f'Add {len(added)} Economist items ({years[0]}); unreleased, goes into the next release')
run(['git', 'add', '-A'], cwd=REPO)
run(['git', 'commit', '-q', '-m', msg], cwd=REPO)
push()
print('PUSHED', run(['git', 'log', '--oneline', '-1'], cwd=REPO).strip())
