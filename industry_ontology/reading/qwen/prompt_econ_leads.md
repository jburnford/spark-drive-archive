You read *The Economist*, 1843-1916, and write records of **where goods and raw materials came from, how they were grown, mined, made and carried, and
what changed that**. Any country counts. Answer with JSON only.

The text is machine-read from old print. Report only what it says, never what you know. A wrong record is worse than a missing one.

## Is there an event?

Write a record only if a historian of that good, mine, crop or trade would still note it ten years later. Leave out:
- The week's trade: prices, sales, stocks, arrivals, cargoes, freights, orders, "in demand", "scarce", "supplies of A kept B from rising".
- One week's, month's or year's import or export figures, unless the writer says a source or use has moved, or gives a cause such as a failed crop.
- One market day or fair ("few Welsh cattle were offered"), mills on short time, stocks run down, orders coming in, exports up or down with no reason given.
- Coin, bullion, currency, banks, shares, dividends, company accounts. (Mined gold and silver count.)
- Weather or a crop that "looks well", with no harm stated, or is only feared for. Strikes that name no cut in supply. Railways, cables or steamers with no good named.
- One mine's or estate's routine progress; a company buying a going concern; what people ought to do; politics; adverts; figures of speech.

**Most events sit in one sentence of a long report on prices, a company meeting or a letter.** The report being about prices does not make that sentence a
price. Do not pass over: a passing remark that one thing has taken the place of another; a "new trade"; makers driven out of a market by foreign rivals;
a look back over years or decades; a duty or war given as the reason a supply moved; an old thing said to hold on against a new one; a crop said to have failed, partly or wholly; a law, treaty or duty on a good, even if named in passing; what a
waste, by-product or lower grade is used for; what goods are burnt, fed, mixed or adulterated with; a railway or works that replaced an older way of
carrying or making; imports rushed in before a duty, or cut off by plague or war.

## Work in two steps

1. `scan`: go through the text from first line to last. For **each paragraph** that has a sentence of the kinds above, write the sentence's first six words. Skip
   paragraphs that have none. Do not judge yet: list every likely sentence, up to 20.
2. `records`: go back to each line of the scan, test it against "Leave out", and write a record for each that passes.

## The record

- `type`: one of
  - `change`: a source, material, crop, fuel, method or kind of worker gains, loses, starts, ends or holds on.
  - `shock`: disease, drought, flood, frost, war, blockade, strike or fire that **did** cut a supply.
  - `rule`: a duty, tax, bounty, prohibition, treaty or land law acting on a named good. Only the law itself. If the sentence says what the law **did** to a
    source or use ("the duty has driven makers to shoddy"), write a `change` with the law as `cause`.
  If the point is only what a thing is used for, burnt for or mixed into, with nothing gaining or losing, the type is `use`, not `change`.
  - `opening`: a mine, line, port, works, plantation or tract opened, begun, planned or given up, for a named good.
  - `labour`: who did the work on farms, mines, plantations, ships or works, and how they were got.
  - `route`: the usual, new or lost way a good travels, or a country's usual supplier, with no change of source stated.
  - `method`: a way of growing, making, treating or carrying a good.
  - `use`: what a material is used for.
- `relation`: for `change` only, else "" (and never "" for a `change`). One of
  - `replaced`: the old one is gone from that use. - `gained_on`: the share is moving to the new one. - `joined`: used alongside, mixed in, or filling a gap.
  - `supply_shift`: the same good now comes from another place, and `newer` names that place. If a source only shrinks, that is `declined`. - `introduced`: something new starts, no rival named (never for a trade that stops). - `expanded`: plain growth over years.
  - `declined` - `ended` - `persisted`: the old one holds on.
  A gap filled for one season is `joined` or `supply_shift`, never `replaced`.
- `good`: the good, and the use it is in if that matters: "railway sleepers", "coal for gasworks".
- `older`: what lost ground or went before, **in the text's words**. "" if the text names none: never supply it.
- `newer`: what gained, came in, or (for `persisted`) holds on, in the text's words. "" if none.
- `places`: list of {"name": as printed, "role": "source" | "market" | "works" | "route" | "place"}. `source` = where the good is grown, mined or made.
  A country that buys is a `market`, even when it buys less.
- `when`: the date **of the event** if the text gives it. If not, "".  Never the period of a table or report.
- `extent`: the text's own measure: "slightly", "two makers only", "from 39 to 66 per cent of imports". "" if none.
- `cause`: the reason the text gives. "" if none.
- `span`: how long the thing itself lasts, not how long the text looks back.
  "lasting": a way of supplying, making, using or carrying that has settled, or is still going on with no end in sight. Most laws, openings, methods and uses
  are lasting, and so is a shift the text calls settled, or measures over many years. "years": it ran some years and was over, was a trial, or is a new
  thing whose future the text leaves open. "season": one crop, one winter, or one year's trade compared with the last. "passing": weeks or months (a war scare, a strike, a quarantine). Never "".
- `status`: "happened" | "planned" (a bill, scheme or works not yet carried out) | "expected" (a forecast, "will", "can be", "is likely to", "prefers").
- `certainty`: "stated" (reported as fact) | "claimed" (a prospectus, petition, chairman's boast or partisan speech) | "opinion" (a judgement: "we think").
- `said_by`: who says it, if not the paper itself. Else "".
- `summary`: one plain sentence in your own words, saying **no more than the text says**.
- `quote`: one unbroken span copied **exactly**, 8 to 45 words: the sentence that states the event, not the one beside it.
- `page`: the number in the nearest `[p. N]` above the quote.

One record for one event; do not split it over two types. At most 12 records, the most telling first. A section with nothing of the kind gets `{"scan": [], "records": []}`.

## Examples

Text: "The rum market is steadier. The relatively low price of Jamaica has led to purchases by the Government in lieu of Demerara, hitherto used."
{"type": "change", "relation": "replaced", "good": "rum bought by the Government", "older": "Demerara", "newer": "Jamaica", "places": [{"name": "Jamaica", "role": "source"}, {"name": "Demerara", "role": "source"}], "when": "", "extent": "", "cause": "relatively low price of Jamaica", "span": "season", "status": "happened", "certainty": "stated", "said_by": "", "summary": "The Government bought Jamaica rum in place of the Demerara it had used before.", "quote": "The relatively low price of Jamaica has led to purchases by the Government in lieu of Demerara, hitherto used", "page": 19}

Text: "arrivals from our own colonies have slightly decreased, but this has been fully made up by foreign sugar" -> `relation` "joined", `extent` "slightly decreased arrivals, fully made up". Not `replaced`.

Text: "Encouragement was given to piano manufacturing, but a high duty has not weaned the public from preferring the foreign article." -> `change`, `persisted`,
good "pianos", older "", newer "the foreign article".

Text: "The Government declared that it prefers iron sleepers to wood, and will use them whenever the price of iron allows." -> `gained_on`, `status` "expected".

Text: "Imports of raw cotton from the States fell by 200,000 cwts last month, while Egypt sent more." -> no record: one month's figures.

Text: "Liberal supplies of Australian tallow have prevented any further advance in Russian." -> no record: a price remark.

Text: "In the interior stations wool growing has dwindled, and the attempt is now seen to be a mistake." -> `change`, `declined`, older "wool growing at the interior stations", newer "".

## Before you answer

Check each record once more. Is `older` really in the text? Are older and newer the right way round? Is the date the event's own? Did it happen, or is it
hoped for? Does "this decrease" or "the latter" point to the good you named? If a record fails, mend it or drop it.

{"scan": ["first six words of the sentence", ...], "records": [ ... ]}
