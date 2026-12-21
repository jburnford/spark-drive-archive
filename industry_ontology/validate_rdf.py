"""Validate the v5 RDF export (build/v5_pilot.ttl by default; pass another path to check it).

    python3 industry_ontology/validate_rdf.py [build/v5_all.ttl]
    python3 industry_ontology/validate_rdf.py --mutations   # each review mutation must fail; controls must pass

Runs, without extra packages:
  - the rules of migration/inputs/v5_shapes.ttl, written out in rdflib (assertions, outputs, evidence, processes, trades);
  - round trip: the JSON-LD beside the Turtle parses to the same graph;
  - dangling references: every v5 concept an assertion or concept points to is declared in the file, and every
    published commodity concept it maps to exists in docs/data/global-ghost-acres.ttl.gz;
  - hierarchy: no cycles in skos:broader.
Then runs pyshacl with the shapes file when pyshacl is installed (the user installs it: pip is theirs to run).
Exit status 1 on any failure.
"""
import gzip
import re
import sys
from collections import defaultdict
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
BASE = "https://jimclifford.ca/spark-drive-archive/"
T = lambda n: URIRef(f"{BASE}ontology/{n}/#resource")
PUBLISHED = HERE.parent / "docs" / "data" / "global-ghost-acres.ttl.gz"
SHAPES = HERE / "migration" / "inputs" / "v5_shapes.ttl"
ROLES_IN = {"primary_feedstock", "auxiliary", "fuel"}
ROLES_OUT = {"product", "by_product", "waste_sold"}
CLAIMS = {"situated_british_practice", "census_context", "technical_relationship", "unreviewed", "not_counted", "unresolved"}
AUDIT = {"not_counted", "unresolved"}
MODES = {"direct_sentence", "essay_context", "table_heading", "map_label", "directory_entry"}

fails = []


def fail(msg):
    fails.append(msg)


A_PROPS = ("assertsProcess", "assertsIndustry", "assertsCommodity", "assertionSlice", "countsForSlice",
           "preferredEvidence")


