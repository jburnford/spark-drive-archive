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
| `cust4_figure_corrections.tsv` | Every figure corrected: against the ledger's totals (the countries of an article did not add up to it) or against a hand transcription, with the figure as read, the one used, the slip, and the total or source checked against. Regenerated on every build; see *Checks against the ledgers' totals*. |
| `curated_cust4_hand_checked_figures.tsv` | Figures read here that a hand transcription of the same page reads otherwise, where a second check (the line's rate, the ledger's own sums, or the abstract) agrees with the hand reading; with the evidence for each. A row whose figure is no longer the one read stops the build. |
| `cust4_origins.tsv` | Every printed country or place of origin, the place it is linked to, and the years it appears in. |
| `curated_cust4_origin_crosswalk.tsv` | The curated link from each printed origin to a place, with a reason per row. |
| `curated_cust4_place_groups.tsv` | For the chart over time: the places joined as one present-day country (Hanover, the Hanseatic Towns and Germany as Germany), with a reason per row; rows with no group record places deliberately left as printed. |
| `curated_cust4_minted_places.tsv` | Places defined by the project where Wikidata has no fitting entry. |
| `curated_cust4_origin_totals.tsv` | Per year, a combined account entered alongside its parts (1825: the East Indies and China, also entered by their parts). Its lines are kept as `origin_total` and not counted. |
| `curated_cust4_other_accounts.tsv` | Per year, sections of a ledger that are a different account rather than imports from that origin (1870: the imports into Ireland, under "Ireland" headings). Their lines are kept as `other_account` and not counted. |
| `CUST4_INGEST_REPORT.md` | Coverage, arithmetic checks, and agreement with the hand transcription. Regenerated each build. |
| `curated_cust4_heading_crosswalk.tsv` | Curated heading-to-concept decisions, each with a rationale. |
| `curated_cust4_minted_concepts.tsv` | Concepts defined from ledger headings that the vocabulary did not name, each placed in a commodity group with a rationale. |
| `curated_cust4_concepts_by_origin.tsv` | A concept that is a different commodity when it comes from a given place: the ledgers' "Teak" from West Africa is African oak (*Oldfieldia africana*), not teak, and is moved to African Teak (African Oak). Each row names the concept and the place by their labels, and the build stops if either no longer matches. |
| `curated_cust4_class_prefixes.tsv` | Class headings of the ledger and the concept a line under them falls back to. |
| `curated_cust4_class_remainders.tsv` | For a class heading followed by words that name a concept of their own (*Fruit, Oranges*; *Oils, Linseed*), whether the line goes to that concept (`remainder`) or stays with the class (`class`, as for *Oil, Linseed*, which is linseed oil, not linseed). A pair not in the table stops the build. |
| `curated_cust4_ledger_files.tsv` | How many image files each year's ledger is held in. A year with fewer parts in the build is partly transcribed, and is left off the map and the chart over time for now. |
| `curated_cust4_unit_scales.tsv` | For each normalised unit, the family it measures (weight, grain measure, liquid measure, timber measure, number...), the part its first figure stands for, and how many parts a reading may have. The chart over time uses it to turn amounts such as `12.3.14` cwt into one quantity. A unit not in the table is not added up, and a new unit in the data stops the build until it is placed or left out on purpose. |
| `curated_cust4_abbreviations.tsv` | Status wording and clerks' abbreviations, as patterns. |

## Parts in the build

125 ledger parts covering 34 years, 1809 to 1899. `CUST4_INGEST_REPORT.md` lists them with their line counts. A part
is admitted when every page has been transcribed, after a per-part check of the ledger's own sums and of figures
that could not be read; the rates are close to those of the parts admitted before, era by era.

- `1841_CUST-4-36_01` is partial (44 of 98 pages); the rest of 1841 is not yet transcribed.
- `1809_CUST_4-5` has no entry in the transcription run log; it is kept as read. It is the whole 1809 ledger: spark also
  holds a second digitisation of `CUST 4/5` in two files (`CUST-4-5_01`, `_02`), which is not transcribed.
- The 1809 to 1811 ledgers have no account for the East Indies and China; it first appears in 1812. Tea and other
  East India goods are therefore almost absent from those years.
