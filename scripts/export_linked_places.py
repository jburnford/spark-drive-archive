#!/usr/bin/env python3
"""Write the port gazetteer in Linked Places format, the form the World Historical Gazetteer takes.

One feature for each entry, typed port or, for the few names that are a continent, country, region, large
island or sea a source gives as a voyage's end, by that kind (`place_kind`). Each has: its point (when it has one), its Wikidata link, and every spelling of its name with
the source that writes it that way and the years. Reads ports/port_gazetteer.tsv and
ports/port_name_variants.tsv; writes ports/port_gazetteer_linked_places.json.

Lloyd's Register shortens names to fit its column ("W.Hartlepl.", "Philad'lphia") and adds regions
("Windsor,N.S."); those forms are kept in the variants table and left out here, since nobody wrote the name
that way outside the register.

Years: a spelling's `when` is given only when the years are those the spelling itself is found in. For the
Timber Trades Journal only the period the lists cover is known, and it is given as the citation's year range,
not as a `when`. A port's own `when` runs from the first to the last year any source attests it.

A port the gazetteer marks `same_place_as` another (another spelling, a part of the port, a voyage string;
ports/curated_port_merges.tsv) is not written as a feature of its own: its names are added to the port it names.

The link to Wikidata is `closeMatch`: the entry is the place the port is at, which is often a town or an
island, not the harbour. The identifiers do not yet resolve to pages on the site.
"""
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "human_trade" / "scripts"))
from public_rdf import SITE  # noqa: E402

PORTS = ROOT / "ports"
SOURCES = {
    "timber_trades_journal": ("Timber Trades Journal import lists, 1874-1900", "https://github.com/jburnford/timber-data"),
    "cliwoc_logbooks": ("CLIWOC ship logbooks, release 2.1", "https://github.com/jburnford/CLIWOC_work"),
    "enslaved_org": ("Enslaved: Peoples of the Historical Slave Trade", "https://enslaved.org"),
    "canadian_trade_tables": ("Canadian trade and navigation tables, 1763-1883 (Global Ghost Acres transcription)", SITE),
    "lloyds_register_1889_90": ("Lloyd's Register of British and Foreign Shipping, 1889-90 (port of registry)", ""),
    "lloyds_register_1830s": ("Lloyd's Register of Shipping, 1830, 1833, 1834 and 1838 (port belonging to, destined voyage, where built); provisional machine reading", ""),
    "lloyds_register_1830_1900": ("Lloyd's Register of Shipping, 81 volumes 1830-1900 (port belonging to, destined voyage, where built); provisional machine reading", "https://github.com/jburnford/lloyds_register"),
    "urquhart_1910": ("G. D. Urquhart, Dues and Charges on Shipping in Foreign and Colonial Ports, 14th ed., 1910", ""),
}


def span(first, last):
    return {"timespans": [{"start": {"in": str(first)}, "end": {"in": str(last)}}]}


def main():
    with open(PORTS / "port_gazetteer.tsv", encoding="utf-8", newline="") as fh:
        ports = list(csv.DictReader(fh, delimiter="\t"))
    variants = defaultdict(list)
    with open(PORTS / "port_name_variants.tsv", encoding="utf-8", newline="") as fh:
        for v in csv.DictReader(fh, delimiter="\t"):
            variants[v["port_id"]].append(v)
    unknown = {v["source"] for vs in variants.values() for v in vs} - set(SOURCES)
    if unknown:
        raise SystemExit("port_name_variants.tsv names a source with no citation here: " + ", ".join(sorted(unknown)))
    # a port that is the same place as another (same_place_as) is folded into it: its names join the kept feature
    folded = defaultdict(list)
    for p in ports:
        if p.get("same_place_as"):
            folded[p["same_place_as"]].append(p["port_id"])
    features = []
    for p in ports:
        if p.get("same_place_as"):
            continue
        names, years, seen = [], [], set()
        for v in [v for pid in [p["port_id"]] + folded[p["port_id"]] for v in variants[pid]]:
            if v["name_form"] != "as_recorded" and v["name_form"] != "as_printed":
                continue      # a printer's shortening or a name with its region attached is not a toponym
            label, url = SOURCES[v["source"]]
            cite = {"label": label}
            if url:
                cite["@id"] = url
            if (v["name_as_recorded"], v["source"], v["first_year"], v["last_year"]) in seen:
                continue
            seen.add((v["name_as_recorded"], v["source"], v["first_year"], v["last_year"]))
            name = {"toponym": v["name_as_recorded"], "citations": [cite]}
            if v["years_are"] == "attested":
                name["when"] = span(v["first_year"], v["last_year"])
                years += [int(v["first_year"]), int(v["last_year"])]
            elif v["first_year"]:
                years += [int(v["first_year"]), int(v["last_year"])]
            names.append(name)
        f = {"@id": SITE + "ports/" + p["port_id"].split(":", 1)[1], "type": "Feature",
             "properties": {"title": p["port_name"]}, "names": names,
             "types": [{"label": p["place_kind"].replace("_", " "), "sourceLabel": p["place_kind"]}],
             "geometry": {"type": "Point", "coordinates": [float(p["lon"]), float(p["lat"])]} if p["lat"] else None}
        if years:
            f["when"] = span(min(years), max(years))
        if p["wikidata_qid"]:
            f["links"] = [{"type": "closeMatch", "identifier": "wd:" + p["wikidata_qid"]}]
        if p["coord_source"]:
            f["descriptions"] = [{"value": "Point taken from: " + p["coord_source"].replace("_", " ") + ".", "lang": "en"}]
        features.append(f)
    out = {"type": "FeatureCollection", "@context": "https://raw.githubusercontent.com/LinkedPasts/linked-places/master/linkedplaces-context-v1.1.jsonld",
           "features": features}
    path = PORTS / "port_gazetteer_linked_places.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(features):,} ports | {sum(len(f['names']) for f in features):,} names | "
          f"{sum(1 for f in features if f['geometry']):,} with a point | {sum(1 for f in features if 'links' in f):,} linked | "
          f"{sum(1 for f in features if 'when' in f):,} dated -> {path.relative_to(ROOT)}")


if __name__ == "__main__":
    sys.exit(main())
