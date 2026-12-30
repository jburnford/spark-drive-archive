# Gazette firms in the Post Office London Directory, 1895

`scripts/firms_directory_1895.py` links the London firms built from the *Gazette*'s partnership notices
(`LINKING.md`) to their entries in the Commercial part of the *Post Office London Directory* for 1895. A partnership
notice records a change of partners. The directory records a firm still trading, with its trades and addresses in
full:

> Knight John & Sons, hard & soft soap makers, candle makers, tallow chandlers & melters, seed crushers, oil refiners
> & glycerine distillers, Silvertown, Victoria docks E; city office, 17 Billiter st E C; depôts for receiving
> butchers' fat, S.E. Gate, Metropolitan Cattle market N & 52 New King street Deptford SE (Commercial part, p. 1165)

## Source

University of Leicester Special Collections, Historical Directories of England & Wales: Post Office London Directory,
1895, Part 3, Commercial and Professional (795 pages). The scans are CC BY-NC, so the parsed entries stay outside the
repository (`/home/jic823/oe_sources/london_directories/parsed/`, see `SOURCES.md` there). Each linked fact is cited by
part and page. The Commercial part was parsed for the London industry map (`scripts/parse_po_directory_commercial.py`):
132,812 entries.

## Rules

1. **Name.** The entry's name is read from its printed text: capitalised words to the first lower-case word or house
   number, or to the comma after a firm ending ("& Sons,"). The parsed `name` column is not used, because it splits
   firms with several surnames wrongly ("Burton | Yeates & Hart, solicitors").
2. **Same name.** The entry's name has the same words as one of the firm's printed styles, in any order: "Knight
   John & Sons" = "John Knight and Sons". "Limited" and "(The)" are ignored; son = sons, company = co. "& Co." is kept,
   so "John William Evans and Co" does not match "Evans John William, dairy".
3. **A check beyond the name.** The entry and the firm share a street (abbreviations expanded: st, rd, sq, Gt.), or
   their trades share a word beyond "maker", "merchant", "dealer" and the like. A style of two or more surnames that
   is printed once in the directory and belongs to one Gazette firm is linked on the name alone, marked
   `style_unique`.
4. **Refusals.** A style with one surname ("Buckler & Co.") needs a shared street. Two trades with no word in common
   and no shared street refuse the link. When several entries fit a firm equally well, none is linked.
5. Firms whose last notice is before 1860 are left out.

Unlinked candidates go to `build/firms/firm_directory_queue.tsv` with the reason.

## Result (21 December 2026)

- 30,027 London Gazette firms with a printed style and a notice in 1860 or later; **3,940 linked** to a 1895 entry:
  2,568 by name and street, 1,183 by name and trade, 189 by a name printed once. 2,186 candidates held back.
- 73 directory entries are linked to two Gazette firms: usually one firm that the notice linker left in two parts.

| Last Gazette notice | Firms | Linked | Share |
|---|---|---|---|
| 1860s | 4,257 | 109 | 3% |
| 1870s | 5,423 | 246 | 5% |
| 1880s | 6,358 | 617 | 10% |
| 1890s | 5,953 | 1,578 | 27% |
| 1900s | 5,873 | 1,055 | 18% |
| 1910–14 | 2,474 | 335 | 14% |

The share peaks for firms whose notices fall near 1895, as it should. A firm missing from the directory may have
closed, moved out of London, or changed its style (often to "Limited").

## Checks

- Claude read 49 links across the rules: 48 the same firm. The one wrong, "John William Evans and Co" linked to a
  dairyman of that name, led to keeping "& Co." in rule 2.
- Fable blind check of a random 50 (`build/firms/directory_fable_sample.tsv`, verdicts beside it): 50 the same
  firm. Eight agree in name and trade at a different address (the firm had moved); one is the partnership's limited
  company ("Wimshurst, Hollick & Co. Limited"); one entry's text runs into the next entry, a fault of the directory
  parse.

## On the site

A linked firm's page shows its 1895 entry as printed, with part, page and a link to the Leicester scan. London firms
with one Gazette notice and a 1895 entry now have a page too. The firms list notes "in the 1895 directory", and its
"longest span of years" counts 1895.

## Works on the OS maps

`scripts/firms_os_works.py` links Gazette firms to the works on the London industry map (OS first series c.1865–75
and the 1893–95 revision; `industry_sites/london/`). Three rules, each needing a shared trade word (its first five
letters, so that distillers ~ distillery):

- **directory**: the curated works firm (`curated_os_works_firms.tsv`) cites a 1895 entry, or has one entry of its
  name, and that entry is linked to the Gazette firm above;
- **name**: the curated works firm has the Gazette firm's name;
- **label**: the map's label names the firm's forename and surname ("Royal Primrose Soap Works John Knight Ltd.").
  Companies named for a trade or place ("the Eagle Chemical Company") are not read from labels.

Curated decisions (`curated_firm_os_works.tsv`, 8 rows) settle what the trade words cannot: Thomas Bilbe and Co. at
the Nelson Dockyard (shipbuilders, dockyard), and the firms of the same name that are not the works' firm (Johnson and
Phillips, oil and colour warehousemen in 1855).

Result: 51 works linked to 35 firms (31 through the directory, 12 by name, 3 by label, 5 by hand); one candidate held
back. Most curated works firms are limited companies by the 1890s, which have no partnership notices. The firm page
lists each works with its edition, type, its place on OpenStreetMap, and Grace's Guide and Wikidata where the works
table gives them.

## Next

- The Trades part (each firm under every trade heading) and the Street part (the firm placed on the street layer).
- Directory firms with no Gazette notice: works and factory trades only, so the site does not republish the directory.
- Kelly's Essex (1894) and Northern Suburbs (1896), for West Ham, Stratford and the Lea.
