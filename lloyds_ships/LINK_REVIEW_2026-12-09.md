# Review of the cross-volume ship linking (Lloyd's Register 1830-1900)

Independent review, 9 December 2026. All work is in `/home/jic823/lloyds_linkreview/`. Nothing in
`/home/jic823/lloyds_1830s/` or in the repository was changed, and nothing was committed. The OCR is still
uncorrected Chandra output: every figure below is about the linking of OCR readings, not of verified facts.

## 1. Short answer

- **1873 (`lloydsregisters29unkngoog`).** The Google scan repeats whole pages. PDF pages 309 and 319 are the same
  image (JAN, Jane nos. 101-120), and the OCR also invents a few pages ("John Doe, 123 Main St"). The linker keeps
  a pair only when it is clearly the best for both entries, so two copies of the same entry tied and neither was
  linked. Joining the copies first raises 1873 from **52% to 76-77%** linked.
- **1839 and 1841 are short of entries rather than badly linked.** In those books the OCR often drops the
  entry-number column, and `parse_1830s.py` skipped every row without a number. Letting such rows through (when they
  have a tonnage and a build year) adds about **2,500 entries each to 1839 and 1841**, and about 12,000 in all.
  Ships missing from 1839 when present in 1838 and 1840 fall from **35% to 17%**.
- **Same entry read twice in one volume.** About 7,500 such repeats are now joined, which removes about 9,500 false
  one-volume ships.
- **Official numbers are now used,** and kept apart by flag (British and US numbers are separate series). This links
  about 3,900 pairs on the number alone, many of them renamed ships whose new name broke the name match.
- **Speed.** A full 52-volume run takes **6-7½ minutes** instead of over an hour. With every new rule switched off,
  the result is the same: identical groupings on 1838-1842, and 239,463 against 239,457 ship ids on all 52 volumes
  (the only difference is the order in which tied pairs are taken).
- **Page check.** 42 sampled pairs were looked at on the page images. Every sampled link on the name, on a name one
  letter off, name-free ("twin") or on the official number alone that could be seen was the same ship (21 of 21).
  The first versions of gap fill and of the guard failed on the pages and were revised (section 4).
- **The wrong merge reported** (the 1860 brig of 117 tons in the "Favourite" of Cowes) is still there. Nothing here
  removes single stray entries from an otherwise good ship.

## 2. What the code review found

Problems in `link_ships.py` as it was:

1. **Ties kill links.** "Best by a margin of 1 for both entries" means two equally good candidates in one volume
   cancel each other. Repeated entries (1873 above all, about 4,300 exact repeats elsewhere) produce exactly that.
2. **Nothing stops a chain of joins.** Union-find joins groups, not pairs, and nothing compared the groups being
   joined. One bad pair could therefore glue together two long-lived ships.
3. **Official numbers unused,** although they are the register's own identifier from 1872.
4. **The name-free twin pass compared every pair of same-tonnage entries across all volumes,** on one process. It
   was most of the hour; the alphabetical-position rule makes almost all of those comparisons pointless.
5. **Thresholds with no recorded evidence** (score 5, margin 1, POS 0.04, 3%/10%/25% tonnage bands). I did not
   retune them. The page check found no wrong links among the ordinary name and twin links, so I had no case
   against them.

Problems found upstream that feed the linker:

- `parse_1830s.py` dropped rows whose entry number was not read (1839, 1841 heavily; see above).
- `ships_split.py`, 1864 on: notes in small type under a name ("Iron Cem.72", "r.&YM.65", "pt I.B.", the official
  number) were read into the name ("Rajah Iron Cem."). A rig standing alone in the name cell became the name
  ("Sr J. Hooker", "Iron", "Scw"). Ship ids with such broken names fall from 20,156 to about 13,500.
- **Carried-down names are still the main weakness.** Seen on the pages:
  - "John & Mary & Rebecca" for "— & Rebecca" under John & Mary (it should be John & Rebecca);
  - "See Volga" for "— Volga" under See Blume (1840 prints plain "Volga");
  - "W. Turner", a master, taken as the name in 1834.
- `parse_late.py`, 1896-1900:
  - a name and master carried down a run of different ships ("Skjold / E.N.K. Nielsen", 1900SV);
  - a margin note read as a name ("Wrecked 96 HRDB");
  - a master line taken as the name ("D.H. Duysen -94 (ex Scottish Bard)").
- Numbered rows the parser cannot read (1,000-3,000 a volume, 1835-61) are mostly not lost ships. Many are OCR
  repetition loops, the same "Ulverston 1837, R. Roper" row under many numbers.
