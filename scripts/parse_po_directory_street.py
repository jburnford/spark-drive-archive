#!/usr/bin/env python3
"""Parse the Street section of the Post Office London Directory (Chandra OCR) into rows.

Input: Chandra `*_layout.jsonl` files (one line per PDF page, blocks in reading order,
HTML content with <b>/<i>). Output: one TSV row per printed line that is an entry,
a named building, or a cross-street marker, carrying the street it falls under.

Each row keeps the OCR line as printed (`entry_text`). The name/trade split is a
best-effort reading and says how it was made (`split`); matching should use
`entry_text` when the split is unsure.

The directory scans are CC BY-NC (Leicester), so the parsed rows stay outside the
CC0 repo with the OCR (default --out under /home/jic823/oe_sources).

Usage:
  python3 scripts/parse_po_directory_street.py \
      --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
      --prefix po_london_1895_p2_street --first-page 8 \
      --out /home/jic823/oe_sources/london_directories/parsed/po_london_1895_street.tsv
"""
import argparse
import csv
import difflib
import glob
import html
import json
import os
import re
import sys
from collections import Counter

CODE = r"(?:E\.?\s?C|W\.?\s?C|N\.?\s?W|N\.?\s?E|S\.?\s?E|S\.?\s?W|E|N|S|W)\.?"
# "(E.C.)", "(S. E.)", "(W)", "(E. or N.E.)", "(N.W. & N.)", "(E, or N.E.)"
DISTRICT = CODE + r"(?:,?\s*(?:or|&|and)\s*" + CODE + r")*"
DISTRICT_RE = re.compile(r"\((" + DISTRICT + r")\)")
POSTAL_NOTE_RE = re.compile(r"postal\s+d", re.I)
NOTE_CODE_RE = re.compile(r"\(?\b((?:E\.C|W\.C|N\.W|N\.E|S\.E|S\.W|[ENSW])\.(?: or (?:N\.E|E|N)\.)?)\)?"
                          r"(?=\s*postal\b)")
# "Camden road, Camden town, from 174 High street to Holloway road." (districts in a note below)
PLAIN_HEADING_RE = re.compile(
    r"^[A-Z][\w'’.-]*(?:\s[\w'’.-]+){0,3}\s(?:road|rd\.|street|st\.|lane|la\.),"
    r"(?:\s[A-Z][\w'’. -]*,)?\s+from\s.+\sto\s.+")


def norm_district(code):
    """'S. E.' -> 'S.E.', 'W' -> 'W.', 'E, or N.E.' -> 'E. or N.E.', 'N.W. & N.' kept."""
    parts = re.split(r",?\s*\b(or|&|and)\b\s*", code)
    out = []
    for i, part in enumerate(parts):
        if i % 2:
            out.append("or" if part == "or" else "&")
        else:
            letters = re.sub(r"[^A-Z]", "", part)
            out.append(".".join(letters) + ".")
    return " ".join(out)
CITY_RE = re.compile(r"\((?:partly within the )?CITY\.?\)", re.I)
HOUSE_RE = re.compile(
    r"^(\d+[A-Za-z½¼¾]?(?:\s*(?:&|to|,)\s*\d+[A-Za-z½¼¾]?)*)\s*,?\s+(?=\S)")
SIDE_RE = re.compile(r"^(NORTH|SOUTH|EAST|WEST)\s+SIDE\.?\s*", re.I)
MAP_LIST_RE = re.compile(r"\bMAP\s+[A-Z]\s?\d+(?:\s*,\s*[A-Z]\s?\d+)*")
MAP_RE = re.compile(r"\bMAP\s+([A-Z]\s*\d+(?:\s*,\s*[A-Z]\s*\d+)*)")
CROSS_RE = re.compile(r"(?:\.{2,}\s*here\s+(?:is|are)\s+(?:the\s+)?(.+?)\s*\.{2,}"
                      r"|^[.\s]*here\s+(?:is|are)\s+(?:the\s+)?(.+?)[.\s]*$)", re.I)
