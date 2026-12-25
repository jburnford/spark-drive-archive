"""Copy the London extractions from OE_SOURCES into the repository (rerunnable).

    python3 scripts/london_os_works/export_extractions.py

What we extract from the directories and the OS sheets (firms, addresses, trades, works, links)
is our own data and is released CC0. Left out, because they are not ours to release or are
caches: the Leicester scans and the bulk OCR text (the `entry_text` column of the full parses;
the OCR itself is released in ocr_1 under CC BY-NC), quotations from the Victoria County History
and Grace's Guide (cited by URL and page instead), the Wikidata and OSM parquet caches, and
review screenshots. Street lines and placed coordinates use OpenStreetMap where no period
label was found, so they go in geometry/ under the ODbL (see the README written there).
"""
import gzip
import shutil
from pathlib import Path

import pandas as pd

from paths import DIRS, LDN, ST, TEST

OUT = Path(LDN) / 'extractions'
ST, DIRS = Path(ST), Path(DIRS)


def read(p):
    return pd.read_csv(p, sep='\t', dtype=str, keep_default_na=False, quoting=3)


def write(df, rel, gz=False):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    if gz:
        with gzip.GzipFile(p.with_name(p.name + '.gz'), 'wb', mtime=0) as f:   # mtime=0: same bytes on rerun
            f.write(df.to_csv(sep='\t', index=False, quoting=3, quotechar='\x1f').encode())
    else:
        df.to_csv(p, sep='\t', index=False, quoting=3, quotechar='\x1f')
    return len(df)


def copy(src, rel):
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, p)


counts = {}
# 1. full directory parses: structured fields only, no OCR line
for f in sorted((DIRS / 'parsed').glob('*.tsv')) + sorted((DIRS / 'parsed_kelly_draft').glob('*.tsv')):
    sub = 'directories' if f.parent.name == 'parsed' else 'directories/kelly_draft'
    df = read(f).drop(columns=['entry_text'])
    counts[f.name] = write(df, f'{sub}/{f.name}', gz=True)

# 2. linking tables (single directory lines kept as evidence)
for name in ['directory_industry_sites.tsv', 'directory_vs_os_summary.tsv', 'os_works_vs_directory.tsv']:
    counts[name] = write(read(ST / name), f'linking/{name}')
for f in sorted((ST / 'os_first').glob('*.tsv')):
    if f.name.endswith('before_wayback.tsv') or f.name == 'gg_curated_check.tsv':
        continue                                   # superseded / a link-check cache
    df = read(f)
    if f.name.startswith('graces_'):
        df = df.drop(columns=['quote'])            # Grace's Guide text: link out, never copy
    if 'quote' in df.columns and 'source' in df.columns:
        df.loc[df.source.str.startswith('vch'), 'quote'] = ''   # VCH is in copyright
    counts[f.name] = write(df, f'linking/{f.name}')
for f in sorted((ST / 'os_first' / 'large_research').glob('*.tsv')):
    counts['large_research/' + f.name] = write(read(f), f'linking/large_research/{f.name}')
for name in ['sample50.tsv', 'verdicts50.tsv']:
    counts[name] = write(read(Path(TEST) / name), f'linking/match_test/{name}')

# 3. histories read from Old and New London (1878), Crory (1876) and VCH Essex 6
for f in sorted((ST / 'bho_extract').glob('*.tsv')):
    df = read(f)
    if f.name.startswith('vch'):
        df['quote'] = ''
    counts[f.name] = write(df, f'histories/{f.name}')

# 4. geometry (ODbL where OSM lines were used)
for name in ['entries_placed.tsv', 'junctions.tsv', 'junction_order.tsv', 'street_matches.tsv']:
    counts[name] = write(read(ST / name), f'geometry/{name}', gz=name == 'entries_placed.tsv')
copy(ST / 'streets_1890s_from_labels.geojson', 'geometry/streets_1890s_from_labels.geojson')

for k, v in counts.items():
    print(f'{v:>8}  {k}')