- **1899SV (38% of ships missing between its neighbours) and the 1896-1900 run generally** are short of entries in
  some 100-page blocks (pages where the OCR found no table). This needs the OCR or the parser, not the linker.

## 3. How it was measured (`evaluate_links.py`)

Run `python3 evaluate_links.py <ship_entries_linked file> [label]`. What each measure can and cannot show:

1. **Official numbers on linked pairs (1872-1900).** Half the numbers (chosen by a fixed hash of the entry id) are
   hidden from the linker in evaluation runs (`--holdout`) and used only here.
   - About 15% of numbered links show "different" numbers, and **this figure did not move with any change**. It is
     dominated by misread numbers and by other numbers in the notes taken for the official number, so it cannot
     detect wrong links at this level.
   - The useful half is the reverse check: of entries in two volumes with the same held-out number, how many end up
     in one ship. That is a measure of missed links among numbered ships only.
2. **Missing between.** The share of ships found in the volume before and the volume after but not in the one
   between. It mixes missed links with entries never parsed, pages never scanned, and ships truly left out for a
   year. Wrong merges lower it, so read it together with 3.
3. **Conflicts inside ships.** The share of ships with a build year more than 2 from the ship's median, and the
   count of entries off on year *and* tonnage at once. Build years do change in print (rebuilt, re-dated), and
   tonnage changes are mostly real (re-measurement, gross against net), so neither is an error rate.
4. **Same-volume repeats** left as separate ship ids.
5. **Names.** The share of entries whose name differs from their ship's consensus name (not an error rate:
   renamings and spellings are real), and the count of plainly broken names.

None of these is a check against the page. Section 4 is.

## 4. Changes, one at a time

Each row adds one change to the row above. "kept together" = held-out same-number pairs found in one ship. "gap" =
measure 2.

| run | entries | ship ids | linked % | 1873 linked % | same no. + same name kept together % | same no., name differs, kept together % | gap 1834-49 % | gap 1851-61 % | gap 1864-75 % | gap 1896-1900 % | year conflicts % | off on year AND tons | repeat ids | broken-name ids |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Original linker, original entries | 688,159 | 239,463 | 78.2 | 52 | 73.5 | 39.2 | 18.3 | 15.3 | 12.4 | 23.1 | 2.0 | 31 | 6,374 | 20,156 |
| + splitter fixes | 688,193 | 236,805 | 78.6 | 54 | 73.6 | 37.0 | 18.1 | 15.2 | 11.5 | 23.2 | 2.01 | 31 | 6,577 | 14,611 |
| + repeats joined | 688,193 | 227,264 | 79.7 | 74 | 77.9 | 39.3 | 18.0 | 15.0 | 10.2 | 22.9 | 2.02 | 31 | 1,013 | 14,126 |
| + official numbers | 688,193 | 224,469 | 80.1 | 76 | 78.1 | 41.0 | 18.0 | 15.0 | 9.9 | 22.2 | 2.06 | 34 | 1,013 | 13,657 |
| + guard (first version) | 688,193 | 224,703 | 80.1 | 76 | 78.1 | 40.9 | 18.1 | 15.0 | 9.9 | 22.2 | 1.81 | 18 | 1,013 | 13,660 |
| + gap fill (first version) | 688,193 | 221,760 | 80.5 | 77 | 78.6 | 43.3 | 16.9 | 13.6 | 9.1 | 21.3 | 1.82 | 18 | 1,013 | 13,325 |
| + parser fix 1834-61 | 700,054 | 222,856 | 80.7 | 77 | 78.6 | 43.3 | 13.6 | 12.6 | 9.2 | 21.3 | 1.9 | 20 | 1,035 | 13,337 |
| **guard and gap fill revised after the page check** | 700,054 | 224,648 | 80.4 | 76 | 78.6 | 42.8 | 14.3 | 13.7 | 9.5 | 21.7 | 2.03 | 25 | 1,035 | 13,521 |

The last row is the version I recommend. Its production run, which uses all the official numbers, is in
`final/`: 700,054 entries, 221,135 ship ids, 81.0% linked. Its measure 1 is not independent, because it saw every
number.

### Page check (`check_sample.py`, `locate_entry.py`; images in `check_round1/` and `check/`)

How it was done:

- Volumes 1834-1900 only. For the 1830-33 books, and some 1834/1838 blocks, the page can only be estimated from the
  OCR block, and two sampled 1834/1838 entries could not be found that way.
- Round 1: 30 pairs from the "+ parser fix" run, 5 of each kind. Round 2: 12 pairs from the revised run, gap fill
  and refusals only.

