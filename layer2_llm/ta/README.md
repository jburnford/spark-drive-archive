# Tropical Agriculturist fertiliser layer (`llm_extracted`): a pilot

*The Tropical Agriculturist* (Colombo, 1881–1945) was a monthly journal for planters. This layer takes what it says about fertilisers and manures and sets it beside what Ceylon actually imported, as printed in the Ceylon Blue Books, 1907–1928. It is built by `scripts/build_ta_fertiliser_layer.py`.

It is a pilot of the method set out in the repository README's *Research Design*. It links a source's entities to the commodity vocabulary, mints concepts for what the vocabulary lacks, places each by where its fertility came from in the period, and joins the result to a second source. Fertilisers were chosen because they are the soil part of the question of ecological limits. The vocabulary, which was built from customs headings, had a gap there: it had bones, guano and oil cakes, but no superphosphate, basic slag, kainit or calcium cyanamide.

## What a figure means

**On the journal side every figure is a number of articles, never a quantity.** In October 2026 a language model (Qwen) read each of the journal's 53,053 articles and listed the things it names, each with a type and a role, for example *"castor cake" — PRODUCT — "manure"*. Those lists are leads, not checked readings. An article counts once for each concept it names.

**On the Blue Book side the figures are the printed imports into Ceylon**, by article and country (hundredweights and rupees), as read by the Ceylon spine from the Blue Books' trade ledgers (`spine/bluebook/observations.tsv.gz`). Tables that the spine judges `suspect` (invented over a blank page) are left out. Every row keeps its table id, so a figure can be traced to its page.

Limits to keep in view:

- The extraction's lists have not been checked by hand. `share_printed_as_named` in `ta_fertiliser_terms.tsv` gives how often the model's normalised name stands literally in the text it quotes.
- Mentions are counted from the model's normalised name. A dual-use wording (oil cakes, which were also cattle food; lime, which is also a fruit) counts only when the model's role for it speaks of manure, fertiliser, dressing or soil (`role_filter` = `manure`).
- The journal reprinted a great deal from other colonies and from Europe. A mention is the journal's attention, not Ceylon's practice.
- The Blue Books print some years under two headings in two tables of one volume: 1908 and 1921 (when the old *Manure* headings gave way to *Fertilizers*) and once in 1916. The two printings disagree. Neither is preferred: the concept-year is flagged `two_tables` in the join and left out of the report's totals.
- The Blue Books enter castor and groundnut cake under *Fertilizers*, but gingelly, linseed and coconut cake under *Oil seed cake*, which was mostly a cattle food. Each row keeps its `heading`. The comparison of the journal with Ceylon's spending counts only what was entered under a manure or fertiliser heading, and reports the oil-seed-cake imports separately.
- No figures yet for 1881–1906 or after 1928: the spine has read the article-by-country ledgers only for 1907–1928.

## Minted concepts

`curated_ta_minted_concepts.tsv` mints 18 concepts that the journal and the Blue Books name but the vocabulary lacked. Each has a commodity group, a source of fertility, its Wikidata match where one fits and a written rationale. They are split by evidence:

- **14 ledger-attested (`htc:led_*`).** The Ceylon Blue Books enter each under a heading of its own, for example superphosphate, basic slag, kainit, calcium cyanamide, dried blood and the oil cakes. This is the same tier as the concepts minted from the `CUST 4` ledgers.
- **4 journal-attested (`htc:jnl_*`).** These are named by the journal only: nitrate of lime, ammonium phosphate, urea and animal meal. They form a new tier. If a ledger is later found that enters one of them under its own heading, it moves to the ledger tier.

The vocabulary builder (`scripts/build_commodity_gazetteer.py`) reads the table and checks it: each ID is new, each group exists, labels are unique, references resolve, and no Wikidata item is the exact match of two concepts. The concepts are published in the extended vocabulary and the gazetteer.

Four have no Wikidata item: castor cake, groundnut cake, coconut poonac and gingelly poonac. Item drafts, with QIDs checked by vector search, are in `wikidata_item_drafts.md`. Once the items exist, their QIDs go into the table.

Gingelly poonac is minted as an oil cake, not a fertiliser. The journal names it once, and the Blue Books enter it under oil seed cake.

Each concept is placed by what it was in the period, not by a modern reading:

- As a manure after about 1870, *potash* means the mined Stassfurt salts (`htc:led_potash_salts`), not the wood-ash pot ashes of `htc:0063`.
- *Fish guano* is a fish product, not a bird-guano deposit.
- *Poonac* alone, in Ceylon, means coconut poonac.

## Source of fertility

`source_basis` records where the fertility of a bought fertiliser came from:

- **mined:** Chilean nitrate, Stassfurt potash salts, rock phosphate, and India's saltpetre refuse
- **deposit:** guano
- **industrial:** a by-product of gas, coke or steel (sulphate of ammonia, basic slag)
- **manufactured:** rock or bone treated with acid (superphosphate)
- **synthetic:** made by an electric or chemical process (calcium cyanamide, nitrate of lime, ammonium phosphate, urea)
- **animal:** bone, blood, fish and slaughterhouse waste
- **oilseed:** the cake left after pressing oil
- **plant:** green manures grown on the land
- **farm:** dung, compost and ash

## Files

| File | Contents |
|---|---|
| `ta_fertiliser_years.tsv` | Year, class, concept (or green-manure plant), source of fertility, articles, articles that year. |
| `ta_fertiliser_class_years.tsv` | Articles per year by class (purchased, green manure, farm, amendment, general, nutrient, crop) and bought fertilisers by source of fertility. |
| `ta_fertiliser_terms.tsv` | Each wording that counted: articles, class, concept, how it was matched, share printed as named. |
| `ta_fertiliser_review_queue.tsv` | Wordings that look like fertilisers, in at least three articles, with no decision yet. |
| `bluebook_fertiliser_imports.tsv` | Ceylon's imports and exports of fertilisers and oil cakes by year, heading, country, quantity and value, with table id and confidence. |
| `ta_bluebook_fertiliser_join.tsv` | For each concept and year 1907–1928: the journal's articles, Ceylon's imports (cwt, rupees), the leading origin and its share, and the `two_tables` flag. |
| `curated_ta_fertiliser_forms.tsv` | The journal's wordings, each with class, concept, relation, role filter, source of fertility and a note. |
| `curated_ta_green_manures.tsv` | Names of one green-manure plant joined under one taxon (Sinhala and English names, misspellings). |
| `curated_ta_minted_concepts.tsv` | The 18 concepts minted for fertilisers and oil cakes the vocabulary lacked (14 `htc:led_*`, 4 `htc:jnl_*`). Read by the vocabulary builder. |
| `wikidata_item_drafts.md` | Drafts of the four Wikidata items still to be created (the oil cakes). |
| `curated_ta_bluebook_articles.tsv` | Blue Book headings linked to the same concepts. |
| `TA_FERTILISER_REPORT.md` | Coverage, the most-named fertilisers and plants, imports by concept and origin, and the journal's attention beside Ceylon's spending. Regenerated each build. |

## Inputs

These are read-only and live outside the repository:

- `$OE_TA_ROOT/ner/mentions/part_*.jsonl.gz` (the `tropical` repository)
- `$OE_CEYLON_SPINE/bluebook/observations.tsv.gz` and `table_confidence.tsv.gz` (the Ceylon spine)

This layer publishes counts and figures only, none of the journal's text.
