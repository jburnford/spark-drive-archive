#!/usr/bin/env python3
"""Verify the PUBLISHED files only (no restricted sources, no Wikidata snapshot, no network).

    pip install rdflib && python scripts/verify.py

Checks: files match MANIFEST.json; Turtle and JSON-LD agree; the extended vocabulary contains the core; every
end-use commodity joins to its concept by IRI; tier filters recover both tiers; hierarchy is a clean tree;
no attestation date outside the corpus period; every end-use assertion carries evidence. Exit code 1 on failure.
"""
import csv
import gzip
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from rdflib import Graph, Literal, Namespace, RDF, SKOS, URIRef

ROOT = Path(__file__).resolve().parents[1]
GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
FAIL = []


def check(name, ok, detail=""):
    print(f"  {'PASS' if ok else 'FAIL'}  {name}{(' — ' + str(detail)) if detail else ''}")
    if not ok:
        FAIL.append(name)


def economist_events():
    """The Economist's checked events and the model's leads: joined up, and never mixed."""
    eco = ROOT / "layer2_llm" / "economist"

    def rows(name):
        for p, op in ((eco / f"{name}.tsv", open), (eco / f"{name}.tsv.gz", gzip.open)):
            if p.exists():
                with op(p, "rt", encoding="utf-8", newline="") as h:
                    return list(csv.DictReader((x for x in h if not x.startswith("#")), delimiter="\t"))
        return []

    for tier, prefix, status in (("events", "event:", "checked_two_readers"), ("leads", "lead:", "qwen_lead_unread")):
        rs = rows(f"economist_{tier}")
        if not rs:
            continue
        ids = {r["id"] for r in rs}
        bad = [r["id"] for r in rs if not r["id"].startswith(prefix) or r["review_status"] != status or not r["quote"].strip() or not r["scan_page"].isdigit()]
        check(f"{len(rs):,} Economist {tier}: own id, own review status, quote and page", not bad and len(ids) == len(rs), bad[:5])
        loose = {r["id"] for t in ("goods", "places") for r in rows(f"economist_{tier}_{t}")} - ids
        check(f"Economist {tier}: every goods and place link belongs to a record", not loose, sorted(loose)[:5])
    ev = {r["id"] for r in rows("economist_events")}
    ln = {r["event_id"] for r in rows("curated_economist_event_changes")}
    check("Economist events that bear on a change exist", ln <= ev, sorted(ln - ev))


