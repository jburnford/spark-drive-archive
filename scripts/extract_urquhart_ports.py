#!/usr/bin/env python3
"""Extract every port described in an edition of Urquhart's Dues and Charges on Shipping.

Editions ($OE_URQUHART_EDITION, default 1910):
  1910  G. D. Urquhart, Dues and Charges on Shipping in Foreign and Colonial Ports, 14th ed. (London: George
        Philip & Son, 1910), Internet Archive item dueschargesonshi00urqurich.
  1869  G. D. Urquhart, Dues and Charges on Shipping in Foreign Ports (London: George Philip and Son, 1869), the
        first edition; Internet Archive item duesandchargeso00urqugoog (Oxford copy, scanned by Google).
  1875  the same, 3rd ed., "revised and augmented" (London and Liverpool: George Philip and Son, 1875);
        Google Books UM7hErWX4CkC.
  1892  the same, 7th ed., "revised and enlarged" by John Green (London and Liverpool: George Philip & Son, 1892);
        a Google Books scan.
All are public domain. The book covers foreign (and, by 1910, colonial) ports only; ports of the United
Kingdom are not in it.

Input: $OE_URQUHART_PAGES, a directory of p0001.txt ... files, one per page of the scan: a machine
transcription of the page images (Gemini, December 2026), not checked by hand. Run by hand.

The editions before 1910 have no running heads, so a port's country comes only from the chapter headings the index
lists; its scan lacks some leaves, so printed page numbers are read with a drifting offset; and it prints
positions as "lat. 51·2·9 N.", read as degrees, minutes and seconds. The 1892 copy has slips of later
information pasted in ("NIVAA BAY.", "DELFZYL. (Later information.—March, 1892.)") and lettered pages ("877a"),
each bound in after the page it belongs to; these are joined to the page before them in the scan, after its
own text.

The book's own index does three jobs here: its entries in capitals give the countries and the page each
begins on; its other entries say which headings in the body are ports; and "A, or B" entries give each
port's other names.

Output, all under ports/:
  urquhart_<edition>_ports.tsv     one row per port heading, the fields most often wanted
  urquhart_<edition>_ports.jsonl   the same ports with everything the book prints about each: the opening
                                   description and every side heading (Accommodation, Pilotage, Port Charges,
                                   Pro Forma Charges ...) with its text, in the order printed
  urquhart_<edition>_index_names.tsv  every name in the book's index, the page it points to, and the port entry
                                   it belongs to: about twice as many names as there are port entries. basis:
                                   heading (the name is the heading's), see_reference, named_in_heading (the
                                   one heading on that page that contains the name: "Pamban" in "PAUMBEN, OR
                                   PAMBAN"), described_in_running_text, entry_running_on_that_page (weakest:
                                   the last port starting at or before that page)

coord_status: read | suspect (reads cleanly but falls outside its continent) | unparsed (printed, but not
as plain degrees and minutes) | none. Nothing is corrected by hand.
"""
import csv
import difflib
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ports"

EDITIONS = {
    "1910": {
        "offset": 52,          # page of the scan = printed page + 52, except where the scan repeats or lacks leaves
        "drift": False, "early": False, "slips": False,
        "first": 3, "last": 1652,      # printed pages of the port descriptions (the appendix starts at 1653)
        "parts": [(1, "Europe and Mediterranean Sea"), (683, "Africa"), (849, "America"), (1317, "Asia"),
                  (1539, "Australasia")],
        "title": "G. D. Urquhart, Dues and Charges on Shipping in Foreign and Colonial Ports, 14th ed. (1910)",
    },
    "1869": {
        "offset": 23,          # at the start; the scan lacks leaves further on, so the offset falls to 13
        "drift": True, "early": True, "slips": False,
        "first": 1, "last": 722,       # publisher's lists follow page 722
        # the book is not divided into Parts; these are the pages where its chapters pass from one continent to
        # the next, used only to mark a position far outside its continent as suspect
        "parts": None,
        "title": "G. D. Urquhart, Dues and Charges on Shipping in Foreign Ports, 1st ed. (1869)",
    },
    "1875": {
        "offset": 27, "drift": True, "early": True, "slips": False,
        "first": 1, "last": 1114,      # the printer's imprint follows Akaroa on page 1114
        "parts": None,
        "title": "G. D. Urquhart, Dues and Charges on Shipping in Foreign Ports, 3rd ed. (1875)",
    },
    "1892": {
        "offset": 29, "drift": True, "early": True, "slips": True,
        "first": 1, "last": 1167,      # "A few useful hints on chartering" and the ice tables follow page 1167
        "parts": None,
        "title": "G. D. Urquhart, Dues and Charges on Shipping in Foreign Ports, 7th ed., rev. John Green (1892)",
    },
}
EDITION = os.environ.get("OE_URQUHART_EDITION", "1910")
if EDITION not in EDITIONS:
    sys.exit(f"OE_URQUHART_EDITION must be one of {sorted(EDITIONS)}")