CONT_RE = re.compile(r"[-—–]\s*continued\.?\s*$", re.I)
# Firm-name endings: the trade follows the last of these.
STREET_TYPE_RE = re.compile(
    r"^(.+?\s(?:st|street|rd|road|la|lane|pl|place|ter|terrace|mews|yard|yd|ct|court|row|sq|square|"
    r"gro|grove|gdns|gardens|cres|crescent|bldgs|buildings|walk|hill|av|avenue|park|villas|wharf|"
    r"alley|passage|pass|green|gate|cottages|cotts|rents|close|vale|circus|quay|stairs|wall|way|"
    r"market|hall|dwellings|parade|grn|rise|embankment|chambers)\b\.?)", re.I)
# "Kearey Wm. greengrocer": surname, abbreviated forename(s), then an all-lowercase trade.
ABBREV_TRADE_RE = re.compile(
    r"^([A-Z][\w'-]+(?:\s+(?:[A-Z][a-z]{0,4}\.|[A-Z]\.|[A-Z][a-z]+))*?\s+[A-Z][a-z]{0,4}\.)"
    r"\s+([a-z][a-z.&',\s-]+)$")
FIRM_END_RE = re.compile(
    r"(?:&\s*Co\.(?:\s*Lim(?:ited|\.)?)?|Co\.\s*Lim(?:ited|\.)?|Lim(?:ited|\.)|"
    r"&\s*Sons?(?:\s*Lim(?:ited|\.)?)?|Bros\.(?:\s*Lim(?:ited|\.)?)?|Brothers)"
    r"(?=[\s,])")


def lines_of(content):
    """Split a block's HTML into (text, bold, italic) lines."""
    content = re.sub(r"</?(?:h\d)[^>]*>", "\n", content)
    parts = re.split(r"<br\s*/?>|</p>|<p[^>]*>|\n", content)
    out = []
    for p in parts:
        raw = p.strip()
        if not raw:
            continue
        plain = html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()
        if not plain:
            continue
        bold = bool(re.match(r"^<b>", raw)) and len(
            html.unescape(re.sub(r"<[^>]+>", "", "".join(re.findall(r"<b>(.*?)</b>", raw))))
        ) >= 0.6 * len(plain)
        italic = bool(re.match(r"^<i>", raw))
        # A merged line may hold a side label or cross-street marker mid-text: split there.
        plain = re.sub(r"^([A-Z][A-Z'. &]+[-—–]+\s*continued\.)\s+(?=\S)", r"\1\n", plain)
        plain = re.sub(r"^([A-Z][A-Z'. &]{4,40}\s?:\s?[—–-])\s+(?=\S)", r"\1\n", plain)
        if not HOUSE_RE.match(plain):
            # A heading run into the first entry: "… MAP O 9. entrance to Leadenhall bldgs".
            plain = re.sub(r"(\bMAP\s+[A-Z]\s?\d+(?:\s*,\s*[A-Z]\s?\d+)*\.)\s+(?=[A-Za-z0-9])",
                           r"\1\n", plain, count=1)
        # "… here is Drummond crescent. 72 Gould John": the marker, then a house.
        plain = re.sub(r"(\bhere\s+(?:is|are)\s+[^.\d]{3,60}?\.+)\s+(?=\d+[A-Za-z]?,?\s)", r"\1\n", plain)
        for piece in re.split(r"\n|(?=\b(?:NORTH|SOUTH|EAST|WEST) SIDE\.)|(?=\.{3,}\s*here\s+(?:is|are)\b)"
                              r"|(?<=\.\.\.)\s+(?=\d)", plain):
            piece = piece.strip()
            if not re.search(r"[A-Za-z0-9]", piece):
                continue
            for run in split_house_run(piece):
                out.append((run, bold, italic))
    # A heading wrapped at a hyphen: "Paternoster row, 4A Cheap-" / "side (E.C.) (CITY) …".
    joined = []
    for text, bold, italic in out:
        if joined:
            a = joined[-1][0]
            if len(a) < 70 and not HOUSE_RE.match(a) and re.match(r"^[A-Z][a-z]", a) \
                    and re.match(r"^[a-z]", text) and not text.startswith("here ") \
                    and not DISTRICT_RE.search(a) and not CITY_RE.search(a) \
                    and (DISTRICT_RE.search(text[:80]) or CITY_RE.search(text[:80])) \
                    and (a.endswith("-") and "," in a or re.search(
                        r"\b(?:from|to|and|&|of|near|nr\.|,)\s+(?:[\w'’.]+\s+){0,3}[\w'’.]+$", a)
                        and STREET_TYPE_RE.match(re.split(r"[,(]", a, 1)[0].strip() + " ")):
                joined[-1] = ((a[:-1] if a.endswith("-") else a + " ") + text,
                              joined[-1][1], joined[-1][2])
                continue
        joined.append((text, bold, italic))
    return joined