def main():
    man = json.loads((ROOT / "MANIFEST.json").read_text(encoding="utf-8"))
    H = Namespace(man["namespace"])
    scheme = H["scheme/#resource"]

    def oe(name):
        return URIRef(man["ontology_namespace"] + name + "/#resource")

    print(f"Vocabulary version {man['vocabulary_version']} (Wikidata snapshot {man['wikidata_snapshot']})")

    economist_events()
    bad = []
    for rel, meta in man["files"].items():
        p = ROOT / rel
        if not p.exists():
            bad.append(f"missing {rel}")
            continue
        data = gzip.open(p, "rb").read() if p.suffix == ".gz" else p.read_bytes()
        if hashlib.sha256(data).hexdigest() != meta["sha256"]:
            bad.append(f"changed {rel}")
    check(f"{len(man['files'])} published files match the manifest", not bad, bad[:5])

    g = {}
    for stem in ("commodities_skos", "commodities_skos_extended", "end_use_network_skos"):
        t = Graph().parse(GROUND / f"{stem}.ttl", format="turtle")
        j = Graph().parse(GROUND / f"{stem}.jsonld", format="json-ld")
        check(f"{stem}: Turtle = JSON-LD ({len(t):,} triples)", len(t - j) == 0 and len(j - t) == 0)
        g[stem] = t
    core, ext, net = g["commodities_skos"], g["commodities_skos_extended"], g["end_use_network_skos"]
    check("extended vocabulary contains every core triple", len(core - ext) == 0, len(core - ext))

    members = set(ext.subjects(SKOS.inScheme, scheme))
    inputs = set(net.subjects(oe("usedInIndustry"), None))
    check(f"all {len(inputs)} end-use commodities join to a vocabulary concept by IRI", bool(inputs) and inputs <= members, len(inputs - members))
    fwd = set(net.subject_objects(oe("usedInIndustry")))
    inv = {(o, s) for s, o in net.subject_objects(oe("usesCommodityInput"))}
    check("every end-use link has its inverse", fwd == inv)
    made = set(net.subject_objects(oe("madeByIndustry")))
    check(f"every product link has its inverse, a vocabulary concept, and is not also an input ({len(made)})",
          made == {(o, s) for s, o in net.subject_objects(oe("makesCommodity"))} and {s for s, _ in made} <= members
          and not made & fwd)
    asserts = set(net.subjects(RDF.type, oe("EndUseAssertion")))
    check("the product role and the product links agree",
          {a for a in asserts if (a, oe("productionRole"), Literal("product")) in net}
          == {a for a in asserts if (next(net.objects(a, oe("assertsCommodity"))), next(net.objects(a, oe("assertsIndustry")))) in made})
    pairs = {(next(net.objects(a, oe("assertsCommodity"))), next(net.objects(a, oe("assertsIndustry")))) for a in asserts}
    check(f"every end-use link has an evidence record ({len(asserts)})", bool(asserts) and pairs == fwd | made)
    check("every evidence record cites at least one passage", all(any(net.objects(a, oe("hasEvidence"))) for a in asserts))

    registry = sum(1 for _ in open(GROUND / "htc_id_registry.tsv", encoding="utf-8")) - 1
    docs = sum(1 for l in open(GROUND / "document_attested_concepts.jsonl", encoding="utf-8") if l.strip())
    n_cust = len(set(ext.subjects(oe("attestationBasis"), Literal("customs_enumerated"))))
    n_doc = len(set(ext.subjects(oe("attestationBasis"), Literal("document_attested"))))
    check(f"tier filter: customs_enumerated = registry ({registry})", n_cust == registry, n_cust)
    check(f"tier filter: document_attested = document table ({docs})", n_doc == docs, n_doc)
    led_file = GROUND / "ledger_attested_concepts.jsonl"
    leds = sum(1 for l in open(led_file, encoding="utf-8") if l.strip()) if led_file.exists() else 0
    n_led = len(set(ext.subjects(oe("attestationBasis"), Literal("ledger_attested"))))
    check(f"tier filter: ledger_attested = ledger table ({leds})", n_led == leds, n_led)
    jnl_file = GROUND / "journal_attested_concepts.jsonl"
    jnls = sum(1 for l in open(jnl_file, encoding="utf-8") if l.strip()) if jnl_file.exists() else 0
    n_jnl = len(set(ext.subjects(oe("attestationBasis"), Literal("journal_attested"))))
    check(f"tier filter: journal_attested = journal table ({jnls})", n_jnl == jnls, n_jnl)

    concepts = {s for s in ext.subjects(SKOS.inScheme, scheme) if (s, RDF.type, SKOS.Concept) in ext}
    broader = defaultdict(set)
    for s, o in ext.subject_objects(SKOS.broader):
        broader[s].add(o)
    tops = set(ext.objects(scheme, SKOS.hasTopConcept))
    check("no concept has more than one parent", not [c for c in concepts if len(broader[c]) > 1])
    check("no orphan concepts", not [c for c in concepts if c not in broader and c not in tops])

    def cyclic(c):
        seen, cur = set(), c
        while cur in broader and broader[cur]:
            cur = next(iter(broader[cur]))
            if cur in seen or cur == c:
                return True
            seen.add(cur)
        return False
    check("no cycles in skos:broader", not any(cyclic(c) for c in concepts))
    subjects = set(ext.subjects())
    dangling = {o for _, _, o in ext if isinstance(o, URIRef) and str(o).startswith(str(H)) and o not in subjects}
    check("no dangling local IRIs", not dangling, sorted(dangling)[:3])
    rel = set(ext.subject_objects(SKOS.related))
    check("skos:related is symmetric", all((b, a) in rel for a, b in rel))
    exact = defaultdict(set)
    for s, o in ext.subject_objects(SKOS.exactMatch):
        exact[o].add(s)
    check("no external item is the exactMatch of two concepts", not [o for o, v in exact.items() if len(v) > 1])

    years = [int(o) for p in (oe("firstAttested"), oe("lastAttested")) for o in ext.objects(None, p)]
    check(f"attestation years within 1600–1950 ({min(years)}–{max(years)})", all(1600 <= y <= 1950 for y in years))
    readings = set(ext.subjects(RDF.type, oe("ScopedReading")))
    check(f"every scoped reading points at a registered heading ({len(readings)})",
          all(any(o in concepts for o in ext.objects(r, oe("readingOf"))) for r in readings))

    ttj = ROOT / "layer2_llm" / "ttj" / "ttj_port_commodity.tsv"
    if ttj.exists():
        import csv
        reg_ids = {l.split("\t")[0] for l in open(GROUND / "htc_id_registry.tsv", encoding="utf-8")}
        with open(ROOT / "ports" / "port_gazetteer.tsv", encoding="utf-8", newline="") as fh:
            gaz = list(csv.DictReader(fh, delimiter="\t"))
        port_ids = {r["port_id"] for r in gaz}
        check(f"port gazetteer: {len(gaz):,} ports, identifiers unique", len(port_ids) == len(gaz))
        check("port gazetteer: every Wikidata link names its basis, and every point its source",
              all((not r["wikidata_qid"] or r["link_basis"]) and (not r["lat"] or r["coord_source"]) for r in gaz))
        with open(ROOT / "ports" / "port_name_variants.tsv", encoding="utf-8", newline="") as fh:
            var = list(csv.DictReader(fh, delimiter="\t"))
        names_of = {}
        for v in var:
            names_of.setdefault(v["port_id"], set()).add(v["name_as_recorded"])
        check(f"port name variants: every spelling names its source, and the spellings of each port are those the gazetteer lists ({len(var):,})",
              all(v["source"] for v in var) and all(names_of.get(r["port_id"], set()) == set(r["names_as_recorded"].split(" | ")) for r in gaz))
        with open(ttj, encoding="utf-8", newline="") as fh:
            trows = list(csv.DictReader(fh, delimiter="\t"))
        check(f"timber layer: every row is marked llm_extracted and names a port in the gazetteer ({len(trows):,})",
              all(r["extraction_layer"] == "llm_extracted" and r["port_id"] in port_ids for r in trows))
        check("timber layer: every linked product form names a registered heading and a relation",
              all(r["concept_id"] in reg_ids and r["mapping_relation"] for r in trows if r["concept_id"]))
        with open(ttj.parent / "ttj_routes.tsv", encoding="utf-8", newline="") as fh:
            rrows = list(csv.DictReader(fh, delimiter="\t"))
        check(f"timber layer: both ends of every route are ports in the gazetteer ({len(rrows):,})",
              all(r["origin_port_id"] in port_ids and r["arrival_port_id"] in port_ids for r in rrows))

    arch = ROOT / "layer2_llm" / "archive"
    if (arch / "archive_commodity_years.tsv").exists():
        import csv
        ids = {l.split("\t")[0] for l in open(GROUND / "htc_id_registry.tsv", encoding="utf-8")}
        for tier in ("document_attested_concepts.jsonl", "ledger_attested_concepts.jsonl", "journal_attested_concepts.jsonl"):
            ids |= {json.loads(l)["concept_id"] for l in open(GROUND / tier, encoding="utf-8") if l.strip()}
        with open(arch / "archive_commodity_years.tsv", encoding="utf-8", newline="") as fh:
            arows = list(csv.DictReader(fh, delimiter="\t"))
        check(f"archive layer: every row is marked llm_extracted and names a concept of the vocabulary ({len(arows):,})",
              all(r["extraction_layer"] == "llm_extracted" and r["concept_id"] in ids for r in arows))
        private = {"document_id", "page", "quotation", "archive_reference", "goods_found_in_text"}
        heads = {}
        for f in sorted(arch.glob("*.tsv")):
            with open(f, encoding="utf-8") as fh:
                heads[f.name] = set(next(l for l in fh if not l.startswith("#")).rstrip("\n").split("\t"))
        check("archive layer: no published table carries a page, document, reference or quotation column",
              not any(h & private for h in heads.values()))
        with open(arch / "curated_archive_collections.tsv", encoding="utf-8") as fh:
            included = {r["collection_id"] for r in csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t")
                        if r["action"] == "include"}
        check("archive layer: every row comes from a collection curated as included",
              all(r["collection_id"] in included for r in arows))

    c4 = ROOT / "layer2_llm" / "cust4" / "cust4_observations.tsv.gz"
    if c4.exists():
        import csv
        with gzip.open(c4, "rt", encoding="utf-8", newline="") as fh:
            c4rows = list(csv.DictReader(fh, delimiter="\t"))
        reg_ids = {l.split("\t")[0] for l in open(GROUND / "htc_id_registry.tsv", encoding="utf-8")}
        for tier in ("document_attested_concepts.jsonl", "ledger_attested_concepts.jsonl", "journal_attested_concepts.jsonl"):
            if (GROUND / tier).exists():
                reg_ids |= {json.loads(l)["concept_id"] for l in open(GROUND / tier, encoding="utf-8") if l.strip()}
        ids = [r["record_id"] for r in c4rows]
        check(f"CUST 4 layer: {len(c4rows):,} rows, record ids unique", len(ids) == len(set(ids)))
        check("CUST 4 layer: every row is marked llm_extracted and cites a TNA reference and image number",
              all(r["extraction_layer"] == "llm_extracted" and r["tna_ref"] and r["image_seq"] for r in c4rows))
        check("CUST 4 layer: every row without a ledger page number is flagged ledger_page_not_read",
              all(r["ledger_page"] or "ledger_page_not_read" in r["qa_flags"] for r in c4rows))
        mapped = [r for r in c4rows if r["concept_id"]]
        check(f"CUST 4 layer: every mapped row names a concept of the vocabulary and a basis ({len(mapped):,})",
              all(r["concept_id"] in reg_ids and r["mapping_basis"] and r["mapping_relation"] for r in mapped))
        check("CUST 4 layer: no row is mapped without a recorded basis",
              not [r for r in c4rows if r["mapping_basis"] in ("", "unmapped", "not_commodity", "new_concept_needed") and r["concept_id"]])

    uq = ROOT / "layer2_llm" / "urquhart_1910" / "urquhart_trade_items.tsv"
    if uq.exists():
        import csv
        import re
        with open(uq, encoding="utf-8", newline="") as fh:
            urows = list(csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"))
        with open(ROOT / "ports" / "urquhart_1910_ports.jsonl", encoding="utf-8") as fh:
            uq_ports = {json.loads(l)["urquhart_id"] for l in fh if l.strip()}
        targets = {l.split("\t")[0] for l in open(GROUND / "htc_id_registry.tsv", encoding="utf-8")}
        for tier in ("document_attested_concepts.jsonl", "ledger_attested_concepts.jsonl", "journal_attested_concepts.jsonl"):
            if (GROUND / tier).exists():
                targets |= {json.loads(l)["concept_id"] for l in open(GROUND / tier, encoding="utf-8") if l.strip()}
        with open(GROUND / "commodities_skos.jsonld", encoding="utf-8") as fh:
            for node in json.load(fh)["@graph"]:
                m = re.fullmatch(r"htc:(?:grp|sec)/((?:grp|sec)_\w+)/#concept", node.get("@id", ""))
                if m:
                    targets.add("htc:" + m.group(1))
        check(f"Urquhart trade layer: every row is marked llm_extracted and names a port of the book ({len(urows):,})",
              all(r["extraction_layer"] == "llm_extracted" and r["urquhart_id"] in uq_ports for r in urows))
        linked = [r for r in urows if r["target_id"]]
        check(f"Urquhart trade layer: every linked term names a concept, group or sector of the vocabulary, a basis and a relation ({len(linked):,})",
              all(r["target_id"] in targets and r["mapping_basis"] and r["mapping_relation"] for r in linked))
        check("Urquhart trade layer: no term is linked without a recorded basis",
              not [r for r in urows if r["mapping_basis"] in ("", "unmapped", "unspecific", "not_commodity", "new_concept_needed") and r["target_id"]])

    sp = ROOT / "layer2_llm" / "urquhart_1910" / "cust4_1899_supplying_ports.tsv"
    if sp.exists():
        import csv
        with open(sp, encoding="utf-8", newline="") as fh:
            srows = list(csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"))
        with open(sp.parent / "cust4_1899_flows.tsv", encoding="utf-8", newline="") as fh:
            frows = list(csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"))
        with open(ROOT / "ports" / "urquhart_1910_ports.jsonl", encoding="utf-8") as fh:
            uq_ports = {json.loads(l)["urquhart_id"] for l in fh if l.strip()}
        levels = {"same_concept", "same_commodity", "includes_kind", "term_covers_group", "same_group", "term_covers_sector",
                  "residual_heading_in_group"}
        check(f"CUST 4 1899 supplying ports: every link names a port of Urquhart and a match level ({len(srows):,})",
              all(r["urquhart_id"] in uq_ports and r["match_level"] in levels for r in srows))
        flow_keys = {(r["origin_key"], r["concept_id"], r["ledger_filing"]) for r in frows}
        check(f"CUST 4 1899 supplying ports: every link belongs to a ledger flow, and every flow is listed once ({len(frows):,})",
              all((r["origin_key"], r["concept_id"], r["ledger_filing"]) in flow_keys for r in srows)
              and len(flow_keys) == len(frows))
        web = ROOT / "docs" / "data" / "cust4-supplying-ports.json"
        if web.exists():   # the website's copy: built from these two tables, so it must say the same
            w = json.loads(web.read_text(encoding="utf-8"))
            w_links = [(cid, o, w["ports"][p][0]) for cid, ls in w["links"].items() for o, p, _, _ in ls]
            t_links = {(r["concept_id"], r["origin_key"], r["urquhart_id"].replace("urquhart1910:", "")) for r in srows}
            check(f"CUST 4 1899 supplying ports: the website's copy matches the tables ({len(w_links):,} links)",
                  w["year"] == frows[0]["year"] and len(set(w_links)) == len(w_links) == len(t_links)
                  and {(c, p) for c, _, p in w_links} == {(c, p) for c, _, p in t_links}
                  and sum(len(f) for f in w["flows"].values()) == len({(r["origin_key"], r["concept_id"]) for r in frows}))

    # Urquhart's 1st (1869), 3rd (1875) and 7th (1892) editions, each linked to his 14th (1910)
    # and through it to the gazetteer
    for ed in ("1869", "1875", "1892"):
        led = ROOT / "ports" / f"urquhart_{ed}_links.tsv"
        if not led.exists():
            continue
        import csv
        with open(led, encoding="utf-8", newline="") as fh:
            lrows = list(csv.DictReader((l for l in fh if not l.startswith("#")), delimiter="\t"))
        with open(ROOT / "ports" / f"urquhart_{ed}_ports.jsonl", encoding="utf-8") as fh:
            ped = {json.loads(l)["urquhart_id"] for l in fh if l.strip()}
        with open(ROOT / "ports" / "urquhart_1910_ports.jsonl", encoding="utf-8") as fh:
            p10 = {json.loads(l)["urquhart_id"] for l in fh if l.strip()}
        with open(ROOT / "ports" / "port_gazetteer.tsv", encoding="utf-8", newline="") as fh:
            gz = {r["urquhart_1910_id"]: (r["port_id"], r["wikidata_qid"]) for r in csv.DictReader(fh, delimiter="\t") if r["urquhart_1910_id"]}
        linking = {"same_name_in_chapter_countries", "heading_names_several_ports", "same_name_and_colony",
                   "nearest_of_same_name", "similar_name_in_chapter_countries", "same_name_position_disagrees",
                   "curated"}
        unlinked = {"not_linked", "curated_not_linked"}
        idc = f"urquhart{ed}_id"
        check(f"Urquhart {ed} ports: every port of the {ed} extraction has a row, and no other port ({len(ped):,})",
              {r[idc] for r in lrows} == ped)
        check(f"Urquhart {ed} ports: every link names a port of the 1910 edition and a basis ({len(lrows):,} rows)",
              all((r["link_basis"] in linking and r["urquhart1910_id"] in p10)
                  or (r["link_basis"] in unlinked and not r["urquhart1910_id"]) for r in lrows))
        check(f"Urquhart {ed} ports: a link's gazetteer port and Wikidata item are those of its 1910 port",
              all((r["port_id"], r["wikidata_qid"]) == gz.get(r["urquhart1910_id"], ("", "")) for r in lrows))
        check(f"Urquhart {ed} ports: every hand-curated row gives its reason",
              all(r["curated_rationale"].strip() for r in lrows if r["link_basis"].startswith("curated")))

    from verify_entity_pages import verify_pages
    verify_pages(man, ext, net, check)

    print(f"\n{'ALL CHECKS PASSED' if not FAIL else str(len(FAIL)) + ' CHECK(S) FAILED: ' + '; '.join(FAIL)}")
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    main()
