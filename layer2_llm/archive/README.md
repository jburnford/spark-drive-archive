# Archive layer (`llm_extracted`)

Where the project's transcribed archival collections name a commodity: the number of pages, by collection and
year. The collections are letters, reports and ledgers photographed in the archives, chiefly the economic-botany
files of the Royal Botanic Gardens, Kew, and the timber merchants' records in the Scottish Business Archives at
Glasgow. It is built by `scripts/build_archive_layer.py` and kept apart from the hand-transcribed data, the
CUST 4 ledgers and the Timber Trades Journal.

## What a figure means

**Every figure is a number of pages, never a quantity.** A transcription model read each photographed page and
listed the goods and places it names. One page naming one wording counts once. The count says how much the
archive talks about a commodity in a year, not how much of it was traded.

Limits to keep in view:

- The lists of goods are the model's reading and have not been checked by hand.
- For roughly a quarter of page mentions the wording is the model's normalised form and does not stand
  literally on the page.
- Many pages carry no date and appear with a blank year.
- A commodity and a place are paired only because they stand within 150 characters on one line. That is
  nearness, not a statement that the goods came from or went to the place. `place_role` is `origin` or
  `destination` only where the word before the place is "from"/"ex" or "to"/"for"; otherwise `mentioned`.
- The *Timber Trades Journal* collections are left out: the journal is its own layer (`layer2_llm/ttj/`).

## What is published and what is not

Only counts are published. The photographs, the transcriptions, page and document references and quotations
are private and stay outside this repository; the build reads them and writes none of them. Rights differ by
holding archive and have not been cleared. People and firms named in the documents are not part of this layer.

## Files

| File | Contents |
|---|---|
| `archive_commodity_years.tsv` | Collection, holder, year, concept, pages. |
| `archive_commodity_places.tsv` | Collection, year, concept, place standing near it, role, pages. |
| `archive_terms.tsv` | Each goods wording that has a decision: pages, concept, relation and how it was matched. |
| `archive_places.tsv` | Each place wording linked to a port or a customs-ledger origin. |
| `archive_review_queue.tsv` | Unmatched goods wordings on at least five pages, most frequent first. |
| `archive_place_review_queue.tsv` | Unlinked place wordings, most frequent first. |
| `curated_archive_collections.tsv` | Which collections enter the layer, who holds them, and why. |
| `curated_archive_abbreviations.tsv` | Ledger shorthand expanded before matching. |
| `curated_archive_qualifiers.tsv` | Words of sort, state or grade that may stand before a timber wording. |
| `curated_archive_goods_crosswalk.tsv` | Curated link from a goods wording to a concept, with a reason per row. |
| `curated_archive_place_crosswalk.tsv` | Curated link from a place wording to a port or ledger origin. |
| `ARCHIVE_INGEST_REPORT.md` | Coverage by collection and by how wordings were matched. Regenerated each build. |

## How a wording reaches a concept

In order: the curated crosswalk; a form in the commodity gazetteer that belongs to exactly one concept; a term
of the timber crosswalk; a timber species followed by a timber form ("spruce deals", which counts for both the
form's concept and the species' concept); and any timber wording behind a curated qualifier or a dimension
("white deals"). Where the gazetteer and the timber crosswalk disagree about a word, it is left unmatched for a
curated decision. Places are matched, in order: the curated place crosswalk; a territory of the British Empire in the Empire
Evolution graph that was in being at the page's date; an origin of the customs ledgers; a place the
hand-transcribed customs data grounds; and last a port of `ports/port_gazetteer.tsv` by name (a name several
ports share is left unlinked). Ports come last because a port name alone says least: Lagos is also a port in
Portugal. A territory is
chosen by the page's year, so "Assam" in 1860 is Assam under the Bengal Presidency and in 1880 Assam Province;
an undated page takes the middle year of the dated pages that use the same wording, and a dated page with no
territory in being that year is left unlinked ("India" before 1858). Curated rows may also point at a Wikidata
entry, for towns, gardens and natural regions that none of those graphs holds; the build checks each one's
label and point against the local snapshot.

The input is `archive_evidence_private.tsv`, produced by the archive-mining work outside this repository
(`$OE_ARCHIVE_ROOT`).
