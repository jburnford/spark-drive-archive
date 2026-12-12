# Why so few ships continue from one year to the next (2026-12-11)

**The question.** A register changes little in a year. So most ships in one volume should be in the next. The best pairs show what is possible: 1870→1871 and 1871→1872 keep 90-91% of ships, and only about 7% are not seen in any of the next three volumes, roughly the real yearly loss. Most other years keep 55-70%. This note finds out why, from the data and from the page images.

## Tools written

- `easy_pairs.py A B`: names that occur once in each of two consecutive volumes, with tons within 3% (almost always one ship). It reports how many the linker joined, and why the others were left apart.
- `why_not_next.py A B`: for every ship in A not continued into B, what B holds under that name. The groups are:
  - the same tons but left apart;
  - the name but other tons;
  - the name only in the OCR text;
  - nothing.
- `trace_missing.py A B`: a sample of ships that skip B and come back later, sorted the same way, with the page where each should be in B.
- `drift_survey.py`: counts page tables whose right-hand block has drifted down against the names. The signature is rows at the foot of the table with no name but with a tonnage.

## Ships not continued into the next volume, by cause (percent of volume A)

| | 1833S→1834 | 1838→1839 | 1857→1858 | 1866→1867 | 1870→1871 | 1898SV→1899SV |
|---|---|---|---|---|---|---|
| not continued | 73% | 46% | 39% | 33% | 9% | 57% |
| B has the name and tons, left apart | 23.8 | 10.8 | 6.9 | 12.2 | 1.2 | 6.0 |
| B has the name, tons more than 3% off | 29.4 | 17.7 | 17.9 | 9.0 | 3.6 | 16.8 |
| name only in B's OCR text, not parsed | 4.0 | 5.8 | 4.9 | 3.9 | 1.5 | **24.1** |
| name nowhere in B | 15.2 | 11.4 | 8.4 | 7.5 | 2.3 | 9.4 |

The "tons off" group mixes two things: different ships of a common name (most names have several candidates), and the row drift below.

## Cause 1: Chandra's tables drift (1838-1869 above all)

On many pages, Chandra keeps one row per entry for the left columns (number, name, master). In the right-hand block (tons, where built, when, owners …) it puts a ship's second line on a row of its own: under-deck tons, "Srprs 46", "HkB.P P&O", "len.58". Each such row pushes the right-hand block one row further down against the names.

