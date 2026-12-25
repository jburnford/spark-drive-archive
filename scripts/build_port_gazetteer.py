#!/usr/bin/env python3
"""Build the port gazetteer: ports named in two port-level sources, with coordinates and Wikidata links.

Sources (sibling repositories, read-only):
  timber-data  ($OE_TTJ_ROOT)     ports of the Timber Trades Journal import lists, 1874-1900: origin ports and
                                  British and Irish arrival ports, geocoded in that project.
  CLIWOC_work  ($OE_CLIWOC_ROOT)  ports named as the start or end of a voyage in ship logbooks, chiefly 1750-1850
                                  (CLIWOC 2.1). Used as dated evidence that a port was in use: the first and last
                                  year a logbook names it, in how many years, and under which flags. Its coordinates
                                  come from ships' positions and can be far from the port, so they are never
                                  published as the port's point; they serve only to tell apart places of one name:
                                  when choosing a Wikidata entry, and when a timber port has the same name. A
                                  logbook name joins the timber port of that name only if their points lie within
                                  500 km (the logbooks' St Thomas is in the Virgin Islands, the timber lists' in
                                  Quebec); a join where either has no point is kept and listed in the review queue.

  Enslaved.org ($OE_ENSLAVED_ROOT) places it types as ports, with the number and the first and last year of the
                                  voyages, embarkations and disembarkations it records there (1590s-1860s), read
                                  from ports/enslaved_org_ports.tsv (scripts/extract_enslaved_ports.py). Its points
                                  are deliberate geocodes of the port, so they are used like the timber project's.
  Canadian trade tables           the customs ports of Ontario and Quebec named in the hand-transcribed Canadian
                                  trade tables, 1763-1883 (places_grounding.jsonl), with the years they appear.
                                  They are ports of entry, so some are inland or border posts, not harbours.
                                  The Wikidata link made for that data is kept.

  Urquhart (1910)                 the ports described in Urquhart's "Dues and Charges on Shipping in Foreign and
                                  Colonial Ports" (14th edition, 1910), read from ports/urquhart_1910_ports.tsv and
                                  ports/urquhart_1910_wikidata_links.tsv (scripts/extract_urquhart_ports.py,
                                  scripts/ground_urquhart_ports.py). The book prints a position for most ports, and
                                  the link made from that position is kept, with its basis. An entry joins a port
                                  already here when one of its names is that port's name and the two lie within
                                  500 km; two entries of the book are never joined to each other. A port with no
                                  point of its own is placed, for this test, by its curated link if it has one.
                                  Where the book or the port has no point the join is by name alone: it is kept
                                  only when the book uses the name once, and listed in the review queue.

  Lloyd's Register 1889-90        the ports of registry printed in Lloyd's Register of British and Foreign Shipping,
                                  1889-90, read from ports/lloyds_1889_90_ports.tsv, with the number of ships
                                  registered at each. The register prints no positions: see load_lloyds.

  Lloyd's Register 1830-1900      PROVISIONAL. The places named in the ship entries of 81 volumes (port belonging
                                  to, destined voyage, where built), read from ports/lloyds_register_places.tsv
                                  (scripts/lloyds_places_all.py, with the hand decisions of
                                  ports/curated_lloyds_places.tsv): see load_lloyds_all.

Output: ports/port_gazetteer.tsv, ports/port_review_queue.tsv, ports/PORT_GAZETTEER_REPORT.md, and
ports/port_name_variants.tsv: one row for each spelling of a port's name in each source, with how often the
source writes it and in which years (`years_are` = attested when the years are those the spelling is found in,
source_span when only the period the source covers is known).

Linking to Wikidata is by rule, against the local snapshot, never from memory:
  * the port's name equals the entry's English label or an alias (letters and digits only, case ignored), and
  * the entry lies within a set distance of the source's own point (40 km for the timber ports, 300 km for the
    logbook ports, whose points are rough), and
  * of several such entries the one with most sitelinks is taken.
A timber port whose name matches no entry (period spellings: Christiania, Sundswall) takes the settlement with
most sitelinks within 3 km of its point, marked `settlement_at_the_point` so the weaker basis shows.
A name is never linked by name alone: a logbook name with no point of its own stays unlinked unless curated
(a trial of name-only linking put "Havre" in Montana and "Acara" in Georgia). Everything unlinked goes to the
review queue, as does every join of two sources made by name alone.
curated_port_links.tsv overrides the rule for a name: a chosen entry, or `none` to refuse any link. A row may
instead name one entry of Urquhart (1910) by its identifier (urquhart1910:basse_terre_saint_kitts): that entry
is then its own port, joined to no other, with the link given. A curated QID with fewer than 4 sitelinks (an
anchorage, a small landing place) is read for that row only, never as a candidate for the name rules.
curated_port_merges.tsv names ports that are the same place as another (another spelling, a part of the port, a
voyage string): each keeps its id and row and gets `same_place_as`, the id of the port it is folded into.
"""
import csv
import json
import math
import os
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "ports"
TTJ_ROOT = Path(os.environ.get("OE_TTJ_ROOT", "/home/jic823/Documents/timber-data"))
CLIWOC_ROOT = Path(os.environ.get("OE_CLIWOC_ROOT", "/home/jic823/Documents/CLIWOC_work"))
WD_SLIM_GLOB = os.environ.get("OE_WD_SLIM_GLOB", "/mnt/data/jic823/wikidata/20261109/slim/*.parquet")
TTJ_KM, CLIWOC_KM, AT_POINT_KM = 40.0, 300.0, 3.0
SETTLEMENT = re.compile(r"\b(city|town|village|municipality|commune|port|capital|locality|settlement|borough|urban area)\b", re.I)
CLIWOC_MIN_MENTIONS = 20
SAME_NAME_KM = 500.0     # two sources' points for one name further apart than this are two ports
# the tail a key takes when its name is already the key of another place; the name itself is what is matched
KEPT_APART = re.compile(r" (cliwoc logbooks|enslaved org \S+|urquhart 1910 .+|lloyds 1889 \S+|lloyds 1830s \S+|lloyds 1830 1900 \S+)$")
# Words in the logbook port column that are not ports
THIN_EVENTS = 2           # an Enslaved.org-only port with no more shipping events than this is marked thin_evidence
NOT_A_PORT = re.compile(r"\b(cruis|coastal|fishing grounds|at sea|unknown|convoy|patrol|station)\w*", re.I)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", s)).strip()


