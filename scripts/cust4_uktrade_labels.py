"""Labels of the printed Annual Statements as read in uk-trade-db, made comparable with the CUST 4 ledgers.

Three things, all decided from labels, units and the order of the printed lines, never from figures:

  1. repair()   the faults of the raw per-engine tables (country_obs, country_obs_inf, country_obs_tn,
                country_obs_tn_inf), mended row by row so that each engine's reading of each volume stays a
                separate witness:
                  - uk-trade-db's own reference/group_repairs.csv (a run of rows filed under a stale heading,
                    named by volume, engine and row range; labels superseded for a year are set aside) and
                    reference/group_aliases.csv (misread group headings);
                  - a region header taken for an article ('OIL / West Africa'): the rows go back to the article
                    of the block they stand in and the region goes onto the country, as in uk-trade-db's
                    scripts/repair_country_as_article.py;
                  - an article printed under one group only, found under another group because the parser carried
                    a stale heading ('Cotton / Flax or Linseed' is Seeds: Flax or Linseed):
                    curated_uktrade_article_groups.tsv;
                  - a label that returns after other labels in the same reading of a volume is two printed tables
                    under one name: both runs are flagged and not compared.
  2. Crosswalk  curated_uktrade_label_crosswalk.tsv: the repaired printed (group, article, unit) -> concept_id,
                with the relation of the printed line to the concept and, where the printed line is one sort of
                the concept, the ledger heading it is the same line as.
  3. Origins    origin_id(): one identifier for the same origin in the ledger and in print, from this layer's
                origin crosswalk (two names linked exactly to one place are one origin) and
                curated_uktrade_origin_crosswalk.tsv (abbreviations, umbrella headings, synonyms; with the
                spellings uk-trade-db folds in reference/country_standardize.csv).

uk-trade-db is read only: OE_UKTRADE_DB (the DuckDB) and OE_UKTRADE_REF (its reference/ directory).
"""
import csv
import os
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "layer2_llm" / "cust4"
DB = Path(os.environ.get("OE_UKTRADE_DB", str(Path.home() / "uk_trade_db" / "db" / "uk_trade.duckdb")))
REF = Path(os.environ.get("OE_UKTRADE_REF", str(DB.parent.parent / "reference")))
TABLES = {"country_obs": "Chandra", "country_obs_inf": "Infinity", "country_obs_tn": "Chandra",
          "country_obs_tn_inf": "Infinity"}
ARTICLE_GROUPS = OUT / "curated_uktrade_article_groups.tsv"
LABEL_CROSSWALK = OUT / "curated_uktrade_label_crosswalk.tsv"
GROUP_NAMES = OUT / "curated_uktrade_group_names.tsv"
ORIGIN_CROSSWALK = OUT / "curated_uktrade_origin_crosswalk.tsv"
LEDGER_ORIGINS = OUT / "curated_cust4_origin_crosswalk.tsv"

# words that carry no meaning in a heading; 'other', 'not', 'unenumerated' and the like are kept
SIG_SMALL = {"of", "and", "the", "or", "a", "in", "for", "to", "c", "viz", "vizt"}
# region headers the parser takes for articles (the article of the block is lost, the region belongs to the country)
REGION_ARTICLES = {"eastern coast of africa", "east coast of africa", "east africa", "west africa",
                   "western coast of africa", "west coast of africa", "dutch possessions in indian seas",
                   "dutch possessions in the indian seas", "dutch possession in indian seas", "british east indies",
                   "south africa", "canada", "australia", "australasia"}
