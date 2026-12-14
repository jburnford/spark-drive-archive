#!/usr/bin/env python3
"""Parse the Trades section of the Post Office London Directory (Chandra OCR) into rows.

Firms are listed under an all-caps trade heading ("ACCOUNT BOOK MANUFACTURERS—con."):
  Welch Thomas & Son, 4, 5 & 6 Broad Arrow
  court, Moor lane E C
A line opens a new entry when the entry before it is complete (ends in a postal district,
a T A/T N number, a `see` reference or a bracket) and the line starts with a capital;
otherwise it runs on. Symbols before a name (* † ‡ § ') are the heading's own marks
("Marked thus * are Arbitrators") and are kept in `marks`.

Each row keeps the entry as printed (`entry_text`). The scans are CC BY-NC, so the output
stays outside the repo.

Usage:
  python3 scripts/parse_po_directory_trades.py \
      --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
      --prefix po_london_1895_p4_trades \
      --out /home/jic823/oe_sources/london_directories/parsed/po_london_1895_trades.tsv
"""
import argparse
import bisect
import csv
import glob
import html
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_po_directory_commercial import (  # noqa: E402
    ADDR_AFTER_ABBREV_RE, ADDR_START_RE, COMPLETE_RE, DISTRICT_END_RE, TELE_RE)

MARKS = "*†‡§¶•|$+"
MARKS_RE = re.compile(r"^((?:[*†‡§¶•|$+'‘’\"]\s?)+)\s*")
SEE_RE = re.compile(r"^See\s+(?:also\s+)?(.+)$")
SEE_ADVERT_RE = re.compile(r"^See\s+adv", re.I)
SUBHEAD_RE = re.compile(r"^([A-Z][a-z]+)\s*(?:[—–-]\s*|\s+(?:to|for|in|of)\s+)([^\d]{2,80}?)\.?$")
SUBHEAD_SEE_RE = re.compile(r"^([A-Z][a-z]+\s*[—–]\s*[^\d.]{2,60}?)[.,;]\s*[-—–]?\s*([Ss]ee\s.+)$")
SUBHEAD_SPLIT_RE = re.compile(r"(?<=[a-z'’c)]\.)\s+(?=[A-Z][a-z]+(?: & [A-Z][a-z]+)?[—–][A-Z(])")


def main_word(trade):
    """First word of a trade heading, singular and lower case: 'AGENTS—EAST INDIA' -> 'agent'."""
    w = re.split(r"[\s—–-]", trade.strip("\"'‘“ "), 1)[0]
    return re.sub(r"[^a-z]", "", w.lower()).rstrip("s")
NAME_NUM_RE = re.compile(r"\s(?=\d+[A-Za-z½]?\b)")  # name runs into a house number
CONT_TAIL_RE = re.compile(r"\s*[-—–]+\s*con(?:tinued?|t?['’]?d|t)?\.?\s*$", re.I)
QUALIFIER_RE = re.compile(r"^(?:FOR|IN|OF|TO|AND|&|\()[\s(]")
DC = (r"(?:E\s?C|W\s?C|N\s?W|N\s?E|S\s?E|S\s?W|[EW](?!\s?C\b)|N(?!\s?[WE]\b)|"
      r"S(?!\s?[EW]\b))")
# After a firm-name ending the rest is description or address: "Combe & Co. Lim. Castle street".
FIRM_END_RE = re.compile(
    r"(?:&\s*Co\.?(?:\s*(?:Lim(?:ited)?|Ltd|Lm)\b\.?)?|\bCo\.\s*(?:Lim(?:ited)?|Ltd|Lm)\b\.?|"
    r"\b(?:Limited|Lim\.|Ltd\.?)|&\s*Sons?\b(?:\s*(?:Lim(?:ited)?|Ltd)\b\.?)?|"
    r"\bBros\.(?:\s*(?:Lim(?:ited)?|Ltd)\b\.?)?|\bBrothers(?:\s*(?:Lim(?:ited)?|Ltd)\b\.?)?)"
    r"(?:\s*\(The\))?(?=[\s,;]|$)")