RUN_RE = re.compile(r"\s(?=\d+[A-Za-z½]?(?:,?\s*(?:&|to|,)\s*\d+[A-Za-z½]?)*,?\s+[A-Z][A-Za-z])")


def split_house_run(text):
    """Split '1 Gray Phillip 2 Knight John' into one line per house. Only lines that start
    with a house number, and never at a number after a comma, 'to', '&' or 'and'."""
    cuts = [m.start() for m in RUN_RE.finditer(text)
            if not re.search(r"(?:,|\bto|&|\band|\bNos?\.|\bNo\.|\()\s*$", text[:m.start()])
            and text.count("(", 0, m.start()) == text.count(")", 0, m.start())]
    # A line that does not open with a house number ("NORTH SIDE. 46 Kennett …", "METROPOLITAN
    # RAILWAY STATION Spiers & Pond … 2 Salvation Army …") is cut only when it holds a run.
    led = HOUSE_RE.match(SIDE_RE.sub("", text))
    if not cuts or not led and len(cuts) < 2:
        return [text]
    out, last = [], 0
    for c in cuts:
        out.append(text[last:c].strip())
        last = c
    out.append(text[last:].strip())
    return [o for o in out if o]


def is_street_heading(text, label):
    if HOUSE_RE.match(text):
        return False
    if CONT_RE.search(text) and (text.isupper() or label == "Section-Header" or len(text) < 60):
        return True
    return bool(DISTRICT_RE.search(text) or CITY_RE.search(text)) and len(text) < 260


ABBREV = {"st": "street", "rd": "road", "la": "lane", "pl": "place", "ter": "terrace",
          "sq": "square", "gro": "grove", "gdns": "gardens", "cres": "crescent", "ct": "court",
          "crt": "court", "bldgs": "buildings", "av": "avenue", "ave": "avenue", "yd": "yard",
          "cotts": "cottages", "grn": "green", "pk": "park", "ho": "house", "mkt": "market",
          "grdns": "gardens", "gds": "gardens", "bdgs": "buildings", "mans": "mansions",
          "chmbrs": "chambers", "cresc": "crescent", "terr": "terrace"}
BUILDING_WORD_RE = re.compile(r"\b(?:HOUSE|BUILDINGS?|BLDGS|MANSIONS?|CHAMBERS|EXCHANGE|HALL|OFFICES|"
                              r"ARCADE|DWELLINGS|STATION|HOTEL|INN)\.?$")


def street_key(name):
    """Lower-case key with abbreviations expanded: 'Fenchurch st.' == 'FENCHURCH STREET'."""
    words = re.sub(r"[^a-z0-9' &]", " ", name.lower().replace("—", " ")).split()
    words = [ABBREV.get(w, w) for w in words]
    if words and words[0] in ("street",):  # leading 'St.' is Saint
        words[0] = "saint"
    return " ".join(words).replace("'s", "s").replace("'", "")


