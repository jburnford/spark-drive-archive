# Global Ghost Acres — guide for agents

Read this before research or code in this repository. `README.md` describes what is published;
this file says how to work. (The `CLAUDE.md` one directory up describes the user's other projects:
SaskGraphRAG, OLMoCR, the Atlantic World graph. None of it applies here.)

## The question

How did each part of the British world get past the ecological limits it could not meet at home
(climate, disease, food, soil, energy, labour)? Britain's ghost acres had ghost acres of their own.
Every layer here exists to map **where the inputs of production came from, and how that changed**.

- **Map production, not markets.** Trace a commodity's inputs to the places that grew, mined or
  shipped them. Leave export markets out unless asked. Don't estimate acreage or yields: the user
  wants mapping and understanding, not an economic historian's estimate.
- **Findings come from joining sources.** No single source answers a question. A commodity
  question is not answered until every layer below has been checked (see *Commodity-chain
  recipe*). The `CUST 4` ledgers are the easiest layer to query and the most tempting to stop at.
  Don't stop there.
- **Training proposes, sources decide.** A model may suggest a link; nothing becomes a finding
  without a dated primary-source passage, cited by volume and page or entry.
- **Places as they were.** Link places to the polity of their year, not the modern state
  (Ceylon is British Ceylon, Q918153, not Sri Lanka). Reuse the QID Layer 1 or the empire-evolution
  tables already use before searching. Never take an identifier from memory.

## Layers and how they join

Three keys join everything: a commodity **concept** (`htc:NNNN`, `htc:led_*`, `htc:doc_*`,
`htc:jnl_*`), a **place** (Wikidata QID as it was, or a minted id; ports also have `oep:port_*`),
and a **year** (of the trade, or of the printing).

| Layer | What it says | Where | Keys |
|---|---|---|---|
| Vocabulary | 2,066 customs concepts + ledger, document and journal tiers; groups, sectors | `human_trade/layer1_human/grounding/commodities_concepts.jsonl`, `*_attested_concepts.jsonl` | concept |
| Concept series | which concepts are the same goods, or include each other | `scripts/concept_series.py` (from `curated_concept_relations.tsv`) | concept |
| Commodity gazetteer | 3,990 printed forms → concept, for text mining | `.../grounding/commodity_gazetteer.tsv` | form → concept |
| End-use network | which commodities each of 18 industries used or (role `product`) made, with quotes | `.../grounding/end_use_network_links.tsv` | industry, concept |
| Layer 1 (hand-transcribed) | British, Canadian and other trade tables | `human_trade/layer1_human/human_trade_observations.tsv.gz` | concept, place, year |
| CUST 4 ledgers | UK imports by commodity and origin, 1809–1899 (machine-read) | `layer2_llm/cust4/cust4_observations.tsv.gz`; origins → places in `cust4_origins.tsv` | concept, origin, year |
| Urquhart, *Dues and Charges on Shipping* | each port's printed import and export lists, 1869, 1875, 1892, 1910 | items linked to concepts in `layer2_llm/urquhart_1910/urquhart_trade_items.tsv` (1910) and `urquhart_{year}_trade_items.tsv` (1869, 1875, 1892); earlier editions linked to 1910 ports in `ports/urquhart_{year}_links.tsv` | port, concept, edition |
| Port gazetteer | one entity per port across TTJ, CLIWOC, Lloyd's, Urquhart, enslaved.org | `ports/port_gazetteer.tsv`, `port_name_variants.tsv` | port, QID |
| Text claims (first pass) | Qwen-read claims from period books: produced_in, exported_from, shipped_via… with verbatim quotes | `reviews/2026-12-11/text_pilot/runs/*/claims.jsonl`, `increments/*/claims.jsonl` (untracked); place decisions in `curated_calico_text_place_links.tsv`; printing year of each volume in `layer2_llm/text/text_volumes.tsv` | printed commodity, printed place, volume year |
| Raw OCR | the full text the claims came from; always grep it before trusting a claim's absence | spark: `/mnt/data/jic823/trade_sources/_ocr_chandra2/` | volume, page |
| *Economist* events and leads | dated events in trades and supplies, with quotes: 1,513 checked events; leads from a local model, unread | `layer2_llm/economist/economist_events*.tsv`, `economist_leads*.tsv.gz` | concept or substance, place, year |
| Archive pages | counts of pages naming a commodity and place in archival collections | `layer2_llm/archive/` | concept, place, year |
| *The Economist* | weekly London market reports, 1843–93 and 1908–15 (growing): goods by origin and year; prices quoted in prose (trial); pages holding price tables | `layer2_llm/economist/` | concept, place, port, year |
| *Tropical Agriculturist* | fertilisers named by year; Ceylon fertiliser imports | `layer2_llm/ta/` | concept, year |
| *Timber Trades Journal* | timber shipments between ports, 1874–1900 (counts, not quantities) | `layer2_llm/ttj/` | port, concept, year |
| Lloyd's Register | ship entities across 81 volumes, 1830-1900 | own repo [jburnford/lloyds_register](https://github.com/jburnford/lloyds_register) (code + derived tables); `lloyds_ships/` here is a frozen copy | ship, port |

