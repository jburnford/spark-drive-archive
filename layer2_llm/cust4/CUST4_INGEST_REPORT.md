# CUST 4 ledger layer: ingest report

Layer-2 (`llm_extracted`) rows from the TNA CUST 4 import ledgers, built by `scripts/build_cust4_layer.py`. This file is regenerated on every build.

## Volumes

| Volume | TNA reference | Year | Ledger lines |
|---|---|---|---|
| 1809_CUST_4-5 | CUST 4/5 | 1809 | 5,759 |
| 1810_CUST_4-6 | CUST 4/6 | 1810 | 6,672 |
| 1811_CUST_4-7 | CUST 4/7 | 1811 | 5,600 |
| 1812_CUST_4-8 | CUST 4/8 | 1812 | 6,140 |
| 1815_CUST_4-10 | CUST 4/10 | 1815 | 12,362 |
| 1820a_CUST_4-15 | CUST 4/15 | 1820 | 4,772 |
| 1820b_CUST_4-15 | CUST 4/15 | 1820 | 4,653 |
| 1823_CUST-4-18_1 | CUST 4/18 | 1823 | 4,179 |
| 1823_CUST-4-18_2 | CUST 4/18 | 1823 | 3,381 |
| 1824_CUST-4-19_1 | CUST 4/19 | 1824 | 4,419 |
| 1824_CUST-4-19_2 | CUST 4/19 | 1824 | 3,803 |
| 1825_CUST-4-20_1 | CUST 4/20 | 1825 | 2,491 |
| 1825_CUST-4-20_2 | CUST 4/20 | 1825 | 2,048 |
| 1825_CUST-4-20_3 | CUST 4/20 | 1825 | 2,774 |
| 1825_CUST-4-20_4 | CUST 4/20 | 1825 | 2,126 |
| 1830_CUST-4-25_2 | CUST 4/25 | 1830 | 2,238 |
| 1830_CUST-4-25_3 | CUST 4/25 | 1830 | 2,221 |
| 1830_CUST-4-25_4 | CUST 4/25 | 1830 | 1,918 |
| 1830_CUST_4-25 | CUST 4/25 | 1830 | 2,102 |
| 1830_CUST_4-25 | CUST/4/25 | 1830 | 36 |
| 1832_CUST-4-27_01 | CUST 4/27 | 1832 | 2,902 |
| 1832_CUST-4-27_02 | CUST 4/27 | 1832 | 2,774 |
| 1832_CUST-4-27_03 | CUST 4/27 | 1832 | 2,314 |
| 1835_CUST_4-30 | CUST 4/30 | 1835 | 9,119 |
| 1837_CUST-4-32_01 | CUST 4/32 | 1837 | 3,448 |
| 1837_CUST-4-32_02 | CUST 4/32 | 1837 | 3,138 |
| 1837_CUST-4-32_03 | CUST 4/32 | 1837 | 2,860 |
| 1840_CUST-4-35_01 | CUST 4/35 | 1840 | 2,014 |
| 1840_CUST-4-35_02 | CUST 4/35 | 1840 | 2,098 |
| 1840_CUST-4-35_03 | CUST 4/35 | 1840 | 1,766 |
| 1840_CUST-4-35_04 | CUST 4/35 | 1840 | 2,069 |
| 1840_CUST-4-35_05 | CUST 4/35 | 1840 | 1,638 |
| 1841_CUST-4-36_01 | CUST 4/36 | 1841 | 1,264 |
| 1842_CUST-4-37_01 | CUST 4/37 | 1842 | 3,788 |
| 1842_CUST-4-37_02 | CUST 4/37 | 1842 | 3,638 |
| 1842_CUST-4-37_03 | CUST 4/37 | 1842 | 3,165 |
| 1845_CUST-4-40_01 | CUST 4/40 | 1845 | 1,999 |
| 1845_CUST-4-40_02 | CUST 4/40 | 1845 | 1,786 |
| 1845_CUST-4-40_03 | CUST 4/40 | 1845 | 1,831 |
| 1845_CUST-4-40_04 | CUST 4/40 | 1845 | 1,933 |
| 1845_CUST-4-40_06 | CUST 4/40 | 1845 | 1,421 |
| 1845_CUST-4-40_5 | CUST 4/40 | 1845 | 2,015 |
| 1847_CUST-4-42_01 | CUST 4/42 | 1847 | 2,866 |
| 1847_CUST-4-42_02 | CUST 4/42 | 1847 | 2,913 |
| 1850_CUST-4-45_01 | CUST 4/45 | 1850 | 1,862 |
| 1850_CUST-4-45_02 | CUST 4/45 | 1850 | 1,469 |
| 1850_CUST-4-45_03 | CUST 4/45 | 1850 | 1,507 |
| 1850_CUST-4-45_04 | CUST 4/45 | 1850 | 1,381 |
| 1850_CUST-4-45_05 | CUST 4/45 | 1850 | 1,236 |
| 1850_CUST-4-45_06 | CUST 4/45 | 1850 | 1,471 |
| 1850_CUST-4-45_07 | CUST 4/45 | 1850 | 1,259 |
| 1850_CUST-4-45_08 | CUST 4/45 | 1850 | 1,304 |
| 1855_CUST-4-50_01 | CUST 4/50 | 1855 | 1,553 |
| 1855_CUST-4-50_02 | CUST 4/50 | 1855 | 1,620 |
| 1855_CUST-4-50_03 | CUST 4/50 | 1855 | 1,501 |
| 1855_CUST-4-50_04 | CUST 4/50 | 1855 | 1,321 |
| 1855_CUST-4-50_05 | CUST 4/50 | 1855 | 1,316 |
| 1855_CUST-4-50_06 | CUST 4/50 | 1855 | 1,411 |
| 1855_CUST-4-50_07 | CUST 4/50 | 1855 | 1,198 |
| 1855_CUST-4-50_08 | CUST 4/50 | 1855 | 1,225 |
| 1857_CUST-4-52_01 | CUST 4/52 | 1857 | 3,480 |
| 1857_CUST-4-52_02 | CUST 4/52 | 1857 | 3,170 |
| 1857_CUST-4-52_03 | CUST 4/52 | 1857 | 2,786 |
| 1857_CUST-4-52_04 | CUST 4/52 | 1857 | 2,612 |
| 1860_CUST-4-55_01 | CUST 4/55 | 1860 | 1,759 |
| 1860_CUST-4-55_02 | CUST 4/55 | 1860 | 1,907 |
| 1860_CUST-4-55_03 | CUST 4/55 | 1860 | 1,823 |
| 1860_CUST-4-55_04 | CUST 4/55 | 1860 | 1,610 |
| 1860_CUST-4-55_05 | CUST 4/55 | 1860 | 1,648 |
| 1860_CUST-4-55_06 | CUST 4/55 | 1860 | 1,477 |
| 1860_CUST-4-55_07 | CUST 4/55 | 1860 | 1,547 |
| 1862_CUST-4-57_01 | CUST 4/57 | 1862 | 2,898 |
| 1862_CUST-4-57_02 | CUST 4/57 | 1862 | 2,819 |
| 1862_CUST-4-57_03 | CUST 4/57 | 1862 | 2,529 |
| 1862_CUST-4-57_04 | CUST 4/57 | 1862 | 2,284 |
| 1862_CUST-4-57_05 | CUST 4/57 | 1862 | 2,085 |
| 1865_CUST-4-60_01 | CUST 4/60 | 1865 | 2,059 |
| 1865_CUST-4-60_02 | CUST 4/60 | 1865 | 1,965 |
| 1865_CUST-4-60_03 | CUST 4/60 | 1865 | 1,918 |
| 1865_CUST-4-60_04 | CUST 4/60 | 1865 | 1,573 |
| 1865_CUST-4-60_05 | CUST 4/60 | 1865 | 1,581 |
| 1865_CUST-4-60_06 | CUST 4/60 | 1865 | 1,725 |
| 1865_CUST-4-60_07 | CUST 4/60 | 1865 | 1,608 |
| 1867_CUST-4-62_01 | CUST 4/62 | 1867 | 3,344 |
| 1867_CUST-4-62_02 | CUST 4/62 | 1867 | 3,402 |
| 1867_CUST-4-62_03 | CUST 4/62 | 1867 | 2,786 |
| 1870_CUST-4-65_01 | CUST 4/65 | 1870 | 2,104 |
| 1870_CUST-4-65_02 | CUST 4/65 | 1870 | 3,521 |
| 1870_CUST-4-65_03 | CUST 4/65 | 1870 | 1,585 |
| 1870_CUST-4-65_04 | CUST 4/65 | 1870 | 1,733 |
| 1870_CUST-4-65_05 | CUST 4/65 | 1870 | 1,494 |
| 1870_CUST-4-65_06 | CUST 4/65 | 1870 | 1,134 |
| 1870_CUST-4-65_07 | CUST 4/65 | 1870 | 915 |
| 1870_CUST-4-65_08 | CUST 4/65 | 1870 | 1,349 |
| 1870_CUST-4-65_09 | CUST 4/65 | 1870 | 2,281 |
| 1875_CUST-4-70_01 | CUST 4/70 | 1875 | 2,806 |
| 1875_CUST-4-70_02 | CUST 4/70 | 1875 | 2,391 |
| 1875_CUST-4-70_03 | CUST 4/70 | 1875 | 2,092 |
| 1880_CUST-4-75_01 | CUST 4/75 | 1880 | 2,575 |
| 1880_CUST-4-75_02 | CUST 4/75 | 1880 | 1,260 |
| 1880_CUST-4-75_03 | CUST 4/75 | 1880 | 1,281 |
| 1880_CUST-4-75_04 | CUST 4/75 | 1880 | 1,346 |
| 1880_CUST-4-75_05 | CUST 4/75 | 1880 | 1,303 |
| 1882_CUST-4-77_01 | CUST 4/77 | 1882 | 2,817 |
| 1882_CUST-4-77_02 | CUST 4/77 | 1882 | 1,457 |
| 1882_CUST-4-77_03 | CUST 4/77 | 1882 | 1,865 |
| 1882_CUST-4-77_04 | CUST 4/77 | 1882 | 1,718 |
| 1885_CUST-4-80_01 | CUST 4/80 | 1885 | 3,020 |
| 1885_CUST-4-80_02 | CUST 4/80 | 1885 | 1,273 |
| 1885_CUST-4-80_03 | CUST 4/80 | 1885 | 1,728 |
| 1885_CUST-4-80_04 | CUST 4/80 | 1885 | 1,936 |
| 1887_CUST-4-82_01 | CUST 4/82 | 1887 | 3,514 |
| 1887_CUST-4-82_02 | CUST 4/82 | 1887 | 1,830 |
| 1890_CUST-4-85_01 | CUST 4/85 | 1890 | 3,026 |
| 1890_CUST-4-85_02 | CUST 4/85 | 1890 | 1,343 |
| 1890_CUST-4-85_03 | CUST 4/85 | 1890 | 1,657 |
| 1890_CUST-4-85_04 | CUST 4/85 | 1890 | 1,932 |
| 1895_CUST-4-90_1 | CUST 4/90 | 1895 | 2,809 |
| 1895_CUST-4-90_2 | CUST 4/90 | 1895 | 1,041 |
| 1895_CUST-4-90_3 | CUST 4/90 | 1895 | 1,371 |
| 1895_CUST-4-90_4 | CUST 4/90 | 1895 | 1,056 |
| 1895_CUST-4-90_5 | CUST 4/90 | 1895 | 1,772 |
| 1899_CUST-4-94_01 | CUST 4/94 | 1899 | 3,756 |
| 1899_CUST-4-94_02 | CUST 4/94 | 1899 | 1,263 |
| 1899_CUST-4-94_03 | CUST 4/94 | 1899 | 1,582 |
| 1899_CUST-4-94_04 | CUST 4/94 | 1899 | 2,495 |

