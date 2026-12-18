"""Where the London OS-works pipeline reads and writes.

Code and curated tables live in the repository. The pipeline works under OE_SOURCES (default
/home/jic823/oe_sources), beside the directory scans and OCR that stay out of the repository;
export_extractions.py copies its results into industry_sites/london/extractions/.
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
