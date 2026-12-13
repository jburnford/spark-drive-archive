#!/usr/bin/env python3
"""Parse the Commercial section of the Post Office London Directory (Chandra OCR) into rows.

An entry opens with the name in bold, then trade(s), address and postal district:
  **Jacobs Abraham**, boot & shoe manufacturer, 292A, Cable street E
Lines that do not open with bold text continue the entry before them.

Each row keeps the entry as printed (`entry_text`); `trade`, `address` and `district`
are a best-effort reading. The scans are CC BY-NC, so output stays outside the repo.

Usage:
  python3 scripts/parse_po_directory_commercial.py \
      --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
      --prefix po_london_1895_p3_commercial \
      --out /home/jic823/oe_sources/london_directories/parsed/po_london_1895_commercial.tsv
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
from parse_po_directory_street import split_name_trade  # noqa: E402

DISTRICT_END_RE = re.compile(r"[\s,.]+((?:E|W)\s?\.?\s?C|N\s?\.?\s?[WE]|S\s?\.?\s?[EW]|E|N|W|S)\.?\s*$")
# Address starts at the first segment that opens with a house number or a numbered range.
ADDR_START_RE = re.compile(r",\s+(?=\d+[A-Za-z½]?\b|Nos?\.\s*\d)")
PLACE_WORD_RE = re.compile(
    r",\s+(?=[A-Z][^,]*\b(?:street|st\.|road|rd\.|lane|la\.|place|pl\.|square|sq\.|yard|court|"
    r"buildings|wharf|works|mills|terrace|row|hill|market|exchange|chambers|house|wall|walk|"
    r"green|gardens|mews|passage|alley|quay|dock)\b)")


NUM_RUN = r"\d+[A-Za-z½]?(?:\s*(?:&|,|to)\s*\d+[A-Za-z½]?)*"
COMPLETE_RE = re.compile(
    r"(?:(?:^|[\s,.])(?:(?:E|W)\s?\.?\s?C|N\s?\.?\s?[WE]|S\s?\.?\s?[EW]|E|N|W|S)\.?"
    r"|T\s?\.?\s?[AN]\.?\s+(?:[\"“”][^\"“”]*[\"“”]|\S*[\"”]|[\d,]+)|\b[Ss]ee\s+.+|\))\s*[;.]?\s*$")


DC = (r"(?:E\s?C|W\s?C|N\s?W|N\s?E|S\s?E|S\s?W|[EW](?!\s?C\b)|N(?!\s?[WE]\b)|"
      r"S(?!\s?[EW]\b))")
OPEN_END_RE = re.compile(r"(?:[,;:&(—–]|\band|(?<!\b1[5-8]\d)\d|\bSt\.|\bGt\.|\bthe|\bof|\bto|\bfor|"
                         r"\bat|\bby|\bFor|-)\s*$")
TELE_LINE_RE = re.compile(r"^[\"“(]?\s*[TI]\s?\.?\s?[AN]\b")
DISTRICT_LED_RE = re.compile(r"^(?:[EW]\s?C|N\s?[WE]|S\s?[EW]|[ENSW])\.?(?:\s*[&;,(—–]|\s*$)")
NAME_LED_RE = re.compile(r"^[\"'‘“]?(?:(?:van|von|de|du|le|la|da|der|den|ten)\s+)*[A-Z][\w'’-]*"
                         r"(?:,|\s+(?:&|\(|[A-Z]))")
# Where one entry stops inside a line: a district, or a telegraph/telephone note.
RUN_CUT_RE = re.compile(
    r"(?:(?<=[\s.])" + DC + r"\.?|T\s?[AN]\s+(?:[\"“][^\"”]*[\"”]|[\d,]+)[.)]?)\s+(?=[\"'‘“]?[A-Z])")


def name_key(text):
    """Sort key of an entry's first word: letters only, upper case."""
    t = re.sub(r"^[^A-Za-z]+", "", text)
    t = re.sub(r"^(?:The)\s+", "", t)
    return re.sub(r"[^A-Z]", "", re.split(r"[\s,]", t, 1)[0].upper()) if t else ""


def split_run(text):
    """Split a line that holds several entries. The section is in strict alphabetical order,
    so a cut is made after a district (or a T A / T N note) only when the words after it
    open like a name whose first letters match the entry before:
      '… Walworth SE Johnson Richd. engr. …' -> two entries."""
    out, last = [], 0
    for m in RUN_CUT_RE.finditer(text):
        nxt, sofar = text[m.end():], text[last:m.start()]
        if not NAME_LED_RE.match(nxt) or TELE_LINE_RE.match(nxt):
            continue
        k, k0 = name_key(nxt), name_key(sofar)
        if len(k) < 2 or k[:2] != k0[:2] and not (k[:1] == k0[:1] and k >= k0 and ", " in nxt[:60]):
            continue
        if not re.search(r"[,\d]", sofar) or sofar.count("(") > sofar.count(")"):
            continue
        if re.search(r"(?:&|\band)\s*$", sofar):
            continue
        out.append(text[last:m.end()].strip())
        last = m.end()
    out.append(text[last:].strip())
    return [o for o in out if o]


