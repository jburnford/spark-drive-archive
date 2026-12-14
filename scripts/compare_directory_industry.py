"""Pick out the directory entries that are works or factories, and compare them with the
OS map's works.

A directory entry counts as an industrial site when:
  works    - it names the premises: works, factory, manufactory, foundry, brewery,
             distillery, refinery, tannery or mills; or
  process  - its trade is a factory process in `curated_directory_trades.tsv` (brewer,
             tanner, sugar refiner, iron founder, engineer ...); or
  workshop - its trade is a workshop trade in the table (boot, cigar, cabinet makers, coopers);
  light    - its trade says "manufacturer" of something the table does not cover
             (trimmings, fancy boxes, brushes ...), with no agent, merchant or shop word.
Entries naming offices, showrooms, warehouses or a public house are left out.

Each site takes a category from the table, using the swipe-map OS types so the two can
be compared. A site is matched to an OS works of a compatible type:
  - a point placed by house number or between junctions: within 100 m of the footprint;
  - a point at a junction: within 150 m;
  - an entry placed only at mid-street: the street's line passes within 40 m of it.
An OS works is "reachable" when a drawn directory street passes within 40 m of it.

Usage: compare_directory_industry.py --streets DIR --po PO_STREET.tsv --kelly KELLY_P1.tsv
       --trades curated_directory_trades.tsv --works london_industry_sites.geojson
Outputs go to DIR (the directory rows are CC BY-NC and stay out of the repository).
"""
import argparse, json, re
from collections import Counter, defaultdict

import geopandas as gpd
import numpy as np
import pandas as pd
from shapely import STRtree
from shapely.geometry import Point

PREMISES = re.compile(
    r"\b(works|factory|manufactory|foundry|brewery|distillery|refinery|tannery|"
    r"saw ?mills?|(?:flour|corn|rice|oil|steam|paper|bone|colour|drug|spice|mustard|chocolate|"
    r"cocoa|seed|silk|jute|starch|snuff|sugar) mills?)\b", re.I)
PREMISES_MILLS_NAME = re.compile(r"\b[A-Z][a-z]+ Mills\b(?=.*\b(?:Co|Company|Lim|Ltd)\b)")
NOT_PREMISES = re.compile(r"works of art|board of works|office of works|public works|"
                          r"works department|works manager|road works|water ?works|vestry works|"
                          r"wax ?works|works exhibition|(brewery|works|factory|mill) "
                          r"(agent|valuer|broker|traveller|manager|furnisher)|"
                          r"(agent|valuer|broker|furnisher)s? to (brewer|the trade)", re.I)
OFFICE = re.compile(r"\b(offices?|counting ?house|show ?rooms?|receiving|depot|"
                    r"warehouse\w*|stores?|wareho\w*|city office)\b", re.I)
PUB = re.compile(r"\bP\.? ?H\b|\btavern\b|\bbrewery tap\b|\bbeer ?(retailer|house)\b|"
                 r"\bhotel\b|\b[A-Z][a-z]+ Arms\b")
EXCLUDE = re.compile(r"\b(agents?|merchants?|dealers?|brokers?|importers?|exporters?|"
                     r"shippers?|owners?|tuners?|teachers?|representatives?|retailers?|"
                     r"shop|repairers?|travellers?|salesman|factors?|ironmongers?|"
                     r"oilm[ae]n|colourm[ae]n|chandlers?|fitters?|civil|consulting|mining|"
                     r"sanitary|analytical|surveyors?|patent|heating|hot water|hydraulic agent|domestic|gas)\b")
STRONG = re.compile(r"\b(refiner|founder|manufacturer|maker|builder|distiller|brewer|tanner|"
                    r"miller|crusher|smelter|spinner|burner|boiler)s?\b")