def street_name(text):
    """Street as printed up to its first comma or bracket, and cut after the street-type word."""
    full = CONT_RE.sub("", re.split(r"[,(]", text, 1)[0]).strip(" .")
    m = STREET_TYPE_RE.match(full)
    return (m.group(1).strip(" ") if m else full), full


def split_name_trade(body):
    """Return (name, trade, method)."""
    m = None
    for m in FIRM_END_RE.finditer(body):
        pass
    if m and m.end() < len(body) - 1:
        name = body[:m.end()].strip(" ,")
        trade = body[m.end():].strip(" ,")
        if trade and trade[0].islower():
            return name, trade, "firm_ending"
    cut = abbrev_cut(body)
    if ", " in body and (cut is None or body.index(", ") < cut):
        name, trade = body.split(", ", 1)
        return name.strip(), trade.strip(), "first_comma"
    if cut is not None:
        return body[:cut].strip(), body[cut:].strip(), "after_abbrev"
    return body.strip(), "", "no_trade"


NAME_PARTICLES = {"jun.", "sen.", "de", "du", "la", "le", "van", "von", "der", "of", "and", "the",
                  "for", "et", "des", "di", "del"}


def abbrev_cut(body):
    """Where the name ends when it closes on an abbreviation and so takes no comma:
    'Ling Mrs. Elizth. | chandler's shop', 'Moore C. C. & T. | auctioneers'. None if not so."""
    for m in re.finditer(r"(?<=[\w)]\.)\s+(?=([a-z][\w'.-]*))", body):
        if m.group(1) in NAME_PARTICLES:
            continue
        before = body[:m.start()]
        if any(t[:1].islower() and t not in NAME_PARTICLES for t in before.split()[1:]) \
                or before.count("(") > before.count(")") or len(before) < 4:
            return None
        return m.end()
    return None


