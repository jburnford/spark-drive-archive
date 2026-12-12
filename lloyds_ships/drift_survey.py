"""How many page tables have the right-hand block drifting down against the names?   python3 drift_survey.py
A drifted table ends in rows whose left cells (number, name, master) are empty but whose tonnage cell holds a number:
the right-hand block ran on past the last name. The number of such trailing rows is the drift at the foot of the page."""
import glob, re, sys, collections, csv
sys.path.insert(0, "/home/jic823/lloyds_1890_chandra")
from parse_chandra import tables
import locate_entry as L
VOLS = sys.argv[1:] or ["1833S", "1834", "1838", "1839", "1845", "1850", "1857", "1858", "1862", "1866", "1867", "1868", "1869", "1870", "1871", "1874", "1876", "1877", "1883", "1898SV", "1899SV"]
for v in VOLS:
    d = L.vdir(v); n = drifted = rows_in_drifted = 0; hist = collections.Counter()
    for f in sorted(glob.glob(f"{d}/p*/*/*.md")):
        for pos, head, rows in tables(open(f, encoding="utf-8").read()):
            if len(rows) < 8: continue
            n += 1
            k = 0
            for r in reversed(rows):
                left = " ".join(r[:3]).strip(" |")
                right = " ".join(r[3:6])
                if not re.search(r"[A-Za-z]{2}", left) and re.search(r"\b\d{2,4}\b", right): k += 1
                else: break
            if k: drifted += 1; rows_in_drifted += len(rows); hist[min(k, 4)] += 1
    print(f"{v:7} tables {n:5}  drifted {drifted:5} ({100*drifted/max(n,1):3.0f}%)  trailing rows {dict(sorted(hist.items()))}")
