# Port gazetteer report

4,018 entries. 255 of them are not ports but a continent, country, region, large island or sea that a source gives as where a voyage began or ended (`place_kind`; `curated_not_ports.tsv`). The figures below are of the ports.

3,763 ports: 516 from the Timber Trades Journal lists (1874–1900), 937 from the CLIWOC logbooks (1750–1850, names with at least 20 mentions), 66 in both; 1,921 described in Urquhart's *Dues and Charges on Shipping in Foreign and Colonial Ports* (1910), 915 of them also named in another source.

3,090 (82%) are linked to a Wikidata entry; 3,232 have a point.

532 ports are the same place as another port (`same_place_as`, from `curated_port_merges.tsv`): another spelling, a part of the port or a voyage string. They keep their ids and rows; the Linked Places export folds them into the port they name. Counting distinct places, there are 3,231.

| Source | Ports | Linked to Wikidata | With a point |
|---|---|---|---|
| Timber Trades Journal | 516 | 483 | 499 |
| CLIWOC logbooks | 937 | 518 | 520 |
| Enslaved.org | 461 | 350 | 407 |
| Canadian trade tables | 92 | 91 | 91 |
| Urquhart 1910 | 1,921 | 1,808 | 1,878 |
| Lloyd's Register 1889-90 | 1,012 | 997 | 1,002 |
| Lloyd's Register 1830s (provisional) | 550 | 530 | 535 |
| Lloyd's Register 1830-1900 (provisional) | 1,481 | 1,434 | 1,446 |

933 of the 937 logbook ports carry dates of use: the first and last year a logbook names the port as the start or end of a voyage, and the number of years it is named. The logbooks' positions are not published as port coordinates.

| First named in the logbooks | Ports |
|---|---|
| 1660s | 2 |
| 1670s | 2 |
| 1690s | 2 |
| 1740s | 6 |
| 1750s | 231 |
| 1760s | 147 |
| 1770s | 104 |
| 1780s | 103 |
| 1790s | 115 |
| 1800s | 70 |
| 1810s | 27 |
| 1820s | 40 |
| 1830s | 30 |
| 1840s | 33 |
| 1850s | 21 |

| How linked | Ports |
|---|---|
| name_and_within_40_km | 1,701 |
| not_linked | 614 |
| curated | 560 |
| lloyds_name_and_flag_country | 207 |
| similar_name_and_within_15_km | 107 |
| layer1_trade_place | 88 |
| vector_search_and_within_20_km | 87 |
| lloyds_curated_place | 81 |
| curated_no_link | 59 |
| name_and_within_300_km | 51 |
| lloyds_name_and_printed_region | 51 |
| settlement_at_the_point | 50 |
| lloyds_curated | 33 |
| name_without_port_word_and_within_15_km | 31 |
| lloyds_1830s_curated | 30 |
| name_begins_entry_name_and_within_10_km | 9 |
| bracketed_name_and_within_15_km | 2 |
| name_and_within_40_km_hemisphere_corrected | 2 |

15,837 recorded spellings, each with its source and years, are in `port_name_variants.tsv`; 1,590 ports are written more than one way.


94 ports are marked `thin_evidence`: named by Enslaved.org alone, with no more than 2 shipping events there (Kendal, two events in 1800).


Unlinked entries (842), and the 71 joins of two sources made by name alone because one of them has no point to check the other by, are in `port_review_queue.tsv`, largest first.