| kind | checked | result |
|---|---|---|
| link, same name | 5 | 3 same ship, 2 not found on the estimated page (1834, 1838). One has the master read as the name |
| link, name one letter apart | 5 | 5 same ship |
| twin link (name differs) | 5 | 5 same ship. Names broken on one side in 4 (e.g. "(late Jenifer" for Jemima, "YM." for Gipsey) |
| link on official number alone | 5 | 5 same ship (one with only one side in the crop). Includes renamed or misnamed entries: Flora / "Bgs J. Low", George Douthwaite |
| gap fill, first version | 5 | 4 same ship, **1 wrong**: the iron screw steamer Constance (Stockton 1858, 637 t) joined to the ship Indemnity (Sunderland 1858, 653 t). They shared only tons within 3%, the year and the home port London |
| guard refusal, first version | 5 | 1 justified (both sides were already wrong merges). **4 refused real ships**: Melampus of Carron (printed build year 1805, later 1816), Ludwig Wilhelm of Stettin (1800, later 1818), and Wrights of Newcastle 1849, twice (sold to Sweden: a British number compared with a number under the Swedish flag) |
| gap fill, revised | 6 | all consistent in the data; 1 checked on the page (Pactolus, Sunderland 1835): same ship |
| guard refusal, revised | 6 | 4 clearly different ships. 2 probably the same ship refused (a ship of 1294 tons, St John 1863, owner Ruddock; Worrall 1836/1846) |

What was revised in response:

- **The guard** no longer refuses on build year alone. Years must disagree together with tonnage or place built.
  Official numbers are compared only within one flag.
- **Gap fill** now needs the place built not to disagree, and the place built or the master to agree. When the
  name differs, it needs two agreeing facts. It now places 1,229 entries instead of 3,140.

A refusal costs a link but never makes a wrong one. The revised guard still refuses some true pairs.

### What did not help, or was not done

- The first guard (build years alone) made the conflict measure look better by splitting real ships. That shows
  measure 3 can be improved for the wrong reason.
- I did not retune the scoring thresholds. Nothing measured gave a reason to, and the page check found no wrong
  ordinary links.
- I did not change how carried-down names are rebuilt in `ships_split.py`, beyond the note cutting. It is the next
  thing to fix (section 2).

## 5. Not verified

- **42 page-checked pairs is a small sample.** It supports "ordinary links are usually right". It cannot give an
  error rate below about 1 in 10.
- **1830-33 was not page-checked at all** (page positions too uncertain).
- **The new parser rule's extra entries.** I saw samples of the 1834-61 rows it adds in the data, not on the pages.
  About 1-2% repeat an existing row; a few are junk ("Vedrana, 18 Dec. 1839").
- **1873: one repeated page confirmed.** PDF pages 309 and 319 were checked; that the scan is otherwise complete
  was not.
- **The 1860 "Favourite" brig of 117 tons** (in the Cowes Favourite of 40-55 tons) was not looked at on the page.
- **The tonnage conflict measure rises in the final run** (8.3% with all numbers used, against 7.7% with half
  hidden). The number-alone links join entries whose tonnage changed. This is probably real re-measurement
  (gross/net from 1854), but not checked.

## 6. Files: what would replace what

Copy nothing over until the other session's work in `/home/jic823/lloyds_1830s/` is at a stopping point. **Entry
ids for 1834-1861 change** with the parser fix, because ids are row numbers in `ships_<year>_*.tsv`. Anything
keyed on those `entry_id`s (Quebec test outputs, `ship_links.tsv`) must be regenerated. `registry.py` keys entries by
volume, block, number, name and tons, not by `entry_id`, so it should carry over. I did not run it.

| file in `/home/jic823/lloyds_linkreview/` | replaces in `/home/jic823/lloyds_1830s/` | change |
|---|---|---|
| `link_ships.py` | `link_ships.py` | rules above; parallel; switches `--no-repeats --no-offno --no-guard --no-gapfill`, `--holdout`, `--entries DIR`, `--vols`, `--workers`. Defaults read `entries_*.tsv` from the current folder and write `ship_entries_linked.tsv`, `ship_links.tsv`, and also `ship_entries_linked.refused.tsv`. Output columns unchanged |
| `ships_split.py` | `ships_split.py` | note and rig cleaning of name cells (1864 on); new `official_no` column (1872-75); optional output folder argument |
| `parse_1830s.py` | `parse_1830s.py` | rows without an entry number kept (1834-61, "new" layout) when they have a tonnage and a build year |
| `evaluate_links.py`, `offno_1870s.py`, `locate_entry.py`, `check_sample.py` | (new) | evaluation; official numbers 1872-75 for the evaluation; entry to page; page-check sampler |
| `orig/` | | the scripts as copied at the start, for comparison |

To rebuild after copying:

