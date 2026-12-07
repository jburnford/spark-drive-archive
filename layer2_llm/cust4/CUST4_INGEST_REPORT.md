# CUST 4 ledger layer: ingest report

Layer-2 (`llm_extracted`) rows from the TNA CUST 4 import ledgers, built by `scripts/build_cust4_layer.py`. This file is regenerated on every build.

## Volumes

| Volume | TNA reference | Year | Ledger lines |
|---|---|---|---|
| 1809_CUST_4-5 | CUST 4/5 | 1809 | 5,784 |
| 1810_CUST_4-6 | CUST 4/6 | 1810 | 6,672 |
| 1811_CUST_4-7 | CUST 4/7 | 1811 | 5,600 |
| 1812_CUST_4-8 | CUST 4/8 | 1812 | 6,212 |
| 1815_CUST_4-10 | CUST 4/10 | 1815 | 12,629 |
| 1820a_CUST_4-15 | CUST 4/15 | 1820 | 4,884 |
| 1820b_CUST_4-15 | CUST 4/15 | 1820 | 4,847 |
| 1823_CUST-4-18_1 | CUST 4/18 | 1823 | 4,477 |
| 1823_CUST-4-18_2 | CUST 4/18 | 1823 | 3,519 |
| 1824_CUST-4-19_1 | CUST 4/19 | 1824 | 4,419 |
| 1824_CUST-4-19_2 | CUST 4/19 | 1824 | 3,847 |
| 1825_CUST-4-20_1 | CUST 4/20 | 1825 | 2,588 |
| 1825_CUST-4-20_2 | CUST 4/20 | 1825 | 2,343 |
| 1825_CUST-4-20_3 | CUST 4/20 | 1825 | 2,999 |
| 1825_CUST-4-20_4 | CUST 4/20 | 1825 | 2,280 |
| 1830_CUST-4-25_2 | CUST 4/25 | 1830 | 2,321 |
| 1830_CUST-4-25_3 | CUST 4/25 | 1830 | 2,228 |
| 1830_CUST-4-25_4 | CUST 4/25 | 1830 | 1,918 |
| 1830_CUST_4-25 | CUST 4/25 | 1830 | 3,963 |
| 1830_CUST_4-25 | CUST/4/25 | 1830 | 36 |
| 1832_CUST-4-27_01 | CUST 4/27 | 1832 | 2,958 |
| 1832_CUST-4-27_02 | CUST 4/27 | 1832 | 2,807 |
| 1832_CUST-4-27_03 | CUST 4/27 | 1832 | 2,314 |
| 1835_CUST_4-30 | CUST 4/30 | 1835 | 9,458 |
| 1837_CUST-4-32_01 | CUST 4/32 | 1837 | 3,523 |
| 1837_CUST-4-32_02 | CUST 4/32 | 1837 | 3,272 |
| 1837_CUST-4-32_03 | CUST 4/32 | 1837 | 2,925 |
| 1840_CUST-4-35_01 | CUST 4/35 | 1840 | 2,086 |
| 1840_CUST-4-35_02 | CUST 4/35 | 1840 | 2,137 |
| 1840_CUST-4-35_03 | CUST 4/35 | 1840 | 1,960 |
| 1840_CUST-4-35_04 | CUST 4/35 | 1840 | 2,069 |
| 1840_CUST-4-35_05 | CUST 4/35 | 1840 | 1,815 |
| 1841_CUST-4-36_01 | CUST 4/36 | 1841 | 1,264 |
| 1842_CUST-4-37_01 | CUST 4/37 | 1842 | 3,788 |
| 1842_CUST-4-37_02 | CUST 4/37 | 1842 | 3,638 |
| 1842_CUST-4-37_03 | CUST 4/37 | 1842 | 3,165 |
| 1845_CUST-4-40_01 | CUST 4/40 | 1845 | 2,107 |
| 1845_CUST-4-40_02 | CUST 4/40 | 1845 | 2,095 |
| 1845_CUST-4-40_03 | CUST 4/40 | 1845 | 1,932 |
| 1845_CUST-4-40_04 | CUST 4/40 | 1845 | 1,973 |
| 1845_CUST-4-40_06 | CUST 4/40 | 1845 | 1,626 |
| 1845_CUST-4-40_5 | CUST 4/40 | 1845 | 2,052 |
| 1847_CUST-4-42_01 | CUST 4/42 | 1847 | 2,866 |
| 1847_CUST-4-42_02 | CUST 4/42 | 1847 | 2,988 |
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
| 1855_CUST-4-50_03 | CUST 4/50 | 1855 | 1,578 |
| 1855_CUST-4-50_04 | CUST 4/50 | 1855 | 1,381 |
| 1855_CUST-4-50_05 | CUST 4/50 | 1855 | 1,429 |
| 1855_CUST-4-50_06 | CUST 4/50 | 1855 | 1,497 |
| 1855_CUST-4-50_07 | CUST 4/50 | 1855 | 1,229 |
| 1855_CUST-4-50_08 | CUST 4/50 | 1855 | 1,368 |
| 1857_CUST-4-52_01 | CUST 4/52 | 1857 | 3,480 |
| 1857_CUST-4-52_02 | CUST 4/52 | 1857 | 3,170 |
| 1857_CUST-4-52_03 | CUST 4/52 | 1857 | 2,786 |
| 1857_CUST-4-52_04 | CUST 4/52 | 1857 | 2,612 |
| 1860_CUST-4-55_01 | CUST 4/55 | 1860 | 1,925 |
| 1860_CUST-4-55_02 | CUST 4/55 | 1860 | 2,073 |
| 1860_CUST-4-55_03 | CUST 4/55 | 1860 | 1,895 |
| 1860_CUST-4-55_04 | CUST 4/55 | 1860 | 1,649 |
| 1860_CUST-4-55_05 | CUST 4/55 | 1860 | 1,698 |
| 1860_CUST-4-55_06 | CUST 4/55 | 1860 | 1,477 |
| 1860_CUST-4-55_07 | CUST 4/55 | 1860 | 1,578 |
| 1862_CUST-4-57_01 | CUST 4/57 | 1862 | 2,898 |
| 1862_CUST-4-57_02 | CUST 4/57 | 1862 | 2,819 |
| 1862_CUST-4-57_03 | CUST 4/57 | 1862 | 2,529 |
| 1862_CUST-4-57_04 | CUST 4/57 | 1862 | 2,284 |
| 1862_CUST-4-57_05 | CUST 4/57 | 1862 | 2,178 |
| 1865_CUST-4-60_01 | CUST 4/60 | 1865 | 2,059 |
| 1865_CUST-4-60_02 | CUST 4/60 | 1865 | 1,965 |
| 1865_CUST-4-60_03 | CUST 4/60 | 1865 | 1,995 |
| 1865_CUST-4-60_04 | CUST 4/60 | 1865 | 1,613 |
| 1865_CUST-4-60_05 | CUST 4/60 | 1865 | 1,794 |
| 1865_CUST-4-60_06 | CUST 4/60 | 1865 | 1,828 |
| 1865_CUST-4-60_07 | CUST 4/60 | 1865 | 1,652 |
| 1867_CUST-4-62_01 | CUST 4/62 | 1867 | 3,344 |
| 1867_CUST-4-62_02 | CUST 4/62 | 1867 | 3,402 |
| 1867_CUST-4-62_03 | CUST 4/62 | 1867 | 2,786 |
| 1870_CUST-4-65_01 | CUST 4/65 | 1870 | 2,165 |
| 1870_CUST-4-65_02 | CUST 4/65 | 1870 | 3,725 |
| 1870_CUST-4-65_03 | CUST 4/65 | 1870 | 1,596 |
| 1870_CUST-4-65_04 | CUST 4/65 | 1870 | 1,744 |
| 1870_CUST-4-65_05 | CUST 4/65 | 1870 | 1,563 |
| 1870_CUST-4-65_06 | CUST 4/65 | 1870 | 1,134 |
| 1870_CUST-4-65_07 | CUST 4/65 | 1870 | 915 |
| 1870_CUST-4-65_08 | CUST 4/65 | 1870 | 1,377 |
| 1870_CUST-4-65_09 | CUST 4/65 | 1870 | 2,436 |
| 1875_CUST-4-70_01 | CUST 4/70 | 1875 | 2,918 |
| 1875_CUST-4-70_02 | CUST 4/70 | 1875 | 2,428 |
| 1875_CUST-4-70_03 | CUST 4/70 | 1875 | 2,164 |
| 1880_CUST-4-75_01 | CUST 4/75 | 1880 | 2,633 |
| 1880_CUST-4-75_02 | CUST 4/75 | 1880 | 1,337 |
| 1880_CUST-4-75_03 | CUST 4/75 | 1880 | 1,326 |
| 1880_CUST-4-75_04 | CUST 4/75 | 1880 | 1,491 |
| 1880_CUST-4-75_05 | CUST 4/75 | 1880 | 1,463 |
| 1882_CUST-4-77_01 | CUST 4/77 | 1882 | 2,817 |
| 1882_CUST-4-77_02 | CUST 4/77 | 1882 | 1,457 |
| 1882_CUST-4-77_03 | CUST 4/77 | 1882 | 1,865 |
| 1882_CUST-4-77_04 | CUST 4/77 | 1882 | 1,718 |
| 1885_CUST-4-80_01 | CUST 4/80 | 1885 | 3,065 |
| 1885_CUST-4-80_02 | CUST 4/80 | 1885 | 1,297 |
| 1885_CUST-4-80_03 | CUST 4/80 | 1885 | 1,728 |
| 1885_CUST-4-80_04 | CUST 4/80 | 1885 | 1,936 |
| 1887_CUST-4-82_01 | CUST 4/82 | 1887 | 3,514 |
| 1887_CUST-4-82_02 | CUST 4/82 | 1887 | 1,830 |
| 1890_CUST-4-85_01 | CUST 4/85 | 1890 | 3,076 |
| 1890_CUST-4-85_02 | CUST 4/85 | 1890 | 1,343 |
| 1890_CUST-4-85_03 | CUST 4/85 | 1890 | 1,733 |
| 1890_CUST-4-85_04 | CUST 4/85 | 1890 | 1,932 |
| 1895_CUST-4-90_1 | CUST 4/90 | 1895 | 2,916 |
| 1895_CUST-4-90_2 | CUST 4/90 | 1895 | 1,078 |
| 1895_CUST-4-90_3 | CUST 4/90 | 1895 | 1,371 |
| 1895_CUST-4-90_4 | CUST 4/90 | 1895 | 1,056 |
| 1895_CUST-4-90_5 | CUST 4/90 | 1895 | 1,813 |
| 1899_CUST-4-94_01 | CUST 4/94 | 1899 | 3,756 |
| 1899_CUST-4-94_02 | CUST 4/94 | 1899 | 1,379 |
| 1899_CUST-4-94_03 | CUST 4/94 | 1899 | 1,582 |
| 1899_CUST-4-94_04 | CUST 4/94 | 1899 | 2,495 |

