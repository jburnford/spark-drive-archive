#!/usr/bin/env python3
"""Link the ports of the gazetteer to the Encyclopaedia Britannica articles about them, edition by edition.

Source: the Britannica corpus of the National Library of Scotland (ten editions or units, 1771-1860), parsed into
articles in the encyclopedia2-26 project, whose place articles are grounded to Wikidata there
(grounding/README.md in that repository: candidates from the local snapshot of 2026-11-09, deterministic rules,
then LLM adjudication; each accepted article carries the rule that linked it).

An article is linked to a port when
  - same_wikidata_entry: the article's Wikidata entry is the port's, or
  - same_name_within_25_km: the port has a point, the article's headword (normalised) is one of the port's
    names, the article's entry lies within 25 km of the port's point, and the article describes a town, an
    island or a place of no stated type, and its entry is not a larger or different unit (arrondissement,
    province, county, duchy, district, bay, waterway, river, fortress ...). This catches
    ports the gazetteer has not linked, or has linked to a municipality or district where the article's entry
    is the town.

One row per (port, article in one edition). The rows are evidence of what the encyclopedia said about the place
in that year, not evidence that the port was in use: `calls_it_port` says whether the opening of that edition's
article calls the place a port, sea-port or harbour.

Run after build_port_gazetteer.py:
  python3 scripts/extract_britannica_port_articles.py [--grounding ../encyclopedia2-26/grounding]
Writes ports/britannica_port_articles.tsv.
"""
import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "ports" / "britannica_port_articles.tsv"
EDITION_YEAR = {"EB.1": 1771, "EB.4": 1778, "EB.5": 1797, "EB.7": 1801, "EB.9": 1810,
                "EB.10": 1815, "EB.11": 1823, "EB.12": 1824, "EB.15": 1842, "EB.16": 1860}
EDITION_LABEL = {"EB.1": "1st ed.", "EB.4": "2nd ed.", "EB.5": "3rd ed.", "EB.7": "3rd ed. supplement",
                 "EB.9": "4th ed.", "EB.10": "5th ed.", "EB.11": "6th ed.", "EB.12": "4th-6th ed. supplement",
                 "EB.15": "7th ed.", "EB.16": "8th ed."}
SITE_ARTICLES = {  # as in encyclopedia2-26/scripts/build_wiki.py
    "EB.1": "https://jimclifford.ca/britannica-articles-1", "EB.4": "https://jimclifford.ca/britannica-articles-1",
    "EB.5": "https://jimclifford.ca/britannica-articles-1", "EB.7": "https://jimclifford.ca/britannica-articles-1",
    "EB.9": "https://jimclifford.ca/britannica-articles-3", "EB.10": "https://jimclifford.ca/britannica-articles-2",
    "EB.11": "https://jimclifford.ca/britannica-articles-2", "EB.12": "https://jimclifford.ca/britannica-articles-3",
    "EB.15": "https://jimclifford.ca/britannica-articles-4", "EB.16": "https://jimclifford.ca/britannica-articles-4",
}
PORT_RX = re.compile(r"\b(sea-?\s?port|port[- ]town|port|harbou?r|haven|road-?stead|emporium|trading town)\b", re.I)
NEAR_KINDS = {"settlement", "island", None}
# read by hand: grounding errors of encyclopedia2-26 that would otherwise reach the ports (fix there in time)
SENSE_REFUSED = {"ALCINOUS": "a mythical king, not Corfu", "BERWICK#3": "the Duke of Berwick (biography)",
                 "FREDERICKSHALL": "Fredrikshald = Halden, not Fredrikstad", "BADELONA": "Badalona, not Barcelona"}
# read by hand: neighbouring or larger places of the same name that the name rule would otherwise take
NEAR_REFUSED = {"Q3350171": "Old Aberdeen, not Aberdeen", "Q19927511": "Newton-on-Ayr, not Ayr",
                "Q34374": "Crete (CANDIA the island), not the port of Candia", "Q179883": "the Aeolian Islands, not Lipari"}
# entries of a larger or different unit than the port, refused by the name rule (a QID match is kept)
NOT_PORT_UNIT = re.compile(r"\b(arrondissement|province|county|shire|duchy|kingdom|department|district|region|"
                           r"waterway|bay|gulf|river|strait|estuary|fortress|castle)\b", re.I)
NEAR_KM = 25

COLUMNS = ["port_id", "port_name", "wikidata_qid", "link_basis", "edition", "edition_label", "year", "headword",
           "sense_id", "article_wikidata_qid", "article_wd_label", "grounding_method", "place_type_word",
           "calls_it_port", "chars", "article_url"]


def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").upper())
    return re.sub(r"[^A-Z]", "", "".join(c for c in s if not unicodedata.combining(c)))


