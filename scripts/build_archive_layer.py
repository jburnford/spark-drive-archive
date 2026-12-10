#!/usr/bin/env python3
"""Build the archive layer: where the transcribed archival collections name a commodity, by collection and year.

Layer 2, `llm_extracted`. The unit is a PAGE that names a commodity, never a quantity. A transcription model listed
the goods and places on each photographed page; those lists are leads, not verified readings.

Input (outside the repository, read-only; $OE_ARCHIVE_ROOT):
  archive_evidence_private.tsv   one row per page, goods string and nearby place string, with a quotation.
                                 PRIVATE. This script counts pages from it and writes none of its page numbers,
                                 document identifiers or quotations.
Curated tables (layer2_llm/archive/), each row with a rationale:
  curated_archive_collections.tsv       which collections enter the layer, and who holds them
  curated_archive_abbreviations.tsv     ledger shorthand expanded before matching (Y.P. -> yellow pine)
  curated_archive_goods_crosswalk.tsv   goods wording -> concept, overriding the automatic matches
  curated_archive_qualifiers.tsv        words of sort, state or size that may stand before a timber wording
  curated_archive_place_crosswalk.tsv   place wording -> a port, a customs-ledger origin or a Wikidata entry
                                        (checked against the local snapshot), overriding the automatic match

A goods wording is matched, in this order:
  1. the curated crosswalk;
  2. a form in the commodity gazetteer that belongs to exactly one concept and is not marked ambiguous alone;
  3. a term of the timber crosswalk (layer2_llm/ttj), when the gazetteer has nothing;
  4. a timber species followed by a timber form ("spruce deals"): the form's concept, with the species' concept
     beside it. No compound concept is made;
  5. any of 1, 3 or 4 behind a curated qualifier or a dimension ("white deals", "1 1/8 flooring"), as a narrower
     kind of that concept.
Where the gazetteer and the timber crosswalk give different concepts for one word, nothing is matched and the word
goes to the review queue. A place wording is matched to a territory of the British Empire in the Empire
Evolution graph ($OE_EMPIRE_DATA) that was in being at the page's date, else to an origin of the customs-ledger
crosswalk, else to a place the hand-transcribed customs data grounds, else to a port of
ports/port_gazetteer.tsv by name (several ports that share one Wikidata entry count as one). A territory is chosen by the
page's year: "Assam" in 1860 is Assam under the Bengal Presidency, in 1880 Assam Province. An undated page takes
the middle year of the dated pages that use the same wording. A goods and a place are paired only by standing within 150 characters on
one line of the page: nearness, not a stated relation.

Output (layer2_llm/archive/): archive_commodity_years.tsv, archive_commodity_places.tsv, archive_terms.tsv,
archive_places.tsv, archive_review_queue.tsv, archive_place_review_queue.tsv, ARCHIVE_INGEST_REPORT.md
"""
import csv
import json
import os
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_port_gazetteer import WD_SLIM_GLOB, norm  # noqa: E402

GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
OUT = ROOT / "layer2_llm" / "archive"
EMPIRE_DATA = Path(os.environ.get("OE_EMPIRE_DATA", "/home/jic823/Documents/ceylon/empire-evolution/data"))
ARCHIVE_ROOT = Path(os.environ.get("OE_ARCHIVE_ROOT", "/mnt/data/jic823/archive_mining_20261204"))
QUEUE_MIN_PAGES = 5      # an unmatched wording enters the review queue from this many pages
LENIENT = bool(os.environ.get("OE_LENIENT_FIXES"))
csv.field_size_limit(10 ** 9)


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return [{k: (v or "").strip() for k, v in r.items()}
                for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")]


def write_tsv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def singular(key):
    """The last word without its plural ending: 'pine deals' stays, 'hides' -> 'hide', 'cherries' -> 'cherry'."""
    head, _, last = key.rpartition(" ")
    if len(last) > 4 and last.endswith("ies"):
        last = last[:-3] + "y"
    elif len(last) > 3 and last.endswith("s") and not last.endswith("ss"):
        last = last[:-1]
    return (head + " " + last).strip()


def stop(problems, name):
    if problems and not LENIENT:
        raise SystemExit(f"{name}:\n  " + "\n  ".join(problems))
    for p in problems:
        print(f"WARNING {name}: {p}")


def main():
    # Every concept the commodity gazetteer may give: the customs registry, then the document-, ledger- and
    # journal-attested tiers. The registry's printed label stays the guard label where an id appears twice.
    reg = {r["concept_id"]: r["commodity_as_printed"] for r in read_tsv(GROUND / "htc_id_registry.tsv")}
    for tier in ("document_attested_concepts.jsonl", "ledger_attested_concepts.jsonl", "journal_attested_concepts.jsonl"):
        with open(GROUND / tier, encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    d = json.loads(line)
                    reg.setdefault(d["concept_id"], d["skos_prefLabel"])

    # ---- collections ----
    colls, problems = {}, []
    for i, r in enumerate(read_tsv(OUT / "curated_archive_collections.tsv"), 2):
        if r["action"] not in {"include", "exclude"} or not r["rationale"] or not r["holder"] or r["collection_id"] in colls:
            problems.append(f"line {i}: needs action include|exclude, a holder and a rationale, once per collection")
        colls[r["collection_id"]] = r
    stop(problems, "curated_archive_collections.tsv")

    # ---- automatic sources of a concept ----
    gaz = defaultdict(set)
    ambiguous = set()
    for r in read_tsv(GROUND / "commodity_gazetteer.tsv"):
        k = norm(r["surface_form"])
        gaz[k].add(r["concept_id"])
        if r["ambiguous_alone"]:
            ambiguous.add(k)
    ttj = {"form": {}, "species": {}}
    for r in read_tsv(ROOT / "layer2_llm" / "ttj" / "curated_ttj_term_crosswalk.tsv"):
        if r["action"] == "map":
            ttj[r["kind"]][norm(r["term"])] = r["concept_id"]
    ttj_any = {**ttj["species"], **ttj["form"]}

    # ---- curated wording rules ----
    abbr, problems = [], []
    for i, r in enumerate(read_tsv(OUT / "curated_archive_abbreviations.tsv"), 2):
        try:
            abbr.append([re.compile(r["pattern"], re.I), r["replacement"], 0, r["pattern"]])
        except re.error as e:
            problems.append(f"line {i}: bad pattern {r['pattern']!r}: {e}")
        if not r["rationale"]:
            problems.append(f"line {i}: no rationale")
    stop(problems, "curated_archive_abbreviations.tsv")

    xw_key, xw_pat, problems = {}, [], []
    for i, r in enumerate(read_tsv(OUT / "curated_archive_goods_crosswalk.tsv"), 2):
        r["_used"] = 0
        if not r["rationale"]:
            problems.append(f"line {i}: no rationale")
        if r["action"] == "map":
            if reg.get(r["concept_id"]) != r["concept_label"]:
                problems.append(f"line {i}: label guard {r['concept_label']!r} != registry {reg.get(r['concept_id'])!r}")
            if r["relation"] not in {"exact", "narrower", "broader"}:
                problems.append(f"line {i}: map needs relation exact|narrower|broader")
        elif r["action"] not in {"not_commodity", "new_concept_needed"} or r["concept_id"] or r["relation"]:
            problems.append(f"line {i}: bad action, or a concept on a row that does not map")
        if r["match_type"] == "key":
            if r["goods_key"] != norm(r["goods_key"]) or r["goods_key"] in xw_key:
                problems.append(f"line {i}: goods_key {r['goods_key']!r} is not in normalised form, or is given twice")
            xw_key[r["goods_key"]] = r
        elif r["match_type"] == "pattern":
            xw_pat.append((re.compile(r["goods_key"]), r))
        else:
            problems.append(f"line {i}: match_type must be key or pattern")
    stop(problems, "curated_archive_goods_crosswalk.tsv")

    qualifiers, problems = set(), []
    for i, r in enumerate(read_tsv(OUT / "curated_archive_qualifiers.tsv"), 2):
        if not r["rationale"] or r["qualifier"] != norm(r["qualifier"]) or " " in r["qualifier"]:
            problems.append(f"line {i}: a qualifier is one normalised word with a rationale")
        qualifiers.add(r["qualifier"])
    stop(problems, "curated_archive_qualifiers.tsv")

    def goods_key(s):
        s = s.lower()
        for a in abbr:
            s, n = a[0].subn(a[1], s)
            a[2] += n
        return norm(s)

    def concept_for(key):
        """-> (action, relation, concept_id, species_concept_id, basis)"""
        r = xw_key.get(key) or next((r for p, r in xw_pat if p.fullmatch(key)), None)
        if r:
            r["_used"] += 1
            return r["action"], r["relation"], r["concept_id"], "", "curated"
        for k in dict.fromkeys((key, singular(key))):
            g = gaz.get(k, set()) if k not in ambiguous else set()
            t = ttj_any.get(k)
            if len(g) == 1:
                c = next(iter(g))
                if t and t != c:
                    return "unmatched", "", "", "", "gazetteer and timber crosswalk disagree"
                return "map", "exact", c, "", "gazetteer_form"
            if len(g) > 1 or k in ambiguous:
                return "unmatched", "", "", "", "form belongs to several concepts or is ambiguous alone"
            if t:
                return "map", "exact", t, "", "timber_term"
        toks = key.split(" ")
        for cut in range(1, len(toks)):
            sp, fm = " ".join(toks[:cut]), " ".join(toks[cut:])
            f = ttj["form"].get(fm) or ttj["form"].get(singular(fm))
            if f and sp in ttj["species"]:
                return "map", "narrower", f, ttj["species"][sp], "timber_species_and_form"
        # a timber wording behind a sort, state or dimension: "white deals", "1 1/8 prepared flooring"
        rest = list(toks)
        while len(rest) > 1 and (rest[0].isdigit() or rest[0] in qualifiers):
            rest.pop(0)
        if len(rest) < len(toks):
            d = concept_for(" ".join(rest))
            if d[0] == "map" and d[4] in {"timber_term", "timber_species_and_form", "curated"}:
                return "map", "narrower", d[2], d[3], "qualified_" + d[4]
        return "unmatched", "", "", "", ""

    # ---- places: ports by name, then customs-ledger origins ----
    port_by_name = defaultdict(set)
    ports = {}
    for r in read_tsv(ROOT / "ports" / "port_gazetteer.tsv"):
        ports[r["port_id"]] = r
        for n in [r["port_name"]] + r["names_as_recorded"].split(" | "):
            port_by_name[norm(n)].add(r["port_id"])

    def one_port(key):
        """The port a wording names, if it names one place: a single gazetteer port, or several that share one
        Wikidata entry (spellings the gazetteer keeps apart, as Trincomale and Trincomalee). Of those, the port whose
        own name is the wording, else the first by identifier."""
        ids = port_by_name.get(key, set())
        if len(ids) == 1:
            return next(iter(ids))
        qids = {ports[i]["wikidata_qid"] for i in ids}
        if len(ids) > 1 and len(qids) == 1 and "" not in qids:
            return min(ids, key=lambda i: (norm(ports[i]["port_name"]) != key, i))
        return None

    origins = {norm(r["origin_key"]): r for r in read_tsv(ROOT / "layer2_llm" / "cust4" / "curated_cust4_origin_crosswalk.tsv")}
    # Empire Evolution: the dated territories of the British Empire, each with its years and its Wikidata entry.
    empire, empire_by_name = {}, defaultdict(list)
    with open(EMPIRE_DATA / "qid_manifest.tsv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            start = int(r["established_year"]) if r["established_year"].isdigit() else None
            end = int(r["end_date"][:4]) if r["end_date"][:4].isdigit() else None
            label = r["canonical_name"] or r["name"]
            empire[r["colony_id"]] = {"id": r["colony_id"], "label": label, "qid": r["wikidata_id"], "start": start, "end": end}
            for n in {r["name"], r["canonical_name"]}:
                for v in {n, re.sub(r"\s*\(.*?\)", "", n)}:
                    v = norm(v)
                    for w in {v, re.sub(r" (province|colony|protectorate)$", "", v)}:
                        if w and r["colony_id"] not in empire_by_name[w]:
                            empire_by_name[w].append(r["colony_id"])

    def territory(ids, year):
        """Of several dated territories, the one in being in that year (the longest-lived if two overlap)."""
        y = int(year)
        ents = [e for e in (empire[i] for i in ids)
                if (e["start"] is None or e["start"] <= y) and (e["end"] is None or y <= e["end"])]
        span = lambda e: (e["end"] or 2000) - (e["start"] or 1600)
        return max(ents, key=lambda e: (span(e), e["id"])) if ents else None

    pxw, problems = {}, []
    for i, r in enumerate(read_tsv(OUT / "curated_archive_place_crosswalk.tsv"), 2):
        r["_used"] = 0
        ok = (r["action"] == "port" and r["target"] in ports) or (r["action"] == "origin" and r["target"] in origins
              and origins[r["target"]]["action"] == "place") or (r["action"] in {"not_place", "unresolved"} and not r["target"]) \
            or (r["action"] == "empire" and r["target"] and all(t in empire for t in r["target"].split())) \
            or (r["action"] == "wikidata" and re.fullmatch(r"Q\d+", r["target"]) and r["wd_label"] and r["lat"] and r["lon"]
                and r["relation"] in {"exact", "part_of", "wider"})
        if not ok or not r["rationale"] or r["place_key"] != norm(r["place_key"]) or r["place_key"] in pxw:
            problems.append(f"line {i}: needs port <port_id> | origin <origin_key> | empire <colony_id ...> | wikidata <QID> "
                            "with label, point and relation | not_place | unresolved, a rationale, and a normalised "
                            "place_key given once")
        pxw[r["place_key"]] = r
    # A curated Wikidata entry must be in the local snapshot under the label and at the point the row gives.
    # Places the hand-transcribed customs data already grounds (places_grounding.jsonl) are a third source.
    grounded = {}
    with open(GROUND / "places_grounding.jsonl", encoding="utf-8") as fh:
        for line in fh:
            d = json.loads(line)
            if d.get("qid"):
                grounded[norm(d["name_as_printed"])] = (d["qid"], d["wd_label"])
    qids = sorted({r["target"] for r in pxw.values() if r["action"] == "wikidata"} | {q for q, _l in grounded.values()}
                  | {e["qid"] for e in empire.values() if re.fullmatch(r"Q\d+", e["qid"] or "")})
    snap = {}
    if qids:
        import duckdb
        snap = {q: (l, la, lo) for q, l, la, lo in duckdb.connect().execute(
            f"SELECT qid, label_en, lat, lon FROM '{WD_SLIM_GLOB}' WHERE qid IN ({','.join(repr(q) for q in qids)})").fetchall()}
        for r in pxw.values():
            if r["action"] == "wikidata":
                e = snap.get(r["target"])
                if not e or e[0] != r["wd_label"]:
                    problems.append(f"{r['place_key']!r}: {r['target']} is {(e or [None])[0]!r} in the snapshot, the row says {r['wd_label']!r}")
                elif e[1] is None or abs(e[1] - float(r["lat"])) > 0.01 or abs(e[2] - float(r["lon"])) > 0.01:
                    problems.append(f"{r['place_key']!r}: point of {r['target']} differs from the snapshot's {e[1]}, {e[2]}")
    stop(problems, "curated_archive_place_crosswalk.tsv")

    typical_year = {}

    def place_for(key, year):
        """-> (place_id, label, qid, lat, lon, basis). The year matters only for a territory of the Empire."""
        r = pxw.get(key)
        how, target = (r["action"], r["target"]) if r else ("", "")
        if r:
            r["_used"] += 1
            if how in {"not_place", "unresolved"}:
                return "", "", "", "", "", "curated_" + how
        when = year or typical_year.get(key) or 1880   # an undated page takes the wording's middle dated year
        if not how:
            # The Empire's own territories first, but only one in being at the page's date; a port is matched last,
            # because a port name alone says least (Lagos is also a port in Portugal).
            if key in empire_by_name and territory(empire_by_name[key], when):
                how, target = "empire", " ".join(empire_by_name[key])
            elif key in origins and origins[key]["action"] == "place":
                how, target = "origin", key
            elif key in grounded and (snap.get(grounded[key][0]) or (0, None))[1] is not None:
                q, lab = grounded[key]
                return q, lab, q, f"{snap[q][1]:.4f}", f"{snap[q][2]:.4f}", "layer1_trade_place"
            elif one_port(key):
                how, target = "port", one_port(key)
            elif key in empire_by_name:
                return "", "", "", "", "", "no territory of that name in being at the page's date"
        if how == "empire":
            e = territory(target.split(), when)
            if not e:
                return "", "", "", "", "", "no territory of that name in being at the page's date"
            pt = snap.get(e["qid"]) or (None, None, None)
            return ("ee:" + e["id"], e["label"], e["qid"], f"{pt[1]:.4f}" if pt[1] is not None else "",
                    f"{pt[2]:.4f}" if pt[2] is not None else "", ("curated_" if r else "") + "empire_evolution")
        if how == "wikidata":
            return target, r["wd_label"], target, r["lat"], r["lon"], "curated_wikidata_" + r["relation"]
        basis = ("curated_" if r else "") + ("port_gazetteer" if how == "port" else "customs_ledger_origin")
        if how == "port":
            p = ports[target]
            return target, p["port_name"], p["wikidata_qid"], p["lat"], p["lon"], basis
        if how == "origin":
            o = origins[target]
            return o["qid"], o["wd_label"], o["qid"] if o["qid"].startswith("Q") else "", o["lat"], o["lon"], basis
        return "", "", "", "", "", "several ports of that name" if len(port_by_name.get(key, ())) > 1 else ""

    # ---- read the private page evidence; keep only counts ----
    goods_pages = defaultdict(set)      # (collection, year, goods key) -> pages
    pair_pages = defaultdict(set)       # (collection, year, goods key, place key, role) -> pages
    example, place_example = {}, {}
    seen_colls, skipped = Counter(), Counter()
    not_literal = Counter()
    with open(ARCHIVE_ROOT / "archive_evidence_private.tsv", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE):
            cid = r["collection_id"]
            if cid not in colls:
                raise SystemExit(f"collection {cid!r} has no row in curated_archive_collections.tsv")
            page = (r["document_id"], r["page"])
            if colls[cid]["action"] == "exclude":
                skipped[cid] += 1
                continue
            gk = goods_key(r["goods_as_printed"])
            if not gk:
                continue
            seen_colls[cid] += 1
            key = (cid, r["year"], gk)
            if page not in goods_pages[key] and r["goods_found_in_text"] == "no":
                not_literal[gk] += 1
            goods_pages[key].add(page)
            example.setdefault(gk, Counter())[r["goods_as_printed"]] += 1
            if r["place_as_printed"]:
                pk = norm(r["place_as_printed"])
                if pk:
                    pair_pages[key + (pk, r["place_role"])].add(page)
                    place_example.setdefault(pk, Counter())[r["place_as_printed"]] += 1
    stop([f"{a[3]!r} matched nothing (stale?)" for a in abbr if not a[2]], "curated_archive_abbreviations.tsv")

    # ---- goods wordings ----
    term_pages, term_colls, term_coll_pages = Counter(), defaultdict(set), defaultdict(Counter)
    for (cid, _y, gk), pages in goods_pages.items():
        term_pages[gk] += len(pages)
        term_colls[gk].add(cid)
        term_coll_pages[gk][cid] += len(pages)
    decided = {gk: concept_for(gk) for gk in term_pages}
    stop([f"{r['goods_key']!r} matched no wording (stale?)" for r in list(xw_key.values()) + [r for _p, r in xw_pat]
          if not r["_used"]], "curated_archive_goods_crosswalk.tsv")
    best = lambda c: max(c.items(), key=lambda x: (x[1], x[0]))[0]
    terms = sorted(term_pages, key=lambda k: (-term_pages[k], k))
    write_tsv(OUT / "archive_terms.tsv",
              ["goods_key", "goods_as_printed", "pages", "collections", "action", "mapping_relation", "concept_id",
               "concept_label", "species_concept_id", "mapping_basis"],
              [[k, best(example[k]), term_pages[k], len(term_colls[k]), d[0], d[1], d[2], reg.get(d[2], ""), d[3], d[4]]
               for k in terms for d in [decided[k]] if d[0] != "unmatched"])
    write_tsv(OUT / "archive_review_queue.tsv",
              ["pages", "collections", "goods_key", "goods_as_printed", "largest_collection", "why_unmatched"],
              [[term_pages[k], len(term_colls[k]), k, best(example[k]), best(term_coll_pages[k]), decided[k][4]]
               for k in terms if decided[k][0] == "unmatched" and term_pages[k] >= QUEUE_MIN_PAGES])

    # ---- commodity by collection and year ----
    cy = defaultdict(set)
    for (cid, year, gk), pages in goods_pages.items():
        d = decided[gk]
        if d[0] == "map":
            cy[(cid, year, d[2])] |= pages
            if d[3]:
                cy[(cid, year, d[3])] |= pages
    write_tsv(OUT / "archive_commodity_years.tsv",
              ["extraction_layer", "collection_id", "holder", "year", "concept_id", "concept_label", "pages"],
              [["llm_extracted", c, colls[c]["holder"], y, k, reg[k], len(p)] for (c, y, k), p in sorted(cy.items())])

    # ---- places ----
    dated = defaultdict(list)
    for (_c, year, _g, pk, _role), pages in pair_pages.items():
        if year:
            dated[pk] += [int(year)] * len(pages)
    typical_year.update({pk: sorted(ys)[len(ys) // 2] for pk, ys in dated.items()})
    placed = {}                          # (place key, year) -> link
    link_pages = defaultdict(Counter)    # place key -> link -> pages
    place_pages = Counter()
    for (cid, year, _g, pk, _role), pages in pair_pages.items():
        if (pk, year) not in placed:
            placed[(pk, year)] = place_for(pk, year)
        place_pages[pk] += len(pages)
        link_pages[pk][placed[(pk, year)]] += len(pages)
    stop([f"{r['place_key']!r} matched no wording (stale?)" for r in pxw.values() if not r["_used"]],
         "curated_archive_place_crosswalk.tsv")
    pkeys = sorted(place_pages, key=lambda k: (-place_pages[k], k))
    write_tsv(OUT / "archive_places.tsv",
              ["place_key", "place_as_printed", "pages_beside_goods", "place_id", "place_label", "wikidata_qid", "lat",
               "lon", "link_basis"],
              [[k, best(place_example[k]), n, *link] for k in pkeys
               for link, n in sorted(link_pages[k].items(), key=lambda x: (-x[1], x[0])) if link[0]])
    write_tsv(OUT / "archive_place_review_queue.tsv", ["pages_beside_goods", "place_key", "place_as_printed", "why_unlinked"],
              [[n, k, best(place_example[k]), link[5]] for k in pkeys
               for link, n in sorted(link_pages[k].items(), key=lambda x: (-x[1], x[0])) if not link[0] and n >= QUEUE_MIN_PAGES])
    by_id = {v[0]: v for v in placed.values() if v[0]}
    cp = defaultdict(set)
    for (cid, year, gk, pk, role), pages in pair_pages.items():
        d, pl = decided[gk], placed[(pk, year)]
        if d[0] == "map" and pl[0]:
            cp[(cid, year, d[2], pl[0], role)] |= pages
    write_tsv(OUT / "archive_commodity_places.tsv",
              ["extraction_layer", "collection_id", "year", "concept_id", "concept_label", "place_id", "place_label",
               "wikidata_qid", "place_role", "pages"],
              [["llm_extracted", c, y, k, reg[k], pid, by_id[pid][1], by_id[pid][2], role, len(p)]
               for (c, y, k, pid, role), p in sorted(cp.items())])

    # ---- report ----
    total = sum(term_pages.values())
    by_action = Counter()
    by_basis = Counter()
    for k in terms:
        by_action[decided[k][0]] += term_pages[k]
        if decided[k][0] == "map":
            by_basis[decided[k][4]] += term_pages[k]
    coll_tot, coll_map = Counter(), Counter()
    for (cid, _y, gk), pages in goods_pages.items():
        coll_tot[cid] += len(pages)
        coll_map[cid] += len(pages) if decided[gk][0] == "map" else 0
    undated = sum(len(p) for (c, y, g), p in goods_pages.items() if not y)
    pt = sum(place_pages.values())
    pl = sum(n for k in place_pages for link, n in link_pages[k].items() if link[0])
    pct = lambda a, b: f"{100 * a / b:.0f}%" if b else "–"
    rep = [
        "# Archive layer report", "",
        f"{total:,} page mentions of {len(terms):,} goods wordings, from {len(seen_colls)} collections. "
        f"A page mention is one page naming one wording; it is not a quantity.", "",
        f"- Mapped to a concept: {by_action['map']:,} ({pct(by_action['map'], total)}), reaching "
        f"{len({d[2] for d in decided.values() if d[0] == 'map'}):,} concepts.",
        f"- Set aside as not a commodity: {by_action['not_commodity']:,}; needing a new concept: {by_action['new_concept_needed']:,}.",
        f"- Unmatched: {by_action['unmatched']:,} ({pct(by_action['unmatched'], total)}). Wordings on at least "
        f"{QUEUE_MIN_PAGES} pages are in `archive_review_queue.tsv`.",
        f"- Undated pages: {undated:,} ({pct(undated, total)}) of page mentions carry no year.",
        f"- Not literally on the page: {sum(not_literal.values()):,} ({pct(sum(not_literal.values()), total)}) of page "
        "mentions are wordings the model normalised; they cannot be checked against the text by search.", "",
        "| How mapped | Page mentions |", "|---|---|",
        *[f"| {k} | {v:,} |" for k, v in by_basis.most_common()], "",
        "| Collection | Holder | Page mentions | Mapped |", "|---|---|---|---|",
        *[f"| {c} | {colls[c]['holder']} | {n:,} | {pct(coll_map[c], n)} |" for c, n in coll_tot.most_common()], "",
        "Left out: " + "; ".join(f"{c} ({colls[c]['rationale']})" for c in sorted(skipped)) + ".", "",
        f"Places: {pt:,} page mentions of a place beside a goods wording, {pl:,} ({pct(pl, pt)}) linked to a port or a "
        "customs-ledger origin. A pairing is nearness on the page, not a stated origin or destination.", "",
    ]
    (OUT / "ARCHIVE_INGEST_REPORT.md").write_text("\n".join(rep), encoding="utf-8")
    print(f"page mentions {total:,} | mapped {pct(by_action['map'], total)} | unmatched {pct(by_action['unmatched'], total)} "
          f"| places linked {pct(pl, pt)} | commodity-year rows {len(cy):,} | commodity-place rows {len(cp):,}")


if __name__ == "__main__":
    sys.exit(main())