UNITS = {"cwts": "cwt", "cwt": "cwt", "owts": "cwt", "gwts": "cwt", "cyts": "cwt", "cuts": "cwt", "wts": "cwt",
         "cw": "cwt", "tons": "tons", "ton": "tons", "fons": "tons", "lbs": "lb", "lb": "lb", "number": "number",
         "no": "number", "gallons": "gallons", "gals": "gallons", "galls": "gallons", "gal": "gallons",
         "loads": "loads", "load": "loads", "louds": "loads", "lords": "loads", "bushels": "bushels",
         "bush": "bushels", "proof gallons": "proof gallons", "prf galls": "proof gallons",
         "pf gal": "proof gallons", "quarters": "quarters", "quarter": "quarters", "qrs": "quarters",
         "qr": "quarters", "tuns": "tuns", "tun": "tuns", "dozen packs": "dozen packs", "packets": "packets",
         "packet": "packets", "number of packets": "packets", "yards": "yards", "yds": "yards",
         "running yards": "yards", "dozen pairs": "dozen pairs", "doz pairs": "dozen pairs",
         "doz prs": "dozen pairs", "dz prs": "dozen pairs", "barrels": "barrels", "barrel": "barrels",
         "gross": "gross", "oz troy": "oz troy", "ozs troy": "oz troy", "ol troy": "oz troy",
         "ounces troy": "oz troy", "great hundreds": "great hundreds", "gt hunds": "great hundreds",
         "ct hunds": "great hundreds", "pieces": "pieces", "pairs": "pairs", "number of parcels": "parcels",
         "no of parcels": "parcels", "square yards": "square yards", "carats": "carats",
         "cubic feet": "cubic feet", "value": "value", "value l": "value"}
# units that measure the same thing: a printed line in one and a ledger line in the other is not a mismatch
UNIT_FAMILIES = [{"cwt", "tons", "lb"}, {"gallons", "tuns", "proof gallons"}, {"quarters", "bushels"},
                 {"number", "dozen pairs", "pairs", "gross", "great hundreds", "dozen packs", "packets"},
                 {"loads", "cubic feet"}]


def lkey(s):
    """A printed label as a key: lower case, line-break hyphens joined, 'continued' and punctuation dropped."""
    s = unicodedata.normalize("NFKC", s or "").replace(" ", " ")
    s = re.sub(r"(\w)-\s+(\w)", r"\1\2", s)
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[—–-]+\s*con(t|tinued|td)?\.?\s*$", "", s.strip())
    s = re.sub(r"\(?\bcontinued\b\)?\.?", "", s)
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def sig(s):
    """The words of a heading without order, small words or plural endings: two headings with one signature are
    the same wording."""
    return frozenset(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w
                     for w in lkey(s).split() if w not in SIG_SMALL)


def unit_key(u):
    k = lkey(u)
    return UNITS.get(k, "?" + k) if k else ""


def units_conflict(a, b):
    """True when both units are known and measure different things (a reason to doubt a mapping)."""
    if not a or not b or a == b or a.startswith("?") or b.startswith("?") or "value" in (a, b):
        return False
    return not any(a in f and b in f for f in UNIT_FAMILIES)


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


# ---------------------------------------------------------------------------------------------- printed rows

