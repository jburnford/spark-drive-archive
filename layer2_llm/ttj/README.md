# Timber Trades Journal layer (`llm_extracted`)

Timber cargoes arriving at British and Irish ports, 1874–1900, from the weekly import lists of the *Timber
Trades Journal*. Both ends of each voyage are known at port level: the port of loading and the port of arrival.

The data come from a separate project, [timber-data](https://github.com/jburnford/timber-data), where the
journal pages were photographed, read by Gemini 2.5 Pro and parsed by a deterministic pipeline. This layer takes
that project's aggregate graph (`kg/timber_kg.json`), links its ports and product names to Open Empire's place
and commodity vocabularies, and keeps the result apart from the hand-transcribed data and from the CUST 4
ledgers. It is built by `scripts/build_ttj_layer.py`.

## The measure is shipments

**Every figure is a number of shipments, never a quantity.** The source project checked its quantities against
a hand transcription and found only 38% exact, most errors being in the first digit; ports, products, ships and
dates were right about 93–97% of the time. This layer therefore carries no quantities at all. A shipment count
says how often a route or product appears, not how much timber moved: a schooner and a steamer each count once.

Other limits, all inherited from the source:

- Coverage is mostly odd years. The even years from 1876 to 1892 are nearly absent because the volumes were
  photographed every other year.
- London in 1877 was printed in an aggregated form and is not included.
- About 15% of origin mentions could not be normalised to a port and are left out of the routes.

## Files

| File | Contents |
|---|---|
| `ttj_routes.tsv` | Port of loading, port of arrival, year, shipments. |
| `ttj_port_commodity.tsv` | For each port and year, the product forms shipped from it or arriving at it, with the concept each form is linked to. |
| `ttj_terms.tsv` | Every product form and wood species in the source, its shipments, and its concept. |
| `curated_ttj_term_crosswalk.tsv` | The curated link from each product form and species to a concept, with a reason per row. |
| `TTJ_INGEST_REPORT.md` | Counts by year and coverage. Regenerated each build. |

The source records a product form (deals, battens, pit props) and, for some cargoes, a wood species (fir, oak,
pitch pine). The aggregate graph gives forms by port and year, and species only as totals, so species appear
in `ttj_terms.tsv` and not in the port tables.

## Product forms and species

`curated_ttj_term_crosswalk.tsv` links 52 forms and 35 species to concepts. The rows were drafted with Claude
against the vocabulary and the CUST 4 crosswalk, so that the two sources agree where they name the same goods,
and have not yet been reviewed by hand. Terms with no fitting concept are marked `new_concept_needed`
(blocks, shooks, splits, rails, handles; poplar, whitewood, satinwood, jarrah, greenheart, snakewood).

The build stops if a term in the data has no row, if a row names a term not in the data, or if a concept label
no longer matches the registry.

## Ports

Ports are identified in the project's port gazetteer (`ports/`, see its README), which gives each a point and,
where one fits, a Wikidata entry.