def parse(files, first_page):
    rows = []
    stats = Counter()
    street = {"street": "", "street_full": "", "district": "", "heading": "", "map": ""}
    side = cross = ""
    since_heading = 0
    seen = {}  # street name (lower) -> its last full heading, for "—continued." pages
    buildings = {}  # named building -> the street it stands in, for its "—continued." pages
    for f in files:
        piece = os.path.basename(os.path.dirname(os.path.dirname(f)))
        for line in open(f, encoding="utf-8"):
            page = json.loads(line)
            pdf_page = page["pdf_page"]
            if pdf_page < first_page:
                continue
            if page.get("error"):
                stats["page_error"] += 1
            printed = ""
            for b in page["blocks"]:
                if b["label"] in ("Page-Header", "Page-Footer"):
                    t = html.unescape(re.sub(r"<[^>]+>", "", b["content"])).strip()
                    if t.isdigit():
                        printed = t
            for bi, b in enumerate(page["blocks"]):
                if b["label"] in ("Page-Header", "Page-Footer", "Image", "Caption"):
                    continue
                for text, bold, italic in lines_of(b["content"]):
                    stats["lines"] += 1
                    mm = MAP_RE.search(text)
                    if mm and len(text) < 30 and mm.start() < 2:
                        street["map"] = mm.group(1)
                        continue
                    sm = SIDE_RE.match(text)
                    if sm:
                        side = sm.group(1).upper()
                        cross = ""
                        text = text[sm.end():].strip()
                        if not text:
                            continue
                    cm = CROSS_RE.search(text)
                    if cm and cm.start() < 5:
                        cross = (cm.group(1) or cm.group(2)).strip(" .*")
                        rows.append(row(piece, pdf_page, printed, bi, street, side, cross,
                                        "cross_street", "", text, cross, "", "marker", bold, italic))
                        stats["cross_street"] += 1
                        continue
                    if CONT_RE.search(text) and not HOUSE_RE.match(text) and len(text) < 80:
                        name, full = street_name(text)
                        key = street_key(name)
                        if key == street_key(street["street"]):
                            stats["continued"] += 1
                            continue
                        if key not in seen:
                            # A building inside a street ("GRESHAM BUILDINGS—continued."), or an
                            # OCR slip in the name ("CHAPSIDE" for Cheapside).
                            if key in buildings:
                                street = dict(buildings[key])
                                side = cross = ""
                                stats["continued_building"] += 1
                                continue
                            cur_key = street_key(street["street"])
                            if difflib.SequenceMatcher(None, key, cur_key).ratio() >= 0.7:
                                stats["continued_fuzzy_current"] += 1
                                continue
                            near = difflib.get_close_matches(key, list(buildings), 1, 0.8)
                            if near:
                                street = dict(buildings[near[0]])
                                side = cross = ""
                                stats["continued_fuzzy_building"] += 1
                                continue
                            near = difflib.get_close_matches(key, list(seen), 1, 0.88)
                            if near:
                                key = near[0]
                                stats["continued_fuzzy_seen"] += 1
                            elif BUILDING_WORD_RE.search(name.upper()) and street["street"]:
                                # A building whose own heading was not read: it stands in the
                                # street the page before ended on.
                                buildings[key] = dict(street)
                                stats["continued_assumed_building"] += 1
                                continue
                            else:
                                stats["continued_unknown"] += 1
                        if True:
                            last = seen.get(key, {})
                            street = {"street": last.get("street", name),
                                      "street_full": last.get("street_full", full),
                                      "district": last.get("district", ""),
                                      "heading": last.get("heading", text),
                                      "map": last.get("map", "")}
                            side = cross = ""
                            stats["continued_new_street"] += 1
                        else:
                            stats["continued"] += 1
                        continue
                    if text.startswith("(") and DISTRICT_RE.match(text) or CITY_RE.match(text):
                        # District printed on the line after the street name: join them.
                        prev = rows[-1] if rows else None
                        if prev and prev["piece"] == piece and not prev["house_no"] and \
                                prev["kind"] in ("entry", "building"):
                            rows.pop()
                            stats[prev["kind"]] -= 1
                            stats["split_" + prev["split"]] -= 1
                            stats["joined_heading"] += 1
                            text = prev["entry_text"].rstrip(" ,") + " " + text
                        else:
                            stats["heading_without_name"] += 1
                        name, full = street_name(text)
                        if not name:
                            name, full = street["street"], street["street_full"]
                        dm = DISTRICT_RE.search(text)
                        street = {"street": name, "street_full": full,
                                  "district": norm_district(dm.group(1)) if dm else "E.C.",
                                  "heading": text,
                                  "map": MAP_RE.search(text).group(1) if MAP_RE.search(text) else ""}
                        side = cross = ""
                        since_heading = 0
                        seen[street_key(street["street"])] = dict(street)
                        stats["streets"] += 1
                        continue
                    note = POSTAL_NOTE_RE.search(text) and not HOUSE_RE.match(text)
                    codes = []
                    if note:
                        for c in NOTE_CODE_RE.findall(text):
                            if c not in codes:
                                codes.append(c)
                    if note and codes and (text.startswith("[") or since_heading == 0
                                           and not DISTRICT_RE.search(text[:60])
                                           and not re.match(r"^[A-Z][a-z]", text)):
                        # "[From 1 to 227 … (N.W.) postal district, & from 229 … (N.) postal district.]"
                        street["district"] = " & ".join(codes)
                        street["heading"] += " " + text
                        seen[street_key(street["street"])] = dict(street)
                        stats["district_note"] += 1
                        continue
                    no_map = MAP_LIST_RE.sub("", text)
                    if (bold or b["label"] == "Section-Header") and is_street_heading(text, b["label"]) \
                            or (not HOUSE_RE.match(text)
                                and (DISTRICT_RE.search(text[:120]) or CITY_RE.search(text[:120]))
                                and re.match(r"^[A-Z]", text) and no_map.count(",") <= 4
                                and len(text) < 200 and (b["label"] != "List-Group" or (
                                    DISTRICT_RE.search(text[:60]) and STREET_TYPE_RE.match(
                                        re.split(r"[,(]", text, 1)[0].strip() + " ")))) \
                            or (note and codes and re.match(r"^[A-Z][a-z]", text) and len(text) < 320) \
                            or (PLAIN_HEADING_RE.match(text) and len(text) < 120
                                and not text.lower().startswith("here ")):
                        name, full = street_name(text)
                        dm = DISTRICT_RE.search(text)
                        street = {"street": name, "street_full": full,
                                  "district": " & ".join(codes) if note and codes else
                                  norm_district(dm.group(1)) if dm else
                                  ("E.C." if CITY_RE.search(text) else ""),
                                  "heading": text, "map": (MAP_RE.search(text).group(1)
                                                           if MAP_RE.search(text) else "")}
                        side = cross = ""
                        since_heading = 0
                        seen[street_key(street["street"])] = dict(street)
                        stats["streets"] += 1
                        continue
                    if since_heading == 0 and re.match(r"^(?:from|to|and|&|between|near|nr\.)\s", text):
                        street["heading"] += " " + text
                        stats["heading_continuation"] += 1
                        continue
                    if text.lower().startswith("see ") and italic:
                        continue
                    hm = HOUSE_RE.match(text)
                    house = hm.group(1) if hm else ""
                    body = text[hm.end():] if hm else text
                    body_italic = italic or bool(re.match(r"^\s*\*", body))
                    if not hm and body.isupper() and len(body) > 3 and (
                            bold or re.search(r":\s*[—–-]*$", body)):
                        kind = "building"
                        name, trade, method = body, "", "building"
                        if street["street"]:
                            buildings[street_key(re.sub(r"[:\s—–-]+$", "", body))] = dict(street)
                    elif body_italic and ", " in body:
                        kind = "institution"
                        name, rest = body.split(", ", 1)
                        trade, method = rest, "italic_name"
                    else:
                        kind = "entry"
                        name, trade, method = split_name_trade(body)
                    if not street["street"]:
                        stats["before_first_street"] += 1
                    since_heading += 1
                    rows.append(row(piece, pdf_page, printed, bi, street, side, cross, kind, house,
                                    text, name, trade, method, bold, italic))
                    stats[kind] += 1
                    stats["split_" + method] += 1
    return rows, stats


