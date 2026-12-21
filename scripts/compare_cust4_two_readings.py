"""Two readings of the same CUST 4 ledger lines: this layer's (machine reading, Gemini) and a hand transcription.

Neither reading is taken as right. Where they disagree, evidence that neither reader produced decides which one
misread: the ledger's own sums on the line (London + Out Ports = England, England + Scotland = Great Britain), the
official rate per unit on the same line, or a curated verdict with its evidence. The result is an error rate for
each reader on the same figures, with the disagreements no check can decide counted both ways, and a test of
whether the two readers err equally often.

Lines are matched by year, place and commodity concept only, never by their figures: matching on figures would
pick the pairs that agree and hide the errors. A hand line whose concept has more than one line on either side
that year is left out. The figures compared are those first read, before any correction the build makes.

Hand transcriptions used:
  - Layer 1's CUST 4 series for British North America (1809-1852): quantity and value in each division.
  - The colonial timber workbook (British North American timber by colony, 1825-1899; quantities only), read from
    the spreadsheet named by OE_HAND_TIMBER_XLSX (sheet "CUST 1825-1899"). It is not in the repository; without
    it the report says that part was not run. Scored apart from Layer 1, since the two overlap.

The figures the build corrects from hand transcriptions are not used as verdicts (they were collected by looking
for this layer's errors only); `cust4_two_readings_to_check.csv` lists every disagreement, in an order that hides
which reading is the machine's, for deciding on the page images.

Outputs (layer2_llm/cust4/): cust4_two_readings.tsv (every compared figure on which the readings differ, with the
evidence and verdict), CUST4_TWO_READINGS_REPORT.md (the scores) and cust4_two_readings_error_sizes.html (a
histogram of the misreadings by pounds at stake). Regenerated on every run.
"""
import csv
import gzip
import hashlib
import json
import math
import os
import re
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from build_cust4_layer import read_tsv  # noqa: E402

OUT = ROOT / "layer2_llm" / "cust4"
OBS = OUT / "cust4_observations.tsv.gz"
HUMAN_OBS = ROOT / "human_trade" / "layer1_human" / "human_trade_observations.tsv.gz"
REGISTRY = ROOT / "human_trade" / "layer1_human" / "grounding" / "htc_id_registry.tsv"
HAND_CHECKED = OUT / "curated_cust4_hand_checked_figures.tsv"
VERDICTS = OUT / "curated_cust4_two_reading_verdicts.tsv"
CHECK_SHEET = OUT / "cust4_two_readings_to_check.csv"
SRC_ROOT = Path(os.environ.get("OE_CUST4_ROOT", "/mnt/data/jic823/tna_cust_ledgers/ocr_output"))
IMAGES = Path(os.environ.get("OE_CUST4_IMAGES", "/mnt/data/jic823/tna_cust_ledgers/page_images"))
csv.field_size_limit(10 ** 9)

DIVS = ["London", "Out Ports", "England", "Scotland", "Great Britain", "United Kingdom"]
HAND_DIV = {"London": "London", "Other English Ports": "Out Ports", "England": "England", "Scotland": "Scotland",
            "Great Britain": "Great Britain"}
SUMS = [("London+Out Ports=England", ("London", "Out Ports"), "England"),
        ("England+Scotland=Great Britain", ("England", "Scotland"), "Great Britain")]
# Divisions entered at the same official rate per unit. Scotland's rates differ from England's, and Great Britain
# mixes the two, so only the English divisions are compared with each other.
RATE_GROUP = {"London", "Out Ports", "England", "United Kingdom"}
RATE_MATCH, RATE_MISS = 0.005, 0.02


def places(name):
    """The British North American places a printed origin names, as a set (the same place under different
    wordings compares equal)."""
    n = name.lower()
    a = set()
    if "british columbia" in n or "vancouver" in n:
        a.add("bc")
    elif "hudson" in n:
        a.add("hbc")
    for word, key in (("canada", "can"), ("brunswick", "nb"), ("nova scotia", "ns"), ("cape breton", "cb"),
                      ("prince edward", "pei"), ("newfoundland", "nfld"), ("labrador", "lab")):
        if word in n:
            a.add(key)
    return frozenset(a)


def pence(s):
    """A value written pounds.shillings.pence (optionally with a fraction of a penny) as an exact number of
    farthings, or None."""
    m = re.fullmatch(r"(\d+)\.(\d{1,2})\.(\d{1,2})(?: (1/4|1/2|3/4))?", (s or "").strip())
    if not m or int(m.group(2)) >= 20 or int(m.group(3)) >= 12:
        return None
    return ((int(m.group(1)) * 20 + int(m.group(2))) * 12 + int(m.group(3))) * 4 + \
        {"1/4": 1, "1/2": 2, "3/4": 3}.get(m.group(4), 0)


# The parts of each compound unit, largest first: how many of each part make one of the part before. Units whose
# "quantity" column holds a sum of money (articles entered by value only) are not quantities and are not compared.
RADICES = {"cwt qr lb": (4, 28), "c qr lb": (4, 28), "cwt lb": (112,), "t c qr lb": (20, 4, 28),
           "t c q lb": (20, 4, 28), "tons cwt qr lb": (20, 4, 28), "qr bush": (8,), "load ft": (50,),
           "load & ft": (50,), "loads ft": (50,), "load foot": (50,), "ld ft": (50,), "c qr no": (4, 30),
           "c q no": (4, 30), "gt h qr no": (4, 30), "gt hd qr no": (4, 30), "gt hds qr no": (4, 30),
           "fathoms ft": (216,), "fathoms & ft": (216,), "doz no": (12,), "doz qts": (12,), "dozns qts": (12,),
           "t h g": (4, 63)}
VALUE_UNITS = {"value", "decld value", "d value", "£ s d", "declared value", "value £"}
PART_NAMES = {"t": "t", "ton": "t", "tons": "t", "c": "c", "ct": "c", "cwt": "c", "cwts": "c", "q": "q", "qr": "q",
              "qrs": "q", "lb": "lb", "lbs": "lb", "oz": "oz", "bush": "bush", "bushels": "bush", "no": "no",
              "doz": "doz", "dozns": "doz", "qts": "qts", "load": "load", "loads": "load", "lds": "load", "ft": "ft",
              "feet": "ft", "h": "h", "g": "g", "&": ""}
PART_RADICES = {("t", "c", "q", "lb"): (20, 4, 28), ("c", "q", "lb"): (4, 28), ("c", "lb"): (112,),
                ("t", "c"): (20,), ("q", "bush"): (8,), ("load", "ft"): (50,), ("c", "q", "no"): (4, 30),
                ("doz", "no"): (12,), ("doz", "qts"): (12,), ("t", "h", "g"): (4, 63), ("lb", "oz"): (16,)}


def radices(unit):
    """The parts of a unit however it is spelt ('tons cwt q lb', 't c qr lb', 'cwts qr lb' are one unit)."""
    if unit in RADICES:
        return RADICES[unit]
    toks = tuple(t for t in (PART_NAMES.get(w) for w in re.findall(r"[a-z&]+", (unit or "").lower())) if t)
    return PART_RADICES.get(toks, ())


def is_value_unit(unit):
    u = (unit or "").lower()
    return u in VALUE_UNITS or "value" in u or "£" in u
NUM = re.compile(r"(\d+(?:\.\d+)*)(?:\s+(\d+)/(\d+))?|(\d+)/(\d+)")


def readings(s, unit):
    """Every number a quantity as written can stand for, in the smallest part of its unit. A hand transcriber may
    write 14939 1/2 as 14939.5, a compound figure (4.11 dozen) as its count (59), or loads and feet as a decimal;
    each is a reading of the same figure. Empty when the figure is not a number (blank, illegible marks)."""
    s = re.sub(r",", "", (s or "").strip())
    m = NUM.fullmatch(s)
    if not m:
        return set()
    if m.group(4):
        return {Fraction(int(m.group(4)), int(m.group(5)) or 1)} if int(m.group(5)) else set()
    parts = m.group(1).split(".")
    frac = Fraction(int(m.group(2)), int(m.group(3))) if m.group(2) and int(m.group(3)) else Fraction(0)
    rad = radices(unit)
    big = math.prod(rad) if rad else 1
    out = set()
    ints = [int(x) for x in parts]
    if rad and len(ints) == len(rad) + 1 and all(v < r for v, r in zip(ints[1:], rad)):
        t = Fraction(ints[0])
        for v, r in zip(ints[1:], rad):
            t = t * r + v
        out.add(t + frac)
    if len(parts) == 1:
        out.add((ints[0] + frac) * big)
        if rad:
            out.add(ints[0] + frac)
    if len(parts) == 2:
        out.add(Fraction(parts[0] + "." + parts[1]) * big + frac * big)
        if rad == (50,):
            # a hand series writes loads and feet as a decimal of the feet: 68999.4 for 68999 loads 39 1/2 feet
            feet = Fraction("0." + parts[1]) * 100
            if feet < 50:
                out.add(ints[0] * 50 + feet)
        if len(rad) == 1 and len(parts[1]) >= 2 and int(parts[1]) >= rad[0] and parts[1][-1] == "5":
            # loads and feet with half a foot written into the feet: 83282.95 for 83282 loads 9 1/2 feet
            out.add(ints[0] * rad[0] + Fraction(int(parts[1][:-1])) + Fraction(1, 2))
    return out


def quantity(s, unit):
    """The quantity for adding up, in the smallest part of its unit: the compound reading when the figure is
    written in all the unit's parts, the plain number in a unit without parts; otherwise None (the notation is
    ambiguous, so the figure is not used in a sum)."""
    rad = radices(unit)
    core = re.sub(r"\s+\d+/\d+$", "", re.sub(",", "", (s or "").strip()))
    n_parts = len(core.split("."))
    r = readings(s, unit)
    if not r:
        return None
    if rad and n_parts == len(rad) + 1:
        return min(r)
    if not rad and len(r) == 1:
        return next(iter(r))
    return None


def canon(s):
    """A figure as written, without spaces, commas or a trailing '.0'."""
    s = re.sub(r"[,\s]+", " ", (s or "").strip())
    return re.sub(r"(\.0)+$", "", s)


def figure(field, s, unit):
    return pence(s) if field == "value" else quantity(s, unit)


def compare(field, a, b, unit):
    """'same', 'rounded' (equal to within less than one of the smallest part: the hand rounded a fraction), or
    'differ'."""
    if field == "value":
        fa, fb = pence(a), pence(b)
        if fa is not None and fb is not None:
            return "same" if fa == fb else ("rounded" if abs(fa - fb) < 4 and (a.count(" ") or b.count(" ")) else "differ")
        return "same" if canon(a) == canon(b) else "differ"
    ra, rb = readings(a, unit), readings(b, unit)
    if ra and rb:
        if ra & rb:
            return "same"
        if min(abs(x - y) for x in ra for y in rb) < 1:
            return "rounded"
        return "differ"
    return "same" if canon(a) == canon(b) else "differ"


def same(field, a, b, unit):
    return compare(field, a, b, unit) != "differ"


def digits(s):
    return re.sub(r"\D", "", s or "")


def one_slip(a, b):
    """True if two digit strings differ by one misread digit, one digit left out or added, or two neighbouring
    digits swapped."""
    if a == b:
        return False
    if len(a) == len(b):
        d = [i for i in range(len(a)) if a[i] != b[i]]
        return len(d) == 1 or (len(d) == 2 and d[1] == d[0] + 1 and a[d[0]] == b[d[1]] and a[d[1]] == b[d[0]])
    if abs(len(a) - len(b)) == 1:
        s, l = (a, b) if len(a) < len(b) else (b, a)
        return any(l[:i] + l[i + 1:] == s for i in range(len(l)))
    return False