def heading_of(text):
    """Return (trade, see_note) when the line is an all-caps trade heading, else None.

    'AGENTS—EAST INDIA—continued.', 'FURNITURE REMOVERS &c.', 'CABINET TURNERS.—See Turners.'
    """
    if len(text) < 4 or len(text) > 110 or re.search(r"\d", text) or text.endswith(","):
        return None
    t = CONT_TAIL_RE.sub("", text)
    note = ""
    sm = re.search(r"[.,;]?\s*[-—–]*\s*\b[Ss]ee\s+(?:also\s+)?['‘\"“A-Z].*$", t)
    if sm and sm.start() > 3:
        note, t = t[sm.start():].strip(" .,;—–-"), t[:sm.start()]
    t = t.strip(" .;—–-")
    # Bracketed qualifiers may be lower case: "RAILWAY CARRIAGE LIGHTING (Patent)".
    bare = re.sub(r"\((?:of |in |for )?[A-Za-z &-]{2,30}\)", "", t) if len(t) > 12 else t
    letters = [c for c in bare.replace("&c", "&C") if c.isalpha()]
    if len(letters) < 3 or not t[:1].strip("\"'‘“").isupper() and not t[1:2].isupper():
        return None
    lower = sum(c.islower() for c in letters)
    if lower > (1 if len(letters) >= 12 else 0):  # one OCR case slip in a long heading
        return None
    if not re.fullmatch(r"[\"'‘“]?[^\W\d_][^\W\d_ &,.'’\"“”()/;:—–-]*[^\d_]*", t) or \
            re.search(r"[^\w &,.'’\"“”()/;:—–-]", t):
        return None
    return t, note


def name_key(text):
    """Sort key of an entry's first word: letters only, upper case, marks and 'The' dropped."""
    t = re.sub(r"^[^A-Za-z]+", "", text)
    t = re.sub(r"^[a-z](?=[A-Z][a-z])", "", t)
    t = re.sub(r"^(?:The|the)\s+", "", t)
    return re.sub(r"[^A-Z]", "", t.split(" ")[0].upper()) if t else ""


NOT_NAME = {"See", "Telephone", "Telegraphic", "Telegrams", "Established", "Estab", "Est",
            "Works", "Factory", "Factories", "Office", "Offices", "Manufacturers", "Manufactory",
            "Makers", "Agents", "Also", "Every", "All", "Specialities",
            "Speciality", "Awarded", "Prize", "Catalogues", "Illustrated", "Patentees",
            "Contractors", "Branch", "Branches", "Warehouse", "Warehouses", "Wholesale",
            "Export", "Importers", "Estimates", "Designs", "Marked", "Those", "And", "For",
            "Highest", "Sundays", "Secretary", "Manager", "Matron",
            "Principal", "Rev", "Dr", "Mr", "Messrs", "Depôt",
            "Depot", "Residence", "Telegraph", "Successors",
            "Successor", "Proprietors", "Proprietor", "Publishers", "Shippers", "Dealers",
            "Importer", "Maker", "Manufacturer", "Patentee", "Inventors", "Awards", 
            "Samples", "Terms", "Prices", "Trade", "Registered", "Patent",
            "Address", "Apply", "Particulars", "No", "Nos", "Upper", "Lower", "Great", "Little",
            "Old", "New", "North", "South", "East", "West", "St", "High"}
NAME_START_RE = re.compile(
    r"^[*†‡§¶•]*\s?[\"'‘“]?(?:[a-z](?=[A-Z][a-z]))?(?:(?:van|von|de|du|le|la|da|der|den|ten)\s+)*"
    r"(?P<w>[A-Z][\w'’.-]*?)[\"'’”]?(?P<sep>\.?,|'s\b|\s)\s*"
    r"(?P<n>&|\(|—|–|[A-Z][\w'’.-]*[,;\s(]|(?:jun|sen)\.|(?:of|for|and|de|van|von|der|du|le|la)"
    r"(?:\s+the)?\s+[A-Z]|\d+[A-Za-z]?[\s,])?")


def looks_like_name(text, strict=True):
    """Does the text open like an entry: 'Surname Forename', 'X & Co.', 'Abbey, Abbey & Co.'?"""
    mk = MARKS_RE.match(text)
    if mk:
        text = text[mk.end():]
    m = NAME_START_RE.match(text)
    if not m:
        return False
    w = m.group("w").strip(".")
    if w in NOT_NAME:
        # Street-like first words still open firm names when a firm ending follows.
        if w in ("New", "Old", "North", "South", "East", "West", "Great", "Little", "Upper",
                 "Lower", "St", "High", "Trade", "Patent", "Registered", "Export",
                 "Wholesale", "All"):
            if not strict:
                return True
            head = text[:70]
            return bool(re.search(r"\b(?:Co\.|Lim\b|Limited|Ltd|Company|Association|Society|"
                                  r"Bank|Railway|Syndicate|Corporation)", head))
        return False
    if m.group("sep").endswith(","):
        return True
    return m.group("n") is not None


