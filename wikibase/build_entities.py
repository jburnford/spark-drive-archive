"""Turn the published vocabulary, the end-use network and the London industrial sites into Wikibase entities.

    python3 wikibase/build_entities.py            # writes build/wikibase/entities.jsonl and a summary

Reads only files in this repository; touches no network. `wb_import.py` sends the result to a Wikibase.

What goes in (all of it already published here under CC0):
  1. human_trade/layer1_human/grounding/commodities_skos_extended.jsonld   the commodity vocabulary, every tier
  2. human_trade/layer1_human/grounding/end_use_network_skos.jsonld        18 industries, assertions, evidence quotes
  3. industry_sites/london/                                                works on two OS editions, sites, firms

How RDF becomes Wikibase:
  - every node of (1) and (2) is an item; its key is its IRI, kept on the item as "Global Ghost Acres IRI";
  - every predicate is a property of schema_properties.tsv (the build stops on a predicate without a row);
  - owl property declarations become the properties themselves, never items;
  - a definition that ends in its bracketed citation keeps its text, and the citation becomes a reference;
  - a shortcut triple (commodity usedInIndustry industry) also carries its assertion's role and review status as
    qualifiers and one reference per evidence quote (document, page, address, citation, quotation);
  - each cited document and each cited page is an item: quote -> page -> document -> Internet Archive / Gutenberg.

Entity records (one JSON object per line): key, type (item | property), labels, descriptions, aliases, claims.
A claim is {"p": property key, "v": value, "q": [qualifier claims], "refs": [[reference claims], ...]}.
A value is one of {"item": key} {"str": s} {"url": u} {"text": s, "lang": l} {"qty": n} {"year": y} {"date": d}
{"coord": [lat, lon]}.
"""
import argparse
import collections
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
GROUNDING = REPO / "human_trade" / "layer1_human" / "grounding"
LONDON = REPO / "industry_sites" / "london"
OUT = REPO / "build" / "wikibase"
BASE = "https://jimclifford.ca/spark-drive-archive/"
GRAPHS = ["commodities_skos_extended.jsonld", "end_use_network_skos.jsonld"]
CONCEPT_TABLES = ["commodities_concepts.jsonl", "document_attested_concepts.jsonl", "ledger_attested_concepts.jsonl",
                  "journal_attested_concepts.jsonl"]
LABEL_MAX = 250
SKIP_PREDICATES = {"@type", "rdfs:label", "skos:prefLabel", "skos:altLabel", "rdfs:domain", "rdfs:range",
                   "owl:inverseOf"}
PREFIXES = {  # for terms the JSON-LD contexts leave to the reader, and for class IRIs
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#", "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "skos": "http://www.w3.org/2004/02/skos/core#", "owl": "http://www.w3.org/2002/07/owl#",
    "dcterms": "http://purl.org/dc/terms/", "prov": "http://www.w3.org/ns/prov#",
    "crm": "http://www.cidoc-crm.org/cidoc-crm/", "oe": BASE + "ontology/", "htc": BASE + "id/",
    "htc1866": BASE + "customs-1866/", "wd": "http://www.wikidata.org/entity/"}
# Classes the RDF names. Labels are for the Wikibase only.
RDF_CLASSES = {
    "skos:Concept": "SKOS concept", "skos:ConceptScheme": "SKOS concept scheme",
    "crm:E55_Type": "E55 Type (CIDOC CRM)", "prov:Entity": "PROV entity"}