def read_printed(years, con=None):
    """Every import row of the volumes that print any of the years (all their years, so the order of the lines is
    whole), one dict per raw row. 'faults' collects what repair() did to the row."""
    import duckdb
    global UPSTREAM_REPAIRED
    con = con or duckdb.connect(str(DB), read_only=True)
    UPSTREAM_REPAIRED = upstream_repaired(con)
    # uk-trade-db's own label repair (scripts/repair_labels.py, from commit 67abe57): the parser's labels are kept in
    # parsed_*, the working columns carry the repaired ones, label_skip says why a row is set aside. The parsed
    # labels stay the rows' raw labels, which group_repairs.csv is keyed on.
    cols = ("parsed_group, parsed_article, parsed_country, label_fault, label_skip" if UPSTREAM_REPAIRED
            else "article_group, article, country_raw, null, null")
    rows = []
    for table, engine in TABLES.items():
        vols = [v[0] for v in con.execute(
            f"select distinct volume from {table} where flow = 'import' and year in ({','.join(map(str, years))})"
        ).fetchall()]
        for vol in vols:
            q = (f"select duty, article_group, article, country_raw, unit, year, quantity, value, row_seq, {cols} "
                 f"from {table} where flow = 'import' and volume = ? order by duty, row_seq")
            for (duty, grp, art, country, unit, year, qty, val, seq,
                 raw_grp, raw_art, raw_country, up_fault, up_skip) in con.execute(q, [vol]).fetchall():
                row = {"table": table, "engine": engine, "volume": vol, "duty": duty, "seq": seq,
                       "raw_group": raw_grp, "raw_article": raw_art, "group": grp, "article": art,
                       "country": country, "unit": unit, "year": year, "quantity": qty, "value": val,
                       "faults": [], "skip": up_skip or "", "upstream_fault": up_fault or "", "region": ""}
                if "region_as_article" in re.findall(r"\w+", row["upstream_fault"]):
                    # upstream gave the row its block's article; whether the region goes onto the country is
                    # decided here, by this layer's origins (upstream leaves off a region before a common name,
                    # and 'Portuguese Possessions' on the Eastern Coast of Africa is not those of West Africa)
                    row["country"], row["region"] = raw_country, re.sub(r"\s+", " ", raw_art or "").strip()
                rows.append(row)
    return rows


UPSTREAM_REPAIRED = False


def uktrade_commit():
    """The uk-trade-db commit read (the checkout that holds REF), and whether its reference/ folder has uncommitted
    changes. Recorded in the report and, from it, in MANIFEST.json."""
    import subprocess
    repo = REF.parent
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(repo), "status", "--porcelain", "--untracked-files=no", "--", "reference"],
                           capture_output=True, text=True).stdout.strip()
    return sha, bool(dirty)


def upstream_repaired(con):
    """True when the uk-trade-db database carries its own label repair (columns parsed_* and label_skip)."""
    have = {c for (c,) in con.execute("select column_name from information_schema.columns "
                                       "where table_name = 'country_obs'").fetchall()}
    return {"parsed_group", "parsed_article", "label_fault", "label_skip"} <= have


def count_upstream(rows):
    """What uk-trade-db's label repair did to the rows read (counted for the report; nothing is changed here)."""
    n = Counter()
    for r in rows:
        faults = set(re.findall(r"\w+", r.get("upstream_fault", "")))
        if r["skip"] == "label runs on past its total":
            n["rows under a label that runs on past its total (set aside upstream)"] += 1
        if "heading_unit" in faults:
            n["rows with a heading in the unit column (cleared upstream)"] += 1
    return n


def apply_group_repairs(rows):
    """uk-trade-db's reference/group_repairs.csv, as scripts/integrate_sources.py applies it, but to every raw row:
    a row range of one engine's reading of a volume takes the attested group, article and unit (and country, and a
    one-row label shift, where the repair says so); a label superseded for a year is wrong in every reading and its
    rows, unless a repair re-homed them, are set aside. The repairs were proved upstream on the print's own totals,
    never on the ledgers."""
    path = REF / "group_repairs.csv"
    if not path.exists():
        return Counter()
    with open(path, encoding="utf-8", newline="") as fh:
        repairs = [g for g in csv.DictReader(fh) if g["flow"] == "import"]
    index = defaultdict(list)
    for i, r in enumerate(rows):
        index[(r["engine"], r["volume"], r["raw_group"], r["raw_article"] or None)].append(i)
    supersede, taken, n = set(), set(), Counter()
    for g in repairs:
        for y in (g.get("supersede_years") or "").split(";"):
            if y.strip():
                supersede.add((g["article_group"].upper(), (g["article"] or "").strip(), int(y)))
    for g in repairs:
        engine = "Infinity" if (g.get("obs_source") or "").strip() == "inf" else "Chandra"
        lo, hi = int(g["seq_start"]), int(g["seq_end"])
        sel = sorted((i for i in index.get((engine, g["volume"], g["article_group"], g["article"] or None), [])
                      if lo <= rows[i]["seq"] <= hi), key=lambda i: rows[i]["seq"])
        years = {int(t) for t in re.split(r"[;,]", g.get("years") or "") if t.strip()}
        if years:
            sel = [i for i in sel if rows[i]["year"] in years]
        if (g.get("label_shift") or "").strip() == "1":  # every figure belongs to the label one row down
            labels = [rows[i]["country"] for i in sel]
            for j, i in enumerate(sel):
                rows[i]["country"] = labels[j + 1] if j + 1 < len(labels) else None
                rows[i]["faults"].append("label_shift")
        for i in sel:
            r = rows[i]
            taken.add(i)
            r["group"], r["article"] = g["new_group"], (g["new_article"] or None)
            if (g.get("new_unit") or "").strip():
                r["unit"] = g["new_unit"]
            if (g.get("new_country") or "").strip():
                r["country"] = g["new_country"]
            if (g.get("strip_values") or "").strip() == "1":
                r["value"] = None
            r["faults"].append("group_repair")
        n["rows re-homed by group_repairs.csv"] += len(sel)
    for i, r in enumerate(rows):
        if i not in taken and r["year"] is not None and \
                ((r["raw_group"] or "").upper(), (r["raw_article"] or "").strip(), int(r["year"])) in supersede:
            r["skip"] = "label superseded upstream"
            n["rows under a label superseded upstream"] += 1
    return n