Ledger lines with a commodity: **304,576** under **70,498** distinct headings (18,189 after status wording and abbreviations are read). Observation rows written: **395,066**.

## How headings reached a concept

| Basis | Headings | Ledger lines | Share of lines |
|---|---|---|---|
| curated_crosswalk | 30,688 | 100,698 | 33.1% |
| exact_heading | 8,413 | 100,868 | 33.1% |
| rule_class_word_dropped | 273 | 3,076 | 1.0% |
| rule_same_words_reordered | 3,237 | 23,422 | 7.7% |
| gazetteer_form | 108 | 2,271 | 0.7% |
| hand_transcription_figures | 2,008 | 11,311 | 3.7% |
| rule_class_prefix | 12,487 | 26,466 | 8.7% |
| not_commodity | 89 | 2,642 | 0.9% |
| unmapped | 13,195 | 33,822 | 11.1% |

## Coverage by year

| Year | Ledger lines | Mapped | Not a commodity | New concept needed | Unmapped |
|---|---|---|---|---|---|
| 1809 | 5,756 | 5,280 (91.7%) | 123 | 0 | 353 (6.1%) |
| 1810 | 6,635 | 6,062 (91.4%) | 126 | 0 | 447 (6.7%) |
| 1811 | 5,555 | 4,879 (87.8%) | 121 | 0 | 555 (10.0%) |
| 1812 | 6,102 | 5,016 (82.2%) | 105 | 0 | 981 (16.1%) |
| 1815 | 12,406 | 5,696 (45.9%) | 305 | 0 | 6,405 (51.6%) |
| 1820 | 9,559 | 6,576 (68.8%) | 240 | 0 | 2,743 (28.7%) |
| 1823 | 7,857 | 7,691 (97.9%) | 118 | 0 | 48 (0.6%) |
| 1824 | 8,132 | 7,973 (98.0%) | 104 | 0 | 55 (0.7%) |
| 1825 | 9,660 | 8,487 (87.9%) | 13 | 0 | 1,160 (12.0%) |
| 1830 | 10,344 | 9,540 (92.2%) | 115 | 0 | 689 (6.7%) |
| 1832 | 7,976 | 7,273 (91.2%) | 18 | 0 | 685 (8.6%) |
| 1835 | 9,353 | 9,003 (96.3%) | 16 | 0 | 334 (3.6%) |
| 1837 | 9,613 | 9,251 (96.2%) | 21 | 0 | 341 (3.5%) |
| 1840 | 9,947 | 9,785 (98.4%) | 24 | 0 | 138 (1.4%) |
| 1841 | 1,255 | 1,241 (98.9%) | 0 | 0 | 14 (1.1%) |
| 1842 | 10,482 | 9,301 (88.7%) | 16 | 0 | 1,165 (11.1%) |
| 1845 | 11,663 | 10,976 (94.1%) | 15 | 0 | 672 (5.8%) |
| 1847 | 5,816 | 5,302 (91.2%) | 3 | 0 | 511 (8.8%) |
| 1850 | 12,174 | 12,028 (98.8%) | 12 | 0 | 134 (1.1%) |
| 1855 | 11,635 | 10,648 (91.5%) | 12 | 0 | 975 (8.4%) |
| 1857 | 11,923 | 10,607 (89.0%) | 13 | 0 | 1,303 (10.9%) |
| 1860 | 12,165 | 10,766 (88.5%) | 8 | 0 | 1,391 (11.4%) |
| 1862 | 12,443 | 10,176 (81.8%) | 13 | 0 | 2,254 (18.1%) |
| 1865 | 12,610 | 11,230 (89.1%) | 29 | 0 | 1,351 (10.7%) |
| 1867 | 9,390 | 7,975 (84.9%) | 21 | 0 | 1,394 (14.8%) |
| 1870 | 14,899 | 12,624 (84.7%) | 502 | 0 | 1,773 (11.9%) |
| 1875 | 7,337 | 6,073 (82.8%) | 102 | 0 | 1,162 (15.8%) |
| 1880 | 7,771 | 7,182 (92.4%) | 3 | 0 | 586 (7.5%) |
| 1882 | 7,488 | 6,829 (91.2%) | 110 | 0 | 549 (7.3%) |
| 1885 | 7,393 | 6,811 (92.1%) | 0 | 0 | 582 (7.9%) |
| 1887 | 5,107 | 4,671 (91.5%) | 1 | 0 | 435 (8.5%) |
| 1890 | 7,720 | 6,968 (90.3%) | 0 | 0 | 752 (9.7%) |
| 1895 | 7,852 | 7,005 (89.2%) | 9 | 0 | 838 (10.7%) |
| 1899 | 8,558 | 7,187 (84.0%) | 324 | 0 | 1,047 (12.2%) |

