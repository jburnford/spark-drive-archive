#!/usr/bin/env python3
"""Link the ports of Urquhart (1910) to Wikidata entries, by name and position together.

Same rule as the port gazetteer: a port is linked only when a Wikidata entry both carries its name and lies
near the latitude and longitude the book prints. Never by name alone.

  name_and_within_40_km           one of the port's printed names (heading, its parts, the index's "A, or B"
                                  names) equals a label or alias of the entry (English, French, German,
                                  Dutch, Portuguese, Spanish), and the entry is within 40 km of the printed
                                  point; of several, the one with most sitelinks
  name_without_port_word_and_within_15_km
                                  the name with "Port", "Bay", "Island" ... left off equals the entry's
                                  (Port Iloilo / Iloilo), within 15 km
  name_begins_entry_name_and_within_10_km
                                  the entry's name begins with the port's (Trouville / Trouville-sur-Mer)
  bracketed_name_and_within_15_km the name the heading gives in brackets ("Port Natal (Durban)")
  similar_name_and_within_15_km   no equal name, but an entry within 15 km whose name is a near spelling
                                  (Sourabaya / Surabaya); weaker, and marked so
  ..._hemisphere_corrected        as above, after reversing a hemisphere letter the book or the
                                  transcription has wrong (the point fell outside its continent)
  vector_search_and_within_20_km  none of the above, but one of the first ten entries the Wikidata vector
                                  search returns for the port's name and country lies within 20 km of the
                                  printed point (Christiania / Oslo)
  not_linked                      no such entry. candidates_not_links then gives, as hints only, the nearest
                                  notable settlement, or for a port with no printed position the first
                                  results of the vector search. A port the book gives no position for is
                                  never linked: there is nothing to check a name against.

Reads ports/urquhart_1910_ports.jsonl and the Wikidata snapshot ($OE_WD_SLIM_GLOB). Writes
ports/urquhart_1910_wikidata_links.tsv. Run by hand on the machine that holds the snapshot.
"""
import csv
import difflib
import json
import math
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
PORTS = Path(os.environ.get("OE_URQUHART_PORTS", ROOT / "ports" / "urquhart_1910_ports.jsonl"))
OUT = Path(os.environ.get("OE_URQUHART_LINKS", ROOT / "ports" / "urquhart_1910_wikidata_links.tsv"))
WD = os.environ.get("OE_WD_SLIM_GLOB", "/mnt/data/jic823/wikidata/20261109/slim/*.parquet")
NAME_KM, SIMILAR_KM, SIMILAR, VECTOR_KM = 40, 15, 0.82, 20
VECTOR = Path(os.environ.get("OE_URQUHART_VECTOR", ROOT / "ports" / "urquhart_1910_vector_search.tsv"))
SETTLEMENT = re.compile(r"\b(city|town|village|municipality|port|commune|settlement|capital|harbou?r|island)\b", re.I)
NOT_A_PLACE = re.compile(r"\b(railway|station|church|chapel|building|street|school|museum|lighthouse|hotel|"
                         r"stadium|airport|bridge|company|ship|newspaper|football|family name|diocese|university|theatre|"
                         r"theater|institute|college|hospital|park|club|battle|election|constituency)\b", re.I)
NOT_A_PORT_SITE = re.compile(r"\b(river|rivière|río|rio|stream|watercourse|mountain|shipwreck|wreck|"
                             r"archaeological|lake)\b", re.I)
TOWN = re.compile(r"\b(city|town|village|municipality|commune|comune|settlement|port|capital|seat|locality)\b", re.I)
GENERIC = re.compile(r"\b(port|porto|puerto|harbou?r|bay|road|roads|island|islands|isle|river|cape|point)\b")


def norm(s):
    s = s.replace("œ", "oe").replace("Œ", "OE").replace("æ", "ae").replace("Æ", "AE").replace("ø", "o").replace("ß", "ss")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", re.sub(r"\bst\b", "saint", s)).strip()


def km(a, b, c, d):
    la1, lo1, la2, lo2 = map(math.radians, (a, b, c, d))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def names_of(p):
    """The names a port goes by in the book: (full names, names with the port word left off, bracketed names)."""
    full = []

    def add(to, n):
        n = n.strip(" .,")
        if len(norm(n)) >= 3 and norm(n) not in to:
            to.append(norm(n))
    head = p["port_name"]
    bare = re.sub(r"\([^)]*\)", " ", head)
    add(full, bare)
    for part in re.split(r",?\s+\bOr\b\s+|\s+\bAnd\b\s+|,\s+", bare):
        add(full, part)
    m = re.match(r"^(.+?),\s*(The|La|Le|El|Les)$", bare.strip(), re.I)      # "Helder, The"
    if m:
        add(full, m.group(2) + " " + m.group(1))
    for n in p["other_names"]:
        add(full, re.sub(r"\([^)]*\)", " ", n))
    short, bracket = [], []
    for n in full:
        k = re.sub(r"\s+", " ", GENERIC.sub(" ", n)).strip()
        if len(k) >= 4 and k not in full:
            add(short, k)
    for n in re.findall(r"\(([^)]*)\)", head):
        if norm(n) not in full:
            add(bracket, n)
    return full, short, bracket


