#!/usr/bin/env python3
"""Link the ports of an earlier edition of Urquhart (1869, 1875 or 1892) to the same ports in his fourteenth (1910).

$OE_URQUHART_EDITION picks the edition (default 1869, the first). Below, "1869" stands for whichever is linked;
each edition has its own curated tables (curated_urquhart_<edition>_chapters.tsv, _links.tsv) and output.

The 1910 ports carry a printed position, a Wikidata link and a place in the port gazetteer; the 1869 ports
mostly do not (the first edition prints a position for about one port in twenty). So an 1869 port is linked to
the 1910 entry for the same port, and reaches the gazetteer through it. This is not the gazetteer's rule (a name
and a position together): it is a name and a country together, inside the same book's later edition.

  same_name_in_chapter_countries     a name of the 1869 port (its heading, the parts of "A and B" or "A, or B",
                                     the index's other names) equals a name of exactly one 1910 port in the
                                     countries the 1869 chapter covers (curated_urquhart_1869_chapters.tsv);
                                     where the 1869 entry prints a position, the 1910 port must lie within
                                     50 km of it
  heading_names_several_ports        the 1869 heading names several ports ("Bremen, Bremerhaven, Geestemunde",
                                     "Swinemunde and Stettin") and each part is one 1910 port: one row per port
  same_name_and_colony               several 1910 ports share the name, and one lies in the colony the 1869
                                     heading names ("St. John's, Newfoundland")
  same_name_position_disagrees       as same_name_in_chapter_countries, but both editions print a position and the
                                     two lie more than 50 km apart: almost always a misread or misprinted figure
                                     (Genoa "42" for 44, Nagasaki "103" for 129); weaker, and marked so; distance_km
                                     gives the gap
  nearest_of_same_name               as above, but several 1910 ports share the name; the 1869 entry prints a
                                     position and one of them lies within 50 km of it
  similar_name_in_chapter_countries  no equal name, but exactly one 1910 port in those countries whose name is a
                                     near spelling (Hakodadi / Hakodate), and not the same name with a word
                                     such as Bay or River added (St. Helena / St. Helena Bay); within 50 km
                                     where both editions print a position; weaker, and marked so
  curated                            linked by hand (curated_urquhart_1869_links.tsv), with a reason: an older
                                     spelling (Hakodadi, Foo-Choo-Foo), an island or river heading whose text
                                     names its port (Madeira: Funchal), a misprinted position (Acre, Dominica)
  curated_not_linked                 checked by hand and left unlinked, with a reason: an island, river or
                                     country rather than a port, or a port not in the 1910 edition
  not_linked                         none of these. candidates gives, as hints only, the nearest spellings
                                     among the 1910 ports of the chapter's countries.

The build fails on a curated row for an 1869 or 1910 port that no longer exists, and on a curated link that only
repeats what the automatic rules now find. A curated_not_linked row holds even if the rules come to find a link.

The 1869 chapters are the book's own: a sovereign power and its colonies ("Spain" holds Cuba and Manila), with
loose edges (the Black Sea ports of Russia follow Finland), so the curated table gives each chapter the 1910
countries its ports may lie in, with a reason.

Reads ports/urquhart_1869_ports.jsonl, ports/urquhart_1910_ports.jsonl, ports/port_gazetteer.tsv and
ports/curated_urquhart_1869_chapters.tsv and ports/curated_urquhart_1869_links.tsv. Writes ports/urquhart_1869_links.tsv.
"""
import csv
import difflib
import json
import math
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import os
os.environ.setdefault("OE_URQUHART_EDITION", "1869")
from extract_urquhart_ports import key  # noqa: E402  the same name key the extractor uses

ED = os.environ["OE_URQUHART_EDITION"]
if ED not in ("1869", "1875", "1892"):
    sys.exit("OE_URQUHART_EDITION must be 1869, 1875 or 1892")
TITLE = {"1869": "1st ed. (1869)", "1875": "3rd ed. (1875)", "1892": "7th ed. (1892)"}[ED]

ROOT = Path(__file__).resolve().parents[1]
PORTS = ROOT / "ports"
NEAR_KM = 50
GENERIC = {"bay", "sound", "river", "harbour", "island", "islands", "roads", "point", "cape", "lake", "creek"}
SPLIT = r",?\s+or\s+|\s+and\s+|\s*&\s*|,\s+|\s*\(|\)"


