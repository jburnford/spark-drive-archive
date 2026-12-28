# 19th-Century Commodity Text-Mining Gazetteer & Extended SKOS Report

Generated 2026-12-27 by `scripts/build_commodity_gazetteer.py` for downstream NER and text mining across open 19th-century botanical, commercial, and archival corpora (zero quantity estimation).

## Coverage Summary
- **Layer-1 Customs-Enumerated Core (`htc:0001`–`htc:2066`):** **2,066** concepts (enriched with 278 additional vernacular `altLabel`s from Danika's Drugs Project & 1866 Customs List)
- **Document-Attested Non-Enumerated Tier (`htc:doc_*`):** **394** concepts (43 from Danika's Drugs / 1866 Customs List + 351 from the 6 commercial dictionaries; **95** grounded to verified Wikidata QIDs; **166** with verified CoL/Wikidata Linnaean taxa)
- **Ledger-Attested Tier (`htc:led_*`):** **153** concepts for commodities entered under their own heading in the CUST 4 import ledgers or the Ceylon Blue Books' trade ledgers (Layer 2) and named by neither tier above (`layer2_llm/cust4/curated_cust4_minted_concepts.tsv`, `layer2_llm/ta/curated_ta_minted_concepts.tsv`)
- **Journal-Attested Tier (`htc:jnl_*`):** **6** goods named in *The Tropical Agriculturist* (fertilisers) or in the market and trade reports of *The Economist*, the *Board of Trade Journal* and the drug-trade journals and entered under no heading of their own in the trade ledgers read so far (`layer2_llm/economist/curated_economist_minted_concepts.tsv` and `layer2_llm/ta/curated_ta_minted_concepts.tsv`, which also mints the ledger-attested fertilisers of the Ceylon Blue Books)
- **Total Combined SKOS Concepts (`commodities_skos_extended.ttl`):** **2,619** concepts across the four tiers
- **Total Text-Mining Surface Forms (`commodity_gazetteer.tsv`):** **4,006** form-concept pairs over **3,838** distinct normalised strings (`prefLabel` + `altLabel` + Latin binomials + curated `text_form` and `source_plant` forms; **54** flagged `ambiguous_alone`). A hit is a retrieval candidate, not a classified shipment.

## Document-Attested Concepts by Subsumed Customs Catch-All
| Catch-All Customs Heading | Document-Attested Concepts |
|---|---:|
| `htc:0122` **Drugs Unenumerated** | 87 |
| `htc:0054` **Dye Stuffs Unenumerated** | 44 |
| `htc:0124` **Oil Unenumerated** | 38 |
| `htc:0070` **Wood Unenumerated** | 37 |
| `htc:0506` **Chemical Manufactures and Products Unenumerated** | 30 |
| `htc:0408` **Spices Unenumerated** | 26 |
| `htc:0220` **Gum Unenumerated** | 23 |
| `htc:0822` **Esparto and other Vegetable Fibres for making Paper** | 20 |
| `htc:0012` **Seeds Unenumerated Other Sorts** | 17 |
| `htc:0402` **Fruit Raw unenumerated** | 8 |
| `htc:1905` **Minerals Unenumerated** | 8 |
| `htc:0010` **Other Articles** | 8 |
| `htc:0071` **Furs Unenumerated Undressed** | 7 |
| `htc:0085` **Vegetables Unenumerated** | 7 |
| `htc:0041` **Bark For Tanners and Dyers Use** | 6 |
| `htc:0382` **Ore Unenumerated** | 6 |
| `htc:0351` **Fisheries Articles Unenumerated** | 4 |
| `htc:0352` **Nuts and Kernels Unenumerated** | 3 |
| `htc:0421` **Grains Unenumerated** | 3 |
| `htc:0653` **Precious Stones Unset** | 2 |
| `htc:0205` **Stone** | 1 |
| `htc:0427` **Zinc Ore** | 1 |
| `htc:0199` **Bark Peruvian** | 1 |
| `htc:0290` **Isinglass** | 1 |
| `htc:0106` **Leather** | 1 |
| `htc:1026` **Oil Seed Cake Unenumerated** | 1 |
| `htc:0756` **Coal Tar Dyes Unenumerated** | 1 |
| `htc:1343` **Alkali of other Sorts Unenumerated** | 1 |
| `htc:0316` **Clover and Grass Seeds** | 1 |
| `htc:1590` **Feathers of other sorts Unenumerated** | 1 |
