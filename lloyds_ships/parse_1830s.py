"""Parse the Chandra OCR of the 1830s Lloyd's Registers into one row per ship entry.

The registers print two lines per ship; Chandra returns each as a table row. A ship's first line starts with
its number (in full every tenth ship, otherwise the last digit only) and carries tonnage, where and when
built, owners, and the voyage. Column splitting varies from page to page, so fields are found by their
content, not their position:
  tons            the first cell after the name that is a 2-4 digit number, alone or before a place name
  built_where     the text after the tons, or the next cell
  built_when      the next cell that is a year (the 1833 Underwriters' book prints the age in years instead)
  owners          the cell after that
  1830 and 1833:  "<feet> <Xx> <destination>", Xx being the surveying port's two-letter code (key in the book)
  1834 on:        a "Port belonging to" cell, then "<surveying port>. <destination>"
Nothing is corrected here: every value is as Chandra read it."""
import glob, re, csv, sys, collections
sys.path.insert(0, "/home/jic823/lloyds_1890_chandra")
from parse_chandra import tables
from realign import realign
# Invented tables (2026-12-13): on some blank or unreadable pages Chandra made up a table (a form with "Name Address City
# State Zip Phone" or "Name Age Sex Height Weight Hair Eyes" heads and "John Smith, 123 Main St" rows, a list of Chrysler
# cars ...). invented_tables.py finds them; their rows are left out. Run it as a script for the list.
from invented_tables import invented
# Table realignment (realign.py) is off: tried 2026-12-11, it raised year and place agreement between consecutive books by
# only 1-3 points and lowered tons agreement in 1838 and the 1860s. Most disagreements are single columns slipping by a
# row, which link_ships.py now allows for instead. See LINK_REVIEW_2026-12-11_continuity.md.
REALIGN = False
VOLS = [("HECROS1830S", 1830, "shipowners", "old"), ("HECROS1831Ship", 1831, "shipowners", "old"), ("HECROS1832S", 1832, "shipowners", "old"), ("HECROS1833S", 1833, "shipowners", "old"),
        ("HECROS1830U", 1830, "underwriters", "old"), ("HECROS1831U", 1831, "underwriters", "old"), ("HECROS1832U", 1832, "underwriters", "old"), ("HECROS1833U", 1833, "underwriters", "old"),
        ("hecros1834", 1834, "lloyds_register", "new"), ("HECROS1835", 1835, "lloyds_register", "new"), ("HECROS1836", 1836, "lloyds_register", "new"), ("HECROS1837", 1837, "lloyds_register", "new"), ("HECROS1838", 1838, "lloyds_register", "new"), ("HECROS1839", 1839, "lloyds_register", "new"), ("HECROS1840", 1840, "lloyds_register", "new"), ("HECROS1841", 1841, "lloyds_register", "new"), ("HECROS1842", 1842, "lloyds_register", "new"), ("HECROS1844", 1844, "lloyds_register", "new"), ("HECROS1845", 1845, "lloyds_register", "new"), ("HECROS1846", 1846, "lloyds_register", "new"), ("HECROS1847", 1847, "lloyds_register", "new"), ("HECROS1848", 1848, "lloyds_register", "new"), ("HECORS1849", 1849, "lloyds_register", "new"), ("HECROS1850", 1850, "lloyds_register", "new"), ("HECROS1851", 1851, "lloyds_register", "new"), ("HECROS1852", 1852, "lloyds_register", "new"), ("HECROS1856", 1856, "lloyds_register", "new")] + [(f"HECROS{y}", y, "lloyds_register", "new") for y in (1853, 1854, 1855, 1857, 1858, 1859, 1860, 1861)] + [(f"HECROS{y}", y, "lloyds_register", "dim") for y in (1864, 1866, 1867, 1870, 1871, 1872, 1874, 1875)] + [("lloydsregisters29unkngoog", 1873, "lloyds_register", "dim"), ("HECROS-1862-63", 1862, "lloyds_register", "dim"), ("HECROS1863", 1863, "lloyds_register", "dim"), ("HECROS1876", 1876, "lloyds_register", "dim"), ("HECROS1865", 1865, "lloyds_register", "dim"), ("HECROS1883", 1883, "lloyds_register", "dim"), ("HECROS1868", 1868, "lloyds_register", "dim"), ("HECROS1869", 1869, "lloyds_register", "dim"), ("HECROS1877", 1877, "lloyds_register", "dim"), ("HECROS1878", 1878, "lloyds_register", "dim"), ("HECROS1879", 1879, "lloyds_register", "dim"), ("HECROS1880", 1880, "lloyds_register", "dim"), ("HECROS1881", 1881, "lloyds_register", "dim"), ("HECROS1882", 1882, "lloyds_register", "dim"), ("HECROS1884", 1884, "lloyds_register", "dim"), ("HECROS1885", 1885, "lloyds_register", "dim")]
