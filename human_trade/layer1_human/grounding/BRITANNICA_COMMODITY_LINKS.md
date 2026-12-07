# Commodities in the Encyclopaedia Britannica, 1771–1860

`britannica_commodity_articles.tsv` links the commodities of the vocabulary (`htc:` concepts) to the articles
about them in the ten editions and supplements of the *Encyclopaedia Britannica* digitised by the National
Library of Scotland (first edition 1771 to eighth edition 1860). One row per concept and article in one edition:
17,091 rows, **1,923 of 2,598 concepts**, 6,148 articles. `article_url` opens the article on the
[Britannica wiki](https://jimclifford.ca/britannica-wiki/).

The rows record what the encyclopedia printed about a good in a given year: how it was classed (a drug of the
materia medica, a natural product, a manufacture), where it was said to come from, what it was used for. They
are not trade evidence and add nothing to the trade layers.

`britannica_commodity_leads.tsv` lists 241 goods the encyclopedia describes for which no concept was found:
leads for the vocabulary, not concepts (see below).

## How the links were made

In the encyclopedia2-26 project (`grounding/README.md` there, section "Commodities"). Both passes use an LLM
(Qwen4 35B-A3B on OpenRouter, 7 December 2026) and judge article *versions*: the records of one headword whose
openings agree, so a headword that changes subject between editions is judged edition by edition (MACE is the
spice in 1771–1860 and the weapon in 1797–1823).

**Pass 1, from the names (`link_pass` = `names`; 14,683 rows, 1,854 concepts).** A concept's labels match an
article headword in full (`via` = `full_name`), with the trade qualifier dropped (`name_less_qualifier`: "Hemp
Rough or Undressed" → HEMP), by the genus of its Latin names (`genus`: Oats → AVENA), or by one word of a longer
name (`one_word`: Linseed Oil Pure → OIL; only to articles about things or taxa; the loosest lead). The LLM read
each candidate's opening and gave a relation and a confidence.

**Pass 2, from the articles (`link_pass` = `articles`; 2,408 rows, 356 concepts, 69 of them not reached by pass
1).** Every version of a thing or taxon article in a trade-related subject that pass 1 did not reach (16,827
versions) was read: is it about a traded good, the plant, animal or mineral a good comes from, or neither; which
goods, and in which of the vocabulary's 44 commodity groups. The goods (763) and sources (240) at high or medium
confidence were then matched against the concepts of their group only. This pass reaches goods filed under period
names: KERSEY → Woollen Manufactures Cloths, MUSCADINE → Wine, ADATAIS → Piece Goods of India Muslin, SANDARACH →
Realgar (the old name of the mineral). `via` is empty for this pass.

Links at high and medium confidence are here; the low ones stay in encyclopedia2-26
(`grounding/commodity_links_review.tsv`, `grounding/commodity_links_from_articles_review.tsv`).

| relation | rows | meaning |
|---|---:|---|
| `about` | 7,837 | the article is about this good (SUGAR for Sugar; MACE "the second coat of the nutmeg" for Mace) |
| `broader` | 5,177 | about a wider class of goods that includes it (WINE for Hock; IRON for bar iron) |
| `narrower` | 1,263 | about one sort of it (RUBY for precious stones; KERSEY for woollen cloths) |
| `source` | 2,814 | about the plant, animal or mineral it comes from (NICOTIANA for tobacco; MENISPERMUM for Colombo root) |

Checks: a random reading of 67 pass-1 decisions found the `source` and rejected links right, `about` right in 23
of 25, and `narrower` the weakest, on headwords with a qualifier (BREAD, SACRAMENTAL taken for a sort of bread);
a random reading of 30 pass-2 links found them right. Filter on `conf` = `high` and leave out `via` = `one_word`
where precision matters.

## Coverage by sector

| macro sector | concepts linked |
|---|---:|
| hides, skins, tanning | 149 / 172 (87%) |
| food and drink | 449 / 555 (81%) |
| fibres, textiles | 263 / 331 (79%) |
| minerals, metals, manufactures | 437 / 581 (75%) |
| botanicals, dyes, chemicals | 337 / 460 (73%) |
| livestock, fodder | 43 / 63 (68%) |
| oils, fats, waxes | 107 / 159 (67%) |
| forestry, timber | 113 / 224 (50%) |
| unclassified residuals | 25 / 53 (47%) |

By tier: customs-enumerated 1,557 / 2,066, document-attested 272 / 394, ledger-attested 94 / 138. Most concepts
not reached are trade sorts with no article of their own (particular timbers, sizes and qualities).

## Leads: goods the vocabulary lacks

`britannica_commodity_leads.tsv` has one row per good named in pass 2 with no concept that is the same good
(241 names from 621 article readings), with the headwords, edition years, the concepts it was linked to as a sort
or a class (`linked_concepts`), and an article. Most are period sorts of cloth (batiste, cassimeres, rateen,
serge, abrokani: 139 of the readings), drugs and medicinal earths (Terra Lemnia, elaterium), drinks (usquebaugh,
rack, stum), minerals (corundum, flag stones) and animal products (civet). Goods first read into the wrong group (Myrrh, Storax, Isinglass, Castor Oil: 22 names) were matched
again in their concept's own group and are linked, not listed. Two names remain marked `in_vocabulary_as`, both
rightly unlinked: Sandarach (the vocabulary's is the resin, the article's the mineral) and Whiting (the cod genus
GADUS, refused by hand). Other names will be in the vocabulary under another spelling. Read each before minting
anything.

## Rebuild

    python3 scripts/extract_britannica_commodity_articles.py --grounding ../encyclopedia2-26/grounding

The script drops links to concepts no longer in `commodity_gazetteer.tsv` and reports how many.