ED = EDITIONS[EDITION]
PAGE_OFFSET, FIRST, LAST = ED["offset"], ED["first"], ED["last"]
PARTS = ED["parts"]
PART_NAMES = {"europe", "africa", "america", "asia", "australasia", "europe mediterranean sea"}
# Rough limits per Part (lat_min, lat_max, lon_min, lon_max); a point outside them is marked suspect.
LIMITS = {"Europe and Mediterranean Sea": (25, 82, -75, 62), "Africa": (-48, 38, -30, 75),
          "America": (-58, 84, -180, -24), "Asia": (-12, 78, 25, 180), "Australasia": (-56, 30, None, None)}

HEADING = re.compile(r"^([A-ZÀ-ÞŒ][A-Za-zÀ-ÿŒœ0-9 .,'’\-()&]{2,70}?)[.,]?\s*[¹²³⁴⁵⁶⁷⁸⁹*†‡]*$")
FOOTNOTE = re.compile(r"\s*[¹²³⁴⁵⁶⁷⁸⁹*†‡]+$")       # a footnote mark after a heading ("MESSINA.¹")
# Lower-case joining words a heading in capitals may carry between two of its words ("BORDEAUX and PAUILLAC.").
JOINER = re.compile(r"(?<=\S) (?:and|or|of|on|the|in|de|del|della|di|da|das|do|dos|du|des|la|le|les|el|en|et|y|"
                    r"sur|der|den|van|von|à|au|aux) (?=\S)")
SEE = re.compile(r"^\(?\s*See\s+(.+?)(?:,?\s*p(?:age|p)?\.?\s*(\d+))?[.)\s]*$", re.I)
COORD = re.compile(r"\blat[.,]*\s*(\d.{0,15}?)\s*([NSEW])\b[.,]*\s*,?\s*(?:and\s+)?long[.,]*\s*(\d.{0,15}?)\s*([EW])\b", re.S)
CLEAN = re.compile(r"^(\d{1,3})\s?°\s?(?:(\d{1,2})\s?['’′]?)?\s?(?:(\d{1,2})\s?[\"”″])?$")
DOTTED = re.compile(r"^(\d{1,3})\s?[·•.]\s?(\d{1,2})(?:\s?[·•.]\s?(\d{1,2}))?\.?$")    # 1869: "51·2·9"
LABEL = re.compile(r"^([A-Z][A-Za-z'’]+(?: (?:[A-Za-z'’]+|&)){0,4})\s?[.:]?\s?[—–]+\s*")
PRO_FORMA = re.compile(r"^(Pro Forma [A-Z][a-z]+)\b\s*")
SIGNATURE = re.compile(r"^D\.? ?C\.?(?: ?[0-9A-Za-z]{1,4}){0,3}\.?$")      # the printer's sheet marks ("D.C. F")
RUNNING = re.compile(r"^([A-Z][A-Za-z .,'’()\-]{2,50}?)\s?[—–]\s?(?:(.+?)\s*\((?:continued|contd\.?)\)\.?)?$")
NOT_A_PORT = re.compile(r"\b(RULES|REGULATIONS|RATES?|DEPTHS?|EXEMPTIONS|TARIFF|CHARGES|DUES|PILOTAGE|SCHEDULE)\b|^(ISLANDS|OUTPORTS)$")
POSSESSIONS = re.compile(r"\bPOSSESSIONS\b")
NOT_COUNTRY = re.compile(r"\b(WEIGHTS|MONEY|MEASURES|COINS?)\b")     # index capitals that head tables, not countries
MIN_LABEL_USES = 4        # a run-in side heading used by at least this many entries is a field of its own
PORT_LABELS = {"Population", "Imports", "Import", "Exports", "Export", "Accommodation", "Pilotage", "Port Charges"}


