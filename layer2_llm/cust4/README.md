# Layer 2: TNA CUST 4 import ledgers (`llm_extracted`)

Rows read by a language model from page images of the CUST 4 ledgers (*Ledgers of Imports under Countries*,
The National Archives, Kew). This is Layer 2. It is kept apart from Layer 1 (`human_transcribed`,
`human_trade/layer1_human/`) and never mixed into it. The page images are Crown copyright and stay private;
the figures here are derived data, cited by TNA reference and ledger page.

Build: `python scripts/build_cust4_layer.py` (input root: `$OE_CUST4_ROOT`, one `<vol_id>_rows.csv` per volume).
A new volume needs no code change unless its column layout is new; an unknown layout stops the build.

## Files

| File | What it is |
|---|---|
| `cust4_observations.tsv.gz` | One row per ledger line and division (London, Out Ports, England, Scotland, Great Britain). |
| `cust4_headings.tsv` | Every distinct heading: how it was read, the concept it maps to, and on what basis. |
| `cust4_review_queue.tsv` | Headings with no concept yet, largest first, with candidate concepts. |
| `cust4_units.tsv` | Every unit spelling and its normalised key. |
| `cust4_repeated_images.tsv` | Page images transcribed twice: each image left out of the layer, the image of the same page that is kept, and how many of their lines are the same. Regenerated on every build. |
| `cust4_origins.tsv` | Every printed country or place of origin, the place it is linked to, and the years it appears in. |
| `curated_cust4_origin_crosswalk.tsv` | The curated link from each printed origin to a place, with a reason per row. |
| `curated_cust4_minted_places.tsv` | Places defined by the project where Wikidata has no fitting entry. |
| `CUST4_INGEST_REPORT.md` | Coverage, arithmetic checks, and agreement with the hand transcription. Regenerated each build. |
| `curated_cust4_heading_crosswalk.tsv` | Curated heading-to-concept decisions, each with a rationale. |
| `curated_cust4_minted_concepts.tsv` | Concepts defined from ledger headings that the vocabulary did not name, each placed in a commodity group with a rationale. |
| `curated_cust4_class_prefixes.tsv` | Class headings of the ledger and the concept a line under them falls back to. |
| `curated_cust4_ledger_files.tsv` | How many image files each year's ledger is held in. A year with fewer parts in the build is partly transcribed; the chart over time draws it lighter. |
| `curated_cust4_unit_scales.tsv` | For each normalised unit, the family it measures (weight, grain measure, liquid measure, timber measure, number...), the part its first figure stands for, and how many parts a reading may have. The chart over time uses it to turn amounts such as `12.3.14` cwt into one quantity. A unit not in the table is not added up, and a new unit in the data stops the build until it is placed or left out on purpose. |
| `curated_cust4_abbreviations.tsv` | Status wording and clerks' abbreviations, as patterns. |

## Parts in the build

125 ledger parts covering 34 years, 1809 to 1899. `CUST4_INGEST_REPORT.md` lists them with their line counts. A part
is admitted when every page has been transcribed, after a per-part check of the ledger's own sums and of figures
that could not be read; the rates are close to those of the parts admitted before, era by era.

- `1841_CUST-4-36_01` is partial (44 of 98 pages); the rest of 1841 is not yet transcribed.
- `1809_CUST_4-5` has no entry in the transcription run log; it is kept as read.
- In `1820b_CUST_4-15`, as in 1815, the headings were not carried across to the facing page of many openings:
  43% of its lines are flagged `heading_not_read` and stay unmapped, though their country and figures are kept.
- A second transcription of `CUST 4/40` part 5 (`1845_CUST_4-40_5`) repeats the pages of `1845_CUST-4-40_5` and is
  left out.
