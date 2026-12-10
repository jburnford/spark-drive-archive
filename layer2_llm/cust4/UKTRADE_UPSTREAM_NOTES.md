# uk-trade-db: label faults met while matching the CUST 4 ledgers

**Status (2026-12-10): taken up upstream in uk-trade-db commit `c26ff2b`** (`scripts/repair_labels.py`; its
`reports/label_repairs.md` gives the counts per fault and volume). Faults 3, 5 and 7 are repaired in the raw tables,
4 is marked in `country_standardize.csv`, and 1, 2 and 6 are flagged (`rule_group`, `repeated_label`), because applying
them there waits on uk-trade-db's own commodity curation. `scripts/cust4_uktrade_labels.py` now reads the repaired
labels and set-asides and repairs on top of them: its curated article groups (fault 1), its doubled-label flag (6), its
own placing of a region on the origin (upstream leaves the region off a common name such as 'Portuguese
Possessions'), and a stricter end of table (a country read twice before any total shifts the names below it; the
comparison sets those rows aside, where uk-trade-db's vote mends them). Against the run before the upstream repair,
four more figures are compared and none is lost. The notes below are the original proposals.


Met while building `curated_uktrade_label_crosswalk.tsv` and the repair in `scripts/cust4_uktrade_labels.py` (imports, volumes that print 1870-1899, raw tables `country_obs`, `country_obs_inf`, `country_obs_tn`, `country_obs_tn_inf`). Counts are rows of those tables across both engines. All of it was found from labels and reading order, none of it from figures.

1. **A group heading is carried onto the articles of the groups that follow.** The main fault. The article is read correctly and the group is whatever heading the parser last saw: 'Cotton / Rape', 'Cotton / Flax or Linseed', 'Cotton / Tares and Lentils' (all Seeds), 'Slates / Pepper' (Spices), 'Fruit / Rum' (Spirits), 'Tobacco / In Casks' (Wine), 'Woollen Yarn / Crude, in Cakes' (Zinc). It is heaviest in the five-year comparative tables: about 19,600 of 55,500 import rows in as_1897, 17,700 of 56,300 in as_1898, 16,300 of 58,300 in as_1899, 18,800 of 56,800 in tn_1899 carry a group other than the one their article is a heading of (these counts include a correct group that the ledger only words differently, such as 'Corn and Grain' for 'Corn'). `group_repairs.csv` re-homes the blocks found so far by row range; a rule on the article would reach the rest. `curated_uktrade_article_groups.tsv` (526 articles, with the cases to leave alone) could seed it.

2. **`article_group_authority.csv` is a plurality vote over the same stale headings, and some rows vote the stale heading in.** 'Mutton' -> Beef (0.46 of 493 rows) and 'Cherries, Raw' -> FLAX (0.35 of 226 rows) are both flagged REVIEW and both wrong. For this reason the comparison does not use the file. A vote is safe only where the article's own words name the group.

3. **Region headers read as articles.** 'Eastern Coast of Africa', 'West Africa', 'Dutch Possessions in the Indian Seas', 'British East Indies' stand in the article column over the countries beneath them, so those rows lose their article (about 6,400 rows in as_1897, 5,900 in tn_1899, a few hundred a volume from 1883). The rows belong to the article of the block they stand in, and the header belongs on the country ('Eastern Coast of Africa: Native States'). `repair_country_as_article.py` handles countries; the region headers want the same.

4. **`country_standardize.csv` rolls up without saying so.** 'turkey european' -> Turkey has an empty `summed_subregion`, where 'on the atlantic' -> United States is marked `yes`. European and Asiatic Turkey are separate accounts in the ledgers and in the print until the 1890s, so the unmarked row turns a part into the whole. Marking every roll-up would let a user tell a spelling fold from a sum.

5. **A label that runs on past its own total.** Where the commodity after a table has no article of its own, the parser carries the last label on over it: 'Books, Bound and Unbound' over Caoutchouc, 'Oils / Chemical, Essential, or Perfumed' and 'Spices / Pepper' over the commodities that follow them. Within one unbroken run of a label, about 51,900 rows come after two totals for their year or repeat a country already read for that year (some 8,600 to 10,700 in each of as_1897, as_1898, as_1899 and tn_1899; 100 to 400 in a single-year volume). The comparison sets them aside. A table's totals are a dependable end mark, and upstream could close the label there.

6. **The same label twice in one reading of a volume.** After the repairs, about 11,200 rows stand under a label that comes back after other labels in the same volume and engine ('Hats or Bonnets / Wet' and '/ Dry' are Hides; 'Dressed or Undressed' of Hemp read under Flax). One of the runs is under a stale heading and its article is too generic to say which. The comparison sets both aside; upstream they could be flagged the same way, since `country_year_final` otherwise adds or votes two commodities as one.

7. **Units that say what the goods are, not how they are measured.** Value-only lines carry the heading in the unit column ('?goods', '?silk manufactures', '?packets of'). Harmless here (they are treated as no unit), but a quantity read under them is a value.
