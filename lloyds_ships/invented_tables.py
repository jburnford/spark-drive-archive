"""Find tables Chandra invented on blank or unreadable pages of the Lloyd's Registers (2026-12-13).

On some blank, faint or torn pages Chandra writes a made-up table instead of the register: a form with modern
column heads ("No. Name Address City State Zip Phone", "Name Age Sex Height Weight Hair Eyes") filled with
placeholder people ("John Smith", "Jane Doe", "Bob Johnson") at placeholder addresses ("123 Main St",
"Springfield", "555-1234", "john.doe@example.com"). The parsers read their rows as ships. `invented(head, rows)`
says whether a table is one of these, and why; parse_1830s.py and parse_late.py skip such tables.

A table is called invented when
  head    its heading (or, with no heading, its first row) has at least two modern form fields, one of them a strong one
          (zip, phone, fax, e-mail, height, weight, hair, eyes, date of birth, occupation, salary, marital status), or
          at least three of any form fields (address, city, state, county, country, age, sex, gender ...), or
  body    its cells hold at least two placeholder values: a house number before a common American street name
          ("123 Main St", "456 Oak Avenue"), a 555 telephone number, an @example address, "Anytown", or a placeholder
          person ("John Doe", "Jane Smith", "Bob Johnson", "Alice Brown", "Diana Prince" ...) written forename first.
Real register tables do not meet either test: the heads are "Ships. Masters. Tons. Built. Owners. ..." (or their
French), owner names in the indexes are written surname first ("Smith, John,"), addresses are "204, Elliot St.",
tonnage ranges like "555-642" have no four-digit tail, and Springfield, N.B., State Street, Boston and Hair & Co. are
real places and firms that count for nothing here.

Run as a script to list every invented table with volume, chunk, table number and a snippet:
    python3 invented_tables.py [base_dir] > invented_tables.tsv
"""
import glob, re, sys, html, collections

STRONG = re.compile(r"\b(?:zip(?: ?code)?|post ?code|phone|telephone|fax|e-?mail|hair|eyes|date of birth|birth ?date|d\.o\.b|"
                    r"occupation|salary|marital(?: status)?|social security|ssn|transmission|make|model|brand|colou?r|price)\b"
                    # bare height and weight; not "Gross Weight", "Weight of Gun", "Height of Sill", "Weight per Cubic Foot"
                    r"|(?<!gross )(?<!net )\b(?:height|weight)\b(?! (?:of|per|in)\b)", re.I)
WEAK = re.compile(r"\b(?:address|city|state(?! of)|county|country|age|sex|gender|first name|last name|surname|religion|education|"
                  r"nationality|notes|comments|remarks|business|post office|employer|income|race|residence|profession|married|children)\b", re.I)
STREET = re.compile(r"\b\d{2,4} (?:Main|Oak|Elm|Maple|Pine|Cedar|Birch|Walnut|Spruce|Willow|Chestnut|Park|Lake|Hill|First|Second|Third)"
                    r" (?:St|Street|Ave|Avenue|Rd|Road|Dr|Drive|Ln|Lane|Blvd|Boulevard|Ct|Court|Way|Pl|Place)\b\.?")
OTHER = re.compile(r"(?<![\d-])(?:\d{3}[- ])?555-\d{4}\b|@example\.|\bAnytown\b|\b(?:John|Jane) Doe\b|\b(?:County|Township|Section|Range) [A-D]\b")
# modern things that can also come from a misread register cell ("1890-01-01-9-6"): these count as evidence, but a table
# whose rows carry register marks is still kept
MODERN = re.compile(r"\bChrysler\b|\b\d ?cyl\b|(?<![\d-])1[789]\d\d-\d\d-\d\d(?![\d-])|\b\d{1,2}:\d\d ?[AP]M\b")
# numbered templates: "John Smith & Son", "James Jones & Co", "Thomas Brown & Son" ...; "April 1811", "May 1811", "June 1811" ...
FIRM = re.compile(r"\b(?:John Smith|James Jones|Thomas Brown|William White|Robert Green|Charles Black|George Gray) & (?:Sons?|Co)\b")
MONTH = re.compile(r"\b(?:January|February|March|April|May|June|July|August|September|October|November|December) 1[789]\d\d\b")
FIGURE = re.compile(r"\b\d' ?\d{1,2}\"|\b\d{2,3} ?lbs\b")
PERSON = re.compile(r"\b(?:John|Jane) (?:Doe|Smith)\b|\b(?:Bob|Alice|Mary|Charlie|Michael|Sarah|David|Emily) (?:Johnson|Brown|Smith|Williams|Davis|Wilson|Jones)\b"
                    r"|\bDiana Prince\b|\bJohn J\. Jones\b")
def _txt(c): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()

# marks that only a register row carries: rig, survey and build marks. Chandra sometimes puts an invented heading over a
# page of real entries (1863 "Rank Name Regt Age Height Weight" over "Danish Princess Bk I.B. G Tooker 562 ... N Brns
# 1863"); such a table is kept when at least 30% of its rows carry one of these and it has no placeholder address.
REGISTER = re.compile(r"\b(?:Bg|Bk|Bgn|Bkn|Sr|Sw|Sp|Sk|Sch|Lr|Stm|Scw|Sew|ScSr|WSr|WBk|Wood|Iron|Steel)\b|\bI\. ?B\.|\bc\.f\.|\bYM\b|\bpt ?I\.?B")
# appendix tables of the register whose heads use bare "Weight" or "Height" (naval guns, dry docks, tides)
APPENDIX = re.compile(r"\b(?:Gun|Projectile|Rifling|Muzzle|Sill|Tide|Dock)\b", re.I)
def _register_rows(rows):
    data = [r for r in rows if sum(bool(_txt(c)) for c in r) >= 3]
    return bool(data) and sum(bool(REGISTER.search(" ; ".join(_txt(c) for c in r))) for r in data) >= 0.3 * len(data)

