"""Export the v5 industry ontology as RDF (Turtle and JSON-LD), following migration/inputs/v5_ontology_sketch.ttl.

    python3 industry_ontology/export_rdf.py            # the seven-process pilot -> build/v5_pilot.ttl, .jsonld
    python3 industry_ontology/export_rdf.py --all      # every process -> build/v5_all.ttl, .jsonld

Layers (LOD_RELEASE_PLAN.md): vocabulary (trades, processes, materials, slices) and evidence (one assertion per link
and material, one quote per link). Draft hypotheses are not exported. Reuses the published model where it exists
(EndUseAssertion, EvidenceQuote, assertsCommodity, assertsIndustry, productionRole, reviewStatus, hasEvidence,
quoteText, retrievalMode; commodity concepts under id/) and the sketch's v5 terms otherwise.

IRI patterns (accepted by the user 2026-12-17; nothing is published yet): all in iri(). Processes, trades, sectors,
materials, material families and slices are concepts under ontology/<kind>_<id>/#concept; assertions are keyed by link
id, ontology/v5_assertion/<key>/#resource, where the key comes from curated_v5_iri_register.tsv (iri_register.py): the
first material of a link has the bare link id, later ones __m2, __m3 in the order they were added (not their position),
and each quote text its own __qN. Superseded and withdrawn keys are written to <stem>_retired.ttl as deprecated
resources pointing to their replacement. Once published these are permanent: a process or material id is never renamed
without a row in curated_v5_retired_ids.tsv, and a link id is never reused (curated_v5_withdrawn_links.tsv).
Rules kept from the sketch: no role unless the quote states it (role_basis "draft" -> no productionRole or
inputRelation, for inputs and outputs alike; a transformed input is not ranked primary_feedstock); no origin
unless stated (place_scope stays a note, not supplyOrigin); one preferred quote per assertion.
"""
import argparse
import csv
import gzip
import re
import sys
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eligibility import SLICE_FROM, dating, why_not  # noqa: E402
from iri_register import qhash  # noqa: E402
import reviews as review_log  # noqa: E402

CUR = HERE / "curated"
SKETCH = HERE / "migration" / "inputs" / "v5_ontology_sketch.ttl"
PUBLISHED = HERE.parent / "docs" / "data" / "global-ghost-acres.ttl.gz"
OUT = HERE / "build"
BASE = "https://jimclifford.ca/spark-drive-archive/"
CRM = Namespace("http://www.cidoc-crm.org/cidoc-crm/")
PILOT = ["proc:brewing", "proc:lime_burning", "proc:iron_smelting", "proc:grain_milling",
         "proc:worsted_alpaca_mohair_spinning", "proc:soap_making", "proc:soft_soap_boiling", "proc:tanning"]
SLICES = {"s1797": ("to 1819 (baseline c. 1797)", "1768/1819"), "s1840": ("to 1869 (baseline c. 1840-1860)", "1820/1869"), "s1890": ("1870-1899 (c. 1890)", "1870/1899"),
          "s1907": ("1900 on (1907 Census of Production)", "1900/1912")}
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
slug = lambda cid: cid.split(":", 1)[1]


def iri(kind, key):
    """Every IRI pattern in one place (accepted 2026-12-17; permanent once published)."""
    if kind == "term":           # model terms: published pattern ontology/<Name>/#resource
        return URIRef(f"{BASE}ontology/{key}/#resource")
    if kind == "trade":
        return URIRef(f"{BASE}ontology/trade_{slug(key)}/#concept")
    if kind == "sector":
        return URIRef(f"{BASE}ontology/sector_{slug(key)}/#concept")
    if kind == "process":
        return URIRef(f"{BASE}ontology/proc_{slug(key)}/#concept")
    if kind == "material":
        return URIRef(f"{BASE}ontology/mat_{slug(key)}/#concept")
    if kind == "family":
        return URIRef(f"{BASE}ontology/matfam_{key}/#concept")
    if kind == "slice":
        return URIRef(f"{BASE}ontology/slice_{key}/#concept")
    if kind in ("assertion", "evidence"):   # key from curated_v5_iri_register.tsv, never from a position
        return URIRef(f"{BASE}ontology/v5_assertion/{key}/#resource")
    if kind == "commodity":      # published commodity concepts (docs/identifier-crosswalk.tsv)
        c = slug(key)
        if re.fullmatch(r"\d{4}", c):
            return URIRef(f"{BASE}id/{c[:2]}/{c}/#concept")
        tier = c.split("_", 1)[0]
        return URIRef(f"{BASE}id/{tier}/{c}/#concept")
    raise ValueError(kind)


