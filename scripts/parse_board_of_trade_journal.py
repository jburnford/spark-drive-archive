#!/usr/bin/env python3
"""Sort The Board of Trade Journal (ocr_15, Chandra 2 OCR) into dated items, each with its section, place and quoted source.

    python3 scripts/parse_board_of_trade_journal.py --ocr-root <ocr_15> [--to 1914] [--out build/botj]

The section comes from the page's running head ("258 GENERAL TRADE NOTES. [Mar. 1897.") or, in the weekly issues, from the line under
it, and changes within a page at a heading that names a section. Sections fall into classes: `read` (news of producing countries, goods
and industries), `openings` (openings for British trade: export markets), `tariff`, `returns` (statistical tables), `notices` (lists of
publications, advertisements, labour, bankruptcy, post office). Nothing is thrown away: every item is written with its class.
Tables are left out of the text and counted. Pages in ocr_15's known_faults.tsv are skipped.

Output (derived, not committed; rerun as ocr_15 grows):
  botj_items.jsonl.gz   one item per heading: item_id, volume_id, date, page_from, page_to, section, class, place, title, quoted_from,
                        words, tables, text
  botj_coverage.tsv     every issue expected to --to, and whether we have it. An issue we lack says nothing about the news.
"""
import argparse, csv, datetime, glob, gzip, json, re
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = re.compile(r"^(\d+)-{20,}\s*$")
HEAD = re.compile(r"^(#{1,6})\s+(.+)$|^\*\*([^*]{3,110})\*\*\.?$")
MONTH = r"(jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\.?"
# order matters: the first pattern that matches names the section
SECTIONS = [
    ("openings", "Openings for British Trade", r"openings? for british trade|enquiries as to|(canadian|home|colonial) enquiries|commercial intelligence branch|trade enquiry offices|articles in demand|tenders (invited|for)|exhibitions?$"),
    ("tariff", "Tariff Changes", r"tariff changes|customs (regulations|decisions|tariff|duties)|customs and excise|valuation tariff|\btariffs?\b"),
    ("notices", "Advertisements", r"advertisements"),
    ("notices", "Government Publications", r"government publications|(foreign|colonial) office (and|etc|reports)|parliamentary publications|publications of the board|list of (diplomatic|colonial|principal)|treaty series|annual series|miscellaneous series|newspapers and periodicals|foreign and colonial publications|books received"),
    ("returns", "Statistical Tables", r"statistical tables?|cotton returns|corn prices|fishery statistics|(alien )?immigration|emigration|periodical returns|bankruptcy|foreign trade of the united kingdom|trade returns|imports of agricultural produce|summary of (imports|exports)|value of the (imports|exports)"),
    ("notices", "Board of Trade Notices", r"board of trade notices|quarantine notices|post office|labour market|unemploy|insurance act|authorised gas|weights and measures|patents? (act|law)|chambers? of commerce|merchant shipping|notice to|^contents|^index|journal index"),
    ("read", "Diplomatic and Consular Reports", r"extracts from diplomatic|diplomatic and consular reports"),
    ("read", "Recent Trade Blue Books", r"blue ?books"),
    ("read", "Trade Notes", r"general trade notes|miscellaneous trade notices|^trade notes"),
    ("read", "Minerals, Metals and Machinery", r"min(erals|ing),? (metals )?(and|&) machinery|mining,? metals|minerals,? metals|^mining|metals and machinery"),
    ("read", "Yarns and Textiles", r"yarns and textiles|textiles and textile"),
    ("read", "Agriculture", r"agricultur(e|al) (and|&) forest|^agriculture"),
    ("read", "Shipping and Transport", r"(railways,? )?shipping (and|&) transport|^shipping"),
    ("read", "British Trade Abroad", r"british trade abroad"),
    ("read", "Miscellaneous", r"^miscellaneous"),
]
SECTIONS = [(c, n, re.compile(p)) for c, n, p in SECTIONS]
PLACES = ("united kingdom|british india|india|ceylon|burma|straits settlements|malay|hong ?kong|canada|dominion|newfoundland|australia|commonwealth|victoria|"
    "new south wales|queensland|tasmania|new zealand|fiji|south africa|cape|natal|transvaal|orange river|rhodesia|egypt|sudan|soudan|nigeria|lagos|gold coast|sierra leone|"
    "gambia|uganda|zanzibar|mauritius|seychelles|west indies|jamaica|trinidad|barbados|british guiana|british honduras|bahamas|bermuda|cyprus|malta|gibraltar|russia|finland|"
    "sweden|norway|denmark|iceland|germany|netherlands|holland|belgium|luxemburg|france|algeria|tunis|morocco|madagascar|senegal|spain|portugal|azores|madeira|italy|sicily|austria|"
    "hungary|bosnia|servia|roumania|bulgaria|greece|crete|turkey|ottoman|syria|asia minor|persia|china|japan|formosa|manchuria|mongolia|siberia|poland|tripoli|eritrea|somali|cameroon|kamerun|togo|dahomey|ivory coast|french guinea|german|nyasaland|swaziland|basutoland|bechuanaland|leeward|windward|grenada|st[.] |saint |guadeloupe|martinique|reunion|montenegro|arabia|aden|muscat|afghanistan|nepal|tibet|sarawak|federated malay|falkland|papua|dutch guiana|surinam|curacao|dominican|switzerland|corea|korea|siam|indo-?china|annam|cochin|java|"
    "dutch (east )?indies|sumatra|borneo|philippine|united states|hawaii|cuba|porto rico|hayti|san domingo|mexico|guatemala|honduras|salvador|nicaragua|costa rica|panama|colombia|"
    "venezuela|ecuador|peru|bolivia|chili|chile|argentin|uruguay|paraguay|brazil|congo|angola|mozambique|east africa|west africa|liberia|abyssinia|samoa|tonga|new caledonia|new guinea")