STRONG_RE = re.compile(r"(?<=[\s.])(" + DC + r")([.;]?)\s+(?=(?:[*†‡§¶•|$+]\s?)*[\"'‘“]?[A-Za-z])")
MARK_CUT_RE = re.compile(r"(?<=[\w.)])\s+(?=(?:(?:[†‡§¶|]\s?)+(?:\*\s?)*|(?:\*\s?)+(?:[†‡§¶|]\s?)+|"
                         r"\*{1,3}(?=[A-Z][a-z]))[\"'‘]?[A-Z])")
WEAK_RE = re.compile(r"(?<=[a-z.)'’])\s+(?=[\"'‘“]?[A-Z][a-z])")


def split_run(text):
    """Split an OCR line that holds several entries ('… 11 Abchurch lane E C. City of
    Baltimore United Breweries Lim. …') into one piece per entry.

    Cuts: after a postal district when the next words open like a name; before the heading
    marks († ‡ § *); and, in lines already cut into three or more pieces, before a name whose
    first word sorts between its neighbours' (entries without a district: 'Dudley Passenger
    Frank, 66 …').
    """
    cuts = set()
    last = 0
    semis = []  # '…E C; Clarke & Cashmore, 6A, …': cuts only when the whole line runs so
    for m in STRONG_RE.finditer(text):
        nxt = text[m.end():]
        sofar = text[last:m.start()]
        code = re.sub(r"\s", "", m.group(1))
        marked = nxt[:1] in MARKS and nxt[:1] != "|"
        if not marked and not looks_like_name(nxt):
            continue
        prev_tok = sofar.split()[-1] if sofar.split() else ""
        if prev_tok in ("&", "and") or prev_tok.endswith(("(", "-")):
            continue
        if len(code) == 1 or not m.group(1).isupper():
            # A lone letter may be an initial: "Pocock Charles W. Stock Exchange E C".
            if re.fullmatch(r"\(?[A-Z]\.", prev_tok) or not re.search(r"[,\d]", sofar):
                continue
            if re.match(r"[A-Z]\.\s", nxt) or re.match(r"(?:&|and)\s", nxt):
                continue
        if sofar.count("(") > sofar.count(")"):
            continue
        if m.group(2) == ";":
            semis.append((m.end(), name_key(nxt)[:3]))
            continue
        cuts.add(m.end())
        last = m.end()
    ordered = sum(a[1] <= b[1] for a, b in zip(semis, semis[1:]))
    if len(semis) >= 3 and ordered >= 0.8 * (len(semis) - 1):
        cuts.update(c for c, _ in semis)
    for m in MARK_CUT_RE.finditer(text):
        before = text[:m.start()]
        if re.search(r"(?:thus|marked|and|&|or)\s*$", before, re.I):
            continue
        cuts.add(m.end())
    pieces = _cut(text, cuts)
    if len(pieces) >= 3:
        keys = [name_key(p) for p in pieces]
        more = set()
        pos = 0
        for i, p in enumerate(pieces):
            lo = keys[i][:3]
            hi = keys[i + 1][:3] if i + 1 < len(pieces) else ""
            if lo and (hi or i + 1 == len(pieces)):
                for m in WEAK_RE.finditer(p):
                    cand = p[m.end():]
                    k = name_key(cand)[:3]
                    if len(k) < 3 or k < lo or (hi and k > hi) or k[0] != lo[0] and \
                            (not hi or k[0] != hi[0]):
                        continue
                    before = p[:m.start()]
                    if re.search(r"(?:[,&(]|\band|\bSt\.|\bGt\.|\bMrs\.|\bMiss|\bDr\.|\bRev\.|"
                                 r"\bMessrs\.|\bthe|\bof|\bto|\bat|\bfor|\blate|\bagents?|\bsec\.|"
                                 r"\bmanager|\bby)\s*$", before):
                        continue
                    if before.count("(") > before.count(")") or len(before) < 12:
                        continue
                    if not looks_like_name(cand) or not re.search(r"[,\d]", before):
                        continue
                    if not re.search(r"\d|,\s", cand[:80]):
                        continue
                    more.add(pos + m.end())
                    lo = k
            pos = text.index(p, pos) + len(p)
        if more:
            pieces = _cut(text, cuts | more)
    return pieces


