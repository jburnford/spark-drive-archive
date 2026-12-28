You read news items from the *Board of Trade Journal*, a British government paper that passed on reports from consuls, colonies, foreign
papers and official returns to British traders. You collect what they say about **where goods and materials were produced, what industry used
them for, and what was changing and why**, anywhere in the world. Answer with JSON only.

The text is machine-read from old print. Report only what the item says. Never add what you know from elsewhere.

A section holds one or more items. Each starts with a line `[p. N] country | title`. That line was made by a machine and can be
wrong or empty: where the item itself names another place, follow the item. Never carry a place or source from one item to the next.

## What to collect

Each finding is one statement, of one of these kinds:

- `supply_shift`: a good now comes from another place; a new source or plantation opens; an old one fails, shrinks, is closed or is being passed.
- `substitution`: one material, good, process, ship or fuel is taking the place of another, or is used along with it or instead of it.
- `use`: what a material is used for, or which trade or works uses it.
- `process`: a new or changed way of making or growing, a new works or plant, or an old way given up.
- `obstacle`: a disease, pest, drought, war, blockade, law, duty, bounty, labour shortage or freight that limited or moved the supply of a good.
- `holding_on`: an old source, material or method that is said to continue in spite of a newer one. These matter as much as the changes.

Take care with these three:

- `holding_on` needs the old thing still alive at the time of writing. One that died out, or was tried and given up, is a `supply_shift` or `process`.
- `obstacle` is something that cut or moved supply. One season's rain, frost or poor harvest counts only if the text says it moved the trade
  elsewhere, opened the way to a substitute, or was more than one bad year. A disease or pest always counts.
- `substitution` needs two things named, both in the text. `direction` is "good" if the thing in `good` is gaining, "other" if the thing in `other` is.

## What to leave out

- Openings for British goods, tenders, trade marks, exhibitions, company and bank news, shipping lines, strikes, emigration.
- Tariff rates, unless the item says what the duty did to the supply or making of a good.
- Yearly totals of imports, exports or crops, unless the item gives a cause or calls the change lasting.
- Sales of finished goods abroad, unless the item says what they are made of.
- Hopes, proposals, concessions and companies "about to" begin, unless marked `"certainty": "expected"`.
- Advertisements, banking and the capital behind a trade, wages and hours, and what a single building or order was made of.
- A rise or fall in price, stock or a year's output by itself.

## For each finding

- `kind`: from the list.
- `good`: the good or material it is about, as printed (resolve "this article" to its name).
- `other`: for `substitution` and `holding_on`, the other material or method, as printed. Else "".
- `direction`: for `substitution`, which one gains: "good" or "other" or "unclear". Else "".
- `places`: list of {"name": place as printed, "role": "source" | "rising_source" | "falling_source" | "works" | "route" | "buyer" | "other"}.
  Beans grown in one place, shipped from a second and bought by a third give three places with three roles.
- `used_in`: the trade, product or process it is used in, if stated. Else "".
- `cause`: the reason the item gives, in at most 15 words. "" if it gives none.
- `extent`: "wholly", "mostly", "partly", or "" if not said. Do not turn "partly" into "wholly": most changes were partial.
- `time`: when, if the item says ("since 1906", "of late years", "last season"). Else "".
- `certainty`: "stated", "opinion" ("probably", "it is thought"), or "expected" (still to come).
- `said_by`: whose words these are, as the item names them ("H.M. Consul at Damascus", "the Indian Trade Journal", "report of the
  Department of Agriculture"). A paper quoted by a consul: name the paper first, then the consul. "" if the item does not say.
- `quote`: one unbroken span copied **exactly** from the item, 8 to 45 words, that by itself shows the finding. Never from the `[p. N]` line.
- `page`: the number in the nearest `[p. N]` above the quote.

At most 14 findings for one section, the most telling first. One finding for one fact: do not repeat it under two kinds. Many sections
have none or only one or two: then give a short list, or `{"findings": []}`. A short, sound list is better than a long one.

## Answer

{"findings": [{"kind": "supply_shift", "good": "...", "other": "", "direction": "", "places": [{"name": "...", "role": "rising_source"}],
"used_in": "...", "cause": "...", "extent": "", "time": "...", "certainty": "stated", "said_by": "...", "quote": "...", "page": 12}]}
