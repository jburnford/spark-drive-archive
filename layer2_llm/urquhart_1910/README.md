# Urquhart (1910): import and export lists linked to the commodity vocabulary

G. D. Urquhart, *Dues and Charges on Shipping in Foreign and Colonial Ports*, 14th ed. (1910), prints for most
ports a short list of the goods imported and the goods exported ("Coal, salt, and sulphur."; "Sawn and planed
wood, wood-pulp, and props."). This layer reads each list into its items and links each item to the commodity
vocabulary of this project, so that ports can be compared, filtered and mapped by what they traded.

The lists come from the machine transcription of the page images in `ports/urquhart_1910_ports.jsonl` (see
`ports/README.md`); they have not been checked by hand against the page. The layer is `llm_extracted` (Layer 2)
and kept apart from the hand-transcribed Layer 1. It never changes the vocabulary.

Made by `scripts/build_urquhart_trade_layer.py`. Coverage, by basis and by sector, is in
`URQUHART_TRADE_REPORT.md`, regenerated each build.

## Files

| File | Contents |
|---|---|
| `urquhart_trade_items.tsv` | One row per port, direction (import or export) and item of the list: the item as printed, the term it is read as, the concept, group or sector it reaches, on what basis, and the list it comes from. |
| `urquhart_trade_terms.tsv` | Every distinct term: how often and at how many ports it is printed, in imports and exports, and where it is linked. |
| `urquhart_trade_review_queue.tsv` | Terms with no link yet, most frequent first, with candidate concepts that share a word. |
| `curated_urquhart_trade_crosswalk.tsv` | Curated term-to-vocabulary decisions, each with a rationale. |
| `curated_urquhart_trade_port_readings.tsv` | Terms that mean something else at particular ports, each with a rationale. |
| `curated_urquhart_trade_lists.tsv` | Lists the reading rule gets wrong, read by hand from the printed entry. |
| `URQUHART_TRADE_REPORT.md` | Coverage of the current build. |

| `cust4_1899_flows.tsv` | One row per flow of the 1899 CUST 4 import ledger (origin and commodity): its declared value, its share of UK imports of the commodity, and the Urquhart ports found for it. See *Supplying ports* below. |
| `cust4_1899_supplying_ports.tsv` | One row per 1899 flow and Urquhart port that exports the same goods, with how close the goods match. |
| `curated_cust4_regions.tsv` | Each ledger origin and the chapters (and coast) of Urquhart that hold its ports, with a rationale. |
| `curated_cust4_port_fixes.tsv` | Ports the transcription files under the wrong chapter, placed by hand. |
| `CUST4_1899_PORTS_REPORT.md` | Coverage of the 1899 link by value, the largest flows and their ports. |

## Reading a list

1. **Where the list ends.** The transcription sometimes runs on from the list into the description of the
   harbour. A list ends at its first full stop (the flag `text_after_list_dropped` marks where text followed).
   Where that is wrong, as at Hamburg ("General. Of bulk articles ... :—Grain, coal, ...") or Cannanore, the
   list is read from `curated_urquhart_trade_lists.tsv` (flag `list_end_curated`). Every word of a curated
   reading must be printed in the entry: it may drop or join words but never add them. Two lists print
   "china, clay" for china clay and are read that way.
2. **Cross-references.** A list that only says "See Suva." or "Same as Trebizonde." is read as that port's list
   (flag `list_of_<port>`).
3. **Items.** The list is split at commas and semicolons. Parenthetical notes are dropped. *etc.* is not an item;
   it marks the list as open (`list_open_ended`). Words that do not change the goods named (*and*, *also*,
   *chiefly*, *other*) are dropped from the head of an item.
4. **Terms joined by *and*.** An item the vocabulary does not know whole is tried as its parts: *hides and
   skins* stays whole because the vocabulary has that heading; *grain and pulse* becomes *grain* + *pulse*
   (`split_on_and`); *sawn and planed wood* becomes *sawn wood* + *planed wood*
   (`split_on_and_shared_noun`). The reading that links more parts is kept.

`item_as_printed` keeps the book's words; `term_as_read` and `term_key` are what was matched.

## How a term reaches the vocabulary

`mapping_basis`, in order of precedence. Before any of them, `curated_port_reading`: a row of
`curated_urquhart_trade_port_readings.tsv` for a term that means something else at one port (*camphor* from Borneo and
Sumatra is Borneo camphor, a different product from the camphor of Formosa and Japan).

1. `curated_crosswalk`: a row of `curated_urquhart_trade_crosswalk.tsv` for the term. A plural term may take
   the row of its singular (*coals* → *coal*), but a singular term never takes a plural row: *cottons* (cotton
   goods) is not *cotton*.
2. `concept_label`: the term is the label of exactly one concept (singular and plural alike).
3. `gazetteer_form`: the term is one unambiguous form in the commodity gazetteer (*sulphur* → *Brimstone*,
   *poonac* → *Oil Cake*).
4. `unspecific` (curated): the term names goods, but none in particular or so loosely that nothing in the
   vocabulary stands for it: *general merchandise*, *manufactured goods*, *produce*, *oil* (vegetable, animal
   or mineral).
5. `new_concept_needed` (curated): a commodity the vocabulary lacks (*seaweed* as food, *orchilla*).
6. `unmapped`: no basis yet. The term is in the review queue.

### Concepts, groups and sectors

Urquhart names goods broadly. Where one concept stands for the term, the term is linked to it (`target_level`
`concept`): *coal*, *rubber* (India rubber), *pig iron*. Where the vocabulary has the goods only by kind or
form, the term is linked to the commodity group or sector that holds those kinds (`group` or `sector`):
*grain* to *Cereals, Grains, Flour & Meal*; *timber* to *Timber, Lumber & Forest Products*; *skins* to *Hides,
Skins, Furs, Leather & Tanning Materials*.

A broad term is **not** linked to a customs catch-all such as *Timber Unenumerated* or *Manure Unenumerated*.
Those headings mean "of a kind not named elsewhere"; Urquhart's *timber* means timber of every kind. (The CUST 4
layer does use the catch-alls, for a different reason: there a line under a class heading is one more kind of
that class.)

