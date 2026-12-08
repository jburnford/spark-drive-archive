#!/usr/bin/env python3
"""Build the Tropical Agriculturist fertiliser layer, and join it to Ceylon's fertiliser imports in the Blue Books.

Layer 2, `llm_extracted`. A pilot of the method in the README's Research Design: link a source's entities to the
commodity vocabulary, propose concepts for what is missing, and join the result to another source.

The unit on the journal side is an ARTICLE that names a fertiliser, never a quantity. A language model (Qwen, run in
October 2026) listed the named things in each article with a type and a role ("manure", "green manure plant",
"cattle feed"); those lists are leads, not verified readings. On the Blue Book side the figures are the printed
imports into Ceylon by article and country, 1907-1928, as read by the Ceylon spine.

Inputs (outside the repository, read-only):
  $OE_TA_ROOT/ner/mentions/part_*.jsonl.gz          the journal's entity mentions, one line per article
  $OE_CEYLON_SPINE/bluebook/observations.tsv.gz     Blue Book figures linked to the spine
  $OE_CEYLON_SPINE/bluebook/table_confidence.tsv.gz each printed table's confidence level
Curated tables (layer2_llm/ta/):
  curated_ta_fertiliser_forms.tsv     the journal's wording -> class, concept, role filter, source of fertility
  curated_ta_green_manures.tsv        names of one green-manure plant joined under one taxon
  curated_ta_minted_concepts.tsv      fertiliser concepts minted from this pilot (htc:led_*, htc:jnl_*); read by
                                      scripts/build_commodity_gazetteer.py, which puts them in the vocabulary
  curated_ta_bluebook_articles.tsv    Blue Book article headings -> the same concepts

A mention of type COMMODITY, PRODUCT or TAXON counts for a fertiliser when its normalised name is a form of the
crosswalk (and, where the row says role_filter manure, its role speaks of manure, fertiliser, dressing or soil).
Any other TAXON mention whose role names it a green manure, green dressing or cover crop counts as a green-manure
plant under its own name, or under the taxon of curated_ta_green_manures.tsv. Each article counts once per
concept. Wordings that look like fertilisers but have no decision go to the review queue.

Output (layer2_llm/ta/): ta_fertiliser_years.tsv, ta_fertiliser_class_years.tsv, ta_fertiliser_terms.tsv,
ta_fertiliser_review_queue.tsv, bluebook_fertiliser_imports.tsv, ta_bluebook_fertiliser_join.tsv,
TA_FERTILISER_REPORT.md
"""
import csv
import glob
import gzip
import json
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "layer2_llm" / "ta"
GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
TA_ROOT = Path(os.environ.get("OE_TA_ROOT", "/home/jic823/tropical"))
SPINE = Path(os.environ.get("OE_CEYLON_SPINE", "/home/jic823/ceylon/sri_lanka_history/spine"))
QUEUE_MIN_ARTICLES = 3
csv.field_size_limit(10 ** 9)

ROLE_MANURE = re.compile(r"manur|fertili[sz]|dressing|soil|compost|mulch")
ROLE_GREEN = re.compile(r"green[ -]?manur|green[ -]?dress|cover[ -](crop|plant)|green material|leaf manure|manure (tree|plant|crop)")
LOOKS_LIKE = re.compile(r"manur|fertili[sz]|guano|poonac|phosphat|potash|kainit|\bslag\b|nitrat|nitrolim|cyanamid|"
                        r"bone|blood|\bcake\b|compost|\bdung\b|\blime\b|gypsum|saltpetre|ammon")
TYPES = ("COMMODITY", "PRODUCT", "TAXON")
CLASSES = ("purchased", "green_manure", "farm", "amendment", "general", "nutrient", "crop")


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", (s or "").lower())).strip()


def read_tsv(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))


def write_tsv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def vocabulary_labels():
    labels = {}
    for line in open(GROUND / "commodity_gazetteer.tsv", encoding="utf-8"):
        p = line.rstrip("\n").split("\t")
        if len(p) > 4 and p[3].startswith("htc:"):
            labels.setdefault(p[3], p[4])
    return labels


