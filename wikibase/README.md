# Wikibase import

Loads what this repository already publishes into a Wikibase, so that every statement can be followed from a
passage to its page, its document and the public copy of that document. Written for
[Tracing London Industry](https://london-industry.wikibase.cloud/wiki/Main_Page) on Wikibase Cloud; nothing in the
code is specific to that site.

    python3 wikibase/build_entities.py                                   # repository tables -> build/wikibase/entities.jsonl
    python3 wikibase/wb_import.py --api https://HOST/w/api.php --dry-run --stage all   # reads the site, writes nothing
    python3 wikibase/wb_import.py --api https://HOST/w/api.php --stage schema          # then vocabulary, then all

Both scripts need only Python and `requests`. `build_entities.py` reads files in this repository and no network.

## What is loaded

| Stage | Source | Entities |
|---|---|---|
| `schema` | `schema_properties.tsv`; classes in `build_entities.py` | 107 properties, 18 class items |
| `vocabulary` | `commodities_skos_extended.jsonld`, `end_use_network_skos.jsonld` | 2,617 commodity concepts, 9 sectors, 44 groups, 185 substance groups, 42 concepts of the 1866 list, 18 industries, 327 end-use assertions, 583 evidence quotes, 327 source taxa, 8 source series, 3 scoped readings, 3 schemes; 10 cited documents and 785 cited pages |
| `all` | `industry_sites/london/` | 1,402 sites, 2,019 works as labelled on one OS edition, 206 firms, 2 map editions |

8,718 entities and about 106,000 statements (`build/wikibase/summary.tsv` after a build). Everything loaded is
already published here under CC0.

## How the RDF becomes Wikibase

- **One item per node.** Each node of the published graph is an item. Its IRI under
  `https://jimclifford.ca/spark-drive-archive/` is kept on the item (*Global Ghost Acres IRI*) with its short key
  (*Global Ghost Acres key*, `htc:0056`). The IRIs stay the permanent identifiers; the Wikibase's Q numbers are a
  second address, recorded in `id_map.<host>.tsv`.
- **One property per predicate.** `schema_properties.tsv` has a row for every SKOS, Dublin Core, PROV and `oe:`
  predicate in use, with its datatype. The build stops on a predicate without a row. The six inverse properties
  the ontology declares but never states (`definesConcept`, `isCombinedInConcept`, `isMaterialConceptOf`,
  `isMaterialOf`, `isSourceTaxonOf`, `subsumesDocumentConcept`) are not created.
- **Wikidata's properties are mapping targets.** A Wikibase numbers its own properties, so Wikidata's cannot be
  reused as such. Where a Wikidata property covers the relation, the local property points to it (*corresponding
  Wikidata property*). Only identifiers documented in this project are used (`wikidata_basis` names the file):
  raw material processed, product or material produced, natural product of taxon, stated in, quotation, page(s),
  exact match, reference URL, subclass of. *instance of* and *coordinate location* have no documented identifier
  yet and are left unmapped.
- **Class.** An item is an *instance of* the tier its IRI shows (commodity concept, substance group, industry …);
  each such class is a *subclass of* the RDF classes the graph gives it (`skos:Concept`, `crm:E55_Type`).
- **Coded values stay strings** (`terrestrial_crop`, `primary_feedstock`), as in the published ontology.
- **Evidence.** An `oe:EndUseAssertion` and each `oe:EvidenceQuote` is an item, as published. The shortcut statement
  (*Hops* used in industry *Brewing*) also carries the assertion's role and review status as qualifiers, and one
  reference per quote: document, page, address, citation and the quotation itself.
- **Passage → page → document → public copy.** This chain is added for the Wikibase. A *cited document* is made for
  each of the ten works the citations name, labelled with the project's own citation; a *cited page* for each
  Internet Archive page cited (`…/page/n208`). A quote is *stated in* its document and *on page* its page; both
  hold the address of the scan. Works cited by entry (Project Gutenberg: Ure 1840, Simmonds 1854) have no pages; the
  quote gives the entry (*s.v.*).
- **Definitions.** A definition that ends in its bracketed citation keeps its text, and the citation becomes a
  reference of the statement (799 of 825).
- **Long texts.** The site accepts 400 characters in a text value (checked with its validator, 18 December 2026).
  Longer definitions and notes are stored in parts, each with a *series ordinal*; joining the parts with a space
  restores the text. No quotation is over the limit.
- **London.** A site (plot) and each works on it as one edition labels it are separate items, as in
  `industry_sites/london/README.md`. *made*, *worked* and *made or worked* follow the map's word, with the basis and
  the matched words as qualifiers. Firms and Wikidata items come from the two curated tables, with their check status.

## Running the import

`wb_import.py` signs in with a bot password (`WB_BOT_USER`, `WB_BOT_PASSWORD`, made at `Special:BotPasswords`) or an
OAuth 2 owner-only access token (`WB_ACCESS_TOKEN`). Keep both out of the repository.

- It creates entities in dependency order, about one edit a second: some 9,100 edits, three hours, for everything.
- `id_map.<host>.tsv` records each entity's id and a hash of what was sent. A second run skips what is unchanged and
  replaces what has changed. **The tables here are the source:** an imported entity is replaced as a whole when its
  source changes, so corrections belong in the curated tables, not on the Wikibase.
- A property already on the Wikibase under the same label and datatype is used as it is and never changed.
- `--limit N` stops after N edits. Start with a small number and look at the pages.
- Entity numbers are never reused by a Wikibase. A trial on the real site uses up numbers.

## Not loaded yet

| Layer | Why |
|---|---|
| v5 industry ontology (`industry_ontology/`) | Not released: `export_rdf.py` says "nothing is published yet". Loading it here would publish it. Its export has the same shape as the end-use network, so it needs property rows and no new code |
| Ports, CUST 4 flows, Urquhart listings, *TTJ*, *TA*, archive counts, Layer 1 observations | Not yet modelled for the Wikibase. The flows are hundreds of thousands of rows: decide first whether each is an item or whether the Wikibase holds the entities and the tables stay in the repository |
| Text claims and OCR pages | The claims are untracked and the OCR is on spark; neither is in the repository. `SOURCES.md` keeps some sources (vendor corpora, archive photographs) out of public view, so which pages may be loaded is the project lead's decision. Wikibase Cloud would not hold three million pages as entities |

## Files

| File | |
|---|---|
| `schema_properties.tsv` | curated: one row per Wikibase property (key, RDF term, label, datatype, Wikidata property and where it is documented, description) |
| `build_entities.py` | repository tables → `build/wikibase/entities.jsonl`, with checks (unique labels, no dangling targets, every predicate mapped) |
| `wb_import.py` | sends the entities; keeps `id_map.<host>.tsv` |
| `id_map.<host>.tsv` | written by the import: project key → Wikibase id |
