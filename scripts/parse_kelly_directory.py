#!/usr/bin/env python3
"""Parse Chandra OCR of Kelly's county and suburban directories into one row per entry.

Covers Kelly's Directory of Essex (1894) and Kelly's London Suburban Directory, Northern
Suburbs (1896). Unlike the Post Office London Directory these entries close on a place
name ("…, High street, Barking"), often with no postal district, so an entry's end is
found from the printed order instead:

  * lists (court, commercial, trades, and the resident and commercial lists of each
    place) run in surname order under each heading, so a line whose first word sorts
    before the entry above it, opens in lower case, or follows a line left open
    (ending in a comma, '&', a figure, 'Great', …) carries that entry on;
  * street lists (the suburban places) run in house order under a street heading;
    a line carries an entry on when it opens in lower case or with a bracket, or the
    line above was left open;
  * a page set as an HTML table holds one whole entry per cell; cells are read down
    each printed column.

Sections are given by PDF page range, e.g.
  --sections places:18-411 court:412-472 trades:473-611
Kinds: places (place-by-place lists, prose skipped), streets (place-by-place street
lists, with the place's own resident/commercial lists where printed), court,
commercial, trades.

Each row keeps the entry as printed (`entry_text`) with page and block, so every
split can be checked against the scan. Nothing is dropped: front matter, notices
and prose are written with a `flag`.

Usage:
  python3 scripts/parse_kelly_directory.py \
      --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
      --prefix kellys_essex_1894 --source kellys_essex_1894 \
      --sections places:18-411 court:412-472 trades:473-611 \
      --out /home/jic823/oe_sources/london_directories/parsed/kellys_essex_1894.tsv
"""
import argparse
import csv
import glob
import html
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_po_directory_street import (  # noqa: E402
    CROSS_RE, FIRM_END_RE, HOUSE_RE, SIDE_RE, STREET_TYPE_RE, abbrev_cut, split_house_run,
    split_name_trade, street_key)

FIELDS = ["row_id", "source", "section", "piece", "pdf_page", "printed_page", "block",
          "place", "heading", "sub_heading", "street", "street_key", "side", "terrace",
          "after_cross_street", "kind", "house_no", "name", "trade", "address", "locality",
          "postal", "entry_text", "flag", "method"]

# Words a printed line may end on when the entry runs on to the next line.
OPEN_END_RE = re.compile(
    r"(?:[,;:&(—–-]|\band|\d|\b(?:St|Gt|Lt|Up|Low|Nth|Sth|Mt|Rev|Dr|Messrs|Mrs|Mr|nr|opp)\.|"
    r"\b(?:the|of|to|for|at|by|in|on|near|Great|Little|Upper|Lower|North|South|East|West|New|"
    r"Old|High|St|Saint|King|Queen|Prince|Princes|Church|Market|Mill|Lord|Sir|Bishop's|Bishops)"
    r")\s*$")
POSTAL_END_RE = re.compile(r"[\s,.]+((?:N\s?\.?\s?[WE]|S\s?\.?\s?[EW]|[EW]\s?\.?\s?C|E|N|W|S\.?O)\.?)\s*$",
                           re.I)
CONT_TAIL_RE = re.compile(r"\s*[-—–]+\s*con(?:tinued?|t?['’]?d|t)?\.?\s*$", re.I)
LIST_HEAD_RE = re.compile(r"^(PRIVATE\s+RESIDENTS|COMMERCIAL|COURT\s+DIRECTORY)\.?\s*(?:[-—–]+\s*con\S*)?$",
                          re.I)
COUNTY_NOTE_RE = re.compile(r"\((?:Middlesex|Herts|Essex|Kent|Surrey|Bucks)[^)]{0,10}\)", re.I)
# A place heading and its county note on one line: "FINCHLEY. (Middlesex 7 N.)".
PLACE_WITH_NOTE_RE = re.compile(r"^([A-Z][A-Z .&'’-]{2,40}?)[.,]?\s*(?:\(?(?:Near|See)\b[^()]*)?"
                                r"\((?:Middlesex|Herts|Essex|Kent|Surrey|Bucks)[^)]{0,10}\)\.?$")
# The line under a place heading: its county, or where it lies ("Near Dagenham").
PLACE_NOTE_RE = re.compile(r"^\W*(?:Near|Between|See)\b|\((?:Middlesex|Herts|Essex|Kent|Surrey|Bucks)[^)]{0,10}\)")
# Bold notices in a street list that are neither entries nor terraces.
NOTICE_RE = re.compile(r"\b(?:LETTER\s+BOX|POST\s+OFFICE|FIRE\s+ALARM|STATION|CHURCH|CHAPEL|SCHOOLS?|"
                       r"HALL|HOSPITAL|INSTITUTE|CEMETERY|WORKHOUSE|ASYLUM|INFIRMARY)\b")
# The place an address ends on, after a street word: "9 Salisbury rd. Wood Grn".
PLACE_AFTER_STREET_RE = re.compile(
    r"\b(?:rd|st|la|ter|pl|gro|sq|av|avenue|road|street|lane|terrace|place|grove|square|hill|"
    r"green|park|row|walk|gardens|villas|cottages|crescent|vale|common)\.?,?\s+(?=[A-Z][a-z])")