def entries_of(content):
    """Yield [text, bold_name, boundary] per entry.

    The print marks names in bold and indents run-on lines; the OCR keeps the bold on some
    pages only and never the indent. A line opens a new entry when it opens with bold; when
    the entry before it is complete (ends with a postal district, a T A/T N number, a 'see'
    reference or a bracket) and the line starts with a capital; or when the entry before it
    ends without a district (provincial firms) and the line opens like a name in
    alphabetical step with it. Lines holding several entries are cut by split_run.
    """
    content = re.sub(r"</?(?:h\d|p)[^>]*>", "\n", content)
    cur = None
    for raw in re.split(r"<br\s*/?>|\n", content):
        raw = raw.strip()
        if not raw:
            continue
        whole = html.unescape(re.sub(r"<[^>]+>", "", raw)).strip()
        if not whole:
            continue
        m = re.match(r"^<b>(.*?)</b>", raw)
        for n, plain in enumerate(split_run(whole)):
            why = ""
            if n:
                why = "run_piece"
            elif m:
                why = "bold"
            elif cur is None:
                why = "first"
            elif TELE_LINE_RE.match(plain) or DISTRICT_LED_RE.match(plain):
                why = ""
            elif COMPLETE_RE.search(cur[0]) and re.match(r"^[A-Z'\"‘“]", plain):
                why = "complete"
            elif not OPEN_END_RE.search(cur[0]) and cur[0].count("(") <= cur[0].count(")") \
                    and NAME_LED_RE.match(plain) and re.search(r", |\. ", plain):
                k, k0 = name_key(plain), name_key(cur[0])
                if k and k[:3] == k0[:3]:
                    why = "alphabetical"
                elif k[:1] == k0[:1] and k >= k0 and ", " in plain and len(cur[0]) > 40 and \
                        re.match(r"^[A-Z][\w'-]+\s+[A-Z(&]", plain) and not plain.startswith(
                            ("Upper ", "Lower ", "Great ", "Little ", "Old ", "New ")):
                    why = "name_like"
            if why:
                if cur:
                    yield cur
                name = ""
                if m and not n:
                    name = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip(" ,")
                cur = [plain, name, why]
            else:
                cur[0] = cur[0][:-1] + plain if cur[0].endswith("-") and \
                    not cur[0].endswith((" -", "—-")) else cur[0] + " " + plain
    if cur:
        yield cur


def norm(code):
    code = re.sub(r"[\s.]", "", code)
    return {"EC": "E.C.", "WC": "W.C.", "NW": "N.W.", "NE": "N.E.", "SE": "S.E.",
            "SW": "S.W."}.get(code, code + ".")


TELE_RE = re.compile(r"(?:\s*[—–-]+\s*|\s+\(?)(T\s?\.?\s?[AN]\b\.?\s*[\"“”\d{].*)$")
SEE_ADVERT_TAIL_RE = re.compile(r"[.\s]+(?:For\s+Directors[^.]*?)?\b[Ss]ee\s+(?:our\s+)?adv.*$")
ADDR_AFTER_ABBREV_RE = re.compile(r"(?<=[A-Za-z]\.)\s+(?=" + NUM_RUN + r",?\s+[A-Z])")


CAPS_PREFIX_RE = re.compile(
    r"^((?:[A-Z][\w'’.-]*|&)(?:\s+(?:[A-Z][\w'’.-]*|\([A-Z][a-z]+\.?\)|&))*)\s+(?=[a-z'‘]\w)")
NAME_NUM_RE = re.compile(r"\s(?=" + NUM_RUN + r",?\s+[A-Z])")
SEE_TAIL_RE = re.compile(r"[,.]?\s+\bsee\s+(?=[A-Z(])")
PARTICLES = {"jun.", "sen.", "de", "du", "la", "le", "van", "von", "der", "of", "and", "the",
             "for", "et", "y", "des", "di", "del", "à", "d'", "&c."}
NAME_ABBREV_CUT_RE = re.compile(r"(?<=[\w)]\.)\s+(?=(['‘\"“(]?[a-z][\w'.-]*|['‘\"“][A-Z]|\d))")


def cut_name(head):
    """Name and what follows when the name ends in an abbreviation and so takes no comma:
    'Prince Albt. | chimney sweep. 44 White Hart st', 'Waller & Co. | chrm. lithogrphrs.',
    'Slingsby Edwd. Jas. | 'Duke of Suffolk' P.H.'. Returns (name, rest, method or '')."""
    for m in NAME_ABBREV_CUT_RE.finditer(head):
        nxt = m.group(1)
        if nxt in PARTICLES or m.start() < 3:
            continue
        before = head[:m.start()]
        if before.count("(") > before.count(")") or re.search(r"\b(?:St|Gt|Mrs|Dr|Rev)\.$", before):
            continue
        if any(t[:1].islower() and t not in PARTICLES for t in before.split()[1:]):
            return "", "", ""  # already past the name
        return before.strip(), head[m.end():].strip(), "after_abbrev"
    return "", "", ""