def key(s):
    s = unicodedata.normalize("NFKD", s.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae").replace("Æ", "AE"))
    s = re.sub(r"[^a-z0-9 ]+", " ", s.encode("ascii", "ignore").decode().lower())
    s = re.sub(r"\b(the|and|including|port|of)\b", " ", s)
    return re.sub(r"\s+", " ", re.sub(r"\bst\b", "saint", s)).strip()


def title(s):
    return re.sub(r"\b([A-ZÀ-ÞŒ])([A-ZÀ-ÞŒ'’]+)", lambda m: m.group(1) + m.group(2).lower(), s)


def tidy(s):
    return re.sub(r"\s+", " ", s).strip()


def load_pages():
    d = os.environ.get("OE_URQUHART_PAGES")
    if not d:
        sys.exit("set OE_URQUHART_PAGES to the directory of page transcriptions")
    files = {int(f.stem[1:]): f for f in Path(d).glob("p[0-9]*.txt")}
    return {i: files[i].read_text(encoding="utf-8") for i in files}


def by_printed_page(pages):
    """Scan pages keyed by the page number printed on them.

    The scan repeats some leaves and lacks others, so the printed number is read from the head of each page;
    a page that opens a chapter carries none and takes the number before its successor's. Of two scans of
    the same page the first is kept.
    """
    number, off = {}, PAGE_OFFSET

    def read(i):
        lines = [l.strip() for l in pages.get(i, "").splitlines() if l.strip()]
        return next((int(l) for l in lines[:2] + lines[-1:] if re.fullmatch(r"\d{1,4}", l)), None)

    for i in sorted(pages):
        if i <= PAGE_OFFSET:
            continue
        n = read(i)
        if ED["slips"] and not head_number(pages[i]):
            n = None       # a slip or lettered page: it takes the number of the page before it in the scan
        if ED["drift"] and ED["early"] and EDITION != "1869" and n is not None and i - n != off:
            # a new offset is taken only when one of the next two pages bears it out ("506" misread for "500")
            ahead = [(j, read(j)) for j in (i + 1, i + 2)]
            if not any(m is not None and j - m == i - n for j, m in ahead):
                n = None
        if not ED["drift"]:
            number[i] = n if n is not None and abs(i - PAGE_OFFSET - n) <= 6 else None
            continue
        # the offset may only fall (leaves missing from the scan) or rise by a leaf repeated; a number far from
        # the running offset is a misreading (a figure in a table) and is not used
        ok = n is not None and -2 <= off - (i - n) <= 8 and FIRST <= n <= LAST + 1
        number[i] = n if ok else None
        if ok:
            off = i - n
    if ED["drift"]:   # pages after the last printed one (the publisher's lists) are not part of the book
        number = {i: n for i, n in number.items() if i <= max(j for j, m in number.items() if m)}
    for i in sorted(number):
        if number[i] is None and ED["slips"] and number.get(i - 1):
            number[i] = number[i - 1]
        elif number[i] is None:
            number[i] = number[i + 1] - 1 if number.get(i + 1) else (number.get(i - 1) or i - PAGE_OFFSET - 1) + 1
    out, scan, repeated, slips = {}, {}, [], defaultdict(list)
    for i in sorted(number):
        n = number[i]
        if n not in out:
            out[n], scan[n] = pages[i], i
        elif ED["slips"] and not is_repeat(pages[i], out[n]):
            slips[n].append(i)
        else:
            repeated.append(i)
    for n, extra in slips.items():
        # the page itself is the scan with its number at the head; slips and lettered pages follow it
        group = [scan[n]] + extra
        main_ = next((i for i in group if head_number(pages[i])), scan[n])
        out[n], scan[n] = "\n\n".join([pages[main_]] + [unnumbered(pages[i]) for i in group if i != main_]), main_
    return out, scan, repeated


def head_number(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return any(re.fullmatch(r"\d{1,4}", l) for l in lines[:2])


def unnumbered(text):
    """A slip or lettered page without its page number ("13" at its foot, "877a" at its head)."""
    lines = text.strip().splitlines()
    while lines and re.fullmatch(r"\s*(\d{1,4}[a-z]?|\[blank page\])?\s*", lines[0]):
        lines.pop(0)
    while lines and re.fullmatch(r"\s*(\d{1,4}[a-z]?|\[blank page\])?\s*", lines[-1]):
        lines.pop()
    return "\n".join(lines)


def is_repeat(text, other):
    """A second scan of the same leaf, or a blank page: nothing to add."""
    a = re.sub(r"\s+", " ", unnumbered(text))[:1500]
    return not a or difflib.SequenceMatcher(None, a, re.sub(r"\s+", " ", unnumbered(other))[:1500]).ratio() >= 0.6


def read_index(pages):
    """The index: countries (entries in capitals) and every other name, with the page each points to."""
    countries, names, last_caps = [], [], ""
    for i in sorted(pages):
        if i > PAGE_OFFSET or not re.search(r"^(?:[ivxlc]+\.?\s+)?index\.?(?:\s+[ivxlc]+\.?)?$", pages[i], re.I | re.M):
            continue
        for line in pages[i].splitlines():
            m = re.match(r"^(.+?)[\s.]*\t\s*(\d{1,4})\s*$", line)
            if not m:
                continue
            raw, page = tidy(m.group(1)).strip(" ."), int(m.group(2))
            if raw.startswith((",,", "„", '"', "”", "〃")):
                raw = (last_caps + " " + raw.lstrip(',„"”〃 ')).strip()
                if not ED["early"] or not NOT_COUNTRY.search(raw.upper()):
                    countries.append((page, title(raw)))
                continue
            bare = re.sub(r"\([^)]*\)", "", raw).strip()
            if bare and bare == bare.upper() and sum(c.isalpha() for c in bare) >= 3:
                last_caps = bare
                if key(raw) not in PART_NAMES and not NOT_COUNTRY.search(bare):
                    countries.append((page, title(raw)))
                continue
            see = re.search(r"\(\s*see\s+([^)]*)\)?", raw, re.I)
            head = tidy(raw[:see.start()] if see else raw).strip(" ,.")
            qual = re.search(r"\(([^)]*)\)\s*$", head)
            if qual:
                head = head[:qual.start()].strip(" ,")
            alts = [a.strip(" ,.") for a in re.split(r",?\s+or\s+|,\s+", head) if a.strip(" ,.")]
            names.append({"index_name": raw, "names": alts, "qualifier": qual.group(1) if qual else "",
                          "see": tidy(see.group(1)).strip(" .") if see else "", "page": page})
    return sorted(set(countries)), names


def same(a, b):
    a, b = key(a), key(b)
    if not a or not b:
        return False
    if a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a))):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def clipped(country, heading):
    """Before 1910: a chapter heading that has lost its first letters at the gutter ("'ORTUGAL & COLONIES.")."""
    if not ED["early"]:
        return False
    c, h = key(country), key(heading).split(" ")[0]
    return len(h) >= 4 and any(c[k:].startswith(h) for k in (1, 2))