# Classes of the Wikibase, read from the IRI pattern: (key, label, description, RDF superclasses).
WB_CLASSES = [
    ("macro_sector", "macro-sector", "top tier of the commodity vocabulary (IRIs under id/sec/)",
     ["skos:Concept", "crm:E55_Type"]),
    ("commodity_group", "commodity group", "second tier of the commodity vocabulary (IRIs under id/grp/)",
     ["skos:Concept", "crm:E55_Type"]),
    ("substance_group", "substance group", "third tier of the commodity vocabulary (IRIs under id/sub/)",
     ["skos:Concept", "crm:E55_Type"]),
    ("commodity_concept", "commodity concept",
     "customs heading or attested commodity of the vocabulary (htc:NNNN, htc:doc_*, htc:led_*, htc:jnl_*)",
     ["skos:Concept", "crm:E55_Type"]),
    ("customs1866_concept", "1866 customs broader concept",
     "broader concept of the 1866 British customs list (IRIs under customs-1866/)", ["skos:Concept", "crm:E55_Type"]),
    ("industry", "manufacturing industry (end-use scheme)",
     "one of the 18 industries of the end-use network (oe:ind_*)", ["skos:Concept", "crm:E55_Type"]),
    ("source_taxon", "source taxon", "biological taxon a commodity comes from, identified by its Wikidata entity",
     ["crm:E55_Type"]),
    ("source_series", "primary source series", "transcribed series of trade tables (oe:series_*)", ["prov:Entity"]),
    ("document", "cited document", "book or volume cited as evidence, with the address of its public copy", []),
    ("page", "cited page", "page of a cited document, with the address of its scan", []),
    ("london_site", "London industrial site", "plot holding a works on one or both OS editions (ldn_site_*)", []),
    ("works_record", "works on a map edition", "a works as one Ordnance Survey edition labels it (os1865_*, os1893_*)",
     []),
    ("map_edition", "map edition", "edition of the Ordnance Survey large-scale maps of London", []),
    ("firm", "firm", "firm to which a London works is attributed (curated_os_works_firms.tsv)", []),
]
TIER_WORDS = {"customs_enumerated": "customs heading", "document_attested": "document-attested commodity",
              "ledger_attested": "ledger-attested commodity", "journal_attested": "journal-attested commodity"}


def clean(s):
    """Wikibase strings hold no line breaks, tabs or outer spaces."""
    return re.sub(r"\s+", " ", str(s)).strip()


def clip(s, n=LABEL_MAX):
    s = clean(s)
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def split_text(s, limit):
    """Cut a text into parts of at most `limit` characters at spaces. Joining the parts with a space restores it."""
    s, parts = clean(s), []
    while len(s) > limit:
        cut = s.rfind(" ", 0, limit + 1)
        cut = cut if cut > 0 else limit
        parts.append(s[:cut].rstrip())
        s = s[cut:].lstrip()
    return parts + [s] if s else parts