def apply_group_aliases(rows):
    path = REF / "group_aliases.csv"
    if not path.exists():
        return Counter()
    with open(path, encoding="utf-8", newline="") as fh:
        alias = {r["wrong_group"]: r["right_group"] for r in csv.DictReader(fh)}
    n = Counter()
    for r in rows:
        if r["group"] in alias:
            r["group"] = alias[r["group"]]
            r["faults"].append("group_alias")
            n["rows with a misread group heading"] += 1
    return n


def apply_region_articles(rows, standalone):
    """A region header read as an article. The rows belong to the article of the block they stand in (the row
    before them in the same reading, when it has the same group); the region goes onto the country unless the
    country is a name that stands alone (then the region was already stale)."""
    n = Counter()
    prev = None
    for r in rows:  # rows are in reading order: table, volume, duty, row_seq
        same_run = prev is not None and (prev["table"], prev["volume"], prev["duty"]) == \
            (r["table"], r["volume"], r["duty"])
        if r.get("region"):  # article already repaired upstream
            c = r["country"] or ""
            if c and lkey(c) != "total" and " : " not in c and not standalone(c):
                r["country"] = f"{r['region']} : {c}"
            r["faults"].append("region_as_article")
            n["rows under a region header read as an article"] += 1
        elif lkey(r["article"]) in REGION_ARTICLES and "group_repair" not in r["faults"]:
            region = re.sub(r"\s+", " ", r["article"]).strip()
            if same_run and lkey(prev["group"]) == lkey(r["group"]):
                r["article"] = prev["article"]
                r["unit"] = r["unit"] or prev["unit"]
            else:
                r["article"] = None
                r["skip"] = "article lost under a region header"
            c = r["country"] or ""
            if c and lkey(c) != "total" and " : " not in c and not standalone(c):
                r["country"] = f"{region} : {c}"
            r["faults"].append("region_as_article")
            n["rows under a region header read as an article"] += 1
        prev = r
    return n


def load_article_groups():
    """curated_uktrade_article_groups.tsv: article_key, article_example, group, keep_under, basis, reason. An article
    that is a ledger heading under one group only; a row carrying it takes that group whatever heading the parser
    carried onto it, unless the heading it carries is one of keep_under (printed groups with a longer ledger heading
    of their own in the article's words, where the printed group may be right). Returns {article_key: (group,
    {kept group keys})}."""
    if not ARTICLE_GROUPS.exists():
        return {}
    return {r["article_key"]: (r["group"], {lkey(g) for g in (r.get("keep_under") or "").split("|") if g.strip()})
            for r in read_tsv(ARTICLE_GROUPS) if r["group"].strip()}