clean = lambda s: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s).replace("|", " ")).strip()
COLS = "volume year book chunk table no_as_printed name_rig_master tons built_where built_when owners port_belonging_to survey_port destined_voyage rest cells".split()
VOL_NOW = ""
NOTE_LINE = re.compile(r"(?:\s*(?:[FfRrZzEeKk]\.|Y\.? ?M\.?|YM|pts?\.?|ptd\.?|ptr\.?|ptn\.?|I\. ?B\.?|over ?pt|c\.? ?f\.?|lm\.|s\.|&|\((?:Iron|Comp\.?|Steel)\)|over|n|N\.?D\.?|\d{1,2}[a-z.,]*)[\s.,]*)+")
NAME_START = re.compile(r"[—–-]? ?[A-Z][a-z']{2,}")
def parse_row(c, layout):
    notes = []
    if layout in ("new", "dim"):
        # from the 1840s the small-type notes under an entry are read into the same cell after a line break:
        # the first line is the entry, the rest are kept as notes
        parts = [re.split(r"<br ?/?>| \| ", re.sub("[✥✕✠✦✧✚✛✜✝†‡+*]", "", x), maxsplit=1) for x in c]
        # 1862-63 above all: the name cell can open with the note line of the entry above ("(Iron)<br/>Brewis Bk",
        # "F. & Y.M. 58c.f.<br/>Sophia Bk"); then the second line is this entry's name and the first is the note
        for k in range(min(2, len(parts))):
            if len(parts[k]) > 1 and re.search(r"[A-Za-z]", clean(parts[k][0])) and NOTE_LINE.fullmatch(clean(parts[k][0])) and NAME_START.match(clean(parts[k][1])):
                parts[k] = [parts[k][1], parts[k][0]]; break
        notes = [clean(x[1]) for x in parts if len(x) > 1 and clean(x[1])]
        c = [x[0] for x in parts]
    c = [clean(x) for x in c]
    if layout == "dim":
        # 1870 on: length, breadth and depth sit between tons and build; they are left out here
        c = [re.sub(r"^(1[678]\d\d) \d{1,2} ?mo\.?$", r"\1", x) for x in c if not re.fullmatch(r"\d{1,3}[.,·] ?\d( \d{1,3}[.,·] ?\d)*|[.…]{3,}", x)]
        c0 = c
    r = None
    if layout == "dim":
        r = parse_dim(c)
    if r is None: r = parse_row2(c, "new" if layout == "dim" else layout)
    if r and notes: r[-1] = (r[-1] + " ¦ notes: " + " ¦ ".join(notes)).strip(" ¦")
    return r