# a heading that is only a country: "FRANCE (ALGERIA)", "REPUBLIC OF COLOMBIA", never "THE TRADE OF MOZAMBIQUE"
PLACE = re.compile(rf"^(?:(?:the )?(?:republic|dominion|commonwealth|union|kingdom|colony|empire|state) of |argentine |south |north |northern |southern |western |eastern |british |"
                   rf"french |portuguese |spanish |new )?({PLACES})", re.I)
# whom the item quotes, so that one report printed twice is not taken for two witnesses
SOURCE = [
    ("us consul", r"\b(?:United States|American)(?:'|’)? (?:Vice-)?Consul(?:-General)? (?:at|in) [^.,]{0,40}|\bUnited States Consular Reports?"),
    ("consul", r"\b(?:H\.?\s?M\.?'?s?\.?|Her Majesty's|His Majesty's|British|Acting|Acting British)?\s*(?:Consul(?:-General)?|Vice-Consul|Commercial Agent|Commercial Attach[ée]|Trade Commissioner|Minister|Ambassador|Charg[ée] d'Affaires|Secretary of (?:Legation|Embassy))\s+(?:at|in|for)\s+(?:the\s+)?[A-Z][\w.\-]+"),
    ("consul", r"\b(?:Consul(?:ar)?(?:-General)?|Foreign Office) [Rr]eports?\b|\bdespatch(?:es)?\b[^.]{0,80}\b(?:Consul|Minister|Governor|Ambassador)"),
    ("paper", r"\b[Tt]he \*[^*]{4,70}\*|\b(?:says|writes|states) (?:the|a) \*[^*]{4,70}\*|\*[^*]{4,70}\* (?:says|states|publishes|reports|of (?:the )?\d)"),
    ("report", r"\b(?:[Aa]nnual [Rr]eport|[Rr]eport|[Bb]lue ?[Bb]ook|[Aa]ccording to)\b[^.]{0,90}"),
]
SOURCE = [(k, re.compile(p)) for k, p in SOURCE]
# italics also mark plants, goods and laws: a paper is a name in capitals that is not a species, a railway or this Journal
NOT_PAPER = re.compile(r"Board of Trade Journal|Native States|Steamers|Line\b|^(?:Journal|Gazette|Bulletins?|Zeitschrift)$|(?:ensis|oides)$|^[A-Z][a-z]+(?:a|us|um|is|es) [a-z]+$")


