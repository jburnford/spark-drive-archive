#!/usr/bin/env python3
"""Say, for each port with a point, whether it is on the sea, on a lake, on a mapped river, or none of these.

Measured against Natural Earth 1:10m data ($OE_NATURAL_EARTH_ROOT: ne_10m_coastline, ne_10m_minor_islands_coastline,
ne_10m_lakes, ne_10m_rivers_lake_centerlines, as GeoJSON). The setting is that of the point the gazetteer gives the
port, which is usually the centre of the town it is linked to, so distances are rough: within a few kilometres.

  coast    the point is within 15 km of the sea
  lake     further from the sea, and within 10 km of a lake (its name is given)
  river    further from the sea, and within 10 km of a river Natural Earth maps (its name is given, with
           Natural Earth's rank: 0-5 are the world's great rivers, higher numbers smaller ones)
  no_mapped_water
           none of these: no sea, lake or mapped river near the point. Read it with `km_to_sea`. At 15-30 km
           it is usually a port up an estuary or a river the map leaves out (Glasgow, Lübeck, Brisbane, Bangor
           in Maine). Further inland it is a canal town, a wrong point or link, or a place that is not a port
           (a country, an island's centre). These are the rows worth a look.

A port on a river estuary within 15 km of the sea counts as coast. `km_to_sea` is given for every port, up to
150 km, so another threshold can be applied.

Usage: flag_inland_ports.py [input.tsv output.tsv]   (default: ports/port_gazetteer.tsv -> ports/port_water_setting.tsv)
The input needs lat and lon columns; the first two columns are copied as the row's identity.
"""
import csv
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

import shapely
from shapely.geometry import box, shape
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parents[1]
NE = Path(os.environ.get("OE_NATURAL_EARTH_ROOT", "/home/jic823/natural_earth_10m"))
COAST_KM, WATER_KM, REACH_KM = 15, 10, 150


def layer(*names):
    geoms, props = [], []
    for n in names:
        for f in json.loads((NE / f"{n}.geojson").read_text(encoding="utf-8"))["features"]:
            if f["geometry"]:
                g = shape(f["geometry"])
                geoms.append(g.boundary if g.geom_type.endswith("Polygon") else g)
                props.append(f["properties"])
    return STRtree(geoms), geoms, props


def nearest(tree, geoms, lon, lat, reach_km):
    """(km, index) of the nearest feature within reach, measured on a plane scaled to the point's latitude."""
    c = max(math.cos(math.radians(lat)), 0.05)
    d = reach_km / 111.32
    best = (None, None)
    for i in tree.query(box(lon - d / c, lat - d, lon + d / c, lat + d)):
        g = shapely.transform(geoms[i], lambda xy: xy * [c, 1.0])
        km = g.distance(shapely.Point(lon * c, lat)) * 111.32
        if km <= reach_km and (best[0] is None or km < best[0]):
            best = (km, int(i))
    return best


def main():
    src = Path(sys.argv[1]) if len(sys.argv) > 2 else ROOT / "ports" / "port_gazetteer.tsv"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "ports" / "port_water_setting.tsv"
    sea = layer("ne_10m_coastline", "ne_10m_minor_islands_coastline")
    lakes = layer("ne_10m_lakes")
    rivers = layer("ne_10m_rivers_lake_centerlines")
    with open(src, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    a, b = list(rows[0])[:2]
    res, tally = [], Counter()
    for r in rows:
        if not r["lat"]:
            continue
        lat, lon = float(r["lat"]), float(r["lon"])
        km_sea, _ = nearest(sea[0], sea[1], lon, lat, REACH_KM)
        setting, name, rank, km_w = "coast", "", "", ""
        if km_sea is None or km_sea > COAST_KM:
            kl, il = nearest(lakes[0], lakes[1], lon, lat, WATER_KM)
            kr, ir = nearest(rivers[0], rivers[1], lon, lat, WATER_KM)
            if kl is not None:
                setting, name, km_w = "lake", lakes[2][il].get("name") or "", f"{kl:.0f}"
            elif kr is not None:
                p = rivers[2][ir]
                setting, name, rank, km_w = "river", p.get("name") or "", p.get("scalerank", ""), f"{kr:.0f}"
            else:
                setting = "no_mapped_water"
        tally[setting] += 1
        res.append({a: r[a], b: r[b], "lat": r["lat"], "lon": r["lon"], "setting": setting,
                    "km_to_sea": f"{km_sea:.0f}" if km_sea is not None else f">{REACH_KM}",
                    "water_name": name, "river_rank": rank, "km_to_that_water": km_w})
    with open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(res[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(res)
    print(f"{len(res):,} points | " + " | ".join(f"{k} {v:,}" for k, v in tally.most_common()) + f" -> {out}")


if __name__ == "__main__":
    sys.exit(main())