def km(a, b):
    x = sin(radians(b[0] - a[0]) / 2) ** 2 + cos(radians(a[0])) * cos(radians(b[0])) * sin(radians(b[1] - a[1]) / 2) ** 2
    return 2 * 6371 * asin(sqrt(min(1.0, x)))


def article_url(ref):
    file, line = ref.split(":")
    ident = file.rsplit("_", 1)[-1].split(".jsonl")[0]
    eb = file.split("_")[0]
    return f"{SITE_ARTICLES[eb]}/a/{eb}/{ident}/{line}.html"


def refs_of(s):
    return s["refs"] if isinstance(s["refs"], list) else json.loads(s["refs"].replace("'", '"'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grounding", default=str(ROOT.parent / "encyclopedia2-26" / "grounding"))
    ap.add_argument("--gazetteer", default=str(ROOT / "ports" / "port_gazetteer.tsv"))
    args = ap.parse_args()
    g = Path(args.grounding)

    senses = [s for s in map(json.loads, open(g / "place_senses_grounded.jsonl")) if s["status"] == "accepted"]
    gone = set(SENSE_REFUSED) - {s["sense_id"] for s in senses}
    if gone:
        print("warning: refused senses no longer in the grounding (ids changed?):", sorted(gone))
    senses = [s for s in senses if s["sense_id"] not in SENSE_REFUSED]
    by_qid, by_name = defaultdict(list), defaultdict(list)
    for s in senses:
        by_qid[s["qid"]].append(s)
        for k in {norm(s["display"]), s["lineage_key"]}:
            by_name[k].append(s)
    want = {r for s in senses for r in refs_of(s)}
    recs = {}
    for line in open(g / "place_records.jsonl"):
        r = json.loads(line)
        if r["ref"] in want:
            recs[r["ref"]] = r

    rows, st = [], Counter()
    for p in csv.DictReader(open(args.gazetteer), delimiter="\t"):
        if p["place_kind"] != "port":
            continue
        linked = {}
        for s in by_qid.get(p["wikidata_qid"], []) if p["wikidata_qid"] else []:
            linked[s["sense_id"]] = (s, "same_wikidata_entry")
        if p["lat"]:
            pt = (float(p["lat"]), float(p["lon"]))
            names = {norm(p["port_name"])} | {norm(n) for n in p["names_as_recorded"].split("|") if n}
            for k in names:
                for s in by_name.get(k, []):
                    if (s["sense_id"] not in linked and s["kind"] in NEAR_KINDS and s.get("wd_coords")
                            and s["qid"] not in NEAR_REFUSED
                            and not NOT_PORT_UNIT.search(f"{s['wd_label'] or ''} {s.get('wd_desc') or ''}")
                            and km(pt, s["wd_coords"]) <= NEAR_KM):
                        linked[s["sense_id"]] = (s, f"same_name_within_{NEAR_KM}_km")
        if not linked:
            continue
        st["ports"] += 1
        for s, basis in linked.values():
            st["senses:" + basis] += 1
            for ref in refs_of(s):
                r = recs.get(ref)
                if not r:
                    continue
                opening = (r.get("opening") or "")[:220]
                rows.append({
                    "port_id": p["port_id"], "port_name": p["port_name"], "wikidata_qid": p["wikidata_qid"],
                    "link_basis": basis, "edition": r["eb"], "edition_label": EDITION_LABEL.get(r["eb"], ""),
                    "year": r["year"], "headword": r["headword"], "sense_id": s["sense_id"],
                    "article_wikidata_qid": s["qid"], "article_wd_label": s["wd_label"] or "",
                    "grounding_method": s["method"], "place_type_word": r.get("kind_word") or "",
                    "calls_it_port": "yes" if PORT_RX.search(opening) else "no",
                    "chars": r["chars"], "article_url": article_url(ref)})
    rows.sort(key=lambda x: (x["port_name"].lower(), x["port_id"], x["year"], x["sense_id"]))
    with open(OUT, "w", newline="") as fh:
        fh.write("# Ports of port_gazetteer.tsv linked to Encyclopaedia Britannica articles (NLS corpus, 1771-1860),\n"
                 "# one row per article per edition. Made by scripts/extract_britannica_port_articles.py from the\n"
                 "# grounding in encyclopedia2-26 (grounding/README.md there). See ports/README.md.\n")
        w = csv.DictWriter(fh, COLUMNS, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    st["rows"] = len(rows)
    print(dict(st))
    print("rows by edition:", dict(sorted(Counter(r["edition"] for r in rows).items(),
                                          key=lambda x: EDITION_YEAR[x[0]])))
    print("ports by first year:", dict(sorted(Counter(min(r["year"] for r in rows if r["port_id"] == pid)
                                                     for pid in {r["port_id"] for r in rows}).items())))


if __name__ == "__main__":
    main()
