"""Where the London OS-works pipeline reads and writes.

Code and curated tables live in the repository; directory scans, parses, street layers and
other bulky or rights-restricted inputs live outside it under OE_SOURCES (default
/home/jic823/oe_sources; see industry_sites/london/README.md for what is there and why).
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SCRIPTS = REPO / 'scripts'
LDN = str(REPO / 'industry_sites' / 'london')
OE = Path(os.environ.get('OE_SOURCES', '/home/jic823/oe_sources'))
ST = str(OE / 'london_streets')               # street layer, placed entries, OS-first outputs, map
DIRS = str(OE / 'london_directories')         # directory parses (PO 1895, Kelly's 1894/1896)
TEST = f'{DIRS}/match_test'                   # 50-firm hand-checked sample
WD = f'{ST}/wikidata'                         # extracts from the spark Wikidata snapshot

for p in (str(SCRIPTS), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
