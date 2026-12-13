# Chandra OCR of the Post Office London Directory, 1895 (Narval)

For the London industrial sites (`industry_sites/london/`): firms by works, street and trade, to match the c.1893–95 OS map.

- Source PDFs (local, not in the repo): `/home/jic823/oe_sources/london_directories/` (see `SOURCES.md` there; University of Leicester scans, CC BY-NC 2.0 UK).
  - Part 2, Street (610 pp.); Part 3, Commercial & Professional (795 pp.); Part 4, Trades & Professional (711 pp.). 2,116 pages.
- Bundles: `bundles/london_directory_1895/` (15 array tasks of up to 150 pages, 25-page pieces) and `bundles/london_directory_1895_test/` (one task: 25 pages from each part, the same pieces as in the full set, so the full run reuses them).
- Job: `run_bundle_open_empire.slurm`, unchanged (Chandra 2 on one A100 via vLLM; same flags as the dictionaries, so the existing `out/RUN_CONFIG` check passes).

## 1. Copy to Narval (from WSL)

```bash
rsync -av --progress /home/jic823/oe_sources/london_directories/ narval:/scratch/jic823/open_empire_ocr/pdfs/london_directories/
```

```bash
rsync -av /home/jic823/oe-worktrees/london-industry/scripts/narval/bundles/london_directory_1895 /home/jic823/oe-worktrees/london-industry/scripts/narval/bundles/london_directory_1895_test narval:/scratch/jic823/open_empire_ocr/bundles/
```

```bash
rsync -av /home/jic823/oe-worktrees/london-industry/scripts/narval/run_bundle_open_empire.slurm narval:/scratch/jic823/open_empire_ocr/
```

## 2. Test task first (on Narval)

```bash
cd /scratch/jic823/open_empire_ocr && sbatch --array=1 --export=ALL,BUNDLE_SET=london_directory_1895_test run_bundle_open_empire.slurm
```

Check `out/_validation.tsv` and the three `out/po_london_1895_*` folders, then bring the test back for a quality check before the full run:

```bash
rsync -av narval:/scratch/jic823/open_empire_ocr/out/po_london_1895_\* /home/jic823/oe_sources/london_directories/ocr_chandra/
```

## 3. Full run (after the test looks right)

```bash
cd /scratch/jic823/open_empire_ocr && sbatch --array=1-15%5 --export=ALL,BUNDLE_SET=london_directory_1895 run_bundle_open_empire.slurm
```

Pieces already done (the three test pieces, or any rerun) are skipped. Failed pieces move to `out/_failed/`; resubmit the same array index to retry them. Bring the output back with the rsync above.

## Parse the Street section

The street rows stay outside the repo with the OCR (the scans are CC BY-NC):

```bash
python3 scripts/parse_po_directory_street.py \
  --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
  --prefix po_london_1895_p2_street --first-page 8 \
  --out /home/jic823/oe_sources/london_directories/parsed/po_london_1895_street.tsv
```

PDF pages 1–7 of Part 2 are the street index, so the street text starts at page 8.
Each row keeps the printed line (`entry_text`); `split` says how name and trade were
separated (`first_comma`, `firm_ending`, `after_abbrev`, `italic_name` for pubs and
institutions, `no_trade` for private residents). `street_key` expands abbreviations
(st → street) so a street matches its "—continued." pages and the map's labels.
First run (2026-12-12): 603 pages, 189,927 entries, 6,268 streets, 12,717 cross-street
markers; 3.4% of entries have no postal district (headings like "(N.W. & N.)" and OCR slips).

## Parse the Commercial section

```bash
python3 scripts/parse_po_directory_commercial.py \
  --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
  --prefix po_london_1895_p3_commercial \
  --out /home/jic823/oe_sources/london_directories/parsed/po_london_1895_commercial.tsv
```

Entries are `Name, trade, address DISTRICT—T A "telegraph"; T N phone`. The OCR keeps
the bold name on about a quarter of entries and never the run-on indent, so a line opens
a new entry when the entry before it is complete (ends in a postal district, a T A/T N
number, a `see` reference or a bracket). `name_from` says whether the name came from bold
or from the text. First run (2026-12-12): 795 pages, 129,690 entries; 8.8% have no
district (mostly `see` cross-references and run-together lines).

## Parse the Trades section

```bash
python3 scripts/parse_po_directory_trades.py \
  --ocr /home/jic823/oe_sources/london_directories/ocr_chandra \
  --prefix po_london_1895_p4_trades \
  --out /home/jic823/oe_sources/london_directories/parsed/po_london_1895_trades.tsv
```