Text claims are finding aids, not findings: check each one you use against its quote and page. Anything a model read in a first pass
(Qwen) is an index only (user, 2026-12-30): it carries the label `IndexEntry` in the graph and never supports a finding by itself.
The Economist's weekly reports (`MarketReport`) are parsed by rule, not by a model; the graph takes only rows with two or more issues in the year.

## The working graph (start here for any cross-layer question)

A Neo4j database on spark joins the layers: commodities and their series, the 18 industries and their
inputs, CUST 4 flows (value by commodity, origin and year), Urquhart listings (port, item, edition) and
text claims (with quote, page and printing year), all tied to places and sources.

- **Query:** `bash scripts/cypher.sh 'MATCH … RETURN …;'` or `bash scripts/cypher.sh < file.cypher`
  (runs `cypher-shell` on spark over ssh; read-only use).
- **Commodity chain in one call:** `bash scripts/cypher.sh < scripts/queries/commodity_chain.cypher`,
  after setting `$industry` (an exact `Industry.label`) and `$years` at the top. It returns the
  inputs with their evidence, CUST 4 value by origin, Urquhart ports by edition (new or dropped by
  1892), and text claims by place and period. Every row says how it reached the input (`how`):
  the input itself, the same goods, a narrower kind, a joint heading that includes it, or another good
  printed with it under a joint heading (Madder Root for Madder). Read the last two before adding them up.
- **From a works to its inputs:** `bash scripts/cypher.sh < scripts/queries/works_chain.cypher`, after setting
  `$works` (an OS record id from `industry_sites/london/`, e.g. `os1893_0565`) and `$years`. It goes from the works
  to the Cd. 6320 trades it may belong to, their processes, the materials they took (with source and quote), the
  customs headings those map to, and CUST 4, Urquhart and text claims for the headings. It shows what works of that
  kind could have used, never what the works bought; read `trade_relation`, `counts` and `heading_relation` on
  each row.
- **Rebuild** (after any table changes): `python3 scripts/build_graph.py && bash scripts/load_graph_spark.sh`
  (about a minute). The graph is never edited by hand: fix the curated tables, then rebuild.