MARK_CUT_RE = re.compile(r"(?<=[a-z.])\s+(?=[†‡§¶]\s?[A-Z][a-z'’]+[\s,])")
NOTICE_TEXT_RE = re.compile(r"average attendance|\bbuilt in \d|\bCarriers? to\b|\bLetters (?:through|arrive)|"
                            r"\bAssistant Overseer|\bParish Clerk|\bWall Letter Box|\bPillar Letter Box|"
                            r"\bfor \d+ children")
SEE_ADVERT_RE = re.compile(r"[.,;\s]+(?:[Ss]ee\s+(?:our\s+)?adv\S*|[Ss]ee\s+advert).*$")
# A "....here is X...." cross street set inside a run of houses: cut the run there.
INLINE_CROSS_RE = re.compile(r"\.{2,}\s*here\s+(?:is|are)\s+.+?\.{2,}", re.I)
# "WEST SIDE. 1 Manby Frank 2 …": a side label leading a run.
SIDE_LEAD_RE = re.compile(r"^((?:NORTH|SOUTH|EAST|WEST)(?:[-\s](?:NORTH|SOUTH|EAST|WEST))?)\s+SIDE\.?\s+"
                          r"(?=\S)")
SIDE_ONLY_RE = re.compile(r"^((?:NORTH|SOUTH|EAST|WEST)(?:[-\s](?:NORTH|SOUTH|EAST|WEST))?)\s+SIDE\.?\s*$",
                          re.I)
# "KENCH TERRACE : 16 Hall …": a terrace name leading a run.
TERRACE_LEAD_RE = re.compile(r"^([A-Z][A-Z'’ .&-]{3,40}?)\s*:\s+(?=\S)")
# A street heading the OCR left without bold (about half the Suburban street pages): the
# street name, then "—con.", or a route ("…, Forest road to Lea Bridge road.", "…, 167 Albion
# rd."), and perhaps the first side label.
PLAIN_HEAD_RE = re.compile(
    r"^(?P<st>(?:The\s+)?[A-Z][A-Za-z'’.&\s-]{2,50}?)\s*"
    r"(?:[-—–]+\s*con(?:tinued?|t?['’]?d|t)?\.?"
    r"|(?:,|(?<=\.))\s*(?:from\s+)?[^,]{2,90}?\sto(?:\s[^,]{2,90}?)?\.?"
    r"|(?:,|(?<=\.))\s*(?:continuation|part|off)\s+(?:of\s+)?[^,]{2,60}?\.?"
    r"|(?:,|(?<=\.))\s*\d+[A-Za-z]?\s+[A-Z][^,]{1,60}?\.?"
    r"|(?:,|(?<=\.))\s*[A-Z][^,\d]{2,40}?\.?"
    r"|,)\s*"
    r"(?P<side>(?:NORTH|SOUTH|EAST|WEST)(?:[-\s](?:NORTH|SOUTH|EAST|WEST))?\s+SIDE\.?)?\s*$")
PLAIN_STREET_WORD_RE = re.compile(
    r"\b(?:lanes|avn|aven|ave|pk|grn|bdgs|terr|vils?|bdy|broadway)\b\.?", re.I)
# A bold heading inside a street naming a building, not a street ("Fulham Vestry Yard",
# "St. Andrew's Hall"): Kelly's sets the street word in lower case ("Linver road").
THE_STREETS = {"grove", "green", "mall", "square", "common", "broadway", "avenue", "terrace",
               "parade", "crescent", "butts", "paragon", "vale", "mount", "ridgeway", "embankment",
               "walk", "drive", "village", "hill", "lane", "causeway", "pavement", "promenade",
               "chase", "rise", "row", "place", "highway", "upper", "lower", "limes", "polygon"}


def plain_street_name(st):
    """'Seven Sisters road', 'Green lanes', 'Lothair rd. north', 'The Grove': a street name
    whose street word is set in lower case, as Kelly's prints it ('Pitt John Green' is a name)."""
    words = st.strip(" .").split()
    if not words:
        return False
    if words[0] == "The":  # "The Grove", "The Mall"; not "The Feathers, Saml. Carter"
        return len(words) == 2 and words[1].strip(".").lower() in THE_STREETS
    while len(words) > 1 and words[-1].strip(".").lower() in ("north", "south", "east", "west",
                                                             "upper", "lower", "new", "old"):
        words = words[:-1]
    last = words[-1].strip(".")
    if len(words) < 2 or not last.islower():
        return False
    return bool(STREET_TYPE_RE.match(" ".join(words) + " ") or PLAIN_STREET_WORD_RE.fullmatch(last))


BUILDING_HEAD_RE = re.compile(r"\b(?:Hall|Yard|Rooms?|Works|Mills?|Chapel|Church|Schools?|Institute|"
                              r"Club|Depot|Brewery|Laundry)\.?$")
NOT_PLACE_RE = re.compile(r"\b(?:OFFICIAL|INSTITUTIONS?|SCHOOLS?|CHURCH|RAILWAY|CARRIERS|CONVEYANCE|UNION|"
                          r"COUNCIL|BOARD|COMMITTEE|POST|POLICE|MAGISTRATES|PUBLIC|MILITARY|VOLUNTEERS?|"
                          r"REPRESENTATION|OFFICERS|COURTS?|AUTHORITY|ESTABLISHMENTS|MEMBERS|COUNCILLORS|"
                          r"ALDERMEN|LIEUTENANCY|BRIGADE|INFANTRY|COUNTY|PARLIAMENTARY|STATIONS?|"
                          r"CHAPELS?|CEMETERY|HOSPITALS?|SOCIET(?:Y|IES)|INSPECTORS?|GUARDIANS|SANITARY)\b")