def main():
    ports = [json.loads(l) for l in open(PORTS, encoding="utf-8")]
    ports = [p for p in ports if not p["see_also"]]
    located = [p for p in ports if p["lat"] is not None]
    cells = set()
    for p in located:
        for la in (p["lat"], -p["lat"]):
            for lo in (p["lon"], -p["lon"]):
                for i in (-1, 0, 1):
                    for j in (-1, 0, 1):
                        cells.add((math.floor(la) + i, math.floor(lo) + j))
    con = duckdb.connect()
    con.execute("create table cells(a integer, b integer)")
    con.executemany("insert into cells values (?, ?)", list(cells))
    rows = con.execute(
        f"select qid, label_en, description_en, labels, aliases, sitelinks, lat, lon from '{WD}' w "
        "join cells c on floor(w.lat) = c.a and floor(w.lon) = c.b "
        "where w.lat is not null and w.sitelinks >= 1 and (w.label_en is not null or w.labels is not null)").fetchall()
    grid = defaultdict(list)
    for qid, label, desc, labels, aliases, sl, lat, lon in rows:
        names = {label or ""}
        try:
            names |= set(json.loads(labels or "{}").values())
            for v in json.loads(aliases or "{}").values():
                names |= set(v)
        except ValueError:
            pass
        keys = {norm(n) for n in names if n and n.isascii() or n and norm(n)} - {""}
        grid[(math.floor(lat), math.floor(lon))].append(
            {"qid": qid, "label": label or next(iter(names)), "desc": desc or "", "sl": int(sl or 0),
             "lat": lat, "lon": lon, "keys": keys})
    vector, labels_of = defaultdict(list), {}
    if VECTOR.exists():
        for r in csv.DictReader((l for l in open(VECTOR, encoding="utf-8") if not l.startswith("#")), delimiter="\t"):
            vector[r["urquhart_id"]].append(r["qid"])
            labels_of[r["qid"]] = (r["label"], r["description"])
    by_qid = {}
    if vector:
        con.execute("create table want(qid varchar)")
        con.executemany("insert into want values (?)", [(q,) for q in labels_of])
        for qid, label, desc, sl, lat, lon in con.execute(
                f"select w.qid, label_en, description_en, sitelinks, lat, lon from '{WD}' w join want using (qid) "
                "where lat is not null").fetchall():
            by_qid[qid] = {"qid": qid, "label": label or labels_of[qid][0], "desc": desc or labels_of[qid][1],
                           "sl": int(sl or 0), "lat": lat, "lon": lon, "keys": set()}
    print("ports: %d (with a point: %d)   Wikidata entries near them: %d" % (len(ports), len(located), len(rows)), file=sys.stderr)

    def near(lat, lon, limit):
        out = []
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                for e in grid.get((math.floor(lat) + i, math.floor(lon) + j), ()):
                    d = km(lat, lon, e["lat"], e["lon"])
                    if d <= limit:
                        out.append((d, e))
        return out

    def link(p, lat, lon):
        full, short, bracket = names_of(p)
        pool = [(d, e) for d, e in near(lat, lon, NAME_KM) if not NOT_A_PLACE.search(e["desc"])]
        # Of several entries with the name, one within 15 km is taken before a farther one, then most sitelinks.
        pick = lambda hits: sorted(hits, key=lambda x: (x[0] > SIMILAR_KM, -x[1]["sl"], x[0]))[0]
        exact = [(d, e, k) for d, e in pool for k in full if k in e["keys"]]
        hits = [h for h in exact if h[0] <= SIMILAR_KM]
        if hits:
            d, e, k = pick(hits)
            return e, d, "name_and_within_%d_km" % NAME_KM, k
        close = [(d, e) for d, e in pool if d <= SIMILAR_KM]
        hits = [(d, e, k) for d, e in close for k in short if k in e["keys"] and e["sl"] >= 3]
        if hits:
            d, e, k = pick(hits)
            return e, d, "name_without_port_word_and_within_%d_km" % SIMILAR_KM, k
        hits = [(d, e, ek) for d, e in close if d <= 10 and e["sl"] >= 3 for k in full for ek in e["keys"]
                if len(k) >= 5 and ek.startswith(k + " ") and TOWN.search(e["desc"])]
        if hits:
            d, e, k = pick(hits)
            return e, d, "name_begins_entry_name_and_within_10_km", k
        hits = [(d, e, k) for d, e in close for k in bracket if k in e["keys"] and e["sl"] >= 3
                and TOWN.search(e["desc"]) and not re.search(r"\b(island|country|state)\b", e["desc"], re.I)]
        if hits:
            d, e, k = pick(hits)
            return e, d, "bracketed_name_and_within_%d_km" % SIMILAR_KM, k
        best = None
        for d, e in close:
            if e["sl"] < 3:
                continue
            for k in full:
                for ek in e["keys"]:
                    if abs(len(k) - len(ek)) > 3 or k[0] != ek[0]:
                        continue
                    r = difflib.SequenceMatcher(None, k, ek).ratio()
                    if r >= SIMILAR and (best is None or (r, e["sl"]) > (best[0], best[1]["sl"])):
                        best = (r, e, d, ek)
        if best:
            return best[1], best[2], "similar_name_and_within_%d_km" % SIMILAR_KM, best[3]
        if exact:                             # the name, but 15 to 40 km off: taken only when nothing nearer fits
            d, e, k = pick(exact)
            return e, d, "name_and_within_%d_km" % NAME_KM, k
        # Last, the entries the Wikidata vector search returned for the port's name and country, if one of
        # the first ten lies within 20 km of the printed point.
        # A town or port among them is taken before a bay or cape; rivers, mountains, wrecks and hotels
        # that happen to lie near are never taken.
        found = []
        for rank, qid in enumerate(vector.get(p["urquhart_id"], [])[:10]):
            e = by_qid.get(qid)
            if e and not NOT_A_PLACE.search(e["desc"] + " " + e["label"]) and not NOT_A_PORT_SITE.search(e["desc"]):
                d = km(lat, lon, e["lat"], e["lon"])
                if d <= VECTOR_KM:
                    found.append((not TOWN.search(e["desc"]), rank, d, e))
        if found:
            _, rank, d, e = min(found, key=lambda f: f[:2])
            return e, d, "vector_search_and_within_%d_km" % VECTOR_KM, "search result %d" % (rank + 1)
        return None, None, "", ""

    out, stats = [], Counter()
    for p in ports:
        e = d = None
        basis = matched = hint = ""
        if p["lat"] is None:
            basis = "not_linked"
            why = "the book prints no position" if p["coord_status"] == "none" else "printed position not readable"
            hint = " ; ".join("%s %s (%s)" % (q, labels_of[q][0], labels_of[q][1][:50])
                              for q in vector.get(p["urquhart_id"], [])[:3])
        else:
            e, d, basis, matched = link(p, p["lat"], p["lon"])
            if not e and p["coord_status"] == "suspect":
                for la, lo in ((p["lat"], -p["lon"]), (-p["lat"], p["lon"])):
                    e, d, basis, matched = link(p, la, lo)
                    if e:
                        basis += "_hemisphere_corrected"
                        break
            why = ""
            if not e:
                basis, why = "not_linked", "no entry of that name near the printed point"
                towns = [(dd, x) for dd, x in near(p["lat"], p["lon"], 10) if x["sl"] >= 5 and SETTLEMENT.search(x["desc"])]
                if towns:
                    dd, x = sorted(towns, key=lambda t: (-t[1]["sl"], t[0]))[0]
                    hint = "%s %s (%s), %.0f km" % (x["qid"], x["label"], x["desc"][:60], dd)
        stats[basis] += 1
        out.append({
            "urquhart_id": p["urquhart_id"], "port_name": p["port_name"], "other_names": " | ".join(p["other_names"]),
            "country": p["country"], "section": p["section"], "printed_page": p["printed_page"],
            "lat": "" if p["lat"] is None else p["lat"], "lon": "" if p["lon"] is None else p["lon"],
            "coord_status": p["coord_status"],
            "wikidata_qid": e["qid"] if e else "", "wd_label": e["label"] if e else "",
            "wd_description": e["desc"] if e else "", "wd_sitelinks": e["sl"] if e else "",
            "wd_lat": round(e["lat"], 4) if e else "", "wd_lon": round(e["lon"], 4) if e else "",
            "link_basis": basis, "matched_name": matched, "km_from_printed_point": "%.0f" % d if e else "",
            "why_unlinked": why, "candidates_not_links": hint,
        })
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        f.write("# Urquhart (1910) ports linked to Wikidata by name and printed position together; machine-made, not reviewed.\n")
        w = csv.DictWriter(f, fieldnames=list(out[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    for k, n in stats.most_common():
        print("  %-48s %d" % (k, n))
    print("  why unlinked:", dict(Counter(r["why_unlinked"] for r in out if r["why_unlinked"])))
    print("wrote", OUT)


if __name__ == "__main__":
    main()
