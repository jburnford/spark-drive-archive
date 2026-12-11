# Renaming pass, 2026-12-10

The registers print former names ("(ex William D. Lawrence)", "(late Atlantic)") and, in the 1860s-70s, later ones ("Now named Joquina").

- `renamings.py` (new) reads them from `ships_*.tsv` and `ships_late_*.tsv` into `renamings.tsv` (entry_id, vol, kind former/later, other_name, text): 20,532 names from 18,062 entries, mostly 1886-1900 ("ex"), about 2,200 in 1851-1876 ("late", "Now named"). Run it after the parsers and before `link_ships.py`.
- `link_ships.py`: new renaming pass after the two linking rounds, before gap fill (`--no-renames` turns it off). An entry joins the one ship that carried the other name in an earlier (former) or later (later) volume, when build year agrees within a year, tonnage within 10% or place built agrees, tonnages are not more than 25% apart, official numbers do not differ, and the usual guard allows it. Links are marked `renamed` in `ship_links.tsv`.
- Result: 3,088 of 20,528 notes joined a ship (15,433 found no ship of that name, mostly because the earlier volume is missing; 501 ambiguous; 1,476 refused because both ships already held that volume). 1,069 of the joins bridge 1886+ to 1830-1876. Ships 257,692 -> 254,598; one-volume ids 149,145 -> 147,029.
- Example: William D. Lawrence (1874, Maitland NS, 2,459 tons) is now one ship in nine volumes, 1874-76 under that name and 1886-1899 as Kommandør Svend Føyn.
- Check: 12 renaming links drawn at random (seed 7); all 12 agree on place and year built and on tonnage within 5%; three looked at on the page images (Olive S. Southard/Frey, Russia ex Richard Hutchison, Blanch/Anna ex Blanch) are the same ship. Official numbers on renaming links under one flag: 62 same, 18 differ (incl. one-digit misreadings); 71 more differ because the flag changed with the sale (a new national number), which the evaluation's measure 1 counts as "different" - that is why its same-number share fell from 78.0% to 77.5%.
- Backup before this: `pre_renames_2026-12-10/` (its `link_ships.py` copy already has the pass; `--no-renames` gives the earlier run).

## 1889 fix (same day)

