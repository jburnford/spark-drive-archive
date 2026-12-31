# The Economist: weekly produce markets (first parse)

Source: [ocr_13](https://github.com/jburnford/ocr_13) (Chandra 2 OCR of *The Economist*, CC0). Release 1.0.0
holds the issue of 1 January 1870 and the run January 1908 – April 1915; about 7,000 more issues are queued for
OCR, so everything here is rebuilt from ocr_13 rather than kept.

## Market reports for the graph (2026-12-26)

Run after `parse_economist.py`, on whatever OCR there is (1843 to spring 1916 on 30 December 2026):

    python3 scripts/build_economist_market_layer.py                     # 12 s
    python3 scripts/economist_prose_prices.py                           # 6 s
    python3 scripts/economist_price_tables.py --ocr-root <ocr_13>       # 1 min

- `economist_market_reports.tsv.gz`: commodity x place x year, with the number of weekly issues that print them together, an
  example, its date and scan page. 23,930 rows, 189 commodities, 279 places. `curated_economist_group_goods.tsv` reads the
  mixed paragraphs (OILS, METALS, DRUGS…) good by good; `curated_economist_not_origins.tsv` holds pairs that are not origins.
  **The graph takes a row only if the pair is printed in at least 10 issues over all years and in at least 2 of that year
  (15,801 rows).** On 30 December 2026 every good-place pair was read in context (about 1,000), after a sample had shown 11% of rows
  wrong; buyers, markets, destinations, duties and goods run on from the line before are now left out. Two independent
  readers then graded 200 rows each, drawn at random: 5 and 4 were wrong (2%), 3 and 2 could not be settled. The causes
  they found have since been fixed as well. Rows resting on one issue were 9% wrong (4 of 45): they stay here as finding
  aids and are not in the graph. `curated_economist_dated_places.tsv` gives the item a place had in earlier years
  (Company rule in India to 1858). Trinidad keeps the one colony item the ledgers use for all years.
- `economist_market_years.tsv`: issues reporting on each commodity, and issues read, by year. The paper changed what it
  printed, so compare both columns, and never read silence as a fall in trade.
- `economist_prose_prices.tsv` (a trial): prices quoted in the prose for Scotch pig iron, American spirits of turpentine,
  Petersburg tallow and Calcutta linseed. 7,265 quotations; 35 stand more than 20% from their neighbours and are flagged,
  not dropped, since some are real jumps. Agreement with neighbours does not check every digit.
- `economist_price_pages.tsv`: the scan pages with the weekly Price Current, for a second reading by Gemini Neon. The OCR has
  the figures on most such pages of the 1850s, on about half in the 1840s and 1860s, and on one in ten or fewer from 1870:
  there it left the table out ("Table with 3 columns: Item, Price, Quantity").

The parse itself changed the same day: headings that used to stop the report (SALTPETRE, COCHINEAL, TOBACCO, FLAX, REFINED,
MAURITIUS…) are now read, headings in lower case too ("Refined.—"), and Price Current rows run into SUGAR are dropped. It went
from 80,687 to 124,734 paragraphs on 26 December, and 154,318 with the Commercial Epitome and new OCR on the 27th.

**The Commercial Epitome** (added 27 December 2026). Beside the produce report the paper printed an editor's summary of the week's
trade, "COMMERCIAL EPITOME. FRIDAY NIGHT." (COMMERCIAL REVIEW from 1877), in nearly every issue from 1849 to 1878: short notices without headings,
often on several goods. Its 26,312 paragraphs are read as section `epitome`. It holds what the produce report leaves out: corn
(wheat, flour, barley, oats, maize, beans, peas), and in these years most of the news of indigo (854 issues, 490 without it), cotton (1,547, 834 without), raw
silk (1,327, 939) and wool (1,434, 1,049). Most other goods gain little.
- A place is given to a good only if both stand in one sentence, or the notice names a single good. Of two samples of 45 rows read
  against their text, about 7 of the first and 5 of the second (after curating) were wrong or doubtful, mostly foreign markets (France, Holland) read as sources.
  `curated_economist_not_origins.tsv` now has a `section` column: EPITOME rows hold only here. It also has `from_year` and `to_year` (blank: every year).
- Reports on cotton, wool, silk and jute run on to the cloth trade, whose places are buyers. `cloth_trade()` leaves those places out ("Turkey red
  goods", "stocks of shirtings in China"), and places the fibre was sent to.
- It ends in 1878, so a count over all sections drops there. **To compare years use `issues_produce`**, which leaves the Epitome out;
  `issues` is for whether a good was reported at all.
- Indigo also had a section of its own ("INDIGO." on a line, letterspaced in some issues, mostly 1845-1853), read as section `own` (302 paragraphs).

Numbers further down this page describe the first parse.

## What is parsed

Each weekly issue's **Foreign and Colonial Produce Markets** report (Mincing Lane, Friday) and the **Postscript**
that updates some of its markets. Every paragraph opens with its commodity (`**SUGAR.**—`, `COFFEE.—`,
`JUTE steady…`) and names the growths and shipping ports sold that week (Ceylon and Java tea, Mysore and Coorg
coffee, Para and plantation rubber, Zanzibar cloves, Calcutta and La Plata linseed…). One row per paragraph:
issue date, scan page, printed page, the lead as printed, and the commodity concept the lead links to.

| | |
|---|---|
| Issues in ocr_13 1.0.0 | 501: 382 weekly, 82 monthly trade supplements, 8 commercial histories, 15 other supplements, 14 volume indexes |
| Weekly issues with the report found | 378 of 382 (the other 4 are part-scans, 22–30 pages) |
| Paragraphs | 16,416 (13,424 one commodity, 1,363 sugar sub-markets, 1,619 group paragraphs such as METALS, OILS, DRUGS, TIMBER; 2,240 of them in the Postscript) |
| Concepts reached through the lead | 54 |

## Files

- `curated_economist_produce_leads.tsv`: the printed leads, linked to concepts from `commodity_gazetteer.tsv`,
  with a rationale each. Group leads (METALS, OILS, DRUGS, GUMS, FRUIT, SPICE, SKINS) carry no concept: their goods
  must be read from the text.
- `scripts/parse_economist.py --ocr-root <ocr_13>` writes `build/economist/economist_issues.tsv` and
  `economist_produce_paragraphs.tsv.gz` (not committed). `--leads-report` lists bold leads that interrupted a report
  and are not in the curated table (mostly advertisements; commodity ones belong in the table).
- `scripts/economist_name_candidates.py` writes `build/economist/economist_name_candidates.tsv`: every capitalised
  name in the paragraphs, with its commodities, years and any match in `cust4_origins.tsv` or the port gazetteer.
  A finding aid for a curated place table; it decides nothing.

## How the parse works, and its limits

- The report starts at its heading, or at its dateline ("Mincing Lane, February 21.") where the OCR lost the
  heading. A section heading of the stock lists, the Price Current or the meat and cattle markets stops it; an
  advertisement or other heading in the column pauses it, and it gives up after a scan page with no known lead.
  But the report runs on in columns beside the Price Current and stock tables, so a stop only suspends it: the
  next paragraph that opens with a curated lead and has text takes it up again. Leads are read bold
  (`**SUGAR.**—`), plain with a dash (`SUGAR.—`) or bare (`RUM steady`, taken only when the whole lead is curated).
  Before suspension (2026-12-20) the parse missed about 1,130 paragraphs, mostly at the end of the report
  (cottonseed, turpentine, linseed, rapeseed, petroleum, tallow); about 140 are still missed, mostly where the
  OCR reads them before the report's heading.
- A contents entry or a table cell naming the report does not start it (it once made "Rubber Planting in Ceylon"
  a RUBBER paragraph). A lead is shortened to a curated one ("SKINS TANNED EI GOAT" to SKINS) only when the words
  dropped are not those of another kind of heading (PLANTING, TREES, PROPERTIES, BROKERS, DUTIES…). A lead printed
  on a line of its own starts its paragraph; a curated caption on its own line ("SANTOS COFFEE.") is skipped and
  no longer pauses the report; a short title-case notice ("Insurance.") pauses it. "POSTSCRIPT. Friday Evening.
  SUGAR.—…" on one line keeps its paragraph.
- Price Current rows printed beside the report ("TEA—duty 5d per lb—Congou…", "Per ton St. Petersburg…") and
  Chandra's own summaries run into the text ("Market news for…", "Advertisement for…") are left out.
- Paragraphs the OCR ran together are split at a known lead inside the text (`split_inline`).
- A paragraph that stops mid-sentence at the foot of a page takes the first line of the next page (`run_on`) and
  nothing more, because the next page is often another report. Some continuations are lost that way: low recall,
  by choice.
- `(Continued on page N)` jumps are followed to `(Continued from page N)` (`continued`).
- The microfilm sometimes repeats a page; repeated paragraphs are dropped (in the report or its Postscript alike),
  and so is a lead left with no text because its continuation was read on the repeated page.
- Paragraphs over 2,500 characters are flagged `check_long` (12): read them before use.
- Tables inside a paragraph (imports, deliveries and stocks; Santos futures) are counted, not parsed.
- **Figures are not checked.** Prices, package counts, tonnages and stocks in the paragraphs are raw Chandra OCR:
  digits can be misread and table rows can slip. This layer uses the paragraphs for which goods and which origins
  were sold in a given week, not for quantities. Any figure taken from The Economist (including the Monthly Trade
  Supplement tables, if parsed later) stays unverified until it passes arithmetic checks against printed totals and
  is compared with the scan or the published Trade and Navigation returns.
- **Tables are for a later pass.** Prices Current, the trade supplement tables and other key tables are to be
  read from the scans by Gemini Neon, on a sample of issues, not taken from Chandra's figures (user, 2026-12-20).
  This layer keeps to what the prose gives: which commodities The Economist reported on each week, which growths
  and ports were sold, and the detail written about them.
## Places (curated_economist_places.tsv)

The names printed in the paragraphs, as places of the years printed, each with a role:

- **growth**: where the goods were grown, mined or made (Ceylon tea, Mysore coffee, Banca tin, Cleveland pig iron;
  adjectives too: Brazilian coffee, Russian petroleum);
- **shipment**: a port of shipment that names the goods and stands for its hinterland (Santos coffee, Para rubber,
  Manila hemp, Singapore pepper, Calcutta linseed);
- **market**: where they were sold, priced, delivered or processed (London, Hull, Hamburg f.o.b., Dundee);
- **not_place** (Palm oil, town tallow, Maragogipe coffee, brokers and estate companies) and **hold** (10 names
  that need a decision: Guzerat, some China tea districts and estate marks). Guzerat is always the "yellow
  Guzerat" grade of rapeseed, named for Gujarat; it waits for an item for the region as it was. Wynaad is linked
  to the Wynaad plateau (Q26777773, `same_area`): the planting taluk of Malabar has no item, and Wayanad district
  dates from 1980.

QIDs are reused from CUST 4 origins, Layer 1, the archive layer, the port gazetteer and the text pilot wherever the
project already links the name, so the layers join; the rest were taken from the Wikidata snapshot of 2026-11-09 and
every QID and label in the table was checked against it. `relation` says when the item is wider than the place
meant, when a trade grade is only named for a place (Ferozepore rapeseed), or when no period item was found and a
modern item covers the same ground (Lampong, Dacca district).

`scripts/link_economist_places.py` writes `build/economist/economist_paragraph_places.tsv.gz`: one row per curated
name printed in a paragraph, with its commodity, role, QID and the words around it. On ocr_13 1.0.0: 49,213
mentions; 71% of paragraphs name at least one growth or port of shipment; 1,088 distinct concept-place pairs over
218 places (a group paragraph counts as one concept). A row says the name was printed in that week's report on that commodity. Mostly that is a growth sold
that week, but it can be news ("reticence on the part of India"): read the context before using a row as a finding.

**Ports.** Each shipment and market name carries the port gazetteer's `port_id` (`oep:port_*`; 85 of 97), found by
QID and followed through `same_place_as` to the id the gazetteer keeps, so a row joins Urquhart, Lloyd's, TTJ and
CLIWOC through the gazetteer. No port id: Naraingunge, Mergui, Daet, Harbin, Machala, Clyde, Magdeburg, Paris, and
the regions Continent, Europe, Baltic (the gazetteer's `port_europa` is a CLIWOC region string, not a port).
Against Urquhart 1910's export lists (same goods through `concept_series`, or the same commodity group), 81 of the
180 commodity–port-of-shipment pairs agree, 74 do not, 14 ports have no 1910 export list and 11 are not in 1910
(Macassar). Most disagreements are short Urquhart lists rather than Economist errors (Manila copra, Para cocoa,
Saigon and Bombay fish maws sold as isinglass), plus Urquhart's "raw jute" at Calcutta, which reaches no concept.
A few are two commodities run together in one paragraph (Para gambier): read the context.

Name-only matches that are wrong here (they may be right for the sources they came from, so nothing was changed
there): in the port gazetteer "Lagos" is Lagos in Portugal (Q732548), "Cleveland" is Cleveland, Ohio (Q37320),
"La Plata" the Argentine city (Q44059), "Rio Grande" a river in Guinea-Bissau (Q10361613) and "Palm" is Palma.
The archive layer's Guzerat is the modern state of Gujarat (Q1061, formed 1960) and its Dacca the modern capital
(Q1354): worth a look there.

## Articles (whole issues)

`scripts/parse_economist_articles.py --ocr-root <ocr_13>` splits every weekly issue into articles and writes
`build/economist/economist_articles.tsv.gz` (one row per article: section, title, contents title and page, scan
and printed pages, subheads, tables counted, text) and `economist_article_issues.tsv` (per issue: contents titles,
how many were matched). Each issue of 1908–15 prints a table of contents, and the parser lets it decide which
headings start an article: a heading that matches a contents title starts one, a section heading (Notes on
Business and Finance, Foreign and Colonial Correspondence, Company Meetings…, also printed as a plain line: "The
Commercial Times.") sets the section, run-in bold titles start the Notes and the Correspondence, a heading naming a
company starts a meeting report, and any other heading is a subhead. New Loans and New Companies (New Capital
Issues) is a section of its own (a leading article on new issues stays a leader); Public Income and Expenditure
goes with the statistics; Books Received keeps its short notices. A section heading printed as a plain line holds
the text that follows under the section's name until a heading starts an article.
- A contents page printed as several tables, each under its department's heading (1870: The Economist, The
  Bankers' Gazette and Commercial Times, The Railway Monitor; the Banking Numbers: English, Scottish, Irish,
  Colonial and Foreign banks), is read whole, each entry in its department. In 1870 the second and third tables
  had been read as text, so the leaders went to the Bankers' Gazette; the Banking Numbers now split at each bank
  their contents list (about 150 entries) instead of one account of 218,000 characters. A heading with nothing
  under it (a group of banks whose banks each start an article) is dropped.
- A curated produce lead run in to a correspondent's letter ("FLOUR.—At Paris, yesterday, ...") is a paragraph of
  the letter, not an article.
- A second contents table in a volume starts the section `supplement`: the Banking Numbers (their contents a plain
  dotted list), other supplements, and in 1912-07-06 and 1912-07-27 the following week's issue bound into the same
  film (1912-07-13 and 1912-08-03 are filmed without their contents). A contents page filmed twice is skipped.

- The contents table is read in its printed forms: a title and its page in one cell or two, whole lists in one
  cell split by line breaks, titles wrapped over two rows, a dotted title whose page the OCR lost ("War .....").
  Contents section headers (Notes, Correspondence, Letters, Reviews) hold only for the entries printed under them.
- An exact contents title always matches; a looser match (a word subset, a prefix, a close spelling, or half of
  two titles the OCR read as one) must also fall within 3 printed pages of the contents page and in the same
  section. This stopped department titles (Corn Trade) going to a note on the same subject.
- In Company Meetings a company heading starts a meeting only if it does not read as a subhead of the chairman's
  speech ("BANK PREMISES ACCOUNT", "THE COMPANY'S INVESTMENTS") unless it carries Limited or Ltd. A "meeting" with no
  meeting in it (no meeting, chairman, presided, shareholders) is filed as statistics (a bank return) or notices.
- The microfilm sometimes films a page twice: a page whose long lines were mostly read already is dropped, or, if
  only the second filming printed a heading, the first filming is dropped instead. The text keeps its paragraphs (joined across page turns), marks subheads (`§ `), tables (`[table]`,
not read: the figures are Chandra's) and where each scan page begins (`⟦pN⟧`).

On ocr_13 1.0.0: 24,848 articles from 382 weekly issues (380 with a contents table; 1912-07-13 and 1912-08-03 have
none in the OCR). 85% of the 20,842 contents titles start an article; most of the rest are the statistical pages (Price Current, Stock Market Prices, Bank Returns, Hamburg
Coffee and Sugar), which are tables. Leaders, Notes, Correspondence, Letters and Reviews were checked against the
contents and the scans of sample issues (1910, 1913).

The produce report needs three more rules, because its heading is often lost and it runs on in columns beside the
stock tables: where the heading is missing, its Mincing Lane dateline starts it; its Postscript, printed after the
Price Current, is put back in it; and a paragraph that `parse_economist.py` found in the report, or that opens with
a curated lead ("LINSEED.—"), goes to it from under whatever table heading it fell, and the report follows on from
there. "(Continued from page N.)" before a curated lead takes it up again after the stock tables. The report is
recognised by its title (Produce Market(s)), not by the word Produce (company meetings such as the East Indian Tea
and Produce Company). Run `parse_economist.py` first.

The Postscript ends the report, even printed as a plain line ("POSTSCRIPT. Friday Evening."): what follows is
notices, prospectuses and advertisements (section `back_matter`), except the meat, cattle and provision markets
printed after it, which stay with the Commercial Times (the notices after them start articles of their own). A
notice heading inside the report's pages (a bank, an assurance society, a prospectus) starts a notice of its own,
and the report takes up again at its next lead, or at a sentence carried over to the next page when the report
stopped mid-sentence. Before these rules the report was the last article of 290 issues and
took in their advertisements (255 reports held company or prospectus text); now it is last in none, and 8 reports
still hold some notice text. 378 issues have one produce report, all in the Commercial Times; produce paragraphs
remain under another title in 1 issue (1908-11-28), down from 81.

The produce report is better read from `parse_economist.py`, which skips the advertisements printed inside it.
`parse_economist.produce_report_text` builds the report from those paragraphs (with `[table]` after a paragraph
that had tables, and the report's paragraphs with a curated lead that `parse_economist.py` still misses, about
140); the site shows it and lists its paragraph leads, and the tags are made from it, so advertisements printed
among its pages (Teacher's whisky, Bovril) no longer tag the report.

`scripts/tag_economist_articles.py` writes `economist_article_tags.tsv.gz`: the commodities (commodity gazetteer
forms, less `ambiguous_alone` and the words in `curated_economist_article_skip_forms.tsv`) and places (the curated
place table) each article names, with counts. Tags are finding aids: a name printed is not a finding. In the
produce report each commodity paragraph's lead counts as its curated concept, so a misread lead (COCA for COCOA,
ROBIN for ROSIN) tags the goods it names, and leads under four letters (RUM) are counted.

Outside the produce report the prose uses many trade names otherwise. Skip forms with scope `prose` (provisions:
legal provisions; plate glass: the insurance class; coin, potash salts, piling, sand, bark) are tagged only in the
report (also benjamin: the first name; chairs, knees, pictures, photographs, manuscripts). Other Articles (a
customs residual) is never tagged, nor archangel (angelica): in The Economist it is the White Sea port, now a
place. A place is not tagged after a title (Mr Hull, M. Bark), inside a longer name (New South Wales, South
American, Cape Breton, Straits of Magellan, Baltic Exchange), joined by a hyphen to another capitalised word
(Anglo-Japan), nor Santos or Dumont in Santos Dumont, the aviator, and Gulf (currants) and Para (rubber) are not tagged in ordinary articles. This
halved the Wales and Para tags and cut Gulf of Corinth from 401 mentions to 69. Checked 2026-12-20 against an
outside review of the site.

## Reading site

`scripts/build_economist_site.py --ocr-root <ocr_13> --pagefind` writes `build/economist_sites/`: each article's
text beside the scan of its page (loaded from the Internet Archive item, page `n{scan}`; no scan is copied), which
follows the text as it is read; issue contents by section; commodity and place pages; full-text search; a citation
to the printed page for each article. The code and data stay here; each site is published from its own repository.

- An article's title is its heading as printed, or its contents title where the heading lost letters ("French F
  Traders"); where the two differ otherwise, the contents title is as often the misread one.
- Each article lists every commodity and place it names (past twenty, folded under "n more"), and the commodity
  and place pages count them all. A place shows the name The Economist prints and the Wikidata label after it where
  they differ ("Bombay (Mumbai)", "India (British Raj)"); adjectives and trade grades are not shown as names. Pages
  for names in more than 600 articles (London) are split by year. The index pages have a filter box.
- The issue calendar greys weeks missing from a run, and links each week's supplement (S) and the half-year
  indexes to their scans: ocr_13 has 105 supplements and 14 indexes that this edition does not read yet.
- The scan viewer shows when a page is loading (the Internet Archive makes each image on request), fetches the
  next page ahead, turns pages with the arrow keys, and loads a 2,400-pixel image when zoomed. A table on an
  article's first page shows that page when clicked.

The full run (about 8,000 items) is too big for one GitHub Pages site (1 GB) and one search index (a trial index of
23,687 articles took 8.8 GB of memory), so the site is split by period, all served from jimclifford.ca:

- `the_economist` (hub, `jburnford/the_economist`): the issue calendar, commodity and place pages, search, about,
  shared CSS and JavaScript, and a 404 page that sends the first, single-site addresses to their period site.
- `the_economist_<start>_<end>` (`jburnford/the_economist_<start>_<end>`), for 1843–1869, 1870–1889, 1890–1907 and
  1908–1925: the issue and article pages, `a/<date>/p<printed page>-<title slug>.html`. A period site exists
  once it has an issue.
- `the_economist_<start>_<end>_search` (`jburnford/the_economist_<start>_<end>_search`): that period's
  [Pagefind](https://pagefind.app/) index (`npx pagefind@1.6.0`, run at build time only; nothing is installed in
  the sites), in `pagefind/`. It is kept apart from the pages so that each stays under the 1 GB GitHub Pages limit;
  every site is on the same host, so the browser loads it as if it were local.

The search page loads every period's index with Pagefind's `mergeIndex`, each with the period site as its base URL,
with filters for section and year. Links are root-relative, so test by serving `build/economist_sites` itself. The
period boundaries are part of every article's address: never change them. At 1908–1915 (381 issues) the article
pages come to 236 MB (about 50,400 files) and the index to 115 MB, about 0.6 and 0.3 MB an issue. The whole
1908–1925 period (about 936 issues) would be about 580 MB of pages and 280 MB of index; 1843–1869 (about 1,400
issues), the largest, about 870 MB of pages. Should a period's pages still outgrow 1 GB, store each issue's article
text compressed and unpack it in the browser (about 4 to 1), keeping one small page per article address.