def _cut(text, cuts):
    out, last = [], 0
    for c in sorted(cuts):
        piece = text[last:c].strip()
        if piece:
            out.append(piece)
        last = c
    if text[last:].strip():
        out.append(text[last:].strip())
    return out


def norm_district(code):
    code = re.sub(r"[\s.]", "", code)
    return {"EC": "E.C.", "WC": "W.C.", "NW": "N.W.", "NE": "N.E.", "SE": "S.E.",
            "SW": "S.W."}.get(code, code + ".")


# A district code after an address word: "… grove W & 147 to 159 Queen's road SW".
ANY_DISTRICT_RE = re.compile(r"(?<=[a-z.'’)])\s(" + DC + r")\b(?=\.?\s*(?:$|[&;,(—–]|and\b|[a-z]))")
PERSON_ABBREV_RE = re.compile(
    r"^([A-Z][\w'’-]+(?:\s+(?:[A-Z]\.|[A-Z][a-z]{1,5}\.|[A-Z][a-z]+(?=\s+[A-Z][a-z]{0,5}\.)))*"
    r"\s+(?:[A-Z]\.|[A-Z][a-z]{1,5}\.))\s+(?=[A-Z0-9])")


def firm_end(head):
    """End of the firm name inside `head` when words follow it ('Combe & Co. Lim. | Castle
    street'), else None. Never cuts before '&' or inside brackets."""
    for m in FIRM_END_RE.finditer(head):
        before, after = head[:m.end()], head[m.end():]
        if before.count("(") > before.count(")"):
            continue
        rest = after.lstrip(" .")
        if not rest.strip(" ,"):
            return None
        if re.match(r"(?:&|and\b|,\s*(?:&|[A-Z][\w'’-]+\s+&|Sons?\b|Lim|Ltd)|Lim|Ltd|Co\b)", rest):
            continue
        return m.end() + (1 if after.startswith(".") else 0)
    return None


def split_entry(text, ditto_name=""):
    """Return (marks, name, detail, address, district, all_districts, telegraph, method).

    `detail` is what stands between the name and the address: '(J. H. Hays, sec.)',
    'non-intoxicating beer'."""
    marks = ""
    mm = MARKS_RE.match(text)
    if mm:
        marks, text = mm.group(1).replace(" ", ""), text[mm.end():]
    ditto = re.match(r"^[—–-]+\s+", text)
    if ditto:
        text = text[ditto.end():]
    rest, tele = text, ""
    tm = TELE_RE.search(rest)
    if tm:
        tele, rest = tm.group(1).strip(), rest[:tm.start()]
    rest = re.sub(r"[.\s]+See\s+adv[a-z]*\.?(?:\s+facing.*)?\s*$", "", rest)
    district = ""
    # The district closes the first address; later clauses (";" factory, works) follow it.
    first, more = rest, ""
    for sm in re.finditer(";", rest):
        if rest.count("(", 0, sm.start()) <= rest.count(")", 0, sm.start()):
            first, more = rest[:sm.start()], rest[sm.end():]
            break
    first = first.rstrip(" .") if re.search(r"\s" + DC + r"\.\s*$", first) else first
    dm = DISTRICT_END_RE.search(first)
    if dm:
        district = norm_district(dm.group(1))
        first = first[:dm.start()]
    seen = []
    for m in ANY_DISTRICT_RE.finditer(rest):
        code = norm_district(m.group(1))
        if code not in seen:
            seen.append(code)
    if not district and seen:
        district = seen[0]  # no district closes the first clause: take the first printed
    more = more.strip()
    head, address, how = first, "", "no_address"
    found = [(am.start(), am, method) for am, method in (
        (ADDR_START_RE.search(first, 3), "number"),
        (ADDR_AFTER_ABBREV_RE.search(first, 3), "number_after_abbrev")) if am]
    if not found:
        am = NAME_NUM_RE.search(first, 3)
        found = [(am.start(), am, "number_no_comma")] if am else []
    if found:
        _, am, how = min(found, key=lambda x: x[0])
        head = first[:am.start()]
        address = first[am.end():] if how != "number_no_comma" else first[am.start():]
    else:
        if ", " in first:
            head, address = first.split(", ", 1)
            how = "first_comma"
            # Partnership names carry commas: "Knechtli, Son & Co. Manchester house".
            fm = FIRM_END_RE.search(address[:45])
            if fm and re.fullmatch(r"(?:[A-Z][\w'’.-]*,?\s+)*(?:&\s*)?", address[:fm.start()]) \
                    and not FIRM_END_RE.search(head):
                head, address = head + ", " + address[:fm.end()], address[fm.end():]
    head, address, detail = head.strip(" ,"), address.strip(" ,"), ""
    cut = firm_end(head)
    if cut:
        name, extra = head[:cut].strip(" ,"), head[cut:].strip(" ,")
        if how.startswith("number"):
            detail = extra
        else:
            address = extra + (", " + address if address else "")
            how = "firm_ending"
    else:
        name = head
        pm = PERSON_ABBREV_RE.match(head) if how == "no_address" else None
        if pm:
            name, address, how = pm.group(1), head[pm.end():], "after_abbrev"
    # A bracket closing the name is detail: "Jones Orlando & Co. Lim. (rice)".
    bm = re.search(r"\s*(\((?!The\)|the\))[^()]*\))$", name)
    if bm and bm.start() > 2:
        detail = (bm.group(1) + " " + detail).strip()
        name = name[:bm.start()]
    if ditto and ditto_name:
        name = ditto_name + ", " + name
        how = "ditto_" + how
    if more:
        address = address + "; " + more if address else more
    return marks, name.strip(" ,"), detail, address.strip(" ,"), district, " ".join(seen), tele, how