def km(a, b, c, d):
    p, q = math.radians(a), math.radians(c)
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(d - b) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def names(*texts):
    """Name keys: each text whole and its parts, spaced and run together ("Ning-Po" / "Ningpo")."""
    import re
    out = set()
    for t in texts:
        for part in [t] + re.split(SPLIT, t, flags=re.I):
            k = key(part or "")
            if len(k.replace(" ", "")) >= 3 and k not in {"river", "bay", "harbour", "islands", "island", "roads"}:
                out |= {k, k.replace(" ", "")}
    return out


def main():
    a = [json.loads(l) for l in open(PORTS / f"urquhart_{ED}_ports.jsonl", encoding="utf-8")]
    b = [json.loads(l) for l in open(PORTS / "urquhart_1910_ports.jsonl", encoding="utf-8")]
    with open(PORTS / "port_gazetteer.tsv", encoding="utf-8", newline="") as fh:
        gaz = {r["urquhart_1910_id"]: r for r in csv.DictReader(fh, delimiter="\t") if r["urquhart_1910_id"]}
    with open(PORTS / f"curated_urquhart_{ED}_chapters.tsv", encoding="utf-8", newline="") as fh:
        chapters = {r[f"chapter_{ED}"]: r for r in csv.DictReader(fh, delimiter="\t")}
    countries_1910 = {p["country"] for p in b}
    for c, r in chapters.items():
        if not r["rationale"].strip() or not set(r["urquhart_1910_countries"].split("|")) <= countries_1910:
            sys.exit(f"curated_urquhart_{ED}_chapters.tsv: {c}: a rationale and known 1910 countries are needed")
    with open(PORTS / f"curated_urquhart_{ED}_links.tsv", encoding="utf-8", newline="") as fh:
        curated = {r[f"urquhart{ED}_id"]: r for r in csv.DictReader(fh, delimiter="\t")}
    b_by_id = {q["urquhart_id"]: q for q in b}
    a_ids = {p["urquhart_id"] for p in a}
    for u, r in curated.items():
        targets = [t for t in r["urquhart1910_ids"].split("|") if t]
        if u not in a_ids or not r["rationale"].strip() or any(t not in b_by_id for t in targets):
            sys.exit(f"curated_urquhart_{ED}_links.tsv: {u}: an existing 1869 port, existing 1910 ports and a rationale are needed")
    used = {p["country"] for p in a}
    if used - set(chapters):
        sys.exit(f"curated_urquhart_{ED}_chapters.tsv: no row for the chapters {sorted(used - set(chapters))}")
    if set(chapters) - used:
        sys.exit(f"curated_urquhart_{ED}_chapters.tsv: rows for chapters no port is in (stale?): {sorted(set(chapters) - used)}")

    # a country or colony named in a bracket ("Trinidad (Cuba)", "Port Louis (Mauritius)") is not the port's name
    lands = {k for q in b for t in (q["country"], q["section"]) if t for k in names(t)}
    b_names = [(q, names(q["port_name"], *q["other_names"], *q.get("index_names_referring_here", []))
                - (lands - {key(q["port_name"]), key(q["port_name"]).replace(" ", "")})) for q in b if not q["see_also"]]
    b_names_by_id = [(q["urquhart_id"], n) for q, n in b_names]
    rows, stats = [], Counter()
    for p in a:
        allowed = set(chapters[p["country"]]["urquhart_1910_countries"].split("|"))
        pool = [(q, n) for q, n in b_names if q["country"] in allowed]
        mine = names(p["port_name"], *p["other_names"])
        pos = (p["lat"], p["lon"]) if p["lat"] is not None else None
        dist = lambda q: km(pos[0], pos[1], q["lat"], q["lon"]) if pos and q["lat"] is not None else None
        hit, basis = [q for q, n in pool if mine & n], ""
        if pos:
            near = [q for q in hit if dist(q) is not None and dist(q) <= NEAR_KM]
            far = [q for q in hit if dist(q) is not None and dist(q) > NEAR_KM]
            if near:
                hit, basis = [min(near, key=dist)], "same_name_in_chapter_countries" if len(hit) == 1 else "nearest_of_same_name"
            elif far and len(far) == len(hit) == 1:
                basis = "same_name_position_disagrees"     # one port of the name: a misread or misprinted figure
            elif far and len(far) == len(hit):
                stats["same_name_but_position_disagrees"] += 1
                hit = []
        if len(hit) == 1 and not basis:
            basis = "same_name_in_chapter_countries"
        elif len(hit) > 1 and not basis:
            import re
            parts = [key(x) for x in re.split(SPLIT, p["port_name"], flags=re.I) if len(key(x or "")) >= 3]
            whole = [q for q in hit if key(q["port_name"]) == key(p["port_name"])]
            colony = [q for q in hit if any(w and w in key(p["port_name"]).split(" ")
                                            for w in key(q["country"] + " " + q["section"]).split(" ")
                                            if len(w) >= 5)]
            each = {k: [q for q in hit if names(k) & dict(b_names_by_id)[q["urquhart_id"]]] for k in parts}
            if len(whole) == 1:
                hit, basis = whole, "same_name_in_chapter_countries"
            elif len(parts) >= 2 and all(len(v) == 1 for v in each.values()) \
                    and len({v[0]["urquhart_id"] for v in each.values()}) == len(parts) == len(hit):
                basis = "heading_names_several_ports"
            elif len(colony) == 1:
                hit, basis = colony, "same_name_and_colony"
        if not basis and not hit:
            scored = sorted(((max(difflib.SequenceMatcher(None, x, y).ratio() for x in mine for y in n), q["urquhart_id"])
                             for q, n in pool if mine), reverse=True)
            words = lambda t: set(key(t).split(" "))
            good = [s for s in scored if s[0] >= 0.85 and min(len(x) for x in mine) >= 5
                    and not ((words(next(q["port_name"] for q in b if q["urquhart_id"] == s[1])) - words(p["port_name"])) & GENERIC)]
            if len(good) == 1 or (len(good) > 1 and good[0][0] - good[1][0] >= 0.05):
                best = next(q for q in b if q["urquhart_id"] == good[0][1])
                if dist(best) is None or dist(best) <= NEAR_KM:
                    hit, basis = [best], "similar_name_in_chapter_countries"
                else:
                    stats["similar_name_but_position_disagrees"] += 1
            cands = [f"{next(q['port_name'] for q in b if q['urquhart_id'] == u)} ({s:.2f})" for s, u in scored[:3]]
        else:
            cands = [f"{q['port_name']} ({q['country']})" for q in hit] if not basis else []
        note = ""
        if p["urquhart_id"] in curated:
            r = curated[p["urquhart_id"]]
            targets = [t for t in r["urquhart1910_ids"].split("|") if t]
            if targets and basis and basis != "same_name_position_disagrees" \
                    and sorted(q["urquhart_id"] for q in hit) == sorted(targets):
                sys.exit(f"curated_urquhart_{ED}_links.tsv: {p['urquhart_id']}: the automatic rules now give the same "
                         f"link ({basis}); remove the row")
            hit, basis, note = [b_by_id[t] for t in targets], "curated" if targets else "curated_not_linked", r["rationale"]
            if not targets:
                hit = [None]
        stats[basis or ("ambiguous" if hit else "not_linked")] += 1
        for q in (hit if basis else [None]):
            g = gaz.get(q["urquhart_id"], {}) if q else {}
            rows.append({
                f"urquhart{ED}_id": p["urquhart_id"], f"port_name_{ED}": p["port_name"], f"chapter_{ED}": p["country"],
                f"printed_page_{ED}": p["printed_page"], f"coord_as_printed_{ED}": p["coord_as_printed"],
                "link_basis": basis or "not_linked",
                "urquhart1910_id": q["urquhart_id"] if q else "", "port_name_1910": q["port_name"] if q else "",
                "country_1910": q["country"] if q else "",
                "distance_km": f"{dist(q):.0f}" if q and pos and dist(q) is not None else "",
                "port_id": g.get("port_id", ""), "wikidata_qid": g.get("wikidata_qid", ""),
                "lat": g.get("lat", "") or (q["lat"] if q and q["lat"] is not None else ""),
                "lon": g.get("lon", "") or (q["lon"] if q and q["lon"] is not None else ""),
                f"exports_{ED}": p["exports"], f"imports_{ED}": p["imports"],
                "candidates_not_links": " | ".join(cands) if basis in ("", "curated_not_linked") else "",
                "curated_rationale": note,
            })
    with open(PORTS / f"urquhart_{ED}_links.tsv", "w", encoding="utf-8", newline="") as f:
        f.write(f"# Urquhart, Dues and Charges on Shipping, {TITLE}, each port linked to the same port in the 14th ed. "
                "(1910) and through it to the port gazetteer. Machine transcription; links by name within the chapter's "
                "countries, except link_basis curated (checked by hand, reason given).\n")
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    n = len(a)
    print(f"{ED} ports: {n}   rows: {len(rows)}")
    for k, v in stats.most_common():
        print(f"  {k:36s} {v:4d}  {100 * v / n:.0f}%")
    print(f"  {ED} ports reaching a gazetteer port: {len({r[f'urquhart{ED}_id'] for r in rows if r['port_id']})}   "
          f"with Wikidata: {len({r[f'urquhart{ED}_id'] for r in rows if r['wikidata_qid']})}")


if __name__ == "__main__":
    main()
