#!/usr/bin/env python3
"""Link the commodities of the vocabulary (htc: concepts) to the Encyclopaedia Britannica articles about them,
edition by edition.

Source: the Britannica corpus of the National Library of Scotland (ten editions or units, 1771-1860), parsed into
articles in the encyclopedia2-26 project, where scripts/ground_commodities.py made the links
(grounding/README.md there, section "Commodities"): candidates from the names of each concept (full name, name
without the trade qualifier, genus of its Latin names, one word of a longer name), judged per article version by
an LLM, which gave each a relation and a confidence (link_pass = names). A second pass
(scripts/ground_commodities_articles.py there) started from the trade articles the first did not reach: the LLM
read each, named its goods and their commodity group, then matched it against that group's concepts
(link_pass = articles; it reaches goods filed under period names, KERSEY or MUSCADINE). Only links at high or
medium confidence are copied here; the low ones stay in encyclopedia2-26 (grounding/*_review.tsv).

The goods the second pass found no concept for are copied to britannica_commodity_leads.tsv: leads for the
vocabulary, not concepts.

  relation  about     the article is about this commodity (the good or substance traded under this name)
            broader   about a wider class of goods that includes it (WINE for Hock)
            narrower  about one sort of it (RUBY for precious stones)
            source    about the plant, animal or mineral it comes from (NICOTIANA for tobacco)

One row per (concept, article in one edition). The rows say what the encyclopedia printed about the good in that
year; they are not trade evidence.

  python3 scripts/extract_britannica_commodity_articles.py [--grounding ../encyclopedia2-26/grounding]
Writes human_trade/layer1_human/grounding/britannica_commodity_articles.tsv and britannica_commodity_leads.tsv.
"""
import argparse
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
OUT = GROUND / "britannica_commodity_articles.tsv"
LEADS = GROUND / "britannica_commodity_leads.tsv"
LEAD_COLUMNS = ["new_good", "in_vocabulary_as", "groups", "headwords", "years", "linked_concepts", "article_url"]
EDITION_LABEL = {"EB.1": "1st ed.", "EB.4": "2nd ed.", "EB.5": "3rd ed.", "EB.7": "3rd ed. supplement",
                 "EB.9": "4th ed.", "EB.10": "5th ed.", "EB.11": "6th ed.", "EB.12": "4th-6th ed. supplement",
                 "EB.15": "7th ed.", "EB.16": "8th ed."}
RELATION_ORDER = {"about": 0, "narrower": 1, "broader": 2, "source": 3}
COLUMNS = ["concept_id", "pref_label", "commodity_group", "macro_sector", "relation", "conf", "link_pass", "via", "edition",
           "edition_label", "year", "headword", "article_version", "chars", "article_url"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grounding", default=str(ROOT.parent / "encyclopedia2-26" / "grounding"))
    args = ap.parse_args()
    gdir = Path(args.grounding)

    concepts = {}
    for g in csv.DictReader(open(GROUND / "commodity_gazetteer.tsv"), delimiter="\t"):
        concepts.setdefault(g["concept_id"], g)
    rows, st = [], Counter()
    links = [dict(r, link_pass="names") for r in csv.DictReader(open(gdir / "commodity_links.tsv"), delimiter="\t")]
    links += [dict(r, link_pass="articles", via="")
              for r in csv.DictReader(open(gdir / "commodity_links_from_articles.tsv"), delimiter="\t")]
    seen = set()
    for r in links:
        k = (r["concept_id"], r["ref"], r["relation"])
        if k in seen:  # the passes do not overlap by construction; guard anyway
            st["duplicate"] += 1
            continue
        seen.add(k)
        c = concepts.get(r["concept_id"])
        if not c:  # a concept retired since the links were made
            st["unknown_concept"] += 1
            continue
        if r["conf"] not in ("high", "medium") or r["relation"] not in RELATION_ORDER:
            st["skipped"] += 1
            continue
        rows.append({"concept_id": r["concept_id"], "pref_label": c["pref_label"],
                     "commodity_group": c["commodity_group"], "macro_sector": c["macro_sector"],
                     "relation": r["relation"], "conf": r["conf"], "link_pass": r["link_pass"], "via": r["via"], "edition": r["edition"],
                     "edition_label": EDITION_LABEL[r["edition"]], "year": r["year"], "headword": r["headword"],
                     "article_version": r["version"], "chars": r["version_chars"], "article_url": r["article_url"]})
    rows.sort(key=lambda x: (x["concept_id"], RELATION_ORDER[x["relation"]], x["headword"], int(x["year"])))
    with open(OUT, "w", newline="") as fh:
        fh.write("# Commodities of the vocabulary linked to Encyclopaedia Britannica articles (NLS corpus, 1771-1860),\n"
                 "# one row per article per edition. Made by scripts/extract_britannica_commodity_articles.py from\n"
                 "# encyclopedia2-26 grounding/commodity_links.tsv. See BRITANNICA_COMMODITY_LINKS.md.\n")
        w = csv.DictWriter(fh, COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    leads = list(csv.DictReader(open(gdir / "commodity_new_goods.tsv"), delimiter="\t"))
    with open(LEADS, "w", newline="") as fh:
        fh.write("# Goods named in Encyclopaedia Britannica articles (1771-1860) for which the commodity linking found no\n"
                 "# concept of the vocabulary: leads, not concepts. in_vocabulary_as: the name is already a form of that\n"
                 "# concept (the article was read into another group). See BRITANNICA_COMMODITY_LINKS.md.\n")
        w = csv.DictWriter(fh, LEAD_COLUMNS, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(leads)
    st["leads"] = len(leads)
    st["rows"] = len(rows)
    st["concepts"] = len({r["concept_id"] for r in rows})
    st["articles"] = len({r["article_url"] for r in rows})
    print(dict(st))
    print("rows by relation:", dict(Counter(r["relation"] for r in rows)))
    print("rows by pass:", dict(Counter(r["link_pass"] for r in rows)),
          "concepts by pass:", {p: len({r["concept_id"] for r in rows if r["link_pass"] == p}) for p in ("names", "articles")})
    print("concepts by sector:", dict(Counter(concepts[c]["macro_sector"] for c in {r["concept_id"] for r in rows})
                                      .most_common()))


if __name__ == "__main__":
    main()
