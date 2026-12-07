# Commodities in the Encyclopaedia Britannica, 1771–1860

`britannica_commodity_articles.tsv` links the commodities of the vocabulary (`htc:` concepts) to the articles
about them in the ten editions and supplements of the *Encyclopaedia Britannica* digitised by the National
Library of Scotland (first edition 1771 to eighth edition 1860). One row per concept and article in one edition:
14,683 rows, **1,854 of 2,598 concepts**, 4,647 articles. `article_url` opens the article on the
[Britannica wiki](https://jimclifford.ca/britannica-wiki/).

The rows record what the encyclopedia printed about a good in a given year: how it was classed (a drug of the
materia medica, a natural product, a manufacture), where it was said to come from, what it was used for. They
are not trade evidence and add nothing to the trade layers.

## How the links were made

In the encyclopedia2-26 project (`scripts/ground_commodities.py`; `grounding/README.md` there, section
"Commodities"):

1. **Candidates from names.** A concept's labels match an article headword in full (`via` = `full_name`), with the
   trade qualifier dropped (`name_less_qualifier`: "Hemp Rough or Undressed" → HEMP), by the genus of its Latin
   names (`genus`: Oats → AVENA), or by one word of a longer name (`one_word`: Linseed Oil Pure → OIL; only to
   articles about things or taxa). `one_word` is the loosest lead.
2. **Article versions.** The records of one headword whose openings agree are judged together, so a headword that
   changes subject between editions is judged edition by edition (MACE is the spice in 1771–1860 and the weapon
   in 1797–1823).
3. **Decision.** An LLM (Qwen4 35B-A3B on OpenRouter, 7 December 2026) read each candidate's opening and gave a
   relation and a confidence. Links at high and medium confidence are here; the low ones stay in
   encyclopedia2-26 (`grounding/commodity_links_review.tsv`, 1,057 rows).

| relation | rows | meaning |
|---|---:|---|
| `about` | 6,909 | the article is about this good (SUGAR for Sugar; MACE "the second coat of the nutmeg" for Mace) |
| `broader` | 4,679 | about a wider class of goods that includes it (WINE for Hock; IRON for bar iron) |
| `narrower` | 639 | about one sort of it (RUBY, GARNET for precious stones) |
| `source` | 2,456 | about the plant, animal or mineral it comes from (NICOTIANA for tobacco; MENISPERMUM for Colombo root) |

A random reading of 67 decisions found the `source` and rejected links right; `about` right in 23 of 25;
`narrower` the weakest, on headwords with a qualifier (BREAD, SACRAMENTAL taken for a sort of bread). Filter on
`conf` = `high` and leave out `via` = `one_word` where precision matters.

## Coverage by sector

| macro sector | concepts linked |
|---|---:|
| hides, skins, tanning | 144 / 172 (84%) |
| food and drink | 442 / 555 (80%) |
| fibres, textiles | 254 / 331 (77%) |
| minerals, metals, manufactures | 423 / 581 (73%) |
| botanicals, dyes, chemicals | 309 / 460 (67%) |
| livestock, fodder | 42 / 63 (67%) |
| oils, fats, waxes | 105 / 159 (66%) |
| forestry, timber | 110 / 224 (49%) |
| unclassified residuals | 25 / 53 (47%) |

By tier: customs-enumerated 1,504 / 2,066, document-attested 261 / 394, ledger-attested 89 / 138. The concepts
not reached have no name in common with a headword (most of them trade sorts such as particular timbers), or every
candidate was judged unrelated. Articles under period names the vocabulary lacks (ARRACK, CYDER, KERSEY, TOKAY)
are not linked yet.

## Rebuild

    python3 scripts/extract_britannica_commodity_articles.py --links ../encyclopedia2-26/grounding/commodity_links.tsv

The script drops links to concepts no longer in `commodity_gazetteer.tsv` and reports how many.