T = lambda name: iri("term", name)
# Roles. An input the reader found transformed into the product is not thereby the primary feedstock (round-three
# review, 2026-12-17): it gets no productionRole, only inputRelation "transforms". primary_feedstock needs a quote that
# ranks the material first; none in the curated links does yet.
ROLE = {("input", "uses_as_auxiliary"): "auxiliary", ("output", "main"): "product", ("output", "by_product"): "by_product"}
INPUT_RELATION = {"transforms": "transforms", "uses_as_auxiliary": "auxiliary"}
MODE = {"census_return": "table_heading", "directory": "directory_entry"}
# crosswalk relations read from the material to the heading (migration/mapping_direction.py)
MAP = {"same_goods": SKOS.closeMatch, "narrower": SKOS.narrowMatch, "aggregate": SKOS.broadMatch,
       "joint_heading": SKOS.relatedMatch, "related": SKOS.relatedMatch}
FUNC = {"processing": "fn_processing", "assembly": "fn_assembly", "extraction": "fn_extraction",
        "utility_service": "fn_utility_service", "cultivation_husbandry": "fn_cultivation_husbandry"}
DEV = {"established": "dev_established", "newly_introduced": "dev_new", "undetermined": "dev_undetermined",
       "mechanized": "dev_mechanized", "expanded": "dev_expanded"}


# Claim status (round-three review): what an assertion licenses. The default export holds the first four; the audit file
# (<stem>_audit.ttl) holds links that do not count for their slice and unresolved ones, with their reasons and quotes.
AUDIT = {"not_counted", "unresolved"}


def claim_status(reason, rv):
    if reason:
        return "not_counted"
    g = rv["grade"] if rv else ""
    return {"B": "situated_british_practice", "C": "census_context", "T": "technical_relationship",
            "U": "unresolved", "": "unreviewed"}[g]


# Review status vocabulary, version 2026-12-17 (no value without a logged check):
#   reviewed_pilot        a logged review event sets the grade (curated_v5_link_reviews.tsv)
#   quote_matched_ocr     no review; the quote was matched string for string in the OCR (logged in quote_checked)
#   quote_read_by_model   no review; a model read the quote off the OCR page (logged)
#   quote_check_unlogged  no review, and no logged check of the quote
REVIEW_STATUS_VERSION = "2026-12-17"


def quote_status(checked):
    if checked.startswith("ocr_exact_") or checked == "v4_ocr":
        return "quote_matched_ocr", "mechanical"
    if checked.startswith("ocr_read_") or checked.startswith("eb_text_"):
        return "quote_read_by_model", "model_reviewed"
    return "quote_check_unlogged", "none"


def clean_quote(q):
    q = re.sub(r"</t[dh]>\s*<t[dh]>", " | ", q)
    q = re.sub(r"<[^>]+>", " ", q).replace("*", "")
    return re.sub(r"\s+", " ", q).strip()