def paper_name(s):
    """The paper's name without "the", "says" or a date; empty if the italics are not a paper."""
    s = re.sub(r"^(?:(?:says|writes|states|the|a) )+", "", s, flags=re.I)
    s = re.sub(r" (?:says|states|publishes|reports|of (?:the )?\d+)$", "", s)
    last = s.split()[-1] if s else ""
    return s if s[:1].isupper() and not NOT_PAPER.search(s) and (last != last.lower() or re.search(r"[A-Z].* [A-Z]", s)) else ""


def plain(s):
    s = re.sub(r"<[^>]+>|[*#_\\]", "", s)
    return re.sub(r"\s+", " ", s).strip(" .—-")


def section(line):
    """(class, name) if the line names a section, else None."""
    t = plain(line).lower()
    t = re.sub(rf"\[?\b{MONTH}\s*(\d+,?\s*)?\d{{4}}\.?\]?|^\d+\s*|\s*\d+$|^[ivxlc]+\s*[.—–-]+\s*|[—–-]?\s*\bcont(inued|d)?\b\.?|the board of trade journal\.?(?=\s*\w)", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" .,:;—–-[]()")
    if len(t) > 130:
        return None
    for c, n, rx in SECTIONS:
        if rx.search(t):
            return c, n
    return None


def date_of(r):
    m = re.search(r"_(\d{4})-(\d\d)(?:-(\d\d))?", r["volume_id"])
    return "-".join(x for x in m.groups() if x) if m else ("1886-07" if "july-august-1886" in r["volume_id"] else r["year"])


def one(job):
    r, path, bad = job
    lines = gzip.open(path, "rt", encoding="utf-8").read().split("\n")
    # text by page
    pages, cur, n = [], [], 0
    for l in lines:
        m = PAGE.match(l)
        if m:
            pages.append((n, cur)); cur, n = [], int(m.group(1))
        else:
            cur.append(l)
    pages.append((n, cur))
    items, it, sec, place = [], None, ("notices", "Front matter"), ""
    weekly = int(r["year"]) >= 1900

    def start(title, pg):
        nonlocal it
        close()
        it = {"page_from": pg, "page_to": pg, "section": sec[1], "class": sec[0], "place": place, "title": title, "tables": 0, "buf": []}

    def close():
        nonlocal it
        if it and (it["buf"] or it["tables"]):
            text = "\n".join(it.pop("buf")).strip()
            it["words"] = len(text.split())
            src = []
            for k, rx in SOURCE:
                names = (plain(m.group(0))[:110] for m in rx.finditer(text[:900]))
                name = next((x for x in (map(paper_name, names) if k == "paper" else names) if x), "")
                if name:
                    src.append((k, name)); break
            it["quoted_from"] = f"{src[0][0]}: {src[0][1]}" if src else ""
            it["text"] = text
            if it["words"] >= 25 or it["tables"]:
                items.append(it)
        it = None

    for pg, ls in pages:
        if pg in bad:
            close(); continue
        body = [i for i, l in enumerate(ls) if l.strip()]
        top = body[:3]
        # running head: the first line, joined to the second in the weekly issues ("The Board of Trade Journal." / section)
        head_n, found = 0, None
        if pg and top:
            first = plain(ls[top[0]])
            is_head = len(first) < 130 and bool(re.search(rf"^\d+\s*\S|\d+$|board of trade journal|\[?{MONTH} ?\d", first, re.I)) and first.upper() != ""
            if is_head:
                head_n = 1
                found = section(ls[top[0]])
                if len(top) > 1 and len(plain(ls[top[1]])) < 90:
                    s2 = section(ls[top[1]])
                    if s2 and not found:
                        found, head_n = s2, 2
                elif found is None and not weekly and len(re.sub(r"[^A-Z]", "", first)) > 12:
                    found = ("read", "Articles")          # a named article: its own title is the running head
        if found and found != sec:
            sec, place = found, ""
            close()
        table = False
        for i in body[head_n:]:
            l = ls[i].strip()
            if table or "<table" in l:
                if "<table" in l and it:
                    it["tables"] += 1
                table = "</table>" not in l
                continue
            m = HEAD.match(l)
            if m:
                t = plain(m.group(2) or m.group(3))
                s = section(t)
                if s:
                    sec, place = s, ""
                    start("" if len(t) < 45 else t, pg); continue
                p = PLACE.search(t)
                if p and len(t.split()) <= 6 and not re.search(r"\b(trade|tariff|industry|production|exports?|imports?|railways?|market|crop|harvest|marine)\b", t, re.I):      # a heading that is only a country
                    if not re.search(r"[Cc]ontinued|[Cc]ont\b", t):
                        place = t; start("", pg)
                    continue
                if sec[0] != "read" and re.match(r"^[IVXL]+\s*[.—–]", t) and not weekly:
                    sec, place = ("read", "Articles"), ""             # the monthly issues number their main articles
                if weekly and t.isupper() and len(t.split()) <= 3:        # a country the list lacks, or a new subject: drop the old country
                    place = ""
                elif not weekly:
                    place = ""
                if len(t) > 3 and not re.fullmatch(r"[\W\d]*", t):
                    start(t, pg)
                continue
            if it is None:
                start("", pg)
            it["buf"].append(l); it["page_to"] = pg
    close()
    out = []
    for k, x in enumerate(items):
        out.append({"item_id": f"{r['volume_id']}#{k}", "volume_id": r["volume_id"], "date": date_of(r), **{f: x[f] for f in
                    ("page_from", "page_to", "section", "class", "place", "title", "quoted_from", "words", "tables", "text")}})
    return out