def run(g, jl=None, shacl=True):
    """All checks on graph g; returns the list of failures (and the assertion and quote counts)."""
    fails.clear()
    objs = lambda s, p: list(g.objects(s, p))

    # --- assertions (DatedAssertionShape, OutputAssertionShape) --------------------------------------------
    # every v5 assertion, by class or by any assertion property, so dropping one property cannot hide a record
    assertions = (set(g.subjects(RDF.type, T("EndUseAssertion"))) | set(g.subjects(RDF.type, T("ProcessOutputAssertion")))
                  | {x for p in A_PROPS for x in g.subjects(T(p), None)})
    for s in assertions:
        n = s.n3()
        for p, lo, hi in [("assertsCommodity", 1, 1), ("preferredEvidence", 1, 1), ("assertionSlice", 1, 1)]:
            k = len(objs(s, T(p)))
            if not lo <= k <= hi:
                fail(f"{n}: {k} x {p}")
        if not objs(s, RDFS.label):
            fail(f"{n}: no label")
        if not (objs(s, T("assertsProcess")) or objs(s, T("assertsIndustry"))):
            fail(f"{n}: neither process nor trade")
        out = (s, RDF.type, T("ProcessOutputAssertion")) in g
        for r in objs(s, T("productionRole")):
            if str(r) not in (ROLES_OUT if out else ROLES_IN):
                fail(f"{n}: role {r} on an {'output' if out else 'input'}")
        sl = objs(s, T("assertionSlice"))
        for q in objs(s, T("preferredEvidence")):
            if objs(q, T("evidenceSlice")) != sl:
                fail(f"{n}: preferred quote from another slice")
        cs = objs(s, T("countsForSlice"))
        if len(cs) != 1:
            fail(f"{n}: countsForSlice missing")
        elif not cs[0].toPython() and not objs(s, T("notCountedReason")):
            fail(f"{n}: not counted without a reason")
        elif cs[0].toPython() and objs(s, T("notCountedReason")):
            fail(f"{n}: counted, yet with a reason not to count")
        if not objs(s, T("hasEvidence")) or any(q not in objs(s, T("hasEvidence")) for q in objs(s, T("preferredEvidence"))):
            fail(f"{n}: preferred quote not among its quotes")
        st = objs(s, T("claimStatus"))
        if len(st) != 1 or str(st[0]) not in CLAIMS:
            fail(f"{n}: claimStatus {st}")
        elif (str(st[0]) == "not_counted") != (cs[:1] and not cs[0].toPython()):
            fail(f"{n}: claimStatus {st[0]} disagrees with countsForSlice")
        if len(objs(s, T("reviewMethod"))) != 1:
            fail(f"{n}: reviewMethod")
        if not objs(s, T("reviewStatus")):
            fail(f"{n}: no review status")

    # --- evidence (EvidenceQuoteShape) ----------------------------------------------------------------------
    quotes = (set(g.objects(None, T("preferredEvidence"))) | set(g.objects(None, T("hasEvidence")))
              | set(g.subjects(RDF.type, T("EvidenceQuote"))) | set(g.subjects(T("quoteText"), None))
              | set(g.subjects(T("evidenceSlice"), None)))
    for q in quotes:
        n = q.n3()
        if len(objs(q, T("quoteText"))) != 1 or not str(objs(q, T("quoteText"))[0]).strip():
            fail(f"{n}: quote text")
        if not objs(q, URIRef("http://purl.org/dc/terms/bibliographicCitation")):
            fail(f"{n}: no citation")
        m = objs(q, T("retrievalMode"))
        if len(m) != 1 or str(m[0]) not in MODES:
            fail(f"{n}: retrieval mode {m}")
        if len(objs(q, T("evidenceSlice"))) != 1:
            fail(f"{n}: evidence slice")
        if "Cd. 6320" in str((objs(q, URIRef("http://purl.org/dc/terms/bibliographicCitation")) or [""])[0]):
            if len(str(objs(q, T("quoteText"))[0]).split()) > 60:
                fail(f"{n}: Cd. 6320 quote over 60 words")

    # --- processes and trades (ProcessShape, TradeShape) ------------------------------------------------------
    for p in set(g.subjects(T("carriedOnIn"), None)):
        n = p.n3()
        for prop in ("productionFunction", "historicalDevelopment", "classificationBasis"):
            if not objs(p, T(prop)):
                fail(f"{n}: no {prop}")
        if len(objs(p, T("carriedOnIn"))) != 1:
            fail(f"{n}: carriedOnIn count")
        if objs(p, SKOS.broader) or objs(p, SKOS.narrowMatch):
            fail(f"{n}: process with broader or narrowMatch")
        for v in objs(p, T("censusStatus")):
            if str(v) not in {"historical", "overseas", "to_place"}:
                fail(f"{n}: censusStatus {v}")
    for t in set(g.objects(None, T("carriedOnIn"))) | set(g.objects(None, T("assertsIndustry"))):
        n = t.n3()
        if len(objs(t, SKOS.broader)) != 1:
            fail(f"{n}: trade without one broader section")
        cs = objs(t, T("censusStatus"))
        if len(cs) != 1 or str(cs[0]) not in {"in_cop", "merged", "outside_cop"}:
            fail(f"{n}: trade censusStatus {cs}")

    # --- every concept used has a label in this file; every prefLabel concept has a scheme ------------------
    used = set()
    for p in ("assertsProcess", "assertsIndustry", "assertsCommodity", "assertionSlice", "carriedOnIn",
              "productionFunction", "historicalDevelopment", "evidenceSlice"):
        used |= set(g.objects(None, T(p)))
    used |= set(g.objects(None, SKOS.broader))
    for c in used:
        if not objs(c, SKOS.prefLabel):
            fail(f"dangling: {c.n3()} has no prefLabel in the file")
    for c in set(g.subjects(SKOS.prefLabel, None)):
        if (c, RDF.type, SKOS.Concept) in g and not objs(c, SKOS.inScheme):
            fail(f"{c.n3()}: concept without a scheme")

    # --- mapped commodity concepts exist in the published dump --------------------------------------------------
    # --- mapping direction: each material-to-heading link has the predicate its crosswalk relation calls for ------
    # (written out here, not imported from the exporter, so a wrong exporter map fails)
    import csv
    from export_rdf import iri
    want = {"same_goods": SKOS.closeMatch, "narrower": SKOS.narrowMatch, "aggregate": SKOS.broadMatch,
            "joint_heading": SKOS.relatedMatch, "related": SKOS.relatedMatch}
    skos_maps = (SKOS.closeMatch, SKOS.narrowMatch, SKOS.broadMatch, SKOS.relatedMatch, SKOS.exactMatch)
    xw = HERE / "curated" / "curated_v5_material_commodity_crosswalk.tsv"
    for x in csv.DictReader(open(xw, encoding="utf-8"), delimiter="\t"):
        m, c = iri("material", x["material_id"]), iri("commodity", x["concept_id"])
        got = [p for p in skos_maps if (m, p, c) in g]
        if (m, RDF.type, SKOS.Concept) in g and got != [want[x["relation"]]]:
            fail(f"{x['material_id']} -> {x['concept_id']}: {x['relation']} exported as {[p.n3() for p in got]}")
        # a joint heading, and only a joint heading, also says the material is one of the goods combined in it
        joint = (m, URIRef(BASE + "ontology/isCombinedInConcept/#resource"), c) in g
        if (m, RDF.type, SKOS.Concept) in g and joint != (x["relation"] == "joint_heading"):
            fail(f"{x['material_id']} -> {x['concept_id']}: {x['relation']} "
                 f"{'has' if joint else 'lacks'} isCombinedInConcept")

    mapped = {o for p in (SKOS.closeMatch, SKOS.narrowMatch, SKOS.broadMatch, SKOS.relatedMatch, SKOS.exactMatch)
              for o in g.objects(None, p) if str(o).startswith(BASE + "id/")}
    if mapped:
        published = set()
        rx = re.compile(r"<(id/[^>]+/#concept)>\s+a\s")
        with gzip.open(PUBLISHED, "rt", encoding="utf-8") as f:
            for line in f:
                m = rx.match(line)
                if m:
                    published.add(BASE + m.group(1))
        for o in mapped:
            if str(o) not in published:
                fail(f"mapping to {o.n3()} not in the published dump")

    # --- broader cycles ----------------------------------------------------------------------------------------
    up = defaultdict(set)
    for s, o in g.subject_objects(SKOS.broader):
        up[s].add(o)
    for start in list(up):
        seen, stack = set(), [start]
        while stack:
            x = stack.pop()
            for y in up.get(x, ()):
                if y == start:
                    fail(f"broader cycle through {start.n3()}")
                if y not in seen:
                    seen.add(y); stack.append(y)

    # --- JSON-LD round trip ------------------------------------------------------------------------------------
    if jl is not None and jl.exists():
        if not isomorphic(g, Graph().parse(jl, format="json-ld")):
            fail("JSON-LD and Turtle differ")

    # --- pyshacl, when installed -----------------------------------------------------------------------------------
    try:
        if not shacl:
            raise ImportError
        from pyshacl import validate
    except ImportError:
        if shacl:
            print("pyshacl not installed: SHACL shapes not run (python3 -m pip install --break-system-packages pyshacl)")
    else:
        ok, _, text = validate(g, shacl_graph=Graph().parse(SHAPES, format="turtle"), advanced=True)
        if not ok:
            fail("SHACL: " + text[:2000])
    return list(fails), len(assertions), len(quotes)


