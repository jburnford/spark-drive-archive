# CUST 4 ledger layer: ingest report

Layer-2 (`llm_extracted`) rows from the TNA CUST 4 import ledgers, built by `scripts/build_cust4_layer.py`. This file is regenerated on every build.

## Volumes

| Volume | TNA reference | Year | Ledger lines |
|---|---|---|---|
| 1809_CUST_4-5 | CUST 4/5 | 1809 | 5,784 |
| 1810_CUST_4-6 | CUST 4/6 | 1810 | 6,672 |
| 1811_CUST_4-7 | CUST 4/7 | 1811 | 5,600 |
| 1812_CUST_4-8 | CUST 4/8 | 1812 | 1,866 |
| 1815_CUST_4-10 | CUST 4/10 | 1815 | 753 |
| 1823_CUST-4-18_1 | CUST 4/18 | 1823 | 4,477 |
| 1823_CUST-4-18_2 | CUST 4/18 | 1823 | 3,519 |
| 1824_CUST-4-19_1 | CUST 4/19 | 1824 | 4,419 |
| 1824_CUST-4-19_2 | CUST 4/19 | 1824 | 3,847 |
| 1830_CUST-4-25_4 | CUST 4/25 | 1830 | 1,066 |
| 1840_CUST-4-35_01 | CUST 4/35 | 1840 | 2,086 |
| 1840_CUST-4-35_02 | CUST 4/35 | 1840 | 2,137 |
| 1840_CUST-4-35_03 | CUST 4/35 | 1840 | 1,960 |
| 1840_CUST-4-35_04 | CUST 4/35 | 1840 | 2,069 |
| 1840_CUST-4-35_05 | CUST 4/35 | 1840 | 1,815 |
| 1841_CUST-4-36_01 | CUST 4/36 | 1841 | 1,264 |
| 1850_CUST-4-45_01 | CUST 4/45 | 1850 | 1,953 |
| 1850_CUST-4-45_02 | CUST 4/45 | 1850 | 1,693 |
| 1850_CUST-4-45_03 | CUST 4/45 | 1850 | 1,572 |
| 1850_CUST-4-45_04 | CUST 4/45 | 1850 | 1,490 |
| 1850_CUST-4-45_05 | CUST 4/45 | 1850 | 1,364 |
| 1850_CUST-4-45_06 | CUST 4/45 | 1850 | 1,534 |
| 1850_CUST-4-45_07 | CUST 4/45 | 1850 | 1,365 |
| 1850_CUST-4-45_08 | CUST 4/45 | 1850 | 1,407 |
| 1855_CUST-4-50_01 | CUST 4/50 | 1855 | 1,628 |
| 1855_CUST-4-50_02 | CUST 4/50 | 1855 | 1,649 |
| 1860_CUST-4-55_05 | CUST 4/55 | 1860 | 216 |
| 1860_CUST-4-55_06 | CUST 4/55 | 1860 | 1,477 |

Ledger lines with a commodity: **65,836** under **21,583** distinct headings (6,160 after status wording and abbreviations are read). Observation rows written: **115,860**.

## How headings reached a concept

| Basis | Headings | Ledger lines | Share of lines |
|---|---|---|---|
| curated_crosswalk | 11,986 | 26,716 | 40.6% |
| exact_heading | 2,922 | 19,830 | 30.1% |
| rule_class_word_dropped | 145 | 852 | 1.3% |
| rule_same_words_reordered | 647 | 2,815 | 4.3% |
| gazetteer_form | 36 | 445 | 0.7% |
| hand_transcription_figures | 1,133 | 4,830 | 7.3% |
| not_commodity | 25 | 662 | 1.0% |
| new_concept_needed | 894 | 3,255 | 4.9% |
| unmapped | 3,795 | 6,431 | 9.8% |

## Coverage by year

| Year | Ledger lines | Mapped | Not a commodity | New concept needed | Unmapped |
|---|---|---|---|---|---|
| 1809 | 5,756 | 4,624 (80.3%) | 122 | 177 | 833 (14.5%) |
| 1810 | 6,635 | 5,221 (78.7%) | 126 | 172 | 1,116 (16.8%) |
| 1811 | 5,555 | 4,225 (76.1%) | 121 | 143 | 1,066 (19.2%) |
| 1812 | 1,847 | 1,217 (65.9%) | 27 | 63 | 540 (29.2%) |
| 1815 | 717 | 211 (29.4%) | 6 | 5 | 495 (69.0%) |
| 1823 | 7,857 | 7,047 (89.7%) | 118 | 560 | 132 (1.7%) |
| 1824 | 8,132 | 7,371 (90.6%) | 104 | 567 | 90 (1.1%) |
| 1830 | 1,041 | 758 (72.8%) | 2 | 53 | 228 (21.9%) |
| 1840 | 9,947 | 9,145 (91.9%) | 24 | 590 | 188 (1.9%) |
| 1841 | 1,255 | 1,156 (92.1%) | 0 | 61 | 38 (3.0%) |
| 1850 | 12,174 | 11,271 (92.6%) | 12 | 669 | 222 (1.8%) |
| 1855 | 3,259 | 2,030 (62.3%) | 0 | 150 | 1,079 (33.1%) |
| 1860 | 1,661 | 1,212 (73.0%) | 0 | 45 | 404 (24.3%) |

## Status wording read out of headings

| Qualifier | Ledger lines |
|---|---|
| british_plantation | 593 |
| british_possessions | 389 |
| british_taking | 163 |
| foreign_plantation | 498 |
| foreign_taking | 131 |
| free | 118 |
| not_british_possessions | 903 |
| warehoused | 3,137 |

## Arithmetic the ledger should satisfy

