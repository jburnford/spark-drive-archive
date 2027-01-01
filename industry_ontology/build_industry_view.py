#!/usr/bin/env python3
"""Build the "Industries and materials" page: the v5 ontology as grids and chains a historian can read for errors.

    python3 industry_ontology/build_v5.py               # first: writes build/graph.json
    python3 industry_ontology/build_industry_view.py    # build/industry_view.html, one self-contained file
    python3 industry_ontology/build_industry_view.py --public   # docs/industries/index.html, without the checks and the marking buttons

Everything shown comes from build/graph.json and the curated tables. The checks are rules that point at entries worth
reading; a listed entry is not known to be wrong. Marks made on the page stay in the reader's browser until copied or
saved; corrections go into the curated tables. Reading-list leads are not evidence and are not shown.
"""
import argparse
import csv
import gzip
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import reviews

HERE = Path(__file__).resolve().parent
SL = ["s1797", "s1840", "s1890", "s1907"]
SL_TO = {"s1797": 1819, "s1840": 1869, "s1890": 1899, "s1907": 1912}
ROLE = {"in": 0, "aux": 1, "out": 2, "by": 2}
FAMILY = {  # printed name; the order puts like beside like, so that a stray cell stands out
    "coal_carbonisation": "Coal, coke, tar", "minerals_clays": "Minerals, clays", "metals_ores": "Metals, ores",
    "lead_products": "Lead products", "sulphur_materials": "Sulphur", "alkali_acid": "Alkalis, acids",
    "mineral_oils": "Mineral oils", "spirits_solvents": "Spirits, solvents", "dyestuffs_pigments": "Dyes, pigments",
    "tanning_materials": "Tanning stuffs", "timber_wood": "Timber, wood", "resins_gums": "Resins, gums",
    "latexes": "Rubber, latexes", "raw_fibres": "Plant fibres", "fibres_rags": "Rags",
    "animal_fibres_hair": "Wool, silk, hair", "hides_skins": "Hides, skins", "ivory_horn_shell": "Ivory, horn, shell",
    "slaughterhouse_residues": "Slaughterhouse", "animal_aromatics": "Animal scents", "fish_marine": "Fish, marine",
    "fats_oils": "Fats, oils", "oilseeds": "Oilseeds", "manure_materials": "Manures", "starch_grain": "Grain, starch",
    "foods": "Foods", "fruit_wine_acids": "Fruit, wine acids", "spices_aromatics": "Spices",
    "essential_oils": "Essential oils", "drugs_botanicals": "Drugs, plants",
    "finished_goods": "Finished goods", "other": "Other"}


ROOT = HERE.parent
ECON = ROOT / "layer2_llm" / "economist"
WORKS = [  # citation pattern -> the work; editions of one work are not independent witnesses
    (r"Britannica", "Encyclopaedia Britannica"), (r"Thorpe", "Thorpe, Dictionary of Applied Chemistry"),
    (r"Spons", "Spons' Encyclopaedia of the Industrial Arts"), (r"First Census of Production|Census of Production 1907", "Census of Production, 1907"),
    (r"^(Andrew |A\. )?Ure|Ure's|Ure-Hunt", "Ure, Dictionary of Arts, Manufactures and Mines"),
    (r"Simmonds", "Simmonds, trade dictionaries and handbooks"), (r"Biscuit|Kirkland|Baker", "Baking manuals (Read, Wells, Kirkland)"),
    (r"Hurst|Lewkowitsch|[Ss]oaps?:|fixed oils", "Oil and soap manuals (Hurst, Lewkowitsch and others)"),
    (r"The Economist|Board of Trade Journal|Chemist and Druggist", "Newspapers and trade journals"),
    (r"", "Other handbooks, directories and reports")]

GITHUB = "https://github.com/jburnford/spark-drive-archive"
CURATED = GITHUB + "/raw/main/industry_ontology/curated/curated_v5_"
FONT = ("<style>" + "".join(f'@font-face{{font-family:"Atkinson Next";src:url("../fonts/AtkinsonHyperlegibleNext-{n}.woff") format("woff");font-weight:{w};font-display:swap}}'
                            for n, w in (("Regular", 400), ("Bold", 700)))
        + ".back{font-weight:700;color:var(--muted);text-decoration:none}.back:hover{color:var(--title)}footer{border-top:1px solid var(--border);padding:16px 24px 32px;font-size:14px;color:var(--muted)}footer a{color:var(--accent)}</style>")