def main():
    forms = {r["form"]: r for r in read_tsv(OUT / "curated_ta_fertiliser_forms.tsv")}
    green = {r["form"]: r for r in read_tsv(OUT / "curated_ta_green_manures.tsv")}
    bb_articles = {r["bluebook_label"]: r for r in read_tsv(OUT / "curated_ta_bluebook_articles.tsv")}
    labels = vocabulary_labels()
    for f in forms.values():
        c = f["concept"]
        if c and c not in labels:
            raise SystemExit(f"curated_ta_fertiliser_forms.tsv: {f['form']} names {c}, which is not in the vocabulary (rebuild it with scripts/build_commodity_gazetteer.py)")
        if f["class"] not in CLASSES + ("exclude",):
            raise SystemExit(f"curated_ta_fertiliser_forms.tsv: {f['form']} has unknown class {f['class']}")
    for r in bb_articles.values():
        if r["concept"] not in labels:
            raise SystemExit(f"curated_ta_bluebook_articles.tsv: {r['bluebook_label']} names unknown {r['concept']}")

    # ---- the journal ----
    articles_per_year = Counter()
    key_year_articles = defaultdict(set)  # (class, key, year) -> article ids
    key_mentions = Counter()
    term_articles = defaultdict(set)
    term_printed = Counter()
    term_mentions = Counter()
    term_how = {}
    term_key = {}
    queue = defaultdict(lambda: {"articles": set(), "types": Counter(), "roles": Counter()})
    class_year_articles = defaultdict(set)
    basis_year_articles = defaultdict(set)
    files = sorted(glob.glob(str(TA_ROOT / "ner" / "mentions" / "part_*.jsonl.gz")))
    if not files:
        raise SystemExit(f"no mention files under {TA_ROOT}/ner/mentions (set OE_TA_ROOT)")
    for path in files:
        for line in gzip.open(path, "rt", encoding="utf-8"):
            d = json.loads(line)
            aid = d["id"]
            year = int(aid.split("#")[1][:4])
            articles_per_year[year] += 1
            for m in d.get("mentions", []):
                if m.get("type") not in TYPES:
                    continue
                n = norm(m.get("norm") or m.get("text"))
                role = (m.get("role") or "").lower()
                f = forms.get(n)
                if f:
                    if f["class"] == "exclude" or (f["role_filter"] == "manure" and not ROLE_MANURE.search(role)):
                        continue
                    cls, key, basis, how = f["class"], f["concept"] or f"form:{n}", f["source_basis"], "curated"
                elif m["type"] == "TAXON" and ROLE_GREEN.search(role):
                    g = green.get(n)
                    taxon = g["taxon"] if g else n
                    cls, key, basis = "green_manure", f"taxon:{taxon[:1].upper() + taxon[1:].lower()}", "plant"
                    how = "green_manure_synonym" if g else "green_manure_role"
                else:
                    if LOOKS_LIKE.search(n) or ROLE_MANURE.search(role):
                        q = queue[n]
                        q["articles"].add(aid); q["types"][m["type"]] += 1
                        if role:
                            q["roles"][role[:50]] += 1
                    continue
                key_year_articles[(cls, key, year)].add(aid)
                key_mentions[(cls, key)] += 1
                term_articles[n].add(aid)
                term_mentions[n] += 1
                term_how[n] = how
                term_key[n] = (cls, key, basis)
                if n and n in norm(m.get("text")):
                    term_printed[n] += 1
                class_year_articles[(cls, year)].add(aid)
                if cls == "purchased" and basis:
                    basis_year_articles[(basis, year)].add(aid)
    basis_of = {}
    for n, (cls, key, basis) in term_key.items():
        basis_of.setdefault((cls, key), basis)

    def label(key):
        if key.startswith("taxon:"):
            return key[6:]
        if key.startswith("form:"):
            return key[5:]
        return labels.get(key, key)

    rows = []
    for (cls, key, year), arts in sorted(key_year_articles.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1])):
        rows.append([year, cls, key, label(key), basis_of.get((cls, key), ""), len(arts), articles_per_year[year]])
    write_tsv(OUT / "ta_fertiliser_years.tsv",
              ["year", "class", "concept", "label", "source_basis", "articles", "articles_that_year"], rows)

    bases = sorted({b for b, _ in basis_year_articles})
    rows = []
    for year in sorted(articles_per_year):
        rows.append([year, articles_per_year[year]] + [len(class_year_articles[(c, year)]) for c in CLASSES]
                    + [len(basis_year_articles[(b, year)]) for b in bases])
    write_tsv(OUT / "ta_fertiliser_class_years.tsv",
              ["year", "articles"] + [f"articles_{c}" for c in CLASSES] + [f"purchased_{b}" for b in bases], rows)

    rows = []
    for n in sorted(term_articles, key=lambda t: (-len(term_articles[t]), t)):
        cls, key, basis = term_key[n]
        rows.append([n, len(term_articles[n]), cls, key, label(key), basis, term_how[n],
                     f"{term_printed[n] / term_mentions[n]:.2f}"])
    write_tsv(OUT / "ta_fertiliser_terms.tsv",
              ["wording", "articles", "class", "concept", "label", "source_basis", "how", "share_printed_as_named"], rows)

    rows = []
    for n, q in sorted(queue.items(), key=lambda kv: (-len(kv[1]["articles"]), kv[0])):
        if len(q["articles"]) < QUEUE_MIN_ARTICLES:
            continue
        rows.append([n, len(q["articles"]), "/".join(f"{t}:{c}" for t, c in q["types"].most_common()),
                     " | ".join(r for r, _ in q["roles"].most_common(3))])
    write_tsv(OUT / "ta_fertiliser_review_queue.tsv", ["wording", "articles", "types", "top_roles"], rows)

    # ---- the Blue Books ----
    confidence = {}
    with gzip.open(SPINE / "bluebook" / "table_confidence.tsv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            confidence[r["table_id"]] = r["level"]
    cells = defaultdict(dict)   # (year_data, label, country, direction) -> {year_volume: {measure: value}}
    meta = {}
    with gzip.open(SPINE / "bluebook" / "observations.tsv.gz", "rt", encoding="utf-8") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if not r["kind"].startswith("trade:") or r["measure_as_printed"] not in bb_articles:
                continue
            _, direction, measure = r["kind"].split(":", 2)
            if measure not in ("quantity_total", "value_total_rs"):
                continue
            if confidence.get(r["table"]) == "suspect" or r["value"] in ("", None):
                continue
            k = (int(r["year_data"]), r["measure_as_printed"], r["area_as_printed"].strip(), direction)
            cells[k].setdefault(r["year_volume"], {})[measure] = float(r["value"])
            if measure == "quantity_total":
                cells[k][r["year_volume"]]["unit"] = r["unit_as_printed"]
            meta[(k, r["year_volume"])] = (r["table"], confidence.get(r["table"], ""), r["area_key"])
    rows = []
    imports = defaultdict(lambda: {"cwt": 0.0, "rs": 0.0, "other_units": 0, "by_country": Counter(),
                                   "by_heading": Counter(), "by_country_manure": Counter(), "tables": defaultdict(set)})
    for k in sorted(cells):
        vols = cells[k]
        # A year's figures could be printed in two volumes; keep the volume of that year, else the latest.
        vol = str(k[0]) if str(k[0]) in vols else max(vols)
        v = vols[vol]
        table, conf, area_key = meta[(k, vol)]
        concept = bb_articles[k[1]]["concept"]
        heading = "oil_cake" if re.match(r"(poonac|oil seed cake)", k[1], re.I) else "fertiliser"
        rows.append([k[0], k[3], concept, label(concept), k[1], heading, k[2], area_key, v.get("quantity_total", ""),
                     v.get("unit", ""), v.get("value_total_rs", ""), table, conf])
        if k[3] == "import":
            agg = imports[(concept, k[0])]
            unit = norm(v.get("unit", ""))
            if unit.startswith("cwt"):
                agg["cwt"] += v.get("quantity_total", 0)
            elif v.get("quantity_total"):
                agg["other_units"] += 1
            agg["rs"] += v.get("value_total_rs", 0)
            agg["by_country"][area_key or k[2]] += v.get("value_total_rs", 0)
            agg["by_heading"][heading] += v.get("value_total_rs", 0)
            if heading == "fertiliser":
                agg["by_country_manure"][area_key or k[2]] += v.get("value_total_rs", 0)
            agg["tables"][area_key or k[2]].add(table)
    write_tsv(OUT / "bluebook_fertiliser_imports.tsv",
              ["year", "direction", "concept", "label", "bluebook_label", "heading", "country_as_printed", "country_key",
               "quantity", "unit", "value_rs", "table", "table_confidence"], rows)
    # Where one concept and country stand in two different tables of a year's volume (1908, 1916, 1921: the
    # ledger printed under an old and a new heading), the two printings disagree and neither is preferred:
    # the concept-year is flagged and left out of the report's totals.
    for agg in imports.values():
        agg["two_tables"] = any(len(t) > 1 for t in agg["tables"].values())

    # ---- the join ----
    ta_by = defaultdict(int)
    for (cls, key, year), arts in key_year_articles.items():
        ta_by[(key, year)] += len(arts)
    concepts = sorted({c for c, _ in imports})
    rows = []
    for c in concepts:
        for year in range(1907, 1929):
            agg = imports.get((c, year))
            top, share = "", ""
            if agg and agg["rs"]:
                top, v = agg["by_country"].most_common(1)[0]
                share = f"{v / agg['rs']:.2f}"
            rows.append([c, label(c), year, ta_by.get((c, year), 0), articles_per_year[year],
                         round(agg["cwt"]) if agg else "", round(agg["rs"]) if agg else "", top, share,
                         "two_tables" if agg and agg["two_tables"] else ""])
    write_tsv(OUT / "ta_bluebook_fertiliser_join.tsv",
              ["concept", "label", "year", "ta_articles", "ta_articles_that_year", "bb_import_cwt", "bb_import_value_rs",
               "bb_top_origin", "bb_top_origin_share", "flag"], rows)

    report(articles_per_year, class_year_articles, key_year_articles, term_articles, queue, imports, labels, label,
           basis_year_articles, bases)
    compare(key_year_articles, imports, basis_of, label)


SOUTH_ASIA = {"british india", "india, exc. british", "burma", "maldives"}


def compare(key_year_articles, imports, basis_of, label):
    """Set the journal's attention beside Ceylon's spending, 1907-1928, by source of fertility."""
    basis = {key: b for (cls, key), b in basis_of.items() if cls == "purchased"}
    ta = Counter()
    for (cls, key, year), arts in key_year_articles.items():
        if cls == "purchased" and 1907 <= year <= 1928 and key in basis:
            ta[basis[key]] += len(arts)
    bb, bb_sa, feed = Counter(), Counter(), 0.0
    for (c, y), agg in imports.items():
        if agg["two_tables"]:
            continue
        b = basis.get(c, "general")
        bb[b] += agg["by_heading"]["fertiliser"]
        feed += agg["by_heading"]["oil_cake"]
        bb_sa[b] += sum(v for k, v in agg["by_country_manure"].items() if k.lower() in SOUTH_ASIA)
    ta_total, bb_total = sum(ta.values()), sum(bb.values())
    L = ["", "## The journal's attention beside Ceylon's spending, 1907–1928", "",
         "Share of the journal's article mentions of bought fertilisers, and share of the value of what Ceylon imported "
         "under a manure or fertiliser heading, by where the fertility came from. A concept's source is that of its "
         "wordings in `curated_ta_fertiliser_forms.tsv`; imports with no such concept (Fertilizers, other; Manure, "
         "other) are `general`. Cakes the Blue Books enter under oil seed cake, mostly a cattle food (gingelly, linseed), "
         "are left out: Rs " + f"{feed:,.0f}" + ". Castor and groundnut cake, which the Blue Books enter as manure, are in.", "",
         "| Source | Journal mentions | Share | Imports (Rs) | Share | of which from South Asia |", "|---|---:|---:|---:|---:|---:|"]
    for b in sorted(set(ta) | set(bb), key=lambda b: -bb[b]):
        L.append(f"| {b} | {ta[b]:,} | {ta[b] / ta_total:.0%} | {bb[b]:,.0f} | {bb[b] / bb_total:.0%} | "
                 f"{(bb_sa[b] / bb[b]) if bb[b] else 0:.0%} |")
    L += ["", "Mentions: an article naming two concepts of one source counts twice. South Asia = British India, India outside British rule, Burma, the Maldives, as the Blue Books print them.", ""]
    with open(OUT / "TA_FERTILISER_REPORT.md", "a", encoding="utf-8") as fh:
        fh.write("\n".join(L))


def report(articles_per_year, class_year_articles, key_year_articles, term_articles, queue, imports, labels, label,
           basis_year_articles, bases):
    total = sum(articles_per_year.values())
    by_class = defaultdict(set)
    for (cls, year), arts in class_year_articles.items():
        by_class[cls] |= arts
    by_key = defaultdict(set)
    for (cls, key, year), arts in key_year_articles.items():
        by_key[(cls, key)] |= arts
    L = ["# Tropical Agriculturist fertiliser layer: report", "",
         "Regenerated by `scripts/build_ta_fertiliser_layer.py`. Counts are articles that name a thing, never quantities.", "",
         f"Articles read: {total:,} ({min(articles_per_year)}–{max(articles_per_year)}).", "",
         "## Articles by class", "", "| Class | Articles |", "|---|---:|"]
    for c in CLASSES:
        L.append(f"| {c} | {len(by_class[c]):,} |")
    L += ["", "## Bought fertilisers by source of fertility, by decade", "",
          "| Decade | Articles | " + " | ".join(bases) + " |", "|---|---:|" + "---:|" * len(bases)]
    decades = sorted({y // 10 * 10 for y in articles_per_year})
    for dec in decades:
        ys = [y for y in articles_per_year if dec <= y < dec + 10]
        n = sum(articles_per_year[y] for y in ys)
        cells = []
        for b in bases:
            a = sum(len(basis_year_articles[(b, y)]) for y in ys)
            cells.append(f"{a} ({1000 * a / n:.1f}‰)" if n else "")
        L.append(f"| {dec}s | {n:,} | " + " | ".join(cells) + " |")
    L += ["", "‰ = articles per thousand articles of the decade.", "",
          "## Most-named bought fertilisers", "", "| Concept | Label | Articles |", "|---|---|---:|"]
    for (cls, key), arts in sorted(by_key.items(), key=lambda kv: -len(kv[1])):
        if cls == "purchased" and len(L) < 60:
            L.append(f"| `{key}` | {label(key)} | {len(arts):,} |")
    L += ["", "## Most-named green-manure plants", "", "| Plant | Articles |", "|---|---:|"]
    gm = sorted(((k, a) for (c, k), a in by_key.items() if c == "green_manure"), key=lambda kv: -len(kv[1]))
    for k, arts in gm[:20]:
        L.append(f"| {label(k)} | {len(arts):,} |")
    L += ["", f"Green-manure plants named: {len(gm):,}.", "",
          "## Ceylon's fertiliser imports in the Blue Books, 1907–1928", "",
          "Value of imports (rupees) by concept and the leading country of origin, summed over the years printed. "
          "The Blue Books enter castor cake under Fertilizers but gingelly, linseed and coconut cake under oil seed "
          "cake, mostly a cattle food; the heading is kept in `bluebook_fertiliser_imports.tsv`.", "",
          "| Concept | Label | Years | Imports (Rs) | Leading origin | Share |", "|---|---|---:|---:|---|---:|"]
    tot = defaultdict(lambda: {"rs": 0.0, "years": set(), "c": Counter()})
    flagged = 0
    heading_tot = Counter()
    for (c, y), agg in imports.items():
        if agg["two_tables"]:
            flagged += 1
            continue
        tot[c]["rs"] += agg["rs"]; tot[c]["years"].add(y); tot[c]["c"].update(agg["by_country"])
        heading_tot.update(agg["by_heading"])
    for c, t in sorted(tot.items(), key=lambda kv: -kv[1]["rs"]):
        top, v = t["c"].most_common(1)[0] if t["c"] else ("", 0)
        L.append(f"| `{c}` | {label(c)} | {len(t['years'])} | {t['rs']:,.0f} | {top} | {v / t['rs']:.0%} |" if t["rs"] else
                 f"| `{c}` | {label(c)} | {len(t['years'])} | 0 | | |")
    L += ["", f"Entered under a fertiliser or manure heading: Rs {heading_tot['fertiliser']:,.0f}; under an oil-cake heading: "
          f"Rs {heading_tot['oil_cake']:,.0f}. {flagged} concept-years printed in two disagreeing tables of one volume "
          "(1908, 1916, 1921) are flagged `two_tables` in the join and left out of these totals.", "",
          "## Review queue", "",
          f"{sum(1 for q in queue.values() if len(q['articles']) >= QUEUE_MIN_ARTICLES):,} wordings that look like fertilisers, "
          f"in at least {QUEUE_MIN_ARTICLES} articles, have no decision yet (`ta_fertiliser_review_queue.tsv`).", ""]
    (OUT / "TA_FERTILISER_REPORT.md").write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    main()
