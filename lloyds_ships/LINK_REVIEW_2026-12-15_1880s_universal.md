# Seven more volumes, and the Universal Register as its own series (2026-12-15)

Runs 15 and 16. The OCR is provisional Chandra output from plato.

## What was added (run 15)

| Volume | Key | Layout (parser) | Entries |
|---|---|---|---|
| Lloyd's 1882 | 1882 | "dim", as 1881/1883 (`parse_1830s.py`, official-number column rule) | 14,270 |
| Lloyd's 1884 | 1884 | "dim", as 1885 | 16,196 |
| Universal Register 1887 | 1887 | family "c", as 1886/1890 (`parse_late.py`) | 36,715 |
| Lloyd's 1888 | 1888 | family "b", as 1889 | 11,777 |
| Universal Register 1888 (HESROSU1888) | 1888UR | family "c" | 30,172 |
| Lloyd's 1897 Steamers | 1897St | family "s" | 13,429 |
| Lloyd's 1899 Steamers | 1899St | family "s" | 16,252 |

The 1888 Universal Register is keyed "1888UR", not "1888U": a "U" suffix means the 1830s Underwriters' books,
and the linker reads their build years with a year's slack. The layout of each book was checked by its table
headings against the neighbouring books before choosing a parser. Every entries file of the older volumes came
out byte for byte the same after the reparse.

## Figures

| | Run 14 | Run 15 | Run 16 |
|---|---|---|---|
| Volumes | 72 | 79 | 79 |
| Entries | 1,012,094 | 1,150,481 | 1,150,481 |
| Ships | 267,939 | 284,005 | 283,402 |
| Entries linked to another volume | 84.5% | 85.7% | 85.7% |
| Linked entries whose official numbers differ | 12.27% | 13.02% | 13.03% |
| Live registry ids | 298,851 | 316,824 | 318,651 |

The rise in differing official numbers comes from pairs with the new volumes (14.1%); pairs among the older
volumes stay at 12.2%. In the examples read, the names and tonnages agree and one number is misread, or the
tonnage or book number was taken for the official number (*Ray*, 1279 tons, "official number" 1279). 1881 and
1883 already show this. It is a reading problem, not a linking one, but it is not yet fixed.

## The Universal Register as its own series (run 16)

The Universal Register (1886, 1887, 1888, 1890) and Lloyd's (1885, 1888, 1889) alternated in one series. A
Universal book holds about 30,000 ships, many foreign; a Lloyd's book of these years about 12,000. So the
"missing between" check counted most Universal ships as missing from the Lloyd's book between them (1888: 77%),
and the gap-filling pass looked for them there. Series drive only that pass and the reports; the main linking
compares all volumes either way.

Now the Universal books are one series, and Lloyd's runs 1885, 1888, 1889, 1892. Missing between: Lloyd's
1864-1889 13.0% (20.5% mixed), Universal 12.3%. Consecutive Universal pairs: 1886→1887 74%, 1887→1888UR 67%,
1888UR→1890 74%.

## Not verified / open

- Lloyd's 1888 and 1889 link weakly: 1885→1888 and 1888→1889 about 52%, 1889→1892 Sailing 21%. Both books
  give about 12,000 entries against 14,000-16,000 for 1881-85: pages missing or rows lost in family "b". Not
  looked into.
- The official-number misreads in 1881-1884 (above).
- Still being read on plato: 1878, 1880, 1901-1914.
- With 1.15 million entries, `link_ships.py --workers 3` needs more than 21 GB; run it on spark.

## Run 17 (2026-12-16): 1878 and 1880

Both books have the layout of 1877 and 1879 ("dim", with the official-number column rule) and give 15,898 and
16,187 entries. Every other entries file came out byte for byte the same. With them, every 1830-1900 volume
read on plato is linked.

| | Run 16 | Run 17 |
|---|---|---|
| Volumes | 79 | 81 |
| Entries | 1,150,481 | 1,182,195 |
| Ships | 283,402 | 286,716 |
| Entries linked to another volume | 85.7% | 85.9% |
| Linked entries whose official numbers differ | 13.03% | 13.03% |
| Live registry ids | 318,651 | 324,388 |

Consecutive books now link at 75-77% (1877→1878→1879→1880), where the jumps 1877→1879 and 1879→1881 gave 71%
and 65%; 1880→1881 is 70%. Entries linked to another volume: 1878 95%, 1880 94%.

Not checked: the 1878 parse fills the "survey" field for 10,165 rows, against about 100 in its neighbours; a
column may be landing in the wrong field.