BACK = '<a class="back" href="../">Global Ghost Acres</a>'
FOOT = (f'<footer>Download: <a href="{CURATED}links.tsv">links with their quotes</a>, <a href="{CURATED}materials.tsv">materials</a>, <a href="{CURATED}processes.tsv">processes</a> (TSV). '
        f'<a href="{GITHUB}/raw/main/human_trade/layer1_human/grounding/end_use_network_links.tsv">The earlier table of 18 industries</a> is kept as a download. '
        f'Public domain (CC0 1.0). <a href="{GITHUB}">Code and data on GitHub</a>.</footer>')


def work(citation):
    return next(i for i, (pat, _) in enumerate(WORKS) if re.search(pat, citation))


def table(path):
    f = gzip.open(path, "rt", encoding="utf-8") if path.suffix == ".gz" else open(path, encoding="utf-8")
    with f:
        return list(csv.DictReader((x for x in f if not x.startswith("#")), delimiter="\t"))


def rd(name):
    return list(csv.DictReader(open(HERE / "curated" / f"curated_v5_{name}.tsv", encoding="utf-8", newline=""), delimiter="\t"))


def stem(w):
    return re.sub(r"(ies|es|s|y|ed|ing)$", "", w.lower())


STOP = set("and the other for not with from raw refined crude oil kind stated".split())


def words(*names):
    return {t for n in names for w in re.findall(r"[A-Za-z]{3,}", n or "") if w.lower() not in STOP and (t := stem(w))}


def load():
    g = json.load(open(HERE / "build" / "graph.json", encoding="utf-8"))
    links = [l for l in g["links"] if l["s"] == "attested"]
    raw = {l["link_id"]: l for l in rd("links")}
    defs = {d["concept_id"]: d for d in rd("definitions")}
    graded = reviews.current()
    sector = {s["id"]: s["label"] for s in g["sectors"]}
    trades, home, place = {}, {}, defaultdict(list)
    for t in g["industries"]:
        trades[t["id"]] = {"l": t["label"], "c": t["census"], "s": sector.get(t["sector"], "No 1907 trade"),
                           "pg": t["page"], "p": [p["id"] for p in t["procs"]]}
        for p in t["procs"]:
            place[p["id"]].append(t["id"])
            if p["home"] or p["id"] not in home:
                home[p["id"]] = t["id"]
    procs = {p["process_id"]: {"l": p["process_label"], "h": home.get(p["process_id"], ""),
                               "d": defs.get(p["process_id"], {}).get("definition", ""),
                               "n": int(p["historical_development"] == "newly_introduced")} for p in rd("processes")}
    mats = {m["material_id"]: {"l": m["material_label"], "f": m["family"], "d": defs.get(m["material_id"], {}).get("definition", "")}
            for m in rd("materials")}
    for m in g["materials"]:
        mats[m["id"]]["x"] = [[x["c"], x["l"], x["r"], x["y"]] for x in m["x"]]
    cites, ci, out, seen = [], {}, [], set()
    for l in links:
        k = (l["e"], l["p"] or l["i"], l["m"], l["r"])
        if k in seen:      # a process placed in two trades repeats its links
            continue
        seen.add(k)
        c = l["c"]
        if c not in ci:
            ci[c] = len(cites)
            cites.append(c)
        out.append({"e": l["e"], "p": l["p"] or l["i"], "m": l["m"], "r": ROLE[l["r"]], "by": int(l["r"] == "by"),
                    "s": SL.index(l["sl"]), "y": l["y"], "c": ci[c], "w": work(c), "q": l["q"], "nc": l.get("nc", ""),
                    "g": int(l["e"] in graded), "n": raw[l["e"]]["notes"], "ml": raw[l["e"]]["material_label"]})
    return g, trades, procs, mats, out, cites, defs