# "Surname Forename(s), trade" or "Surname F., house": an entry with no list heading above it.
UNHEADED_ENTRY_RE = re.compile(r"^[*†‡§¶]?[A-Z][a-z'’-]+(?:\s+(?:[A-Z][a-z]*\.?|&|Mrs\.|Miss|Rev\.))+"
                               r"(?:,\s+[a-z]|\s+[a-z]{3,}\.?(?:\s|$)|,\s+[A-Z][a-z]+\s+(?:farm|hall|house|"
                               r"lodge|cottage|mill|place|villa|green))")
NAME_START_RE = re.compile(r"^(?:[*†‡§¶]\s?)*[\"'‘“]?(?:(?:van|von|de|du|le|la|da|der|den|ten|Mc|Mac|O')\s*)*"
                           r"[A-Z][\w'’-]*")


def plain_of(raw):
    return html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()


def lines_of(content):
    """(text, bold, italic) per printed line of a block that is not a table."""
    content = re.sub(r"</?(?:h\d)[^>]*>", "\n", content)
    out = []
    for raw in re.split(r"<br\s*/?>|</p>|<p[^>]*>|\n", content):
        raw = raw.strip()
        plain = plain_of(raw)
        if not plain or not re.search(r"[A-Za-z0-9]", plain):
            continue
        bolds = "".join(re.findall(r"<b>(.*?)</b>", raw))
        bold = raw.startswith("<b>") and len(plain_of(bolds)) >= 0.6 * len(plain)
        lead = re.match(r"^<b>(.*?)</b>", raw)
        out.append((plain, bold, raw.startswith("<i>"), plain_of(lead.group(1)) if lead else ""))
    return out


def table_cells(content):
    """Cells of a table read down each printed column: [(text, is_head)]."""
    rows = []
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", content, re.S):
        cells = []
        for tag, attrs, inner in re.findall(r"<(t[hd])([^>]*)>(.*?)</t[hd]>", tr, re.S):
            span = re.search(r'colspan="(\d+)"', attrs)
            text = plain_of(re.sub(r"<br\s*/?>", " ", inner))
            text = re.sub(r"\s+", " ", text)
            for k in range(int(span.group(1)) if span else 1):
                cells.append((text if k == 0 else "", tag == "th"))
        rows.append(cells)
    if not rows:
        return []
    width = max(len(r) for r in rows)
    out = []
    for c in range(width):
        for r in rows:
            if c < len(r) and r[c][0]:
                out.append(r[c])
    return out


def sort_key(text):
    """First word of an entry as it sorts in a Kelly list ('Mc' as 'Mac', 'St.' as 'Saint')."""
    t = re.sub(r"^[*†‡§¶\"'‘“(\s]+", "", text)
    m = re.match(r"([A-Za-z'’-]+)", t)
    if not m:
        return ""
    w = m.group(1).lower().replace("’", "'").replace("'", "")
    if w.startswith("mc"):
        w = "mac" + w[2:]
    if w in ("st", "saint") and t[m.end():m.end() + 1] == ".":
        w = "saint"
    return w


def is_caps(text):
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 3 and not re.search(r"\d", text) and \
        sum(c.islower() for c in letters) <= (1 if len(letters) >= 12 else 0)


def clean_head(text):
    return CONT_TAIL_RE.sub("", COUNTY_NOTE_RE.sub("", text)).strip(" .:—–-")


def page_meta(blocks):
    """(printed page number, place in the running header) from a page's header blocks."""
    printed, place = "", ""
    for b in blocks:
        if b["label"] != "Page-Header":
            continue
        t = plain_of(re.sub(r"<br\s*/?>|</?p>", " ", b.get("content") or ""))
        m = re.search(r"\b(\d{1,4})\b", t)
        if m and not printed:
            printed = m.group(1)
        word = re.sub(r"\b\d{1,4}\b", "", t)
        word = re.sub(r"\[?(?:KELLY'?S|NORTHERN|SUBURBS|DIRECTORY|ESSEX|COMMERCIAL|TRADES|COURT)\.?\]?",
                      "", word, flags=re.I).strip(" .[]|")
        if word and len(word) > 3 and is_caps(word):
            place = clean_head(word)
    return printed, place


def postal_of(text):
    m = POSTAL_END_RE.search(text)
    if not m:
        return text, ""
    code = re.sub(r"[\s.]", "", m.group(1)).upper()
    # A lone capital after a full word is a postal district only in the suburbs (E, N, W).
    return text[:m.start()].strip(" ,."), code


def split_tail(rest):
    """Return (address, locality, postal) from what follows the name and trade."""
    rest = SEE_ADVERT_RE.sub("", rest)
    rest, postal = postal_of(rest.strip(" ,."))
    if ", " in rest:
        head, loc = rest.rsplit(", ", 1)
        if re.match(r"^\d", loc) or not re.match(r"^[A-Z]", loc):
            return rest, "", postal
        return rest, loc.strip(" ."), postal
    m = None
    for m in PLACE_AFTER_STREET_RE.finditer(rest):
        pass
    if m:
        return rest, rest[m.end():].strip(" ."), postal
    if not re.search(r"\d", rest) and re.match(r"^[A-Z]", rest):
        return rest, rest.strip(" ."), postal
    return rest, "", postal