def shacl_only(g):
    from pyshacl import validate
    return validate(g, shacl_graph=Graph().parse(SHAPES, format="turtle"), advanced=True)[0]


def mutations(g):
    """The round-three review's mutations (Astra, 2026-12-17): each must fail both the rdflib checks and the SHACL
    shapes on its own; the unmutated graph and the controls must pass."""
    A = lambda k: URIRef(f"{BASE}ontology/v5_assertion/{k}/#resource")
    def drop(s, p):
        def f(h):
            for o in list(h.objects(s, p)):
                h.remove((s, p, o))
        return f
    first_q = lambda k: next(g.objects(A(k), T("preferredEvidence")))
    cases = [("remove assertionSlice from E1253", drop(A("E1253"), T("assertionSlice")), True),
             ("remove evidenceSlice from E1253's quote", drop(first_q("E1253"), T("evidenceSlice")), True),
             ("remove assertsCommodity from trade-only E646", drop(A("E646"), T("assertsCommodity")), True),
             ("remove countsForSlice from E1253", drop(A("E1253"), T("countsForSlice")), True),
             ("remove notCountedReason from E1230", drop(A("E1230"), T("notCountedReason")), True),
             ("remove assertsIndustry and assertsProcess from E1253",
              lambda h: (drop(A("E1253"), T("assertsIndustry"))(h), drop(A("E1253"), T("assertsProcess"))(h)), True),
             ("remove quoteText from E1253's quote", drop(first_q("E1253"), T("quoteText")), True),
             ("control: remove an editorial note from E1253", drop(A("E1253"), SKOS.editorialNote), False),
             ("control: remove the period note from E1230", drop(A("E1230"), T("periodNote")), False)]
    bad = 0
    for name, f, should_fail in cases:
        h = Graph()
        for t in g:
            h.add(t)
        f(h)
        r_fail = bool(run(h, shacl=False)[0])
        s_fail = not shacl_only(h)
        ok = (r_fail and s_fail) if should_fail else (not r_fail and not s_fail)
        bad += not ok
        print(f"{'ok ' if ok else 'BAD'} {name}: rdflib {'fails' if r_fail else 'passes'}, "
              f"SHACL {'fails' if s_fail else 'passes'}")
    return bad