ABBREV = [
    (r"\s*'\s*", "'"),
    (r"\bmanuf\w*|\bmanu\b|\bmfr?s?\b|\bmfs\b|\bmnfrs?\b", "manufacturer"),
    (r"\bmakrs?\b|\bmkrs?\b|\bmas\b|\bma\b(?=\s|$)", "maker"),
    (r"\bmers?\b|\bmerchnts?\b|\bmerchts?\b", "merchant"),
    (r"\bdlrs?\b|\bdealr\b", "dealer"),
    (r"\bagts?\b|\bagnts?\b", "agent"),
    (r"\bwareho\w*|\bwhse\b", "warehouse"),
    (r"\bcolor\w*|\bcolr\w*", "colour"),
    (r"\bengnrs?\b|\bengrs?\b", "engineer"),
    (r"\bfndrs?\b", "founder"),
]
# a possessive names the customer, not the trade: "brewers' agent" is an agent
POSSESSIVE = re.compile(r"\b\w+(?:s'|'s)\s*")

COMPAT = {
    "Soap Candle Tallow and Oil": {"Oil and Petroleum", "Chemical"},
    "Oil and Petroleum": {"Soap Candle Tallow and Oil", "Chemical", "Varnish Colour and Paint"},
    "Chemical": {"Varnish Colour and Paint", "Soap Candle Tallow and Oil", "Oil and Petroleum",
                 "Tar", "Asphalt", "Food"},
    "Varnish Colour and Paint": {"Chemical", "Oil and Petroleum"},
    "Metal": {"Engineering", "Electrical"},
    "Engineering": {"Metal", "Electrical", "Shipyard"},
    "Electrical": {"Engineering", "Metal", "Rubber and Gutta-Percha"},
    "Rubber and Gutta-Percha": {"Electrical", "Chemical"},
    "Brewing": {"Distillery"},
    "Distillery": {"Brewing", "Chemical"},
    "Tar": {"Asphalt", "Chemical", "Coal Gas"},
    "Asphalt": {"Tar", "Building"},
    "Coal Gas": {"Tar"},
    "Food": {"Grain Mill", "Chemical", "Building"},
    "Grain Mill": {"Food"},
    "Timber Mill": {"Timber Yard", "Furnishings", "Cooperage"},
    "Furnishings": {"Timber Mill", "Cloth and Clothing", "Fiber"},
    "Cloth and Clothing": {"Leather and Skins", "Fiber", "Chemical"},
    "Leather and Skins": {"Cloth and Clothing"},
    "Fiber": {"Rope", "Cloth and Clothing", "Furnishings"},
    "Rope": {"Fiber", "Shipyard"},
    "Shipyard": {"Engineering", "Rope"},
    "Printing": {"Paper", "Chemical"},
    "Paper": {"Printing"},
    "Cooperage": {"Timber Mill"},
}


def compatible(a, b):
    return a == b or "General" in (a, b) or b in COMPAT.get(a, ()) or a in COMPAT.get(b, ())


def norm_trade(t):
    t = t.lower()
    for a, b in ABBREV:
        t = re.sub(a, b, t)
    t = POSSESSIVE.sub("", t)
    return re.sub(r"\s+", " ", re.sub(r"[^a-z&' ]", " ", t)).strip()