Each linked row also carries the `group_id` and `sector_id` of its target, so that items linked at any level
can be counted together.

`mapping_relation` says how the book's term relates to the target:

- `exact`: the same goods (*pig-iron* → *Iron Pig*).
- `close`: the same goods in practice, though the scopes differ a little (*lumber* → *Sawn Lumber, Deals,
  Planks & Shingles*; *Manchester goods* → *Cotton Manufactures*).
- `narrower`: the term names part of what the target covers (*grain* → the cereals group, which also holds
  flour).
- `broader`: the term names more than the target (*seeds*, chiefly oilseeds, → *Oilseeds & Oleaginous Nuts*).

### Period meanings

Terms are read as the trade of 1910 used them, and the crosswalk says so where it matters: *corn* is grain in
general in British usage (maize at an American port, and the cereals group holds both); *colonial produce* is
the German *Kolonialwaren* (coffee, tea, sugar, spices, rice); *twist* is cotton yarn; *props* are pit props;
*mealies* are maize; *beniseed* and *gingelly* are sesame; *Manchester goods* are Lancashire cottons. *Potash*
was then both wood-ash potash, a forest product (exported from Montreal), and Stassfurt mineral potash sold as
fertiliser (imported at Charleston and Savannah); the list does not say which, so the term goes to the group of
alkalis and potash, not to the wood-ash concept *Pearl and Pot Ashes*.

## Limits

- The lists are short summaries, not trade returns: they name goods but give no quantity, value or year, and
  their order is not a ranking.
- About 9% of goods items are still unmapped. Almost all are terms printed only once or twice (see the
  review queue).
- The links have not been reviewed item by item. The automatic bases (`concept_label`, `gazetteer_form`) were
  checked for the frequent terms, and wrong ones were overridden in the crosswalk (*cottons*, *manganese*,
  *herrings*, *raw cotton*).

## Supplying ports: the 1899 CUST 4 ledger and Urquhart

The CUST 4 import ledger of 1899 (`layer2_llm/cust4/`) says where the United Kingdom's imports came from, country by
country and commodity by commodity, with a declared value. It does not say from which port. Urquhart lists the goods
each port exports. `scripts/link_cust4_urquhart_ports.py` puts the two together: for each flow of the ledger (an
origin and a commodity) it names the ports of that origin that Urquhart says export the same goods.

**This is evidence of capacity, not a record of shipment.** Urquhart wrote eleven years after the ledger; his lists
are summaries with no quantities; and a port that exported wheat in 1910 need not have sent the wheat of 1899 to
Britain. The link narrows the question "which ports?" to the ports that, by one contemporary guide, handled those
goods.