Ledger lines with a commodity: **294,608** under **69,593** distinct headings (17,867 after status wording and abbreviations are read). Observation rows written: **383,101**.

## How headings reached a concept

| Basis | Headings | Ledger lines | Share of lines |
|---|---|---|---|
| curated_crosswalk | 30,570 | 98,987 | 33.6% |
| exact_heading | 8,337 | 96,741 | 32.8% |
| rule_class_word_dropped | 279 | 2,992 | 1.0% |
| rule_same_words_reordered | 3,226 | 22,681 | 7.7% |
| gazetteer_form | 109 | 2,169 | 0.7% |
| hand_transcription_figures | 1,978 | 10,947 | 3.7% |
| rule_class_prefix_remainder | 199 | 1,458 | 0.5% |
| rule_class_prefix | 12,003 | 23,368 | 7.9% |
| not_commodity | 99 | 2,821 | 1.0% |
| unmapped | 12,793 | 32,444 | 11.0% |

## Coverage by year

| Year | Ledger lines | Mapped | Not a commodity | New concept needed | Unmapped |
|---|---|---|---|---|---|
| 1809 | 5,731 | 5,256 (91.7%) | 122 | 0 | 353 (6.2%) |
| 1810 | 6,635 | 6,086 (91.7%) | 126 | 0 | 423 (6.4%) |
| 1811 | 5,555 | 4,880 (87.8%) | 121 | 0 | 554 (10.0%) |
| 1812 | 6,030 | 4,956 (82.2%) | 105 | 0 | 969 (16.1%) |
| 1815 | 12,140 | 5,731 (47.2%) | 305 | 0 | 6,104 (50.3%) |
| 1820 | 9,256 | 6,378 (68.9%) | 294 | 0 | 2,584 (27.9%) |
| 1823 | 7,427 | 7,262 (97.8%) | 117 | 0 | 48 (0.6%) |
| 1824 | 8,089 | 7,930 (98.0%) | 104 | 0 | 55 (0.7%) |
| 1825 | 8,976 | 7,876 (87.7%) | 11 | 0 | 1,089 (12.1%) |
| 1830 | 8,412 | 7,769 (92.4%) | 114 | 0 | 529 (6.3%) |
| 1832 | 7,890 | 7,192 (91.2%) | 18 | 0 | 680 (8.6%) |
| 1835 | 9,015 | 8,674 (96.2%) | 16 | 0 | 325 (3.6%) |
| 1837 | 9,342 | 8,991 (96.2%) | 20 | 0 | 331 (3.5%) |
| 1840 | 9,471 | 9,315 (98.4%) | 22 | 0 | 134 (1.4%) |
| 1841 | 1,255 | 1,241 (98.9%) | 0 | 0 | 14 (1.1%) |
| 1842 | 10,482 | 9,317 (88.9%) | 16 | 0 | 1,149 (11.0%) |
| 1845 | 10,874 | 10,245 (94.2%) | 13 | 0 | 616 (5.7%) |
| 1847 | 5,741 | 5,231 (91.1%) | 3 | 0 | 507 (8.8%) |
| 1850 | 11,299 | 11,163 (98.8%) | 12 | 0 | 124 (1.1%) |
| 1855 | 11,027 | 10,092 (91.5%) | 12 | 0 | 923 (8.4%) |
| 1857 | 11,923 | 10,608 (89.0%) | 13 | 0 | 1,302 (10.9%) |
| 1860 | 11,645 | 10,323 (88.6%) | 6 | 0 | 1,316 (11.3%) |
| 1862 | 12,354 | 10,110 (81.8%) | 13 | 0 | 2,231 (18.1%) |
| 1865 | 12,138 | 10,820 (89.1%) | 28 | 0 | 1,290 (10.6%) |
| 1867 | 9,390 | 7,975 (84.9%) | 21 | 0 | 1,394 (14.8%) |
| 1870 | 14,431 | 12,219 (84.7%) | 582 | 0 | 1,630 (11.3%) |
| 1875 | 7,120 | 5,901 (82.9%) | 102 | 0 | 1,117 (15.7%) |
| 1880 | 7,309 | 6,750 (92.4%) | 61 | 0 | 498 (6.8%) |
| 1882 | 7,488 | 6,834 (91.3%) | 110 | 0 | 544 (7.3%) |
| 1885 | 7,332 | 6,751 (92.1%) | 0 | 0 | 581 (7.9%) |
| 1887 | 5,107 | 4,673 (91.5%) | 1 | 0 | 433 (8.5%) |
| 1890 | 7,601 | 6,863 (90.3%) | 0 | 0 | 738 (9.7%) |
| 1895 | 7,675 | 6,838 (89.1%) | 9 | 0 | 828 (10.8%) |
| 1899 | 8,448 | 7,093 (84.0%) | 324 | 0 | 1,031 (12.2%) |