def matcher(mats):
    """Commodity concept -> materials, through the crosswalk; a substance group reaches the materials of its members.
    A joint or wider heading (Tobacco, Guano) counts only when it covers four materials or fewer."""
    by, wide = defaultdict(set), defaultdict(set)
    for r in rd("material_commodity_crosswalk"):
        if r["relation"] in ("same_goods", "narrower"):
            by[r["concept_id"]].add(r["material_id"])
        elif r["relation"] in ("joint_heading", "aggregate"):
            wide[r["concept_id"]].add(r["material_id"])
    group = defaultdict(set)
    f = ROOT / "build" / "graph" / "rel_form_of.csv"
    for r in csv.DictReader(open(f, encoding="utf-8")):
        group[r[":END_ID"]] |= by.get(r[":START_ID"], set())
    return lambda c: by.get(c) or group.get(c) or (wide[c] if 0 < len(wide[c]) <= 4 else set())


def newspapers(mats, match, leads):
    """The Economist's checked events (and, on the reading copy, Qwen's unread leads), by material."""
    out, missing = [], defaultdict(list)
    for name, ok in (("events", 1), ("leads", 0))[: 2 if leads else 1]:
        ext = ".tsv" if ok else ".tsv.gz"
        goods, places = defaultdict(set), defaultdict(list)
        label = {}
        for r in table(ECON / f"economist_{name}_goods{ext}"):
            goods[r["id"]].add(r["concept_id"])
            label[r["concept_id"]] = r["pref_label"]
        for r in table(ECON / f"economist_{name}_places{ext}"):
            places[r["id"]].append(r["place_label"])
        for r in table(ECON / f"economist_{name}{ext}"):
            if r.get("set_aside"):
                continue
            ms = set()
            for c in goods[r["id"]]:
                hit = match(c)
                ms |= hit
                if not hit:
                    missing[c, label[c]].append((ok, r["issue_date"][-4:], r["summary"]))
            if ms:
                out.append([r["issue_date"], r["type"], r["relation"], r["summary"], r["quote"] if ok else "", sorted(ms),
                            ", ".join(dict.fromkeys(places[r["id"]])), ok, r["volume_id"], r["scan_page"], r["status"]])
    out.sort(key=lambda e: int(e[0][-4:]))
    return out, missing


def corpus_places(match):
    """Places the machine-read books say a material was grown, made or shipped from: {material: [[place, volumes], ...]}."""
    d = ROOT / "build" / "graph"
    kind = {}
    for r in csv.DictReader(open(d / "claim.csv", encoding="utf-8")):
        if r["claim_type"] in ("produced_in", "exported_from"):
            kind[r[":ID"] if ":ID" in r else r["id:ID"]] = r
    vol, of = {}, defaultdict(set)
    for r in csv.DictReader(open(d / "rel_in.csv", encoding="utf-8")):
        if r[":START_ID"] in kind:
            vol[r[":START_ID"]] = r[":END_ID"]
    for f in ("rel_of.csv", "rel_of_substance.csv"):
        for r in csv.DictReader(open(d / f, encoding="utf-8")):
            if r[":START_ID"] in kind:
                of[r[":START_ID"]] |= match(r[":END_ID"])
    name = {r["id:ID"]: r["label"] for r in csv.DictReader(open(d / "place.csv", encoding="utf-8"))}
    got = defaultdict(lambda: defaultdict(set))
    for r in csv.DictReader(open(d / "rel_names_place.csv", encoding="utf-8")):
        for m in of.get(r[":START_ID"], ()):
            got[m][name.get(r[":END_ID"], r[":END_ID"])].add(vol.get(r[":START_ID"]))
    return {m: [[p, len(v)] for p, v in sorted(ps.items(), key=lambda x: (-len(x[1]), x[0]))[:12] if len(v) > 1] for m, ps in got.items()}


