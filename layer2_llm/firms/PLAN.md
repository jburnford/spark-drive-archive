# Plan: a firm table mined from the Economist and the London Gazette

Draft, 21 December 2026. Nothing here is built yet. Decisions for Jim are listed at the end.

## Why firms, and why not tag from the London works list

A firm is where inputs were used: it ties a trade (the industry ontology) to a place and a date. Firms that
appear together in the sources (one firm in two trades, partners shared between firms) are evidence for the
industry network.

The 207 firms in `industry_sites/london/curated_os_works_firms.tsv` are a seed, not a list to tag against. A test
on 28,404 Economist articles (21 December 2026) matched only 34 of those firms. Many of the matches were a
different firm with the same name:

- "Price & Co." finds Sir Charles Price and Co., a bank.
- "Hoare & Co." finds John Hoare and Co., wool brokers, not the brewery.
- "Perry & Co." finds a seller of patent medicines.
- "Gas Light and Coke Company" finds the Cleveland company of that name.

A firm's name alone does not identify it. The table has to be built from notices that print a name *with* a
place and a trade. The London works firms are then linked into it in the same way.

## Sources

| Source | What it prints | Years | Size | How to read it |
|---|---|---|---|---|
| *Economist*, "THE GAZETTE" section | The week's Gazette digest: partnerships dissolved, bankrupts, bankruptcies annulled, dividends, certificates. Entries such as "Gadd and Huskinson, Nottingham, lace manufacturers" | 1843–(1860s), and growing as the Colab run goes on | 87 sections, 2.4M characters so far | Rules: entries are separated by dashes and their fields by commas |
| *Economist*, company articles | Company meetings (the title is the company), "Railway and Share Market", "New Capital Issues" (418 articles), "Company Reports" | 1843–46 and 1908–15 | about 4,600 articles | Titles by rule; the text by Qwen |
| *London Gazette* (ocr_11) | Already split into 5.06M notices of 46 types (`The_London_Gazette/kg/step0`). It has about 340k partnership dissolutions (partners, trade, premises, firm name), about 540k company notices (company, registered office, liquidator) and about 1.8M bankruptcy notices (debtor, address, occupation) | 1665–1960 | about 2.7M notices in these three families | Rules for the formulaic notices; Qwen for the rest |
| PO London Directory 1895, Kelly's directories | Firm, address and trade (`scripts/parse_po_directory_trades.py`, `parse_kelly_directory.py`) | 1895 and others | already parsed | Existing parsers |
| London OS works firms | 207 firms with Grace's Guide pages and some QIDs | 1865, 1893 | 275 rows | Link them in at the end |

The Gazette's segmenting has been checked: notices are almost never merged (98%), but only 74% have every boundary
right and 66–73% have the right type (`STEP0_REPORT.md`). Records parsed from it have to be checked against these
error rates.

**A free OCR check.** The Economist's digest and the Gazette print the same notices in the same week. Two separate
OCRs of one text show where each misread names, places and trades. This check comes first.

## Records

A **firm attestation** is one printed passage naming a firm:

- source, issue, date, printed page, a verbatim passage;
- the printed firm name, its partners (as printed), the place (street and town as printed) and the trade (as printed);
- the event: partnership dissolved, bankrupt, dividend, wound up, meeting held, shares issued, or simply listed
  (in a directory).

A **firm** is a cluster of attestations judged to be one business. It has:

- a minted id under `https://jimclifford.ca/spark-drive-archive/`;
- the forms of its name, its partners over time and its addresses;
- its trades, linked to the v5 industry concepts;
- the years in which it is attested;
- a QID and a Grace's Guide page where they exist (link out to Grace's; never copy from it).

Places are linked as they were at the time, reusing the place links Layer 1 and the Economist already use. Partners are
people. Whether to build person records here or in The_London_Gazette repository is an open decision.

Before choosing a class for firms, check how the published model in `docs/` (SKOS + E55, EndUseAssertion,
productionRole) can be extended. Don't invent a new model.

## Identity: when two attestations are the same firm

This is the hard part, and the step where the London works test went wrong. The rules, to be tested on the pilot:

1. Same name **and** same town **and** (same street or same trade or a shared partner): the same firm.
2. Same name and same town, but a different trade and no shared partner: keep them separate and queue them for review.
3. Same name in a different town: separate firms.
4. A dissolution ("as far as regards S. Broom") keeps the firm and ends one partner. A new style of name with the same
   partners and premises is the same firm, recorded with its change of name.