class Build:
    def __init__(self, text_limit):
        self.text_limit = text_limit
        self.schema = list(csv.DictReader(open(HERE / "schema_properties.tsv", encoding="utf-8"), delimiter="\t"))
        self.prop = {r["key"]: r for r in self.schema}
        self.by_term = collections.defaultdict(list)
        for r in self.schema:
            if r["rdf_term"]:
                self.by_term[r["rdf_term"]].append(r)
        self.entities = {}          # key -> record, in insertion order
        self.short = {}             # short key (htc:0056) -> entity key
        self.nodes = {}             # IRI -> merged JSON-LD node
        self.ctx = dict(PREFIXES)
        self.used_props = collections.Counter()
        self.definitions_referenced = 0

    # ---------------------------------------------------------------- helpers
    def expand(self, curie):
        if re.match(r"https?://", curie):
            return curie
        p, _, rest = curie.partition(":")
        if p not in self.ctx:
            sys.exit(f"unknown prefix in {curie!r}")
        return self.ctx[p] + rest

    def add(self, key, labels, descriptions, kind="item", aliases=None, datatype=None):
        if key in self.entities:
            sys.exit(f"duplicate entity key {key}")
        rec = {"key": key, "type": kind, "labels": labels, "descriptions": descriptions,
               "aliases": aliases or {}, "claims": []}
        if datatype:
            rec["datatype"] = datatype
        self.entities[key] = rec
        return rec

    def claim(self, rec, p, v, q=None, refs=None):
        """Append a claim; texts over the limit become numbered parts."""
        if p not in self.prop:
            sys.exit(f"property {p} is not in schema_properties.tsv")
        dt = self.prop[p]["datatype"]
        kind = next(iter(v))
        ok = {"wikibase-item": "item", "url": "url", "string": "str", "external-id": "str", "monolingualtext": "text",
              "quantity": "qty", "globe-coordinate": "coord"}
        if dt == "time":
            if kind not in ("year", "date"):
                sys.exit(f"{p}: time property given {v}")
        elif ok[dt] != kind:
            sys.exit(f"{p} ({dt}) given {v}")
        self.used_props[p] += 1
        if kind in ("text", "str") and len(v[kind]) > self.text_limit:
            if dt != "monolingualtext":
                sys.exit(f"{p}: string of {len(v[kind])} characters on {rec['key']}")
            for i, part in enumerate(split_text(v["text"], self.text_limit), 1):
                c = {"p": p, "v": {"text": part, "lang": v["lang"]},
                     "q": [{"p": "series_ordinal", "v": {"str": str(i)}}] + (q or [])}
                if refs:
                    c["refs"] = refs
                rec["claims"].append(c)
                self.used_props["series_ordinal"] += 1
            return
        c = {"p": p, "v": v}
        if q:
            c["q"] = q
            for x in q:
                self.used_props[x["p"]] += 1
        if refs:
            c["refs"] = refs
            for ref in refs:
                for x in ref:
                    self.used_props[x["p"]] += 1
        rec["claims"].append(c)

    @staticmethod
    def short_key(iri):
        if iri.startswith("http://www.wikidata.org/entity/"):
            return "wd:" + iri.rsplit("/", 1)[1]
        if not iri.startswith(BASE):
            return None
        parts = iri[len(BASE):].split("/#")[0].split("/")
        prefix = {"id": "htc", "ontology": "oe", "customs-1866": "htc1866"}.get(parts[0])
        return f"{prefix}:{parts[-1]}" if prefix and len(parts) > 1 else None

    @staticmethod
    def wb_class(iri, types):
        m = re.match(re.escape(BASE) + r"(id|ontology|customs-1866)/([^/]+)/", iri)
        if iri.startswith("http://www.wikidata.org/entity/"):
            return "source_taxon"
        if not m or not iri.endswith("/#concept"):
            return "source_series" if "prov:Entity" in types else None
        top, seg = m.groups()
        if top == "customs-1866":
            return "customs1866_concept"
        if top == "ontology":
            return "industry" if seg.startswith("ind_") else None
        return {"sec": "macro_sector", "grp": "commodity_group", "sub": "substance_group"}.get(seg, "commodity_concept")

    # ---------------------------------------------------------------- schema
    def build_properties(self):
        for r in self.schema:
            rec = self.add("P:" + r["key"], {"en": r["label"]}, {"en": clip(r["description"])}, kind="property",
                           datatype=r["datatype"])
            rec["deferred"] = []        # statements on properties are added once every property exists
            if r["rdf_term"]:
                iri = self.expand(r["rdf_term"])
                if r["rdf_term"].startswith("oe:"):
                    iri += "/#resource"
                rec["deferred"].append(("gga_iri" if iri.startswith(BASE) else "exact_match", {"url": iri}))
            if r["wikidata_property"]:
                rec["deferred"].append(("wikidata_property", {"url": PREFIXES["wd"] + r["wikidata_property"]}))

    def finish_properties(self):
        for rec in self.entities.values():
            for p, v in rec.pop("deferred", []):
                self.claim(rec, p, v)

    def build_classes(self):
        for curie, label in RDF_CLASSES.items():
            rec = self.add(self.expand(curie), {"en": label}, {"en": f"RDF class {curie}"})
            self.claim(rec, "exact_match", {"url": self.expand(curie)})
        for key, label, desc, supers in WB_CLASSES:
            rec = self.add("class:" + key, {"en": label}, {"en": desc})
            for s in supers:
                self.claim(rec, "subclass_of", {"item": self.expand(s)})

    # ---------------------------------------------------------------- the published graph
    def load_graphs(self):
        for name in GRAPHS:
            doc = json.load(open(GROUNDING / name, encoding="utf-8"))
            for k, v in doc["@context"].items():
                if isinstance(v, str):
                    if self.ctx.get(k, v) != v:
                        sys.exit(f"prefix {k} differs between files")
                    self.ctx[k] = v
            for n in doc["@graph"]:
                node = self.nodes.setdefault(self.expand(n["@id"]), {})
                for k, v in n.items():
                    if k == "@id":
                        continue
                    for x in v if isinstance(v, list) else [v]:
                        if x not in node.setdefault(k, []):
                            node[k].append(x)

    def node_items(self):
        declared = {i for i, n in self.nodes.items() if any(t.startswith("owl:") and t != "owl:Class"
                                                               for t in n.get("@type", []))}
        self.item_nodes = {i: n for i, n in self.nodes.items() if i not in declared}
        # labels of broader concepts, for descriptions
        label = {}
        for i, n in self.item_nodes.items():
            lab = (n.get("skos:prefLabel") or n.get("rdfs:label") or [None])[0]
            label[i] = lab["@value"] if isinstance(lab, dict) else lab
        self.label = label
        for iri, n in self.item_nodes.items():
            types = n.get("@type", [])
            sk = self.short_key(iri)
            lab = (n.get("skos:prefLabel") or n.get("rdfs:label"))[0]
            lang = lab.get("@language", "en") if isinstance(lab, dict) else "en"
            text = clip(lab["@value"] if isinstance(lab, dict) else lab)
            cls = self.wb_class(iri, types)
            if "owl:Class" in types:            # EndUseAssertion, EvidenceQuote, ScopedReading
                name = iri[len(BASE):].split("/")[1]
                desc = clip(f"class {sk}: {text}")
                text, cls_claims = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).capitalize(), []
            elif cls == "commodity_concept":
                tier = TIER_WORDS.get((n.get("oe:attestationBasis/#resource") or [""])[0], "commodity concept")
                up = (n.get("skos:broader") or [None])[0]
                desc = clip(f"{tier} {sk}" + (f" in {label[self.expand(up['@id'])]}" if up else ""))
            elif cls == "source_taxon":
                desc = f"source taxon (Wikidata {iri.rsplit('/', 1)[1]})"
            elif cls:
                desc = f"{dict((k, l) for k, l, _, _ in WB_CLASSES)[cls]} ({sk})"
            else:
                names = [self.expand(t)[len(BASE):].split("/")[1] if self.expand(t).startswith(BASE)
                         else t.split(":")[1] for t in types]
                desc = clip(f"{' / '.join(names)} ({sk or iri})")
            labels = {lang: text}
            if lang != "en":
                labels["en"] = text
            aliases = []
            for a in n.get("skos:altLabel", []):
                a = clip(a["@value"] if isinstance(a, dict) else a)
                if a and a != text and a not in aliases:
                    aliases.append(a)
            rec = self.add(iri, labels, {"en": desc}, aliases={"en": aliases} if aliases else None)
            if sk:
                if sk in self.short:
                    sys.exit(f"short key {sk} is not unique")
                self.short[sk] = iri
            # identity
            if iri.startswith(BASE):
                self.claim(rec, "gga_iri", {"url": iri})
            else:
                self.claim(rec, "exact_match", {"url": iri})
            if sk and not sk.startswith("wd:"):
                self.claim(rec, "gga_key", {"str": sk})
            if cls:
                self.claim(rec, "instance_of", {"item": "class:" + cls})
            else:
                for t in types:
                    if t != "owl:Class":
                        self.claim(rec, "instance_of", {"item": self.expand(t)})

    def node_claims(self):
        for iri, n in self.item_nodes.items():
            rec = self.entities[iri]
            for pred, values in n.items():
                if pred in SKIP_PREDICATES:
                    continue
                term = pred.replace("/#resource", "")
                rows = self.by_term.get(term)
                if not rows:
                    sys.exit(f"no row in schema_properties.tsv for predicate {term}")
                for x in values:
                    p, v = self.convert(rows, x, term)
                    m = re.match(r"(.*\S)\s*\[([^\[\]]+)\]$", v["text"]) if term == "skos:definition" else None
                    if m and m.group(2) in self.cited.get(iri, {}):
                        uri = self.cited[iri][m.group(2)]
                        doc, page = self.page_item(uri)
                        ref = ([{"p": "stated_in", "v": {"item": doc}}] if doc else []) + \
                              ([{"p": "on_page", "v": {"item": page}}] if page else []) + \
                              [{"p": "source_url", "v": {"url": uri}},
                               {"p": "citation", "v": {"str": clip(m.group(2), self.text_limit)}}]
                        self.claim(rec, p, {"text": m.group(1), "lang": v["lang"]}, refs=[ref])
                        self.definitions_referenced += 1
                    else:
                        self.claim(rec, p, v)

    def convert(self, rows, x, term):
        by_dt = {r["datatype"]: r for r in rows}
        if isinstance(x, dict) and "@id" in x:
            target = self.expand(x["@id"])
            if target in self.item_nodes and "wikibase-item" in by_dt:
                return by_dt["wikibase-item"]["key"], {"item": target}
            if "url" in by_dt:
                return by_dt["url"]["key"], {"url": target}
            sys.exit(f"{term}: {target} is neither an item here nor allowed as a URL")
        r = rows[0]
        if len(rows) > 1:
            sys.exit(f"{term}: literal value but several properties")
        lang = x.get("@language") if isinstance(x, dict) else None
        val = x["@value"] if isinstance(x, dict) else x
        dt = r["datatype"]
        if dt == "monolingualtext":
            return r["key"], {"text": clean(val), "lang": lang or "en"}
        if dt in ("string", "external-id"):
            return r["key"], {"str": clean(str(val).lower() if isinstance(val, bool) else val)}
        if dt == "quantity":
            return r["key"], {"qty": int(val)}
        if dt == "time":
            return r["key"], ({"year": int(val)} if isinstance(val, int) else {"date": str(val)})
        sys.exit(f"{term}: cannot store {x!r} as {dt}")

    # ---------------------------------------------------------------- documents and pages
    def source_items(self):
        """One item per cited document and per cited page, from the citations in the concept and end-use tables."""
        cites = collections.defaultdict(collections.Counter)     # document address -> citation stems
        self.cite_of = {}                                         # (iri or concept id, address) -> entry word
        stem = lambda c: re.split(r",\s*(?:scan p\.|s\.v\.|p\.|pp\.|section )", c)[0].strip()
        seen = []
        self.cited = collections.defaultdict(dict)                # concept IRI -> {citation: address}
        for name in CONCEPT_TABLES:
            for line in open(GROUNDING / name, encoding="utf-8"):
                c = json.loads(line)
                for s in (c.get("dictionary_sources") or []) + (c.get("extra_sources") or []):
                    if isinstance(s, dict) and s.get("uri"):
                        seen.append((s["uri"], s.get("citation", "")))
                        if s.get("citation") and c["concept_id"] in self.short:
                            self.cited[self.short[c["concept_id"]]][clean(s["citation"])] = s["uri"]
        for line in open(GROUNDING / "end_use_network_links.jsonl", encoding="utf-8"):
            for e in json.loads(line)["evidence_quotes"]:
                seen.append((e["uri"], e["citation"]))
        for uri, citation in seen:
            doc, _ = self.split_address(uri)
            if citation:
                cites[doc][stem(citation)] += 1
        self.doc_label = {}
        for doc, stems in sorted(cites.items()):
            full = {s: n for s, n in stems.items() if not re.match(r"^[\w'’.]+ \(\d{4}\),", s)} or stems
            best = sorted(full.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0]))[0][0]
            # two forms of one citation tie in the tables (Ure): keep the fuller one
            fuller = [s for s, n in full.items() if n == full[best] and len(s) > len(best)]
            best = max(fuller, key=len) if fuller else best
            self.doc_label[doc] = best
            rec = self.add("doc:" + doc, {"en": clip(best)}, {"en": clip(f"cited document at {doc}")})
            self.claim(rec, "instance_of", {"item": "class:document"})
            self.claim(rec, "source_url", {"url": doc})
            self.claim(rec, "citation", {"str": clip(best, self.text_limit)})
            years = re.findall(r"\b1[789]\d\d\b", best)
            if years:
                self.claim(rec, "year_printed", {"year": int(years[-1])})

    @staticmethod
    def split_address(uri):
        """(document address, scan page or None). Internet Archive reader addresses end /page/nN[/mode/1up]."""
        m = re.match(r"(https://archive\.org/details/[^/]+)(?:/page/n(\d+))?(?:/mode/\w+)?/?$", uri)
        return (m.group(1), m.group(2)) if m else (uri, None)

    def page_item(self, uri):
        """Key of the page item for an address, made on first use; None when the address is a whole document."""
        doc, page = self.split_address(uri)
        if "doc:" + doc not in self.entities:
            return None, None
        if page is None:
            return "doc:" + doc, None
        key = f"page:{doc}/page/n{page}"
        if key not in self.entities:
            lab = self.doc_label[doc]
            rec = self.add(key, {"en": clip(f"{clip(lab, 220)}, scan p. {page}")},
                           {"en": clip(f"cited page at {doc}/page/n{page}")})
            self.claim(rec, "instance_of", {"item": "class:page"})
            self.claim(rec, "page_of", {"item": "doc:" + doc})
            self.claim(rec, "pages", {"str": page})
            self.claim(rec, "source_url", {"url": f"{doc}/page/n{page}"})
        return "doc:" + doc, key

    def link_evidence(self):
        """Quote -> page -> document, and the same chain as qualifiers of each dictionary source page."""
        for iri, n in self.item_nodes.items():
            rec = self.entities[iri]
            if "oe:EvidenceQuote/#resource" in n.get("@type", []):
                uri = self.expand(n["dcterms:source"][0]["@id"])
                doc, page = self.page_item(uri)
                if doc:
                    self.claim(rec, "stated_in", {"item": doc})
                if page:
                    self.claim(rec, "on_page", {"item": page})
                m = re.search(r",\s*s\.v\.\s*(.+?)(?:,\s*scan p\.|$)", n["dcterms:bibliographicCitation"][0])
                if m:
                    self.claim(rec, "entry", {"str": clean(m.group(1))})
            for c in rec["claims"]:
                if c["p"] == "dictionary_source":
                    doc, page = self.page_item(c["v"]["url"])
                    c["q"] = ([{"p": "stated_in", "v": {"item": doc}}] if doc else []) + \
                             ([{"p": "on_page", "v": {"item": page}}] if page else [])
                    for x in c["q"]:
                        self.used_props[x["p"]] += 1

    def reference_for(self, quote_iri):
        n, ref = self.item_nodes[quote_iri], []
        uri = self.expand(n["dcterms:source"][0]["@id"])
        doc, page = self.page_item(uri)
        if doc:
            ref.append({"p": "stated_in", "v": {"item": doc}})
        if page:
            ref.append({"p": "on_page", "v": {"item": page}})
        ref.append({"p": "source_url", "v": {"url": uri}})
        ref.append({"p": "citation", "v": {"str": clip(n["dcterms:bibliographicCitation"][0], self.text_limit)}})
        q = n["oe:quoteText/#resource"][0]
        if len(clean(q["@value"])) > self.text_limit:
            sys.exit(f"quote over the limit: {quote_iri}")
        ref.append({"p": "quote_text", "v": {"text": clean(q["@value"]), "lang": q.get("@language", "en")}})
        return ref

    def enrich_shortcuts(self):
        """Give each usedInIndustry / usesCommodityInput statement its assertion's qualifiers and quotes."""
        by_pair = {}
        for iri, n in self.item_nodes.items():
            if "oe:EndUseAssertion/#resource" in n.get("@type", []):
                pair = (self.expand(n["oe:assertsCommodity/#resource"][0]["@id"]),
                        self.expand(n["oe:assertsIndustry/#resource"][0]["@id"]))
                if pair in by_pair:
                    sys.exit(f"two assertions for {pair}")
                by_pair[pair] = (iri, n)
        done = 0
        for key, rec in self.entities.items():
            for c in rec["claims"]:
                if c["p"] not in ("used_in_industry", "uses_input"):
                    continue
                pair = (key, c["v"]["item"]) if c["p"] == "used_in_industry" else (c["v"]["item"], key)
                if pair not in by_pair:
                    sys.exit(f"shortcut without an assertion: {pair}")
                a_iri, a = by_pair[pair]
                c["q"] = [{"p": "production_role", "v": {"str": a["oe:productionRole/#resource"][0]}},
                          {"p": "review_status", "v": {"str": a["oe:reviewStatus/#resource"][0]}},
                          {"p": "assertion_record", "v": {"item": a_iri}}]
                c["refs"] = [self.reference_for(self.expand(e["@id"])) for e in a["oe:hasEvidence/#resource"]]
                for x in c["q"] + [y for r in c["refs"] for y in r]:
                    self.used_props[x["p"]] += 1
                done += 1
        self.shortcuts = done

    # ---------------------------------------------------------------- London
    def london(self):
        rd = lambda name: list(csv.DictReader(open(LONDON / name, encoding="utf-8"), delimiter="\t"))
        records, sites, links = rd("london_industry_records.tsv"), rd("london_industry_sites.tsv"), \
            rd("london_industry_links.tsv")
        firms, works_wd = rd("curated_os_works_firms.tsv"), rd("curated_os_works_wikidata.tsv")
        target = lambda t: self.short.get(t) or sys.exit(f"London link target {t} is not in the vocabulary")
        editions = {}
        for r in records:
            editions.setdefault(r["edition"], r["edition_label"])
        for ed, lab in sorted(editions.items()):
            rec = self.add(f"london:edition/{ed}", {"en": f"Ordnance Survey London, {lab}"},
                           {"en": f"map edition of the London industrial sites layer ({ed})"})
            self.claim(rec, "instance_of", {"item": "class:map_edition"})
        for s in sites:
            names = []
            for field in ("names_1865", "names_1893"):
                for nm in s[field].split("|"):
                    if clean(nm) and clean(nm) not in names:
                        names.append(clean(nm))
            rec = self.add("london:" + s["site_id"], {"en": clip(" / ".join(names) or "Unnamed works")},
                           {"en": f"London industrial site {s['site_id']} ({s['continuity']})"})
            self.claim(rec, "instance_of", {"item": "class:london_site"})
            self.claim(rec, "gga_key", {"str": s["site_id"]})
            self.claim(rec, "coordinate", {"coord": [float(s["lat"]), float(s["lon"])]})
            self.claim(rec, "continuity", {"str": s["continuity"]})
            if s["coder_reading"]:
                self.claim(rec, "coder_reading", {"str": s["coder_reading"]})
        firm_key, firm_info = {}, collections.defaultdict(lambda: {"graces": [], "qids": []})
        for f in firms:
            info = firm_info[clean(f["firm"])]
            for field, col in (("graces", "graces_page"), ("qids", "qid")):
                if f[col] and f[col] not in info[field]:
                    info[field].append(f[col])
        for name, info in sorted(firm_info.items()):
            key = "london:firm/" + re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
            firm_key[name] = key
            rec = self.add(key, {"en": clip(name)}, {"en": "firm attributed to a London works on the OS maps"})
            self.claim(rec, "instance_of", {"item": "class:firm"})
            for g in info["graces"]:
                self.claim(rec, "graces_guide", {"url": "https://www.gracesguide.co.uk/" + g})
            for q in info["qids"]:
                self.claim(rec, "wikidata_item", {"url": PREFIXES["wd"] + q})
        by_record = collections.defaultdict(list)
        for l in links:
            by_record[l["record_id"]].append(l)
        firm_rows = collections.defaultdict(list)
        for f in firms:
            firm_rows[f["record_id"]].append(f)
        wd_rows = collections.defaultdict(list)
        for w in works_wd:
            wd_rows[w["record_id"]].append(w)
        for r in records:
            rid = r["record_id"]
            rec = self.add("london:" + rid, {"en": clip(r["map_name"])},
                           {"en": f"works on the OS London map, {r['edition_label']} ({rid})"})
            self.claim(rec, "instance_of", {"item": "class:works_record"})
            self.claim(rec, "gga_key", {"str": rid})
            self.claim(rec, "on_site", {"item": "london:" + r["site_id"]})
            self.claim(rec, "map_edition", {"item": f"london:edition/{r['edition']}"})
            self.claim(rec, "map_label", {"str": clean(r["map_name"])})
            for col, p in (("map_type", "coder_type"), ("products_field", "products_field"),
                           ("short_name", "short_name"), ("coder_quality", "coder_quality")):
                if clean(r[col]):
                    self.claim(rec, p, {"str": clean(r[col])})
            for col, p in (("coder_first_date", "coder_first_date"), ("coder_last_date", "coder_last_date")):
                if r[col] not in ("", "0"):
                    self.claim(rec, p, {"str": r[col]})
            if re.match(r"https?://\S+$", r["web_reference"].strip()):
                self.claim(rec, "web_reference", {"url": r["web_reference"].strip()})
            self.claim(rec, "coordinate", {"coord": [float(r["lat"]), float(r["lon"])]})
            if r["area_m2"]:
                self.claim(rec, "area_m2", {"qty": int(float(r["area_m2"]))})
            for l in by_record[rid]:
                p = "industry" if l["role"] == "industry" else l["role"]
                q = [{"p": "link_basis", "v": {"str": l["basis"]}}]
                for col, qp in (("relation", "link_relation"), ("matched", "matched_words"), ("term_id", "curated_term")):
                    if clean(l[col]):
                        q.append({"p": qp, "v": {"str": clean(l[col])}})
                self.claim(rec, p, {"item": target(l["target_id"])}, q=q)
            for f in firm_rows[rid]:
                q = [{"p": "check_status", "v": {"str": f["check"]}}, {"p": "how_identified", "v": {"str": f["how"]}}]
                self.claim(rec, "firm", {"item": firm_key[clean(f["firm"])]}, q=q)
            for w in wd_rows[rid]:
                for qid in re.split(r"[;,\s]+", w["works_qids"].strip()):
                    if qid:
                        self.claim(rec, "wikidata_item", {"url": PREFIXES["wd"] + qid},
                                   q=[{"p": "check_status", "v": {"str": w["check"]}}])

    # ---------------------------------------------------------------- checks and output
    def check(self):
        keys = set(self.entities)
        seen = {}
        for key, rec in self.entities.items():
            for lang, lab in rec["labels"].items():
                if not lab or len(lab) > LABEL_MAX:
                    sys.exit(f"bad label on {key}")
                desc = rec["descriptions"].get(lang, "")
                if lab == desc:
                    sys.exit(f"label equals description on {key}")
                ident = (rec["type"], lang, lab) if rec["type"] == "property" else (rec["type"], lang, lab, desc)
                if ident in seen and (rec["type"] == "property" or desc):
                    sys.exit(f"{key} and {seen[ident]} share label and description: {lab!r}")
                seen[ident] = key
            for d in rec["descriptions"].values():
                if len(d) > LABEL_MAX:
                    sys.exit(f"description over {LABEL_MAX} characters on {key}")
            for c in rec["claims"]:
                for x in [c] + c.get("q", []) + [y for r in c.get("refs", []) for y in r]:
                    if "item" in x["v"] and x["v"]["item"] not in keys:
                        sys.exit(f"{key}: {x['p']} points to {x['v']['item']}, which is not built")
                    if "url" in x["v"] and not re.match(r"https?://[^\s<>\"{}|\\^`]+$", x["v"]["url"]):
                        sys.exit(f"{key}: bad URL {x['v']['url']!r}")
        unused = [r["key"] for r in self.schema if not self.used_props[r["key"]]]
        return unused

    def run(self):
        self.build_properties()
        self.build_classes()
        self.load_graphs()
        self.node_items()
        self.source_items()
        self.node_claims()
        self.link_evidence()
        self.enrich_shortcuts()
        self.london()
        self.finish_properties()
        unused = self.check()
        if unused:
            sys.exit(f"properties in the schema that nothing uses: {unused}")
        OUT.mkdir(parents=True, exist_ok=True)
        with open(OUT / "entities.jsonl", "w", encoding="utf-8") as f:
            for rec in self.entities.values():
                f.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
        kinds = collections.Counter()
        for key, rec in self.entities.items():
            if rec["type"] == "property":
                kinds["properties"] += 1
                continue
            cls = next((c["v"]["item"] for c in rec["claims"] if c["p"] == "instance_of"), "class or scheme")
            kinds[self.entities[cls]["labels"]["en"] if cls in self.entities else cls] += 1
        claims = sum(len(r["claims"]) for r in self.entities.values())
        refs = sum(len(c.get("refs", [])) for r in self.entities.values() for c in r["claims"])
        lines = [f"entities\t{len(self.entities)}", f"statements\t{claims}", f"references\t{refs}",
                 f"statements carrying end-use evidence\t{self.shortcuts}",
                 f"definitions with their citation as a reference\t{self.definitions_referenced}"]
        lines += [f"{k}\t{v}" for k, v in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))]
        (OUT / "summary.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print("\n".join(lines))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--text-limit", type=int, default=400,
                    help="longest string or text value the Wikibase accepts (Wikibase default 400)")
    Build(ap.parse_args().text_limit).run()
