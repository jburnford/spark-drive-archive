"""Where is an entry on the page?   python3 locate_entry.py ENTRY_ID [ENTRY_ID ...]

For each entry: the PDF (on spark), the page number in that PDF, and roughly how far down the page the row sits.
The page comes from the "<!-- Page N -->" markers in Chandra's HTML output, where a block has them (most volumes;
not the 1830-33 books, whose page is estimated from the table's place in the block and can be several pages out).
The row is found in its table by its tons and the first word of its name. Prints one tab-separated line per entry:
entry_id, pdf path, page, fraction down the page (0 top, 1 bottom), how the page was found."""
import csv, re, glob, sys, html, os
sys.path.insert(0, "/home/jic823/lloyds_1890_chandra")
from parse_chandra import tables
SRC = "/home/jic823/lloyds_1830s"
PDFROOT = "/mnt/data/jic823/Lloyd's Register of Ships/Volumes"
DIRS = {"1830S": "HECROS1830S", "1830U": "HECROS1830U", "1831S": "HECROS1831Ship", "1831U": "HECROS1831U", "1832S": "HECROS1832S", "1832U": "HECROS1832U",
        "1833S": "HECROS1833S", "1833U": "HECROS1833U", "1834": "hecros1834", "1849": "HECORS1849", "1873": "lloydsregisters29unkngoog", "1889": "lloydsregisters28unkngoog",
        "1892St": "HECROS1892ST", "1893St": "HECROS1893ST", "1894St": "HECROS1894ST", "1898St": "HECROS1898ST", "1900St": "HECROS1900ST", "1862": "HECROS-1862-63", "1895St": "Lloyds-Register-of-Shipping-1895-Steamers", "1900SV": "HECROSSV1900", "1897St": "HECROS1897ST", "1899St": "HECROS1899ST", "1888UR": "HESROSU1888"}
def vdir(v): return DIRS.get(v, "HECROS" + v)
def ships_file(v):
    if v[:4] >= "1886" and v != "1876": return f"ships_late_{v}.tsv"
    return {"S": f"ships_{v[:4]}_shipowners.tsv", "U": f"ships_{v[:4]}_underwriters.tsv"}.get(v[4:], f"ships_{v}_lloyds_register.tsv")
_rows = {}
def row_of(eid):
    v, n = eid.rsplit("_", 1)
    if v not in _rows:
        local = os.path.join(os.path.dirname(os.path.abspath(__file__)), "parse_ws", ships_file(v))     # the re-parsed 1834-1861 volumes, if present
        _rows[v] = list(csv.DictReader(open(local if os.path.exists(local) else os.path.join(SRC, ships_file(v)), encoding="utf-8"), delimiter="\t"))
    return v, _rows[v][int(n)]
_pages = {}
def page_tables(d, chunk):
    """[(page number within block, table rows)] in the order the tables come, from the HTML if it has page markers."""
    key = (d, chunk)
    if key in _pages: return _pages[key]
    hp = glob.glob(f"{SRC}/{d}/{chunk}/*/*.html"); mp = glob.glob(f"{SRC}/{d}/{chunk}/*/*.md")
    out = None
    if hp:
        h = open(hp[0], encoding="utf-8").read()
        marks = [(m.start(), int(m.group(1))) for m in re.finditer(r"<!-- Page (\d+) -->", h)]
        if marks:
            out = []
            for pos, head, rows in tables(h):
                pg = 1
                for p, k in marks:
                    if p < pos: pg = k
                out.append((pg, rows, "page marker"))
    if out is None:
        s = open(mp[0], encoding="utf-8").read(); ts = list(tables(s)); L = len(s)
        out = [(1 + int(100 * pos / L), rows, "estimated from position in block") for pos, head, rows in ts]
    _pages[key] = out
    return out
def locate(eid):
    v, r = row_of(eid)
    d = vdir(v); chunk = r["chunk"]; t = int(r["table"])
    pts = page_tables(d, chunk)
    if t >= len(pts): return None
    pg, rows, how = pts[t]
    tons = r["tons"]; nm = (r.get("name") or r.get("name_rig_master") or "").replace("¦", " ").split()
    w = nm[0] if nm and nm[0] not in ("—", "-") else ""
    hit = None
    for k, row in enumerate(rows):
        cells = " ".join(row)
        if tons and re.search(r"(?<!\d)" + re.escape(tons) + r"(?!\d)", cells) and (not w or w in cells): hit = k; break
    if hit is None:
        for k, row in enumerate(rows):
            if tons and re.search(r"(?<!\d)" + re.escape(tons) + r"(?!\d)", " ".join(row)): hit = k; break
    # rows of all tables on this page, to place the row on the page
    same = [x for x in pts if x[0] == pg]
    before = sum(len(x[1]) for x in pts[:t] if x[0] == pg)
    total = sum(len(x[1]) for x in same) or 1
    frac = (before + (hit if hit is not None else len(rows) / 2)) / total
    start = int(chunk[1:5])
    return v, d, start + pg, round(frac, 2), how + ("" if hit is not None else "; row not found in table")
if __name__ == "__main__":
    for eid in sys.argv[1:]:
        x = locate(eid)
        print(eid, *(x or ("not found",)), sep="\t")