Firms sit under an all-caps trade heading; big trades have mixed-case sub-headings
("Agents—Navy.") that are read as `sub_trade` only when they open with the trade's own
word. An all-caps line opening FOR/IN/OF/TO qualifies the current trade ("FOR ROYAL
MARINES.") rather than starting a new one. `See …` lines go to `trade_note`; the symbols
before names (* † ‡) are kept in `marks` and explained by the "Marked thus" note.

## Parser revision (2026-12-12)

The three parsers were reworked after the 50-works matching test (run-together Trades
entries, missed headings with em-dashes, lost "—continued." districts). Output now in
`parsed/`; the first version is kept in `parsed_v1/` for comparison. New columns:
Trades `detail`, `all_districts`, `boundary`, `flag` (front_matter / advert_* /
out_of_order: flagged, never dropped); Commercial `boundary`, `flag`.
Figures after revision: Street 202,854 rows, 75 without a district (was 6,432);
Commercial 132,950 rows; Trades 146,659 rows from 711 pages (BREWERS 18 → 159 firms).
The first-run figures in the sections above are superseded.

## Kelly's Essex 1894 and London Suburban Northern 1896

The 1895 Post Office directory stops at the County of London. Works beyond it
(West Ham, Stratford, Tottenham, Brentford, Barking) come from two Kelly's volumes,
staged and OCR'd the same way (Leicester scans, CC BY-NC: kept outside the repo):

| Volume | Leicester id | Local PDF | Bundle set | Job |
|---|---|---|---|---|
| Kelly's Essex 1894 | 8905 | `kellys_essex_1894.pdf` (611 pp) | `essex_directory_1894` (5) | 12182856 |
| Suburban N 1896 Part 1, localities | 112389 | `kellys_suburban_north_1896_p1_localities.pdf` (535 pp) | `suburban_north_1896` (8, both parts) | 12192746 |
| Suburban N 1896 Part 2, commercial & trades | 112399 | `kellys_suburban_north_1896_p2_commercial_trades.pdf` (644 pp) | ″ | ″ |

Essex 1894 leaves West Ham, Stratford, Leyton, Walthamstow and North Woolwich to the
Suburban directory; it does cover East Ham, Barking, Ilford, Rainham and Grays.

Parse with `scripts/parse_kelly_directory.py` (one parser for both: entries close on a
place name, not a postal district, so entry ends come from surname order, open line
ends and table cells read down each column):

```bash
O=/home/jic823/oe_sources/london_directories
python3 scripts/parse_kelly_directory.py --ocr $O/ocr_chandra --prefix kellys_essex_1894 \
  --source kellys_essex_1894 --sections places:18-411 court:412-472 trades:473-611 \
  --out $O/parsed_kelly_draft/kellys_essex_1894.tsv
python3 scripts/parse_kelly_directory.py --ocr $O/ocr_chandra \
  --prefix kellys_suburban_north_1896_p1_localities --source kellys_suburban_north_1896_p1 \
  --sections streets:28-535 --out $O/parsed_kelly_draft/kellys_suburban_north_1896_p1.tsv
python3 scripts/parse_kelly_directory.py --ocr $O/ocr_chandra \
  --prefix kellys_suburban_north_1896_p2_commercial_trades --source kellys_suburban_north_1896_p2 \
  --sections commercial:2-352 trades:353-644 \
  --out $O/parsed_kelly_draft/kellys_suburban_north_1896_p2.tsv
```

First run (2026-12-12, draft): Essex 75,008 rows (trades 24,147 entries under
1,112 headings, court 10,721, place lists ~31,900); Suburban Part 1 138,758 rows
(street entries ~104,600 under 3,632 street headings in 109 places, plus the small
places' own resident/commercial lists); Suburban Part 2 100,033 rows (commercial
48,735, trades 50,958 under 1,681 headings). Known rough edges: columns the OCR set as
one line are split only where surname order is clear (a few glued entries remain);
names that end on an abbreviation before a bare place can keep the place; county
front matter in Essex is filed as `notice`/`intro`.

Second pass on Part 1 (2026-12-12): about 229 of the 508 street pages came out of the
OCR with no bold, so street headings set as plain text ("Hoe street, Forest road to Lea
Bridge road.", "Seven Sisters road—con.") were missed and one street swallowed the next
(Ferne Park road held 1,065 entries). The parser now reads plain headings (method
`plain_heading`, street word in lower case as Kelly's prints it), joins a heading the OCR
wrapped onto a second line, cuts runs at an inline "....here is X....", side label or
"TERRACE :" name, treats bold "… Hall"/"… Yard" lines inside a street as notices, and
reads compound sides (SOUTH-WEST). Result: 138,636 rows, 4,372 street headings
(1,481 plain), 4,090 streets; streets over 300 entries 51 → 17 (most are real high
roads); entries with a side 68% → 72%.
