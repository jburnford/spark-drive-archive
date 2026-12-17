"""Validate the v5 RDF export (build/v5_pilot.ttl by default; pass another path to check it).

    python3 industry_ontology/validate_rdf.py [build/v5_all.ttl]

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
MODES = {"direct_sentence", "essay_context", "table_heading", "map_label", "directory_entry"}

fails = []


def fail(msg):
    fails.append(msg)


def main():
    ttl = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "build" / "v5_pilot.ttl"
    g = Graph().parse(ttl, format="turtle")
    objs = lambda s, p: list(g.objects(s, p))

    # --- assertions (DatedAssertionShape, OutputAssertionShape) --------------------------------------------
    assertions = set(g.subjects(T("assertsCommodity"), None))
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
        if not objs(s, T("reviewStatus")):
            fail(f"{n}: no review status")

    # --- evidence (EvidenceQuoteShape) ----------------------------------------------------------------------
    quotes = set(g.objects(None, T("preferredEvidence"))) | set(g.objects(None, T("hasEvidence")))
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
    mapped = {o for p in (SKOS.closeMatch, SKOS.broadMatch, SKOS.relatedMatch, SKOS.exactMatch)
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
    jl = ttl.with_suffix(".jsonld")
    if jl.exists():
        if not isomorphic(g, Graph().parse(jl, format="json-ld")):
            fail("JSON-LD and Turtle differ")

    # --- pyshacl, when installed -----------------------------------------------------------------------------------
    try:
        from pyshacl import validate
    except ImportError:
        print("pyshacl not installed: SHACL shapes not run (python3 -m pip install --break-system-packages pyshacl)")
    else:
        ok, _, text = validate(g, shacl_graph=Graph().parse(SHAPES, format="turtle"), advanced=True)
        if not ok:
            fail("SHACL: " + text[:2000])
        else:
            print("SHACL shapes: conform")

    print(f"{ttl.name}: {len(g)} triples, {len(assertions)} assertions, {len(quotes)} quotes")
    for f_ in fails[:40]:
        print("FAIL", f_)
    if len(fails) > 40:
        print(f"... and {len(fails) - 40} more")
    print("ALL RDF CHECKS PASSED" if not fails else f"{len(fails)} failure(s)")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