def parse_dim(c):
    """1864 on: the build year anchors the row. Tons come before it, the place built is the cell just before it,
    owners, port belonging to and voyage follow. Dimension, engine and empty cells in between are passed over."""
    m0 = re.fullmatch(r"(\d{1,4}) (\D.*)", c[0]) if c else None
    if m0: c = [m0.group(1), m0.group(2)] + c[1:]
    # 1877-1885 (1883 first): on many pages Chandra drops the column of entry number, official number and signal letters,
    # and the row opens with the name. Such a row is taken as an entry without its number when a tonnage and a build
    # year follow (the tonnage and year tests below). Only these volumes, so other volumes' entry ids do not shift (2026-12-10, 1877/1881/1885 added 2026-12-11).
    if c and VOL_NOW in ("HECROS1877", "HECROS1878", "HECROS1879", "HECROS1880", "HECROS1881", "HECROS1882", "HECROS1883", "HECROS1884", "HECROS1885") and not re.fullmatch(r"\d{1,4}", c[0]) and re.match(r"[A-Z—–-]", c[0]) and re.search(r"[A-Za-z]{2}", c[0]) \
            and not re.match(r"Continued|Ships?'? ?Names", c[0]): c = ["0"] + c
    if not c or not re.fullmatch(r"\d{1,4}", c[0]): return None
    isdim = lambda x: bool(re.fullmatch(r"\d{1,3}[.,·\- ] ?\d( ?\d{1,3}[.,·\- ] ?\d)*", x))
    ti = next((i for i in range(1, min(len(c), 6)) if re.fullmatch(r"\d{2,5}", c[i]) and not re.fullmatch(r"1[78]\d\d", c[i])), None)
    if ti is None: return None
    yi = next((i for i in range(ti + 1, len(c)) if re.fullmatch(r"1[678]\d\d", c[i])), None)
    if yi is None: return None
    mid = [x for x in c[ti + 1:yi] if x and not isdim(x) and x not in ("—", "-") and not re.search(r"\bHP\b|Comp\.|I\.D\.A", x) and re.search(r"[A-Za-z]{2}", x)]
    where = mid[-1] if mid else ""
    tail = c[yi + 1:]; owners = tail[0] if tail else ""; belong = tail[1] if len(tail) > 1 else ""; survey = dest = ""
    if len(tail) > 2:
        m = re.fullmatch(r"([A-Z][A-Za-z']{1,7})\. ?(.*)", tail[2]) or re.fullmatch(r"([A-Z][A-Za-z']{1,4}) (.+)", tail[2])
        if m: survey, dest = m.group(1), m.group(2)
        else: dest = tail[2]
    return [c[0], " ¦ ".join(c[1:ti]), c[ti], where, c[yi], owners, belong, survey, dest, " ¦ ".join(tail[1:])]