5. A bare name with no place or trade (most mentions in ordinary articles): never linked by rule. It is found only
   by a reader who has the article in front of them.

Merges and splits go into `curated_firm_links.tsv` with a rationale. Fable gives an independent second opinion on the
rules and on a sample before they are applied to everything.

## Status (21 December 2026)

- **Pilot done:** `PILOT_1843_1846.md`.
- **Step 2, the Gazette partnership parser for 1789–1914, done:** `PARTNERSHIPS.md`. It gives 267,260 records, 62,835
  of them in London.
- **Step 4, identity, first pass done:** `LINKING.md`. 254,221 firms; 9,203 with two or more notices (4,558 in
  London). Blind check: about 90% of links are the same firm, 4% wrong.
- **Step 5, trades, first pass done:** `TRADES.md`. The 1,000 commonest trade headings are mapped to v5
  processes and to commodities; 90% of notices have a mapped heading, 39% reach a v5 process.

## Steps

1. **Pilot, 1843–1846 (where the Economist's digest exists).**
   - Parse the Economist's partnership and bankruptcy lists into attestations by rule.
   - Find the matching London Gazette notices for the same weeks.
   - Measure how often the two agree on names, places and trades, and what kinds of OCR errors each has.
   - Hand-check 100 entries.
2. **Gazette firms, 1843–1915.**
   - Parse partnership dissolutions and company notices from the segmented notices.
   - This code belongs in The_London_Gazette repository, whose `KG_PLAN.md` already lists "firm lifecycles"; the table
     here reads its records.
   - Formulaic notices are parsed by rule. Free-text notices go to Qwen on the clusters, with Claude reviewing a sample.
3. **Economist company articles, 1908–1915 and the 1840s.**
   - Take company names from the titles of company meetings and from new capital issues.
   - Firm and company names in the text of those articles are read by Qwen.
4. **Identity.** Cluster the attestations into firms with the rules above. Review the queue.
5. **Trades and places.**
   - Link the printed trades to the v5 industry concepts, using the census occupation headings already mined.
   - Link places as they were at the time.
6. **Link the seed lists.** Link the London works firms and the PO 1895 directory by name, address and trade, never
   by name alone.
7. **Site.**
   - Economist articles get firm tags only for firms resolved in steps 1–4.
   - Each firm gets a page listing its attestations, each with its passage and a link to the scan.

Each step reports how many attestations it added and how many were checked by hand.

**Where the work runs.**
- **spark:** the rule parsers (the Economist's digest, the formulaic Gazette notices), the identity rules and the
  builds. The OCR of both sources is already there.
- **Nibi** (`ssh nibi`): the Qwen 4 reading passes (free-text company notices, meetings, new issues), in shards as
  in the text-mining pilot.
- **Claude:** reviews a sample of each Qwen pass before it is used.

## Not in scope

- Counting bankruptcies or partnerships as economic estimates. The table maps who made what, and where, not the
  business cycle.
- Copying text from Grace's Guide (link to its pages only).
- Rebuilding the census or directory counts.

## Decisions for Jim

Settled 21 December 2026:
- **Scope:** London to start. The pilot parses every entry in the digest but matches and reports only London ones.
- **Where it lives:** here, in `layer2_llm/firms/` (code in `scripts/`). Gazette notices are read from ocr_11, and
  The_London_Gazette's segmenter is reused.
- **Years:** the long nineteenth century, about 1789–1914, not only the Economist's span. The pilot stays on
  1843–46.
- **People:** a person table beside the firm table. Each partner and bankrupt is recorded with name, place, trade and
  dates as printed. A person is grounded to Wikidata (the local snapshot on spark, plus a context check) only where
  dates, place and trade all fit. Everyone else stays ungrounded, which will be most of them.

Earlier draft questions, for the record:

1. **Scope.** London only, or the whole of Britain? The Gazette covers the whole country, and the industry
   ontology has already gone national.
2. **Years.** Only the Economist's span (1843–1915), or the Gazette's wider run? Its partnership notices begin in
   about 1780.
3. **Where it lives.**
   - Gazette parsing in The_London_Gazette repository, and the firm table here?
   - Or the firm table as a repository of its own, like `lloyds_register`?
4. **People.** Keep partners as name strings for now, or build person records? Building them would connect with
   the Gazette's people and the imperial careers graph.
