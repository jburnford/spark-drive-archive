"""One reader for CUST 4 quantities, shared by the Layer 2 build, the site's map and chart, and the comparisons.

A ledger amount such as 12.3.14 is read down a chain of parts (cwt, qr, lb) from the part the unit names. The chains
are the period's own tables of measures; which chain and part each unit spelling uses is curated in
curated_cust4_unit_scales.tsv, and the spellings deliberately not read as quantities (values written in the quantity
column, shipping returns, measures whose size the sources do not settle) are listed with a reason in
curated_cust4_units_left_out.tsv. A unit in neither table is new: callers stop on it (unread_units).
"""
import csv
import re
from fractions import Fraction
from pathlib import Path

CUST4 = Path(__file__).resolve().parent.parent / "layer2_llm" / "cust4"
SCALES = CUST4 / "curated_cust4_unit_scales.tsv"
LEFT_OUT = CUST4 / "curated_cust4_units_left_out.tsv"

# Each family: its parts, largest first, with the size of each in the family's base unit.
CHAINS = {
    "weight": [("ton", 2240), ("cwt", 112), ("qr", 28), ("lb", 1), ("oz", Fraction(1, 16))],  # base: lb
    "troy_weight": [("oz", 20), ("dwt", 1)],                                                    # base: pennyweight
    "grain": [("qr", 8), ("bush", 1)],                                                          # base: bushel
    "liquid": [("tun", 252), ("hhd", 63), ("gal", 1)],                                          # base: gallon
    "proof_gallons": [("gal", 1)],
    "timber_cubic": [("load", 50), ("ft", 1)],                                                  # base: cubic ft
    "wood_fathoms": [("fathom", 216), ("ft", 1)],        # base: cubic ft; firewood and lathwood, "Fathoms (216 cubic feet)"
    "timber_pieces": [("c", 120), ("qr", 30), ("no", 1)],              # base: piece (the ledgers' "Gt. Hds. of 120")
    "count": [("doz", 12), ("no", 1)],
    "great_hundreds": [("gth", 1)],                      # eggs; the great hundred differs by place, so not converted
    "pairs": [("doz", 12), ("pair", 1)],
    "pieces": [("piece", 1)],
    "barrels": [("barrel", 1)],                          # barrel size differs by good; kept per commodity
    "length_yards": [("yd", 1)],
    "length_ells": [("c", 120), ("qr", 30), ("ell", 1)],  # base: ell (the customs hundred of canvas is 120 ells)
    "area_square_yards": [("sqyd", 1)],
}
# Money written in pounds, shillings and pence; used only to check British + foreign = total on value columns.
MONEY = [("pound", 240), ("s", 12), ("d", 1)]

# The base unit's own name for each family, where the smallest part listed is not the one of size 1.
BASE_NAMES = {"liquid": "gal", "timber_pieces": "piece", "troy_weight": "dwt", "timber_cubic": "cubic ft", "wood_fathoms": "cubic ft",
              "proof_gallons": "proof gal", "great_hundreds": "great hundred"}

AMOUNT_RE = re.compile(r"(\d+(?:\.\d+)*)?(?:\s*(\d+)/(\d+))?")


def load_scales(path=SCALES):
    """unit_norm -> (family, the chain of parts read from the unit's lead part)."""
    scales = {}
    with open(path, encoding="utf-8", newline="") as fh:
        for i, r in enumerate(csv.DictReader(fh, delimiter="\t"), 2):
            chain = CHAINS.get(r["family"], [])
            names = [n for n, _ in chain]
            lead = names.index(r["lead_part"]) if r["lead_part"] in names else -1
            if (lead < 0 or not r["rationale"].strip() or not 1 <= int(r["max_parts"]) <= len(chain) - lead
                    or r["unit_norm"] in scales):
                raise SystemExit(f"{path.name} line {i}: bad family, lead part, parts or rationale, or a repeated unit")
            scales[r["unit_norm"]] = (r["family"], chain[lead:lead + int(r["max_parts"])])
    return scales


def load_left_out(path=LEFT_OUT, scales=None):
    """unit_norm -> reason_kind for the spellings deliberately not read as quantities."""
    left = {}
    with open(path, encoding="utf-8", newline="") as fh:
        for i, r in enumerate(csv.DictReader(fh, delimiter="\t"), 2):
            if not r["reason_kind"].strip() or not r["rationale"].strip() or r["unit_norm"] in left:
                raise SystemExit(f"{path.name} line {i}: missing reason or a repeated unit")
            if scales is not None and r["unit_norm"] in scales:
                raise SystemExit(f"{path.name} line {i}: {r['unit_norm']!r} is also in {SCALES.name}")
            left[r["unit_norm"]] = r["reason_kind"]
    return left


def read_parts(amount, chain):
    """The amount in the chain's base unit, or None when it cannot be read with certainty: more parts than the chain
    has, or a lower part not smaller than one of the part above it."""
    m = AMOUNT_RE.fullmatch((amount or "").strip())
    if not chain or not m or not (m.group(1) or m.group(2)) or (m.group(3) and int(m.group(3)) == 0):
        return None
    parts = [int(x) for x in m.group(1).split(".")] if m.group(1) else [0]
    if len(parts) > len(chain):
        return None
    for k in range(1, len(parts)):
        if parts[k] * chain[k][1] >= chain[k - 1][1]:
            return None
    q = sum(Fraction(v) * chain[k][1] for k, v in enumerate(parts))
    if m.group(2):
        q += Fraction(int(m.group(2)), int(m.group(3))) * chain[len(parts) - 1][1]
    return q


def base_unit(family):
    """The name of the unit read_quantity counts in: the part of size 1."""
    return BASE_NAMES.get(family) or next(n for n, size in CHAINS[family] if size == 1)


def read_quantity(amount, unit, scales):
    """(family, quantity in the family's base unit as a Fraction), or None."""
    sc = scales.get(unit)
    if not sc:
        return None
    q = read_parts(amount, sc[1])
    return None if q is None else (sc[0], q)


def has_figure(amount):
    return bool(re.search(r"\d", amount or ""))


def unread_units(units_with_figures, scales, left_out):
    """Units carrying figures that are neither scaled nor left out on purpose: new spellings the build must stop on."""
    return sorted(u for u in set(units_with_figures) if u not in scales and u not in left_out)
