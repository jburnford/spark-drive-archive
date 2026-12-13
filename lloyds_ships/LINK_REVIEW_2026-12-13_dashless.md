# 1879, 1893 Sailing, and the dropped ditto dash (2026-12-13)

## Two more volumes

- **1879**: same layout as 1877 and 1881, so it gets their rules (the 1883 rule for rows without an id column, and official numbers read from the first note). 16,589 ships.
- **1893 Sailing**: family "a", like the other 1890s sailing books. 16,098 entries.

Run 12 (adds both): 1,015,464 entries in 275,572 ships, with 83.9% of entries linked to another volume. The volumes on either side gained: 1881 went from 82% to 85% linked, 1892 Sailing from 78% to 81%, and 1894 Sailing from 83% to 85%.

The other volumes' parsed values were unchanged. The live `entries_1886/1889/1890.tsv` were older files without the `tons_basis` and `tons_gross` columns. Regenerating them added those columns, and every other value stayed the same.

## Why 1893 Sailing linked badly

After run 12, only 49% of 1892 Sailing's ships were found again in 1893, against 66% for 1893 to 1894. 35% of ships in both 1892 and 1894 were missing from 1893.

- **Not missing pages.** The misses are spread across the alphabet from D onwards, and the 1893 OCR has as many table rows as 1894 (3,738 against 3,783 in pp. 200-299).
- **The cause.** The register prints a dash for "same name as the ship above". In 1893 Chandra usually dropped it, so the row's name cell opens with the master:

  | No. | OCR name cell | Really |
  |---|---|---|
  | 787 | Emilie | *Emilie* |
  | 788 | Mikulich | *Emilie*, master Mikulich |
  | 791 | Simonsen | *Emilie*, master Simonsen |
  | 792 | F. Torp 82-84 | *Emilie*, master F. Torp |
  | 799 | Emilie Dingle | *Emilie Dingle* |

  The parser took the master as the ship's name. When the name cell was empty, it took the rig ("WoodBk") as the name. The 1894 OCR mostly kept the dash ("—<br/>M.Nilsson -92").
- **Not only 1893.** Every 1890s sailing book has some of this: about 17-20% of the "printed" names were masters, notes or signal codes, and about 6% were rigs. 1893 had the fewest dashes kept (1,428 carried names, against 2,018 in 1892 and 2,506 in 1894).

## The rule (`parse_late.py`, `dashless()`, family "a" only)

A row takes the name of the row above (`name_basis` = `carried_no_dash`) when both of these hold:

1. **Its name is out of place.** Either it is not on a longest alphabetical run of the 10 rows either side, or its first letter is shared by fewer than a quarter of those 20 rows. The second test is needed because several masters in a row can themselves be in alphabetical order.
2. **It looks like a master.** That means initials ("F. Torp"), dates ("-86", "82-84"), "(ex", a number, a note word ("Cont.", "Lost", "CONDEMNED"), or a single word. A rig ("WoodBk") always qualifies.

The text becomes the master (or the rig) if that field is empty. Out-of-place names that read like ship names ("Annie Reed", "George Washington") are left as printed.

**Samples.** Most flagged rows are right. The wrong ones found were rows the parser had already got wrong: the real name was in the master column and the name cell held "Wreck" or a signal code. One genuine ship, *Seafield*, in the short supplement at the back of 1894, was also wrongly carried. The supplement is not in strict alphabetical order.

## Results, run 13 against run 12

| Sailing pair | Found again, run 12 | Run 13 |
|---|---|---|
| 1890 → 1892 | 31.9% | 35.2% |
| 1892 → 1893 | 49.1% | 52.4% |
| 1893 → 1894 | 65.9% | 70.5% |
| 1894 → 1896 | 62.0% | 66.2% |
| 1896 → 1897 | 71.6% | 75.6% |
| 1897 → 1898 | 58.0% | 60.8% |
| 1898 → 1899 | 44.4% | 47.0% |
| 1899 → 1900 | 47.9% | 51.3% |

- Links between consecutive volumes: 619,889 → 625,117 (+5,228). Steamer pairs are unchanged.
- Entries linked to another volume: 83.9% → 84.3%. Ship ids: 275,572 → 271,200.
- Official numbers differing on links: 12.25% → 12.31%, so the new joins do not bring noticeably more wrong ones.
- Entries whose name holds a digit or a rig word: 42,286 → 35,853.
- Registry, run 13: 266,416 ships kept their ids, 4,736 minted, 5,020 merged into another, 296,923 live.

## Still open

- **1892 → 1893 Sailing is still the weakest sailing pair** (52%, against 66-76% for the others). The rest of the cause is not found.
- **Invented tables.** Chandra sometimes wrote placeholder tables on blank or unreadable pages: "John Smith, 123 Main Street", or tables of ages, heights and hair colour. A few hundred of their rows became entries, mostly in 1835-1850. They are being dealt with separately.