def lines_of(content):
    """Yield (text, bold) per OCR line of a block."""
    content = re.sub(r"</?(?:h\d|p)[^>]*>", "\n", content)
    for raw in re.split(r"<br\s*/?>|\n", content):
        raw = raw.strip()
        plain = html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()
        if plain:
            yield plain, raw.startswith("<b>")


INLINE_HEAD_RE = re.compile(
    r"^([A-Z][A-Z &,.'’()/—–-]{3,}?(?:&c\.)?(?:\s*[-—–]+\s*con(?:tinued?|td?)?)?\.)\s+"
    r"(?=[*†‡§¶]*[A-Z][a-z])")


def caps_line(text):
    """All-caps line without figures (a heading or part of one)."""
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 3 and not re.search(r"\d", text) and \
        sum(c.islower() for c in letters) <= (1 if len(letters) >= 12 else 0)


def read_lines(files, first_page):
    """Read every text line with its page and block; long run-together lines are cut into
    entries by split_run. Returns (lines, pages)."""
    out, pages = [], set()
    for f in files:
        piece = os.path.basename(os.path.dirname(os.path.dirname(f)))
        for line in open(f, encoding="utf-8"):
            page = json.loads(line)
            if page["pdf_page"] < first_page:
                continue
            pages.add(page["pdf_page"])
            printed = ""
            for b in page["blocks"]:
                if b["label"] in ("Page-Header", "Page-Footer"):
                    t = html.unescape(re.sub(r"<[^>]+>", "", b["content"])).strip()
                    if t.isdigit():
                        printed = t
            page_lines = []
            blocks = page["blocks"]
            for bi, b in enumerate(blocks):
                if b["label"] in ("Page-Header", "Page-Footer", "Image", "Caption"):
                    continue
                by_image = any(0 <= j < len(blocks) and blocks[j]["label"] == "Image"
                               for j in (bi - 1, bi + 1))
                raw = []
                for text, bold in lines_of(b["content"]):
                    # A heading wrapped over two lines: "SURGEONS' CONSULTING ROOM" /
                    # "FURNISHERS.", "MILK MANUFACTURERS" / "(CONDENSED)."
                    if raw and caps_line(raw[-1][0]) and not raw[-1][0].endswith(".") and \
                            caps_line(text) and len(raw[-1][0]) + len(text) < 110:
                        a = raw[-1][0]
                        raw[-1] = ((a[:-1] if a.endswith("-") and not a.endswith(" -") else a + " ")
                                   + text, raw[-1][1])
                        continue
                    if re.match(r"^[A-Z][a-z]+(?: & [A-Z][a-z]+)?[—–][A-Z(]", text):
                        for part in SUBHEAD_SPLIT_RE.split(text):
                            raw.append((part, bold))
                        continue
                    raw.append((text, bold))
                lens = sorted(len(t) for t, _ in raw)
                width = lens[int(len(lens) * 0.9)] if len(lens) >= 6 else 0
                for text, bold in raw:
                    head = dict(piece=piece, pdf_page=page["pdf_page"], printed=printed, block=bi,
                                label=b["label"], bold=bold, width=width, by_image=by_image,
                                heading=None, forced=False, rawlen=len(text))
                    hm = INLINE_HEAD_RE.match(text)
                    if hm and len(text) > 80 and heading_of(hm.group(1)):
                        page_lines.append(dict(head, text=hm.group(1), rawlen=0))
                        text = text[hm.end():]
                    if text.startswith(("Marked thus", "Those marked")) or heading_of(text):
                        page_lines.append(dict(head, text=text))
                        continue
                    for i, piece_text in enumerate(split_run(text)):
                        page_lines.append(dict(head, text=piece_text, forced=i > 0,
                                               run=i > 0 or None))
                    if page_lines and page_lines[-1].get("run"):
                        page_lines[-1]["rawlen"] = 0  # the last piece of a run is a whole entry
            # A listing page carries many postal districts; front matter and full-page
            # advertisements carry almost none.
            codes = sum(len(re.findall(r"\s" + DC + r"\b", l["text"])) for l in page_lines)
            for l in page_lines:
                l["page_codes"] = codes
            out.extend(page_lines)
    return out, pages