- **Model:** `(Flow|Listing|Claim)-[:OF]->(Commodity)`, `(Flow)-[:FROM]->(Place)`,
  `(Listing)-[:AT]->(Port)-[:IS_PLACE]->(Place)`, `(Claim)-[:NAMES_PLACE]->(Place)`,
  `(Flow|Listing|Claim)-[:IN]->(Source)`, `(Commodity)-[:USED_IN]->(Industry)` (inputs),
  `(Commodity)-[:PRODUCT_OF]->(Industry)` (goods the industry makes, such as quinine; never counted as inputs),
  `(Commodity)-[:SAME_GOODS_AS|INCLUDES]-(Commodity)`, `(Commodity)-[:FORM_OF]->(Substance)`,
  `(Claim)-[:OF_SUBSTANCE]->(Substance)`. `(Change)-[:FELT_AT|OLDER_SOURCE|NEWER_SOURCE]->(Place)` joins a dated change to where it
  was felt and where the goods came from before and after. Details in `scripts/build_graph.py`.
  Slice 2 (`scripts/graph_slice2.py`, read its docstring before using a path):
  `(Works)-[:CLASSED_AS]->(MapIndustry)-[:MAY_BE_TRADE]->(Trade)<-[:IN_TRADE]-(Process)-[:TAKES|YIELDS]->(Material)-[:MAPS_TO]->(Commodity)`,
  `(Firm)-[:NAMED_AT]->(Works)`, `(MapIndustry)-[:WITHIN]->(Industry)`, `(TtjRoute)-[:FROM_PORT|TO_PORT]->(Port)`,
  `(TtjCargo)-[:AT]->(Port)`, `(TtjCargo|ArchivePages|TaMentions|CeylonImport)-[:OF]->(Commodity)`,
  `(ArchivePages)-[:NAMES_PLACE]->(Place)`. `MAY_BE_TRADE` comes from
  `industry_sites/london/curated_draft_industry_v5_trades.tsv` (all rows `proposed` until reviewed). TAKES and
  YIELDS carry `counts` (false for foreign, carried-over or former practice) and `why_not`. A TtjRoute and a
  TtjCargo that share a port and year are not a shipment. `(MarketReport)-[:OF]->(Commodity)`,
  `(MarketReport)-[:NAMES_PLACE]->(Place)`: in how many of that year's *Economist* market reports a place was printed with a commodity
  (`issues` of `issues_read`; `issues_produce` leaves out the Commercial Epitome of 1849-1878, so compare years on that). It is evidence that London knew the origin, not a quantity; the paper added and dropped lines, so
  silence is not a fall in trade.
- **Events and leads from *The Economist*** (`scripts/graph_events.py`): `(Event)-[:ABOUT {side, relation}]->(Commodity|Substance)`,
  `(Event)-[:AT_PLACE {role}]->(Place)`, `(Event)-[:BEARS_ON]->(Change)`, `(Event)-[:IN]->(Source)`; a lead has the same ties under its own names,
  `LEAD_ABOUT`, `LEAD_AT`, `LEAD_IN`. Read the next section before using either.
- **What the graph was built from:** `MATCH (g:GraphMeta) RETURN g;` gives the commit, branch, whether files were
  uncommitted, the build time and the ledger years. Compare it with your checkout before calling a value missing:
  an old checkout shows less than the graph.
- **Quantities:** `Flow.quantity` is in `Flow.quantity_unit` (weights in lb: 112 to the cwt); `Flow.unit_value` is pounds
  sterling per that unit. Both are empty when any line lacks a figure or the lines mix measures (`unit_mixed`).
  A sum of `quantity` is comparable with a sum of `value` only over Flows that have both. Early ledgers carry official
  values, fixed rates that do not follow the market, so their unit value is not a price.
- **One line, one figure:** ledgers of 1809–1827 print London, Out Ports, England, Scotland and Great Britain side by side.
  `ledger_line()` in `scripts/build_graph.py` takes the widest total; never sum every `destination` row.
- **Colonies in Urquhart:** `Listing.country` is the chapter as printed (Banjarmasin under Holland);
  `Listing.country_1910` is the 1910 edition's chapter for the same port.
- **Withheld values:** a commodity-year whose CUST 4 value is known to be short (a value the OCR could not
  read, or an error found by hand in `curated_cust4_withheld.tsv`) is listed in `cust4_values_withheld.tsv`,
  flagged `value_withheld` / `year_withheld` on its ledger lines and `withheld` on its Flows. Leave it out of
  charts, maps and sums; the chain query returns its value as null.
- **Limits:** a claim reaches a commodity only through a gazetteer form that names one concept, or a
  substance group when the form names several concepts of one group or the printed word is the group's
  own name ("rubber", "tin"; broad groups such as *wood* or *seed* excluded). Names that reach none are listed in `build/graph/claim_commodities_unlinked.tsv`, so absence in the graph is
  not absence in the sources: grep the raw OCR. Urquhart's broad terms (*gum*, *grain*) reach a
  commodity group, not a concept (`Listing.target_level`).

## Leads are not facts

*The Economist* is in the graph in two tiers. They are kept apart on purpose.