- Some pages were photographed twice, as the next image or the one after, or again at the start of the next part
  file (images 1 to 52 of the second 1830 part repeat images 71 to 122 of the first), and both images were
  transcribed. The build compares images of a volume by the figures on their lines, ignoring the heading and origin
  wording, which the two readings often give differently. Only lines with at least five digits count, so that small
  sums do not match by chance. Two images are one page when at least 40% of the lines on each are the same: true
  repeats share 46% or more, chance matches 16% or less. The image with more lines is kept and the others are left
  out: 331 images and 10,269 lines in all, most in 1830 (1,951 lines), 1850, 1845 and 1825.
  `cust4_repeated_images.tsv` lists them. Where the ledger has its own abstract (1870 to 1899), the countries' lines
  now agree with it far more often. In 1880, for instance, 243 of 310 commodities agree to within 0.5%, against 140
  before. Wheat in 1880 sums to 55,261,994 cwt against the abstract's 55,261,924.
- 518 printed origins are not yet linked to a place (`link = not_yet_linked` in `cust4_origins.tsv`), and their
  lines are not on the map. Most years have 88% or more of their lines on the map; 1862, 1867, 1870, 1875 and 1882 to
  1899 have between 61% and 79%, because the later ledgers word their countries differently ("Australasia:
  Victoria", "British India: Bombay").

## How a ledger line is read

- **Verbatim wording is kept** in `commodity_as_printed` and `commodity_group_as_printed` (the class heading
  in the margin, such as *Wood* or *Skins*). `heading_full` joins the two; `heading_core` is the same with
  abbreviations expanded and status wording removed. Only `heading_core` is used for matching.
- **Status wording becomes `status_qualifiers`**: `warehoused`, `free`, `british_plantation`,
  `foreign_plantation`, and from the 1850 ledger `british_possessions`, `not_british_possessions`,
  `british_taking` and `foreign_taking` (fish, and whale oil, whalefins and seal skins "of British fishing", written "Br. Fy" in 1823 and 1824). *Sugar, Br. Pltn. not Clayed, Warehd.* and *Sugar, not Clayed* reach the same concept
  and stay distinguishable.
- **Quantities** are kept as written (`qty_british_bottoms`, `qty_foreign_bottoms`, `qty_total_as_printed`).
  `amount_as_printed` is the printed total, or the single entry when only one of British or foreign bottoms is
  filled; `amount_basis` says which. Compound quantities (cwt. qr. lb.) are not converted.
- **Values and duties** are kept as written and also given in decimal pounds (`value_pounds`, `duty_pounds`).
- **A line with nothing entered** is kept as one row with `row_kind = listed_no_entry`. Country totals have
  `row_kind = country_total`.

## Ledger layouts

- **1809 layout (`era1`)**: London and Out Ports (quantity by British and foreign bottoms, total, value), then
  England, Scotland and Great Britain (quantity, value, duty).
- **1823 layout (`era2`)**: England, Scotland and Great Britain only (quantity, value, duty); no London and
  Out Ports columns and no British and foreign split.
- **1840 and 1850 layout (`era3`)**: one set of columns for the whole kingdom, written here as `destination =
  United Kingdom`: quantity by British and foreign ships, total, official value, gross duty. Goods rated by
  value have `unit_as_printed = Value` and a quantity in pounds, shillings and pence.

- **1855 and 1860 layout (`era4`)**: as 1840 and 1850, with a second value column. `value_as_printed` and
  `value_pounds` hold the official value (the old fixed-rate valuation); `real_value_as_printed` and
  `real_value_pounds` hold the real value. The two are different measures and must not be added or compared
  as one series. Values in this layout are in whole pounds. The 1860 ledger gives the real value only.
- **1870 layout (`era5`)**: one value for the whole kingdom, the computed real value in whole pounds, and nothing
  else: no quantity, no split by flag, no official value and no duty. It is the same measure as the real value of
  1855 to 1867, so it is written in `real_value_as_printed` and `real_value_pounds` without a flag. About 3% of
  values carry the transcriber's `[?]` mark for an uncertain figure (`1[?]6`); they are kept as read, flagged
  `real_value_not_lsd`, and have no value in pounds.
- **1875 to 1899 layout (`era6`)**: one quantity and one value for the whole kingdom, with no split by flag, no
  official value and no duty. The value is the one declared by the importer, which replaced the computed
  real value in 1871. It is written in `real_value_as_printed` and `real_value_pounds`, and every such row is
  flagged `value_is_declared`: it is a current-price value like the real value, but not the same measure.
  The 1899 ledger enters each country's goods in two parts, free of duty and liable to duty; the part a
  line stands in is added to its `status_qualifiers`.

A line read with no heading at all carries the flag `heading_not_read` and stays unmapped. These are the
summary of countries at the end of a volume (1840), or the facing page of an opening whose headings were not
carried across (1815).

In 1823 and 1824 the summary of countries is entered under its region ("Foreign Kingdoms and States",
"British America, Islands of"). Those lines are read, and marked `not_commodity`: each is one country's total
over all goods.

In the 1850 ledger a page number is written on one side of each opening only. Rows read from the other side have
an empty `ledger_page`, carry the flag `ledger_page_not_read`, and are cited by TNA reference and image number.

## How a heading reaches a concept

`mapping_basis`, in order of precedence:

1. `curated_crosswalk`: a row in `curated_cust4_heading_crosswalk.tsv`.
2. `exact_heading`: the core heading equals an existing customs heading.
3. `rule_class_word_dropped`: *Corn, Wheat* is *Wheat* (only for class words that never name a commodity).
4. `rule_same_words_reordered`: *Seeds, Clover* is *Clover Seeds* (two or more words, plural ignored).
5. `gazetteer_form`: an unambiguous gazetteer form of one customs concept.
6. `hand_transcription_figures`: the Layer-1 hand transcription of the same ledger has a line for the same
   year and country with the identical value. This records how the hand transcribers filed the heading; the
   relation is `as_hand_transcribed`, and some of those filings are loose (*Boards, Pine* under *Pine Logs*).
7. `rule_class_prefix`: *Tea, Bohea* has no concept of its own, so it is filed as a kind of *Tea*. The class
   headings and their concepts are listed in `curated_cust4_class_prefixes.tsv`. The relation is always
   `narrower`. Where the vocabulary has no general concept for the class (wood, skins, glass, drugs), the
   line goes to the customs catch-all for that class, such as *Wood Unenumerated*.
8. `not_commodity`, `new_concept_needed` (curated), or `unmapped`.

`mapping_relation` is `exact`, `narrower` (the ledger heading is narrower than the concept, for example staves
by length class), `broader`, or `as_hand_transcribed`.

## Concepts minted from the ledgers

A heading marked `new_concept_needed` names a commodity that neither the customs vocabulary nor the
document-attested tier has. The reviewed step that follows is `curated_cust4_minted_concepts.tsv`: one row
per new concept, with a label, the commodity group it is placed in, and a rationale. These concepts form the
ledger-attested tier of the extended vocabulary (`htc:led_*`, `oe:attestationBasis "ledger_attested"`), built
by `scripts/build_commodity_gazetteer.py`. The hand-transcribed customs vocabulary (`htc:0001` to
`htc:2066`) is not changed by this layer.

- A heading the document-attested tier already names (*Gamboge*, *Squills*) is mapped to that concept
  instead of minting a new one.
- Several ledger headings that differ only in kind or wording share one concept (*Furs, Mole* and
  *Skins, Dog* under one concept for minor furs and skins).
- A minted concept has no Wikidata link and no facets of its own; it inherits its group's shared facets.

## The crosswalk table

Columns: `match_type` (`key` or `pattern`), `heading_key`, `heading_example`, `action`, `relation`,
`concept_id`, `concept_label`, `rationale`. A `pattern` is a regular expression that must match the whole
normalised core heading. The build stops if a concept label no longer matches the registry, or if a row
matches no ledger heading (`OE_LENIENT_FIXES=1` lists stale rows instead).

## A note on the Layer-1 CUST 4 rows

Layer 1 already holds hand-transcribed CUST 4 rows (Canada, 1809 to 1852). Comparison with this layer shows
they are an edited transcription: headings were standardised (*Skins undrest, Bear* became
*Skins - Furs - Pelts Bear*), duty lines were summed (*Timber, Oak* and *Timber, Oak, Free* became one row),
and quantities were converted (7 dozen 2 tongues became 86). Their `commodity_as_printed` is therefore the
transcribers' heading, not the ledger's. `CUST4_INGEST_REPORT.md` lists every figure where the two differ,
with a test of which one satisfies the ledger's own sums.

## Origins and the map

The ledgers enter goods under the country or place they came from, as the clerks wrote it: 1,262 different
wordings in the parts read so far. `curated_cust4_origin_crosswalk.tsv` links each wording to a place, with a
reason per row, and `cust4_origins.tsv` lists every wording with its link and the years it appears in.

- A wording that the hand-transcribed customs data already grounds takes the same place.
- The others were linked to entries in a local Wikidata snapshot (identifier, label and coordinates copied from
  it, never from memory), drafted with Claude and not yet reviewed by hand.
- `relation` says how the wording stands to the place: `exact`, `part_of` ("Russia, Northern Ports" is part of
  Russia) or `wider` ("Denmark proper and Duchy of Holstein" is wider than Denmark).
- `coord_source` says where the point comes from: the entry's own point (`wikidata`), the hand transcription,
  or the entry's capital or principal port (`seat:<QID>`). The last is used where the fitting entry has no point
  in the snapshot (Company rule in India is shown at Calcutta, the Kingdom of Sardinia at Turin) or a misleading
  one (the Russian Empire's point is in Siberia, so its Baltic trade is shown at Saint Petersburg and its Black
  Sea trade at Odessa).
- Where Wikidata has no fitting entry, the project mints its own place (`oep:...`), defined with its point and
  reason in `curated_cust4_minted_places.tsv`. There are two: the Hanseatic Towns, and the Southern Whale
  Fishery, whose point is nominal.
- A wording may differ from the hand-transcribed data's link only if its reason names that link and says why.
- Totals, the abstracts at the end of a volume ("All Countries", "Abstract United Kingdom"), "Prize Goods" and
  similar headings are `not_place`. Wordings too general to place ("British
  Settlements", the Southern Whale Fishery) are `unresolved`.

The website's map is built from these two files, and is linked to a treemap of commodities by sector: choosing a
place shows what came from it, and choosing a commodity shows where it came from. Lines marked `not_commodity` (country
totals, shipping returns, the abstracts at the end of a volume) are left off the map, since they would count goods twice. Sizes follow value or the number of ledger lines.
The value is the one the ledger gives for the year, and the measure changes: official value at fixed rates to 1855,
computed real value from 1857 to 1870, value declared by importers from 1875. The map says which applies to the
year shown, and the sum over all years mixes the three. A point stands for the linked place, so a large country sits
at its centre and several wordings can share one point; the base map shows present-day borders.

Below the map, a chart over time draws one stacked bar per transcribed year. With a commodity chosen it shows the places
it came from; the commodity is followed through its substance group (all "Sugar" headings together, for instance),
because each ledger words its headings differently and a single heading would chart its wording rather than the
trade. With only a place chosen it shows what came from that place, by sector. Bars show each year's shares by default,
since the measure of value changes and coverage varies; the amount can be shown instead. Years only partly transcribed
(`curated_cust4_ledger_files.tsv`) are drawn lighter, and lines whose origin is not yet linked to a place are kept as
their own band so that the shares are shares of the whole year. "United Kingdom" as a printed origin is the abstract
at the end of a volume, not a place, and is left out.

For a chosen commodity the chart can count quantity instead of value, and does so by default, since the values are
official, computed or declared by turns while the amounts are what the clerks counted. An amount is read down its
unit's chain (tons, hundredweights, quarters, pounds; quarters and bushels; loads and cubic feet, a load being 50 cubic
feet) as `curated_cust4_unit_scales.tsv` sets out, and only amounts in one unit family are added together: a commodity
counted by weight in some years and by grain measure in others (wheat, for instance) is charted in one family at a time,
with a picker for the other. Amounts in other units, or that cannot be read down the chain, are left out, and the
subtitle gives the share of the commodity's lines that were counted and the years with no amount in the unit. The 1870
ledger gives values only, and units that are sums of money are not in the table.
