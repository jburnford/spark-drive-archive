# Lloyd's Register: ships followed across volumes, 1830-1900

> **Moved.** This work now lives in its own repository, [jburnford/lloyds_register](https://github.com/jburnford/lloyds_register),
> with its history, the code, the review notes and the derived tables (81 volumes, 1830-1900). New work happens there;
> this folder is kept as it was on 2026-12-16 so that nothing pointing here breaks.

Code for reading ship entries out of Lloyd's Register of Shipping and linking the entries for one ship across the yearly volumes. Each ship gets a registry id (`LRS…`) that is kept from one run to the next. This is the second Lloyd's product, after the ports, which feed `ports/lloyds_1830s_ports.tsv` and `ports/lloyds_1889_90_ports.tsv`.

**Status: provisional.**
- The OCR is Chandra output from plato.
- Ids stand until the links behind them have been checked against the page images.
- Only the code and the review notes are here. The OCR, the per-volume entry tables and the registry (about 4 GB) are kept outside the repository in a working folder.

## Pipeline

Run in the working folder, in this order:

| step | script | writes |
|---|---|---|
| 1 | `parse_1830s.py` | `ships_<year>_<book>.tsv` (1830-1876; layouts old / new / dim) |
| 2 | `ships_split.py .` | `entries_<vol>.tsv` |
| 3 | `parse_late.py [keys]` | `ships_late_<key>.tsv`, `entries_<key>.tsv` (1886-1900: a sailing, s steamers, b the 1889 Google scan, c the Universal Register 1886/1890) |
| 4 | `offno_1870s.py` | official numbers for 1872-1876 |
| 5 | `renamings.py` | `renamings.tsv`, the former and later names ("ex …", "late …", "Now named …"); rerun after any reparse, because entry ids shift |
| 6 | `link_ships.py --workers 4` | `ship_entries_linked.tsv`, `ship_links.tsv` |
| 7 | `evaluate_links.py ship_entries_linked.tsv "label"` | `link_evaluation.txt` |
| 8 | `registry.py` | `ship_registry.tsv`, `ship_registry_entries.tsv` |

**Step 6, memory.** With about 980,000 entries the linker peaks near 20 GB with 4 workers; use 3 on a 21 GB machine. Sixteen workers ran it out of memory.

**Step 8, back up first.** The registry recognises an entry partly by its tonnage and printed name. Back up `ship_registry_entries.tsv` before reparsing, so ids can be recovered if a parsed field changes.

`parse_chandra.py` reads Chandra's table output. `check_sample.py` and `locate_entry.py` find entries on the page images for checking. `diagnose_links.py`, `official_no_test.py` and `link_quebec.py` are checks and side studies.

Continuity checks (why a ship in one year's book is not found in the next): `consecutive_pairs.py` (ships found again in the next volume, before and after a change), `alignment_check.py` (whether one-name-one-master ships carry the same facts in consecutive books), `easy_pairs.py`, `why_not_next.py`, `trace_missing.py` and `drift_survey.py`. `realign.py` re-pairs drifted table halves; it was tried and is switched off (`REALIGN` in `parse_1830s.py`).

## Tonnage

`tons` is register (net) tonnage throughout:
- **1830-1890:** the books print it first.
- **1892-1900:** the books print gross, under deck, then net. `parse_late.py` keeps net as `tons` and gross as `tons_gross`, and the linker compares gross with gross only between two 1890s entries that both print it.

See `LINK_REVIEW_2026-12-10_renamings.md`.

## Review notes

- `LINK_REVIEW_2026-12-09.md`: the independent review of the linking, its evaluation, the volumes added since, and the 1862-63 diagnosis.
- `LINK_REVIEW_2026-12-10_renamings.md`: the renaming pass, the 1889 row loss, and the tonnage fix, each with before and after figures.
- `LINK_REVIEW_2026-12-11_continuity.md`: why consecutive volumes link less than they should (columns slipping in Chandra's tables, numberless 1890s rows, the 1834 book), the table realignment that was tried, and the slips rule in the linker, with before and after figures.
- `LINK_REVIEW_2026-12-13_dashless.md`: 1879 and 1893 Sailing added, and the dropped ditto dash in the 1890s sailing books (masters read as ship names), with before and after figures.
- `LINK_REVIEW_2026-12-15_1880s_universal.md`: 1878, 1880, 1882, 1884, 1887, 1888, the 1888 Universal Register, 1897 and 1899 Steamers added, and the Universal Register given its own series, with before and after figures.