- **`Event`** (`review_status` `checked_two_readers`): drafted from the passage by one reader and tested against it by another. Both read the OCR text,
  not the page image. Use it as a dated passage, cite the issue and page, and open `page_url` before printing a figure from it.
- **`Lead`** (`review_status` `qwen_lead_unread`): written by a local model and read by nobody. The quote is in the text word for word; everything
  else (what replaced what, where, when, why) is the model's reading and is sometimes wrong.
  Of 40 leads of batch 4 read against their passages, about 37 say what the passage says and 9 or 10 are not worth reading. Leads the builder marks
  `set_aside` (forecasts, opinion, one season's crop with no cause) stay in the table and are not in the graph.

When you meet a lead:

1. Treat it as a pointer to a passage. **Read the quote, then the passage around it** (`page_url`, or the OCR volume `volume_id` on spark), before you say
   anything that rests on it.
2. Never report a lead as a finding, never put one in a table, map, caption or page text, and never count leads as if they were events. "Forty leads mention jute"
   is a fact about the model, not about jute.
3. Look first at `doubts` (words the model used that are not in the passage) and at `status` and `certainty`: a prospectus, a forecast and a fact read alike.
4. If the passage bears it out, say so in your answer with the issue and page, and offer to promote it: write it as an event, have a second reader test it,
   and rebuild. Do not edit the graph, and do not change a lead's `review_status` without that second reading.
5. Silence proves nothing: the model misses events, and only some issues have been read.

## Commodity-chain recipe

For "follow the production of X between years A and B" (steps 1–5 are the first four tables of
`commodity_chain.cypher`, and the fifth is *The Economist*; then read the sources behind them):

1. **Inputs.** End-use network for X's industry (`industry_label`), each with its quote. Add inputs
   the sources name that the network lacks, with a dated quote.
2. **Series.** For each input, `concept_series.series()` and `includes()`, so that renamed or
   combined ledger headings (Tallow / Tallow and Stearine) are not missed.
3. **CUST 4.** Value by origin in A and B, with origins placed as they were.
4. **Ports.** Urquhart export lists in the nearest editions (1869/1875 for the 1870s, 1892 for the
   1890s, 1910): which ports shipped the input, and which were dropped or new between editions.
5. **Text claims.** produced_in / exported_from / shipped_via for the input, dated by printing; place
   names grounded as above. Then grep the raw OCR for what the claims missed.
6. **Other layers** where they apply: archive page counts, *TA*, *TTJ*, Layer 1 colonial tables.
7. **Explain the change** with dated quotes (e.g. Thorpe 1890 on alizarin replacing madder).

Report what each layer added. If the answer rests on CUST 4 alone, it is not done.

## Working rules

- **Shared checkout.** Several sessions use this checkout and the spark trial copy. Work in your own
  worktree (`/home/jic823/oe-worktrees/<name>`), never revert files another session changed, and
  commit or push only when the user asks.
- **Curated tables, not hand patches.** Fixes go into `curated_*.tsv` with a rationale, and builders
  regenerate outputs. `scripts/build_all.sh` rebuilds everything (on spark, where the raw sources
  are); `python scripts/verify.py` must pass before merging.
- **Wikidata.** Ground with the local snapshot on spark
  (`/mnt/data/jic823/wikidata/20261109/slim/`, duckdb via `/mnt/data/jic823/wikidata/venv/bin/python`)
  plus a context check, or with the wd-mcp vector search for a handful of names. Never use the
  `wbsearchentities` REST API. Bulk wd-mcp calls are refused (HTTP 429).
- **Identifiers are permanent.** IRIs live under `https://jimclifford.ca/spark-drive-archive/`; the
  repository name is part of them. Don't rename the repository or move the namespace.
- **Rights.** Raw scans, vendor corpora and private transcriptions never enter the repository
  (`SOURCES.md`). Archive layers publish counts only.
- **Python packages.** Ask the user to run `pip install` themselves.

## Machines

- **spark** (`ssh spark`): raw sources, OCR, Wikidata snapshot, builds, Docker. `/mnt/data/jic823/`.
- **Nibi, Trillium, Narval** (Alliance clusters): GPU OCR (Chandra 2) and Qwen extraction.
- **plato**: rsync from spark into `/project/clifford` (home quota 300 GB).