- In `1815_CUST_4-10` and `1820b_CUST_4-15` the right-hand page of an opening carries England, Scotland and Great
  Britain for the lines whose headings, London and Out Ports are on the left-hand page (the previous image). The
  right-hand lines are the same ledger lines again: kept with `row_kind = facing_page` (flag
  `facing_page_of_previous_image`) and not counted (115 pages in 1815, 42 in 1820b). Counted, they added £32M to
  1815 and £13M to 1820. A page is read as a facing page when at least 30% of its England figures equal London plus
  Out Ports of a line on the previous image (on most pages 80% or more do). Joining each right-hand line to its
  left-hand line, which would add the Scotland figures, is not done yet.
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
- 397 printed origins, mostly rare wordings, are not yet linked to a place (`link = not_yet_linked` in
  `cust4_origins.tsv`), and their lines are not on the map. Every year has 90% or more of its lines on the map except
  1862 and 1870 (85%).
- Lines with no heading and no quantity whose value equals the sum of the other lines of their country (same year and
  division, possibly in the next part file) are the ledger's own total of that country, read as a line. They are kept
  as `country_total` (flag `unheaded_line_equals_country_sum`) and not counted: 1812 alone has 267, worth £42M.
- The summary of countries at the end of a volume (1812, 1823, 1824, 1840, 1857, 1860, 1862, 1880) gives one line
  per country for all its goods, in the United Kingdom column only, so most of its lines escape the test above. A
  page with no commodity heading, no quantity and a different country on at least 80% of its lines is read as such a
  summary: its lines are `country_total` (flag `summary_of_countries_page`) and not counted. Counted, the 1880
  summary alone added £532M to the year.
- The account totals entered under a heading are marked `not_commodity` in the heading crosswalk: the 1870
  "Foreign, Year" and "British Possessions, Year" lines (with the quarters), the 1880 "Foreign and Colonial Produce
  and Manufactures" line closing each country's account, and the 1820 "Official Value of Imports" summary lines.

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