Values are tested to the penny. Quantities by British and foreign ships are tested against the printed total wherever the unit can be added exactly (whole numbers, cwt. qr. lb., tons cwt. qr. lb., qr. bush., and goods entered by value).

| Check | Holds | Fails |
|---|---|---|
| london+outports=england | 5,643 | 3 |
| england+scotland=gb | 4,676 | 5 |
| british+foreign=total | 7,010 | 63 |

## Agreement with the hand transcription

Compared only where one ledger line and one hand-transcribed line reach the same concept for the same year and country (the hand transcription renamed headings and summed duty lines, so other lines cannot be compared one to one).

- Values identical: **840**; different: **36**

The last column tests this layer's figure against the ledger's own sums on that line (London + Out Ports = England; England + Scotland = Great Britain).

| Year | Country | Ledger heading | Division | This layer | Hand transcription | Ledger sum |
|---|---|---|---|---|---|---|
| 1809 | Canada | Ashes, Pearl & Pot | Out Ports | 40923.4.9 | 40973.4.9 | holds |
| 1809 | Canada | Candles, Tallow | London | 0.10.0 | 0.6.0 | not testable |
| 1809 | Canada | Candles, Tallow | England | 0.10.0 | 0.6.0 | not testable |
| 1809 | Canada | Corn, Pease | London | 1834.17.6 | 1854.17.6 | holds |
| 1809 | Canada | Corn, Wheat Meal or Flour | Scotland | 1228.10.10 | 1278.10.10 | holds |
| 1809 | Canada | Essence of Spruce | Great Britain | 1431.4.11 | 1374.19.11 | holds |
| 1809 | Canada | Seeds, Flax or Linseed | Scotland | 2512.16.0 | 2552.8.0 | holds |
| 1809 | Canada | Seeds, Flax or Linseed | Great Britain | 4440.8.8 | 4480.0.8 | holds |
| 1809 | Canada | undrest, Beaver | Out Ports | 16.12.6 | 15.12.6 | holds |
| 1809 | Canada | Miscellaneous Articles | Scotland | 2.11.0 | 24.7.0 | holds |
| 1809 | Canada | Miscellaneous Articles | Great Britain | 14.3.0 | 35.19.0 | holds |
| 1810 | Canada | Castor | England | 81.11.0 | 54.12.0 | holds |
| 1810 | Canada | Rice | Great Britain | 4.6.3 | 0.3.9 | holds |
| 1810 | Canada | Handspikes 7 ft long or upwards | Out Ports | 0.8.4 | 33.13.0 | not testable |
| 1810 | Canada | Handspikes 7 ft long or upwards | England | 0.8.4 | 54.5.9 | not testable |
| 1811 | Canada | Swan | England | 93.0.0 | 930.0.0 | not testable |
| 1811 | Canada | Wine Madeira | Out Ports | 4.8.4 | 4.0.4 | holds |
| 1811 | Canada | Handspikes under 7 ft. long Free | Out Ports | 25.11.3 | 26.1.11 | holds |
| 1811 | Canada | Handspikes under 7 ft. long Free | England | 41.5.8 | 41.16.4 | holds |
| 1811 | Canada | Handspikes under 7 ft. long Free | Scotland | 16.12.8 | 22.8.6 | holds |
| 1811 | Canada | Handspikes under 7 ft. long Free | Great Britain | 57.18.4 | 64.4.10 | holds |
| 1811 | Canada | Oars | London | 1.6.7 | 56.5.10 | holds |
| 1811 | Canada | Oars | Out Ports | 1.0.2 | 56.10.10 | holds |
| 1811 | Canada | Oars | England | 2.6.9 | 112.16.8 | holds |
| 1811 | Canada | Oars | Scotland | 1.2.6 | 120.13.6 | holds |
| 1811 | Canada | Oars | Great Britain | 3.9.3 | 233.10.2 | holds |
| 1811 | Canada | Timber Fir Free | Out Ports | 22597.10.7 | 22599.17.5 | holds |
| 1811 | Canada | Timber Fir Free | England | 36979.5.2 | 36981.12.0 | holds |
| 1811 | Canada | Timber Fir Free | Great Britain | 40210.8.3 | 40212.15.1 | holds |
| 1811 | Canada | Timber not otherwise described | Scotland | 335.2.0 | 339.7.0 | not testable |
| 1823 | Canada | Not othr. desd., 8 In. Sqr. or upwards | Great Britain | 3154.12.6 | 3854.12.6 | fails |
| 1824 | Canada | Ashes, Pearl & Pot | Scotland | 57784.14.10 | 57784.15.10 | holds |
| 1824 | Canada | Castor | Great Britain | 234.12.6 | 234.2.6 | holds |
| 1824 | Canada | Minerals, Fossils & Ores, Specimens of, not exd. 14 lbs each | Scotland | 0.10.0 | 2.10.0 | not testable |
| 1824 | Canada | Minerals, Fossils & Ores, Specimens of, not exd. 14 lbs each | Great Britain | 0.10.0 | 4.0.0 | not testable |
| 1824 | Canada | Seeds &c. Flax & Linseed | Scotland | 721.4.0 | 821.4.0 | holds |

## Flags on observation rows

- `british_and_foreign_without_total`: 162
- `duty_not_lsd`: 146
- `heading_not_read`: 747
- `ledger_page_not_read`: 33,265
- `qty_british_plus_foreign_ne_total`: 63
- `value_england_plus_scotland_ne_gb`: 20
- `value_london_plus_outports_ne_england`: 9
- `value_lsd_out_of_range`: 1
- `value_not_lsd`: 5

## Review queue

2,035 heading keys (6,431 ledger lines) have no concept yet; see `cust4_review_queue.tsv`, largest first.