ADDR_WORD_RE = re.compile(
    r"\b(?:st|street|rd|road|la|lane|pl|place|ter|terrace|sq|square|gro|grove|av|avenue|hill|green|"
    r"grn|park|row|walk|gardens|villas?|vil|cottages?|cot|cres|crescent|vale|common|frm|farm|ho|"
    r"house|hall|lodge|mill|mills|works|wharf|end|heath|broadway|parade|bridge|cross)\b\.?", re.I)


def addr_after_abbrev(t):
    """Where an address starts after a name closing on an abbreviation, with no comma:
    'Broughton J. | High st. Wanstead', 'Cox Mrs. | The Ferns, Westbury road'."""
    head = t.split(", ", 1)[0]
    for m in re.finditer(r"(?<=[A-Za-z]\.)\s+(?=[A-Z][a-z'’]+)", head):
        before, after = head[:m.start()], head[m.end():]
        if len(before.split()) < 2 and not re.match(r"^[A-Z][\w'’-]+\s+(?:Mrs|Miss|Mr|Rev|Dr)\.", before):
            continue
        if after.startswith("The ") or ADDR_WORD_RE.search(after) or re.search(r"\d", after):
            return m.end()
        if ", " not in t and re.fullmatch(r"[A-Z][a-z'’-]+(?:[\s-][A-Z][a-z'’-]+)?\.?", after):
            return m.end()  # 'Allpress Frederick J. | Edgware': the place alone
    return None


NUM_START_RE = re.compile(r"(?:^|,?\s+)(?=\d+[A-Za-z½]?\b(?:\s*(?:&|,|to)\s*\d+[A-Za-z½]?)*,?\s+[A-Z])")


def split_entry(text, with_trade):
    """Return (name, trade, address, locality, postal, method) for a list entry."""
    t = re.sub(r"\s+", " ", text).strip()
    t = re.sub(r"^(?:[*†‡§¶]\s?)+", "", t)
    if with_trade:
        name, rest, how = split_name_trade(t)
        if how == "firm_ending" and re.search(r"\s(?!and\b|of\b|the\b|de\b|van\b)[a-z]{3,}", name):
            # the firm ending fell inside the trade ("… agent for W. & A. Gilbey, Lim."):
            # the name ends at the first comma or abbreviation before the trade instead
            cut = abbrev_cut(t)
            comma = t.find(", ")
            c = min([x for x in (cut, comma if comma > 0 else None) if x] or [len(t)])
            name, rest, how = t[:c].strip(" ,"), t[c:].strip(" ,"), "firm_ending_in_trade"
        if how == "no_trade":
            return name, "", "", "", "", how
        # the trade runs to the first figure or the first capitalised segment
        segs = [s.strip() for s in rest.split(", ")]
        trade_parts = []
        while segs and (segs[0][:1].islower() or segs[0][:1] in "&(") :
            s = segs.pop(0)
            m = re.search(r"\s(?=\d+[A-Za-z½]?\b)", s)
            if m:  # "grcr. 9 Salisbury rd. Wood Grn"
                trade_parts.append(s[:m.start()])
                segs.insert(0, s[m.end():])
                break
            trade_parts.append(s)
        trade = ", ".join(trade_parts).strip(" ,")
        address, locality, postal = split_tail(", ".join(segs))
        return name, trade, address, locality, postal, how
    # name, address
    cut = abbrev_cut(t)
    ac = addr_after_abbrev(t)
    if ac:
        cut = min(cut, ac) if cut else ac
    m = NUM_START_RE.search(t, 3)
    comma = t.find(", ")
    choices = [c for c in (comma if comma > 0 else None, m.start() if m else None, cut) if c]
    fm = FIRM_END_RE.search(t)
    if fm and fm.end() <= 90 and not re.search(r"\d", t[:fm.start()]):
        # a partnership name runs to its firm ending: "Hilton, Anderson, Brooks & Co. Lim."
        end = fm.end()
        lim = re.match(r"\s*,?\s*Lim(?:ited|\.)?", t[end:])
        if lim:
            end += lim.end()
        choices = [end]
    if not choices:
        return t, "", "", "", "", "name_only"
    c = min(choices)
    name = t[:c].strip(" ,")
    address, locality, postal = split_tail(t[c:].strip(" ,"))
    return name, "", address, locality, postal, "name_address"


# A column the OCR set as one line: cut before "Surname Forename" when the words before
# close an entry (a postal district, or a place name in capitals) and surname order holds.
RUN_NAME_RE = re.compile(
    r"\s(?=(?:[*†‡§¶]\s?)?[A-Z][a-z'’-]+(?:,|\s+(?:&|Mrs\.|Miss|Bros\.|[A-Z]\.|[A-Z][a-z]{0,6}\.|"
    r"[A-Z][a-z'’-]+[\s,])))")
RUN_PREV_OK_RE = re.compile(r"(?:\b(?:N\s?[EW]|S\s?[EW]|[EW]\s?C|[NEWS])|(?<![&\d])\s[A-Z][a-z'’-]{2,}"
                            r"|\b[A-Z][a-z'’-]{2,}\.?\s?[A-Z][a-z'’-]{2,})$")