def checks(g, trades, procs, mats, links, defs, news, missing):
    """Rules that point at entries worth reading. Each row: process or trade, material, role (or None), why."""
    sec = {p: trades[v["h"]]["s"] for p, v in procs.items() if v["h"]}
    sec.update({t: v["s"] for t, v in trades.items()})
    pair, used, made, by_p = defaultdict(list), defaultdict(set), defaultdict(set), defaultdict(list)
    for l in links:
        pair[l["p"], l["m"], l["r"]].append(l)
        (made if l["r"] == 2 else used)[l["m"]].add(l["p"])
        by_p[l["p"]].append(l)
    lab = lambda p: (procs.get(p) or {"l": trades[p]["l"]} if p in trades else procs[p])["l"]
    C = []

    def add(key, title, text, rows):
        C.append({"k": key, "t": title, "x": text, "r": rows})

    rows = []
    for (p, m, r), ls in sorted(pair.items()):
        if r != 2 and (p, m, 2) in pair:
            rows.append([p, m, r, f"{mats[m]['l']} goes in and also comes out."])
    add("loop", "Goes in and comes out of the same process",
        "Right when a maker re-uses its own product, such as yeast in brewing. Otherwise one of the two directions is wrong, or the "
        "crude and finished kinds have been given one name.", rows)
    rows = []
    for (p, m, r), ls in sorted(pair.items()):
        names = words(mats[m]["l"], defs.get(m, {}).get("alt_labels"), *(l["ml"] for l in ls))
        if names and not any(t in l["q"].lower().replace("ſ", "s") for t in names for l in ls):
            rows.append([p, m, r, f"No quote for this pair says “{mats[m]['l'].lower()}” or another of its names."])
    add("unnamed", "The quote never names the material",
        "Often the article's title names it (a passage under TEAZLE saying “this plant”), or an old spelling hides it. These are the "
        "likeliest places for a link to sit on the wrong material.", rows)
    fam_sec = defaultdict(set)
    for (p, m, r) in pair:
        if r != 2:
            fam_sec[sec.get(p), mats[m]["f"]].add(p)
    rows = []
    for (p, m, r), ls in sorted(pair.items()):
        f = mats[m]["f"]
        others = {q for q in used[m] if q != p}
        if r != 2 and len(ls) == 1 and fam_sec[sec.get(p), f] == {p} and f != "other":
            rows.append([p, m, r, f"The only use of {FAMILY[f].lower()} in {sec.get(p, '')}, on one quote" +
                         (f"; {len(others)} other processes use {mats[m]['l'].lower()}." if others else "; nothing else uses it.")])
    add("stray", "A lone use, far from its kind",
        "One process, one quote, and nothing else in that sector uses this family of materials. Some are the most interesting "
        "findings here; some are mistakes.", rows)
    rows = []
    for c in g["changes"]:
        y = c["from_year"] or c["to_year"]
        if c["kind"] not in ("introduced", "joined") or not y or not c["newer_id"] or c["newer_id"] == c["older_id"] or " from " in c["newer_label"]:
            continue
        for r in (0, 1):
            early = [l for l in pair.get((c["process_id"], c["newer_id"], r), []) if c["from_year"] and SL_TO[SL[l["s"]]] < int(y)]
            if early:
                rows.append([c["process_id"], c["newer_id"], r, f"{c['change_id']} says it came in {c['when_stated']}, but a source of "
                             f"{min(l['y'] for l in early)} already has it."])
    for p, v in sorted(procs.items()):
        old = [l for l in by_p[p] if v["n"] and l["s"] == 0]
        if old:
            rows.append([p, "", None, f"Marked as new in the nineteenth century, but {len(old)} quotes of {min(l['y'] for l in old)} describe it: "
                         + ", ".join(sorted({mats[l['m']]['l'].lower() for l in old})) + "."])
    add("early", "Evidence older than the change",
        "The dated changes and the quotes disagree about when something began.", rows)
    rows = []
    for m in sorted(mats):
        if used[m] and not made[m] and not mats[m].get("x"):
            rows.append(["", m, None, f"Used by {len(used[m])} process{'es' if len(used[m]) > 1 else ''}; nothing here makes it, and no customs heading matches it."])
    add("nowhere", "Comes from nowhere",
        "Used, but made by no process and matched to no customs heading, so its chain stops. Some are home-grown; some need a maker "
        "or a heading.", rows)
    service = {r["process_id"] for r in rd("processes") if "No product of its own" in r["note"]}
    rows = [[p, "", None, f"Takes in {len({l['m'] for l in by_p[p]})} material{'s' if len({l['m'] for l in by_p[p]}) > 1 else ''}; no product recorded."]
            for p in sorted(procs, key=lambda p: -len({l["m"] for l in by_p[p]})) if by_p[p] and p not in service and not any(l["r"] == 2 for l in by_p[p])]
    add("noout", "No product recorded",
        "We know what went in but not what came out, so nothing can be followed onward from here. Services such as laundries and "
        "building, which make no goods of their own, are left out. Longest lists first.", rows)
    known = {m for c in g["changes"] for m in (c["older_id"], c["newer_id"])}
    told = defaultdict(list)
    for e in news:
        if e[7] and e[1] == "change" and e[10] == "happened" and e[2] in ("gained_on", "joined", "replaced", "introduced", "supply_shift", "ended"):
            for m in e[5]:
                told[m].append(e)
    rows = [["", m, None, f"{len(es)} checked report{'s' if len(es) > 1 else ''}. {es[0][0]}: {es[0][3]}"]
            for m, es in sorted(told.items(), key=lambda x: -len(x[1])) if m not in known]
    add("unrecorded", "The Economist reports a change we haven't recorded",
        "A newer good or source gaining ground, with no dated change here for that material.", rows)
    rows = []
    for (c, lab_), es in sorted(missing.items(), key=lambda x: -len(x[1])):
        near = [m for m in mats if words(mats[m]["l"]) and words(lab_) and (words(mats[m]["l"]) >= words(lab_))][:3]
        if len(es) >= 5:
            n = sum(ok for ok, *_ in es)
            rows.append(["", "", None, f"{len(es)} reports ({n} checked), {min(y for _, y, _ in es)}–{max(y for _, y, _ in es)}. " +
                         (f"Perhaps the same as {', '.join(mats[m]['l'].lower() for m in near)}, but not joined to it as the same goods." if near else
                          "No material here matches."), "", lab_])
    add("absent", "Goods The Economist discusses that no material here matches",
        "Either a material is missing, or it's here but isn't joined to its customs heading. Some, like gold or wine, are trade goods "
        "that industry hardly used.", rows)
    sets = {p: {(l["m"], l["r"] == 2) for l in ls} for p, ls in by_p.items() if p in procs}
    sets = {p: s for p, s in sets.items() if len(s) >= 4}
    ks, rows = sorted(sets), []
    for i, a in enumerate(ks):
        for b in ks[i + 1:]:
            j = len(sets[a] & sets[b]) / len(sets[a] | sets[b])
            if j >= .4:
                rows.append((j, [a, "", None, f"Shares {len(sets[a] & sets[b])} of {len(sets[a] | sets[b])} materials with {lab(b)}.", b]))
    add("alike", "Two processes that look alike", "Nearly the same materials. Either close relatives, or one process entered twice.",
        [r for _, r in sorted(rows, key=lambda x: -x[0])])
    add("empty", "No evidence yet", "In the 1907 census list, with no quote for any material.",
        [[p, "", None, "No links."] for p in sorted(procs, key=lambda p: (sec.get(p, ""), p)) if not by_p[p]])
    return C


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--public", action="store_true")
    a = ap.parse_args()
    g, trades, procs, mats, links, cites, defs = load()
    assert set(FAMILY) >= {m["f"] for m in mats.values()}, "a material family has no printed name"
    ch = [[c["change_id"], c["process_id"], c["older_id"], c["older_label"], c["newer_id"], c["newer_label"], c["kind"],
           c["when_stated"], c["place"], c["quote"], c["source_citation"]] for c in g["changes"]]
    match = matcher(mats)
    news, missing = newspapers(mats, match, not a.public)
    data = {"W": [w for _, w in WORKS], "V": news, "B": corpus_places(match), "T": trades, "P": procs, "M": mats, "L": links, "C": cites, "F": FAMILY, "H": ch,
            "K": [] if a.public else checks(g, trades, procs, mats, links, defs, news, missing), "review": not a.public}
    page = (HERE / "industry_view_template.html").read_text(encoding="utf-8")
    if a.public:   # the site's visitor counter (GoatCounter, no cookies); the reading copy is not counted
        page = page.replace("</head>", '<script data-goatcounter="https://jimclifford.goatcounter.com/count" async '
                            'src="https://gc.zgo.at/count.js"></script>' + FONT + "</head>", 1)
        page = page.replace("<!--SITE-->", BACK, 1).replace("</body>", FOOT + "</body>", 1)
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    out = ROOT / "docs" / "industries" / "index.html" if a.public else HERE / "build" / "industry_view.html"
    out.parent.mkdir(exist_ok=True)
    out.write_text(page.replace("/*DATA*/null", blob), encoding="utf-8")
    print(out, f"{out.stat().st_size / 1e6:.1f} MB;", len(links), "links;", {c["k"]: len(c["r"]) for c in data["K"]})


if __name__ == "__main__":
    main()