def declare_terms(g, also=None):
    """Every model term the export (and its audit file, `also`) uses is either published already or declared in g from
    the sketch."""
    published = {s for s in Graph().parse(data=gzip.decompress(PUBLISHED.read_bytes()), format="turtle").subjects()}
    sketch = Graph().parse(SKETCH, format="turtle", publicID=BASE)
    used = set(g.predicates()) | set(g.objects(None, RDF.type))
    if also is not None:
        used |= set(also.predicates()) | set(also.objects(None, RDF.type))
    defined = set(g.subjects())
    for term in sorted(t for t in used if str(t).startswith(BASE + "ontology/")):
        if term in published or term in defined:
            continue
        triples = list(sketch.triples((term, None, None)))
        if not triples:
            raise SystemExit(f"{term} is used but neither published nor defined in the sketch")
        for t in triples:
            g.add(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    trades = {t["trade_id"]: t for t in rd(CUR / "curated_v5_trades.tsv")}
    sectors = {s["sector_id"]: s for s in rd(CUR / "curated_v5_sectors.tsv")}
    procs = {p["process_id"]: p for p in rd(CUR / "curated_v5_processes.tsv")}
    mats = {m["material_id"]: m for m in rd(CUR / "curated_v5_materials.tsv")}
    defs = {d["concept_id"]: d for d in rd(CUR / "curated_v5_definitions.tsv")}
    reviews = review_log.current()          # latest event per link, by round order; never an E
    history = review_log.history()
    xwalk = rd(CUR / "curated_v5_material_commodity_crosswalk.tsv")
    links = rd(CUR / "curated_v5_links.tsv")
    register = rd(CUR / "curated_v5_iri_register.tsv")
    akey = {(r["link_id"], r["material_id"]): r["key"] for r in register if r["kind"] == "assertion" and r["status"] == "current"}
    qkey = {r["link_id"]: r for r in register if r["kind"] == "evidence" and r["status"] == "current"}
    if a.all:
        keep = links
    else:
        keep = [l for l in links if l["process_id"] in PILOT or l["link_id"] in reviews]

    g = Graph()
    g.bind("skos", SKOS); g.bind("dcterms", DCTERMS); g.bind("crm", CRM); g.bind("owl", OWL)
    add = g.add

    # --- vocabulary: schemes, slices -----------------------------------------------------------------------
    schemes = {k: iri("term", f"{k}_scheme") for k in ("trade", "process", "material", "slice", "function",
                                                       "development")}
    for k, s in schemes.items():
        add((s, RDF.type, SKOS.ConceptScheme))
        plural = {"process": "processes", "function": "production functions", "development": "historical developments"}
        add((s, RDFS.label, Literal(f"Global Ghost Acres v5 {plural.get(k, k + 's')}", lang="en")))
    for s, (label, span) in SLICES.items():
        c = iri("slice", s)
        add((c, RDF.type, SKOS.Concept)); add((c, SKOS.inScheme, schemes["slice"]))
        add((c, SKOS.prefLabel, Literal(label, lang="en"))); add((c, DCTERMS.temporal, Literal(span)))
        add((c, SKOS.notation, Literal(s)))
    for term, label in [("exclusionNote", "what the concept excludes, and the neighbouring concepts to use instead"),
                        ("countsForSlice", "whether the assertion counts as evidence for its slice"),
                        ("notCountedReason", "why the assertion does not count for its slice"),
                        ("practiceStatus", "practice the passage describes: former, failed, proposed, possible, declining (still in use, less than before)"),
                        ("placeNote", "place as the passage gives it (not grounded)"),
                        ("periodNote", "period the passage describes, when it differs from the printing"),
                        ("inputRelation", "how the passage has the input used: transformed into the product, or "
                                          "auxiliary to the work (not a rank: primary_feedstock needs a quote that ranks it)"),
                        ("firstPrintedYear", "year of the earliest printing found of the same wording or claim"),
                        ("firstPrintedIn", "the earliest printing found of the same wording or claim"),
                        ("describedPeriod", "when the practice is said to occur, as the passage gives it "
                                            "(intervals; 'to 1861' has no lower bound)"),
                        ("datingBasis", "stated in the passage, inferred from the first printing, upper bound only, "
                                        "or undated retrospective"),
                        ("claimStatus", "what the assertion licenses: situated_british_practice, census_context, "
                                        "technical_relationship, unreviewed; in the audit file not_counted or unresolved"),
                        ("reviewMethod", "how the review status was reached: mechanical, model_reviewed, "
                                         "human_adjudicated, none"),
                        ("reviewGrade", "pilot review grade: B, C, T, U or E (Astra codebook, 2026-12-16)"),
                        ("printingYear", "year of the printing the quote is taken from")]:
        add((T(term), RDF.type, OWL.AnnotationProperty if term == "exclusionNote" else OWL.DatatypeProperty))
        add((T(term), RDFS.label, Literal(label, lang="en")))
    add((T("exclusionNote"), RDFS.subPropertyOf, SKOS.note))

    used_p = {l["process_id"] for l in keep if l["process_id"]}
    used_t = ({l["trade_id"] for l in keep} | {procs[p]["home_trade_id"] for p in used_p}) - {""}
    used_m = {m.strip() for l in keep for m in l["material_ids"].split(";") if m.strip()}

    def defs_for(node, cid):
        d = defs.get(cid)
        if not d:
            return
        add((node, SKOS.definition, Literal(d["definition"], lang="en")))
        if d["scope_note"]:
            add((node, SKOS.scopeNote, Literal(d["scope_note"], lang="en")))
        if d["exclusion_note"]:
            add((node, T("exclusionNote"), Literal(d["exclusion_note"], lang="en")))
        for lab in filter(None, (x.strip() for x in d["alt_labels"].split(";"))):
            add((node, SKOS.altLabel, Literal(lab, lang="en")))
        for lab in filter(None, (x.strip() for x in d["hidden_labels"].split(";"))):
            add((node, SKOS.hiddenLabel, Literal(lab, lang="en")))
        add((node, DCTERMS.source, Literal(d["definition_basis"])))

    for sid in {trades[t]["sector_id"] for t in used_t}:
        c = iri("sector", sid); s = sectors[sid]
        add((c, RDF.type, SKOS.Concept)); add((c, RDF.type, CRM.E55_Type)); add((c, SKOS.inScheme, schemes["trade"]))
        add((c, SKOS.topConceptOf, schemes["trade"]))
        add((c, SKOS.prefLabel, Literal(f"{s['sector_label']} (section {s['section']})", lang="en")))
    for tid in used_t:
        t = trades[tid]; c = iri("trade", tid)
        add((c, RDF.type, SKOS.Concept)); add((c, RDF.type, CRM.E55_Type)); add((c, SKOS.inScheme, schemes["trade"]))
        add((c, SKOS.prefLabel, Literal(t["trade_label"], lang="en")))
        add((c, SKOS.broader, iri("sector", t["sector_id"])))
        add((c, T("censusStatus"), Literal(t["census_status"])))
        defs_for(c, tid)
    for pid in used_p:
        p = procs[pid]; c = iri("process", pid)
        add((c, RDF.type, SKOS.Concept)); add((c, RDF.type, CRM.E55_Type)); add((c, SKOS.inScheme, schemes["process"]))
        add((c, SKOS.prefLabel, Literal(p["process_label"], lang="en")))
        if p["home_trade_id"]:
            add((c, T("carriedOnIn"), iri("trade", p["home_trade_id"])))
        for v in p["production_function"].split(";"):
            if v.strip() in FUNC:
                add((c, T("productionFunction"), URIRef(f"{BASE}ontology/{FUNC[v.strip()]}/#concept")))
        for v in p["historical_development"].split(";"):
            if v.strip() in DEV:
                add((c, T("historicalDevelopment"), URIRef(f"{BASE}ontology/{DEV[v.strip()]}/#concept")))
        basis = "; ".join(x for x in (p["function_basis"], p["development_basis"]) if x) or "proposed"
        add((c, T("classificationBasis"), Literal(basis)))
        for cs in filter(None, p["census_status"].split(";")):
            add((c, T("censusStatus"), Literal(cs.strip())))
        defs_for(c, pid)
    for code in set(FUNC.values()) | set(DEV.values()):
        c = URIRef(f"{BASE}ontology/{code}/#concept")
        add((c, RDF.type, SKOS.Concept)); add((c, RDF.type, CRM.E55_Type))
        add((c, SKOS.inScheme, schemes["function" if code.startswith("fn_") else "development"]))
        add((c, SKOS.prefLabel, Literal(code.split("_", 1)[1].replace("_", " "), lang="en")))
    for fam in {mats[m]["family"] for m in used_m}:
        c = iri("family", fam)
        add((c, RDF.type, SKOS.Concept)); add((c, SKOS.inScheme, schemes["material"]))
        add((c, SKOS.topConceptOf, schemes["material"]))
        add((c, SKOS.prefLabel, Literal(fam.replace("_", " "), lang="en")))
    for mid in used_m:
        m = mats[mid]; c = iri("material", mid)
        add((c, RDF.type, SKOS.Concept)); add((c, RDF.type, CRM.E55_Type)); add((c, SKOS.inScheme, schemes["material"]))
        add((c, SKOS.prefLabel, Literal(m["material_label"], lang="en")))
        add((c, SKOS.broader, iri("family", m["family"])))
        if m["note"]:
            add((c, SKOS.editorialNote, Literal(m["note"], lang="en")))
        defs_for(c, mid)
    for x in xwalk:
        if x["relation"] not in MAP:
            sys.exit(f"crosswalk relation {x['relation']!r} ({x['material_id']} {x['concept_id']}) has no SKOS mapping")
        if x["material_id"] in used_m:
            add((iri("material", x["material_id"]), MAP[x["relation"]], iri("commodity", x["concept_id"])))
            if x["relation"] == "joint_heading":
                # SKOS has no predicate for "one of several goods entered together under this heading", so a joint
                # heading and a merely related one would both be skos:relatedMatch. The published isCombinedInConcept
                # keeps them apart: a value under the heading is not all this material's (Tallow and Stearine).
                add((iri("material", x["material_id"]), T("isCombinedInConcept"), iri("commodity", x["concept_id"])))

    # --- evidence: one assertion per link and material, one quote per link -------------------------------
    n_ass = 0; n_audit = 0
    au = Graph()   # the audit file: links that do not count, and unresolved (U) ones
    for l in keep:
        lid = l["link_id"]; out = l["direction"] == "output"
        reason = why_not(l); rv = reviews.get(lid)
        status = claim_status(reason, rv)
        put = (au if status in AUDIT else g).add
        if lid not in qkey or qkey[lid]["quote_sha1"] != qhash(l["quote"]):
            sys.exit(f"{lid}: quote not in curated_v5_iri_register.tsv; run iri_register.py first")
        ev = iri("evidence", qkey[lid]["key"])
        put((ev, RDF.type, T("EvidenceQuote")))
        put((ev, T("quoteText"), Literal(clean_quote(l["quote"]), lang="en")))
        put((ev, DCTERMS.bibliographicCitation, Literal(l["source_citation"])))
        put((ev, T("retrievalMode"), Literal(MODE.get(l["evidence_kind"], "direct_sentence"))))
        put((ev, T("evidenceSlice"), iri("slice", l["slice"])))
        if re.fullmatch(r"\d{4}", l["source_year"]):
            put((ev, T("printingYear"), Literal(l["source_year"], datatype=XSD.gYear)))
        else:
            put((ev, T("printingYear"), Literal(l["source_year"])))
        dt = dating(l)
        if dt["first_work"] or (dt["first_from"] and dt["first_from"] != dt["printed_from"]):
            if dt["first_from"]:
                put((ev, T("firstPrintedYear"), Literal(str(dt["first_from"]), datatype=XSD.gYear)))
            put((ev, T("firstPrintedIn"), Literal(dt["first_work"] or f"an earlier printing ({dt['first_from']})")))
        where = procs[l["process_id"]]["process_label"] if l["process_id"] else trades[l["trade_id"]]["trade_label"]
        put((ev, RDFS.label, Literal(f"Evidence for {where}, {SLICES[l['slice']][0]} ({lid}): {l['source_citation']}",
                                     lang="en")))
        for mid in (m.strip() for m in l["material_ids"].split(";") if m.strip()):
            if (lid, mid) not in akey:
                sys.exit(f"{lid} {mid}: not in curated_v5_iri_register.tsv; run iri_register.py first")
            s = iri("assertion", akey[(lid, mid)]); n_ass += 1
            put((s, RDF.type, T("ProcessOutputAssertion" if out else "EndUseAssertion")))
            put((s, RDFS.label, Literal(f"{mats[mid]['material_label']} {'from' if out else 'in'} {where}, "
                                        f"{SLICES[l['slice']][0]} ({lid})", lang="en")))
            put((s, DCTERMS.identifier, Literal(lid)))
            if l["process_id"]:
                put((s, T("assertsProcess"), iri("process", l["process_id"])))
            if l["trade_id"]:
                put((s, T("assertsIndustry"), iri("trade", l["trade_id"])))
            put((s, T("assertsCommodity"), iri("material", mid)))
            put((s, T("assertionSlice"), iri("slice", l["slice"])))
            role = ROLE.get(("output", l["yield_kind"]) if out else ("input", l["relation"]))
            if role and l["role_basis"] != "draft":
                put((s, T("productionRole"), Literal(role)))
            if not out and l["role_basis"] != "draft" and l["relation"] in INPUT_RELATION:
                put((s, T("inputRelation"), Literal(INPUT_RELATION[l["relation"]])))
            put((s, T("preferredEvidence"), ev)); put((s, T("hasEvidence"), ev))
            put((s, T("countsForSlice"), Literal(not reason)))
            if reason:
                put((s, T("notCountedReason"), Literal(reason)))
            if l["practice"]:
                put((s, T("practiceStatus"), Literal(l["practice"])))
            if l["place_scope"]:
                put((s, T("placeNote"), Literal(l["place_scope"])))
            if l["year_scope"]:
                put((s, T("periodNote"), Literal(l["year_scope"])))
            put((s, T("claimStatus"), Literal(status)))
            put((s, T("describedPeriod"), Literal("; ".join(
                (f"{f}" if f == t else f"{f}-{t}" if f is not None else f"to {t}") + (" (continuing)" if c else "")
                for f, t, c in dt["described"]) or "not dated")))
            put((s, T("datingBasis"), Literal(dt["described_basis"])))
            if rv:
                put((s, T("reviewStatus"), Literal("reviewed_pilot")))
                put((s, T("reviewMethod"), Literal(rv["method"])))
                put((s, T("reviewGrade"), Literal(rv["grade"])))
                for e in history[lid]:
                    put((s, SKOS.editorialNote, Literal(
                        f"Review {e['review_round']} ({e['method']}, {e['reviewer']}, {e['reviewed_on']}) of "
                        f"{e['target_version']}: {e['grade']}; {e['finding']}" + (f"; action: {e['action']}" if e['action'] else ""),
                        lang="en")))
            else:
                st, how = quote_status(l["quote_checked"])
                put((s, T("reviewStatus"), Literal(st)))
                put((s, T("reviewMethod"), Literal(how)))
        n_audit += status in AUDIT

    declare_terms(g, au)
    OUT.mkdir(exist_ok=True)
    stem = OUT / ("v5_all" if a.all else "v5_pilot")
    g.serialize(stem.with_suffix(".ttl"), format="turtle", base=BASE)
    g.serialize(stem.with_suffix(".jsonld"), format="json-ld", auto_compact=True)
    # tombstones: keys of links in this export that no longer name current content
    t = Graph(); t.bind("owl", OWL); t.bind("dcterms", DCTERMS)
    scope = {l["link_id"] for l in keep} | ({r["link_id"] for r in register} if a.all else set())
    n_tomb = 0
    for r in register:
        if r["status"] == "current" or r["link_id"] not in scope:
            continue
        x = iri(r["kind"], r["key"]); n_tomb += 1
        t.add((x, OWL.deprecated, Literal(True)))
        t.add((x, DCTERMS.identifier, Literal(r["key"])))
        t.add((x, RDFS.comment, Literal(f"{r['status'].capitalize()} {r['changed_on']}: {r['note']}", lang="en")))
        if r["replaced_by"]:
            t.add((x, DCTERMS.isReplacedBy, iri(r["kind"], r["replaced_by"])))
    t.serialize(OUT / f"{stem.name}_retired.ttl", format="turtle", base=BASE)
    au.serialize(OUT / f"{stem.name}_audit.ttl", format="turtle", base=BASE)
    print(f"{stem.name}_audit.ttl: {len(au)} triples; links not counted or unresolved: {n_audit}")
    print(f"{stem.name}_retired.ttl: {n_tomb} retired keys")
    print(f"{stem.with_suffix('.ttl')}: {len(g)} triples; {len(keep)} links -> {n_ass} assertions; "
          f"{len(used_p)} processes, {len(used_t)} trades, {len(used_m)} materials")


if __name__ == "__main__":
    main()