def is_caps(s):
    """A heading: capitals throughout, apart from a bracketed qualifier ("KINGSTOWN (St. Vincent)."), lower-case
    joining words between two words in capitals ("BORDEAUX and PAUILLAC.") and a footnote mark ("MESSINA.¹")."""
    bare = JOINER.sub(" ", re.sub(r"\([^)]*\)?", "", FOOTNOTE.sub("", s)))
    return bool(bare.strip(" .,")) and bare == bare.upper() and sum(c.isalpha() for c in bare) >= 3


def strip_head(text, head_keys):
    """Drop the printed page number, the running head and the printer's sheet marks.

    Returns (body lines, country named in the running head). Headings broken over two lines are joined.
    """
    out, head_country, seen, drop_next = [], "", 0, False
    for line in text.splitlines():
        s = line.strip()
        if seen < 4 and s:
            seen += 1
            if drop_next:
                drop_next = False
                if re.search(r"\((?:continued|contd\.?)\)\.?$", s):
                    continue
            if re.fullmatch(r"\d{1,4}|[ivxlc]+", s):
                continue
            m = RUNNING.match(s) if not is_caps(s) else None
            if m and (m.group(2) or key(m.group(1)) in head_keys):
                head_country, drop_next = tidy(m.group(1)), not m.group(2)
                continue
            if not is_caps(s) and len(s) < 60 and s.endswith(".") and key(s.rstrip(".")) in head_keys:
                head_country = s.rstrip(".")
                continue
        if SIGNATURE.match(s):
            continue
        if ED["early"] and re.fullmatch(r"(?:[A-Z] ){2,}[A-Z] ?\.?", s):     # "E G Y P T." -> "EGYPT."
            s = s.replace(" ", "")
            line = s
        elif ED["slips"] and re.fullmatch(r"(?:[A-Z] {1,3}){2,}[A-Z] ?\.?", s):   # "S A N  B L A S." -> "SAN BLAS."
            s = " ".join(w.replace(" ", "") for w in re.split(r" {2,}", s))
            line = s
        if ED["early"] and re.match(r"^['‘’\".,]+[A-Z]", s) and is_caps(s):   # a stray mark at the gutter
            s = s.lstrip("'‘’\".,")
            line = s
        if out and is_caps(s) and is_caps(out[-1].strip()) and not out[-1].rstrip().endswith((".", ")", ":")) \
                and len(out[-1]) < 40:
            out[-1] = out[-1].rstrip() + " " + s
            continue
        out.append(line.rstrip())
    return out, head_country


def decimal(figure, hemi, want):
    frac = 0
    if ED["early"]:
        figure = re.sub(r"([°'’′])\s*,", r"\1", figure)            # "57°, 27', 3"" -> "57° 27' 3""
        f = re.search(r"(\d)([½¼¾])", figure)
        if f:
            frac, figure = {"½": 30, "¼": 15, "¾": 45}[f.group(2)], figure.replace(f.group(2), "")
    m = CLEAN.match(figure.strip()) or (DOTTED.match(figure.strip()) if ED["early"] else None)
    if not m or hemi not in want or (frac and m.group(3)):
        return None
    d, mi, s = int(m.group(1)), int(m.group(2) or 0), int(m.group(3) or 0) + frac
    if mi > 59 or s > 59 or d > (90 if hemi in "NS" else 180):
        return None
    v = d + mi / 60 + s / 3600
    return round(-v if hemi in "SW" else v, 4)


def label_of(line):
    m = PRO_FORMA.match(line)
    if m:
        return re.sub(r"s$", "s", m.group(1)), line
    m = LABEL.match(line)
    if m:
        return m.group(1).strip(), line[m.end():]
    return None, line


def chapter_starts():
    """Chapters the index does not give in capitals (curated_urquhart_chapter_starts.tsv): printed headings, added
    to the index's countries, and chapters the book does not print, begun at a named port heading."""
    f = OUT / "curated_urquhart_chapter_starts.tsv"
    if not f.exists():
        return [], {}, set()
    with open(f, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")
                if r["edition"] == EDITION]
    printed, unprinted, also = [], {}, set()
    for r in rows:
        if not r["rationale"].strip() or bool(r["heading_as_printed"]) == bool(r["first_port"]):
            sys.exit(f"curated_urquhart_chapter_starts.tsv: {r}: a rationale and either a heading or a first port")
        if r["heading_as_printed"]:
            printed.append((int(r["printed_page"]), r["chapter"]))
            if r["also_port"] == "yes":
                also.add((int(r["printed_page"]), key(r["chapter"])))
        else:
            unprinted[(int(r["printed_page"]), key(r["first_port"]))] = r["chapter"]
    return printed, unprinted, also