## Page images transcribed twice

Some pages were photographed twice and both images transcribed. Images are compared by the figures on their lines; where at least 40% of the lines on each of two images of a volume are the same, they are one page, and only the image with more lines is kept (see `drop_repeated_images` and `cust4_repeated_images.tsv`). The ledger lines above are counted after this.

| Year | Images left out | Ledger lines left out |
|---|---|---|
| 1809 | 1 | 25 |
| 1812 | 2 | 72 |
| 1815 | 5 | 267 |
| 1820 | 6 | 306 |
| 1823 | 11 | 436 |
| 1824 | 1 | 44 |
| 1825 | 15 | 771 |
| 1830 | 59 | 1,951 |
| 1832 | 3 | 89 |
| 1835 | 9 | 339 |
| 1837 | 8 | 274 |
| 1840 | 14 | 482 |
| 1845 | 26 | 800 |
| 1847 | 2 | 75 |
| 1850 | 32 | 889 |
| 1855 | 24 | 614 |
| 1860 | 19 | 524 |
| 1862 | 4 | 93 |
| 1865 | 14 | 477 |
| 1870 | 21 | 539 |
| 1875 | 10 | 221 |
| 1880 | 24 | 485 |
| 1885 | 4 | 69 |
| 1890 | 6 | 126 |
| 1895 | 8 | 185 |
| 1899 | 3 | 116 |