RUN_HEAD_RE = re.compile(r"\s(?=[A-Z][A-Z &'’,.]{5,}[—–-]+\s*con\S*)")


def split_long_run(text):
    out, last, last_key = [], 0, ""
    for cut in RUN_HEAD_RE.finditer(text):
        pass
    for m in RUN_NAME_RE.finditer(text):
        before = text[last:m.start()]
        if len(before) < 15 or not re.search(r"[\d,]", before):
            continue
        tail = text[:m.start()].rstrip()
        if not RUN_PREV_OK_RE.search(tail) or re.search(r"\b(?:rd|st|la|ter|pl|sq|gro|av|Gt|St|Up|Low|"
                                                       r"Nth|Sth|Ea|We|Mt)\.?$", tail):
            continue
        key = sort_key(text[m.end():])
        first_key = last_key or sort_key(text[last:])
        if not key or first_key and (key < first_key[:len(key)] or
                                     ord(key[0]) - ord(first_key[0]) > 1):
            continue  # surname order: same initial or the next one
        out.append(text[last:m.start()].strip())
        last, last_key = m.end(), key
    out.append(text[last:].strip())
    final = []
    for piece in out:  # a running heading caught inside the run
        final.extend(x.strip() for x in RUN_HEAD_RE.split(piece) if x.strip())
    return final