def sum_tests(figs, div):
    """The ledger sums on a line that involve `div` and can be tested: (name, holds, weak). A sum is weak when one
    of its parts is zero or blank-as-zero, since a figure misread the same way in the part and the total still
    adds up."""
    out = []
    for name, parts, total in SUMS:
        members = parts + (total,)
        if div not in members or any(figs.get(k) is None for k in members):
            continue
        holds = sum(figs[k] for k in parts) == figs[total]
        weak = any(figs[k] == 0 for k in parts)
        out.append((name, holds, weak))
    return out


def judge_by_sums(field, div, layer_line, hand_line, unit, bf=None):
    """Evidence from the ledger's sums, each reading tested in its own line and in the other's.
    Returns (verdict, strength, note) with verdict 'hand', 'layer' (the reader that misread), 'other_line' (each
    reading is consistent with its own line: the two lines differ in several figures), or None."""
    bf = bf or {}
    L = {d: figure(field, v, unit) for d, v in layer_line.items()}
    H = {d: figure(field, v, unit) for d, v in hand_line.items()}
    if L.get(div) is None or H.get(div) is None:
        return None, "", "figure not read as a number"
    tests = []
    for who, own, other in (("layer", L, H), ("hand", H, L)):
        mine = sum_tests(own, div)
        swapped = sum_tests({**own, div: other[div]}, div)
        for (name, h1, w1), (_, h2, w2) in zip(mine, swapped):
            tests.append((who, name, h1, h2, w1 or w2))
    if field == "amount" and div in bf:
        b, f = (quantity(x, unit) if x else Fraction(0) for x in bf[div])
        if b is not None and f is not None and (b or f):
            weak = not (b and f)
            tests.append(("layer", "British+foreign=total", b + f == L[div], b + f == H[div], weak))
    for_layer = [t for t in tests if (t[0] == "layer" and t[2] and not t[3]) or (t[0] == "hand" and not t[2] and t[3])]
    for_hand = [t for t in tests if (t[0] == "hand" and t[2] and not t[3]) or (t[0] == "layer" and not t[2] and t[3])]
    note = "; ".join(f"{t[1]} in the {t[0]} line: {'holds' if t[2] else 'fails'} as read, "
                     f"{'holds' if t[3] else 'fails'} with the other reading{' (weak)' if t[4] else ''}" for t in tests)
    if for_layer and for_hand:
        return "other_line", "", note
    if for_layer:
        return "hand", ("weak" if all(t[4] for t in for_layer) else "strong"), note
    if for_hand:
        return "layer", ("weak" if all(t[4] for t in for_hand) else "strong"), note
    if any(not t[2] for t in tests if t[0] == "layer") and any(not t[2] for t in tests if t[0] == "hand"):
        return None, "", note + "; fails in both lines whichever reading is used"
    return None, "", note or "no ledger sum covers this figure"


def rate_key(year, heading, unit, grp):
    toks = re.findall(r"[a-z&]+", (unit or "").lower())
    unit_key = radices(unit) or tuple(PART_NAMES.get(t, t) for t in toks)
    return (year, re.sub(r"[^a-z0-9]+", " ", heading.lower()).strip(), unit_key, grp)


def heading_rates(every_line):
    """(year, heading, unit, rate group) -> {(line, division): value per unit} over every line of that heading in
    the year, whatever its origin: rates were set per article, so other countries' lines give the rate
    independently of the line in dispute. Rate groups: the English divisions (and the United Kingdom from 1830)
    together, Scotland on its own."""
    out = defaultdict(dict)
    for ln in every_line:
        for d in DIVS:
            grp = "E" if d in RATE_GROUP else ("S" if d == "Scotland" else None)
            if not grp:
                continue
            q, v = quantity(ln["amount"].get(d, ""), ln["unit"]), pence(ln["value"].get(d, ""))
            if q and v:
                out[rate_key(ln["year"], ln["heading"], ln["unit"], grp)][(id(ln), d)] = float(Fraction(v) / q)
    return out


RATE_NEAR, RATE_FAR = 0.01, 0.10


def rate_verdict(rl, rh, div, l, h, field_pair):
    """Which reading's value per unit is the ledger's rate. First the line's own rate: in its other English
    divisions, where both readers read quantity and value alike, the rate is the same, so the reading that gives
    it (to RATE_MATCH) wins when the other misses it by RATE_MISS. Else the rates of the heading's other lines that
    year (any origin; at least two): they spread a little (sorts and tariffs within a heading), so a reading wins
    when its rate is within RATE_NEAR of another line's and the other reading's is more than RATE_FAR from all of
    them, as a misread digit usually puts it."""
    unit = l["unit"]
    grp = "E" if div in RATE_GROUP else ("S" if div == "Scotland" else None)
    if grp is None or rl is None or rh is None:
        return None, ""
    for k in (RATE_GROUP - {div}) if grp == "E" else ():
        if same("amount", l["amount"].get(k, ""), h["amount"].get(k, ""), unit) and \
                same("value", l["value"].get(k, ""), h["value"].get(k, ""), unit):
            q, v = quantity(l["amount"].get(k, ""), unit), pence(l["value"].get(k, ""))
            if q and v:
                ref = Fraction(v) / q
                el, eh = abs(float(rl / ref) - 1), abs(float(rh / ref) - 1)
                note = (f"rate on the line ({k}) {float(ref) / 960:.6g} pounds a unit; {field_pair} as read here give "
                        f"{float(rl) / 960:.6g}, by the hand {float(rh) / 960:.6g}")
                if el <= RATE_MATCH and eh >= RATE_MISS:
                    return "hand", note
                if eh <= RATE_MATCH and el >= RATE_MISS:
                    return "layer", note
                return None, note
    others = [r for (lid, d), r in RATES.get(rate_key(l["year"], l["heading"], unit, grp), {}).items() if lid != id(l)]
    if len(others) < 2:
        return None, ""

    def plausible(rate):
        d = min(abs(float(rate) / r - 1) for r in others)
        return "near" if d <= RATE_NEAR else ("far" if d > RATE_FAR else "")
    pl, ph = plausible(rl), plausible(rh)
    note = (f"value per unit of {len(others)} other lines of this heading in {l['year']}: "
            f"{min(others) / 960:.5g}-{max(others) / 960:.5g} pounds; {field_pair} as read here give "
            f"{float(rl) / 960:.5g}, by the hand {float(rh) / 960:.5g}")
    if pl == "near" and ph == "far":
        return "hand", note
    if ph == "near" and pl == "far":
        return "layer", note
    return None, note


def implied_rate(x, div, unit):
    q, v = quantity(x["amount"].get(div, ""), unit), pence(x["value"].get(div, ""))
    return Fraction(v) / q if q and v else None


def judge_by_rate(field, div, l, h):
    """One figure in dispute, the other figure of the division read alike."""
    other = "amount" if field == "value" else "value"
    if not same(other, l[other].get(div, ""), h[other].get(div, ""), l["unit"]):
        return None, ""
    return rate_verdict(implied_rate(l, div, l["unit"]), implied_rate(h, div, l["unit"]), div, l, h,
                        "the quantity and value")


def judge_pair_by_rate(div, l, h):
    """Quantity and value both in dispute: the reader whose pair gives the rate read both right."""
    return rate_verdict(implied_rate(l, div, l["unit"]), implied_rate(h, div, l["unit"]), div, l, h,
                        "the quantity and value")


PAGE = defaultdict(dict)  # (vol, image) -> row -> "origin: heading", to place a line on its image


def image_path(vol, seq):
    """The page image a line was read from, as the page's transcript names it; '' where the transcripts are not
    on this machine (the images stay on spark)."""
    meta = SRC_ROOT / vol / "pages" / f"p{int(seq):05d}.json"
    if not meta.is_file():
        return ""
    path = IMAGES / vol / json.loads(meta.read_text(encoding="utf-8"))["source_file"]
    return str(path) if path.is_file() else ""