def mark_headings(lines, stats):
    """Decide which all-caps lines are trade headings.

    Trades run A to Z, so the true headings are the longest run of candidates whose first
    three letters never go backwards. A candidate outside that run is display type in an
    advertisement ('TRADE MARK'), a society's name or a qualifier of the trade above it.
    """
    cands = []
    for i, l in enumerate(lines):
        h = heading_of(l["text"])
        if h and not l["forced"]:
            l["heading"] = h
            if not QUALIFIER_RE.match(h[0]):
                cands.append(i)
    keys = [re.sub(r"[^A-Z]", "", lines[i]["heading"][0].upper())[:3] for i in cands]
    tails, tail_keys, prev = [], [], [-1] * len(cands)
    for n, k in enumerate(keys):
        j = bisect.bisect_right(tail_keys, k)
        if j == len(tails):
            tails.append(n)
            tail_keys.append(k)
        else:
            tails[j] = n
            tail_keys[j] = k
        prev[n] = tails[j - 1] if j else -1
    keep = set()
    n = tails[-1] if tails else -1
    while n != -1:
        keep.add(cands[n])
        n = prev[n]
    for i in cands:
        lines[i]["in_sequence"] = i in keep
        stats["heading_in_sequence" if i in keep else "heading_out_of_sequence"] += 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ocr", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--first-page", type=int, default=1)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.ocr, a.prefix + "_p*", "*", "*_layout.jsonl")))
    if not files:
        sys.exit("no layout files under " + a.ocr)
    stats = Counter()
    lines, pages = read_lines(files, a.first_page)
    mark_headings(lines, stats)
    rows = []
    trade = trade_note = sub_trade = display = ""
    since_heading = 0
    cur = None
    started = False  # the first listing page has been reached
    open_note = False  # a 'See also' note still running on
    sign = ""  # the name a "— " ditto line repeats (public houses of one sign)

    def flush():
        nonlocal cur
        if not cur:
            return
        l = cur["line"]
        nonlocal sign
        marks, name, detail, address, district, every, tele, how = split_entry(cur["text"], sign)
        if not how.startswith("ditto_"):
            sign = name.split(",")[0]
        flag = entry_flag(cur, name, address, every, started, trade)
        stats["entry"] += 1
        stats["split_" + how] += 1
        if flag:
            stats["flag_" + flag] += 1
        rows.append({"piece": l["piece"], "pdf_page": l["pdf_page"],
                     "printed_page": l["printed"], "block": l["block"], "trade": trade,
                     "sub_trade": sub_trade,
                     "trade_note": trade_note, "marks": marks, "name": name,
                     "detail": detail, "address": address, "district": district, "all_districts": every,
                     "telegraph": tele,
                     "split": how, "boundary": cur["why"], "flag": flag,
                     "entry_text": cur["text"]})
        cur = None

    last_page = None
    for l in lines:
        text = l["text"]
        stats["lines"] += 1
        if l["pdf_page"] != last_page:
            last_page = l["pdf_page"]
            if l["page_codes"] >= LISTING_PAGE_CODES:
                started = True
        if l.get("run"):
            stats["run_piece"] += 1
        if l["heading"] and not l["forced"]:
            new, note = l["heading"]
            if l.get("in_sequence") is False and (
                    l["by_image"] or DISPLAY_RE.search(new) or
                    not (l["bold"] or l["label"] in ("Section-Header", "List-Group", "Table"))):
                stats["heading_as_text"] += 1  # display type in an advertisement: read as text
            else:
                flush()
                if QUALIFIER_RE.match(new) and new != trade and stats["trades"]:
                    # A qualifier, not a new trade: "Agents—Navy." ... "FOR ROYAL MARINES."
                    # Printed straight after the heading it continues it; after entries
                    # it opens a sub-group of the same trade.
                    if since_heading == 0:
                        sub_trade = (sub_trade + " " if sub_trade else "") + new.lower()
                    else:
                        sub_trade = new.lower()
                    stats["heading_qualifier"] += 1
                elif l.get("in_sequence") is False:
                    # Out of alphabetical run: a sub-group ('MEMBERS OF THE STOCK EXCHANGE')
                    # or an advertisement's display line. Keep the trade, note the line.
                    sub_trade = new
                    stats["heading_as_sub_trade"] += 1
                elif new.upper() != trade:
                    trade, trade_note, sub_trade = new.upper(), note, ""
                    stats["trades"] += 1
                elif note and note not in trade_note:
                    trade_note = (trade_note + "; " if trade_note else "") + note
                since_heading = 0
                continue
        if open_note and not l["forced"] and not looks_like_name(text) and len(text) < 90 \
                and not re.search(r"\d", text):
            # A 'See also …' list wrapped onto further lines.
            trade_note += " " + text
            open_note = not text.rstrip().endswith(".")
            continue
        open_note = False
        note = ""
        sub = SUBHEAD_RE.match(text)
        ss = SUBHEAD_SEE_RE.match(text)
        if ss:
            sub, note = SUBHEAD_RE.match(ss.group(1)), ss.group(2).strip(" .")
        if sub and trade and not l["forced"] and main_word(trade) == main_word(sub.group(1)) \
                and (l["rawlen"] < 100 or ss):
            # "Agents—Paper.", "Carvers—Ship. See Ship Carvers.": a trade heading in mixed case.
            flush()
            if re.search(r"[—–-]", text[:len(sub.group(1)) + 3]):
                trade = (ss.group(1) if ss else text).strip(" .").upper()
                trade_note, sub_trade = note, ""
                stats["trades_mixed_case"] += 1
            else:
                sub_trade = sub.group(2).strip(" .")
                stats["sub_trades"] += 1
            since_heading = 0
            continue
        if SEE_ADVERT_RE.match(text) and cur:
            cur["text"] += " " + text
            continue
        sm = SEE_RE.match(text)
        if sm and (cur is None or COMPLETE_RE.search(cur["text"])):
            flush()
            trade_note = (trade_note + "; " if trade_note else "") + text
            open_note = not text.rstrip().endswith(".")
            since_heading += 1
            stats["see_also"] += 1
            continue
        if text.startswith("Marked thus") or text.startswith("Those marked"):
            flush()
            trade_note = (trade_note + "; " if trade_note else "") + text
            continue
        why = starts_new(cur, l)
        if why:
            flush()
            cur = {"text": text, "line": l, "last": l, "why": why}
            stats["new_" + why] += 1
            since_heading += 1
        else:
            t = cur["text"]
            cur["text"] = t[:-1] + text if t.endswith("-") and not t.endswith(" -") \
                else t + " " + text
            cur["last"] = l
    flush()
    flag_out_of_order(rows, stats)
    for i, r in enumerate(rows, 1):
        r["row_id"] = "%s_%06d" % (a.prefix, i)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    cols = ["row_id"] + [k for k in rows[0] if k != "row_id"]
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{len(files)} pieces, {len(pages)} pages, {len(rows)} rows -> {a.out}")
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")