class Parser:
    def __init__(self, source, sections):
        self.source = source
        self.sections = sections
        self.rows = []
        self.stats = Counter()
        self.place = ""
        self.places_seen = set()
        self.nline = 0
        self.place_cand = None   # (line number, text, head) of a caps line that may be a place

    def section_of(self, page):
        for kind, a, b in self.sections:
            if a <= page <= b:
                return kind
        return None

    # ---- state reset on headings ----
    def reset_list(self):
        self.prev_key = ""
        self.cur = None

    def emit(self, **kw):
        r = {f: "" for f in FIELDS}
        r.update(kw)
        r["source"] = self.source
        self.rows.append(r)
        return r

    def flush(self):
        cur = self.cur
        self.cur = None
        if not cur:
            return
        text = re.sub(r"\s+", " ", cur["text"]).strip()
        with_trade = cur["section"] in ("commercial", "places_commercial", "streets")
        flag = cur.get("flag", "")
        if cur["section"] == "streets":
            hm = HOUSE_RE.match(text)
            house = hm.group(1) if hm else ""
            body = text[hm.end():] if hm else text
            hn = re.search(r"\s*\(([^()]{2,60})\)\s*$", body)
            house_name = hn.group(1) if hn else ""
            body2 = body[:hn.start()] if hn else body
            name, trade, how = split_name_trade(body2)
            self.emit(**cur["meta"], kind="entry", house_no=house, name=name, trade=trade,
                      address=house_name, locality=self.place, entry_text=text, flag=flag,
                      method=how)
            self.stats["street_entry"] += 1
            return
        name, trade, address, locality, postal, how = split_entry(text, with_trade)
        if NOTICE_TEXT_RE.search(text) and not flag:
            flag = "notice"
        if cur["section"].startswith("places_") and not locality:
            locality = self.place
        self.emit(**cur["meta"], kind="entry", name=name, trade=trade, address=address,
                  locality=locality, postal=postal, entry_text=text, flag=flag, method=how)
        self.stats["entry_" + cur["section"]] += 1

    def start(self, section, text, meta, flag=""):
        self.flush()
        self.cur = {"section": section, "text": text, "meta": meta, "flag": flag}

    # ---- line handling ----
    def list_line(self, section, text, meta, cell=False):
        """A line of a surname-ordered list."""
        if len(text) > 160:
            pieces = split_long_run(text)
            if len(pieces) > 1:
                self.stats["run_split"] += 1
                for piece in pieces:
                    self.list_line(section, piece, meta, cell)
                return
        parts = MARK_CUT_RE.split(text)
        if len(parts) > 1:  # "… Chiswick † Allpress Frederick J. Edgware": two entries
            for part in parts:
                if part.strip():
                    self.list_line(section, part.strip(), meta, cell)
            return
        key = sort_key(text)
        cur = self.cur
        if cell:
            self.start(section, text, meta)
            self.prev_key = key or self.prev_key
            return
        if cur is not None and cur["section"] == section:
            prev = cur["text"]
            cont = (not NAME_START_RE.match(text) or text[:1].islower()
                    or OPEN_END_RE.search(prev) or prev.endswith("-")
                    or (key and self.prev_key and key < self.prev_key[:len(key)]
                        and (len(text) < 30 or ", " not in text)))
            if cont:
                joiner = "" if prev.endswith("-") and text[:1].islower() else " "
                cur["text"] = (prev[:-1] if joiner == "" else prev) + joiner + text
                return
            if key and self.prev_key and key < self.prev_key[:len(key)]:
                self.start(section, text, meta, flag="out_of_order")
                self.stats["out_of_order"] += 1
                self.prev_key = key
                return
        self.start(section, text, meta)
        if key:
            self.prev_key = key

    def street_line(self, text, meta):
        cur = self.cur
        if cur is not None and cur["section"] == "streets":
            prev = cur["text"]
            if (text[:1].islower() or text[:1] in "(&" or prev.endswith("-")
                    or re.search(r"(?:[,&(]|\b(?:and|of|the))\s*$", prev)
                    or prev.count("(") > prev.count(")")) and not HOUSE_RE.match(text):
                joiner = "" if prev.endswith("-") and text[:1].islower() else " "
                cur["text"] = (prev[:-1] if joiner == "" else prev) + joiner + text
                return
        for run in split_house_run(text):
            self.start("streets", run, meta)

    # ---- pages ----
    def page(self, piece, d):
        page = d["pdf_page"]
        section = self.section_of(page)
        blocks = d["blocks"]
        printed, head_place = page_meta(blocks)
        if section is None:
            for bi, b in enumerate(blocks):
                if b["label"] in ("Page-Header", "Page-Footer"):
                    continue
                for text, *_ in lines_of(b.get("content") or ""):
                    self.emit(section="", piece=piece, pdf_page=page, printed_page=printed,
                              block=bi, kind="front_matter", entry_text=text, flag="front_matter")
            return
        if section != self.last_section:
            self.flush()
            self.place = self.heading = self.sub_heading = self.street = ""
            self.side = self.terrace = self.cross = ""
            self.mode = "intro"
            self.reset_list()
            self.last_section = section
        if section not in ("places", "streets"):
            self.place = ""
        if section in ("places", "streets"):
            # The running header names the place the page opens or closes on; a place
            # heading on the page wins for the entries after it.
            heads_here = {clean_head(plain_of(b.get("content") or "")).upper()
                          for b in blocks if b["label"] == "Section-Header"}
            if head_place and head_place.upper() not in heads_here and head_place != self.place:
                self.set_place(head_place, carry=True)
        for bi, b in enumerate(blocks):
            label = b["label"]
            if label in ("Page-Header", "Page-Footer", "Image", "Caption", "Picture"):
                continue
            content = b.get("content") or ""
            meta = {"section": section, "piece": piece, "pdf_page": page, "printed_page": printed,
                    "block": bi}
            if label == "Table":
                for text, is_head in table_cells(content):
                    self.line(section, text, False, False, label, meta,
                              is_head=is_head and is_caps(text))
                continue
            lines = lines_of(content)
            # Prose (a place's description) comes as a paragraph with no printed line breaks.
            if section in ("places", "streets") and label == "Text" and len(lines) <= 2 \
                    and sum(len(t[0]) for t in lines) > 220:
                self.flush()
                self.emit(**self.meta_with(meta), kind="prose",
                          entry_text=" ".join(t[0] for t in lines)[:2000], flag="prose")
                self.stats["prose"] += 1
                continue
            for text, bold, italic, lead in lines:
                self.line(section, text, bold, italic, label, meta, lead=lead)

    def meta_with(self, meta):
        m = dict(meta)
        m.update({"place": self.place, "heading": self.heading, "sub_heading": self.sub_heading,
                  "street": self.street, "street_key": street_key(self.street) if self.street else "",
                  "side": self.side, "terrace": self.terrace, "after_cross_street": self.cross})
        return m

    @staticmethod
    def place_head_ok(head):
        return 3 <= len(head) <= 40 and not re.search(r"\d|\bSIDE\b|:|[\[\]]|^(?:SEE|INCLUDING|NEAR)\b|"
                                                      r"SUBURBS|KELLY|DIRECTORY", head) and \
            not NOT_PLACE_RE.search(head) and not NOTICE_RE.search(head)

    def set_place(self, place, carry=False):
        """A new place. From a running header (carry) the list or street in hand runs on:
        the header names a place whose heading fell on an earlier page."""
        self.flush()
        # tidy an OCR'd heading: "FOREST GATE," -> FOREST GATE; "H A M M E R S M I T H" -> HAMMERSMITH
        place = place.strip(" ,.;")
        if re.fullmatch(r"(?:[A-Z] ){3,}[A-Z]", place):
            place = place.replace(" ", "")
        self.place = place
        self.places_seen.add(place.upper())
        if not carry:
            self.heading = self.sub_heading = self.street = self.side = self.terrace = self.cross = ""
            self.mode = "intro"
            self.reset_list()
        self.stats["place_header" if carry else "place"] += 1

    def line(self, section, text, bold, italic, label, meta, cell=False, is_head=False, lead=""):
        text = text.strip()
        if not text:
            return
        is_heading_block = label == "Section-Header" or is_head
        head = clean_head(text)
        if section in ("trades",):
            if (is_heading_block or is_caps(text)) and not re.search(r"\d", text) and len(head) > 2:
                self.flush()
                if head.upper() in ("TRADES", "KELLY'S ESSEX TRADES DIRECTORY",
                                    "KELLY'S NORTHERN SUBURBAN TRADES DIRECTORY"):
                    return
                if self.heading and re.match(r"^(?:FOR|IN|OF|TO|AND|&|\()[\s(]", head) and \
                        not self.cur:
                    self.heading += " " + head  # a heading set on two lines
                else:
                    self.heading, self.sub_heading = head, ""
                self.reset_list()
                self.stats["trade_heading"] += 1
                return
            if re.match(r"^[A-Z][a-z]+\s*[—–]\s*[A-Z][^\d]{1,60}$", text) and len(text) < 70:
                self.flush()
                self.sub_heading = head
                self.reset_list()
                return
            if re.match(r"^[Ss]ee\s", text):
                self.flush()
                self.emit(**self.meta_with(meta), kind="see", entry_text=text)
                return
            self.list_line("trades", text, self.meta_with(meta), cell=cell)
            return
        if section in ("court", "commercial"):
            if (is_heading_block or is_caps(text)) and not re.search(r"\d", text):
                self.flush()
                self.reset_list()
                return
            self.list_line(section, text, self.meta_with(meta), cell=cell)
            return
        # places / streets
        # A place heading the OCR did not mark as one: a short line in capitals with its
        # county note on the same line or the next ("SILVERTOWN." / "Near North Woolwich.
        # (Essex 8 E.)"). Missed, its entries fall under the place before.
        self.nline += 1
        one = PLACE_WITH_NOTE_RE.match(text)
        if one and self.place_head_ok(one.group(1)):
            self.set_place(clean_head(one.group(1)))
            self.stats["place_unmarked"] += 1
            return
        cand = self.place_cand
        if cand and self.nline - cand[0] <= 2 and PLACE_NOTE_RE.search(text):
            self.place_cand = None
            if self.cur and re.sub(r"\s+", " ", self.cur["text"]).strip() == cand[1]:
                self.cur = None
            self.flush()
            while self.rows and self.rows[-1]["entry_text"].strip() in (cand[1], cand[2]):
                self.rows.pop()
            self.set_place(cand[2])
            self.stats["place_unmarked"] += 1
            return
        if is_caps(text) and self.place_head_ok(head):
            self.place_cand = (self.nline, text.strip(), head)
        if is_heading_block or (bold and is_caps(text)) or (section == "places" and is_caps(text)
                                                            and len(head) < 50):
            lm = LIST_HEAD_RE.match(head + ".")
            if lm or LIST_HEAD_RE.match(head):
                self.flush()
                self.sub_heading = "COMMERCIAL" if "COMMERCIAL" in head.upper() else "PRIVATE RESIDENTS"
                self.mode = "list"
                self.street = self.side = self.terrace = self.cross = ""
                self.reset_list()
                return
            if is_heading_block and COUNTY_NOTE_RE.search(text) or \
                    (is_heading_block and is_caps(head) and head.upper() in self.places_seen):
                self.set_place(head)
                return
            if is_heading_block and is_caps(head) and NOT_PLACE_RE.search(head) and \
                    not (section == "streets" and self.mode == "street"):
                self.flush()
                self.sub_heading, self.mode = head, "intro"
                self.reset_list()
                return
            if is_heading_block and is_caps(head) and section == "places" and len(head) < 50 \
                    and not re.search(r"\bSIDE\b|:", head):
                self.set_place(head)
                return
        if section == "streets":
            # The second line of a street heading the OCR set on two lines
            # ("Kilmarsh road, Overstone" / "road to Iffley road.").
            if self.head_open and not is_heading_block and not HOUSE_RE.match(text) \
                    and not SIDE_RE.match(text) and not text.startswith(".") and len(text) < 60 \
                    and (text[:1].islower() or re.search(r"\bto\b", text)
                         or (len(text) < 40 and text.rstrip().endswith(".")
                             and (STREET_TYPE_RE.match(text + " ")
                                  or PLAIN_STREET_WORD_RE.search(text)))):
                self.street_full = f"{self.street_full} {text}"
                self.head_open = not text.rstrip().endswith(".")
                return
            self.head_open = False
            # A run of houses with a cross street, side label or terrace name set inside it.
            if not is_heading_block:
                xm = INLINE_CROSS_RE.search(text)
                if xm and (text[:xm.start()].strip(" .") or text[xm.end():].strip(" .")):
                    pre, cross, post = text[:xm.start()], xm.group(0), text[xm.end():]
                    if pre.strip(" ."):
                        self.line(section, pre.strip(), bold, italic, label, meta, lead=lead)
                    self.line(section, cross.strip(), False, True, label, meta)
                    if post.strip(" ."):
                        self.line(section, post.strip(), False, False, label, meta)
                    return
                sm = SIDE_LEAD_RE.match(text)
                if sm and self.mode == "street":
                    self.flush()
                    self.side = sm.group(1).upper().replace(" ", "-")
                    self.line(section, text[sm.end():], False, False, label, meta)
                    return
                tm = TERRACE_LEAD_RE.match(text)
                if tm and self.mode == "street" and is_caps(tm.group(1)) and \
                        not SIDE_RE.match(tm.group(1)):
                    self.flush()
                    self.terrace = tm.group(1).strip()
                    self.line(section, text[tm.end():], False, False, label, meta)
                    return
            if not bold and not lead and not HOUSE_RE.match(text) and self.mode in ("street", "intro") \
                    and not text.startswith("."):
                pm = PLAIN_HEAD_RE.match(text)
                if pm and plain_street_name(pm.group("st")) \
                        and not BUILDING_HEAD_RE.search(pm.group("st").strip(" .")):
                    self.flush()
                    full = text[:pm.start("side")] if pm.group("side") else text
                    full = CONT_TAIL_RE.sub("", full.strip())
                    st = re.split(r"[,(]", full, 1)[0].strip(" .")
                    self.street, self.side, self.terrace, self.cross = st, "", "", ""
                    self.street_full = full
                    self.mode = "street"
                    self.sub_heading = ""
                    self.reset_list()
                    self.emit(**self.meta_with(meta), kind="street_heading", entry_text=text,
                              method="plain_heading")
                    self.stats["street_heading_plain"] += 1
                    if pm.group("side"):
                        self.side = re.sub(r"\s+SIDE\.?$", "", pm.group("side")).upper() \
                            .replace(" ", "-")
                    else:
                        self.head_open = not text.rstrip().endswith(".") or \
                            bool(re.search(r"\b(?:to|of)\.?$", text.rstrip()))
                    return
            if self.mode == "street" and (bold or label == "Section-Header") and \
                    "," not in text and not re.search(r"\d|\bto\b|con\w*\.?$", text) and \
                    BUILDING_HEAD_RE.search(CONT_TAIL_RE.sub("", text).strip(" .")):
                self.flush()
                self.emit(**self.meta_with(meta), kind="notice", name=head, entry_text=text,
                          flag="notice")
                return
            sm = SIDE_ONLY_RE.match(text)
            if sm and len(text) < 30:
                self.flush()
                self.side = sm.group(1).upper().replace(" ", "-")
                return
            cm = CROSS_RE.search(text)
            if cm and (italic or "here" in text[:15].lower() or text.startswith(".")):
                self.flush()
                self.cross = (cm.group(1) or cm.group(2) or "").strip(" .")
                self.emit(**self.meta_with(meta), kind="cross_street", name=self.cross,
                          entry_text=text)
                return
            street_lead = lead and not is_caps(lead) and \
                STREET_TYPE_RE.match(re.split(r"[,(]", lead, 1)[0].strip(" .") + ". ")
            if (street_lead or (bold or label == "Section-Header") and not is_caps(text) and
                    STREET_TYPE_RE.match(re.split(r"[,(]", text, 1)[0].strip() + " ")) and \
                    not HOUSE_RE.match(text):
                self.flush()
                full = CONT_TAIL_RE.sub("", text)
                st = re.split(r"[,(]", full, 1)[0].strip(" .")
                self.street, self.side, self.terrace, self.cross = st, "", "", ""
                self.street_full = full
                self.mode = "street"
                self.sub_heading = ""
                self.reset_list()
                self.emit(**self.meta_with(meta), kind="street_heading", entry_text=text)
                self.stats["street_heading"] += 1
                self.head_open = bool(re.search(r"(?:,|\b(?:to|of))\s*$", text))
                return
            if bold and is_caps(text) and self.mode == "street":
                self.flush()
                if text.rstrip().endswith(":") or re.search(r"\b(?:TERRACE|VILLAS|COTTAGES|PARADE|"
                                                            r"BUILDINGS|ROW|PLACE|GARDENS)\b", text):
                    self.terrace = head
                    return
                self.emit(**self.meta_with(meta), kind="notice", name=head, entry_text=text)
                return
            if self.mode == "street":
                self.street_line(text, self.meta_with(meta))
                return
        # places, or a street volume's own resident/commercial lists and intro text
        if self.mode == "list":
            sec = "places_commercial" if self.sub_heading == "COMMERCIAL" else "places_private"
            self.list_line(sec, text, self.meta_with(meta), cell=cell)
            return
        if section == "places" and UNHEADED_ENTRY_RE.match(text) and not NOTICE_TEXT_RE.search(text):
            # a hamlet's residents and traders printed with no list heading
            self.list_line("places_commercial", text, self.meta_with(meta))
            self.cur["flag"] = self.cur.get("flag") or "unheaded"
            return
        self.flush()
        self.emit(**self.meta_with(meta), kind="notice", entry_text=text, flag="intro")
        self.stats["intro_line"] += 1

    def run(self, files):
        self.heading = self.sub_heading = self.street = self.side = self.terrace = self.cross = ""
        self.mode = "intro"
        self.head_open = False
        self.last_section = None
        self.reset_list()
        pages = []
        for f in files:
            piece = os.path.basename(os.path.dirname(os.path.dirname(f)))
            for l in open(f, encoding="utf-8"):
                d = json.loads(l)
                pages.append((d["pdf_page"], piece, d))
        pages.sort(key=lambda x: x[0])
        for _, piece, d in pages:
            self.page(piece, d)
        self.flush()
        for i, r in enumerate(self.rows, 1):
            r["row_id"] = f"{self.source}:{i:06d}"
        return self.rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ocr", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--source", required=True)
    ap.add_argument("--sections", nargs="+", required=True, help="kind:first-last (PDF pages)")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    sections = []
    for s in a.sections:
        kind, rng = s.split(":")
        lo, hi = rng.split("-")
        sections.append((kind, int(lo), int(hi)))
    files = sorted(glob.glob(os.path.join(a.ocr, a.prefix + "_p*", "*", "*_layout.jsonl")))
    p = Parser(a.source, sections)
    rows = p.run(files)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, FIELDS, delimiter="\t", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    kinds = Counter((r["section"], r["kind"]) for r in rows)
    print(f"{len(files)} piece files, {len(rows)} rows -> {a.out}")
    for k, n in sorted(kinds.items()):
        print(f"  {k[0] or '-':18} {k[1]:15} {n}")
    for k, n in sorted(p.stats.items()):
        print(f"  stat {k:20} {n}")


if __name__ == "__main__":
    main()