## Status wording read out of headings

| Qualifier | Ledger lines |
|---|---|
| british_plantation | 1,076 |
| british_possessions | 1,792 |
| british_taking | 449 |
| foreign_plantation | 822 |
| foreign_taking | 335 |
| free | 127 |
| not_british_possessions | 3,058 |
| warehoused | 3,708 |

## Arithmetic the ledger should satisfy

Values are tested to the penny. Quantities by British and foreign ships are tested against the printed total wherever the unit can be added exactly (whole numbers, cwt. qr. lb., tons cwt. qr. lb., qr. bush., and goods entered by value).

| Check | Holds | Fails |
|---|---|---|
| london+outports=england | 8,333 | 6 |
| england+scotland=gb | 9,257 | 11 |
| british+foreign=total | 28,834 | 200 |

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

- `british_and_foreign_without_total`: 598
- `duty_lsd_out_of_range`: 2
- `duty_not_lsd`: 495
- `heading_not_read`: 11,743
- `ledger_page_not_read`: 147,831
- `qty_british_plus_foreign_ne_total`: 200
- `real_value_not_lsd`: 645
- `value_england_plus_scotland_ne_gb`: 40
- `value_is_declared`: 62,421
- `value_london_plus_outports_ne_england`: 22
- `value_lsd_out_of_range`: 1
- `value_not_lsd`: 136

## Review queue

7,117 heading keys (33,822 ledger lines) have no concept yet; see `cust4_review_queue.tsv`, largest first.
