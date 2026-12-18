# London extractions: directory firms, works links, streets

What we extracted from the London trade directories and the OS five-foot plan: every directory
entry as structured fields, the links between directory firms and OS works, the histories read
for those works, and the street layer the entries were placed on. The map built from them is at
<https://jimclifford.ca/spark-drive-archive/london_industry/>.

Written by `scripts/london_os_works/export_extractions.py` from the working copies under
`$OE_SOURCES` (see `scripts/london_os_works/README.md`). Rerun it after the pipeline; it
overwrites this folder and leaves this README alone.

## Licences

| Folder | Licence | Why |
|---|---|---|
| `directories/`, `linking/`, `histories/` | CC0 1.0 | Facts we extracted: names, trades, addresses, works, links |
| `geometry/` | ODbL 1.0, © OpenStreetMap contributors | Most street lines are OpenStreetMap lines kept because a period label lies on them (2,966) or the directory's cross streets meet them (453); 2,239 are drawn from the period labels alone. So the lines, and the points placed on them, are a database derived from OSM |

The street lines also rest on the EPFL text layer of the OS London five-foot plan, 1891–96
(Mengjie Zou, Remi Petitpierre, Isabella di Lenardo). The published sample is CC BY 4.0
(<https://doi.org/10.5281/zenodo.14982947>); we used the full label set the authors supplied.
Please credit them with the street layer.

Not here: the Leicester scans and the bulk OCR text, quotations from the Victoria County History
(in copyright: cited by chapter URL and page) and from Grace's Guide (linked, never copied), and
caches (Wikidata and OSM extracts, review screenshots).

## The raw OCR behind each entry

The directories were read with Chandra 2 from University of Leicester Special Collections scans.
The OCR is published in [ocr_1](https://github.com/jburnford/ocr_1) (CC BY-NC 4.0; credit
University of Leicester Special Collections) and listed at <https://jimclifford.ca/ocr/>.
Every directory row carries `piece` and `pdf_page`:

- `piece` is the ocr_1 file the entry was read from:
  `https://github.com/jburnford/ocr_1/blob/358f2d845e366726104ec551a6943f943f8ad8e6/text/<volume>/<piece>.md.gz`,
  where `<volume>` is `piece` without its `_pNNNNN` ending. Each piece holds 25 scan pages
  starting at page `NNNNN`.
- `pdf_page` counts scan pages from 1 in the whole volume. Inside the piece, the page opens at
  the marker line `<k>------`, with `k = pdf_page − NNNNN`; the first page of a piece (`k = 0`)
  has no marker.

The commit is fixed (ocr_1 v1.1.1) so that the link and its line numbers do not move.

## Files

**directories/** (gzipped TSV, one row per printed line; `entry_text`, the OCR line, is left out)

| File | Source |
|---|---|
| `po_london_1895_street.tsv.gz` | Post Office London Directory, 1895, Part 2: Street Directory |
| `po_london_1895_commercial.tsv.gz` | Part 3: Commercial & Professional |
| `po_london_1895_trades.tsv.gz` | Part 4: Trades & Professional |
| `kelly_draft/kellys_essex_1894.tsv.gz` | Kelly's Directory of Essex, 1894 (draft parse) |
| `kelly_draft/kellys_suburban_north_1896_p1.tsv.gz` | Kelly's London Suburbs, Northern, 1896: localities (draft parse) |
| `kelly_draft/kellys_suburban_north_1896_p2.tsv.gz` | the same: commercial and trades (draft parse) |

**linking/**: directory factory sites and their nearest OS works (`directory_industry_sites.tsv`,
which keeps the single directory line of each site as evidence), OS works against the directory
(`os_works_vs_directory.tsv`), the OS-first firm links (`po_firm_*`, `maptext_*`,
`neighbour_matches.tsv`, `unplaced_resolved.tsv`, `works_lists.tsv`, `silvertown_pilot.tsv`,
`named_other.tsv`), City and W.C. offices linked to their works (`office_works_links.tsv`),
history matches (`bho_*`), heritage and Grace's Guide leads (Grace's text removed), large works
still unlinked (`large_unlinked_v22.tsv`, `large_research/`), the tier measurements
(`tier_*`), and the 50-works hand test (`match_test/`).

**histories/**: firms, works and dates read from Old and New London (1878) and Crory, *East
London Industries* (1876), both out of copyright, and from VCH Essex vol. 6 (facts, chapter URL
and page only).

**geometry/** (ODbL): `streets_1890s_from_labels.geojson` (street lines, EPSG:27700),
`entries_placed.tsv.gz` (each street-directory entry placed on its street, with how precisely),
`junctions.tsv`, `junction_order.tsv`, `street_matches.tsv` (how each directory street was found
on the map).