def km(a, b, c, d):
    p1, p2 = math.radians(a), math.radians(c)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(d - b) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(h))


def attest(p, name, source, n, first=None, last=None, dated="source_span", unit="", form="as_recorded"):
    """Record that a source writes this port's name this way: how often, and in which years. `dated` says whether
    the years are those in which the name itself is found (`attested`) or only the span the source covers."""
    a = p["attested"].setdefault((name, source), {"n": 0, "first": None, "last": None, "dated": dated, "unit": unit, "form": form})
    a["n"] += n
    for k, f, y in (("first", min, first), ("last", max, last)):
        if y is not None:
            a[k] = y if a[k] is None else f(a[k], y)
    if dated == "attested":
        a["dated"] = dated


def load_sources():
    ports = {}

    def get(key, name):
        return ports.setdefault(key, {"key": key, "names": defaultdict(int), "attested": {}, "also": {}, "lloyds": None, "lloyds30": None, "lloydsall": None, "name": name, "ttj": None, "cliwoc": None, "enslaved": None, "canada": None, "urquhart": None,
                                      "unchecked": []})   # joins made by name alone, with no point to check them by

    graph = json.loads((TTJ_ROOT / "kg" / "timber_kg.json").read_text(encoding="utf-8"))
    for n in graph["nodes"]:
        if n["type"] != "Port":
            continue
        label = n["label"].strip()
        p = get(norm(label), label)
        p["names"][label] += n["shipments_out"] + n["shipments_in"]
        attest(p, label, "timber_trades_journal", n["shipments_out"] + n["shipments_in"], 1874, 1900, unit="shipments")
        t = p["ttj"] or {"out": 0, "in": 0, "lat": None, "lon": None}
        t["out"] += n["shipments_out"]
        t["in"] += n["shipments_in"]
        if n.get("lat") is not None and t["lat"] is None:
            t["lat"], t["lon"] = float(n["lat"]), float(n["lon"])
        p["ttj"] = t
    with open(CLIWOC_ROOT / "all_ports_geocoded.csv", encoding="utf-8", newline="") as fh:
        logbook = [r for r in csv.DictReader(fh) if int(float(r["total_mentions"] or 0)) >= CLIWOC_MIN_MENTIONS
                   and norm(r["port_name"]) and not NOT_A_PORT.search(r["port_name"].strip())]
    # A logbook name joins the timber port of that name only when their points lie within SAME_NAME_KM (the
    # logbooks' St Thomas in the Virgin Islands is not the timber lists' St Thomas in Quebec). Where either has
    # no point the join is by name alone: it is kept, and listed in the review queue to be checked.
    first_point = {}
    for r in logbook:
        if r["latitude"] and r["longitude"]:
            first_point.setdefault(norm(r["port_name"]), (float(r["latitude"]), float(r["longitude"])))
    cliwoc_key = {}   # name key -> key of the port the logbooks' name went to
    for k in dict.fromkeys(norm(r["port_name"]) for r in logbook):
        t = ports[k]["ttj"] if k in ports else None
        here, there = first_point.get(k), ((t["lat"], t["lon"]) if t and t["lat"] is not None else None)
        cliwoc_key[k] = f"{k} cliwoc logbooks" if t and here and there and km(*here, *there) > SAME_NAME_KM else k
        if t and not (here and there):
            ports[k]["unchecked"].append("the logbooks' port joined the timber port by name alone: " +
                                         ("neither has a point" if not (here or there) else
                                          "the logbooks give no point" if there else "the timber port has no point"))
    for r in logbook:
        label, mentions = r["port_name"].strip(), int(float(r["total_mentions"] or 0))
        p = get(cliwoc_key[norm(label)], label.title())
        p["names"][label] += mentions
        attest(p, label, "cliwoc_logbooks", mentions, unit="logbook days")
        c = p["cliwoc"] or {"mentions": 0, "lat": None, "lon": None}
        c["mentions"] += mentions
        if r["latitude"] and r["longitude"] and c["lat"] is None:
            c["lat"], c["lon"] = float(r["latitude"]), float(r["longitude"])
        p["cliwoc"] = c
    # Enslaved.org: ports of the slave trade with the dates of the voyages recorded at them (extract_enslaved_ports.py).
    ens = OUT / "enslaved_org_ports.tsv"
    if ens.exists():
        with open(ens, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter="\t"):
                key = norm(r["name"])
                if not key or "Port" not in r["place_types"].split(" | "):
                    continue
                # A name another source uses for a place far away is a different port: keep the two apart.
                other = ports.get(key)
                o = other and ((other["ttj"] if other["ttj"] and other["ttj"]["lat"] is not None else None) or
                               (other["cliwoc"] if other["cliwoc"] and other["cliwoc"]["lat"] is not None else None))
                if o and r["lat"] and km(o["lat"], o["lon"], float(r["lat"]), float(r["lon"])) > SAME_NAME_KM:
                    key = f"{key} enslaved org {r['enslaved_org_id'].lower()}"
                p = get(key, r["name"])
                n = int(r["shipping_events"] or 0)
                p["names"][r["name"]] += n
                attest(p, r["name"], "enslaved_org", n, int(r["first_year"]) if r["first_year"] else None,
                       int(r["last_year"]) if r["last_year"] else None, "attested" if r["first_year"] else "source_span", "shipping events")
                e = p["enslaved"] or {"ids": [], "events": 0, "first": None, "last": None, "lat": None, "lon": None}
                e["ids"].append(r["enslaved_org_id"])
                e["events"] += n
                for k, f in (("first", min), ("last", max)):
                    y = int(r[k + "_year"]) if r[k + "_year"] else None
                    e[k] = y if e[k] is None else f(e[k], y) if y is not None else e[k]
                if r["lat"] and e["lat"] is None:
                    e["lat"], e["lon"] = float(r["lat"]), float(r["lon"])
                p["enslaved"] = e
    # Canadian customs ports of the hand-transcribed trade tables, already linked there (places_grounding.jsonl).
    con = duckdb.connect()
    canada = []
    with open(ROOT / "human_trade" / "layer1_human" / "grounding" / "places_grounding.jsonl", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("province") and d.get("status") != "aggregate_category" and not d["name_as_printed"].startswith("Other "):
                canada.append(d)
    qids = sorted({d["qid"] for d in canada if d.get("qid")})
    wd = {q: {"qid": q, "label": l, "desc": de or "", "sitelinks": int(sl or 0), "lat": la, "lon": lo}
          for q, l, de, sl, la, lo in con.execute(
              f"SELECT qid, label_en, description_en, sitelinks, lat, lon FROM '{WD_SLIM_GLOB}' "
              f"WHERE qid IN ({','.join(repr(q) for q in qids)})").fetchall()} if qids else {}
    for d in canada:
        name = d["name_as_printed"]
        bare = norm(name[:-len(d["province"])])
        e = wd.get(d.get("qid"))
        # the same port under its bare name in another source (Quebec, Montreal), if that source puts it nearby
        other = ports.get(bare)
        o = other and next((x for x in (other["ttj"], other["enslaved"], other["cliwoc"]) if x and x["lat"] is not None), None)
        same = o and e and e["lat"] is not None and km(o["lat"], o["lon"], e["lat"], e["lon"]) <= TTJ_KM
        p = get(bare if same else norm(name), name)
        p["names"][name] += d["total_rows"]
        attest(p, name, "canadian_trade_tables", d["total_rows"], d["year_span"][0], d["year_span"][1], "attested", "table rows")
        c = p["canada"] or {"rows": 0, "first": d["year_span"][0], "last": d["year_span"][1], "entry": None}
        c["rows"] += d["total_rows"]
        c["first"], c["last"] = min(c["first"], d["year_span"][0]), max(c["last"], d["year_span"][1])
        if e and e["lat"] is not None:
            c["entry"] = e
        p["canada"] = c
    load_urquhart(ports, get)
    load_lloyds(ports, get)
    load_lloyds_1830s(ports, get)
    load_lloyds_all(ports, get)
    # Dated attestation: every logbook day carries its voyage's two end ports and a year.
    con = duckdb.connect()
    q = f"""select port, Year, Nationality, count(*) from (
              select VoyageFrom as port, Year, Nationality from read_parquet('{CLIWOC_ROOT / "cleaned" / "cliwoc_cleaned.parquet"}')
              union all
              select VoyageTo, Year, Nationality from read_parquet('{CLIWOC_ROOT / "cleaned" / "cliwoc_cleaned.parquet"}'))
            where port is not null and Year is not null group by all"""
    for label, year, nation, _n in con.execute(q).fetchall():
        p = ports.get(cliwoc_key.get(norm(label), ""))
        if p and p["cliwoc"]:
            p["cliwoc"].setdefault("years", set()).add(int(year))
            if (label.strip(), "cliwoc_logbooks") in p["attested"]:   # the years this spelling itself is written
                attest(p, label.strip(), "cliwoc_logbooks", 0, int(year), int(year), "attested")
            if nation:
                p["cliwoc"].setdefault("nations", set()).add(nation.strip().title())
    return ports


def load_urquhart(ports, get):
    """Add the ports of Urquhart (1910), each with the link and point made for it from its printed position."""
    src, links = OUT / "urquhart_1910_ports.tsv", OUT / "urquhart_1910_wikidata_links.tsv"
    if not (src.exists() and links.exists()):
        return
    with open(links, encoding="utf-8", newline="") as fh:
        link_of = {r["urquhart_id"]: r for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")}
    with open(src, encoding="utf-8", newline="") as fh:
        book = [r for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t") if r["urquhart_id"] in link_of]
    uses = defaultdict(int)
    for r in book:
        uses[norm(r["port_name"])] += 1
    # A port with no point of its own may still have a hand-checked link (the logbooks' Rio is Rio de Janeiro):
    # that entry's point then stands for it. An entry of the book curated by its identifier is its own port.
    curated = load_curated()
    qids = sorted({c["qid"] for c in curated.values() if c["qid"] != "none"})
    curated_point = {q: (la, lo) for q, la, lo in duckdb.connect().execute(
        f"SELECT qid, lat, lon FROM '{WD_SLIM_GLOB}' WHERE lat IS NOT NULL AND qid IN ({','.join(repr(q) for q in qids)})").fetchall()} if qids else {}

    def point_of(p):
        for x in (p["ttj"], p["enslaved"], p["urquhart"], p["cliwoc"]):
            if x and x.get("lat") is not None:
                return x["lat"], x["lon"]
        e = p["canada"] and p["canada"]["entry"]
        c = curated.get(p["key"])
        return (e["lat"], e["lon"]) if e else curated_point.get(c["qid"]) if c else None

    for r in book:
        l = link_of[r["urquhart_id"]]
        entry = {"qid": l["wikidata_qid"], "label": l["wd_label"], "desc": l["wd_description"],
                 "sitelinks": int(l["wd_sitelinks"] or 0), "lat": float(l["wd_lat"]), "lon": float(l["wd_lon"])} if l["wikidata_qid"] else None
        printed = (float(r["lat"]), float(r["lon"])) if r["coord_status"] == "read" and r["lat"] else None
        here = printed or ((entry["lat"], entry["lon"]) if entry else None)
        names = [r["port_name"]] + [n.strip() for n in r["other_names"].split("|") if n.strip()]
        key, unchecked = None, ""
        for n in names if r["urquhart_id"] not in curated else []:
            other = ports.get(norm(n))
            if not other or other["urquhart"]:
                continue
            there = point_of(other)
            if here and there:
                if km(*here, *there) <= SAME_NAME_KM:
                    key = norm(n)
                    break
            elif uses[norm(names[0])] == 1:
                # by name alone: kept, and listed in the review queue to be checked
                key, unchecked = norm(n), (f"Urquhart's {r['port_name']} ({r['country']}, p. {r['printed_page']}) joined by name alone: "
                                           + ("the book gives no position" if there else "the port it joined has no point"))
                break
        if key is None:
            key = norm(names[0])
            if not key:
                continue
            if key in ports:   # the name is taken by another place, or by another entry of the book
                key = f"{key} urquhart 1910 {norm(r['urquhart_id'].split(':', 1)[1])}"
        p = get(key, names[0])
        if unchecked:
            p["unchecked"].append(unchecked)
        for n in names:
            p["names"][n] += 1
            attest(p, n, "urquhart_1910", 1, 1910, 1910, "attested", "entries")
        p["urquhart"] = {"id": r["urquhart_id"], "country": r["country"], "page": r["printed_page"],
                         "lat": printed[0] if printed else None, "lon": printed[1] if printed else None,
                         "entry": entry, "basis": l["link_basis"], "km": l["km_from_printed_point"]}


def load_lloyds(ports, get):
    """Add the ports of registry of Lloyd's Register 1889-90 (ports/lloyds_1889_90_ports.tsv).

    The register prints a name and no position, so its links were made on the name with the flag of the ships
    or the region printed after the name, and checked by hand for the largest; they are weaker than a link by
    name and position and are marked `lloyds_...`. A printed name linked to a port already here adds its
    spelling and its ships to that port and never changes that port's link, point or name. A printed name
    linked to a Wikidata entry no port here has becomes a new port with that entry. Unlinked names stay in the
    Lloyd's table and are not ports here yet.
    """
    src = OUT / "lloyds_1889_90_ports.tsv"
    if not src.exists():
        return
    by_id = {"oep:port_" + k.replace(" ", "_"): p for k, p in ports.items()}
    with open(src, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t") if r["linked_name"]]
    new = defaultdict(list)
    for r in rows:
        p = by_id.get(r["gazetteer_port_id"])
        if p is None and not r["wikidata_qid"]:
            raise SystemExit(f"lloyds_1889_90_ports.tsv: {r['port_as_printed']!r} names a port that is not in the gazetteer (stale?): {r['gazetteer_port_id']}")
        if p is None:
            new[r["wikidata_qid"]].append(r)
            continue
        p["lloyds"] = p["lloyds"] or {"ships": 0, "entry": None, "basis": ""}
        p["lloyds"]["ships"] += int(r["ships"])
        p["also"][r["port_as_printed"]] = r["name_form"]
        attest(p, r["port_as_printed"], "lloyds_register_1889_90", int(r["ships"]), 1889, 1890, "attested", "ships registered", r["name_form"])
    for qid, rs in sorted(new.items()):
        rs.sort(key=lambda r: (r["name_form"] != "as_printed", -int(r["ships"]), r["port_as_printed"]))
        best = rs[0]
        name = best["port_as_printed"] if best["name_form"] == "as_printed" else best["linked_name"]
        key = norm(name)
        if not key or key in ports:
            key = f"{norm(best['linked_name']) or key} lloyds 1889 {qid.lower()}"
        p = get(key, name)
        p["names"][name] += sum(int(r["ships"]) for r in rs)
        basis = sorted({("lloyds_curated" if r["link_basis"] == "curated" else "lloyds_" + r["link_basis"].replace("wikidata_", "")) for r in rs
                        if not r["link_basis"].startswith("shortening")} or {"lloyds_name_and_flag_country"})[0]
        p["lloyds"] = {"ships": sum(int(r["ships"]) for r in rs), "basis": basis,
                       "entry": {"qid": qid, "label": best["linked_name"], "desc": best["wd_description"], "sitelinks": 0,
                                 "lat": float(best["lat"]), "lon": float(best["lon"])} if best["lat"] else None}
        for r in rs:
            p["also"][r["port_as_printed"]] = r["name_form"]
            attest(p, r["port_as_printed"], "lloyds_register_1889_90", int(r["ships"]), 1889, 1890, "attested", "ships registered", r["name_form"])


def load_lloyds_1830s(ports, get):
    """Add the places named in the Lloyd's Registers of 1830, 1833, 1834 and 1838 (ports/lloyds_1830s_ports.tsv).

    PROVISIONAL: one machine reading of four volumes. The registers name a place as the port a ship belongs to,
    as its destined voyage, and as where it was built, mostly in contracted form (Sndrlnd, Liverp'l), and print
    no positions. Only forms linked by an exact name, a plain contraction or a curated decision are in the table.
    A form linked to a port already here adds its counts and its spelling to that port and never changes that
    port's link, point or name. A curated port no source here had named becomes a new port with the Wikidata
    entry the table gives, marked `lloyds_1830s_curated`.
    A form listed in curated_lloyds_1830s_withdrawn.tsv is left out: the 1830-1900 table, which reads the same
    volumes among 81, links it to another place (Grmth is Garmouth, not Greymouth).
    """
    src = OUT / "lloyds_1830s_ports.tsv"
    if not src.exists():
        return
    by_id = {"oep:port_" + k.replace(" ", "_"): p for k, p in ports.items()}
    withdrawn = {}
    if (OUT / "curated_lloyds_1830s_withdrawn.tsv").exists():
        with open(OUT / "curated_lloyds_1830s_withdrawn.tsv", encoding="utf-8", newline="") as fh:
            withdrawn = {r["place_as_printed"]: r["linked_in_1830s_table"] for r in csv.DictReader(fh, delimiter="\t")}
    with open(src, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")
                if r["link_basis"] in ("exact", "vowels_dropped", "apostrophe", "cut_short", "curated_port", "curated_new_port")]

    def add(p, r):
        d = p["lloyds30"] = p["lloyds30"] or {"home": 0, "dest": 0, "built": 0, "entry": None}
        d["home"] += int(r["home_port_entries"]); d["dest"] += int(r["destination_entries"]); d["built"] += int(r["built_entries"])
        form = "as_printed" if r["link_basis"] == "exact" else "contraction"
        p["also"][r["place_as_printed"]] = form
        attest(p, r["place_as_printed"], "lloyds_register_1830s", int(r["home_port_entries"]) + int(r["destination_entries"]) + int(r["built_entries"]),
               int(r["volumes"].split()[0]), int(r["volumes"].split()[-1]), "attested", "ship entries", form)

    new = defaultdict(list)
    for r in rows:
        if r["link_basis"] == "curated_new_port":
            new[r["wikidata_qid"]].append(r)
            continue
        p = by_id.get(r["gazetteer_port_id"])
        if p is None:
            raise SystemExit(f"lloyds_1830s_ports.tsv: {r['place_as_printed']!r} names a port that is not in the gazetteer (stale?): {r['gazetteer_port_id']}")
        if withdrawn.get(r["place_as_printed"]) == r["gazetteer_port_id"]:
            continue
        add(p, r)
    for qid, rs in sorted(new.items()):
        best = rs[0]
        name, key = best["linked_name"], norm(best["linked_name"])
        if not key or key in ports:
            key = f"{key} lloyds 1830s {qid.lower()}"
        p = get(key, name)
        for r in rs:
            add(p, r)
        p["names"][name] += 1
        p["lloyds30"]["entry"] = {"qid": qid, "label": best["linked_name"], "desc": best["wd_description"], "sitelinks": 0,
                                  "lat": float(best["lat"]), "lon": float(best["lon"])}


LETTERS = str.maketrans({"ø": "o", "Ø": "O", "æ": "ae", "Æ": "Ae", "ß": "ss", "ð": "d", "þ": "th", "ł": "l", "đ": "d"})
LLOYDS_ALL_BASES = re.compile(r"(exact|apostrophe|cut_short|vowels_dropped)(_without_region|_ocr_digit)?|curated_port|curated_place_in_port|curated_place|earlier_lloyds|place_with_builder")


def load_lloyds_all(ports, get):
    """Add the places named in the ship entries of Lloyd's Register, 81 volumes 1830-1900 (ports/lloyds_register_places.tsv).

    PROVISIONAL: one machine reading (Chandra OCR) of the volumes. As for the 1830s table, only forms linked by a
    rule (an exact name, a plain contraction), an earlier Lloyd's decision, a place printed with its builder, or a
    hand decision are taken; a form linked only by the same ships' other entries is left in the table. A form
    linked to a port already here adds its counts and spelling and never changes that port's link, point or name.
    A place no source here had named, decided by hand (curated_place), becomes a new port with the Wikidata entry
    and point the table gives, marked `lloyds_curated_place`. Regions, countries and seas are not ports and stay
    in the table.
    """
    src = OUT / "lloyds_register_places.tsv"
    if not src.exists():
        return
    with open(src, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter="\t") if LLOYDS_ALL_BASES.fullmatch(r["link_basis"])]
    col = {"port_belonging_to": "home", "destined_voyage": "dest", "built_where": "built"}

    def add(p, r):
        d = p["lloydsall"] = p["lloydsall"] or {"home": 0, "dest": 0, "built": 0, "entry": None}
        d[col[r["role"]]] += int(r["entries"])
        form = "as_printed" if r["link_basis"] == "exact" else "contraction"
        p["also"][r["place_as_printed"]] = form
        attest(p, r["place_as_printed"], "lloyds_register_1830_1900", int(r["entries"]), int(r["first_year"]), int(r["last_year"]),
               "attested", "ship entries", form)

    # the places decided by hand become ports first, so that rule links to them (Grmth -> Garmouth) find them
    new = defaultdict(list)
    for r in rows:
        if r["link_basis"] == "curated_place" and re.fullmatch(r"Q[1-9][0-9]*", r["wikidata_qid"]) and r["lat"]:
            new[r["wikidata_qid"]].append(r)
    made = {}
    for qid, rs in sorted(new.items()):
        best = rs[0]
        name = best["linked_name"]
        key = norm(name.translate(LETTERS))           # Thurø -> thuro, not thur: the key is the port's permanent id
        if not key or key in ports:
            key = f"{key} lloyds 1830 1900 {qid.lower()}"
        p = get(key, name)
        p["names"][name] += 1
        p["lloydsall"] = {"home": 0, "dest": 0, "built": 0,
                          "entry": {"qid": qid, "label": name, "desc": best["wd_description"], "sitelinks": 0,
                                    "lat": float(best["lat"]), "lon": float(best["lon"])}}
        made[qid] = p
    by_id = {"oep:port_" + k.replace(" ", "_"): p for k, p in ports.items()}
    for r in rows:
        if r["link_basis"] == "curated_place":
            if r["wikidata_qid"] in made:
                add(made[r["wikidata_qid"]], r)
            continue                                      # decided by hand, but no Wikidata entry found: not a port yet
        p = by_id.get(r["gazetteer_port_id"])
        if p is None:
            raise SystemExit(f"lloyds_register_places.tsv: {r['place_as_printed']!r} names a port that is not in the gazetteer (stale?): {r['gazetteer_port_id']}")
        add(p, r)


def load_curated():
    path, out = OUT / "curated_port_links.tsv", {}
    if not path.exists():
        return out
    with open(path, encoding="utf-8") as fh:
        for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"):
            r = {k: (v or "").strip() for k, v in r.items()}
            # a row may name an entry of Urquhart (1910) by its identifier: that entry is then its own port
            key = r["port_name"] if r["port_name"].startswith("urquhart1910:") else norm(r["port_name"])
            if key in out or not r["rationale"] or not (r["qid"] == "none" or re.fullmatch(r"Q[1-9][0-9]*", r["qid"])):
                raise SystemExit(f"curated_port_links.tsv: bad, repeated or unexplained row for {r['port_name']!r}")
            r["_used"] = False
            out[key] = r
    return out


def apply_merges(rows):
    """curated_port_merges.tsv: a port that is the same place as another keeps its id and row, and names the
    port it is folded into (same_place_as). The kept port must itself be kept, and its link must be the one the
    merge row was made for."""
    path = OUT / "curated_port_merges.tsv"
    if not path.exists():
        return
    by_id = {r["port_id"]: r for r in rows}
    with open(path, encoding="utf-8", newline="") as fh:
        merges = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")]
    retired = {m["port_id"] for m in merges}
    if len(retired) != len(merges):
        raise SystemExit("curated_port_merges.tsv: a port is listed twice")
    for m in merges:
        r, k = by_id.get(m["port_id"]), by_id.get(m["same_place_as"])
        if not r or not k or not m["rationale"]:
            raise SystemExit(f"curated_port_merges.tsv: stale or unexplained row {m['port_id']} -> {m['same_place_as']}")
        if r["port_name"] != m["port_name"] or k["port_name"] != m["kept_port_name"]:
            raise SystemExit(f"curated_port_merges.tsv: names differ for {m['port_id']} -> {m['same_place_as']}")
        if m["same_place_as"] in retired or m["same_place_as"] == m["port_id"]:
            raise SystemExit(f"curated_port_merges.tsv: {m['port_id']} is folded into {m['same_place_as']}, which is itself folded")
        if k["wikidata_qid"] != m["wikidata_qid"]:      # the folded row's own link may differ (a weaker guess)
            raise SystemExit(f"curated_port_merges.tsv: {m['port_id']} -> {m['same_place_as']} was made for "
                             f"{m['wikidata_qid'] or 'no link'}, the kept port is linked to {k['wikidata_qid'] or 'nothing'}")
        r["same_place_as"] = m["same_place_as"]


def snapshot_candidates(keys, curated_qids=frozenset()):
    """name key -> entries of the snapshot with coordinates whose English label or an alias has that key.

    Entries with fewer than 4 sitelinks are read only when a curated row names them, and are then used only for
    that row (by_qid), never as a candidate for the name rules."""
    con = duckdb.connect()
    rows = con.execute(
        f"SELECT qid, label_en, description_en, aliases, sitelinks, lat, lon FROM '{WD_SLIM_GLOB}' "
        "WHERE lat IS NOT NULL AND lon IS NOT NULL AND label_en IS NOT NULL AND (sitelinks >= 4 OR qid IN (SELECT unnest(?)))",
        [sorted(curated_qids)]).fetchall()
    by_key, by_qid, grid = defaultdict(list), {}, defaultdict(list)
    for qid, label, desc, aliases, sitelinks, lat, lon in rows:
        names = {norm(label)}
        if aliases:
            try:
                for vals in json.loads(aliases).values():
                    names.update(norm(v) for v in vals)
            except (ValueError, AttributeError):
                pass
        hit = names & keys
        entry = {"qid": qid, "label": label, "desc": desc or "", "sitelinks": int(sitelinks or 0), "lat": lat, "lon": lon}
        by_qid[qid] = entry
        if entry["sitelinks"] < 4:
            continue      # read only for a curated row
        if entry["sitelinks"] >= 10 and SETTLEMENT.search(entry["desc"]):
            grid[(round(lat * 4), round(lon * 4))].append(entry)  # quarter-degree cells
        for k in hit:
            by_key[k].append(entry)
    return by_key, by_qid, grid


def main():
    OUT.mkdir(exist_ok=True)
    ports = load_sources()
    curated = load_curated()
    cands, by_qid, grid = snapshot_candidates({KEPT_APART.sub("", k) for k in ports},
                                              {r["qid"] for r in curated.values() if r["qid"] != "none"})
    rows, queue, variants = [], [], []
    not_ports = {}
    if (OUT / "curated_not_ports.tsv").exists():
        with open(OUT / "curated_not_ports.tsv", encoding="utf-8", newline="") as fh:
            not_ports = {r["port_id"]: dict(r, _used=False) for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")}
    for key in sorted(ports):
        p = ports[key]
        t, c, en, ca, u, ll = p["ttj"], p["cliwoc"], p["enslaved"], p["canada"], p["urquhart"], p["lloyds"]
        l3, l4 = p["lloyds30"], p["lloydsall"]
        book_link = u and u["entry"] and not (t and t["lat"] is not None) and not (en and en["lat"] is not None)
        src_pt = (t["lat"], t["lon"], "timber_trades_journal", TTJ_KM) if t and t["lat"] is not None else \
                 (en["lat"], en["lon"], "enslaved_org", TTJ_KM) if en and en["lat"] is not None else \
                 (c["lat"], c["lon"], "cliwoc_logbooks", CLIWOC_KM) if c and c["lat"] is not None else None
        pool = sorted(cands.get(KEPT_APART.sub("", key), []), key=lambda e: (-e["sitelinks"], e["qid"]))
        link, basis, dist = None, "", ""
        cur = (u and curated.get(u["id"])) or curated.get(key)
        if cur:
            cur["_used"] = True
            if cur["qid"] != "none":
                link = by_qid.get(cur["qid"]) or (u["entry"] if u and u["entry"] and u["entry"]["qid"] == cur["qid"] else None)
                if not link or link["label"] != cur["wd_label"]:
                    raise SystemExit(f"curated_port_links.tsv: {cur['qid']} is {(link or {}).get('label')!r} in the "
                                     f"snapshot, the row for {cur['port_name']!r} says {cur['wd_label']!r}")
            basis = "curated" if link else "curated_no_link"
        elif book_link:
            # The book's printed position is closer than a logbook's, so the link made from it is taken first.
            link, basis, dist = u["entry"], u["basis"], u["km"]
        elif src_pt:
            near = [(km(src_pt[0], src_pt[1], e["lat"], e["lon"]), e) for e in pool]
            near = [(d, e) for d, e in near if d <= src_pt[3]]
            if not near and src_pt[2] == "enslaved_org" and c and c["lat"] is not None:
                src_pt = (c["lat"], c["lon"], "cliwoc_logbooks", CLIWOC_KM)
                near = [(d, e) for d, e in ((km(src_pt[0], src_pt[1], e["lat"], e["lon"]), e) for e in pool) if d <= src_pt[3]]
            if near:
                d, link = sorted(near, key=lambda x: (-x[1]["sitelinks"], x[0], x[1]["qid"]))[0]
                basis = f"name_and_within_{int(src_pt[3])}_km"
            elif src_pt[2] == "timber_trades_journal":
                gy, gx = round(src_pt[0] * 4), round(src_pt[1] * 4)
                close = [e for dy in (-1, 0, 1) for dx in (-1, 0, 1) for e in grid.get((gy + dy, gx + dx), [])
                         if km(src_pt[0], src_pt[1], e["lat"], e["lon"]) <= AT_POINT_KM]
                if close:
                    link = sorted(close, key=lambda e: (-e["sitelinks"], e["qid"]))[0]
                    basis = "settlement_at_the_point"
        if not link and not cur and ca and ca["entry"]:
            link, basis = ca["entry"], "layer1_trade_place"   # the link made for the hand-transcribed trade tables
        if not link and not cur and u and u["entry"]:
            link, basis, dist = u["entry"], u["basis"], u["km"]
        if not link and not cur and ll and ll["entry"]:
            link, basis = ll["entry"], ll["basis"]             # by name and flag or printed region: no position to check
        if not link and not cur and l3 and l3["entry"]:
            link, basis = l3["entry"], "lloyds_1830s_curated"  # a British port chosen by name from a contracted form: no position to check
        if not link and not cur and l4 and l4["entry"]:
            link, basis = l4["entry"], "lloyds_curated_place"  # chosen by hand from a printed form: no position to check
        if link and src_pt and not (u and link is u["entry"]):
            dist = f"{km(src_pt[0], src_pt[1], link['lat'], link['lon']):.0f}"
        # the point shown: the timber project's own, else the linked entry's. A logbook position is never shown.
        if t and t["lat"] is not None:
            lat, lon, coord = t["lat"], t["lon"], "timber_trades_journal"
        elif link:
            lat, lon, coord = link["lat"], link["lon"], "wikidata"
        elif en and en["lat"] is not None:
            lat, lon, coord = en["lat"], en["lon"], "enslaved_org"
        elif u and u["lat"] is not None:
            lat, lon, coord = u["lat"], u["lon"], "urquhart_1910"
        else:
            lat = lon = coord = ""
        name = max(p["names"].items(), key=lambda x: (x[1], x[0]))[0]
        name = name.title() if name.isupper() else name
        row = {
            "port_id": "oep:port_" + key.replace(" ", "_"), "port_name": name,
            "place_kind": "port",
            "lat": f"{lat:.4f}" if lat != "" else "", "lon": f"{lon:.4f}" if lon != "" else "", "coord_source": coord,
            "wikidata_qid": link["qid"] if link else "", "wd_label": link["label"] if link else "",
            "wd_description": link["desc"] if link else "", "link_basis": basis, "km_from_source_point": dist,
            "sources": " ".join(s for s, x in (("timber_trades_journal", t), ("cliwoc_logbooks", c), ("enslaved_org", en),
                                                    ("canadian_trade_tables", ca), ("urquhart_1910", u), ("lloyds_register_1889_90", ll),
                                                    ("lloyds_register_1830s", l3), ("lloyds_register_1830_1900", l4)) if x),
            "ttj_shipments_out": t["out"] if t else "", "ttj_shipments_in": t["in"] if t else "",
            "cliwoc_mentions": c["mentions"] if c else "",
            "cliwoc_first_year": min(c["years"]) if c and c.get("years") else "",
            "cliwoc_last_year": max(c["years"]) if c and c.get("years") else "",
            "cliwoc_years_attested": len(c["years"]) if c and c.get("years") else "",
            "cliwoc_flags": " ".join(sorted(c["nations"])) if c and c.get("nations") else "",
            "enslaved_org_id": " ".join(en["ids"]) if en else "",
            "enslaved_org_shipping_events": en["events"] if en else "",
            "enslaved_org_first_year": (en["first"] or "") if en else "",
            "enslaved_org_last_year": (en["last"] or "") if en else "",
            "canada_table_rows": ca["rows"] if ca else "",
            "canada_first_year": ca["first"] if ca else "",
            "canada_last_year": ca["last"] if ca else "",
            "urquhart_1910_id": u["id"] if u else "",
            "urquhart_1910_country": u["country"] if u else "",
            "urquhart_1910_page": u["page"] if u else "",
            "lloyds_1889_90_ships": ll["ships"] if ll else "",
            "lloyds_1830s_home_port_entries": l3["home"] if l3 else "",
            "lloyds_1830s_destination_entries": l3["dest"] if l3 else "",
            "lloyds_1830s_built_entries": l3["built"] if l3 else "",
            "lloyds_1830_1900_home_port_entries": l4["home"] if l4 else "",
            "lloyds_1830_1900_destination_entries": l4["dest"] if l4 else "",
            "lloyds_1830_1900_built_entries": l4["built"] if l4 else "",
            # known from Enslaved.org alone, and from no more than two of its shipping events: the record may be of
            # a ship's registration or owner at the place, not of a voyage from it
            "thin_evidence": f"only in Enslaved.org, {en['events']} shipping event{'' if en['events'] == 1 else 's'}"
                             if en and not (t or c or ca or u or ll or l3 or l4) and en["events"] <= THIN_EVENTS else "",
            "names_as_recorded": " | ".join(sorted({n for n, _ in p["attested"]})),   # a new Lloyd's port may be named by its linked entry, which no source prints
            "same_place_as": "",      # set from curated_port_merges.tsv below
        }
        if row["port_id"] in not_ports:
            np_ = not_ports[row["port_id"]]
            if np_["port_name"] != name:
                raise SystemExit(f"curated_not_ports.tsv: {row['port_id']} is {name!r}, the row says {np_['port_name']!r}")
            row["place_kind"], np_["_used"] = np_["place_kind"], True
        rows.append(row)
        for (nm, source), a in sorted(p["attested"].items()):
            variants.append({"port_id": row["port_id"], "port_name": name, "name_as_recorded": nm, "source": source,
                             "first_year": a["first"] or "", "last_year": a["last"] or "",
                             "years_are": a["dated"] if a["first"] else "", "occurrences": a["n"], "counted_in": a["unit"],
                             "name_form": a["form"]})
        weight = (t["out"] + t["in"] if t else 0) + (c["mentions"] if c else 0) + (en["events"] if en else 0) + (ca["rows"] if ca else 0) + (1 if u else 0) + (ll["ships"] if ll else 0) + (l3["home"] + l3["dest"] + l3["built"] if l3 else 0) + (l4["home"] + l4["dest"] + l4["built"] if l4 else 0)
        whys = [] if link else [("no entry of that name" if not pool else "an entry of that name exists but not near the source's point"
                                 if src_pt else "several entries of that name and no point to choose by")]
        for why in whys + p["unchecked"]:
            queue.append((weight, row["port_id"], name, row["sources"], row["lat"], row["lon"], row["wikidata_qid"], why,
                          "; ".join(f"{e['qid']} {e['label']} ({e['desc'][:40]})" for e in pool[:3])))
    gone = [r["port_id"] for r in not_ports.values() if not r["_used"]]
    if gone:
        raise SystemExit("curated_not_ports.tsv: rows that match no entry (stale?): " + "; ".join(gone))
    stale = [r["port_name"] for r in curated.values() if not r["_used"]]
    if stale:
        raise SystemExit("curated_port_links.tsv: rows that match no port (stale?): " + "; ".join(stale))

    apply_merges(rows)
    with open(OUT / "port_gazetteer.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    with open(OUT / "port_name_variants.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(variants[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(variants)
    queue.sort(key=lambda x: (-x[0], x[1], x[7]))
    with open(OUT / "port_review_queue.tsv", "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["weight", "port_id", "port_name", "sources", "lat", "lon", "wikidata_qid", "why_in_queue", "entries_of_that_name"])
        w.writerows(queue)

    entries = len(rows)
    report_rows = rows
    rows = [r for r in rows if r["place_kind"] == "port"]     # the counts below are of ports
    n = len(rows)
    multi = defaultdict(int)
    for nm in {(v["port_id"], v["name_as_recorded"]) for v in variants}:
        multi[nm[0]] += 1
    ttj = [r for r in rows if "timber" in r["sources"]]
    cli = [r for r in rows if "cliwoc" in r["sources"]]
    both = [r for r in rows if "timber" in r["sources"] and "cliwoc" in r["sources"]]
    ensl = [r for r in rows if "enslaved_org" in r["sources"]]
    cana = [r for r in rows if "canadian_trade_tables" in r["sources"]]
    urq = [r for r in rows if "urquhart_1910" in r["sources"]]
    linked = [r for r in rows if r["wikidata_qid"]]
    basis = defaultdict(int)
    for r in rows:
        basis[r["link_basis"] or "not_linked"] += 1
    rep = [
        "# Port gazetteer report", "",
        f"{entries:,} entries. {entries - n:,} of them are not ports but a continent, country, region, large island or sea "
        "that a source gives as where a voyage began or ended (`place_kind`; `curated_not_ports.tsv`). "
        "The figures below are of the ports.", "",
        f"{n:,} ports: {len(ttj):,} from the Timber Trades Journal lists (1874–1900), {len(cli):,} from the CLIWOC "
        f"logbooks (1750–1850, names with at least {CLIWOC_MIN_MENTIONS} mentions), {len(both):,} in both; "
        f"{len(urq):,} described in Urquhart's *Dues and Charges on Shipping in Foreign and Colonial Ports* (1910), "
        f"{sum(1 for r in urq if r['sources'] != 'urquhart_1910'):,} of them also named in another source.", "",
        f"{len(linked):,} ({100 * len(linked) / n:.0f}%) are linked to a Wikidata entry; "
        f"{sum(1 for r in rows if r['lat']):,} have a point.", "",
        f"{sum(1 for r in rows if r['same_place_as']):,} ports are the same place as another port (`same_place_as`, from "
        "`curated_port_merges.tsv`): another spelling, a part of the port or a voyage string. They keep their ids and "
        "rows; the Linked Places export folds them into the port they name. Counting distinct places, there are "
        f"{sum(1 for r in rows if not r['same_place_as']):,}.", "",
        "| Source | Ports | Linked to Wikidata | With a point |", "|---|---|---|---|",
    ]
    for label, grp in (("Timber Trades Journal", ttj), ("CLIWOC logbooks", cli), ("Enslaved.org", ensl),
                       ("Canadian trade tables", cana), ("Urquhart 1910", urq),
                       ("Lloyd's Register 1889-90", [r for r in rows if "lloyds_register_1889_90" in r["sources"].split()]),
                       ("Lloyd's Register 1830s (provisional)", [r for r in rows if "lloyds_register_1830s" in r["sources"].split()]),
                       ("Lloyd's Register 1830-1900 (provisional)", [r for r in rows if "lloyds_register_1830_1900" in r["sources"].split()])):
        rep.append(f"| {label} | {len(grp):,} | {sum(1 for r in grp if r['wikidata_qid']):,} | {sum(1 for r in grp if r['lat']):,} |")
    dated = [r for r in cli if r["cliwoc_first_year"]]
    rep += ["", f"{len(dated):,} of the {len(cli):,} logbook ports carry dates of use: the first and last year a logbook "
            "names the port as the start or end of a voyage, and the number of years it is named. The logbooks' "
            "positions are not published as port coordinates.", ""]
    by_decade = defaultdict(int)
    for r in dated:
        by_decade[int(r["cliwoc_first_year"]) // 10 * 10] += 1
    rep += ["| First named in the logbooks | Ports |", "|---|---|"] + [f"| {d}s | {v:,} |" for d, v in sorted(by_decade.items())]
    rep += ["", "| How linked | Ports |", "|---|---|"] + [f"| {k} | {v:,} |" for k, v in sorted(basis.items(), key=lambda x: -x[1])]
    rep += ["", f"{len(variants):,} recorded spellings, each with its source and years, are in `port_name_variants.tsv`; "
            f"{sum(1 for k in multi.values() if k > 1):,} ports are written more than one way.", ""]
    rep += ["", f"{sum(1 for r in rows if r['thin_evidence']):,} ports are marked `thin_evidence`: named by Enslaved.org alone, "
            f"with no more than {THIN_EVENTS} shipping events there (Kendal, two events in 1800).", ""]
    joined = sum(1 for x in queue if "by name alone" in x[7])
    rep += ["", f"Unlinked entries ({len(queue) - joined:,}), and the {joined:,} joins of two sources made by name alone because "
            "one of them has no point to check the other by, are in `port_review_queue.tsv`, largest first.", ""]
    (OUT / "PORT_GAZETTEER_REPORT.md").write_text("\n".join(rep), encoding="utf-8")
    print(f"ports {n:,} | linked {len(linked):,} | with a point {sum(1 for r in rows if r['lat']):,} | review queue {len(queue):,}")
    print(dict(basis))


if __name__ == "__main__":
    sys.exit(main())