def apply_article_groups(rows):
    table, n = load_article_groups(), Counter()
    for r in rows:
        g, kept = table.get(lkey(r["article"]), ("", ()))
        if not g or lkey(g) == lkey(r["group"]):
            continue
        if lkey(r["group"]) in kept:
            n["rows left under a printed group that has its own heading in these words"] += 1
            continue
        r["group"] = g
        r["faults"].append("stale_group")
        n["rows given the ledger's group for their article"] += 1
    return n


def flag_repeated_labels(rows, gap=3):
    """The same label (after repair) in two runs of one reading of a volume, with `gap` or more rows of other
    labels between them, is two printed tables under one name (a stale heading over a generic article: 'Dressed or
    Undressed' of Hemp read under Flax). Neither run can be told from the other by its label, so both are set
    aside."""
    runs = defaultdict(list)  # (table, volume, duty, label) -> [positions]
    pos = Counter()
    for r in rows:
        w = (r["table"], r["volume"], r["duty"])
        if lkey(r["country"]) == "total":  # totals stand inside a block (five in a row in the five-year volumes)
            continue
        pos[w] += 1
        runs[w + (lkey(r["group"]), lkey(r["article"]))].append((pos[w], r))
    n = Counter()
    for key, items in runs.items():
        if any(b[0] - a[0] > gap for a, b in zip(items, items[1:])):
            for _, r in items:
                if not r["skip"]:
                    r["skip"] = "label returns after other labels"
                    n["rows under a label that returns after other labels"] += 1
    return n


# names that open the British-possessions section of a printed table (lkey form)
BRITISH = re.compile(r"(british|brit |other british|canada|dominion of canada|newfoundland|australasia|australia|new zealand|"
                     r"new south wales|victoria|queensland|tasmania|south australia|western australia|india|bengal|"
                     r"bombay|madras|burmah|ceylon|straits|hong kong|labuan|channel islands|gibraltar|malta|cyprus|"
                     r"cape|natal|west india|bermuda|bahamas|jamaica|barbados|trinidad|guiana|honduras|mauritius|aden|"
                     r"sierra leone|gold coast|lagos|gambia|west africa|isle of man|falkland|st helena|ascension)")


def flag_runs_past_total(rows):
    """A label that runs on past the end of its own table. A printed table closes with its totals (foreign
    countries, British possessions, both); where the next commodity has no article of its own the parser carries
    the label on over it ('Books, Bound and Unbound' over Caoutchouc). In one reading of a volume, within one
    unbroken run of a label, a row is past the end when two groups of totals for its year have already been read
    (back-to-back TOTAL rows are one group), when it follows a group of two or more back-to-back totals and is not a
    British possession (the British section follows the foreign one: a misread TOTAL beside the foreign total must
    not cut it off), or when its country has already been read for that year (a run-on, or a country read twice so that
    the names below it are shifted a line); it and the rest of the run are set aside. The rows before stand: the
    label was read at their head. A table with a single total followed by another table with no country in common
    is not caught. With uk-trade-db's own repair this runs on top of it: upstream closes a table at a returning
    country only after a total, and its vote mends a shifted name; a comparison line for line cannot."""
    n = Counter()
    cur, totals, seen, past, last_total = None, Counter(), set(), False, {}
    for r in rows:
        key = (r["table"], r["volume"], r["duty"], lkey(r["group"]), lkey(r["article"]))
        if key != cur:
            cur, totals, seen, past, last_total = key, Counter(), set(), False, {}
        c = lkey(r["country"])
        if c == "total":
            if not last_total.get(r["year"]):
                totals[r["year"]] += 1
            last_total[r["year"]] = (last_total.get(r["year"]) or 0) + 1
            continue
        run_of_totals = last_total.get(r["year"]) or 0
        last_total[r["year"]] = 0
        if not past and (totals[r["year"]] >= 2 or (c, r["year"]) in seen
                         or (run_of_totals >= 2 and not BRITISH.match(c))):
            past = True
        seen.add((c, r["year"]))
        if past and not r["skip"]:
            r["skip"] = "label runs on past its total"
            n["rows under a label that runs on past its total"] += 1
    return n


