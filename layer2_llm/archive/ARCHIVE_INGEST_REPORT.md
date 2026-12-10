# Archive layer report

250,293 page mentions of 80,250 goods wordings, from 12 collections. A page mention is one page naming one wording; it is not a quantity.

- Mapped to a concept: 101,141 (40%), reaching 962 concepts.
- Set aside as not a commodity: 10,705; needing a new concept: 2,744.
- Unmatched: 135,703 (54%). Wordings on at least 5 pages are in `archive_review_queue.tsv`.
- Undated pages: 43,337 (17%) of page mentions carry no year.
- Not literally on the page: 69,135 (28%) of page mentions are wordings the model normalised; they cannot be checked against the text by search.

| How mapped | Page mentions |
|---|---|
| curated | 46,735 |
| gazetteer_form | 41,034 |
| timber_term | 6,162 |
| timber_species_and_form | 4,200 |
| qualified_timber_term | 2,105 |
| qualified_curated | 729 |
| qualified_timber_species_and_form | 176 |

| Collection | Holder | Page mentions | Mapped |
|---|---|---|---|
| 2012_kew_garden_archives | Royal Botanic Gardens, Kew | 168,174 | 36% |
| 2022_glasgow_scottish_business_archives | University of Glasgow, Scottish Business Archives | 51,793 | 55% |
| 2019_kew_garden_archive | Royal Botanic Gardens, Kew | 9,969 | 34% |
| 2019_lma_churchill_sims | London Metropolitan Archives | 5,678 | 44% |
| 2026_price_archive_p666 | Price Brothers Archive (Fonds P-666) | 5,516 | 49% |
| 2019_reading_peak_frean | University of Reading Special Collections | 2,690 | 26% |
| 2019_merseyside_maritime_museum | Merseyside Maritime Museum Archive | 1,977 | 68% |
| 2012_09_21_canon_114_0921 | Royal Botanic Gardens, Kew (attribution not confirmed) | 1,470 | 35% |
| 2024_banks_papers | Sir Joseph Banks Papers | 1,097 | 40% |
| 2016_indian_tanning_bevington_archival_pdfs | British Library, India Office Records, and Bevington archives | 1,087 | 20% |
| 2019_liverpool_city_archive | Liverpool City Archive | 657 | 62% |
| 2019_tna_british_national_archives | The National Archives (UK) | 185 | 49% |

Left out: 2012_tna_cust5_80_and_trade_imports (customs ledgers enter through their own layer, with figures, not as page mentions); 2018_timber_trades_journal_1873_1883 (the Timber Trades Journal is already a layer of its own, layer2_llm/ttj; counting its pages here would count the journal twice); 2020_timber_trades_journal_1882_1900 (the Timber Trades Journal is already a layer of its own, layer2_llm/ttj); 2023_bl_timber_trades_journal_aug_1900 (the Timber Trades Journal is already a layer of its own, layer2_llm/ttj); 2025_onedrive_files_425_429 (the holdings catalogue does not say which archive these files come from; left out until that is known).

Places: 122,898 page mentions of a place beside a goods wording, 86,489 (70%) linked to a port or a customs-ledger origin. A pairing is nearness on the page, not a stated origin or destination.