def classify(name, trade, text, rules, company=True):
    """Return (tier, category, rule_id) or None."""
    if PUB.search(text):
        return None
    prem = None
    for m in PREMISES.finditer(text):
        if NOT_PREMISES.search(text[max(0, m.start() - 12):m.end() + 12]):
            continue
        # "Mills" in a name is usually a person, unless it is a company's mills
        if m.group(1).lower().endswith("mills") and m.start() < len(name) and m.group(1)[0].isupper() \
                and not PREMISES_MILLS_NAME.search(name):
            continue
        prem = m.group(1)
        break
    if OFFICE.search(text) and not prem:
        return None
    t = norm_trade(trade)
    if EXCLUDE.search(t) and not prem and not STRONG.search(t):
        return None
    for rid, pat, cat, scale in rules:
        if t and pat.search(t):
            return ("works" if prem else "process" if scale == "factory" else "workshop", cat, rid)
    if prem:
        low = norm_trade(text)
        for rid, pat, cat, scale in rules:
            if pat.search(low):
                return ("works", cat, rid)
        return ("works", "General", "premises")
    if not t and company and re.search(r"\b(co|company|lim|ltd|limited)\b", name, re.I):
        # a company listed without a trade: "Gas Light & Coke Company"
        low = norm_trade(name)
        for rid, pat, cat, scale in rules:
            if scale == "factory" and pat.search(low):
                return ("process", cat, rid)
    if re.search(r"\bmanufacturer", t) and not EXCLUDE.search(t):
        return ("light", "General", "manufacturer")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--streets", required=True)
    ap.add_argument("--po", required=True)
    ap.add_argument("--kelly", required=True)
    ap.add_argument("--trades", required=True)
    ap.add_argument("--works", required=True)
    a = ap.parse_args()

    rules = [(r.rule_id, re.compile(r.pattern), r.category, r.scale) for r in
             pd.read_csv(a.trades, sep="\t", keep_default_na=False).itertuples()]
    P = pd.read_csv(f"{a.streets}/entries_placed.tsv", sep="\t", keep_default_na=False,
                    low_memory=False)
    text = pd.concat([pd.read_csv(f, sep="\t", keep_default_na=False, low_memory=False,
                                  usecols=["row_id", "entry_text"]) for f in (a.po, a.kelly)])
    P = P.merge(text, on="row_id", how="left")
    P["entry_text"] = P.entry_text.fillna("")
    # a firm's line can wrap after "Limited," so that its trade prints as the next, unnumbered line;
    # take that line as the trade
    po = pd.read_csv(a.po, sep="\t", keep_default_na=False, low_memory=False,
                     usecols=["row_id", "street_key", "house_no", "entry_text"])
    nxt = po.shift(-1)
    wrap = (po.entry_text.str.rstrip().str.endswith(",") & (nxt.house_no == "")
            & nxt.entry_text.str.match(r"^[a-z(]") & (po.street_key == nxt.street_key))
    cont = dict(zip(po.row_id[wrap], nxt.entry_text[wrap]))
    has = P.row_id.isin(cont) & (P.trade == "")
    P.loc[has, "trade"] = P.row_id[has].map(cont)
    P.loc[has, "entry_text"] = P.entry_text[has] + " " + P.trade[has]
    print(f"wrapped firm lines given their trade: {has.sum()}")

    out = []
    for r in P.itertuples():
        # company names alone are trusted outside the City and West Central districts,
        # where a company's name is mostly its registered office
        c = classify(r.name, r.trade, f"{r.name} {r.trade} {r.entry_text}", rules,
                     company=r.area not in ("E.C.", "W.C."))
        if c:
            out.append((r.Index, *c))
    C = pd.DataFrame(out, columns=["i", "tier", "category", "rule"]).set_index("i")
    S = P.loc[C.index].join(C)

    # one site per firm on a street: the same name within 200 m
    S["firm"] = S.name.str.lower().str.replace(r"[^a-z]", "", regex=True).str[:20]
    rank = {"house_number": 0, "between_junctions": 1, "at_junction": 2, "street": 3}
    tier_rank = {"works": 0, "process": 1, "workshop": 2, "light": 3}
    S["pr"] = S.precision.map(rank)
    S["tr"] = S.tier.map(tier_rank)
    S = S.sort_values(["tr", "pr"])
    keep, seen = [], defaultdict(list)
    for r in S.itertuples():
        k = (r.firm, r.street_key)
        if any(abs(r.x - x) < 200 and abs(r.y - y) < 200 for x, y in seen[k]):
            continue
        seen[k].append((r.x, r.y))
        keep.append(r.Index)
    S = S.loc[keep].copy()

    # OS works and drawn streets, in British National Grid
    W = gpd.read_file(a.works).to_crs(27700)
    W["edition"] = W.edition.astype(str)
    G = gpd.read_file(f"{a.streets}/streets_1890s_from_labels.geojson").set_crs(27700, allow_override=True)
    line_of = {(r.src, r.street_key, r.area): r.geometry for r in G.itertuples()}
    hull = W[W.edition == "1893"].geometry.union_all().convex_hull.buffer(300)
    tree = STRtree(G.geometry.values)
    W["reachable"] = [len(tree.query(g, predicate="dwithin", distance=40)) > 0 for g in W.geometry]

    res = []
    match_of_works = defaultdict(list)
    for ed in ("1893", "1865"):
        E = W[W.edition == ed].reset_index(drop=True)
        wt = STRtree(E.geometry.values)
        col_m, col_d, col_any, col_s = [], [], [], []
        for r in S.itertuples():
            if r.precision == "street":
                geom, radius = line_of.get((r.src, r.street_key, r.area)), 40
                if geom is None:
                    geom, radius = Point(r.x, r.y), 150
            else:
                geom, radius = Point(r.x, r.y), (150 if r.precision == "at_junction" else 100)
            idx = wt.query(geom, predicate="dwithin", distance=radius)
            best_any = min((geom.distance(E.geometry[j]) for j in idx), default=None)
            comp = [(geom.distance(E.geometry[j]), j) for j in idx
                    if compatible(r.category, E.map_type[j])]
            if comp:
                d, j = min(comp)
                col_m.append(E.record_id[j]); col_d.append(round(d))
                strict = r.precision != "street" and "General" not in (r.category, E.map_type[j]) \
                    or r.tier == "works" and r.precision != "street"
                col_s.append(strict)
                match_of_works[E.record_id[j]].append((r.Index, strict))
            else:
                col_m.append(""); col_d.append(None); col_s.append(False)
            col_any.append(best_any is not None)
        S[f"os{ed}_match"] = col_m
        S[f"os{ed}_dist_m"] = col_d
        S[f"os{ed}_any_nearby"] = col_any
        S[f"os{ed}_strict"] = col_s
    S["in_os_area"] = [hull.contains(Point(x, y)) for x, y in zip(S.x, S.y)]

    W["dir_matches"] = [len(match_of_works.get(rid, [])) for rid in W.record_id]
    W["dir_strict"] = [sum(s for _, s in match_of_works.get(rid, [])) for rid in W.record_id]
    first = {rid: S.loc[sorted(v, key=lambda m: not m[1])[0][0]] for rid, v in match_of_works.items()}
    W["dir_firm"] = [first[rid]["name"] if rid in first else "" for rid in W.record_id]
    W["dir_trade"] = [first[rid]["trade"] if rid in first else "" for rid in W.record_id]

    cols = ["src", "row_id", "street_key", "area", "house_no", "name", "trade", "tier",
            "category", "rule", "precision", "x", "y", "in_os_area",
            "os1893_match", "os1893_dist_m", "os1893_any_nearby", "os1893_strict",
            "os1865_match", "os1865_dist_m", "os1865_any_nearby", "entry_text"]
    S[cols].to_csv(f"{a.streets}/directory_industry_sites.tsv", sep="\t", index=False)
    W.drop(columns="geometry").to_csv(f"{a.streets}/os_works_vs_directory.tsv", sep="\t", index=False)

    # summary by category
    In = S[S.in_os_area]
    cats = sorted(set(W[W.edition == "1893"].map_type) | set(S.category))
    rows = []
    for c in cats:
        w = W[(W.edition == "1893") & (W.map_type == c)]
        d = In[In.category == c]
        rows.append(dict(category=c, os1893=len(w), reachable=int(w.reachable.sum()),
                         found=int((w.dir_matches > 0).sum()), found_strict=int((w.dir_strict > 0).sum()),
                         dir_factory=int(d.tier.isin(["works", "process"]).sum()),
                         dir_named_works=int((d.tier == "works").sum()),
                         dir_workshop=int(d.tier.isin(["workshop", "light"]).sum()),
                         factory_near_os1893=int((d.tier.isin(["works", "process"]) & (d.os1893_match != "")).sum()),
                         factory_only_1865=int((d.tier.isin(["works", "process"]) & (d.os1893_match == "") & (d.os1865_match != "")).sum()),
                         factory_not_on_os=int((d.tier.isin(["works", "process"]) & (d.os1893_match == "") & (d.os1865_match == "")).sum())))
    T = pd.DataFrame(rows).sort_values("os1893", ascending=False)
    tot = T.drop(columns="category").sum()
    T = pd.concat([T, pd.DataFrame([dict(category="all", **tot.to_dict())])])
    T.to_csv(f"{a.streets}/directory_vs_os_summary.tsv", sep="\t", index=False)
    print(T.to_string(index=False))
    print("\ndirectory sites:", len(S), dict(Counter(S.tier)), "in OS area:", len(In),
          "by precision:", dict(Counter(In.precision)), "by source:", dict(Counter(In.src)))
    for t in ("works", "process", "workshop", "light"):
        d = In[In.tier == t]
        print(f"  {t}: {len(d)}, near a compatible 1893 works {(d.os1893_match != '').mean():.0%}")


if __name__ == "__main__":
    main()