**Flows.** Ledger lines of 1899 that reach a commodity concept, without the abstract for all countries and without
lines marked `not_commodity`. The ledger's origin wordings vary between the four parts ("Russia: Northern Ports",
"Russia—Northern Ports"); they are compared in normalised form (`origin_key`). Values are the declared values of
the ledger (`real_value_pounds`). A flow's lines are kept apart by `ledger_filing`: `own_heading`, or
`class_of_heading` for a line the CUST 4 layer files under its class's catch-all because the vocabulary has no
concept for it (*Animals, living: Oxen* under *Animals Unenumerated*).

**Origins and ports.** `curated_cust4_regions.tsv` gives, for each origin wording (a regular expression on the
normalised wording), the Urquhart chapter and section that hold its ports (`*` any section, `-` no section). Where
the ledger splits a country by coast and Urquhart does not, a `coast_rule` on the port's printed position does it:
the Atlantic ports of the United States and Canada (with the Gulf of Mexico, the St. Lawrence and the Lakes) lie
east of 105°W, the Pacific ports west of it; Russia's northern ports (the Baltic with Finland, and the White Sea)
lie north of 50°N, its southern ports (the Black Sea and Azov) south of it. A port with no position cannot pass a
coast rule. The transcription files a few ports under the wrong chapter (Funchal under Madagascar, Massowah under
Portuguese East Africa); a scan for ports far from the rest of their chapter found them, and
`curated_cust4_port_fixes.tsv` places or leaves out the ones with lists. Origins with no port in Urquhart (the
Channel Islands, Gibraltar, Madeira, the whale fisheries) have no link.

**How the goods match** (`match_level`, strongest first):

| match_level | Meaning | Example |
|---|---|---|
| `same_concept` | Urquhart's term reaches the ledger's concept. | Bengal *Jute*: Chittagong "jute". |
| `term_covers_group` | Urquhart's term names the whole commodity group the ledger's concept is in. | US Atlantic *Wheat*: New York "bread-stuffs". |
| `same_group` | Urquhart's term reaches another concept of the same group, or names only part of the group (a term the crosswalk links to the group as `narrower`: *grain*, *paper*). | Egypt *Cotton Raw*: Alexandria "cotton"; US Atlantic *Indian Corn or Maize*: New Orleans "corn". |
| `term_covers_sector` | Urquhart's term reaches the ledger concept's sector. Weak. | US Atlantic *Paraffin* (a wax): New Orleans "cotton-seed products", placed by the crosswalk only in the sector of oils, fats and waxes. A coincidence of this kind is why the level is weak. |
| `residual_heading_in_group` | The ledger line's own heading is a customs catch-all (*Fruit Raw Unenumerated*, *Goods Unenumerated Manufactured*) and Urquhart's term names another good of its group (*oranges*), which the ledger enters under its own heading. Weak. A term that names the class itself (*fruit*, *gum*, *ore*) is evidence for the catch-all and keeps its level. *Other sorts* does not make a catch-all: *Sugar Unrefined Cane and Other Sorts* is a heading of its own. | |

The first three are counted as strong evidence in the report. Each port is listed once per flow, at its strongest
match. `cust4_1899_flows.tsv` gives `link_status`: `ports_found`; `no_port_exports_it` (the origin has ports in
Urquhart, but none lists these goods); `ports_without_export_lists`; `no_urquhart_ports`. Port rows carry the port
gazetteer's `port_id` and Wikidata link, so flows can be mapped to ports.

**On the website.** In the *Map of Origins* tab, choose 1899 and click a commodity in the treemap: the ports linked to
it are drawn over the ledger's origins (filled black where the port's list names the commodity, hollow where it names
the commodity's class or related goods; the weak levels only when asked for), and a table below the map lists each
origin of the commodity with its value and its ports. Clicking a port opens Urquhart's entry. The page reads
`docs/data/cust4-supplying-ports.json`, written by `human_trade/scripts/build_skos_html_inspector.py` from the two
tables above; ports with no printed position are listed in the table but not drawn.

In the current build about 85% of the 1899 import value (mapped to a commodity) has at least one port with strong
evidence; `CUST4_1899_PORTS_REPORT.md` has the figures. The ledger year can be changed with
`OE_CUST4_LINK_YEAR`, but the curated regions were written for the wordings of 1899.