**Seen on the pages.**
- **1858 p.504.** The page prints Ryfylke, J. Gjemre, **98** tons, **Glasgow 1855**, exactly as in 1857. The OCR table gives Ryfylke **224, Dundee 1850**: Ruthenia's line, two rows up. The leftover right-hand lines (224 N Brns 1852, 247 HkB.P P&O, 98 Glsg'w 1855, 62) sit at the foot of the table with no name beside them.
- **1857 p.250.** Corrido is printed Arbroath 1852 but read Grimsby 1854 (Corporation's). Corriemulzie is printed Dundee 1856 but read N.Sco. 1851. Corsair is printed Plymouth 1833 but read "O.Bh& 1852" (a note from Corrib).

The ship then carries another ship's tonnage and build year. The linker sees a contradiction (a build year more than 2 apart scores −4; a place disagreeing, −2) and leaves apart two entries that name and master show are one ship.

**How common.** ~~Page tables ending in nameless rows that carry a tonnage: 17-24% in 1838-1858.~~ *Corrected later the same day:* that count was too high. Many of these books give every ship two rows on both sides (the second for notes), and there the last row of a table is simply the last ship's second line, not drift. One-sided drift with a nameless foot, as on 1858 p.504, is in 2-10% of tables (8-63 per volume, out of 550-680; most in 1847-1862).

The same pattern shows in the easiest pairs (unique name, identical tons, same master): the build years disagree by more than 2 in:

| Years | Share |
|---|---|
| 1834-1860 | 3-8% |
| 1861-1869 | 9-13% |
| 1870-1877 | 0-1% |

The 1870s volumes are the ones Chandra kept aligned, which is why they link at about 90%.

## Cause 2: rows without an entry number dropped in the 1890s sailing books

In 1898-1900 SV, many rows have an empty entry-number cell, or only the official number there, for example `<td></td><td>Marshall Perrin</td> … 149 … 1859`. The family-a parser requires the number, so it drops the row. 3,140 ships of 1898SV are named in the 1899SV OCR but have no 1899 entry: 24% of the volume. This is why 1899SV has 11,424 entries against 16,859 in 1897SV.

## Cause 3: 1833→1834 is partly the book itself

1834 is the first register after the Shipowners' and Underwriters' books merged.
- **Build details missing.** It prints the place built, the year and the owners only for classed ships. Unclassed ships have master, tons and port only (p.312, p.266). Hence build year in 35% of entries and place in 39%.
- **Fewer ships.** It lists about 12,700 ships against 14,650 in the 1833 Shipowners' book. Hippomenes (1833, and later volumes) is not on the 1834 page between Hippogriff and Hiram (p.266).
- **Port column shifted.** Chandra's port column is shifted one row after a two-line cell (p.312: Jolly Tar is printed Jersey, read Aberdeen).
- **Master spellings.** Masters are spelled differently between the books ("Rosignol" / "leRosign'l"). The master test needs the same first letter, so a fused particle defeats it. With no build year to add, tons alone (3 points) cannot reach the threshold of 5.

## Cause 4: smaller losses

- **Rows the parser cannot read.** Names in B's OCR but in no parsed entry: 4-6% in 1838-1866. The 1860s volumes also report 2,500-3,300 numbered rows not parsed.
- **Scans.** Missing leaves (1862-63) and repeated pages (1869, 1883, 1885).

## What would recover the most

1. **Realign drifted tables in `parse_1830s.py`.**
   - In a table whose right-hand block has extra rows, pair each named entry with the right-hand line that carries its tonnage, place and year, and skip the second-line rows (under-deck tons, survey notes).
   - Owners and port, which drift separately, would be left blank in such tables rather than trusted.
   - Target: 1838-1869, where 8-24% of tables drift. Measure by the easy-pair year disagreement and by year-to-year continuity.
2. **Keep numberless rows in the 1890s sailing books**, as was done for 1883 and 1889. This recovers about a quarter of 1899SV and some of 1898SV and 1900SV.
3. **1834:**
   - a master test that ignores fused particles (le, de, van) and allows a contraction;
   - realignment of the port column.

   Part of this break is real: ships not listed, and details not printed.
4. **Afterwards**, the remaining "tons off" and "not found" groups can be checked again on the images.

## Follow-up (2026-12-11/12): realigning tables, then a slips rule in the linker

**Table realignment: tried, switched off.** `realign.py` pairs the left half of each table (number, name, master) with the right half again, by order-keeping alignment: ship lines with first lines (a build year, a class), second lines with second lines, build block and owner block separately (Chandra drifts them by different amounts). On 1858 p.504 it puts every build block back where the page has it. But measured on the whole run it is a small gain:
- Measure (`alignment_check.py`): ships with one name, once in each of two consecutive books and the same master; the share whose right-hand facts agree. It looks only at what realignment does not move.
- Applied to every table, it made agreement worse everywhere: most tables give every ship two rows on both sides and are in step, and the classifier misread their second lines.
- Applied only to tables with the drift signature (one row per ship on the left, a nameless foot), year and place agreement rose 1-3 points in 1838-1861, tons agreement fell 1-2 points in 1838 and 1866-69.
- It is off (`REALIGN = False` in `parse_1830s.py`); all entries files are byte-identical to before.

**Why so small.** Of ships whose tons disagree between consecutive books, only 10-20% have their own facts within three rows (`nearby` test). The common case is a *single column* slipping: Inchinnan 1858 has its place, year and owner but a neighbour's tons. In 1850 p.457 Chandra also repeated one left-hand line fourteen times with invented entry numbers and duplicated right-hand rows; no rule on the page alone untangles that.

**The slips rule (`link_ships.py`, `--no-slips` to switch off).** A tons, build year or place that conflicts but equals the figure on a neighbouring row (two entries either side, same block, another name) counts as no evidence instead of evidence against, **when the masters agree** (or the official numbers do). Between consecutive books 55-75% of the tons and year conflicts of one-name-one-master ships match a neighbour's figure, against about 10% by chance.
- Without the master condition it joined wrong ships through entries that had themselves slipped (Durham, B. Child, Inverness 1838, to Durham of 1829; Haitienne 1852 to the 1862 Haitienne). With it, both are apart again.

| | before | slips rule |
|---|---|---|
| ship links between consecutive volumes | 590,101 | 598,542 (+8,441) |
| 1834-1869 pairs, ships found again next year | 54-72% | +1 to +4 points each |
| ship ids | 277,001 | 271,551 |
| official numbers different on links (held-out half) | 12.14% | 12.06% |
| same number in two volumes, joined | 90.7% | 91.5% |
| entries with build year > 2 from their ship's median | 2.33% | 5.45% |
| entries off on tons *and* year at once | 49 | 349 |

The conflict lines rise by design: the slipped entries are now inside their ships, carrying the neighbour's figures they were read with. Read the ship's figures by its median, not by any one entry.

**Checked.** In the OCR: Louisa Braginton 1858 and William Joliffe 1852 have their own figures one row down (beside Louisa Margaretta and Yarra Yarra). Ten samples of "off on both" are one odd row between years that agree, same master. On the page image: **Impetuous 1858 (p.346)** is printed L. Lilburn, 174 tons, Rye 1855, Hoad Brs, as in 1857 and 1859; the OCR gave it Imperial's 408, London, Ford & Co., two rows up, pushed down by Imperial's second lines (456; 311 AP.80). The link is right. Not checked: Sunlight 1900St, whose entry is garbled.

**Registry run 11:** 268,912 ships kept their ids, 6,212 ids retired as merged into another, 2,605 minted; 291,365 live ids.
