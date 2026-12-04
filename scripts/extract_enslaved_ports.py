#!/usr/bin/env python3
"""Extract ports from the Enslaved.org Wikibase dump: places only, with the dates of voyages recorded at them.

Run by hand when the dump changes (it takes several minutes); the port gazetteer reads the table this writes.

Input  ($OE_ENSLAVED_ROOT, default /mnt/data/jic823/enslaved_org): latest.wikibase.dump.json.gz
Output ports/enslaved_org_ports.tsv

A place is taken when Enslaved.org types it as a Port, or records a voyage, embarkation or disembarkation at it.
For each: its name, place types, the project's own point and identifiers, and the number, first year and last
year of those events. Nothing about any person is read out: the events are counted, not copied.
"""
import csv
import gzip
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DUMP = Path(os.environ.get("OE_ENSLAVED_ROOT", "/mnt/data/jic823/enslaved_org")) / "latest.wikibase.dump.json.gz"
WANTED = ("instance of", "hasEventType", "atPlace", "date", "hasPlaceType", "hasCoordinates", "wikidataID", "Geonames ID")
SHIPPING = {"Voyage", "Embarkation", "Disembarkation"}


def val(statement):
    return statement.get("mainsnak", {}).get("datavalue", {}).get("value")


def entities():
    with gzip.open(DUMP, "rt", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip().rstrip(",")
            if line.startswith("{"):
                yield json.loads(line)


def main():
    # pass 1: property identifiers by their English label, and item labels
    prop, label = {}, {}
    for e in entities():
        lab = (e.get("labels", {}).get("en") or {}).get("value", "")
        if e.get("type") == "property":
            prop[lab] = e["id"]
        elif not e.get("claims", {}).get("P28"):   # skip dated events: only type and place labels are needed
            label[e["id"]] = lab
    missing = [w for w in WANTED if w not in prop]
    if missing:
        raise SystemExit(f"the dump has no property named {missing}; its model has changed")
    P = {w: prop[w] for w in WANTED}

    # pass 2: places, and shipping events counted per place
    places = {}
    events = defaultdict(lambda: {"n": 0, "first": None, "last": None})
    for e in entities():
        if e.get("type") != "item":
            continue
        c = e.get("claims", {})
        kinds = {label.get((val(s) or {}).get("id")) for s in c.get(P["instance of"], []) if isinstance(val(s), dict)}
        if "Place" in kinds:
            g = val(c[P["hasCoordinates"]][0]) if P["hasCoordinates"] in c else None
            places[e["id"]] = {
                "name": (e.get("labels", {}).get("en") or {}).get("value", ""),
                "types": sorted({label.get((val(s) or {}).get("id"), "") for s in c.get(P["hasPlaceType"], [])} - {""}),
                "lat": g["latitude"] if g else None, "lon": g["longitude"] if g else None,
                "wikidata": sorted({val(s) for s in c.get(P["wikidataID"], []) if val(s)}),
                "geonames": sorted({val(s) for s in c.get(P["Geonames ID"], []) if val(s)}),
            }
        elif "Event" in kinds:
            types = {label.get((val(s) or {}).get("id")) for s in c.get(P["hasEventType"], []) if isinstance(val(s), dict)}
            if not types & SHIPPING:
                continue
            years = [int(val(s)["time"][1:5]) for s in c.get(P["date"], []) if val(s)]
            for s in c.get(P["atPlace"], []):
                a = events[(val(s) or {}).get("id")]
                a["n"] += 1
                for y in years:
                    a["first"] = y if a["first"] is None else min(a["first"], y)
                    a["last"] = y if a["last"] is None else max(a["last"], y)

    rows = []
    for pid, p in places.items():
        ev = events.get(pid)
        if "Port" not in p["types"] and not ev:
            continue
        rows.append([pid, p["name"], " | ".join(p["types"]),
                     f"{p['lat']:.4f}" if p["lat"] is not None else "", f"{p['lon']:.4f}" if p["lon"] is not None else "",
                     " ".join(p["wikidata"]), " ".join(p["geonames"]),
                     ev["n"] if ev else 0, (ev or {}).get("first") or "", (ev or {}).get("last") or ""])
    rows.sort(key=lambda r: (-r[7], r[1], r[0]))
    out = ROOT / "ports" / "enslaved_org_ports.tsv"
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["enslaved_org_id", "name", "place_types", "lat", "lon", "wikidata_id", "geonames_id",
                    "shipping_events", "first_year", "last_year"])
        w.writerows(rows)
    print(f"{len(rows):,} places written to {out.relative_to(ROOT)} "
          f"({sum(1 for r in rows if r[7]):,} with dated shipping events, {sum(1 for r in rows if r[3]):,} with a point)")


if __name__ == "__main__":
    sys.exit(main())