def load_layer():
    """(year, places) -> concept -> list of lines; a line holds its heading, unit and the figures of each division."""
    lines = {}
    with gzip.open(OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if int(r["year"]) > 1852:
                continue
            PAGE[(r["vol_id"], r["image_seq"])].setdefault(int(r["row_idx"] or 0),
                                                           f'{r["origin_as_printed"]}: {r["heading_full"]}'.strip(": "))
            if r["row_kind"] != "entry" or r["destination"] not in DIVS:
                continue
            p = places(r["origin_as_printed"])
            key = (r["source_file"], r["image_seq"], r["row_idx"])
            ln = lines.setdefault(key, {"year": r["year"], "places": p, "concept": r["concept_id"],
                                        "vol": r["vol_id"], "image": r["image_seq"], "row": r["row_idx"],
                                        "heading": r["heading_full"], "origin": r["origin_as_printed"],
                                        "unit": r["unit_norm"], "tna_ref": r["tna_ref"], "ledger_page": r["ledger_page"],
                                        "amount": {}, "value": {}, "ids": {}, "bf": {}})
            ln["amount"][r["destination"]] = r["amount_as_printed"]
            if r["qty_british_bottoms"].strip() or r["qty_foreign_bottoms"].strip():
                ln["bf"][r["destination"]] = (r["qty_british_bottoms"].strip(), r["qty_foreign_bottoms"].strip())
            ln["value"][r["destination"]] = r["value_as_printed"]
            ln["ids"][r["destination"]] = r["record_id"]
            if not ln["unit"] and r["unit_norm"]:
                ln["unit"] = r["unit_norm"]
    by = defaultdict(lambda: defaultdict(list))
    every = defaultdict(list)
    global RATES
    RATES = heading_rates(lines.values())
    for ln in lines.values():
        if not ln["places"]:
            continue
        every[(ln["year"], ln["places"])].append(ln)
        if ln["concept"]:
            by[(ln["year"], ln["places"])][ln["concept"]].append(ln)
    return by, every


GENERIC = {"wood", "timber", "and", "or", "of", "the", "not", "otherwise", "described", "desc", "free", "duty",
           "other", "articles", "sorts", "all", "for", "under", "above", "long", "ft", "feet", "inches", "manufactures"}


def content_words(s):
    """The words of a heading that name the goods (singular, lower case), for telling whether two headings are
    about the same kind of goods."""
    out = set()
    for t in re.findall(r"[a-z]+", (s or "").lower()):
        if len(t) > 3 and t.endswith("s") and not t.endswith("ss"):
            t = t[:-1]
        if t not in GENERIC and len(t) > 2:
            out.add(t)
    return out


def other_lines_in_gap(field, div, l, h, every):
    """The headings of other ledger lines (same year, place and division) whose figures make up the gap between
    the two readings: the hand series often adds several ledger headings under one name (its 'Planks and Boards'
    is the ledger's Plank Oak and Boards). Such a pair is not one entry read twice and says nothing about either
    reader. Tries one other line, and two."""
    unit = l["unit"]
    words = content_words(h["name"]) | content_words(l["heading"])
    a, b = figure(field, l[field].get(div, ""), unit), figure(field, h[field].get(div, ""), unit)
    if a is None or b is None or b <= a:
        return []
    gap = b - a
    others = []
    for o in every.get((l["year"], l["places"]), []):
        if o is l or (field == "amount" and o["unit"] != unit) or not (content_words(o["heading"]) & words):
            continue
        f = figure(field, o[field].get(div, ""), o["unit"])
        if f:
            others.append((f, o["heading"]))
    for f, hd in others:
        if f == gap:
            return [hd]
    seen = {}
    for f, hd in others:
        if gap - f in seen:
            return [seen[gap - f], hd]
        seen[f] = hd
    return []


def load_hand():
    """(year, places) -> concept -> list of hand lines (one per commodity name as transcribed)."""
    concept = {}
    for r in read_tsv(REGISTRY):
        concept.setdefault(r["commodity_as_printed"].strip(), r["concept_id"])
    lines = {}
    with gzip.open(HUMAN_OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["series_name"] != "KEW_CUST 4" or r["destination_as_printed"] not in HAND_DIV:
                continue
            cid = concept.get(r["commodity_as_printed"].strip())
            p = places(r["origin_as_printed"])
            if not cid or not p:
                continue
            key = (r["year_start"], p, r["commodity_as_printed"].strip())
            ln = lines.setdefault(key, {"name": key[2], "concept": cid, "amount": {}, "value": {}, "rows": {}})
            d = HAND_DIV[r["destination_as_printed"]]
            if d == "England" and int(r["year_start"]) >= 1830:
                d = "United Kingdom"  # the ledgers from 1830 have one division; Layer 1 labels it England
            # The hand series sometimes gives one name to two rows in a division: the same line copied twice, or two
            # ledger lines under one name (1837 Canada has two "Lathwood 5ft long or upwards", one of them the
            # ledger's "under 5 feet"). Keep every row; main() compares the division only if the rows agree.
            ln.setdefault("copies", defaultdict(list))[d].append((r["amount_as_printed"], r["value_as_printed"]))
            ln["amount"][d] = r["amount_as_printed"]
            ln["value"][d] = r["value_as_printed"]
            ln["rows"][d] = r["record_id"]
    by = defaultdict(lambda: defaultdict(list))
    for (y, p, _), ln in lines.items():
        by[(y, p)][ln["concept"]].append(ln)
    return by


def load_hand_checked():
    """The figures the build corrects from a hand transcription (curated_cust4_hand_checked_figures.tsv), with
    their evidence. Not used as verdicts here: that file was collected by looking for this layer's errors only, and
    counting it would score one reader with more scrutiny than the other. Its evidence goes into the note."""
    return {(r["record_id"].strip(), r["field"].strip()): r["evidence"].strip() for r in read_tsv(HAND_CHECKED)}


CHECK_ANSWERS = Path(os.environ.get("OE_CHECK_ANSWERS",
                                   "/mnt/data/jic823/oe_trial/check_answers/two_readings_answers.jsonl"))


def check_sheet_rows():
    """The check sheet's rows, with the answers logged by scripts/check_two_readings_app.py laid over them (the
    log is kept outside the repository copy, so answers survive a sync that overwrites the sheet)."""
    if not CHECK_SHEET.exists():
        return []
    with open(CHECK_SHEET, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    if CHECK_ANSWERS.is_file():
        log = {}
        for line in CHECK_ANSWERS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                a = json.loads(line)
                log[a["key"]] = a
        for r in rows:
            a = log.get("|".join((r["record_id"], r["field"], r["reading_1"], r["reading_2"])))
            if a:
                for f in ("which_is_right", "unsure", "figure_on_page", "notes"):
                    r[f] = a.get(f, "")
    return rows


def load_curated():
    """Verdicts decided outside the sums and rates: the answers on the page-image check sheet, and
    curated_cust4_two_reading_verdicts.tsv (record_id, field, verdict 'layer' / 'hand' / 'both' / 'not_same_line',
    evidence), which must look for both readers' errors alike."""
    out = {}
    for i, r in enumerate(check_sheet_rows(), 2):
        a = (r.get("which_is_right") or "").strip().lower()
        if not a:
            continue
        if a not in {"1", "2", "neither", "both", "illegible", "not found"}:
            raise SystemExit(f"{CHECK_SHEET.name} line {i}: which_is_right must be 1, 2, neither, both, "
                             "illegible or not found")
        out[(r["record_id"], r["field"], frozenset((r["reading_1"], r["reading_2"])))] = (
            "image:" + a, r["reading_1"], r["reading_2"], (r.get("figure_on_page") or "").strip(),
            (r.get("notes") or "").strip(), (r.get("unsure") or "").strip().lower() in ("yes", "1", "true"))
    if VERDICTS.exists():
        for i, r in enumerate(read_tsv(VERDICTS), 2):
            v = r["verdict"].strip()
            if v not in {"layer", "hand", "both", "not_same_line"} or not r["evidence"].strip():
                raise SystemExit(f"{VERDICTS.name} line {i}: verdict must be layer/hand/both/not_same_line, with evidence")
            out[(r["record_id"].strip(), r["field"].strip())] = (v, r["evidence"].strip())
    return out


# --- The colonial timber workbook: British North American timber by colony, 1825-1899 --------------------------
# A hand transcription of the ledgers' timber lines for each colony, one figure per heading group, colony and year:
# the quantity into England (1825-1829) or the United Kingdom (from 1830). Its groups often add several ledger
# headings (its 'Staves' is every stave heading), so only a group that is one ledger line on this layer's side is a
# figure read twice; groups that are several lines are compared as sums and reported apart, not scored.
TIMBER_XLSX = os.environ.get("OE_HAND_TIMBER_XLSX", "")
TIMBER_SHEET = "CUST 1825-1899"
TIMBER_GROUPS = [
    (("Hewn Fir", "Hewn, Fir"), lambda h: "hewn" in h and "fir" in h),
    (("Hewn Oak", "Hewn, Oak"), lambda h: "hewn" in h and "oak" in h),
    (("Hewn Teak",), lambda h: "hewn" in h and "teak" in h),
    (("Hewn Unenumerated", "Hewn, unenumerated"), lambda h: "hewn" in h and ("unenum" in h or "not otherwise" in h)),
    (("Hewn, Mast, Spars and Poles",), lambda h: "hewn" in h and ("mast" in h or "spar" in h)),
    (("Sawn Fir", "Sawn and Split, Fir"), lambda h: "sawn" in h and "fir" in h),
    (("Sawn Unenumerated", "Sawn and Split, Unenumerated"),
     lambda h: "sawn" in h and ("unenum" in h or "not otherwise" in h)),
    (("Sawn and Split, Oak",), lambda h: "sawn" in h and "oak" in h),
    (("Staves of all dimensions", "Staves"), lambda h: "stave" in h),
    (("Furniture Mahogany",), lambda h: "furniture" in h and "mahogany" in h),
    (("Furniture Unenumerated",),
     lambda h: "furniture" in h and ("unenum" in h or "not part" in h or "not otherwise" in h)),
    (("Timber not Sawn or Split",), lambda h: re.search(r"not sawn|not split", h) is not None),
    (("Deals, Battens, Boards, Sawn or split",),
     lambda h: re.search(r"sawn|split", h) is not None and re.search(r"deal|batten|board", h) is not None),
    (("Deals and Deal Ends",), lambda h: "deal" in h and "batten" not in h),
    (("Battens and Batten Ends",), lambda h: "batten" in h and "deal" not in h),
    (("Boards",), lambda h: "board" in h and "deal" not in h and "batten" not in h and "paper" not in h),
    (("Firewood",), lambda h: "firewood" in h or "fire wood" in h),
    (("Lathwood",), lambda h: "lathwood" in h or "lath wood" in h),
    (("Handspikes",), lambda h: "handspike" in h),
    (("Knees",), lambda h: "knee" in h),
    (("Oars",), lambda h: re.search(r"\boars?\b", h) is not None),
    (("Hoops",), lambda h: "hoop" in h),
    (("Treenails",), lambda h: "treenail" in h or "tree nail" in h),
    (("Spokes for wheels", "Spokes for Wheels"), lambda h: "spoke" in h),
    (("Shovel Hilts",), lambda h: "shovel" in h),
    (("Spars", "Spars, Poles"), lambda h: re.search(r"\bspars?\b", h) is not None and "mast" not in h),
    (("Masts", "Masts 12 inches up"), lambda h: "mast" in h),
    (("Timber Fir",), lambda h: re.search(r"\bfir\b", h) is not None
     and not re.search(r"sawn|split|deal|batten|board|mast|spar|stave", h)),
    (("Timber Oak",), lambda h: "oak" in h and not re.search(r"sawn|split|plank|bark|stave|knee", h)),
    (("Timber Unenumerated",), lambda h: re.search(r"not otherwise|unenum|n\.o\.d|not particularly", h) is not None
     and not re.search(r"furniture|stave|deal|batten|board", h)),
]
TIMBER_RULE = {name: pred for names, pred in TIMBER_GROUPS for name in names}
TIMBER_SKIP = re.compile(r"pulp|paper|dye|logwood|house frame|model|cork|bark|fustic|walking|turnery|veneer|charcoal|"
                         r"ashes|bowl|match")
# The workbook's units and the kind of measure each is (cubic feet are not compared).
TIMBER_UNITS = {"Loads": "load", "Loads Feet": "load", "Tons": "ton", "No.": "no", "Fanthoms": "fath",
                "Fathoms (216 cubic feet)": "fath"}


def read_xlsx_sheet(path, sheet):
    """The rows of one sheet as lists of cell values (numbers as int or float, text as str, empty as None)."""
    import zipfile
    import xml.etree.ElementTree as ET
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    z = zipfile.ZipFile(path)
    strings = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("m:si", ns):
            strings.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).find("m:sheets", ns):
        if sh.get("name") != sheet:
            continue
        target = rels[sh.get("{%s}id" % ns["r"])].lstrip("/")
        target = target if target.startswith("xl/") else "xl/" + target
        rows = []
        for row in ET.fromstring(z.read(target)).iter("{%s}row" % ns["m"]):
            cells = {}
            for c in row.findall("m:c", ns):
                v, ty = c.find("m:v", ns), c.get("t")
                if ty == "s" and v is not None:
                    val = strings[int(v.text)]
                elif ty == "inlineStr":
                    val = "".join(x.text or "" for x in c.iter("{%s}t" % ns["m"]))
                elif v is not None:
                    try:
                        f = float(v.text)
                        val = int(f) if f == int(f) else f
                    except ValueError:
                        val = v.text
                else:
                    val = None
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r")).group():
                    col = col * 26 + ord(ch) - 64
                cells[col - 1] = val
            rows.append([cells.get(i) for i in range(max(cells) + 1)] if cells else [])
        return rows
    raise SystemExit(f"{path}: no sheet named {sheet!r}")


def load_timber_workbook():
    """The workbook's figures: dicts of year, unit, group, colony, and the figure as entered. Each year's block
    starts with a row holding the year, then a row of colony names over the columns; the hand's own BNA total and
    the world total (columns Q and R) are not figures of a ledger line and are left out."""
    year, cols, unit, out = None, {}, None, []
    for r in read_xlsx_sheet(TIMBER_XLSX, TIMBER_SHEET):
        r = list(r) + [None] * 25
        filled = [x for x in r if x not in (None, "")]
        years = [x for x in r[2:9] if isinstance(x, int) and 1780 < x < 1950]
        if r[0] is None and r[1] is None and filled and not any(isinstance(x, str) for x in filled) and years:
            year, cols, unit = years[0], {}, None
            continue
        if r[0] is None and r[1] is None and any(isinstance(x, str) for x in r[2:16]):
            cols = {i: r[i].strip() for i in range(2, 15) if isinstance(r[i], str) and r[i].strip()}
            continue
        if year and isinstance(r[1], str) and r[1].strip():
            unit = r[0] or unit
            for i, colony in cols.items():
                if isinstance(r[i], (int, float)):
                    out.append({"year": year, "unit": unit, "group": r[1].strip(), "colony": colony, "hand": r[i]})
    return out


def timber_kind(unit):
    """The kind of measure of a ledger unit (load, fath, ton, no), or None for units the workbook does not use."""
    u = (unit or "").lower()
    if is_value_unit(u) or not u:
        return None
    if re.match(r"(load|ld)", u):
        return "load"
    if u.startswith("fath") or u.startswith("fms"):
        return "fath"
    if re.fullmatch(r"tons?", u):
        return "ton"
    if re.fullmatch(r"(no|number|c q no|c qr no|gt hds? qr no|gt h qr no)", u):
        return "no"
    return None


TIMBER_MINOR = {"load": 50, "fath": 216, "ton": 20}  # feet in a load or fathom, cwt in a ton


def hand_candidates(value, kind, unit):
    """Every quantity, in the whole unit (pieces for numbers), that a workbook figure can stand for, the reading its
    unit column names first. The workbook writes loads and feet sometimes as the ledger does (25.19: 25 loads 19
    feet), sometimes as a decimal of the load (25.38), whatever its unit column says; it writes half a foot after
    the feet (72485.65: 72485 loads 6 1/2 feet); and the spreadsheet drops a trailing zero (1234.30 is stored as
    1234.3)."""
    text = f"{value:.4f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    decimal = [Fraction(text)]
    parts = []
    minor = TIMBER_MINOR.get(kind)
    m = re.fullmatch(r"(\d+)\.(\d{1,3})", text)
    if minor and m:
        whole, d = int(m.group(1)), m.group(2)
        feet = [Fraction(int(d))] + ([Fraction(int(d) * 10)] if len(d) == 1 else []) + \
            ([Fraction(int(d[:-1])) + Fraction(1, 2)] if len(d) >= 2 and d[-1] == "5" else [])
        parts = [whole + f / minor for f in feet if f < minor]
    out = parts + decimal if unit in ("Loads Feet", "Fathoms (216 cubic feet)", "Tons") else decimal + parts
    return list(dict.fromkeys(out))


def layer_candidates(amount, unit, kind, scale):
    """Every quantity, in the whole unit (pieces for numbers), that this layer's figure can stand for, the reading
    in its unit's notation first: its readings in the unit's notation, and loads and feet (or fathoms and feet,
    tons and cwt) where the unit is printed as loads alone but the figure has a part after the point."""
    q = quantity(amount, unit)
    out = ([q / scale] if q is not None else []) + sorted(x / scale for x in readings(amount, unit))
    minor = TIMBER_MINOR.get(kind)
    m = re.fullmatch(r"(\d+)\.(\d{1,3})", re.sub(r"[,\s]", "", amount or ""))
    if minor and m and not radices(unit) and int(m.group(2)) < minor:
        out.append(int(m.group(1)) + Fraction(int(m.group(2)), minor))
    return list(dict.fromkeys(out))


def load_layer_timber():
    """This layer's British North American timber lines into England (to 1829) or the United Kingdom (from 1830),
    1825-1899, by year; and every line's value per unit by (year, heading, kind, destination), whatever its origin,
    for the rate test."""
    lines, rates = defaultdict(list), defaultdict(list)
    with gzip.open(OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            y = int(r["year"])
            if r["row_kind"] != "entry" or y < 1825 or r["destination"] != ("England" if y < 1830 else "United Kingdom"):
                continue
            kind = timber_kind(r["unit_norm"])
            heading = r["heading_full"].lower()
            if not kind or TIMBER_SKIP.search(heading):
                continue
            rad = radices(r["unit_norm"])
            # the workbook counts pieces, and measures loads, fathoms and tons in the whole unit
            scale = 1 if kind == "no" else (math.prod(rad) if rad else 1)
            q = quantity(r["amount_as_printed"], r["unit_norm"])
            v = pence(r["value_as_printed"]) or pence(r["real_value_as_printed"])
            if v is None:
                p = r["value_pounds"] or r["real_value_pounds"]
                v = round(float(p) * 960) if p and float(p) > 0 else None
            ln = {"year": y, "places": places(r["origin_as_printed"]), "heading": r["heading_full"], "kind": kind,
                  "unit": r["unit_norm"], "q": q / scale if q is not None else None, "scale": scale,
                  "amount": r["amount_as_printed"], "v": v, "record_id": r["record_id"], "vol": r["vol_id"],
                  "image": r["image_seq"], "row": r["row_idx"], "tna_ref": r["tna_ref"],
                  "ledger_page": r["ledger_page"], "origin": r["origin_as_printed"], "concept": r["concept_id"],
                  "bf": (r["qty_british_bottoms"].strip(), r["qty_foreign_bottoms"].strip())}
            if ln["q"] and v:
                ln["rate"] = Fraction(v) / ln["q"]
                rates[(y, re.sub(r"[^a-z0-9]+", " ", heading).strip(), kind)].append((r["record_id"], ln["rate"]))
            if ln["places"]:
                lines[y].append(ln)
    return lines, rates


def fmt_hand(q, ln):
    """A workbook quantity written in the notation of this layer's figure, for the check sheet."""
    rad, minor = radices(ln["unit"]), TIMBER_MINOR.get(ln["kind"])
    if rad:
        return fmt_parts(q * ln["scale"], rad)
    if minor and "." in ln["amount"] and (q - int(q)) * minor == int((q - int(q)) * minor):
        return f"{int(q)}.{int((q - int(q)) * minor)}"
    return fmt_parts(q, ())


def timber_rate_test(ln, q, alt, rates):
    """Which of two quantities for one line the line's value bears out, judged by the value per unit of the other
    lines of the heading that year (any origin; at least two). First exactly: the official values were a whole
    number of farthings a unit (15s a load), so a quantity that gives the line's value (to the halfpenny, or to the
    value of one foot or piece) at the rate, rounded to the farthing, of another line wins when the other quantity
    gives it at none.
    Else roughly: a quantity whose rate is within RATE_NEAR of another line's wins when the other's is more than
    RATE_FAR from all of them. Returns 'read' (this layer's quantity), 'alt' (the workbook's) or None; with a note."""
    if not ln.get("v") or not q or not alt or q <= 0 or alt <= 0:
        return None, ""
    key = (ln["year"], re.sub(r"[^a-z0-9]+", " ", ln["heading"].lower()).strip(), ln["kind"])
    peer = [x for rid, x in rates.get(key, []) if rid != ln["record_id"]]
    if len(peer) < 2:
        return None, ""
    v = Fraction(ln["v"])
    # rates in the ledger's own unit: a great hundred, not a piece
    per = math.prod(radices(ln["unit"])) if ln["kind"] == "no" and radices(ln["unit"]) else 1
    official = {round(x * per) for x in peer if x * per >= 4}

    minor = Fraction(1, TIMBER_MINOR.get(ln["kind"], 1))

    def exact(qty):
        # to the halfpenny, or to the value of one foot (the workbook leaves out half feet)
        return any(abs(qty / per * r - v) <= max(2, r * minor / per) for r in official)
    ex_a, ex_b = exact(q), exact(alt)
    others = [float(x) for x in peer]
    ra, rb = float(v / q), float(v / alt)

    def plausible(rate):
        d = min(abs(rate / o - 1) for o in others)
        return "near" if d <= RATE_NEAR else ("far" if d > RATE_FAR else "")
    pa, pb = plausible(ra), plausible(rb)
    note = (f"value per unit of {len(others)} other lines of this heading in {ln['year']}: "
            f"{min(others) / 960:.5g}-{max(others) / 960:.5g} pounds; the line's value gives {ra / 960:.5g} with "
            f"this layer's quantity, {rb / 960:.5g} with the workbook's")
    if ex_a != ex_b:
        return ("read" if ex_a else "alt"), note + (f"; the value is the {'layer' if ex_a else 'workbook'}'s quantity "
                                                    "at another line's rate to the halfpenny, the other's at none")
    if pa == "near" and pb == "far":
        return "read", note
    if pb == "near" and pa == "far":
        return "alt", note
    return None, note


def fmt_parts(total, rad):
    """A quantity in the smallest part of a unit, written in the unit's parts as the ledger writes it."""
    if not rad:
        return str(int(total)) if total == int(total) else f"{float(total):g}"
    parts = []
    whole, frac = int(total), total - int(total)
    for r in reversed(rad):
        parts.append(whole % r)
        whole //= r
    s = ".".join(str(x) for x in [whole] + parts[::-1])
    return s + (f" {frac.numerator}/{frac.denominator}" if frac else "")


def compare_timber(curated, used_curated, hand_checked):
    """Each workbook figure against this layer's lines for the same year, colony and heading group. Returns the
    rows for figures that are one ledger line on this layer's side (scored), and counts for the rest."""
    lines, rates = load_layer_timber()
    rows, counts = [], Counter()
    for rec in load_timber_workbook():
        y, pred = rec["year"], TIMBER_RULE.get(rec["group"])
        colony = places(rec["colony"])
        if y >= 1871 and colony == {"lab"}:
            colony = frozenset({"nfld", "lab"})  # the later ledgers enter the coast of Labrador with Newfoundland
        if not pred or not colony or rec["unit"] not in TIMBER_UNITS:
            counts["workbook figure of a group or unit not compared"] += 1
            continue
        kind = TIMBER_UNITS[rec["unit"]]
        hand = hand_candidates(rec["hand"], kind, rec["unit"])
        # the workbook's own rounding: whole loads (or pieces) where it gives a whole number
        tol = Fraction(1) if isinstance(rec["hand"], int) else Fraction(1, TIMBER_MINOR.get(kind, 1))
        mine = [ln for ln in lines.get(y, []) if ln["places"] and ln["places"] <= colony and ln["kind"] == kind
                and pred(ln["heading"].lower())]
        if not mine:
            counts["no line in this layer" if rec["hand"] else "nil in the workbook, no line in this layer"] += 1
            continue
        cands = [layer_candidates(ln["amount"], ln["unit"], kind, ln["scale"]) for ln in mine]
        if not all(cands):
            counts["a line's quantity not read as a number"] += 1
            continue
        if len(mine) > 1:
            total = sum((ln["q"] if ln["q"] is not None else min(c)) for ln, c in zip(mine, cands))
            alike = min(abs(total - h) for h in hand) < tol
            counts["sum of several lines: " + ("alike" if alike else "differ")] += 1
            continue
        ln, lc = mine[0], cands[0]
        counts["compared"] += 1
        counts["pounds"] += (ln["v"] or 0) / 960
        # the closest pair of readings the two notations allow: neither reader is held to the other's notation
        dist, _, _, lq, hq = min((abs(l - h), i, j, l, h) for i, l in enumerate(lc) for j, h in enumerate(hand))
        if dist < tol:
            counts["alike" if dist == 0 else "rounded"] += 1
            continue
        hand_reading = fmt_hand(hq, ln)
        verdict, basis, strength, note = None, "", "", ""
        cv = curated.get((ln["record_id"], "amount", frozenset((ln["amount"], hand_reading)))) or \
            curated.get((ln["record_id"], "amount"))
        if cv:
            used_curated.add((ln["record_id"], "amount"))
            if cv[0].startswith("image:"):
                ans, r1, r2, on_page, cnote, unsure = cv
                right = {"1": r1, "2": r2}.get(ans[6:])
                verdict = ("hand" if right == ln["amount"] else "layer" if right == hand_reading else
                           "both" if ans[6:] == "neither" else "same_on_page" if ans[6:] == "both" else None)
                basis, strength = "page_image", ("not sure" if unsure else "strong")
                note = f"checked on the page image: {ans[6:]}" + (" (not sure)" if unsure else "") + \
                    (f", the page reads {on_page}" if on_page else "")
            else:
                verdict, note = cv
                basis, strength = "curated", "strong"
        if verdict is None:
            bc, fc = (layer_candidates(x, ln["unit"], kind, ln["scale"]) if x else [Fraction(0)] for x in ln["bf"])
            if bc and fc and ln["bf"] != ("", ""):
                sums = {x + z for x in bc for z in fc}
                own = bool(sums & set(lc))
                theirs = min(abs(x - h) for x in sums for h in hand) < tol
                note = f"British+foreign=total in this layer's line: {'holds' if own else 'fails'} as read, " \
                       f"{'holds' if theirs else 'fails'} with the workbook's figure"
                if own != theirs:
                    verdict, basis = ("hand" if own else "layer"), "ledger_sums"
                    strength = "weak" if Fraction(0) in bc or Fraction(0) in fc else "strong"
        if verdict is None:
            v, rnote = timber_rate_test(ln, lq, hq, rates)
            if v:
                verdict, basis, strength = ("hand" if v == "read" else "layer"), "official_rate", "strong"
            note = "; ".join(x for x in (note, rnote) if x)
        if verdict is None and "[?]" in ln["amount"]:
            verdict, basis, note = "layer_unreadable", "marked_unreadable", "this layer marked part of the figure as not legible"
        if (ln["record_id"], "amount") in hand_checked and basis not in ("page_image", "curated"):
            note = f"the build corrects this figure ({hand_checked[(ln['record_id'], 'amount')]}); " + note
        if verdict in ("layer", "hand") and strength == "weak":
            note = f"leans to a misreading by {'this layer' if verdict == 'layer' else 'the hand'} (weak test); " + note
            verdict = "undecided"
        rows.append({"_line": {"vol": ln["vol"], "image": ln["image"], "row": ln["row"]}, "year": str(y),
                     "tna_ref": ln["tna_ref"], "ledger_page": ln["ledger_page"], "origin": ln["origin"],
                     "heading": ln["heading"], "hand_name": f"workbook: {rec['group']} / {rec['colony']}",
                     "concept_id": ln["concept"], "division": "England" if y < 1830 else "United Kingdom",
                     "field": "amount", "unit": ln["unit"], "machine_reading": ln["amount"],
                     "hand_reading": hand_reading, "kind": "one_slip" if one_slip(digits(ln["amount"]),
                                                                                 digits(hand_reading)) else "other",
                     "misread_by": verdict or "undecided", "evidence": basis, "strength": strength, "note": note,
                     "record_id": ln["record_id"], "hand_record_id": f"{TIMBER_SHEET}:{y}:{rec['group']}:{rec['colony']}",
                     "source": "timber workbook",
                     "_size": (float(dist / max(lq, hq)), float(dist / max(lq, hq)) * ln["v"] / 960 if ln["v"] else None)})
    return rows, counts


LAYOUTS = [("1809-1822", 1809, 1822), ("1823-1829", 1823, 1829), ("1830-1852", 1830, 1852)]


def era(year):
    return next(name for name, a, b in LAYOUTS if a <= int(year) <= b)


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def binom_tail(k, n):
    """P(X <= k) for X ~ Binomial(n, 1/2): the chance that the machine reading loses k or fewer of n decided
    disagreements if the two readers erred equally often."""
    return sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n


def main():
    (layer, every), hand = load_layer(), load_hand()
    curated, hand_checked = load_curated(), load_hand_checked()
    used_curated = set()
    pairs, skipped = [], Counter()
    for key, hconcepts in hand.items():
        lconcepts = layer.get(key)
        if not lconcepts:
            skipped["no ledger read for that year and place"] += sum(len(v) for v in hconcepts.values())
            continue
        for cid, hls in hconcepts.items():
            lls = lconcepts.get(cid, [])
            if len(hls) != 1 or len(lls) != 1:
                skipped["concept not one line on each side" if lls else "concept not found in this layer"] += len(hls)
                continue
            pairs.append((hls[0], lls[0]))
    rows = []
    n_fig = Counter()
    line_err = Counter()
    excluded_pairs = 0
    skipped_fig = 0
    for h, l in pairs:
        line_flags = set()
        pf = Counter()
        for field in ("amount", "value"):
            for div in DIVS:
                a, b = l[field].get(div, "").strip(), h[field].get(div, "").strip()
                if not a or not b or (field == "amount" and is_value_unit(l["unit"])):
                    continue
                copies = h.get("copies", {}).get(div, [])
                fi = 0 if field == "amount" else 1
                if any(not same(field, c[fi], b, l["unit"]) for c in copies if c[fi].strip()):
                    # which of the hand's rows is this ledger line cannot be told without looking at the figures
                    skipped_fig += 1
                    continue
                pf[field] += 1
                lv = line_farthings(l["value"].get(div, ""), h["value"].get(div, ""))
                pf["pounds"] += (lv or 0) / 960
                c = compare(field, a, b, l["unit"])
                if c != "differ":
                    pf["rounded"] += c == "rounded"
                    continue
                rid = l["ids"][div]
                other = "value" if field == "amount" else "amount"
                verdict, strength, basis, note = None, "", "", ""
                ck = next((k for k in ((rid, field, frozenset((a, b))), (rid, field)) if k in curated), None)
                if ck:
                    cv = curated[ck]
                    used_curated.add(ck)
                    if cv[0].startswith("image:"):
                        ans, r1, r2, on_page, cnote, unsure = cv
                        ans = ans[6:]
                        right = {"1": r1, "2": r2}.get(ans)
                        if ans in ("1", "2"):
                            verdict = "hand" if right == a else ("layer" if right == b else None)
                        elif ans == "neither":
                            verdict = "both"
                        elif ans == "both":
                            verdict = None  # the page bears both readings out: a notation the comparison missed
                        else:
                            verdict = None
                        basis, strength = "page_image", ("not sure" if unsure else "strong")
                        note = f"checked on the page image: {ans}" + (" (not sure)" if unsure else "") + \
                            (f", the page reads {on_page}" if on_page else "") + (f"; {cnote}" if cnote else "")
                        if ans == "both":
                            verdict, note = "same_on_page", note
                    else:
                        verdict, note = cv
                        basis, strength = "curated", "strong"
                if verdict is None:
                    parts = other_lines_in_gap(field, div, l, h, every)
                    if parts:
                        verdict, basis, strength = "not_same_line", "other_ledger_lines", "strong"
                        note = "the hand figure is this line plus " + " and ".join(parts)
                if verdict is None:
                    v, strength, note = judge_by_sums(field, div, l[field], h[field], l["unit"], l["bf"])
                    if v:
                        verdict, basis = v, "ledger_sums"
                if verdict in (None, "other_line"):
                    v, rnote = judge_by_rate(field, div, l, h)
                    if v:
                        verdict, basis, strength, note = v, "official_rate", "strong", (note + "; " if note else "") + rnote
                    elif rnote:
                        note = (note + "; " if note else "") + rnote
                if verdict in (None, "other_line"):
                    v, rnote = judge_pair_by_rate(div, l, h)
                    if v:
                        verdict, basis, strength, note = v, "official_rate", "strong", (note + "; " if note else "") + rnote
                if verdict == "other_line":
                    # each reading adds up within its own line: one reader carried a misreading into the total
                    verdict, basis, strength = None, "", ""
                    note = "each reading adds up within its own line; " + note
                if verdict is None and "[?]" in a:
                    verdict, basis, strength = "layer_unreadable", "marked_unreadable", ""
                    note = "this layer marked part of the figure as not legible"
                if (rid, field) in hand_checked and basis not in ("page_image", "curated"):
                    note = f"the build corrects this figure ({hand_checked[(rid, field)]}); " + note
                kind = ("one_slip" if one_slip(digits(a), digits(b)) else
                        "another_division" if any(same(field, l[field].get(k, ""), b, l["unit"]) for k in DIVS if k != div)
                        else "other")
                if verdict in ("layer", "hand") and strength == "weak":
                    # a weak test leans but does not decide
                    note = f"leans to a misreading by {'this layer' if verdict == 'layer' else 'the hand'} (weak test); " + note
                    verdict = "undecided"
                verdict = verdict or "undecided"
                line_flags.add(verdict)
                rows.append({"_line": l, "year": l["year"], "tna_ref": l["tna_ref"], "ledger_page": l["ledger_page"],
                             "origin": l["origin"], "heading": l["heading"], "hand_name": h["name"],
                             "concept_id": l["concept"], "division": div, "field": field, "unit": l["unit"],
                             "machine_reading": a, "hand_reading": b, "kind": kind, "misread_by": verdict,
                             "_size": size_of(field, a, b, l["unit"], lv),
                             "evidence": basis, "strength": strength, "note": note, "record_id": rid,
                             "hand_record_id": h["rows"].get(div, ""), "_pair": id(h)})
        pair_rows = [r for r in rows if r.get("_pair") == id(h)]
        if any(r["misread_by"] == "not_same_line" for r in pair_rows):
            why = next(r["note"] for r in pair_rows if r["misread_by"] == "not_same_line")
            for r in pair_rows:
                if r["misread_by"] not in ("not_same_line", "other_line"):
                    r["misread_by"], r["evidence"], r["strength"] = "not_same_line", "same_pair", "strong"
                    r["note"] = "another figure of this pair shows the two are different entries: " + why
        if any(r["misread_by"] == "not_same_line" for r in pair_rows):
            excluded_pairs += 1
            pf["excluded"] = pf["amount"] + pf["value"]
            pf["amount"] = pf["value"] = pf["rounded"] = pf["pounds"] = 0
        n_fig.update(pf)
        n_fig["era_" + era(l["year"])] += pf["amount"] + pf["value"]
        n_fig["year_" + l["year"]] += pf["amount"] + pf["value"]
    timber_rows, timber_counts = [], None
    if TIMBER_XLSX and Path(TIMBER_XLSX).is_file():
        timber_rows, timber_counts = compare_timber(curated, used_curated, hand_checked)
    stale = [k for k in curated if len(k) == 2 and k not in used_curated]
    if stale:
        raise SystemExit(f"curated verdicts that no longer name a disagreement: {stale}")

    for r in rows:
        r["source"] = "Layer 1 CUST 4 series"
    for r in rows + timber_rows:
        rel, pounds = r["_size"]
        r["rel_diff"] = f"{rel:.4f}" if rel is not None else ""
        r["pounds_at_stake"] = f"{pounds:.2f}" if pounds is not None else ""
    cols = ["source", "year", "tna_ref", "ledger_page", "origin", "heading", "hand_name", "concept_id", "division",
            "field", "unit", "machine_reading", "hand_reading", "rel_diff", "pounds_at_stake", "kind", "misread_by",
            "evidence", "strength", "note", "record_id", "hand_record_id"]
    with open(OUT / "cust4_two_readings.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in sorted(rows + timber_rows, key=lambda r: (r["source"], int(r["year"]), r["origin"], r["heading"],
                                                          DIVS.index(r["division"]), r["field"])):
            w.writerow(r)

    write_check_sheet(rows + timber_rows)
    write_error_sizes(rows)
    report(rows, len(pairs) - excluded_pairs, excluded_pairs, n_fig, skipped, timber_rows, timber_counts, skipped_fig)


ERROR_SIZE_BANDS = [(1, "Under £1"), (10, "£1–10"), (100, "£10–100"), (1000, "£100–1,000"), (None, "£1,000 or more")]


def write_error_sizes(rows):
    """cust4_two_readings_error_sizes.html: a histogram of Layer 1's misreadings by pounds at stake, one column per
    reader in each band and the undecided ones as an outline; rebuilt on every run with the page answers so far."""
    labels = [b for _, b in ERROR_SIZE_BANDS] + ["No value on line"]

    def band(pounds):
        if pounds is None:
            return len(ERROR_SIZE_BANDS)
        return next(i for i, (lim, _) in enumerate(ERROR_SIZE_BANDS) if lim is None or pounds < lim)

    l1 = [r for r in rows if r["source"].startswith("Layer 1")]
    data = {k: [0] * len(labels) for k in ("gemini", "hand", "undecided")}
    for r in l1:
        k = {"layer": "gemini", "hand": "hand", "undecided": "undecided"}.get(r["misread_by"])
        if k:
            data[k][band(r["_size"][1])] += 1
    big = {w: Counter(r["year"] for r in l1 if r["misread_by"] == w and (r["_size"][1] or 0) >= 100)
           for w in ("layer", "hand")}
    years = lambda c: ", ".join(f"{y} ({n})" if n > 1 else y for y, n in sorted(c.items())) or "none"
    both = sum(r["misread_by"] == "both" for r in l1)
    unsure = sum(r["strength"] == "not sure" and r["misread_by"] in ("layer", "hand") for r in l1)
    note = (f"Above £100 the hand transcription misread {sum(big['hand'].values())} figures and Gemini "
            f"{sum(big['layer'].values())}. By ledger year, Gemini: {years(big['layer'])}; the hand: "
            f"{years(big['hand'])}. Not shown: {both} figures both misread. {unsure} of the misreadings counted "
            f"{'rests' if unsure == 1 else 'rest'} on a page answer marked not sure. Lines with no value (quantities only) cannot be weighed in pounds.")
    checked = sum(1 for r in check_sheet_rows() if r.get("which_is_right"))
    top = max(max(v) for v in data.values()) or 1
    step = 5 if top <= 20 else 10 if top <= 60 else 20
    ticks = list(range(0, -(-top // step) * step + 1, step))
    page = (ERROR_SIZE_PAGE.replace("__DATA__", json.dumps(data)).replace("__MAX__", str(max(ticks[-1], top * 1.12)))
            .replace("__TICKS__", json.dumps(ticks)).replace("__CHECKED__", f"{checked:,}").replace("__NOTE__", note))
    (OUT / "cust4_two_readings_error_sizes.html").write_text(page, encoding="utf-8")


ERROR_SIZE_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>CUST 4: misreadings by pounds at stake</title>
<style>
.viz-root {
  color-scheme: light;
  --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e6e6e6; --series-1: #257de0; --series-2: #f47230;
}
@media (prefers-color-scheme: dark) {
  :root:where(:not([data-theme="light"])) .viz-root {
    color-scheme: dark;
    --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #2e2e2e; --series-1: #338ced; --series-2: #e76624;
  }
}
:root[data-theme="dark"] .viz-root {
  color-scheme: dark;
  --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
  --grid: #2e2e2e; --series-1: #338ced; --series-2: #e76624;
}
body { margin: 0; }
.viz-root { background: var(--surface-1); color: var(--text-primary); font: 14px/1.45 system-ui, sans-serif;
  padding: 20px 24px; max-width: 900px; }
h1 { font-size: 17px; font-weight: 600; margin: 0 0 4px; }
.sub { color: var(--text-secondary); margin: 0 0 14px; max-width: 760px; }
.legend { display: flex; gap: 18px; flex-wrap: wrap; margin: 0 0 6px; font-size: 13px; }
.legend span { display: inline-flex; align-items: center; gap: 6px; }
.sw { width: 12px; height: 12px; border-radius: 3px; display: inline-block; }
.sw.undec { border: 1.5px dashed var(--text-secondary); box-sizing: border-box; }
svg { display: block; width: 100%; height: auto; overflow: visible; }
svg text { fill: var(--text-secondary); font-size: 12px; }
svg .val { fill: var(--text-primary); font-size: 11.5px; }
svg .cat { fill: var(--text-primary); font-size: 12.5px; }
.tip { position: fixed; pointer-events: none; background: var(--surface-1); color: var(--text-primary);
  border: 1px solid var(--grid); border-radius: 6px; padding: 6px 9px; font-size: 12.5px;
  box-shadow: 0 2px 8px rgba(0,0,0,.15); display: none; white-space: nowrap; }
details { margin-top: 14px; }
summary { cursor: pointer; color: var(--text-secondary); }
table { border-collapse: collapse; margin-top: 8px; font-variant-numeric: tabular-nums; }
th, td { padding: 4px 12px; text-align: right; border-bottom: 1px solid var(--grid); }
th:first-child, td:first-child { text-align: left; }
.note { color: var(--text-secondary); font-size: 12.5px; margin-top: 12px; max-width: 760px; }
</style></head>
<body><div class="viz-root">
<h1>Misreadings by pounds at stake</h1>
<p class="sub">CUST 4, British North America, 1809–1852 (Layer 1 hand series): figures where the Gemini layer and
the hand transcription disagree, by how many pounds the misreading moves the line's value, in bands a factor of ten
apart. Each misreading is put to the reader a check showed wrong: ledger sums, the official rate, or the page image
(__CHECKED__ rows checked on the page so far).</p>
<div class="legend">
  <span><i class="sw" style="background:var(--series-1)"></i>Gemini misread</span>
  <span><i class="sw" style="background:var(--series-2)"></i>Hand transcription misread</span>
  <span><i class="sw undec"></i>Not yet decided</span>
</div>
<svg id="chart" viewBox="0 0 860 372" role="img" aria-label="Grouped column chart of misreadings by pounds at stake"></svg>
<div class="tip" id="tip"></div>
<p class="note">__NOTE__</p>
<details><summary>Table view</summary>
<table id="tbl"><thead><tr><th>Pounds at stake</th><th>Gemini misread</th><th>Hand misread</th><th>Not yet decided</th></tr></thead><tbody></tbody></table>
</details>
</div>
<script>
const BINS = ["Under £1", "£1–10", "£10–100", "£100–1,000", "£1,000 or more", "No value on line"];
const DATA = __DATA__;
const W = 860, H = 372, L = 44, R = 8, T = 30, B = 46;
const max = __MAX__, ticks = __TICKS__;
const svg = document.getElementById("chart"), ns = "http://www.w3.org/2000/svg";
const el = (n, a, p = svg) => { const e = document.createElementNS(ns, n); for (const k in a) e.setAttribute(k, a[k]); p.appendChild(e); return e; };
const y = v => T + (H - T - B) * (1 - v / max);
for (const t of ticks) {
  el("line", {x1: L, x2: W - R, y1: y(t), y2: y(t), stroke: "var(--grid)", "stroke-width": 1});
  el("text", {x: L - 8, y: y(t) + 4, "text-anchor": "end"}).textContent = t;
}
const n = BINS.length, gapBefore = 26;               // extra air before the "no value" group
const slot = (W - L - R - gapBefore) / n, bw = 22, gap = 2;
const series = [["gemini", "var(--series-1)", "Gemini misread"], ["hand", "var(--series-2)", "Hand transcription misread"],
                ["undecided", null, "Not yet decided"]];
const tip = document.getElementById("tip");
const roundTop = (x, y0, w, h, r) => h <= 0 ? "" :
  `M${x},${y0 + h}V${y0 + Math.min(r, h)}Q${x},${y0} ${x + Math.min(r, w / 2)},${y0}H${x + w - Math.min(r, w / 2)}Q${x + w},${y0} ${x + w},${y0 + Math.min(r, h)}V${y0 + h}Z`;
BINS.forEach((bin, i) => {
  const cx = L + slot * i + slot / 2 + (i === n - 1 ? gapBefore : 0);
  const x0 = cx - (3 * bw + 2 * gap) / 2;
  series.forEach(([key, color, label], s) => {
    const v = DATA[key][i], x = x0 + s * (bw + gap), top = y(v), h = y(0) - top;
    if (v > 0) {
      el("path", color ? {d: roundTop(x, top, bw, h, 4), fill: color}
                       : {d: roundTop(x + 0.75, top + 0.75, bw - 1.5, h - 0.75, 4), fill: "none",
                          stroke: "var(--text-secondary)", "stroke-width": 1.5, "stroke-dasharray": "3 2"});
      el("text", {x: x + bw / 2, y: top - 5, "text-anchor": "middle", class: "val"}).textContent = v;
    }
    const hit = el("rect", {x: x - 1, y: T, width: bw + 2, height: y(0) - T, fill: "transparent"});
    hit.addEventListener("mousemove", e => { tip.style.display = "block";
      tip.innerHTML = `<b>${bin}</b><br>${label}: ${v}`;
      tip.style.left = (e.clientX + 12) + "px"; tip.style.top = (e.clientY + 12) + "px"; });
    hit.addEventListener("mouseleave", () => tip.style.display = "none");
  });
  el("text", {x: cx, y: H - B + 20, "text-anchor": "middle", class: "cat"}).textContent = bin;
});
el("line", {x1: L, x2: W - R, y1: y(0), y2: y(0), stroke: "var(--text-secondary)", "stroke-width": 1});
const sep = L + slot * (n - 1) + gapBefore / 2;
el("line", {x1: sep, x2: sep, y1: T + 10, y2: y(0), stroke: "var(--grid)", "stroke-width": 1});
el("text", {x: 6, y: 12}).textContent = "Misread figures";
const tb = document.querySelector("#tbl tbody");
BINS.forEach((b, i) => { const r = tb.insertRow(); [b, DATA.gemini[i], DATA.hand[i], DATA.undecided[i]].forEach(v => r.insertCell().textContent = v); });
</script>
</body></html>
"""


def write_check_sheet(rows):
    """cust4_two_readings_to_check.csv: every disagreement between the readers (except pairs that are different
    entries), for checking on the page image. The two readings are shown in an order fixed by a hash of the record,
    not by reader, so the checker does not know which is the machine's; rows run from the most pounds at stake to
    the least. Answers already given are kept when the
    sheet is rewritten. which_is_right: 1, 2, neither (give figure_on_page), both (the page bears both out: a
    notation), illegible, or not found."""
    old = {(r["record_id"], r["field"], frozenset((r["reading_1"], r["reading_2"]))): r for r in check_sheet_rows()}
    cols = ["check_no", "year", "tna_ref", "ledger_page", "image_on_spark", "line_on_image", "line_above",
            "line_below", "origin", "heading", "division", "field", "unit", "pounds_at_stake", "reading_1", "reading_2",
            "which_is_right", "unsure", "figure_on_page", "notes", "record_id"]
    out, seen = [], set()
    for r in rows:
        key = (r["record_id"], r["field"], frozenset((r["machine_reading"], r["hand_reading"])))
        if r["misread_by"] == "not_same_line" or key in seen:
            continue  # the two hand sources can disagree with the same figure the same way: check it once
        seen.add(key)
        l = r["_line"]  # same_on_page rows stay on the sheet with their answer
        flip = hashlib.sha256((r["record_id"] + r["field"]).encode()).digest()[0] % 2
        r1, r2 = (r["hand_reading"], r["machine_reading"]) if flip else (r["machine_reading"], r["hand_reading"])
        rows_on = sorted(PAGE.get((l["vol"], l["image"]), {}))
        i = rows_on.index(int(l["row"] or 0)) if int(l["row"] or 0) in rows_on else -1
        prev = old.get(key, {})
        out.append({"year": r["year"], "tna_ref": r["tna_ref"], "ledger_page": r["ledger_page"],
                    "image_on_spark": image_path(l["vol"], l["image"]) or prev.get("image_on_spark", ""),
                    "line_on_image": f"{i + 1} of {len(rows_on)}" if i >= 0 else "",
                    "line_above": PAGE[(l["vol"], l["image"])].get(rows_on[i - 1], "") if i > 0 else "",
                    "line_below": PAGE[(l["vol"], l["image"])].get(rows_on[i + 1], "") if 0 <= i < len(rows_on) - 1 else "",
                    "origin": r["origin"], "heading": r["heading"], "division": r["division"], "field": r["field"],
                    "unit": r["unit"], "pounds_at_stake": r["pounds_at_stake"], "reading_1": r1, "reading_2": r2,
                    "which_is_right": prev.get("which_is_right", ""), "unsure": prev.get("unsure", ""),
                    "figure_on_page": prev.get("figure_on_page", ""),
                    "notes": prev.get("notes", ""), "record_id": r["record_id"]})
    # largest first: the pounds a disagreement moves the figure by (unweighable ones last), so that checking the top
    # of the sheet settles most of the money at stake
    out.sort(key=lambda x: (-float(x["pounds_at_stake"] or -1), x["year"], x["tna_ref"], x["image_on_spark"],
                            x["line_on_image"], x["division"], x["field"]))
    for n, x in enumerate(out, 1):
        x["check_no"] = n
    with open(CHECK_SHEET, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, cols)
        w.writeheader()
        w.writerows(out)


TIMBER_PERIODS = [("1825-1829", 1825, 1829), ("1830-1852", 1830, 1852), ("1853-1899", 1853, 1899)]


def without_unsure(rows_in, other, ratio_bound):
    """The test again without the page answers marked not sure, to show whether they move the result."""
    unsure = [r for r in rows_in if r["strength"] == "not sure" and r["misread_by"] in ("layer", "hand")]
    if not unsure:
        return []
    L = sum(r["misread_by"] == "layer" for r in rows_in if r not in unsure)
    H = sum(r["misread_by"] == "hand" for r in rows_in if r not in unsure)
    u = Counter(r["misread_by"] for r in unsure)
    tail = (f"this layer misread {L:,} and {other} {H:,}: the chance of this layer losing {L:,} or fewer if both "
            f"erred equally often is {binom_tail(L, L + H):.2g}, its error rate at most "
            f"{ratio_bound(L, L + H):.2f} times {other}'s (95%)" if L + H else "no disagreement is decided")
    return [f"**Without the answers marked not sure.** {len(unsure):,} page-image answers were marked not sure "
            f"(the better of two plausible readings; {u['layer']:,} against this layer, {u['hand']:,} against "
            f"{other}). Without them, {tail}.\n"]


MATERIAL_SHARE, MATERIAL_POUNDS = 0.01, 10  # a misreading that matters: 1% of the figure and £10 or more


def size_of(field, a, b, unit, line_farthings):
    """How far apart two readings are: (share of the larger, pounds at stake). For a value the pounds are the
    difference itself; for a quantity they are its share times the line's value, so quantities in any unit are
    weighed in money. None where a reading is not a number or the line has no value."""
    if field == "value":
        x, y = pence(a), pence(b)
        if x is None or y is None or not max(x, y):
            return None, None
        return abs(x - y) / max(x, y), abs(x - y) / 960
    ra, rb = readings(a, unit), readings(b, unit)
    if not ra or not rb:
        return None, None
    d, x, y = min((abs(p - q), p, q) for p in ra for q in rb)
    if not max(x, y):
        return None, None
    rel = float(d / max(x, y))
    return rel, (rel * line_farthings / 960 if line_farthings else None)


def line_farthings(*values):
    """The line's value for weighing a quantity: the smaller of the readings given (a misread value should not
    inflate the stake)."""
    v = [x for x in (pence(s) for s in values) if x]
    return min(v) if v else None


def money_section(rows_in, pounds_compared, other, ratio_bound):
    """The disagreements weighed by what they do to the figures: pounds misstated per pound compared (a quantity
    weighed by its line's value), and the test again on material misreadings only (MATERIAL_SHARE of the figure and
    MATERIAL_POUNDS or more), since a slip in the shillings or the cwt hardly moves a trade series."""
    def stake(r):
        return r["_size"][1] or 0.0

    def material(r):
        rel, pounds = r["_size"]
        return rel is not None and rel >= MATERIAL_SHARE and (pounds is None or pounds >= MATERIAL_POUNDS)
    by = defaultdict(float)
    mat = Counter()
    for r in rows_in:
        v = r["misread_by"] if r["misread_by"] in ("layer", "hand", "both") else "undecided"
        by[v] += stake(r)
        if material(r):
            mat[v] += 1
    T = pounds_compared
    if not T:
        return []

    def per(x):
        return f"{100 * x / T:.3f}%"
    unknown = sum(1 for r in rows_in if r["_size"][1] is None)
    Lm, Hm = mat["layer"], mat["hand"]
    out = [f"**Weighed in money.** The figures compared stand for £{T:,.0f}. A misreading is weighed by the pounds it "
           "moves the figure (a quantity: the share it is out, times the line's value):\n",
           "| Reader | Pounds misstated, decided | Per pound compared | With every undecided disagreement counted against it |",
           "|---|---|---|---|",
           f"| This layer | £{by['layer'] + by['both']:,.0f} | {per(by['layer'] + by['both'])} | "
           f"{per(by['layer'] + by['both'] + by['undecided'])} |",
           f"| {other[0].upper() + other[1:]} | £{by['hand'] + by['both']:,.0f} | {per(by['hand'] + by['both'])} | "
           f"{per(by['hand'] + by['both'] + by['undecided'])} |", "",
           f"Undecided disagreements put £{by['undecided']:,.0f} at stake; the check sheet lists the largest first." +
           (" `cust4_two_readings_error_sizes.html` draws these misreadings as a histogram by pounds at stake."
            if other == "the hand transcription" else "")
           + (f" {unknown:,} disagreements on lines with no value cannot be weighed." if unknown else "") + "\n",
           f"**Material misreadings only** ({100 * MATERIAL_SHARE:g}% of the figure and £{MATERIAL_POUNDS} or more): this "
           f"layer {Lm:,}, {other} {Hm:,}, undecided {mat['undecided']:,}" +
           (f"; the chance of this layer losing {Lm:,} or fewer of {Lm + Hm:,} if both erred equally often is "
            f"{binom_tail(Lm, Lm + Hm):.2g}, its rate at most {ratio_bound(Lm, Lm + Hm):.2f} times {other}'s (95%)."
            if Lm + Hm else ".") + "\n"]
    return out


def prf_table(N, L, H, B, U, X, hand_label):
    """Precision, recall and F of each reader on the matched figures, as ranges. On lines matched one to one a
    misreading costs precision and recall alike; a figure this layer marked not legible is an abstention, which
    costs recall only. With no reading taken as right, the low end counts every undecided disagreement (and, for the
    hand, every figure this layer could not read) as that reader's error, the high end none of them."""
    def f(p, r):
        return 2 * p * r / (p + r) if p + r else 0.0

    def row(label, given, wrong, open_):
        p_lo, p_hi = (given - wrong - open_) / given, (given - wrong) / given
        r_lo, r_hi = (given - wrong - open_) / N, (given - wrong) / N
        return (f"| {label} | {given:,} | {100 * p_lo:.1f}-{100 * p_hi:.1f}% | {100 * r_lo:.1f}-{100 * r_hi:.1f}% | "
                f"{100 * f(p_lo, r_lo):.1f}-{100 * f(p_hi, r_hi):.1f}% |")
    if not N:
        return []
    return ["**Precision, recall and F** on these figures (ranges: low end with every undecided disagreement counted "
            "as that reader's error, high end with none; a figure this layer marked not legible is an abstention, "
            "which lowers its recall but not its precision, and is undecided for the other reader). They narrow to "
            "single figures as the check sheet is answered. Lines that either reader left out, added, or could not "
            "be paired are not in them.\n",
            "| Reader | Figures given a reading | Precision | Recall | F |", "|---|---|---|---|---|",
            row("This layer (machine reading)", N - X, L + B, U),
            row(hand_label, N, H + B, U + X), ""]


def timber_section(trows, counts, pct, ci, ratio_bound):
    """The report's section on the colonial timber workbook: scored apart from Layer 1, since the two hand
    sources overlap (Canada's timber, 1825-1852) and a figure must not be counted twice."""
    if counts is None:
        return ["## Second hand source: the colonial timber workbook\n",
                "Not run: the workbook (`OE_HAND_TIMBER_XLSX`) is not on this machine.\n"]
    rin = [r for r in trows if r["misread_by"] not in ("not_same_line", "same_on_page")]
    N = counts["compared"]
    v = Counter(r["misread_by"] for r in rin)
    L, H, B, U, X = v["layer"], v["hand"], v["both"], v["undecided"], v["layer_unreadable"]
    dec = L + H
    per = defaultdict(Counter)
    for r in rin:
        per[next(n for n, a, b in TIMBER_PERIODS if a <= int(r["year"]) <= b)][r["misread_by"]] += 1
    ev = Counter((r["misread_by"], r["evidence"], r["strength"]) for r in rin if r["misread_by"] in ("layer", "hand"))
    out = ["## Second hand source: the colonial timber workbook, 1825-1899\n",
           "A hand transcription of the ledgers' timber lines for each British North American colony: one quantity "
           "for each heading group, colony and year, into England (1825-1829) or the United Kingdom (from 1830). "
           "Each workbook figure is set against this layer's lines for the same year, colony (or colonies) and "
           "heading group, never against its figures. Where the group is one ledger line on this layer's side the "
           "figure was read twice and is scored; where it is several lines the workbook figure is their sum, and a "
           "difference cannot be put on one figure, so those are counted but not scored. Disagreements are decided "
           "by the line's British + foreign = total (this layer's reading of the parts), by its value per unit "
           "against the other lines of the heading that year (the workbook has no values, so the line's value as "
           "this layer read it is tested with each quantity), or by a curated verdict. Scored apart from Layer 1: "
           "the two hand sources overlap for Canada's timber in 1825-1852.\n",
           f"- One ledger line each side: **{N:,}** figures; {counts['rounded']:,} differ by less than the workbook's "
           "smallest part (it gives whole loads, or loads and feet) and count as read alike.",
           f"- Sums of several lines (not scored): {counts['sum of several lines: alike']:,} alike, "
           f"{counts['sum of several lines: differ']:,} differ.",
           "- Not compared: " + "; ".join(f"{k} {n:,}" for k, n in sorted(counts.items())
                                          if k not in ("compared", "alike", "rounded") and not k.startswith("sum of")) + ".\n",
           "| | Figures | Share |", "|---|---|---|",
           f"| Read alike | {N - len(rin):,} | {pct(N - len(rin), N)} |",
           f"| Differ: this layer misread | {L:,} | {pct(L, N)} |",
           f"| Differ: the workbook misread | {H:,} | {pct(H, N)} |",
           f"| Differ: both misread | {B:,} | {pct(B, N)} |",
           f"| Differ: this layer marked the figure not legible | {X:,} | {pct(X, N)} |",
           f"| Differ: no check decides | {U:,} | {pct(U, N)} |", "",
           "| Reader | Decided misreadings | Rate | 95% interval | Undecided counted against it |", "|---|---|---|---|---|",
           f"| This layer | {L + B:,} | {pct(L + B, N)} | {ci(L + B, N)} | {pct(L + B + U, N)} |",
           f"| Workbook | {H + B:,} | {pct(H + B, N)} | {ci(H + B, N)} | {pct(H + B + U, N)} |", ""] + prf_table(N, L, H, B, U, X, "Workbook")
    if dec:
        out.append(f"**Test.** Of {dec:,} decided disagreements this layer misread {L:,} and the workbook {H:,}: the "
                   f"chance of this layer losing {L:,} or fewer if both erred equally often is {binom_tail(L, dec):.2g}; "
                   f"its error rate is at most **{ratio_bound(L, dec):.2f} times** the workbook's (95%).\n")
    out += without_unsure(rin, "the workbook", ratio_bound)
    out += money_section(rin, counts["pounds"], "the workbook", ratio_bound)
    out += ["| Period | This layer misread | Workbook misread | Undecided | Not legible |", "|---|---|---|---|---|"]
    for name, _, _ in TIMBER_PERIODS:
        c = per[name]
        out.append(f"| {name} | {c['layer']:,} | {c['hand']:,} | {c['undecided']:,} | {c['layer_unreadable']:,} |")
    out += ["", "| Misread by | Evidence | Strength | Figures |", "|---|---|---|---|"]
    for (a, b, c), n in sorted(ev.items()):
        out.append(f"| {a} | {b} | {c or '-'} | {n:,} |")
    return out + [""]


def report(rows, n_lines, n_excluded, n_fig, skipped, timber_rows=(), timber_counts=None, n_two_rows=0):
    rows_in = [r for r in rows if r["misread_by"] not in ("not_same_line", "same_on_page")]
    N = n_fig["amount"] + n_fig["value"]
    v = Counter(r["misread_by"] for r in rows_in)
    L, H, B, U, X = v["layer"], v["hand"], v["both"], v["undecided"], v["layer_unreadable"]
    by_line = defaultdict(set)
    for r in rows_in:
        by_line[r["record_id"].rsplit("_", 1)[0]].add(r["misread_by"])
    lines_with = Counter(f for s in by_line.values() for f in s)
    only_l = sum(1 for s in by_line.values() if "layer" in s and "hand" not in s)
    only_h = sum(1 for s in by_line.values() if "hand" in s and "layer" not in s)
    dec = L + H

    def pct(k, n):
        return f"{100 * k / n:.2f}%" if n else "-"

    def ci(k, n):
        lo, hi = wilson(k, n)
        return f"{100 * lo:.2f}-{100 * hi:.2f}%"

    def ratio_bound(k, n):
        """Upper 95% bound on (this layer's error rate) / (the hand's), from the share of decided disagreements
        this layer loses."""
        hi = wilson(k, n)[1]
        return hi / (1 - hi) if hi < 1 else float("inf")
    kinds = Counter((r["misread_by"], r["kind"]) for r in rows_in)
    ev = Counter((r["misread_by"], r["evidence"], r["strength"]) for r in rows_in if r["misread_by"] in ("layer", "hand"))
    era_rows = defaultdict(Counter)
    year_rows = defaultdict(Counter)
    for r in rows_in:
        era_rows[era(r["year"])][r["misread_by"]] += 1
        year_rows[r["year"]][r["misread_by"]] += 1
    out = ["# Two readings of the CUST 4 ledgers: this layer and the hand transcriptions\n",
           "Generated by `scripts/compare_cust4_two_readings.py`; regenerated on every run. Neither reading is taken "
           "as right. Each disagreement is decided, where it can be, by evidence neither reader produced: the "
           "ledger's own sums on the line (each reading tested in its own line and in the other's), the official "
           "rate per unit (from the line's other English divisions, or from other countries' lines of the same "
           "heading that year), or a curated verdict with its evidence. Figures are compared as first read, before "
           "any correction the build makes. Every disagreement, with its evidence, is in `cust4_two_readings.tsv`. "
           "The figures the build corrects from hand transcriptions (`curated_cust4_hand_checked_figures.tsv`) are "
           "not used as verdicts: that file was collected by looking for this layer's errors only, so it would "
           "score one reader with more scrutiny than the other. They count only as the checks here or the page "
           "image decide them; their evidence is in the note.\n",
           "## What is compared\n",
           "- Hand transcription: Layer 1's CUST 4 series for British North America, 1809-1852 (quantity and value "
           "in each division).",
           f"- Lines matched one to one by year, place and commodity concept, never by their figures: **{n_lines:,}** "
           f"lines, **{N:,}** figures ({n_fig['amount']:,} quantities, {n_fig['value']:,} values). Figures equal in "
           f"another notation (14939 1/2 and 14939.5; 4 dozen 11 and 59) are read alike; {n_fig['rounded']:,} differ "
           "by less than one of the unit's smallest part (the hand rounded a fraction) and are counted as read alike.",
           f"- Left out: {n_excluded:,} matched lines ({n_fig['excluded']:,} figures) where the hand figure is this "
           "line plus another ledger line of the same kind of goods (the hand series adds several headings under one "
           "name: its 'Oars' is the ledger's Oars and Oars Free). Hand lines not matched: " +
           "; ".join(f"{k} {n:,}" for k, n in skipped.most_common()) + ". "
           f"Also left out: {n_two_rows:,} figures where the hand series gives one name to two rows of different "
           "figures in a division (the same line copied twice with a difference, or two ledger lines under one name, "
           "as 1837 Canada's two 'Lathwood 5ft long or upwards', one of them the ledger's 'under 5 feet'): which row "
           "is the ledger line could be told only from the figures.\n",
           "## Result\n",
           "| | Figures | Share of figures compared |", "|---|---|---|",
           f"| Read alike | {N - len(rows_in):,} | {pct(N - len(rows_in), N)} |",
           f"| Differ: this layer misread | {L:,} | {pct(L, N)} |",
           f"| Differ: the hand transcription misread | {H:,} | {pct(H, N)} |",
           f"| Differ: both misread | {B:,} | {pct(B, N)} |",
           f"| Differ: this layer marked the figure (or part of it) not legible | {X:,} | {pct(X, N)} |",
           f"| Differ: no check decides | {U:,} | {pct(U, N)} |", "",
           "Error rate of each reader on the same figures (95% interval on the decided count), and with every "
           "undecided disagreement counted against it:\n",
           "| Reader | Decided misreadings | Rate | 95% interval | Undecided counted against it |",
           "|---|---|---|---|---|",
           f"| This layer (machine reading) | {L + B:,} | {pct(L + B, N)} | {ci(L + B, N)} | {pct(L + B + U, N)} |",
           f"| Hand transcription | {H + B:,} | {pct(H + B, N)} | {ci(H + B, N)} | {pct(H + B + U, N)} |", "",
           *prf_table(N, L, H, B, U, X, "Hand transcription"),
           f"**Test.** Of the {dec:,} disagreements a check decides for one reader, this layer misread {L:,} and the "
           f"hand transcription {H:,}. If the two erred equally often, each would go either way with even odds: the "
           f"chance of this layer losing {L:,} or fewer is {binom_tail(L, dec):.2g}, and of losing {L:,} or more "
           f"{1 - binom_tail(L - 1, dec) if L else 1:.2g}. The share this layer loses is {pct(L, dec)} "
           f"(95% interval {ci(L, dec)}), so its error rate is at most **{ratio_bound(L, dec):.2f} times** the hand "
           f"transcription's (95%).\n",
           *without_unsure(rows_in, "the hand transcription", ratio_bound),
           *money_section(rows_in, n_fig["pounds"], "the hand transcription", ratio_bound),
           f"**By line** (figures on one line are not independent): of {len(by_line):,} lines with a disagreement, "
           f"{only_l:,} have only figures this layer misread and {only_h:,} only figures the hand misread "
           f"({lines_with['undecided']:,} have an undecided one). The same test on lines: chance of this layer losing "
           f"{only_l:,} or fewer of {only_l + only_h:,} if both erred equally often {binom_tail(only_l, only_l + only_h):.2g}; "
           f"its error rate at most {ratio_bound(only_l, only_l + only_h):.2f} times the hand's (95%).\n",
           "### By ledger layout\n",
           "| Layout | Figures | This layer misread | Hand misread | Undecided | Not legible |", "|---|---|---|---|---|---|"]
    for name, _, _ in LAYOUTS:
        c = era_rows[name]
        out.append(f"| {name} | {n_fig['era_' + name]:,} | {c['layer']:,} | {c['hand']:,} | {c['undecided']:,} | "
                   f"{c['layer_unreadable']:,} |")
    out += ["", "### By year\n",
            "A year whose share of disagreements stands well above its neighbours is a ledger hard to read (faded or "
            "blurred images), or a year the hand series took from another copy.\n",
            "| Year | Figures | This layer misread | Hand misread | Undecided | Not legible | Differ |",
            "|---|---|---|---|---|---|---|"]
    for y in sorted(k[5:] for k in n_fig if k.startswith("year_")):
        c, n = year_rows[y], n_fig["year_" + y]
        out.append(f"| {y} | {n:,} | {c['layer']:,} | {c['hand']:,} | {c['undecided']:,} | {c['layer_unreadable']:,} | "
                   f"{pct(sum(c.values()), n)} |")
    out += ["",
            "### How the disagreements were decided\n",
            "| Misread by | Evidence | Strength | Figures |", "|---|---|---|---|"]
    for (a, b, c), n in sorted(ev.items()):
        out.append(f"| {a} | {b} | {c or '-'} | {n:,} |")
    out += [""] + timber_section(timber_rows, timber_counts, pct, ci, ratio_bound)
    out += ["## Notes\n", "A sum one of whose parts is zero is a weak test: a figure misread the same way in the part and the "
            "total still adds up. A verdict from the reader's own line rests on that reader having copied the total "
            "rather than computed it; the hand line fails its own sums in some lines, so it was copied at least "
            "there.\n",
            "Kind of disagreement (one slip: one digit misread, left out or added, or two swapped; another division: "
            "the figure is the same line's figure for another division): " +
            ", ".join(f"{a} / {b} {n:,}" for (a, b), n in sorted(kinds.items())) + ".\n",
            "## What this does not measure\n",
            "- A figure both readers misread the same way: they agree, and no comparison can see it. The hand check of "
            "a random sample against the page images measures it.",
            "- Errors that prevent a one-to-one match: a heading or a place misread, a line left out by either reader.",
            "- The ledgers after 1852, except the British North American timber lines the workbook covers.",
            "- The hand transcription's choice of what to transcribe: lines it adds together are left out, not counted "
            "as errors."]
    (OUT / "CUST4_TWO_READINGS_REPORT.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    print("\n".join(out[8:40]))


if __name__ == "__main__":
    main()