def main():
    args = [x for x in sys.argv[1:] if not x.startswith("--")]
    ttl = Path(args[0]) if args else HERE / "build" / "v5_pilot.ttl"
    g = Graph().parse(ttl, format="turtle")
    if "--mutations" in sys.argv:
        audit = ttl.with_name(ttl.stem + "_audit.ttl")
        if audit.exists():
            g.parse(audit, format="turtle")
        bad = mutations(g)
        print("ALL MUTATIONS CAUGHT" if not bad else f"{bad} mutation case(s) wrong")
        sys.exit(1 if bad else 0)
    audit = ttl.with_name(ttl.stem + "_audit.ttl")
    fails_, n_a, n_q = run(g, ttl.with_suffix(".jsonld"))
    # the default file holds positive claims only; the audit file the rest; together they pass every check
    for x, c in g.subject_objects(T("claimStatus")):
        if str(c) in AUDIT:
            fails_.append(f"{x.n3()}: {c} in the default export")
    if audit.exists():
        au = Graph().parse(audit, format="turtle")
        for x, c in au.subject_objects(T("claimStatus")):
            if str(c) not in AUDIT:
                fails_.append(f"{x.n3()}: {c} in the audit file")
        merged = Graph()
        for t in g:
            merged.add(t)
        for t in au:
            merged.add(t)
        f2, n2, q2 = run(merged)
        fails_ += [f"(with audit) {f}" for f in f2]
        print(f"{audit.name}: {n2 - n_a} assertions, {q2 - n_q} quotes; default and audit together pass"
              if not f2 else f"{audit.name}: {len(f2)} failure(s) with the audit file")
    if not any(f.startswith("SHACL") for f in fails_):
        print("SHACL shapes: conform")
    print(f"{ttl.name}: {len(g)} triples, {n_a} assertions, {n_q} quotes")
    for f_ in fails_[:40]:
        print("FAIL", f_)
    if len(fails_) > 40:
        print(f"... and {len(fails_) - 40} more")
    print("ALL RDF CHECKS PASSED" if not fails_ else f"{len(fails_)} failure(s)")
    sys.exit(1 if fails_ else 0)


if __name__ == "__main__":
    main()
