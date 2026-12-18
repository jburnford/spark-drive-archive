# Port gazetteer

Ports named in the port-level sources Global Ghost Acres draws on, each with a point and, where one fits, a link
to Wikidata. Built by `scripts/build_port_gazetteer.py`.

| Source | Period | What it gives |
|---|---|---|
| *Timber Trades Journal* import lists ([timber-data](https://github.com/jburnford/timber-data)) | 1874–1900 | Ports of loading and British and Irish ports of arrival, geocoded in that project. |
| CLIWOC ship logbooks ([CLIWOC_work](https://github.com/jburnford/CLIWOC_work)) | 1750–1850 | Ports, anchorages, islands and coasts named in Dutch, British, Spanish and French logbooks. Names with at least 20 mentions are taken. |
| [Enslaved.org](https://enslaved.org) linked open data (Enslaved: Peoples of the Historical Slave Trade, Michigan State University, Matrix) | 1590s–1860s | Places it types as ports, with the number and the first and last year of the voyages, embarkations and disembarkations recorded there. Only places and counts are taken; nothing about any person. |
| Canadian trade tables (this project's hand-transcribed data) | 1763–1883 | The customs ports of Ontario and Quebec named in the Canadian export and trade tables, with the years they appear and the Wikidata link already made for that data. They are ports of entry, so some are lake, river or border posts and not sea harbours. |
| G. D. Urquhart, *Dues and Charges on Shipping in Foreign and Colonial Ports*, 14th ed. (machine transcription; see below) | 1910 | The trading ports of the world outside the United Kingdom that the book describes, most with a printed latitude and longitude, and the link to Wikidata made from that position. |

The logbooks are a record of where ships went, chiefly naval and East India Company ships. They are used here
as dated evidence that a port was in use, not as a record of trade and not as a source of coordinates. For each
port the gazetteer gives the first and last year a logbook names it as the start or end of a voyage
(`cliwoc_first_year`, `cliwoc_last_year`), the number of years it is named (`cliwoc_years_attested`) and the
flags of the ships (`cliwoc_flags`). A year here proves the port was in use that year. The absence of a year
proves nothing: the logbooks are a sample, thin before 1750, and London itself is first named only in 1764.

The logbooks' positions come from ships at sea or at anchor and can be far from the port (Rotterdam's falls in
the English Channel). They are never published as a port's point. A logbook port has a point only when it is
linked to a Wikidata entry, and then the point is that entry's. The logbook position is used for one thing:
telling apart places of the same name, when choosing the entry and when the timber lists name a port the same
way. A logbook name joins the timber port of that name only when the two points lie within 500 km (the logbooks'
St Thomas, in the Virgin Islands, is kept apart from the timber lists' St Thomas in Quebec). Where either has no
point (London, Portland, Sydney) nothing can be checked: the join is kept and listed in `port_review_queue.tsv`.

Enslaved.org's points are deliberate geocodes of each port, so they are used like the timber project's: to
choose the Wikidata entry (same name, within 40 km) and, where no entry is linked, as the port's point. Where
Enslaved.org and another source use one name for places more than 500 km apart (Port Louis, St Thomas, Newport),
the two are kept as separate ports. `enslaved_org_ports.tsv` is the extract the gazetteer reads, made by
`scripts/extract_enslaved_ports.py` from the project's Wikibase dump.

## Files

| File | Contents |
|---|---|
| `port_gazetteer.tsv` | One row per port: identifier, name, point and its source, Wikidata entry, how it was linked, the names as recorded. |
| `curated_port_links.tsv` | Hand-curated links, applied before the rules: a chosen entry, or `none` to refuse a link. A row keyed `urquhart1910:<id>` keeps that entry of Urquhart (1910) as its own port. |
| `curated_port_merges.tsv` | Ports that are the same place as another port: another spelling (Valpariso, Lerwich), a part of the port (London, Tilbury Docks), an anchorage of it, or a logbook's voyage string ("Downs via St Helena"). Each keeps its id and row and gets `same_place_as`, the port it is folded into; the Linked Places export writes one feature for the two. |
| `port_review_queue.tsv` | Ports with no link, and joins of two sources made by name alone because one has no point, largest first, with entries of the same name. |
| `PORT_GAZETTEER_REPORT.md` | Counts. Regenerated each build. |

## How a port is linked

Identifiers and labels come only from the local Wikidata snapshot, never from memory. `link_basis` says which
rule applied:

- `name_and_within_40_km` / `name_and_within_300_km`: the port's name equals the entry's English label or an
  alias, and the entry lies within that distance of the source's point (40 km for timber ports, 300 km for the
  rougher logbook points). Of several, the entry with most sitelinks.
- `settlement_at_the_point`: a timber port whose name matches nothing (period spellings such as Christiania or
  Sundswall) takes the settlement with most sitelinks within 3 km of its point. This is a weaker basis: it
  says what stands at the point today, and should be read as such.
- `curated`: a row of `curated_port_links.tsv`, drafted with Claude from snapshot lookups and not yet reviewed
  by hand.

- `similar_name_and_within_15_km`, `name_without_port_word_and_within_15_km`,
  `name_begins_entry_name_and_within_10_km`, `bracketed_name_and_within_15_km`,
  `vector_search_and_within_20_km`, `…_hemisphere_corrected`: links made for the ports of Urquhart (1910) from
  the position the book prints, where the plain name rule found nothing. They are weaker in that order; the
  vector-search links in particular have not been checked one by one.

A port is never linked by name alone. A trial of that rule put "Havre" in Montana.

An entry of Urquhart joins a port already in the gazetteer when one of its names (the book's index gives
alternates) is that port's name and the two lie within 500 km; otherwise it is a new port. A port with no
point of its own is placed for this test by its curated link (the logbooks' Rio is Rio de Janeiro, so the book's
Rio Marina on Elba stays apart). Where the book or the port has no point at all, the entry joins by name alone
only if the book uses that name once, and the join is listed in `port_review_queue.tsv`. Some entries are kept
apart by hand because a port 200 km away shares the name (Basse-Terre of St Kitts, not of Guadeloupe). Two
entries of the book are never joined to each other, so the book's three Nykiöbings stay three ports. Where a port has no
timber or Enslaved.org point, the link made from the book's printed position is taken before one made from a
logbook's rough position. Ports of the same place under different names (Cattaro and Kotor) stay separate
rows, as elsewhere in the gazetteer, and share a Wikidata entry. The gazetteer carries the book's identifier,
country and page for each port; the description and charges are in `urquhart_1910_ports.jsonl`. On the website's map,
clicking a port the book describes opens that text (`docs/data/urquhart-ports.json`, written by the site build).
The import and export lists, item by item and linked to the commodity vocabulary, are in
`layer2_llm/urquhart_1910/`.

## Urquhart's *Dues and Charges on Shipping* (1910)

The fifth source of `port_gazetteer.tsv`: G. D. Urquhart, *Dues and Charges on Shipping in
Foreign and Colonial Ports*, 14th ed. (London: George Philip & Son, 1910; Internet Archive
`dueschargesonshi00urqurich`; public domain). It describes the trading ports of the world outside the United
Kingdom, country by country, and for most gives a latitude and longitude, the population, the goods imported
and exported, the harbour, pilotage and the charges on a ship.

The text is a machine transcription of the 1,722 page images (Gemini, December 2026), not checked by hand.
The scan lacks printed pages 792–793, 820–821 and 930–931 (it repeats neighbouring leaves in their place),
and the model returned nothing for page 1602, a table of New Zealand light dues.

| File | Contents |
|---|---|
| `urquhart_1910_ports.tsv` | One row per port heading: names, country (the chapter's running head) and section, printed page, position as printed and in decimal degrees, population, imports, exports, and which other fields the book prints. |
| `urquhart_1910_ports.jsonl` | The same ports with everything printed about each: the opening description and every side heading (Accommodation, Pilotage, Port Charges, Pro Forma Charges ...) with its text, in order. |
| `urquhart_1910_countries.jsonl` | The country and colony chapters' own opening sections (commerce, shipping, currency, weights and measures). |
| `urquhart_1910_index_names.tsv` | Every name in the book's index, the page it points to and the port entry it belongs to. The index names about 3,400 places, many of them minor landings described inside a larger port's entry. |
| `urquhart_1910_wikidata_links.tsv` | Each described port and the Wikidata entry linked to it, with the basis and the distance from the printed position. |
| `urquhart_1910_vector_search.tsv` | What the Wikidata vector search returned for ports the rules did not link: candidates, not links. |

Made by `scripts/extract_urquhart_ports.py`, `scripts/ground_urquhart_ports.py` and
`scripts/search_urquhart_ports_wikidata.py`. The rule for a link is the gazetteer's: a name and a position
together, never a name alone. The book's own position does the work the timber project's geocodes do. The
`link_basis` values are set out at the head of `ground_urquhart_ports.py`; the weaker ones (a near spelling,
a search result near the point) are named as such. A port the book gives no position for is left unlinked.

`coord_status` is `suspect` where a position reads cleanly but falls outside its continent, which is a wrong
hemisphere letter in the book or the transcription (Fremantle is printed in north latitude). Nothing is
corrected in the extraction; the link, where one is made, says `hemisphere_corrected`.

## Urquhart's first edition (1869)

G. D. Urquhart, *Dues and Charges on Shipping in Foreign Ports*, 1st ed. (1869; Internet Archive
`duesandchargeso00urqugoog`, a Google scan; public domain). The same book forty years earlier, before the
colonial chapters were filled out: 453 port headings in 722 printed pages, against about 1,900 in 1910. It is
**not a source of `port_gazetteer.tsv`**. Its ports are linked to the 1910 edition and reach the gazetteer
through it.

The text is a machine transcription of the 755 page images (Gemini, December 2026), not checked by hand. What
to know before using it:

- **Pages missing from the scan.** Printed pages 72, 248, 270, 273, 290–291, 378–379, 556, 580–581, 640–641 and
  654–655 are not in the scan. Scan pages 95, 245–246, 273 and 575 repeat a neighbouring leaf. The printed
  page numbers drift against the scan (from 23 pages to 13) as leaves go missing; the extractor follows the
  printed numbers.
- **Gutter clipping.** About twenty pages are cut off at the inner margin, so lines lose their first letters
  ("'ORTUGAL", "capulco"). The transcription marks what the model could not read as `[illegible]` (71 ports
  have some). Headings are mended where the index or the chapter makes the reading certain.
- **`country` is the book's chapter, not the port's country.** The 1869 chapters are sovereign powers with
  their colonies ("Spain" holds Cuba, Puerto Rico and Manila; "British Possessions" runs from New Brunswick to
  Labuan), and their edges are loose (the Black Sea ports of Russia follow Finland).
- **Little position or population.** The first edition prints a position for 26 ports (in the form
  "51·2·9") and no populations. Exports are printed for 175 ports, imports for 76.

| File | Contents |
|---|---|
| `urquhart_1869_ports.tsv` | One row per port heading, in the 1910 table's columns: names, chapter, printed page, position as printed and in decimal degrees, imports, exports, the fields printed. |
| `urquhart_1869_ports.jsonl` | The same ports with all their text: description and side headings in order. |
| `urquhart_1869_countries.jsonl` | The chapters' own opening sections (money, weights and measures, general regulations). |
| `urquhart_1869_index_names.tsv` | The book's index (at the front in this edition): 1,071 names, with the page and the port entry each belongs to. |
| `urquhart_1869_links.tsv` | Each 1869 port, the 1910 port it is, and that port's gazetteer `port_id`, Wikidata item and position. |
| `curated_urquhart_1869_chapters.tsv` | For each 1869 chapter, the 1910 countries its ports may lie in, with a reason. |
| `curated_urquhart_1869_links.tsv` | Links made or refused by hand, each with a reason. |

Made by `scripts/extract_urquhart_ports.py` (with `OE_URQUHART_EDITION=1869`) and
`scripts/link_urquhart_1869_ports.py`. A link is a name and a chapter together: a name of the 1869 port (the
heading, its parts, the index's other names) equal to a name of exactly one 1910 port in the countries the
chapter covers, and within 50 km where 1869 prints a position. `link_basis` says which rule made it (the
values are set out at the head of `link_urquhart_1869_ports.py`); `similar_name_in_chapter_countries` (a near
spelling, Mogadore / Mogador) is the weakest automatic one. Of the 453 ports, 419 reach a gazetteer port and
394 a Wikidata item. 45 links are made by hand: older spellings the rules miss (Foo-Choo-Foo for Foochow,
Hakodadi for Hakodate), island or river headings whose text names their port (Madeira: "Funchal ... is the only
port of entry"), and two misprinted positions (Acre's longitude, Dominica's latitude). 34 ports are left
unlinked by hand, with a reason: islands, rivers and countries described as a whole (Cuba, the Loire, New
Granada), and ports the 1910 edition or its extraction lacks (Omoa, Realejo, Ascension; Acapulco falls in
the pages missing from the 1910 scan).

## Urquhart's 3rd (1875) and 7th (1892) editions

The same book at two more points: the 3rd edition (1875; 1,283 port headings in 1,114 printed pages) and the
7th, revised by John Green (1892; 1,508 headings in 1,167 pages). Like 1869, they are **not sources of
`port_gazetteer.tsv`**: their ports reach the gazetteer through the 1910 edition. Both are machine
transcriptions of the page images (Gemini, December 2026), not checked by hand. The 1892 edition has slips
and lettered pages pasted in; the extractor joins them to the page before. Chapters the index leaves out are
given in `curated_urquhart_chapter_starts.tsv`; a bracketed chapter (`[India]`, `[West Indies]`) is one the
book does not print as a heading. 1875 prints a position for 617 ports, 1892 for 792; exports are printed for
549 and 675, imports for 331 and 420. Neither prints populations.

The files follow the 1869 pattern, with the edition in the name: `urquhart_{1875,1892}_ports.tsv`,
`_ports.jsonl`, `_countries.jsonl`, `_index_names.tsv` (1,943 and 2,438 names), `_links.tsv`, and
`curated_urquhart_{1875,1892}_chapters.tsv` and `_links.tsv`. Made by `scripts/extract_urquhart_ports.py`
and `scripts/link_urquhart_1869_ports.py`, each run with `OE_URQUHART_EDITION=1875` or `1892`. These editions
print far more positions than 1869, so one more basis is used: `same_name_position_disagrees`, a single 1910
port of the same name in the chapter's countries whose position is more than 50 km from the printed one. It is
usually a misprinted figure (Rusoer's longitude is printed 89° E), but it should be checked before use.

1,190 of the 1875 ports reach a gazetteer port (1,087 a Wikidata item); 1,420 of the 1892 ports do (1,292).
Every port is decided: none is left `not_linked`. Hand-made links (125 in 1875, 120 in 1892) are:
- the 1869 decisions carried forward where the name is the same (44 and 37), with the 1869 reason and a note
  where the chapter differs;
- spellings the rules miss (Calmar, Juffna, Sinoub, Gonda for Gouda);
- older names (Port de France for Nouméa, La Chimba for Antofagasta, Aspinwall for Colón);
- towns entered by their port (Remedios by Caibarién, Taiwan-fu by Anping);
- chapter slips (Champerico in the United States chapter).

Ports left unlinked by hand (91 and 84) are:
- islands, seas, rivers and countries described as a whole (Bermuda, the Black Sea, the Paraná, Paraguay);
- section and table headings read as ports;
- ports the 1910 extraction lacks: Zanzibar, Hong Kong, Gibraltar, Shimoda, the smaller Gold Coast and Swedish
  sawmill ports, and the Pacific guano islands.

## Ports that are the same place

Several rows can name one place: the CLIWOC logbooks spell a port many ways and write voyages as names
("Carlise Bay Barbadoes", "Canton via Australia"), and several sources name the same harbour by its docks or roads.
`curated_port_merges.tsv` folds such a row into the port it names (`same_place_as` in the gazetteer). Ids are
permanent, so the folded row stays, and the tables that cite it (TTJ, archive, Urquhart, graph) are unchanged; the
Linked Places export adds its names to the kept port and writes no feature for it. A group of rows that share one
Wikidata entry but are different places (Shields and South Shields, Bilbao and Portugalete, Windsor and Sandwich ON)
is not folded.

The 2026-12-18 review of the unlinked ports (drafted with Claude from the Wikidata snapshot and the sources' own
names and points; not yet checked against dated passages) added 344 links to `curated_port_links.tsv` (ten of them replacing earlier refusals that had found no entry) and 334
folded rows. Its working table, with a class for every unlinked port (a known place, a spelling of a port already
here, a voyage string, an anchorage, an OCR misreading, an obscure or ambiguous name), is kept outside the
repository.

## Names that are not ports

A logbook gives "China", "Afrika" or "Nouvelle Hollande" as where a voyage began or ended, and the gazetteer
takes every such name. `place_kind` says what each entry is: `port`, or for the names in
`curated_not_ports.tsv` a `continent`, `country`, `region`, `large_island`, `sea_or_strait`, `landfall` (a headland a
logbook takes its departure from, such as the Lizard) or `at_sea` ("Off Cadiz", "Searching For An Island"). Those entries are
kept, because that is what the source says, but they are not counted as ports, are left off the website's map,
and carry their kind in the Linked Places export. An island colony whose name stood for its one harbour
(Barbados, Malta, Mauritius, Hong Kong) is left as a port; a mainland colony (Sierra Leone, Gambia, Suriname) is not, nor is a stretch of coast or a group of places Enslaved.org names together (Gold Coast, Windward Coast, Bight of Benin). The list was made by hand, reading every entry whose linked Wikidata entry is not described as a settlement
or port and every unlinked logbook name. Bays, roads and anchorages are left as ports, and so are capes that
were trading places (the Cape of Good Hope, Cape Palmas). It will not be complete.

## Lloyd's Register, 1830s (provisional)

`lloyds_1830s_ports.tsv` lists the places named in the Lloyd's Registers of 1830 (Shipowners' book), 1833
(Underwriters' book), 1834 and 1838, about 57,000 ship entries. A register names a place in three roles: the
port a ship belongs to (from 1834), its destined voyage, and where it was built. The gazetteer carries the
three counts per port (`lloyds_1830s_home_port_entries`, `_destination_entries`, `_built_entries`) and the
source tag `lloyds_register_1830s`.

This is provisional. It rests on one machine reading (Chandra OCR) of four volumes, not checked by hand, and
the OCR is known to misread and sometimes to invent text. More volumes will be added, and a ship's entry
repeats from year to year, so agreement across years is expected to correct it.

On faint pages the OCR sometimes repeats one row many times; three or more identical rows running are counted
once (537 rows left out, all in the 1838 volume).

The registers contract most names (Sndrlnd, Liverp'l, Qubc) and print no positions. A printed form is linked
to a port only when exactly one port fits, by the same name, by vowels left out, by an apostrophe standing
for missing letters, or by a form cut short with a full stop; or by a decision in
`curated_lloyds_1830s_places.tsv` (`curated_port`), which also marks the names that are countries, provinces,
seas or trades ("Coastr", "Baltic", "Wales"). Thirty British and Baltic ports the registers name were in no
other source; they are new ports with a Wikidata entry chosen by name and description from the snapshot
(`curated_lloyds_1830s_new_ports.tsv`, `link_basis` `lloyds_1830s_curated`). Forms linked only by looser
rules, and unlinked forms, are not in the table. The contracted spellings are in `port_name_variants.tsv`
with `name_form` `contraction`, and are left out of the Linked Places export. The parsing and linking
scripts are not yet in this repository.

Six forms of this table are withdrawn (`curated_lloyds_1830s_withdrawn.tsv`, with reasons) because the
1830-1900 reading below links them to another place: Grmth is Garmouth, not Greymouth; Ulvrstn is Ulverston,
not Ulverstone in Tasmania.

## Lloyd's Register, 1830-1900 (provisional)

`lloyds_register_places.tsv` lists the places named in the ship entries of 81 volumes of Lloyd's Register,
1830-1900 (about 1.18 million entries; volumes, scans and ship links in
[jburnford/lloyds_register](https://github.com/jburnford/lloyds_register)), one row per role (`port_belonging_to`,
`destined_voyage`, `built_where`) and printed form used three times or more, with the entries, ships, volumes,
first and last year, and how it was linked (`link_basis`). It is written by `scripts/lloyds_places_all.py`
from that repository's `data/` folder; the gazetteer carries the three counts per port
(`lloyds_1830_1900_home_port_entries`, `_destination_entries`, `_built_entries`) and the source tag
`lloyds_register_1830_1900`.

Provisional, like the 1830s table: one machine reading (Chandra OCR), not checked against the page.

A form is linked by, in order: a hand decision in `curated_lloyds_places.tsv` (then the 1830s one); the same
form in the 1889-90 table (`earlier_lloyds`); register notation printed where a place belongs
(`register_notation`); the rules above (exact name, apostrophe, cut short, vowels left out; tried also with a
printed state or province cut off, `_without_region`, which must then appear in the port's Wikidata
description, and with OCR digits read as letters, `_ocr_digit`); a port's name printed with its builder
("Short Bros. Sunderland", `place_with_builder`). A four-letter form that keeps a vowel only proposes a port
(`short_vowels_dropped`: Berm. fits Bierum). Where no rule decides, the same ships' other entries vote: a ship's
place of build never changes, so two or more ships, three for the port of registry, at least three in four
agreeing and the printed letters fitting the port's name, give `same_ships` (never for destinations, which
change from voyage to voyage). Same-ships links stay in the table and do not enter the gazetteer.

`curated_lloyds_places.tsv` holds the hand decisions for the most-used open forms (379 forms), each with its
reason: `port`; `place_in_port` (Pallion, Southwick: in the port of Sunderland); `place`, a place no source here
had named, by its Wikidata entry from the snapshot, checked by description and position (New Quay, Garmouth,
Camogli), which becomes a new port in the gazetteer (`link_basis` `lloyds_curated_place`); `region`, `country`
and `sea` with a Wikidata entry, reusing the entry the CUST 4 origins use where there is one (Ceylon is British
Ceylon); `trade`; `not_a_place`; and `undecided`. Of all uses, 82% of home ports and 63% of places of build are
linked to a gazetteer port, and 3% of places of build to a new place; most destinations not linked are regions
or seas (West Indies, Mediterranean).

## Thin evidence

`thin_evidence` marks a port that only Enslaved.org names, and from no more than two shipping events (Kendal:
two events, both in 1800). Enslaved.org types the place as a port, and that is all that is known here; the
events may record where a ship was registered or owned, not a voyage from the place. These ports are kept and
shown as faint dots on the website's map.

## Lloyd's Register, 1889-90

`lloyds_1889_90_ports.tsv` lists every port of registry printed in *Lloyd's Register of British and Foreign
Shipping* for 1889-90 (the "Universal Register"), with the number of ships registered there and the flag most
of them fly. It is a machine transcription of the page images, not checked by hand. About 9,700 sailing
vessels have no port because the column was lost in the gutter of the scan.

The register is a list of real ports: a ship was registered at each. What is uncertain is which place a
printed name is. The register gives a name and no position, so a name cannot be checked against a point as
the other sources' names are. A link here rests on:

| `link_basis` | The name is matched to |
|---|---|
| `gazetteer_name`, `gazetteer_name_without_region` | a port already in the gazetteer with that name; where several share it, the region printed after the name, the flag, or (a bare name under the British flag) the one home port decides |
| `gazetteer_printed_abbreviation` | a gazetteer name the printed form shortens ("Constntnple"), when it has an apostrophe or leaves out only vowels |
| `wikidata_name_and_flag_country`, `wikidata_name_and_printed_region` | a Wikidata settlement, port or island with that name whose description names the flag's country, or the printed region ("Machias,Me.") |
| `shortening_of_linked_printed_name` | another printed form under the same flag, already linked ("W.Hartlepl." / "W.Hartlepool") |
| `curated` / `curated_no_link` | a hand-checked choice; `curated_note` says why. The largest ports and those a review found wrong are settled this way, many from where the ships were built and who owned them |
| `not_linked...` | nothing; `candidates_not_links` gives hints only |

`other_places_of_that_name` counts the other Wikidata entries with the same name in the same country or
region (there are two Maitlands in Nova Scotia); `other_places` lists them. A link with a count above zero is
the one to check first. `name_form` marks a printer's shortening (`printers_abbreviation`) and a name printed
with its region (`name_with_region`) apart from a name as it would be written (`as_printed`).

In the gazetteer a Lloyd's name linked to a port already there adds its spelling and its ships
(`lloyds_1889_90_ships`) and changes nothing else about that port. A name linked to a place no port here has
becomes a new port whose `link_basis` begins `lloyds_`, so these weaker links can always be told apart.
Unlinked names are not in the gazetteer yet. The scripts that read the register and make this table are not
yet in this repository.

## Spellings of each port's name

`port_name_variants.tsv` has one row for each way a source writes a port's name: the port, the spelling as the
source has it, the source, how often the source writes it that way (`occurrences`, counted in shipments,
logbook days, shipping events, table rows or entries, as `counted_in` says) and the years.

`years_are` says what the years mean. `attested` means the spelling itself is found in those years: the first
and last logbook year that writes the name that way, the years of the voyages Enslaved.org records there, the
years of the Canadian tables, 1910 for Urquhart. `source_span` means only the period the source covers is
known, which is the case for the *Timber Trades Journal* lists (1874–1900). A blank means the source gives no
year for that name.

Capitals are kept as the source has them, so `GOTHENBURG` and `Gothenburg` are separate rows. `name_form` is
`as_recorded` except for Lloyd's Register, whose forms are marked as above; only its `as_printed` forms go into
the Linked Places export.

## Linked Places export

`port_gazetteer_linked_places.json` is the gazetteer in [Linked Places format](https://github.com/LinkedPasts/linked-places-format),
the form the [World Historical Gazetteer](https://whgazetteer.org) takes, written by
`scripts/export_linked_places.py`. Each port is one feature with its point, its Wikidata link (`closeMatch`,
because the entry is the place the port is at, often a town or an island and not the harbour) and each spelling
with a citation to its source. A spelling carries a date only when its years are `attested`. The port
identifiers in the file do not yet resolve to pages on the website.

## Coast, lake, river or neither

`port_water_setting.tsv` says where each port with a point lies, measured against
[Natural Earth](https://www.naturalearthdata.com) 1:10m coastlines, lakes and rivers by
`scripts/flag_inland_ports.py`:

| `setting` | Meaning |
|---|---|
| `coast` | within 15 km of the sea |
| `lake` | further from the sea and within 10 km of a lake, named in `water_name` (the Great Lakes ports, the IJsselmeer) |
| `river` | further from the sea and within 10 km of a river the map shows, named in `water_name`. `river_rank` is Natural Earth's: 0 to 5 are the world's great rivers, higher numbers smaller ones |
| `no_mapped_water` | none of these |

`km_to_sea` is given for every port up to 150 km, so another threshold can be applied.

The measure is taken from the port's point, which is usually the centre of the town it is linked to, and the
map is coarse, so it is good to a few kilometres only. `no_mapped_water` between 15 and 30 km from the sea is
usually a port up an estuary or on a river the map leaves out (Glasgow, Lübeck, Brisbane). Further inland it
is a canal town, a wrong point or link, or a name that is not a port at all (a country, the middle of an
island): those rows are the ones to check.

## Encyclopaedia Britannica, 1771–1860

`britannica_port_articles.tsv` links the ports of the gazetteer to the articles about them in the ten editions
and supplements of the *Encyclopaedia Britannica* digitised by the National Library of Scotland (first edition
1771 to eighth edition 1860), one row per article per edition, so that what the encyclopedia said about a port
can be followed from one edition to the next. The articles are those parsed and linked to Wikidata in the
`encyclopedia2-26` project (its `grounding/README.md` describes how: candidates from the same Wikidata snapshot,
rules, then a language-model check of the doubtful ones, each article carrying the rule that linked it);
`article_url` opens the article on the [Britannica wiki](https://jimclifford.ca/britannica-wiki/). Made by
`scripts/extract_britannica_port_articles.py` after the gazetteer is built.

The encyclopedia is not a source of ports here: it adds no port to the gazetteer and does not count towards
`sources` or `thin_evidence`. An article says what was written about the place in that year, not that ships used
its harbour. `calls_it_port` records whether the opening of that edition's article calls the place a port,
sea-port, haven or harbour; `place_type_word` is the word the opening uses ("town", "city", "island").

| `link_basis` | The article is linked when |
|---|---|
| `same_wikidata_entry` | the article's Wikidata entry is the port's |
| `same_name_within_25_km` | the headword is one of the port's names, the article's entry lies within 25 km of the port's point, the article describes a town, an island or a place of no stated type, and its entry is not a larger or different unit (arrondissement, province, county, district, bay, waterway, river, fortress). This catches ports without a Wikidata link (Lyme, Mandavee, Segna, Port Royal) and ports linked to a municipality or district where the article's entry is the town (Batavia, Calcutta) |

Four links of the name rule (Old Aberdeen, Newton-on-Ayr, Crete for Candia, the Aeolian Islands for Lipari) and
four grounding errors in `encyclopedia2-26` (ALCINOUS, a mythical king, put at Corfu; BERWICK#3, the Duke of
Berwick; FREDERICKSHALL, which is Halden, put at Fredrikstad; BADELONA, which is Badalona, put at Barcelona) were
found by reading and are refused in the script.

Of 3,671 ports, 1,125 have at least one article: 5,707 rows (EB.1 517, EB.4 605, EB.5 660, EB.9 693, EB.10 717,
EB.11 700, EB.15 809, EB.16 957, supplements 49). 499 of them have an article in the first edition of 1771, and
379 first appear in 1842 or 1860. 306 have an article in each of 1771, 1797, 1842 and 1860. For 168 ports a
later edition is the first to call the place a port (87 of them in 1860: Aden, Colombo, Cork, Danzig, Drammen,
Trondheim ...), which may reflect a change in the place, in the encyclopedia's interests, or only in how much its
articles say. In a hand-read sample of 30 links by Wikidata entry, all 30 were right.