LISTING_PAGE_CODES = 20
DISPLAY_RE = re.compile(r"\b(?:TRADE|MARKS?|BRAND|REGISTERED|REGD|PATENT)\b")
OPEN_END_RE = re.compile(r"(?:[,;:&(]|\band|(?<!\b1[5-8]\d)\d|\bSt\.|\bGt\.|\bthe|\bof|\bto|\bfor|\bat|"
                         r"\bby|\bagents?|\bmanager|\bsec\.|\bproprietors?|\bMr\.|\bMrs\.|\bMiss|"
                         r"\bMessrs\.|\bDr\.|\bRev\.|-)\s*$")


def starts_new(cur, l):
    """Why this line opens a new entry ('' when it runs on from the entry before)."""
    text = l["text"]
    if cur is None:
        return "first"
    if l["forced"]:
        return "run_piece"
    if cur["line"]["pdf_page"] != l["pdf_page"] and cur["line"]["page_codes"] < LISTING_PAGE_CODES \
            <= l["page_codes"]:
        return "page"
    if re.match(r"^(?:[†‡§¶|]\s?)+[\"'‘]?[A-Za-z]", text) or \
            re.match(r"^(?:\*\s?)+(?:[†‡§¶|]\s?)*[A-Z][a-z]", text):
        return "marks"
    if re.match(r"^[—–]\s+[A-Z]", text) and re.search(r"\d", text):
        return "ditto"
    prev = cur["text"]
    if re.match(r"^(?:[EW]\s?C|N\s?[WE]|S\s?[EW]|[ENSW])\.?(?:\s*[&;,(]|\s*$)", text):
        return ""  # a district code carried to the next line: "… 425 Strand / WC & 56 …"
    if COMPLETE_RE.search(prev) and re.match(r"^[*†‡§¶'‘’\"]*\s*[A-Z]", text):
        return "complete"
    if cur["last"].get("run") and cur["last"]["rawlen"] == 0 and re.match(r"^[\"'‘]?[A-Z]", text) \
            and not OPEN_END_RE.search(prev):
        return "after_run"
    # The entry before has no district at its end (provincial firms, descriptive lines).
    if OPEN_END_RE.search(prev) or prev.count("(") > prev.count(")"):
        return ""
    if not looks_like_name(text) or not re.search(r"\d|,\s", text):
        return ""
    k, k0 = name_key(text), name_key(prev)
    if not k or not k0:
        return ""
    width, last_len = l["width"], cur["last"]["rawlen"]
    first_word = len(text.split()[0])
    # A run-on line is only broken when the next word does not fit: a short line before a
    # name-like line ends the entry.
    if width and last_len and width - (last_len + 1 + first_word) >= 8 and k[0] >= k0[0]:
        return "short_line"
    if k[:1] == k0[:1] and k[:3] >= k0[:3]:
        return "alphabetical"
    # A later letter: only a line that is itself a whole entry (name … district).
    if k[:1] > k0[:1] and not re.match(r"^\S+\s+" + DC + r"\b", text) and (
            DISTRICT_END_RE.search(text) or
            ord(k[0]) - ord(k0[0]) <= 3 and re.search(r"[,.]\s\d", text)):
        return "alphabetical_next"
    return ""