def split_entry(text, name):
    """Return (trade, address, district, telegraph, method)."""
    rest = text[len(name):].lstrip(" ,") if name and text.startswith(name) else text
    if rest.lower().startswith("see "):
        return rest, "", "", "", "see_ref"
    tele = ""
    tm = TELE_RE.search(rest)
    if tm:
        tele, rest = tm.group(1).strip(), rest[:tm.start()]
    rest = SEE_ADVERT_TAIL_RE.sub("", rest)
    district = ""
    dm = DISTRICT_END_RE.search(rest)
    if dm:
        district = norm(dm.group(1))
        rest = rest[:dm.start()]
    else:
        # No district at the end (a second, provincial address follows): take the first printed.
        im = re.search(r"(?<=[a-z.'’)])\s(" + DC + r")\b(?=\.?\s*(?:[&;,(—–]|and\b))", rest)
        if im:
            district = norm(im.group(1))
    if re.match(r"\d+[A-Za-z½]?[,\s]", rest):
        return "", rest.strip(" ,"), district, tele, "number_first"
    for rx, how in ((ADDR_START_RE, "number"), (ADDR_AFTER_ABBREV_RE, "number_after_abbrev"),
                    (PLACE_WORD_RE, "place_word"), (NAME_NUM_RE, "number_no_comma")):
        am = rx.search(rest)
        if am:
            return rest[:am.start()].strip(" ,"), rest[am.end():].strip(" ,"), district, tele, how
    sm = SEE_TAIL_RE.search(rest)
    if sm and not district:
        return rest.strip(" ,"), "", "", tele, "see_ref"
    return rest.strip(" ,"), "", district, tele, "no_address"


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
    rows, stats, pages = [], Counter(), set()
    started = False
    for f in files:
        piece = os.path.basename(os.path.dirname(os.path.dirname(f)))
        for line in open(f, encoding="utf-8"):
            page = json.loads(line)
            if page["pdf_page"] < a.first_page:
                continue
            pages.add(page["pdf_page"])
            printed = guide = ""
            codes = len(re.findall(r"[a-z.]\s" + DC + r"\b", re.sub(r"<[^>]+>", " ", " ".join(
                b["content"] for b in page["blocks"]))))
            started = started or codes >= 20  # index pages before the listing carry no districts
            for b in page["blocks"]:
                if b["label"] in ("Page-Header", "Page-Footer"):
                    t = html.unescape(re.sub(r"<[^>]+>", "", b["content"])).strip()
                    if t.isdigit():
                        printed = t
                    elif re.fullmatch(r"[A-Z]{2,4}\s*[—–-]\s*[A-Z]{2,4}", t):
                        guide = t
            for bi, b in enumerate(page["blocks"]):
                if b["label"] in ("Page-Header", "Page-Footer", "Image", "Caption"):
                    continue
                for text, name, boundary in entries_of(b["content"]):
                    if name:  # the OCR's bold may run past the name into the trade
                        name = re.split(r",\s+(?=[a-z'‘(])", name)[0]
                    name_from = "bold" if name else ""
                    parsed = text  # entry_text stays as printed; the split reads this copy
                    if not name:
                        segs = text.split(", ")
                        head = segs[0]
                        # Partnership names carry commas: "Simpson, Palmer & Winder, solicitors".
                        i = 1
                        while i < len(segs) - 1 and re.match(r"^[A-Z][\w'-]+(?:\s+[A-Z][\w'.-]*)*\s*(?:&|$)",
                                                             segs[i]) and ("&" in segs[i] or "&" in segs[i + 1][:40]) \
                                and not re.match(r"^\d", segs[i]):
                            head += ", " + segs[i]
                            if "&" in segs[i]:
                                break
                            i += 1
                        nm, tr, how = cut_name(head)
                        if not how and len(segs) > 1:
                            nm, tr, how = split_name_trade(head)
                        if not how or how == "no_trade" and len(segs) == 1:
                            cm = CAPS_PREFIX_RE.match(head)
                            if cm:
                                nm, tr, how = cm.group(1), head[cm.end():], "caps_prefix"
                        if how and (len(segs) > 1 or how != "no_trade"):
                            name, name_from = nm, "text_" + how
                            if tr:  # trade ran on from the name without a comma
                                parsed = nm + ", " + tr + text[len(head):]
                    trade, address, district, tele, method = split_entry(parsed, name)
                    kind = "entry" if name else "other_line"
                    stats["name_" + (name_from or "none")] += 1
                    stats[kind] += 1
                    stats["split_" + method] += 1
                    rows.append({
                        "piece": piece, "pdf_page": page["pdf_page"], "printed_page": printed,
                        "guide_words": guide, "block": bi, "kind": kind, "name": name,
                        "name_from": name_from,
                        "trade": trade, "address": address, "district": district, "telegraph": tele,
                        "split": method, "boundary": boundary,
                        "flag": "" if started else "front_matter", "entry_text": text,
                    })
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


if __name__ == "__main__":
    main()