- 1889 is the Google scan (`lloydsregisters28unkngoog`, `parse_late.py` family "b"). About half its table rows were dropped. Causes: on many pages the scan cut off the left margin, so the entry-number, official-number and signal columns are missing (checked on PDF p.573: River Ganges, River Garry etc. have no number visible); elsewhere the entry number was read into the name cell ("5 Philomel"); and three-letter signal codes ("QMD") made the parser reject the id cell.
- `parse_late.py`: family "b" now splits a number off the name cell, accepts 3-letter signal codes, and takes a row with no number when it opens with a name or dash and has a tonnage and a build year. The dash rule also recovers 7 rows in 1892St and 70 in 1893St ("135 —"). Other volumes unchanged.
- 1889: 8,324 -> 11,947 entries (2,369 without a number); linked to another volume 6,110 -> 8,092. Overall 846,914 entries -> 256,019 ships; registry 268,734 live ids. Run `renamings.py` again after any reparse: entry ids shift.
- Recovered rows are no worse on tonnage than the numbered ones (16% vs 22% more than 25% off their ship's median). The 22% is itself high: 1889 prints net, gross and under-deck tonnage and the parser may not always take the one the other volumes print. Not looked into.
- Backup before this: `pre_1889fix_2026-12-10/`.

# Tonnage: net for 1892-1900, 2026-12-10

**What was wrong.** The registers print more than one tonnage, and not in the same order:

- **1830-1890, including 1889 and the Universal Register (1886, 1890):** register (net) tonnage comes first. The 1889 header reads "Register Tonnage / Gross / Under Deck".
- **1892-1900, sailing and steam:** the books print gross first, then under deck, then net. The 1892 steamers header reads "Regist'd Tonnage: Gross / Under deck / Net". The 1896 sailing header reads "Total / Sous le Pont - Net". Sailing books often print net alone ("-125") or space out its digits ("-4 9 5").

The parser took the first figure in every book. So 1892-1900 carried gross while every earlier book carried net. For a steamer the two differ by about a third, so the 1890 and 1892 entries for the same steamer looked like different ships. Checked on the page images: 1892St p.300, 1896SV p.300.

**Evidence.** Linked entries were compared with the same ship's 1886-1890 tonnage (within 5%):

| | Gross (old reading) | Net (new reading) |
|---|---|---|
| 1892-1898 steamers | about 3% | about 80% |
| 1892-1900 sailing | about 55% | 70-90% |

Where only one figure could be read, it matched 1886-1890 within 10% for about 89% of sailing entries but only about 12% of steamer entries.

**Change.**
- `parse_late.py` (families a and s):
  - `tons` = net, the last figure;
  - new columns `tons_gross` and `tons_basis` (net / gross / register);
  - a lone figure is kept for sailing ships (as gross), but left blank for steamers.
- `link_ships.py`: `tpair()`. Two entries that both print gross (1892-1900) are compared on gross, so a steamer that lost its net line in the OCR still links within the 1890s. All other pairs compare `tons`. This applies in the scoring, the twin pass and the gap fill.
- `registry.py`: an entry whose old key held gross is found again by it. See "Registry" below.

**Before → after** (`backups/pre_netfix_2026-12-10/` → now):

| | Before | After |
|---|---|---|
| Ship ids | 256,019 | 251,980 |
| Entries linked to another volume | 82.2% | 82.6% |
| Ships in 3+ volumes | 83,484 | 84,304 |
| Tonnage more than 25% from the ship's median | 9.6% | 8.0% |
| Build year conflicts | 2.09% | 2.13% |
| Official numbers on links: same | 77.4% | 77.3% |
| Official numbers on links: different | 11.05% | 11.16% |
| Ships sharing 1890 and 1892St | 2,550 | 3,745 |
| Ships sharing 1889 and 1892St | 2,474 | 3,086 |
| Ships sharing 1890 and 1892SV | 9,442 | 9,830 |
| Ships sharing 1896SV and 1897SV | 11,804 | 12,343 |
| Ships sharing 1899SV and 1900SV | 5,147 | 5,255 |
| Same number, same name, left apart | 2,296 | 2,212 |

Every volume from 1886 on links as well as or better than before: 1890 from 73% to 76%, 1897SV from 85% to 88%.

**The intermediate run, and what it showed.** A first run used net only. It lost 1-3 points in the 1893-1898 steamer books and in 1899-1900 sailing. Steamers with no readable net, and rig words read as names ("WoodBn") that had linked on identical gross, lost their only tonnage. Comparing gross within the 1890s brought those back.

**Checked.** A sample of new 1890↔1892St joins: same name, identical net tonnage, same year and place (Kaffir 189, Cachar 2231, Arlando 660 ...). Of 144 new pairs where both entries carry an official number:
- 86 agree;
- most of the other 58 are one or two misread digits (Atrato 93512/95512, Capulet 87956/87958), with identical tonnage, year and name.

**Not checked.** Whether the slight rise in "different" official numbers (11.05% to 11.16%) holds any wrong joins beyond such misreadings. The 1892-1900 tonnage column was only checked on two page images.

**Registry.** The registry's entry key includes tons. The first three runs today minted new ids for most 1892-1900 entries, leaving their old ids "live" with no entries (297,219 live). Repaired:
1. Replayed run 7 from `pre_1889fix_2026-12-10` and the `pre_netfix` linking. The ids came out identical to the saved run 7; 26 place keys differ by spellings learned since.
2. Ran once with `registry.py`, which now also tries the old (gross) key. Result: 266,451 live ids.
3. Of 90,215 entries from 1892-1900 whose key changed, 89,111 (98.8%) keep their old id. The 857 that moved belong to ships the linking regrouped.

The discarded registry files are in `backups/registry_runs8-10_discarded/`. Ids minted in those discarded runs no longer exist; none had been used outside this folder.

# Three more volumes: 1865, 1883, 1900 Steamers (2026-12-10)

Fetched from plato. Each was complete: every 100-page chunk is present and matches the manifest page count (870, 1,210 and 1,172 pages).

**Registration.**
- 1865 and 1883 are registered as "dim" in `parse_1830s.py`.
- 1900 Steamers is registered as family s in `parse_late.py`.
- `link_ships.py`: 1865 goes into the main series between 1864 and 1866, and 1883 between 1876 and 1886. The steamer series is now 1883, 1886, 1890, 1892St … 1898St, 1900St.
- `evaluate_links.py` and `locate_entry.py` are updated to match.
- Every existing volume's `entries_*.tsv` is byte-identical to before.

**1883 (printed heading "1883-4").**
- *Official numbers.* 1883 prints the official number as the first note, alone or before the signal letters ("14458 L.N.F.T."). `offno_1870s.py` now reads it for 1883 by that rule only, because the 1870s rule would take tonnage figures. 6,312 entries carry a number.
- *Missing id column.* On about one page in six, Chandra dropped the column holding the entry number, official number and signal letters. The parser skipped those rows. A rule limited to 1883 now accepts a row that opens with a name and has a tonnage and a build year: 12,412 → 15,366 entries, with no earlier row lost. A sample of the recovered rows looks right (Banri Maru, Bothwell Castle, Dacca, Easdale). A few have shifted columns.
- *Faulty scan.* The scan itself is faulty. PDF pages 301-329 are the same two pages, EAR (Earl of Mar & Kellie) and EAG (Eagle Wing), photographed over and over; checked on the page images. In all, 52 extra copies of 9 pages, so about 50 real pages (very roughly 1,000 entries) are missing from this copy. Only another copy of the book can supply them.
- *Result.* 63% of entries link to another volume. Ships shared with 1876: 5,426; with 1886: 5,650. The seven-year gap to 1876 accounts for part of this. Official numbers on 1883's links agree with 1876, 1886 and 1890 in 77-80% of cases, the usual rate. This is not independent: the linker also uses these numbers.
- *Missing between.* Ships in 1876 and 1886 but not 1883: 32%, down from 50% before the id-column fix.

**1865.** 12,876 entries; 85% link. Shared with 1864: 8,207; with 1866: 8,232. Like 1862-63, it has many rows that are numbered but not parsed (2,815).

**1900 Steamers.** 14,731 entries; 53% link (6,772 ships shared with 1898St). About a quarter show gross but no readable net line. These link within the 1890s on gross.

**Totals.**

| | Before | After |
|---|---|---|
| Entries | 846,914 | 889,180 |
| Ship ids | 251,980 | 264,987 |
| Ships in 3+ volumes | 84,304 | 86,114 |
| Official numbers on links: same | 77.3% | 77.3% |
| Official numbers on links: different | 11.16% | 11.38% |
| Tonnage conflicts | 7.97% | 8.21% |

**Registry.**
- Restored to the state before these volumes, then updated once (run 9): 249,129 ships kept their ids, 15,804 minted (mostly one-volume ships of the new volumes), 1,115 old ids merged; 281,140 live ids.
- `registry.py` bug fixed. An old id retired into an id minted in the same run was followed by a second ship and crashed the run (KeyError). Now a chain stops at an id in use in this run, and an id in use is never retired.

**Not checked.** No 1883 links were checked against the page images.

# Six more volumes: 1868, 1869, 1877, 1881, 1885, 1894 Sailing (2026-12-11)

Fetched from plato. Each was complete: every chunk is present and matches the manifest page count. Backup: `pre_sixmore_2026-12-11/`.

**Layouts.**
- 1868 and 1869 use the 1860s "dim" layout. They print no official numbers.
- 1877, 1881 and 1885 use the 1883 layout. Entry number, official number and signal letters share the first cell. Chandra often drops that cell, so the 1883 rule for rows without an id column now covers these three volumes as well.
- 1894 Sailing is family a, like the other 1890s sailing books.

**Official numbers.** They are read from the first note for 1877-1885. The signal letters may be printed without stops, as in 1885 ("29847 QHJS"). Entries with a number: 1877, 6,687; 1881, 6,578; 1885, 7,973. 1883 is unchanged at 6,312.

**Scans.** Repeated pages again: 1869 has 32 extra copies of 3 pages, 1885 has 32 copies across 22 pages. As in 1883, the real pages they replace are presumably missing from these copies.

**Unchanged.** Every existing volume's `entries_*.tsv` is byte-identical to before.

**Before → after.**

| | Before | After |
|---|---|---|
| Entries | 889,180 | 982,922 |
| Ship ids | 264,987 | 277,001 |
| Ships in 3+ volumes | 86,114 | 90,715 |
| Entries linked to another volume | 82.3% | 83.1% |

Linked % rises in the neighbouring volumes:

| Volume | Before | After |
|---|---|---|
| 1876 | 85 | 89 |
| 1883 | 63 | 78 |
| 1886 | 71 | 73 |
| 1892SV | 74 | 78 |
| 1896SV | 84 | 87 |

The new volumes link 79-89%. Ships shared between neighbouring volumes:

| Pair | Ships |
|---|---|
| 1867-68 | 8,522 |
| 1868-69 | 8,407 |
| 1869-70 | 7,732 |
| 1876-77 | 10,654 |
| 1877-81 | 9,169 |
| 1881-83 | 7,815 |
| 1883-85 | 8,216 |
| 1885-86 | 7,781 |
| 1892SV-94SV | 11,203 |
| 1894SV-96SV | 12,700 |

"Missing between" for 1892-1900 sailing is now 15.8%. The evaluation series were renamed and widened ("1864-1886", "1892-1900 sailing"), so these lines are not directly comparable with earlier runs.

**Weaker.**
- Build-year conflicts: 2.17% → 2.33%.
- Tonnage conflicts: 8.21% → 8.72%.
- Different official numbers on links: 11.38% → 12.14%.

The rise in different numbers comes from 1876-1883, where linked entries' numbers disagree 23-27%. In 1883-1886 it is 12-15%, and in the 1890s sailing books 5-6%. A sample of disagreeing 1877↔1881 pairs shows the same name, tonnage, year and place, with numbers that are:
- misread digits (74182/47182 with the same signal letters V.M.N.J.);
- tonnage read as the number (1-3% of numbers);
- most often, apparently a neighbouring row's number, where Chandra shifted the id column by a row (Powhatten 66324/51116).

So for 1877-1883 the official numbers are weak evidence; the links rest on the other facts. Not fixed: filtering numbers equal to the entry's tonnage would remove only 1-3%.

**Registry** (run 10): 259,022 ships kept their ids, 17,883 minted, 4,051 old ids merged; 294,972 live ids.

**Not checked.** No links from the new volumes were checked against the page images.