def entry_flag(cur, name, address, district, started, trade):
    """'' for a directory entry; otherwise why the row is not one (see flag_out_of_order too)."""
    l = cur["line"]
    text = cur["text"]
    if not started or not trade:
        return "front_matter"
    if l["page_codes"] < LISTING_PAGE_CODES:
        return "advert_page"
    if district:
        return ""
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return "no_text"
    caps = sum(c.isupper() for c in letters) / len(letters)
    if caps > 0.7 and len(letters) > 5 and not re.search(r"\d", text):
        return "advert_display"
    if not looks_like_name(re.sub(r"^[—–]\s+", "", text), strict=False):
        return "advert_text"
    return ""


def flag_out_of_order(rows, stats):
    """Advertisement copy that opens like a name ('Home & Continental Removals …'): a row
    with no district and no figure whose first word does not sort between the entries
    before and after it in the same trade."""
    listed = [i for i, r in enumerate(rows) if r["district"] and not r["flag"]]
    pos = 0
    for i, r in enumerate(rows):
        while pos < len(listed) and listed[pos] < i:
            pos += 1
        if r["flag"] or r["all_districts"] or re.search(r"\d", r["entry_text"]):
            continue
        before = rows[listed[pos - 1]] if pos else None
        after = rows[listed[pos]] if pos < len(listed) else None
        k = name_key(r["entry_text"])[:1]
        kb = name_key(before["entry_text"])[:1] if before and before["trade"] == r["trade"] else ""
        ka = name_key(after["entry_text"])[:1] if after and after["trade"] == r["trade"] else ""
        if k and (kb or ka) and not ((kb or "A") <= k <= (ka or "Z")):
            r["flag"] = "out_of_order"
            stats["flag_out_of_order"] += 1


if __name__ == "__main__":
    main()