def invented(head, rows):
    """Return a short reason string if the table looks invented, else ""."""
    why = _invented(head, rows)
    if why and not why.startswith("body: place") and (_register_rows(rows) or APPENDIX.search(_txt(head))):
        return ""
    return why

def _invented(head, rows):
    h = _txt(head)
    # with no heading, the first row stands in for one only if it reads like a heading (short cells, no figures): owner
    # index rows ("Guthrie, Thomas C., | 29, Waterloo Street ... City of Tanjore ..... 768") must not count
    if not h and rows and all(len(_txt(c).split()) <= 4 and not re.search(r"\d", _txt(c)) for c in rows[0]):
        h = " ".join(_txt(c) for c in rows[0])
    strong = {m.group(0).lower() for m in STRONG.finditer(h)}
    weak = {m.group(0).lower() for m in WEAK.finditer(h)}
    if (strong and len(strong | weak) >= 2) or len(weak) >= 3:
        return "head: " + ", ".join(sorted(strong | weak))
    cells = [" ; ".join(_txt(c) for c in r) for r in rows]
    body = " ; ".join(cells)
    place = [m.group(0) for p in (STREET, OTHER) for m in p.finditer(body)]
    modern = MODERN.findall(body)
    figs = FIGURE.findall(body)
    # placeholder people are also real ship names ("John Smith", "Alice Smith", "Sarah Smith"), so alone they count only
    # when the same one fills three or more rows (the register prints a dash, not the name, for each further ship of a name)
    people = collections.Counter(n for r in cells for n in set(PERSON.findall(r)))
    if place and len(place) + len(modern) + sum(people.values()) + len(figs) >= 2:
        return "body: place " + ", ".join(sorted(set(place) | set(people))[:6])
    if modern and len(modern) + sum(people.values()) + len(figs) >= 2:
        return "body: modern " + ", ".join(sorted(set(modern) | set(people))[:6])
    if people and len(figs) >= 2:
        return "body: " + ", ".join(sorted(people)[:4]) + " with heights/weights"
    if len(people) >= 3:
        return "body: " + ", ".join(sorted(people)[:4])
    if len(set(FIRM.findall(body))) >= 3:
        return "body: firms " + ", ".join(sorted(set(FIRM.findall(body)))[:3])
    months = {m for r in cells for m in MONTH.findall(r)}
    if len(months) >= 5 and len(months) >= 0.5 * len(rows):
        return "body: month after month " + ", ".join(sorted(months)[:3])
    rep = [n for n, k in people.items() if k >= 3 and k >= 0.3 * len(rows)]
    if rep:
        return "body: " + ", ".join(sorted(rep)[:4]) + " repeated in %d rows" % max(people[n] for n in rep)
    return ""

if __name__ == "__main__":
    import csv
    csv.field_size_limit(10**8)
    sys.path.insert(0, "/home/jic823/lloyds_1890_chandra")
    from parse_chandra import tables
    base = sys.argv[1] if len(sys.argv) > 1 else "."
    # how many rows the parsers wrote from each table (ships_<year>_<book>.tsv from parse_1830s.py, ships_late_<vol>.tsv
    # from parse_late.py; ships_split.py turns the first into entries_<vol>.tsv, leaving out repeated rows)
    emitted = collections.Counter(); sample = {}
    for f in glob.glob(f"{base}/ships_18*.tsv") + glob.glob(f"{base}/ships_19*.tsv") + glob.glob(f"{base}/ships_late_*.tsv"):
        for r in csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"):
            k = (r["volume"], r["chunk"], r["table"]); emitted[k] += 1
            if emitted[k] <= 2: sample.setdefault(k, []).append(" ¦ ".join(r.get(c, "") or "" for c in ("no_as_printed", "no", "name_rig_master", "name", "tons", "built_where", "owners") if r.get(c)))
    print("volume\tchunk\ttable\trows\tparser_rows\treason\thead\trow1\trow2\tparsed_sample")
    n = 0; tot = collections.Counter()
    for f in sorted(glob.glob(f"{base}/*/p*/*/*.md")):
        parts = f.split("/"); vol, chunk = parts[-4], parts[-3]
        for nt, (pos, head, rows) in enumerate(tables(open(f, encoding="utf-8").read())):
            why = invented(head, rows)
            if why:
                n += 1; k = (vol, chunk, str(nt)); tot[vol] += emitted[k]
                snip = lambda r: " ; ".join(_txt(c) for c in r)[:160]
                print(vol, chunk, nt, len(rows), emitted[k], why, _txt(head)[:160], snip(rows[0]) if rows else "", snip(rows[1]) if len(rows) > 1 else "",
                      " || ".join(sample.get(k, []))[:200], sep="\t")
    print(n, "invented tables;", sum(tot.values()), "parser rows from them:", dict(tot.most_common()), file=sys.stderr)
