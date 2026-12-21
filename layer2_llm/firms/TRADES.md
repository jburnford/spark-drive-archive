# Partnership trades mapped to v5 and to commodities

Step 5 of `PLAN.md` (trades). `scripts/firms_trade_headings.py` splits each notice's printed trade into single
headings and joins them to:
- the v5 industry ontology (`industry_ontology/curated/`): processes, trades and materials;
- the commodity vocabulary (`htc:` concepts and substance groups), which is also the working graph's key.

## Headings

A printed trade is split at commas and "and", and words that share an agent noun get it:
- "Nail, Chain, and Rivet Manufacturers" → nail manufacturer | chain manufacturer | rivet manufacturer;
- "Wine and Spirit Merchants" → wine merchant | spirit merchant;
- "Tailors and Drapers" → tailor | draper;
- "Cotton Spinners and Manufacturers" → cotton spinner | cotton manufacturer.

The 237,229 notices with a trade give 406,514 headings, 25,571 of them different. The 1,000 commonest headings, each
in 36 notices or more, cover 84% of all headings, and 90% of notices have at least one of them. They are in
`build/firms/trade_headings.tsv`, each with its counts, years and an example as printed.

## The mapping (`curated_trade_v5.tsv`)

One row per heading for the top 1,000:

| Column | What it holds |
|---|---|
| activity | **make** (makes, grows, extracts or processes goods), **deal** (wholesale in named goods), **retail** (a shop), **service** (professions, finance, agency, transport, drink), **unclear** (merchant, manufacturer, fragments) |
| process_id | the v5 process(es) the heading names; empty when none fits |
| trade_id | a v5 trade, when no process fits but a trade does ("engineer") |
| material_id | the v5 material(s) the heading names |
| match | same / part / broader / related, as in `curated_v5_census_headings.tsv` (headings name workers, processes name work) |
| commodity_id | an override of the commodity rule below: a concept or substance id, or "-" for none |
| note, basis, checked_on | why, and who decided it |

**How it was made**
- Two readers (Sonnet) mapped 500 headings each from the v5 process, trade and material lists, told to leave a field
  empty rather than force a fit. A script checked every id against v5.
- Claude checked the 130 commonest headings. They cover 57% of all headings.
  - Fixed: plumber was mapped to sanitary appliance making, and is now building.
  - Fixed: baker is now make.
  - Fixed: clothier is now unclear, since it means a West Riding cloth maker or a London clothes seller.
- **Fable checked a random 120 of the rest: 108 ok, 2 fixes, 10 doubts.**
  - The fixes: wine agent is now service; pattern card maker is now stationery making.
  - Chair maker's match, a doubt, was changed to part.
  - The other doubts are kept, with the reason in the note: shuttle maker, top maker, plater, bag manufacturer and others.
- The `basis` column says which check each row had. 748 rows were read by one reader only.

**Commodities, by rule**
- The goods words of a heading ("tea" in tea dealer) are looked up in `commodity_gazetteer.tsv`. A form that names
  one concept gives that concept.
- Failing that, the heading reaches a substance group, as the working graph does for text claims: silk, glass, paper,
  lead, lace. Broad groups such as wood and seed are excluded.
- "Corn" is curated to the cereal group, since in British usage it means grain in general.
- Timber merchant reaches nothing, because the vocabulary splits timber into hewn and sawn groups.

## Result

| | All notices | London |
|---|---|---|
| Notices with a trade | 237,229 | 55,697 |
| with a mapped heading | 90% | 88% |
| with a v5 process | 39% | 26% |
| with a commodity | 24% | 20% |

London notices by activity (a notice can have several): make 14,920; service 13,709; deal 11,570; retail 8,559;
unclear 8,077.

**Commonest v5 processes in London notices:**
- building (1,665), tailoring (1,212), letterpress printing (991), dressmaking (712);
- jewellery (660), millinery (552), boots and shoes (429), upholstery (415);
- silversmithing (391), cabinet making (387), brewing (339).

**Commonest commodities in London notices:**
- wine (2,026), tea (1,184), spirits (1,004), coal (796), provisions (541);
- corn (520), silk (385), leather (345), iron (296).

`build/firms/notice_trades.tsv.gz` has one row per notice and heading with all the mapped fields.

## Limits

- **London is mostly dealing, service and finishing trades**, which is what the 1907 Census of Production leaves
  out. So only a quarter of London notices reach a v5 process. Dealers reach a commodity instead, and services
  reach nothing.
- **The 24,571 rarer headings are not mapped** (16% of headings). Many are spelling variants or split artefacts of
  the mapped ones.
- **Several v5 gaps show up:**
  - no process for farming or market gardening;
  - no process for the trades of the wholesale grocer or provision merchant;
  - no material for wine, tea or corn (v5 materials are industrial inputs). The commodity link carries those.
- **The mapping is by heading, not by notice.** A "dyer" in Bradford and a "dyer" (garment cleaner) in London get the
  same process. Notices whose sense depends on the town (clothier, manufacturer) are marked unclear.