def main():
    pages = load_pages()
    countries, index_names = read_index(pages)
    extra, unprinted, also_port = chapter_starts()
    countries = sorted(set(countries) | set(extra))
    country_keys = {key(n) for _, n in countries}
    starts = defaultdict(list)
    for p, n in countries:
        starts[p].append(n)
    by_page = defaultdict(list)
    for e in index_names:
        by_page[e["page"]].append(e)

    # Pass 1: cut the body into blocks at every heading in capitals. The country comes from the running head
    # of each page ("France—Rouen (continued).") and from the country headings the index lists; a listed
    # heading inside another country's chapter (Madras under India) is kept as the section.
    # The names the running heads use for the chapters ("West Indies (British)", "East Indian Archipelago").
    heads = Counter()
    for text in pages.values():
        for l in [x.strip() for x in text.splitlines() if x.strip()][:4]:
            m = RUNNING.match(l)
            if m and m.group(2) and not is_caps(l):
                heads[tidy(m.group(1))] += 1
    canon = {}
    for name, n in heads.most_common():
        canon.setdefault(key(name), name)
    head_keys = set(canon) | country_keys
    first_page = {}
    for p, n in countries:
        first_page.setdefault(key(n), p)

    def canonical(name):
        return canon.get(key(name), name)

    cut = {}
    body, scan, repeated = by_printed_page(pages)
    page_text = dict(body)
    for printed in range(FIRST, LAST + 1):
        if printed in body:
            cut[printed] = strip_head(body[printed], head_keys)
    blocks, cur, country, section, missing = [], None, "", "", []
    for printed in range(FIRST, LAST + 1):
        if printed not in cut:
            missing.append(printed)
            continue
        lines, head = cut[printed]
        if head and key(head) != key(country) and key(canonical(head)) != key(country):
            country, section = canonical(head), ""
        pending = list(starts.get(printed, []))
        for line in lines:
            s = line.strip()
            m = HEADING.match(s) if is_caps(s) else None
            name = tidy(m.group(1)).strip(" .,") if m else ""
            if m and POSSESSIONS.search(name) and not any(same(n, name) for n in pending):
                section = title(name)             # "DUTCH POSSESSIONS." inside the East Indian Archipelago
                cur = {"kind": "country", "name": name, "page": printed, "country": country,
                       "section": section, "lines": []}
                blocks.append(cur)
                continue
            if m and key(name) in PART_NAMES | {"europe", "mediterranean sea", "page", "index", "contents"} \
                    and not any(same(n, name) for n in pending):     # 1875, 1892: AFRICA is a chapter, not a Part
                continue
            if m and (printed, key(name)) in unprinted:     # a chapter the book does not print begins here
                country, section = unprinted.pop((printed, key(name))), ""
            if m and sum(c.isalpha() for c in name) >= 3:
                hit = [n for n in pending if same(n, name) or clipped(n, name)] or \
                      [n for n in countries_near(countries, printed) if key(n) == key(name)]
                # A heading that repeats the chapter's just above it is the chapter's port ("ADEN and PERIM."
                # then "ADEN.", "ST. PIERRE and MIQUELON." then, after its weights, "ST. PIERRE.").
                land = next((b for b in reversed(blocks) if b["kind"] == "country"), None)
                again = land and printed - land["page"] <= 1 and (key(land["name"]) + " ").startswith(key(name) + " ")
                if hit and not again:
                    if hit[0] in pending:
                        pending.remove(hit[0])
                    ahead = next((cut[q][1] for q in range(printed + 1, printed + 4) if q in cut and cut[q][1]), "")
                    if not ahead or same(ahead, name):
                        country, section = canonical(ahead) if ahead else hit[0], ""
                    elif key(canonical(ahead)) == key(country):
                        section = hit[0]
                    elif first_page.get(key(canonical(ahead)), 0) > printed:
                        country, section = hit[0], ""        # a chapter of one page; the next head is the next country's
                    else:
                        country, section = canonical(ahead), hit[0]
                    cur = {"kind": "country", "name": name, "page": printed, "country": country,
                           "section": section, "lines": []}
                    blocks.append(cur)
                    if (printed, key(hit[0])) in also_port:     # Gibraltar: the chapter and its one port
                        cur = {"kind": "heading", "name": name, "page": printed, "country": country,
                               "section": section, "lines": []}
                        blocks.append(cur)
                    continue
                if ED["early"] and cur and cur["kind"] == "heading" and key(cur["name"]) == key(name) \
                        and printed - cur["page"] <= 1 and len(cur["lines"]) < 8:
                    continue      # the heading printed again after a short note ("DUNKIRK." ... "DUNKIRK.")
                cur = {"kind": "heading", "name": name, "page": printed, "country": country,
                       "section": section, "lines": []}
                blocks.append(cur)
            elif cur is not None:
                cur["lines"].append(line)

    found = {(b["page"], key(b["country"])) for b in blocks if b["kind"] == "country"}
    stale = [c for c in extra if (c[0], key(c[1])) not in found] + sorted(unprinted.values())
    if stale:
        sys.exit(f"curated_urquhart_chapter_starts.tsv: chapters not found where the table puts them: {stale}")

    # Pass 2: decide which headings are ports; fold the others (WEIGHTS., SCHEDULE.) into the block before.
    entries = []
    for b in blocks:
        if b["kind"] == "country":
            entries.append(b)
            continue
        body = [l for l in b["lines"] if l.strip()]
        first = " ".join(body[:6])
        see = SEE.match(body[0].strip()) if body else None
        idx = [e for e in by_page.get(b["page"], []) + by_page.get(b["page"] - 1, [])
               if any(same(a, b["name"]) for a in e["names"])]
        labels = {label_of(l.strip())[0] for l in body[:12]}
        if ED["early"] and NOT_COUNTRY.search(b["name"]):
            idx = see = None      # a table (MONEY., WEIGHTS.), not a port
        elif idx or see or (not NOT_A_PORT.search(b["name"]) and (
                COORD.search(first[:400]) or len({label_of(l.strip())[0] for l in body[:6]} & PORT_LABELS) >= 2)):
            b["kind"], b["index"], b["see"] = "port", idx, see
            entries.append(b)
            continue
        if entries:
            entries[-1]["lines"] += ["", b["name"] + "."] + b["lines"]
            entries[-1].setdefault("subheadings", []).append(b["name"])

    # Which run-in side headings are fields: those many entries use.
    uses = Counter()
    for e in entries:
        if e["kind"] == "port":
            uses.update({label_of(l.strip())[0] for l in e["lines"]} - {None})
    fields = {l for l, n in uses.items() if n >= MIN_LABEL_USES and key(l) not in country_keys} | PORT_LABELS

    ports, lands, stats, seq = [], [], Counter(), Counter()
    for e in entries:
        description, attrs, cur_label = [], [], None
        for line in e["lines"]:
            label, rest = label_of(line.strip())
            if label in fields:
                cur_label = label
                attrs.append([label, [rest]])
            elif cur_label is None:
                description.append(line)
            else:
                attrs[-1][1].append(line)
        clean = lambda ls: re.sub(r"\n{3,}", "\n\n", "\n".join(ls)).strip()
        description = clean(description)
        attributes = [{"label": l, "text": clean(t)} for l, t in attrs]
        if e["kind"] == "country":
            lands.append({"heading": title(e["name"]), "country": e["country"], "section": e["section"], "printed_page": e["page"], "description": description,
                          "attributes": attributes})
            continue
        continent = [n for p, n in PARTS if p <= e["page"]][-1] if PARTS else ""
        see = e["see"]
        c = COORD.search(description[:1500]) or (None if see else COORD.search(clean(e["lines"])[:1500]))
        lat = lon = None
        if c:
            lat, lon = decimal(c.group(1), c.group(2), "NS"), decimal(c.group(3), c.group(4), "EW")
        if c and lat is not None and lon is not None:
            ok = in_limits(continent, lat, lon)
            status = "read" if ok else "suspect"
        else:
            status, lat, lon = ("unparsed" if c else "none"), None, None
        get = lambda *names: next((a["text"] for a in attributes if a["label"] in names), "")
        pop = re.search(r"\d[\d,]{1,}", get("Population"))
        alt = []
        for ie in e["index"]:
            for a in ie["names"]:
                if key(a) != key(e["name"]) and a not in alt:
                    alt.append(a)
        referred = [ie["index_name"] for ie in index_names
                    if ie["see"] and ie["page"] in (e["page"], e["page"] + 1) and same(ie["see"], e["name"])]
        slug = re.sub(r"\s+", "_", key(title(e["name"]))) or "x"
        seq[slug] += 1
        uid = "urquhart%s:%s%s" % (EDITION, slug, "" if seq[slug] == 1 else "_%d" % seq[slug])
        for ie in e["index"]:
            ie.setdefault("entry", uid)
        ports.append({
            "urquhart_id": uid, "name_as_printed": e["name"], "port_name": title(e["name"]),
            "other_names": alt, "index_names_referring_here": referred,
            "continent": continent, "country": e["country"], "section": e["section"], "printed_page": e["page"],
            "scan_page": scan[e["page"]],
            "see_also": tidy(see.group(1)).strip(" .") if see else "",
            "see_also_page": int(see.group(2)) if see and see.group(2) else None,
            "coord_as_printed": tidy("lat. %s %s, long. %s %s" % c.groups()) if c else "",
            "lat": lat, "lon": lon, "coord_status": status,
            "population": int(pop.group(0).replace(",", "")) if pop else None,
            "population_as_printed": tidy(get("Population")),
            "imports": trade(attributes, "Import"), "exports": trade(attributes, "Export"),
            "in_index": bool(e["index"]), "subheadings": e.get("subheadings", []),
            "description": description, "attributes": attributes,
        })
        stats["cross_reference" if see else "coord_" + status] += 1

    # Ports described in running text inside another entry. An island group's entry (Fiji Islands, New
    # Caledonia, Samoa) names its ports in paragraphs that open "Suva, in lat. 18°2' S., long. 178°24' E., is
    # ...", with no heading of their own. One is taken as a port when the index lists the name for that page
    # and the paragraph opens with the name and a position that reads cleanly.
    taken = {key(p["port_name"]) for p in ports} | {key(a) for p in ports for a in p["other_names"]}
    run_in = []
    for ie in index_names:
        if "entry" in ie or ie["see"] or not (FIRST <= ie["page"] <= LAST):
            continue
        for name in ie["names"]:
            if key(name) in taken or len(key(name)) < 3:
                continue
            for pg in (ie["page"], ie["page"] + 1):
                paras = [tidy(x) for x in re.split(r"\n\s*\n", page_text.get(pg, ""))]
                at = next((i for i, x in enumerate(paras) if x.lower().startswith(name.lower() + ", in lat")), None)
                if at is None:
                    continue
                c = COORD.search(paras[at][:300])
                lat = c and decimal(c.group(1), c.group(2), "NS")
                lon = c and decimal(c.group(3), c.group(4), "EW")
                if lat is None or lon is None:
                    continue
                attrs = []
                for x in paras[at + 1:]:
                    if re.match(r"^[A-Z][^,]{2,40}, in lat", x) or RUNNING.match(x):
                        break
                    m = LABEL.match(x)
                    if m and m.group(1) in PORT_LABELS:
                        attrs.append({"label": m.group(1), "text": x[m.end():].strip()})
                host = [p for p in ports if p["printed_page"] <= pg]
                run_in.append((ie, name, pg, paras[at], c, lat, lon, attrs, host[-1] if host else None))
                taken.add(key(name))
                break
    for ie, name, pg, para, c, lat, lon, attrs, host in run_in:
        continent = [n for p, n in PARTS if p <= pg][-1] if PARTS else ""
        ok = in_limits(continent, lat, lon)
        head = [l.strip() for l in page_text[pg].splitlines() if l.strip()][:4]
        m = next((RUNNING.match(l) for l in head if RUNNING.match(l)), None)
        get = lambda *names: next((t["text"] for t in attrs if t["label"] in names), "")
        slug = re.sub(r"\s+", "_", key(name)) or "x"
        seq[slug] += 1
        uid = "urquhart%s:%s%s" % (EDITION, slug, "" if seq[slug] == 1 else "_%d" % seq[slug])
        ie["entry"], ie["entry_basis"] = uid, "described_in_running_text"
        ports.append({
            "urquhart_id": uid, "name_as_printed": name, "port_name": name,
            "other_names": [n for n in ie["names"] if key(n) != key(name)], "index_names_referring_here": [],
            "continent": continent, "country": tidy(m.group(1)) if m else (host["country"] if host else ""),
            "section": host["section"] if host and m and key(host["country"]) == key(m.group(1)) else "", "printed_page": pg, "scan_page": scan[pg],
            "see_also": "", "see_also_page": None,
            "coord_as_printed": tidy("lat. %s %s, long. %s %s" % c.groups()),
            "lat": lat if ok else None, "lon": lon if ok else None, "coord_status": "read" if ok else "suspect",
            "population": None, "population_as_printed": "",
            "imports": tidy(get("Imports", "Import")), "exports": tidy(get("Exports", "Export")),
            "in_index": True, "subheadings": [], "description": para, "attributes": attrs,
            "described_within": host["urquhart_id"] if host else "",
        })
        stats["described_in_running_text"] += 1
    ports.sort(key=lambda p: p["printed_page"])      # stable: run-in ports follow the entry they sit in

    # Index names that only point into another port's entry.
    for ie in index_names:
        if "entry" in ie:
            continue
        cands = [p for p in ports if p["printed_page"] in (ie["page"], ie["page"] - 1, ie["page"] - 2)
                 or (p["printed_page"] < ie["page"] and False)]
        target = ie["see"] or ""
        hit = [p for p in cands if target and same(target, p["name_as_printed"])]
        if not hit:      # a heading on that page that names it: "Pamban" in "PAUMBEN, OR PAMBAN", "St. Vincent" in
            #             "KINGSTOWN (St. Vincent)"; only when one heading there does
            keys = [k for k in {key(n) for n in ie["names"] + ([target] if target else [])} if len(k) >= 4]
            named = [p for p in ports if p["printed_page"] == ie["page"] and not p.get("described_within")
                     and any(re.search(r"(?<!\S)%s(?!\S)" % re.escape(k), key(p["name_as_printed"])) for k in keys)]
            if len(named) == 1:
                ie["entry"], ie["entry_basis"] = named[0]["urquhart_id"], "named_in_heading"
                continue
        if not hit:      # the entry that is running on that page: the last port starting at or before it
            before = [p for p in ports if p["printed_page"] <= ie["page"]]
            hit = before[-1:] if before and ie["page"] - before[-1]["printed_page"] <= 40 else []
            ie["entry_basis"] = "entry_running_on_that_page" if hit else ""
        else:
            ie["entry_basis"] = "see_reference"
        ie["entry"] = hit[0]["urquhart_id"] if hit else ""
    for ie in index_names:
        ie.setdefault("entry_basis", "heading")

    OUT.mkdir(parents=True, exist_ok=True)
    note = "# %s. Machine transcription of the page images; not checked by hand.\n" % ED["title"]
    flat = ["urquhart_id", "name_as_printed", "port_name", "other_names", "continent", "country", "section", "printed_page",
            "see_also", "coord_as_printed", "lat", "lon", "coord_status", "population", "imports", "exports",
            "fields_printed"]
    with open(OUT / ("urquhart_%s_ports.tsv" % EDITION), "w", encoding="utf-8", newline="") as f:
        f.write(note)
        w = csv.DictWriter(f, fieldnames=flat, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for p in ports:
            w.writerow({**{k: ("" if v is None else v) for k, v in p.items()},
                        "other_names": " | ".join(p["other_names"]),
                        "fields_printed": " | ".join(dict.fromkeys(a["label"] for a in p["attributes"]))})
    with open(OUT / ("urquhart_%s_ports.jsonl" % EDITION), "w", encoding="utf-8") as f:
        for p in ports:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    with open(OUT / ("urquhart_%s_countries.jsonl" % EDITION), "w", encoding="utf-8") as f:
        for l in lands:
            f.write(json.dumps(l, ensure_ascii=False) + "\n")
    with open(OUT / ("urquhart_%s_index_names.tsv" % EDITION), "w", encoding="utf-8", newline="") as f:
        f.write(note)
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["index_name", "names", "qualifier", "see", "printed_page", "urquhart_id", "basis"])
        for ie in index_names:
            w.writerow([ie["index_name"], " | ".join(ie["names"]), ie["qualifier"], ie["see"], ie["page"],
                        ie["entry"], ie["entry_basis"]])

    full = [p for p in ports if not p["see_also"]]
    print("printed pages not in the transcription: %d %s   scan pages that repeat another: %s"
          % (len(missing), missing[:12], repeated))
    print("index: %d countries, %d names   country sections found: %d" % (len(countries), len(index_names), len(lands)))
    print("port headings: %d  (described: %d, cross-references: %d)" % (len(ports), len(full), len(ports) - len(full)))
    for k, n in stats.most_common():
        print("  %-18s %d" % (k, n))
    print("  not in index: %d   index names matched to a heading: %d, to a see-reference: %d, to the running entry: %d, unplaced: %d"
          % (sum(not p["in_index"] for p in ports),
             sum(ie["entry_basis"] == "heading" for ie in index_names),
             sum(ie["entry_basis"] == "see_reference" for ie in index_names),
             sum(ie["entry_basis"] == "entry_running_on_that_page" for ie in index_names),
             sum(not ie["entry"] for ie in index_names)))
    print("  with population: %d  imports: %d  exports: %d  no country: %d"
          % (sum(p["population"] is not None for p in full), sum(bool(p["imports"]) for p in full),
             sum(bool(p["exports"]) for p in full), sum(not p["country"] for p in ports)))
    print("  fields:", ", ".join("%s %d" % (l, uses[l]) for l in sorted(fields, key=lambda l: -uses[l])[:45]))
    print("  by continent:", dict(Counter(p["continent"] for p in full)))


def trade(attributes, which):
    """The list of imports or of exports printed for a port."""
    if not ED["early"]:
        return tidy(next((a["text"] for a in attributes if a["label"] in (which + "s", which)), ""))
    want = re.compile(r"^(?:the )?(?:principal |chief )?%ss?(?: are)?$" % which.lower())
    for a in attributes:
        if want.match(a["label"].lower()):
            return tidy(a["text"])
        m = re.search(r"(?:^|\.\s+)(?:the )?(?:principal |chief )?%ss?(?: are)?\s?[.:]?\s?[—–]+\s*(.+)" % which,
                      a["text"], re.I)
        if a["label"].lower().rstrip("s").endswith(("import", "export")) and m:   # run into the other list
            return tidy(m.group(1))
    return ""


def in_limits(continent, lat, lon):
    """A position inside its continent's rough limits; with no continent (before 1910), any valid position."""
    if not continent:
        return True
    a, b_, w, x = LIMITS[continent]
    return a <= lat <= b_ and ((lon >= 95 or lon <= -120) if w is None else w <= lon <= x)


def countries_near(countries, printed):
    return [n for p, n in countries if abs(p - printed) <= 1]


if __name__ == "__main__":
    main()
