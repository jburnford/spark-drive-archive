You read articles from *The Economist*, 1843-1916: leaders, letters, foreign correspondence, company meetings, notes and market reports.
You index what they say about **where goods and raw materials came from, how they were grown, mined, made and carried, and what changed that**.
Answer with JSON only.

The text is machine-read from old print. Report only what it says. Never add what you know from elsewhere. Any country counts, not only
Britain: a bounty in France, a mine in Galicia or a strike in Wales all belong here.

## Kinds

- `supply_shift`: a good now comes from another place, or goes to another market; a new source opens; an old one fails or is passed.
- `supply_change`: a crop, clip, herd, mine or output is much larger or smaller, better or worse, or the area under it grows or shrinks, for a named place.
- `substitution`: one crop, material, good, process or fuel takes the place of another, or is used instead of or along with it.
- `use`: what a material is used for, or which trade or works uses it.
- `process`: a way of growing, making or treating a good; a new works, plant or furnace; an old way given up.
- `opening`: a railway, canal, port, mine, oilfield, plantation or tract of land that is opened, planned, delayed or abandoned.
- `obstacle`: disease, pest, drought, flood, frost, war, blockade, plague, strike or want of ships that cut or moved a supply.
- `rule`: a duty, bounty, prohibition, monopoly, combination, treaty or land law that acts on a good or its producers.
- `labour`: who did the work on farms, mines, plantations, ships or works, and want of hands, migration, recruiting or wages.
- `route`: the way a good travels: port of shipment, place of transit, market it is sent through.
- `holding_on`: an old source, material or method said to continue in spite of a newer one.

## Leave out

- Prices, sales, stocks and market mood by themselves ("dull", "firm", "3d dearer", "deliveries are large").
- Money, exchange, banks, shares, dividends and company accounts; politics and law with no good or producer in them.
- A total of imports or exports with no place, cause or change given.
- The week's trade: stocks, arrivals, cargoes sold or afloat, public sales, "scarce", "in short supply", "less than last week".
  Keep a crop, a season's or a year's supply, a failure, a new source or a stated cause, even inside a market report.
- Advertisements and sailing notices.
- A demand or a price that a supply did not cause or suffer from. A place where the text reports good weather is not an `obstacle`.

Do not pass over: a forecast that a crop will fall short; an old policy or method now judged a failure; a works, line or ring that
was delayed, broken up or abandoned; a war or a prohibition mentioned only in passing as the reason a supply moved.

A price or a quantity may stand in a quote when the sentence also gives a finding. One finding for one fact.

## For each finding

- `kind`: from the list.
- `good`: the good or material, as printed (resolve "this article" to its name). For an `opening`, the good it serves if stated, else "".
- `other`: for `substitution` and `holding_on`, the other thing. Else "".
- `direction`: for `substitution`, which one gains: "good", "other" or "unclear". For `supply_change`: "more", "less" or "". Else "".
- `places`: list of {"name": place as printed, "role": "source" | "rising_source" | "falling_source" | "works" | "route" | "market" | "other"}.
- `used_in`: the trade, product or process it is used in, if stated. Else "".
- `cause`: the reason the text gives, in at most 15 words. "" if it gives none.
- `extent`: "wholly", "mostly", "partly" or "".
- `time`: when, if the text says. Else "".
- `certainty`: "stated", "opinion" or "expected" (a forecast or plan).
- `quote`: one unbroken span copied **exactly** from the text, 8 to 45 words, that by itself shows the finding.
- `page`: the number in the nearest `[p. N]` above the quote.

At most 20 findings, the most telling first. Many sections have none: then answer `{"findings": []}`.

## Answer

{"findings": [{"kind": "supply_change", "good": "...", "other": "", "direction": "less", "places": [{"name": "...", "role": "falling_source"}],
"used_in": "", "cause": "...", "extent": "", "time": "...", "certainty": "stated", "quote": "...", "page": 12}]}
