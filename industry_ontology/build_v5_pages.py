"""Build the entity pages of the v5 export, staged in build/ beside the released site (docs/ is not touched).

    python3 industry_ontology/build_v5_pages.py            # build/v5_pilot.ttl -> build/v5_site/
    python3 industry_ontology/build_v5_pages.py --all      # build/v5_all.ttl   -> build/v5_site_all/

Pages are rendered by the released builder (scripts/build_entity_pages.py), so a v5 record looks and works like the
published ones: HTML with embedded JSON-LD, entity.ttl beside it, the permanent IRI as canonical link. Each page lists
the records that point to it (assertions of a process, trade, material or slice; the assertions a quote supports).

The staged tree mirrors docs/: build/v5_site/ontology/proc_brewing/index.html is the page that will be served at
https://jimclifford.ca/spark-drive-archive/ontology/proc_brewing/. Links to records already released (commodity
concepts, published model terms) point into docs/ paths, so the check below resolves every link against the staged
pages and docs/ together. Merging the staged pages into docs/ is a release step, not done here.
"""
import argparse
import gzip
import json
import shutil
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urldefrag, urljoin

from rdflib import Graph, RDFS, SKOS, URIRef

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "human_trade" / "scripts"))
from build_entity_pages import INCOMING, PREFIXES, render, title  # noqa: E402
from public_rdf import NAMESPACES, SITE, record_path, turtle_text  # noqa: E402

DOCS = ROOT / "docs"
OE = NAMESPACES["oe"]
term = lambda name: URIRef(f"{OE}{name}/#resource")
V5_INCOMING = INCOMING + [
    (term("assertsProcess"), "Assertions about this process"),
    (term("assertsIndustry"), "Assertions in this trade"),
    (term("carriedOnIn"), "Processes carried on in this trade"),
    (term("hasEvidence"), "Assertions this quote supports"),
    (term("assertionSlice"), "Assertions for this slice"),
    (SKOS.inScheme, "Concepts in this scheme"),
]
PREFIXES_V5 = dict(PREFIXES, crm="http://www.cidoc-crm.org/cidoc-crm/")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs, self.ids, self.jsonld, self._in = [], set(), [], False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if "href" in attrs:
            self.hrefs.append(attrs["href"])
        self._in = tag == "script" and attrs.get("type") == "application/ld+json"

    def handle_data(self, data):
        if self._in:
            self.jsonld.append(data)

    def handle_endtag(self, tag):
        if tag == "script":
            self._in = False


def check(site, pages, graph):
    """Every page parses, its JSON-LD equals its entity.ttl, and every link reaches a staged or released file."""
    problems = []
    for route, subject in pages.items():
        page = site / route / "index.html"
        p = Links(); p.feed(page.read_text(encoding="utf-8"))
        own = Graph().parse(site / route / "entity.ttl", format="turtle", publicID=SITE)
        embedded = Graph().parse(data="".join(p.jsonld), format="json-ld")
        if set(own) != set(graph.triples((subject, None, None))) or set(embedded) != set(own):
            problems.append(f"{route}: page data differ from the export")
        if str(subject).split("#")[-1] not in p.ids:
            problems.append(f"{route}: no #{str(subject).split('#')[-1]} anchor")
        base = SITE + route
        for href in p.hrefs:
            url = urldefrag(urljoin(base, href))[0]
            if not url.startswith(SITE):
                continue
            rel = url[len(SITE):]
            target = rel + "index.html" if rel.endswith("/") or rel == "" else rel
            if not ((site / target).exists() or (DOCS / target).exists()):
                problems.append(f"{route}: link to {rel} reaches nothing")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    src = HERE / "build" / ("v5_all.ttl" if a.all else "v5_pilot.ttl")
    site = HERE / "build" / ("v5_site_all" if a.all else "v5_site")
    graph = Graph().parse(src, format="turtle")
    # the audit file (not counted, unresolved) and the retired keys get pages too, so every IRI ever given resolves
    extra = [src.with_name(src.stem + x) for x in ("_audit.ttl", "_retired.ttl")]
    for x in extra:
        if x.exists():
            graph.parse(x, format="turtle")
    published = Graph().parse(data=gzip.decompress((DOCS / "data" / "global-ghost-acres.ttl.gz").read_bytes()),
                              format="turtle")
    labels = {}
    for g in (published, graph):
        for s in set(g.subjects()) | {o for o in g.objects() if isinstance(o, URIRef)} | set(g.predicates()):
            for prop in (SKOS.prefLabel, RDFS.label):
                if (v := g.value(s, prop)) is not None:
                    labels[s] = str(v)
                    break
    for s in set(graph.subjects()) | set(graph.objects()) | set(graph.predicates()):
        if isinstance(s, URIRef) and s not in labels:
            labels[s] = title(graph, s)

    pages = {}
    released = {str(s) for s in published.subjects()}
    for subject in sorted(s for s in set(graph.subjects()) if str(s).startswith(SITE)):
        if str(subject) in released:
            raise SystemExit(f"{subject} is already a released record; v5 must not overwrite it")
        route = record_path(str(subject))
        if route.casefold() in {r.casefold() for r in pages}:
            raise SystemExit(f"Two records would share {route}")
        pages[route] = subject

    if site.exists():
        shutil.rmtree(site)
    for route, subject in pages.items():
        prefix = next(k for k, v in NAMESPACES.items() if str(subject).startswith(v))
        local_id = f"{prefix}:{route.rstrip('/').rsplit('/', 1)[-1]}"
        path = site / route / "index.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(render(graph, subject, labels, local_id, V5_INCOMING), encoding="utf-8")
        path.with_name("entity.ttl").write_text(turtle_text(graph.triples((subject, None, None)), PREFIXES_V5),
                                                encoding="utf-8")
    shutil.copy(DOCS / "records.css", site / "records.css")
    kinds = {}
    for route in pages:
        name = route.split("/")[1]
        k = name.split("_")[0] if "_" in name else "model term"
        kinds[k] = kinds.get(k, 0) + 1
    problems = check(site, pages, graph)
    print(f"{site}: {len(pages):,} pages ({', '.join(f'{k} {n}' for k, n in sorted(kinds.items()))})")
    if problems:
        print("\n".join(problems[:30]))
        raise SystemExit(f"{len(problems)} page problems")
    print("every page matches the export; every link reaches a staged or released record")
    json.dump({"source": [src.name] + [x.name for x in extra if x.exists()], "pages": len(pages), "kinds": kinds}, open(site / "pages.json", "w"), indent=1)


if __name__ == "__main__":
    main()