def coverage(have, last, path):
    """Expected issues: one a month to December 1899, every Thursday from 4 January 1900."""
    days, months, rows = {d for d in have if len(d) == 10}, {d for d in have if len(d) == 7}, []
    for y in range(1886, 1900):
        for m in range(1, 13):
            if (y, m) >= (1886, 7) and (y, m) != (1886, 8):      # the first issue covers July and August
                rows.append((f"{y}-{m:02}", f"{y}-{m:02}" in months))
    d = datetime.date(1900, 1, 4)
    while d.year <= last:
        rows.append((d.isoformat(), any((d + datetime.timedelta(i)).isoformat() in days for i in (-1, 0, 1))))
        d += datetime.timedelta(7)
    with open(path, "w", encoding="utf-8") as h:
        h.write("issue\thave\n" + "".join(f"{a}\t{'yes' if b else 'no'}\n" for a, b in rows if int(a[:4]) <= last))
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ocr-root", required=True); ap.add_argument("--to", type=int, default=1914)
    ap.add_argument("--out", default=str(ROOT / "build" / "botj"))
    a = ap.parse_args(); root = Path(a.ocr_root); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    bad = {}
    for f in csv.DictReader(open(root / "manifest/known_faults.tsv", encoding="utf-8"), delimiter="\t"):
        bad.setdefault(f["volume_id"], set()).add(int(f["scan_page"]))
    vols = [r for r in csv.DictReader(open(root / "manifest/volumes.tsv", encoding="utf-8"), delimiter="\t")
            if int(r["year"]) <= a.to and "index" not in (r["volume_id"] + r["title"]).lower()]
    vols.sort(key=lambda r: (date_of(r), r["volume_id"]))
    c, w = Counter(), Counter()
    with Pool(8) as pool, gzip.open(out / "botj_items.jsonl.gz", "wt", encoding="utf-8", compresslevel=3) as h:
        for rows in pool.imap(one, [(r, root / r["text_path"], bad.get(r["volume_id"], set())) for r in vols], 4):
            for x in rows:
                k = (x["class"], x["section"]); c[k] += 1; w[k] += x["words"]
                h.write(json.dumps(x, ensure_ascii=False) + "\n")
    cov = coverage({date_of(r) for r in vols}, a.to, out / "botj_coverage.tsv")
    print(f"{len(vols)} issues; {sum(b for _, b in cov)} of {len(cov)} expected issues present")
    for k in sorted(c, key=lambda k: (k[0], -w[k])):
        print(f"{k[0]:9} {k[1]:34} {c[k]:7,} items {w[k]:11,} words")
    for cl in ("read", "openings", "tariff", "returns", "notices"):
        print(f"{cl}: {sum(v for k, v in w.items() if k[0] == cl):,} words")


if __name__ == "__main__":
    main()