## Status wording read out of headings

| Qualifier | Ledger lines |
|---|---|
| british_plantation | 1,061 |
| british_possessions | 1,748 |
| british_taking | 438 |
| foreign_plantation | 806 |
| foreign_taking | 313 |
| free | 127 |
| irish_produce | 257 |
| not_british_possessions | 2,936 |
| warehoused | 3,683 |

## Arithmetic the ledger should satisfy

Values are tested to the penny. Quantities by British and foreign ships are tested against the printed total wherever the unit can be added exactly (whole numbers, cwt. qr. lb., tons cwt. qr. lb., qr. bush., and goods entered by value).

| Check | Holds | Fails |
|---|---|---|
| london+outports=england | 8,293 | 6 |
| england+scotland=gb | 9,068 | 11 |
| british+foreign=total | 27,933 | 192 |

## Agreement with the hand transcription

Compared only where one ledger line and one hand-transcribed line reach the same concept for the same year and country (the hand transcription renamed headings and summed duty lines, so other lines cannot be compared one to one).

- Values identical: **1,289**; different: **74**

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
| 1812 | Canada | Boards Pipe | London | 13.2.8 | 432.12.0 | holds |
| 1812 | Canada | Boards Pipe | Out Ports | 4.5.8 | 137.14.5 | holds |
| 1812 | Canada | Boards Pipe | England | 17.8.4 | 570.6.5 | holds |
| 1812 | Canada | Boards Pipe | Great Britain | 21.7.4 | 570.6.5 | holds |
| 1812 | Canada | Oars | London | 3.15.4 | 15.16.9 | holds |
| 1812 | Canada | Oars | Out Ports | 34.17.2 | 88.16.6 | holds |
| 1812 | Canada | Oars | England | 38.12.6 | 104.13.3 | holds |
| 1812 | Canada | Oars | Scotland | 8.8.0 | 71.8.0 | holds |
| 1812 | Canada | Oars | Great Britain | 47.0.6 | 176.1.3 | holds |
| 1812 | Canada | Fir Free | Out Ports | 16053.2.8 | 16135.17.2 | holds |

## Flags on observation rows

- `british_and_foreign_without_total`: 589
- `concept_set_by_origin`: 40
- `duty_lsd_out_of_range`: 2
- `duty_not_lsd`: 483
- `facing_page_of_previous_image`: 8,939
- `figure_corrected_hand_checked`: 14
- `figure_corrected_near_total`: 1
- `figure_corrected_near_total_hand`: 1
- `figure_corrected_to_total`: 68
- `figure_corrected_to_total_hand`: 6
- `heading_not_read`: 11,503
- `ledger_page_not_read`: 142,837
- `line_entered_twice`: 16
- `origin_is_abstract_or_total`: 3,507
- `qty_british_plus_foreign_ne_total`: 192
- `quantity_corrected_to_total`: 8
- `real_value_not_lsd`: 629
- `summary_of_countries_page`: 370
- `unheaded_line_equals_country_sum`: 590
- `value_england_plus_scotland_ne_gb`: 40
- `value_is_declared`: 61,220
- `value_london_plus_outports_ne_england`: 22
- `value_lsd_out_of_range`: 1
- `value_not_lsd`: 136

## Review queue

6,812 heading keys (32,444 ledger lines) have no concept yet; see `cust4_review_queue.tsv`, largest first.