A line read with no heading at all carries the flag `heading_not_read`. Most are the summary of countries at the
end of a volume or the facing page of an opening (1815, 1820b); both are marked and not counted (see above). The
rest stay unmapped.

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
   Where the words after the class name a concept of their own, `curated_cust4_class_remainders.tsv` decides:
   `rule_class_prefix_remainder` sends *Fruit, Oranges* to *Oranges*; a `class` row keeps *Wool, Cotton* (cotton
   wool, not sheep's wool) or *Oil, Linseed* with the class.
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
- The 1870 ledger has an account of the imports into Ireland ("Ireland", "Ireland (From all Parts)", "From British
  Possessions", "From Other Parts"), with the origin in the heading ("Corn: Wheat, Russia Black Sea"). It is a
  destination account, not imports from Ireland, and is kept as `other_account` (`curated_cust4_other_accounts.tsv`);
  "Ireland" in the earlier ledgers is a true origin. In 1810 Ireland's own produce is entered as a section under the
  margin heading "Irish Products and Manufactures" (butter, beef, pork, linen); the heading is read as a status of
  the goods (`irish_produce`), so each line reaches its article. Before, the section's 257 lines reached no concept
  and the 1810 charts left out Irish butter, nine tenths of that year's butter.
- "United Netherlands" (1830 only) is the United Kingdom of the Netherlands of 1815-1839 (present Netherlands and
  Belgium), not the Netherlands of other years; the chart over time shows it as a place of its own, even when places
  are joined by country (below).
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
(`curated_cust4_ledger_files.tsv`: 1841, 1847, 1867 and 1887 at present) are left off the map and the chart for now,
since their missing countries would make the shares and totals mislead; the map and the chart name them. A year whose
amount is under 2% of the commodity's median year is drawn as a dashed outline and left out of the ranking. Lines whose origin is not yet linked to a place are kept as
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

The ledgers enter one country under different places as its borders and their own headings change: India is "East
India Company's Territories" to 1860, "British Possessions" in 1860-1865 and Bengal, Bombay and Madras after; Germany
is Prussia, Hanover, Mecklenburg, Oldenburg and the Hanseatic Towns before it is Germany; Argentina is Buenos Ayres,
then the States of the Rio de la Plata, then the Argentine Republic. Charted place by place, such a country breaks into
short series that each rank low. By default the chart therefore joins places by the present-day country or territory
that holds their main ports (`curated_cust4_place_groups.tsv`: 149 rows, 38 countries, each with its reason); a
picker shows the places as printed instead, and the map always does. The rule is about ports, so Bengal joins India
though Bengal also takes in present-day Bangladesh, and the Straits Settlements join Singapore though Penang and Malacca
are in Malaysia. A place whose ports are now in several countries is left as printed, with a row saying why: Prussia
(Danzig, Königsberg, Memel and Stettin are now in Poland, Russia, Lithuania and Germany), the Austrian Territories, the
Ottoman Empire, "East Indies and China" (1812-1824), the "United Netherlands" (1830), the Channel Islands, the British
West India Islands, and Ireland. Danzig and Stettin, where the ledgers name them, join Poland. Dependencies that are
territories of their own today (Hong Kong, Puerto Rico, Martinique, Jersey) are not joined to the country that holds
them. The build stops if a row names a place not on the map, gives a country two labels, or leaves a country with one
place.

## Teak and African teak

The ledgers enter two woods under "Teak" or "Teake". From India, Burma, Siam and the Straits it is teak (*Tectona
grandis*), and the teak headings map to Wood and Timber Hewn Teak (`htc:0394`) from 1820 to 1899. From Sierra Leone and
the rest of the West African coast it is African oak (*Oldfieldia africana*), a shipbuilding wood sold in Britain as
"African teak"; those 40 lines (1823-1865) move to African Teak (African Oak) (`htc:led_african_teak`) through
`curated_cust4_concepts_by_origin.tsv`. Headings that only say a wood was "admitted as" or "formerly admitted as" teak
(stringy bark from Australia, and in 1847 ship-building woods entered free of duty as teak) are not teak and stay with
the unenumerated woods; in 1847 that includes 393 loads from Sierra Leone. Compared with a hand-compiled series of teak
imports (India, Siam, the Straits, Australia, British Guiana and West Africa, 1820-1899), the layer needed no figure
corrections: where the two differ and the ledger can test the line (by British + foreign = total, or the line's value
at the year's rate), the ledger supports the layer. That series' British Guiana column is greenheart and other
ship-building woods, not teak. The layer has no West African teak line in 1820, where the series has 4,411 loads.

## Checks against published series

Series that others compiled from the same ledgers, or from the Annual Statements printed from them, test both the
transcription and the mapping:

- **Palm oil from West Africa** (Lynn 1997, as carried in the African Commodity Trade Database, ACTD 2.0, Frankema and
  Meier zu Selhausen 2026). The layer equals Lynn's figure to the hundredweight in 1823, 1824, 1832, 1835, 1840, 1842,
  1845, 1875, 1880, 1885 and 1887, and in 1830 with Lynn's 27 cwt from Tripoli, Barbary and Morocco counted. Where they
  differ: 1837 (Lynn 3,000 cwt more) and 1825 (10 more), where the line's official value, at £1 a hundredweight, gives
  the layer's figure; 1882 (Lynn 3,000 more), where the layer's countries add up to the ledger's total for all
  countries; 1890 (30 more) and 1895 (70 fewer), where Lynn equals that total less the other countries; and 1899, where
  the layer is about 14,800 cwt short of the ledger's own total for all countries, so a line, probably Gambia, has not
  been read. ACTD's figures for 1850-1869 are its own estimates of a regional share, not ledger totals, and do not
  test the layer. The comparison found the 1880 and 1890 headings that name the colony in brackets ("Oils, Palm
  (Gambia)") had not reached Palm Oil; they now do.
- **Pepper from Sierra Leone** (the Annual Statement, as carried in the ACTD): the quantities are the same in all six
  shared years (1855, 1857, 1860, 1885, 1895, 1899), and the values in all but 1855, where the ledger gives the
  official value.
- **Catechu and gambier, 1823-1842** (a hand-compiled series): the same in 1824, 1835 (East India), 1837, 1840
  (Singapore) and 1842. In 1835 (Singapore, 13,410 cwt against 10,410) and 1840 (East India, 1,622 tons against
  1,522) the line's value at the year's rate gives the layer's figure. 1832 (East India) is open: the quantity read,
  469.0.25 cwt, and the series' 463 cwt both disagree with the line's value at the year's rate, about 459.6 cwt.
  "Terra Japonica, or Cutch" and the long form of "Dye-stuffs ... Cutch and Gambier" now map to Cutch and to Cutch and
  Gambier.

## Checks against the ledgers' totals

From 1870 each ledger closes with an abstract: the total of every article over all countries, entered under "United
Kingdom", "Abstract" or "All Countries". Where the countries of an article do not add up to it, a line has usually
been misread, and the build corrects a line only when the evidence points to that line alone:

- `exact`: one figure, one slip away from the figure as read (a digit misread, left out, added, or two digits
  swapped), makes the countries add up to the total to within a pound, and no other line or slip does. Figures of
  fewer than three digits are not used, since too many small numbers are one slip from a gap by chance.
- `near`: the countries exceed the total by at least £10,000 and 2% of it, and one slip that lowers one line (and no
  other) removes 98% of the excess, other small slips remaining.
- `doubled`: the excess is one line entered twice (same origin and figure); the second is kept as `repeated_line`.

The countries falling short of the total is not taken as evidence on its own, since lines missing or mapped to another
article do that. Only the figures in pounds change: the `*_as_printed` columns keep what was read, the line carries a
flag (`figure_corrected_to_total`, `figure_corrected_near_total`, `line_entered_twice`), and every change is listed in
`cust4_figure_corrections.tsv`. For 1855 to 1869, which have no abstracts, the import totals of Layer 1's hand
transcription of the Annual Statements stand in where an article has one total for the year (flags ending `_hand`).
The build corrects 74 figures, 67 against the abstracts and 7 against the hand totals, and sets aside 16 doubled
lines. Most
articles that still disagree do so because the abstract's heading and the countries' headings reach different
concepts, or because several slips fall in one article.

Tallow, checked against the hand transcription (the Annual Statements from 1853; CUST-based accounts before), now
agrees to within 1% in every year transcribed in full except 1882 (two slips in one article, 0.97) and 1890 (Russia
North read as 99,219 against about 9,929, 1.05). The quantities of 1810, 1812, 1820 and 1824, with England and
Scotland added, agree with the parliamentary accounts of tallow imported into Great Britain (1825 and 1828 returns)
to within 0.5%; Russia matches to the ton.

A check of official values was tried and left out: the official rate of a heading from a given origin is fixed, but
Scotland's rates differ from England's, several headings mix sorts with different rates, and the "Great Britain"
column mixes both, so too many lines depart from the rate for good reason. Tested against the hand transcription of
Canada (1809-1852), a rule that corrected any line whose value per unit a one-digit change brought back to its
heading's rate was right in 2 of 8 cases; the rate is used below only as a second check, never alone.

### Quantities against the abstracts

The abstracts give each article's quantity too. Checked against a hand transcription of the timber accounts
(1875-1899), the abstracts' quantities agree in 61 of 63 figures, and the two that differ were misread here. Where the
countries' quantities of an article, in one unit, do not add up to the abstract, one line's quantity is corrected
(`exact_quantity`, flag `quantity_corrected_to_total`) when one slip on one line, and no other, makes them add up to
within one unit, **and** the line's value per unit then lies within 1.5 times the median of the other countries' (at
least three) and nearer to it than before. Without the second test, a digit added to a small line too often fills a
gap left by missing lines and gives the line a tenth of every other country's price. The build corrects 8
quantities this way, among them stearine candles from Belgium in 1875 (149,877 cwt read for 49,877) and slates from
Portugal in 1895 (1,777,320 read for 1,177,320). The figure as read stays in `amount_as_printed` and
`amount_numeric`; the corrected one is in `amount_corrected`, which the chart's quantity mode uses.

### Figures checked against hand transcriptions

`curated_cust4_hand_checked_figures.tsv` corrects 14 figures (12 quantities, 2 values) where a hand transcription of
the same page reads the figure otherwise **and** a second check agrees with the hand reading: the line's own rate
(1820: Canada deals into London, £3,919 13s read for £5,919 13s, which is the Out Ports' rate on the same line), the
ledger's own sums, or the countries adding up to the abstract (1875: Canada hewn fir 235,310 read for 256,310 and
the abstract 1,506,357 for 1,508,357). The hand transcriptions used are Layer 1's CUST 4 series for Canada
(1809-1852) and two timber workbooks (London timber imports 1809-1852; British North American timber by colony,
1825-1899). A disagreement with a hand transcription is not enough by itself. Where the ledger's own sums
(London + Out Ports = England, England + Scotland = Great Britain) can test it (34 of the disagreements with the
Canada series listed in `CUST4_INGEST_REPORT.md`), this layer's reading holds every time, so many of those
disagreements are slips in the hand transcription. The colonial timber workbook agrees with this layer in 655 of 784
figures that can be compared (a further 39 within 2%). Of the rest, some are its own slips (1835 New Brunswick
lathwood 43,007 for 4,307; 1855 Prince Edward Island timber, where the line's value is exactly £4 4s a load at this
layer's figure), some are sums of headings this layer divides differently (1842 is entered under two tariffs), and
some are a slip on one side or the other that no second check settles; these are left as read.
