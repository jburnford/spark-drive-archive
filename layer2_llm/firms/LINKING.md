# Linking partnership notices into firms

Step 4 of `PLAN.md`. `scripts/firms_link_notices.py` reads the 267,260 Gazette partnership records
(`PARTNERSHIPS.md`) and `curated_firm_links.tsv`, and writes, in `build/firms/`:

| File | One row per | What it holds |
|---|---|---|
| `firm_notices.tsv.gz` | notice | its firm_id, which notice it reprints, the rule that joined it, and the keys used |
| `firms.tsv.gz` | firm | styles, partners, trades and streets with their years; town; London; notice ids |
| `firm_link_pairs.tsv.gz` | accepted link | the two notices, the rule, the evidence and its score |
| `firm_link_queue.tsv` | pair held back | pairs the rules would not link but a reader might |

A new firm takes the id of its earliest notice (`firm_lg{issue}_{offset}`). Ids are then kept by
`firm_id_register.tsv`, since firm pages are published under them:
- on each rebuild a firm keeps the registered id it shares most notices with;
- an id whose notices all go to other firms is kept as retired, with the id that took most of them, and its page
  sends the reader on.

The register lists every firm of two or more notices and every firm an Economist entry links to. It only grows:
don't edit it by hand.

## Rules

Keys read from each record:
- **style**: lower case, "&" read as "and", Company → co, Brothers → bros, Sons → son, with no "the" or "Limited",
  cut where an address begins;
- **partners**: forename and surname, with abbreviations written out (Wm, Thos, Jno …) and junior/senior kept;
- **street**: the first street in the address;
- **town**: London (from the parser), or the city, town or parish named in the address;
- **trade**: its words, with plural endings removed.

Then:
0. **Reprints.** The same partners with the same dissolution and dating dates, printed again within the year:
   one notice (1,599).
1. **Same style, same town.** Linked when the evidence scores 3 or more. A distinctive style scores 2 and a common one
   ("Smith and Co.", "Wright Brothers", "J. Smith and Son") scores 1. Then add:
   - a partner named in full whose name is in six notices or fewer: 2;
   - any other partner named in full: 1;
   - a partner matched by initial: 1;
   - the same street: 2, or 1 for a street name found in three towns or more (High Street, Market Place);
   - trades sharing half their words: 1.

   A partner whose surname is in the style ("W. Wright" in Wright Brothers) scores nothing unless the full name is
   rare. Links more than 40 years apart need a partner named in full.
2. **Same style and town with too little else:** queued, not linked.
3. **Different towns:** never linked. Firms are joined strongest link first. A link that would put one firm in two
   towns is refused (85 refused).
4. **A partner named in full, at the same street**, scoring 3 or more on the same scale: linked whatever the style.
   This follows a business through changes of partners and style ("Thackrah, Lockwood, and Co." 1841 to "Gridley and
   Co." 1904, hop merchants in Duke Street, Southwark). The same partner and trade without a shared street is queued:
   it may be a move or a namesake.
5. **Two printed trades with no trade word in common** (leaving out words like merchant, manufacturer, dealer): not
   linked unless the style and street are the same. This keeps apart John Blackall, shoe and stay maker, and John
   Blackall, ship broker, both in Corbet Court.
6. **Partners** are told apart by their full names: "Alfred Knight" and "Ambrose Knight" are two people, not one
   "A. Knight" (before 21 December 2026 the second was dropped, which kept John Knight and Sons of 1852 apart from
   the same firm in 1884). A bare initial counts once.
7. **Curated decisions** in `curated_firm_links.tsv` (same or different, with a rationale) override the rules.

## Result

- 267,260 notices; 1,599 are reprints.
- **252,892 firms.** 10,171 of them have two or more notices; most firms appear once, when one partnership ended.
- Links: 8,592 by style, 6,169 by partner and street, 4 curated.
- **London:** 5,416 firms with two or more notices, joining 12,540 notices. The median span is 5 years and 784 span 20
  years or more.
- The largest firm has 9 notices before reprints. Before the scoring and the town guard, common names joined up to
  60 notices ("Smith Brothers" across trades and towns).

**Linked firms include:**
- James Capel and Co., stockbrokers of Throgmorton Street, from Marjoribanks, Capel and Co. (1827) to 1912;
- Harden, wholesale grocers of Upper Thames Street, from Wilde, Watts and Boddy (1792) to 1832;
- Hancocks and Co., goldsmiths and jewellers of Bruton Street, 1870–1906;
- Holmer, Bunnett, Pix and Holmer (1812) to Moser and Sons (1898), ironmongers in the Borough High Street, joined
  through James Wooden Martyr and Richard Moser.

## Checks

| Check | Sample | Same firm | Different | Unsure |
|---|---|---|---|---|
| Claude, links, second-to-last rules | 50 (25 style, 25 partner+street) | 46 | 2 | 2 |
| Fable, blind, links | 50 | 45 | 2 | 3 |
| Fable, blind, queued pairs | 20 | 4 | 14 | 2 |

- **Claude's check.** Both errors are now fixed: two unrelated "Jones Brothers" (a common style with no "and"), and
  the two John Blackalls (trade conflict). One doubtful link went the same way (Timothy Parkes and Sons and William
  Parkes and Son, Old Hill: hardware and chain makers).
- **Fable's check**: an independent reader of the two notice texts, not told which pairs the rules had linked.
  - About 90% of the links are the same firm, and 4% are wrong.
  - The two wrong links are now curated as different: the Grenfells' Paris and London houses, dissolved the same day;
    and Priest and Johnson and Underwood and Co. at Old Hill, which shared Jason Johnson.
  - The three unsure links are long gaps or common names (a William Morley in Gutter Lane 30 years apart).
- **The queue is mostly right to hold pairs back** (14 of 20 different). Fable found four same-firm pairs there,
  now curated as the same: a reprint with OCR variants, an OCR slip in a mill's name, a style changed from "Sons" to
  "Son", and a partner who continued at the same address with new partners.

## Limits

- **Firms that change street and style at once are missed** unless a curated decision joins them. Rule 4 needs the
  same street; rule 1 needs the same style.
- **Common family styles** ("Smith Brothers") link only on a rare partner name, a distinctive street, or both a
  partner and a trade. Some real firms stay split.
- **About 28% of non-London notices have no town read**, and about 26% of London notices no street. Those notices
  link mostly by style.
- **The queue (42,728 pairs) is too long to read by hand.** It is mostly different firms. A Qwen pass on Nibi, given
  both texts, could sort it, with Claude reviewing a sample.
- **Partners are people only by name here.** Joining them to the person table and to bankruptcy notices is step 4 of
  `PARTNERSHIPS.md`'s next steps.