def row(piece, pdf_page, printed, block, street, side, cross, kind, house, text, name, trade,
        method, bold, italic):
    return {
        "piece": piece, "pdf_page": pdf_page, "printed_page": printed, "block": block,
        "street": street["street"], "street_key": street_key(street["street"]),
        "street_full": street["street_full"], "district": street["district"], "map_ref": street["map"],
        "side": side, "after_cross_street": cross, "kind": kind, "house_no": house,
        "name": name, "trade": trade, "split": method, "bold": int(bold), "italic": int(italic),
        "entry_text": text, "street_heading": street["heading"],
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--ocr", required=True, help="directory holding <prefix>_pNNNNN piece dirs")
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--first-page", type=int, default=1, help="first PDF page of street text")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(a.ocr, a.prefix + "_p*", "*", "*_layout.jsonl")))
    if not files:
        sys.exit("no layout files under " + a.ocr)
    rows, stats = parse(files, a.first_page)
    for i, r in enumerate(rows, 1):
        r["row_id"] = "%s_%06d" % (a.prefix, i)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    cols = ["row_id"] + [k for k in rows[0] if k != "row_id"]
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    pages = {r["pdf_page"] for r in rows}
    print(f"{len(files)} pieces, {len(pages)} pages, {len(rows)} rows -> {a.out}")
    for k, v in sorted(stats.items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