```
python3 parse_1830s.py
python3 ships_split.py
python3 link_ships.py
```

These rewrite `ships_*`, `entries_*` and the linking. Also run `python3 offno_1870s.py` before
`evaluate_links.py`. `parse_late.py` is unchanged.

Outputs here, for comparison only: `final/ship_entries_linked.tsv` (+ `final/ship_links.tsv`,
`final/ship_entries_linked.refused.tsv`, `final/evaluation.txt`), built from `final/entries_new2/`. `runs/` holds
every evaluation run with its log and `.eval` file.

## Added later on 2026-12-09: 1850, 1862-63, 1893 Steamers

- Copied from plato (`/project/clifford/lloyds_register/out/`) and added to the volume lists in `parse_1830s.py` (1850 "new", 1862-63 "dim"), `parse_late.py` (1893St, family "s"), `link_ships.py` and `evaluate_links.py`.
- `parse_late.py` now changed: in the steamer volumes, an entry number read into the name cell ("276 Davin 75-88") is split off. 1893St 8,252 -> 10,284 entries; it also recovers 357 rows in 1892St and 62 in 1895St. No earlier row lost.
- Run the linker with `--workers 6` on this machine: 16 workers used up the 21 GB and crashed WSL. At 6 workers the peak is about 14 GB.
- Effect: 737,151 entries -> 231,236 ships; 1892St linked 29% -> 59% (1893 bridges 1892 and 1895); 1849 missing-between 25.0% -> 24.3%. 1862 itself is weak (76% linked, 24.9% missing between 1861 and 1864) - not yet looked into.
- Registry: 238,079 live ids; 12,064 minted for new ships, 1,381 merged where the new volumes joined ships that had been kept apart.
- Backup of everything before this: `pre_newvols_2026-12-09/`.

### Why 1862-63 links less well (looked into the same evening)

- 1862 has as many entries as its neighbours (13,252), and its linked pairs agree as well as any (tons 92%, build year 91%); fewer links are made (7,354 ships shared with 1861 against ~8,000 for other neighbouring pairs).
- Causes found, none dominant: (1) a leaf missing from the scan: printed pages 218-219 (entries H 326-375) are not in the PDF (PDF p.383 is printed 217, p.384 starts at 376); (2) Chandra more often puts the small-type note line into the main cells (13% of entries against ~10% in 1849-61), losing build place, year or owner, and sometimes copies the row above's build and owner (Francis given Charlotte's "Milford 1858 H Liggins"); (3) pages with an extra margin column or Chandra's own row counter (e.g. p.414, J 426-450) that the parser misreads, about 100 rows.
- Fixed in `parse_1830s.py`: a name cell that opens with the note line of the entry above ("(Iron)<br/>Brewis Bk") now takes the second line as the name. About 1,300 rows changed across 1834-1873, only 56 in 1862. Effect: 231,236 -> 231,000 ships, 1862 linked 76% -> 77%, broken-name ids 13,944 -> 13,811; conflicts unchanged. Backup before it: `pre_notefix_2026-12-09/`.
- Not fixed: the margin-column pages, the skipped leaf (needs another copy of the 1862 register), and the misplaced note lines (needs re-OCR of the worst pages).

## 2026-12-10: 1848, 1863, 1876, 1886 (Universal Register), 1894St, 1898St

- Layouts: 1848 "new"; 1863 and 1876 "dim"; 1886 is the first Universal Register, same layout as 1890 (`parse_late.py` family "c"); 1894St and 1898St family "s". Added to `parse_1830s.py`, `parse_late.py`, `link_ships.py`, `evaluate_links.py`, `offno_1870s.py`, `locate_entry.py`.
- Fixed in `parse_late.py` (Universal Register, 1886 and 1890): rows with no official number (most foreign ships) were dropped; a short official number and the entry number were taken the wrong way round; a short code column was taken as the name. 1890 entries 27,979 -> 33,978; 1886 gives 32,249.
- Linker run with `--workers 4` (peak ~15 GB).
- Effect: 843,278 entries -> 257,692 ships; 1890 linked 49% -> 71%, 1889 65 -> 72, 1892St 59 -> 76, 1874 88 -> 91, 1875 87 -> 93. Official numbers on links: same 75.8% -> 78.0%, different 11.3% -> 10.5%. Registry: 267,001 live ids; 83,396 in 3+ volumes (was 72,243).
- Expected weak spots: 1895St is a fragment (3,536 entries), so 75% of steamers in 1894 and 1898 are "missing" from it; 1898St links 53% (no 1896-97 steamer books yet). 1889 (Google scan) still drops about half its table rows - not looked into.
- Backup before this: `pre_sixvols_2026-12-10/`.