def repair(rows, standalone=lambda c: False):
    """All repairs, in order. Returns a Counter of what was done."""
    n = Counter()
    n += apply_group_repairs(rows)
    n += apply_group_aliases(rows)
    n += apply_region_articles(rows, standalone)
    n += apply_article_groups(rows)
    n += flag_repeated_labels(rows)
    if UPSTREAM_REPAIRED:
        n += count_upstream(rows)
    n += flag_runs_past_total(rows)
    return n


# ---------------------------------------------------------------------------------------------- crosswalk

def load_label_crosswalk():
    """curated_uktrade_label_crosswalk.tsv: group_key, article_key, unit (the repaired printed label and its unit,
    as keys; '*' on a hand row is any unit), printed_example, concept_id, concept_label, relation, ledger_heading, basis, reason.
      relation        exact      the printed line is the concept itself
                      narrower   the printed line is one sort of the concept
                      broader    the printed line holds more than the concept
                      none       not a commodity line, or no concept fits (kept so the label is not asked again)
      ledger_heading  for narrower and broader: the ledger heading(s), ' | ' between them, that the printed line
                      is the same line as. A printed line is compared with a ledger line of its concept only when
                      both are exact, or when the ledger line's heading is one of these. Nothing is summed.
    Returns {(group_key, article_key, unit): row}."""
    out = {}
    for r in read_tsv(LABEL_CROSSWALK):
        out[(r["group_key"], r["article_key"], r["unit"])] = r
    return out


def crosswalk_row(crosswalk, group, article, unit):
    """The crosswalk row of a repaired printed label: its own unit first, then a hand row for any unit ('*')."""
    g, a = lkey(group), lkey(article)
    return crosswalk.get((g, a, unit)) or crosswalk.get((g, a, "*"))


def load_group_names():
    """curated_uktrade_group_names.tsv: group_key, ledger_groups (' | ' between them), reason. The ledger's wordings
    of a printed group heading ('Nuts and Kernels' is the ledger's 'Nuts')."""
    if not GROUP_NAMES.exists():
        return {}
    return {r["group_key"]: [g.strip() for g in r["ledger_groups"].split(" | ") if g.strip()]
            for r in read_tsv(GROUP_NAMES)}


def printed_lines(row):
    """The lines of the ledger a crosswalk row may be compared with: (concept_id, '') for the concept itself (one
    concept, relation exact) and (concept_id, heading signature) for each named ledger heading. A heading the
    ledger files under two concepts (by origin or year) is named with both, ' | ' between them."""
    if row and row["relation"] == "same_heading":  # a ledger heading with no concept yet: its words alone
        return [("*", sig(h)) for h in (row.get("ledger_heading") or "").split(" | ") if sig(h)]
    if not row or row["relation"] not in ("exact", "narrower", "broader") or not row["concept_id"]:
        return []
    concepts = [c.strip() for c in row["concept_id"].split(" | ") if c.strip()]
    out = [(concepts[0], "")] if row["relation"] == "exact" and len(concepts) == 1 else []
    for h in (row.get("ledger_heading") or "").split(" | "):
        if h.strip():
            out += [(c, sig(h)) for c in concepts]
            # the named heading by its words alone: the ledger files one wording under different concepts in
            # different years, and the wording, not the concept, is what says this is the line
            out.append(("*", sig(h)))
    return out


def ledger_lines(r):
    """The same for a ledger row: the concept itself when its heading is mapped exactly, and its own heading."""
    out = [(r["concept_id"], "")] if r["mapping_relation"] == "exact" else []
    for h in {r["heading_full"], r["heading_core"]}:
        if sig(h):
            out += [(r["concept_id"], sig(h)), ("*", sig(h))]
    return out


# ---------------------------------------------------------------------------------------------- origins