def parse_row2(c, layout):
    # the number is sometimes read into the same cell as the name ("3 Leda Bg", "7 —"): split it off
    m0 = re.fullmatch(r"(\d{1,4}) (\D.*)", c[0]) if c else None
    if m0: c = [m0.group(1), m0.group(2)] + c[1:]
    # 1860 prints no entry numbers: a row whose third cell is the tonnage is an entry without one
    if layout == "new" and len(c) >= 9 and c[0] and not re.fullmatch(r"\d{1,4}", c[0]) and re.fullmatch(r"\d{2,4}", c[2]) and VOL_NOW in ("HECROS1851", "HECROS1857", "HECROS1860"): c = ["0"] + c
    # elsewhere (1839 above all) Chandra often drops the number column on its own: a row whose third cell is the tonnage
    # and whose fourth or fifth is a build year is an entry without its number (link review, 2026-12-09)
    elif layout == "new" and len(c) >= 9 and c[0] and not re.fullmatch(r"\d{1,4}", c[0]) and re.fullmatch(r"\d{2,4}", c[2]) and not re.fullmatch(r"1[78]\d\d", c[2]) \
            and any(re.fullmatch(r"1[678]\d\d", x) for x in c[3:6]) and not re.match(r"Continued", c[0]): c = ["0"] + c
    if not c or not re.fullmatch(r"\d{1,4}", c[0]): return None
    if layout == "new" and len(c) == 11 and re.fullmatch(r"\d{2,4}", c[3]):
        # the usual eleven cells: number, name and rig, master, tons, built where, when, owners, port belonging to,
        # destined voyage (surveying port, then destination), years assigned, character
        m = re.fullmatch(r"([A-Z][A-Za-z']{1,7})\. ?(.*)", c[8]) or re.fullmatch(r"([A-Z][A-Za-z']{1,4}) (.+)", c[8])
        survey, dest = (m.group(1), m.group(2)) if m else ("", c[8])
        return [c[0], " ¦ ".join(c[1:3]), c[3], c[4], c[5], c[6], c[7], survey, dest, " ¦ ".join(c[9:])]
    ti = next((i for i in range(1, min(len(c), 7)) if re.fullmatch(r"\d{2,4}( .{2,})?", c[i]) and not re.fullmatch(r"1[78]\d\d", c[i])), None)
    if ti is None: return None
    m = re.fullmatch(r"(\d{2,4})(?: (.+))?", c[ti]); tons, where = m.group(1), m.group(2) or ""
    j = ti + 1
    if not where and j < len(c): where = c[j]; j += 1
    when = ""
    if j < len(c) and re.fullmatch(r"1[678]\d\d|\d{1,2}", c[j]): when = c[j]; j += 1
    owners = c[j] if j < len(c) else ""; j += 1
    tail = c[j:]; belong = survey = dest = ""
    if layout == "old":
        t = " ".join(tail)
        m = re.match(r"(?:\d{1,2} )?([A-Z][a-z])\.? ?(.*)", t)
        if m:
            survey = m.group(1)
            dest = re.sub(r"\s*\b[AEIO] ?[12I]?( [AEIO] ?[12I]?)?( ?\d{1,2})?\s*$", "", re.split(r" [AEIO] ?[12I]\b| ¦ ", m.group(2))[0]).strip()
    else:
        if tail: belong = tail[0]
        if len(tail) > 1:
            m = re.fullmatch(r"([A-Z][A-Za-z']{1,7})\. ?(.*)", tail[1]) or re.fullmatch(r"([A-Z][A-Za-z']{1,4}) (.+)", tail[1])
            if m: survey, dest = m.group(1), m.group(2)
            else: dest = tail[1]
    return [c[0], " ¦ ".join(c[1:ti]), tons, where, when, owners, belong, survey, dest, " ¦ ".join(tail)]
if __name__ == "__main__":
    for vol, year, book, layout in VOLS:
        VOL_NOW = vol
        out = []; st = collections.Counter()
        for f in sorted(glob.glob(f"{vol}/p*/*/*.md")):
            chunk = f.split("/")[1]
            for nt, (pos, head, rows) in enumerate(tables(open(f, encoding="utf-8").read())):
                if invented(head, rows): st["invented_tables_left_out"] += 1; st["invented_rows_left_out"] += len(rows); continue
                # 1834-1869: put the right-hand cells back beside their own ship where Chandra let them drift (realign.py, 2026-12-11)
                if REALIGN and 1834 <= year <= 1869 and layout in ("new", "dim"):
                    rows, mb, mo = realign(rows); st["realigned_build"] += mb; st["realigned_owner"] += mo; st["tables_realigned"] += bool(mb or mo)
                for r in rows:
                    st["rows"] += 1
                    p = parse_row(r, layout)
                    if p is None:
                        if r and re.fullmatch(r"\d{1,4}", clean(r[0])): st["numbered_row_not_parsed"] += 1
                        continue
                    out.append([vol, year, book, chunk, nt] + p + [len(r)])
        with open(f"ships_{year}_{book}.tsv", "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(COLS); w.writerows(out)
        n = len(out)
        print(vol, year, f"{n:,} ship entries", dict(st), "| built_where", sum(bool(r[8]) for r in out), "year", sum(bool(re.fullmatch(r'1[678]\d\d', r[9])) for r in out),
              "belong", sum(bool(r[11]) for r in out), "survey", sum(bool(r[12]) for r in out), "dest", sum(bool(r[13]) for r in out))