class Origins:
    """One identifier for the same origin in the ledger and in print, from curated_uktrade_origin_crosswalk.tsv
    (kind, label_key, canonical, years, reason) and this layer's origin crosswalk.

    A name is cleaned (kind abbreviation: fillers dropped, clerks' abbreviations written out), an umbrella heading
    before a name that stands alone is dropped ('British East Indies : Ceylon', 'Australasia: Victoria',
    'West India Islands, Spanish, Cuba' -> the name), and a part that needs its parent keeps it (kinds dependent
    and dependent_prefix: 'Russia : Northern Ports'). Two wordings of one account are brought together (synonym).
    Two names that this layer's origin crosswalk links exactly to one place are one origin; a name linked as a
    part of a place, or wider than it (or listed as own_name), stays itself, so 'Russia, Northern Ports' never
    meets the print's 'Russia'. Where the print gives one line for an origin the ledger keeps in parts, a sum_of
    row names the parts and the years; nothing else is ever summed."""

    def __init__(self):
        self.abbrev, self.umbrella, self.dependent, self.prefix = [], [], set(), []
        self.synonym, self.not_origin, self.own_name, sums = {}, set(), set(), []
        for r in read_tsv(ORIGIN_CROSSWALK):
            kind, k, v = r["kind"], r["label_key"], r["canonical"]
            if kind == "abbreviation":
                self.abbrev.append((re.compile(rf"\b{re.escape(k)}\b"), v))
            elif kind == "umbrella":
                self.umbrella.append(k)
            elif kind == "dependent":
                self.dependent.add(k)
            elif kind == "dependent_prefix":
                self.prefix.append(k + " ")
            elif kind == "synonym":
                self.synonym[k] = v
            elif kind == "not_origin":
                self.not_origin.add(k)
            elif kind == "own_name":
                self.own_name.add(k)
            elif kind == "sum_of":
                sums.append(r)
        self.umbrella.sort(key=len, reverse=True)
        self.place = {}  # cleaned name -> place id, for names linked exactly
        for r in read_tsv(LEDGER_ORIGINS):
            if r["action"] == "place" and r["relation"] == "exact" and r["qid"]:
                k = self.leaf(r["origin_key"])
                if k not in self.own_name:
                    self.place.setdefault(k, r["qid"])
        self.cache = {}
        self.sums = {}  # (whole origin id, year) -> (part origin ids, label)
        for r in sums:
            lo, hi = (int(y) for y in r["years"].split("-"))
            parts = [p.strip() for p in r["canonical"].split(";") if p.strip()]
            for y in range(lo, hi + 1):
                self.sums[(self.origin_id(r["label_key"]), y)] = (tuple(self.origin_id(p) for p in parts),
                                                                  f'{r["label_key"]} = ' + " + ".join(parts))

    def clean(self, s):
        s = lkey((s or "").replace(":", " "))
        for rx, v in self.abbrev:
            s = re.sub(r"\s+", " ", rx.sub(v, s)).strip()
        return s

    def needs_parent(self, s):
        return s in self.dependent or any(s.startswith(p) for p in self.prefix)

    def leaf(self, name):
        """The cleaned name without an umbrella heading, synonyms applied."""
        s = self.clean(name)
        for _ in range(4):
            if s in self.synonym:
                s = self.synonym[s]
                continue
            for u in self.umbrella:
                if s.startswith(u + " ") and not self.needs_parent(s[len(u) + 1:]):
                    s = s[len(u) + 1:]
                    break
            else:
                break
        return s

    def stands_alone(self, name):
        return self.leaf(name) in self.place

    def origin_id(self, name):
        """'' when the name is no single origin (totals, 'Other Countries', a part without its parent)."""
        if name not in self.cache:
            s = self.leaf(name)
            if not s or s in self.not_origin or self.needs_parent(s):
                self.cache[name] = ""
            else:
                self.cache[name] = self.place.get(s, s)
        return self.cache[name]
