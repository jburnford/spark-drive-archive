# Wikidata item drafts: four oil cakes

These four concepts were minted in the commodity vocabulary on 2026-12-08, but Wikidata has no item for any of them. Each draft below is ready to enter by hand or to paste into QuickStatements (v1, tab-separated). Once an item exists, put its QID in `wikidata_qid` (relation `exact`) in `curated_ta_minted_concepts.tsv` and rebuild the vocabulary.

| Concept | Draft label | Made from | Plant | Uses |
|---|---|---|---|---|
| `htc:led_castor_cake` | castor cake | castor bean (Q64597240) | Ricinus communis (Q155867) | fertilizer |
| `htc:led_groundnut_cake` | groundnut cake | peanut seed (Q3621199) | Arachis hypogaea (Q37383) | fertilizer, fodder |
| `htc:led_coconut_poonac` | copra cake | copra (Q193726) | Cocos nucifera (Q13187) | fodder, fertilizer |
| `htc:led_gingelly_poonac` | sesame oil cake | sesame seed (Q12000036) | Sesamum indicum (Q2763698) | fodder |

## How the QIDs and properties were checked

All QIDs and property IDs came from the Wikidata MCP search on 2026-12-08 and were checked against their statements. None came from memory.

- **No existing items.** Searches for castor cake, groundnut or peanut cake, copra meal or coconut cake, and sesame cake found only scientific articles and unrelated foods. The one modelled oilseed residue is cottonseed meal (Q5175773), a subclass of oilseed meal (Q98205876).
- **Class.** Each item is a subclass of press cake (Q513720, alias "oil cake"). That item is itself a subclass of fodder (Q211439), so castor cake would inherit "fodder" although castor cake is poisonous to stock. I left that alone: changing press cake's superclasses is a separate edit, and many other oil cakes are fodder. If you would rather not have castor cake inherit fodder, the alternative is to make castor cake a subclass of residue (Q903495) and fertilizer (Q83323) instead of press cake.
- **Properties.**

  | Property | Use |
  |---|---|
  | subclass of (P279) | class |
  | made from material (P186) | the seed or kernel |
  | natural product of taxon (P1582) | the plant |
  | has use (P366) | fertilizer (Q83323) or fodder (Q211439) |
  | different from (P1889) | items with similar names |
  | exact match (P2888) | the Global Ghost Acres concept IRI |
  | stated in (P248) | reference to the journal |
  | reference URL (P854) | reference to the concept page |

- **Sources.**
  - *The Tropical Agriculturist* exists as Q51379688 ("Tropical Agriculturist and Magazine of the Ceylon Agricultural Society", Peradeniya).
  - The Ceylon Blue Books have no Wikidata item. The drafts therefore cite them through the concept page (P854), which gives their printed headings.
- **Timing.** The concept pages (`https://jimclifford.ca/spark-drive-archive/id/led/...`) go live only once this branch is merged and pushed. Add the P2888 and P854 lines after that.

## Evidence from the two sources

The journal column counts articles whose mentions were linked to the concept. In the Blue Book column, "imports, Fertilizers" means the cake was entered under the Manure or Fertilizers heading; "oil seed cake heading" means it was entered under Poonac or Oil seed cake.

| Concept | Tropical Agriculturist | Ceylon Blue Books, 1907–1928 |
|---|---|---|
| Castor cake | 205 articles, 1881–1941 | imports, Manure/Fertilizers (1907–1928); once under oil seed cake (1916) |
| Groundnut cake | 69 articles, 1894–1945 | imports, Manure/Fertilizers (1907–1928) |
| Coconut poonac | 53 articles, 1882–1941 | exports, "Poonac", later "Oil seed cake, coconut poonac" (1907–1928); imports, oil seed cake heading (1907–1915) |
| Gingelly poonac | 1 article, 1909 | imports, oil seed cake heading (1907–1928); exports (1922–1928) |

## 1. Castor cake (`htc:led_castor_cake`)

- **Label (en):** castor cake
- **Description (en):** press cake left after extracting oil from castor beans; poisonous to livestock, used as a manure
- **Aliases (en):** castor poonac; castor seed poonac; castor oil cake; castor meal

| Property | Value | Reference |
|---|---|---|
| subclass of (P279) | press cake (Q513720) | |
| made from material (P186) | castor bean (Q64597240) | |
| natural product of taxon (P1582) | Ricinus communis (Q155867) | |
| has use (P366) | fertilizer (Q83323) | stated in (P248) Tropical Agriculturist (Q51379688); reference URL (P854) concept page |
| exact match (P2888) | `https://jimclifford.ca/spark-drive-archive/id/led/led_castor_cake/#concept` | |

```
CREATE
LAST	Len	"castor cake"
LAST	Den	"press cake left after extracting oil from castor beans; poisonous to livestock, used as a manure"
LAST	Aen	"castor poonac"
LAST	Aen	"castor seed poonac"
LAST	Aen	"castor oil cake"
LAST	Aen	"castor meal"
LAST	P279	Q513720
LAST	P186	Q64597240
LAST	P1582	Q155867
LAST	P366	Q83323	S248	Q51379688
```

After the site is live, add the following two lines to each item. Replace `Q_NEW` with the item's new QID and `led_castor_cake` with its own concept ID:
```
Q_NEW	P366	Q83323	S854	"https://jimclifford.ca/spark-drive-archive/id/led/led_castor_cake/"
Q_NEW	P2888	"https://jimclifford.ca/spark-drive-archive/id/led/led_castor_cake/#concept"
```

## 2. Groundnut cake (`htc:led_groundnut_cake`)

- **Label (en):** groundnut cake
- **Description (en):** press cake left after extracting oil from peanuts; used as cattle feed and as a manure
- **Aliases (en):** peanut cake; ground nut cake; groundnut poonac; peanut meal; groundnut oil cake

| Property | Value | Reference |
|---|---|---|
| subclass of (P279) | press cake (Q513720) | |
| made from material (P186) | peanut (seed) (Q3621199) | |
| natural product of taxon (P1582) | peanut / Arachis hypogaea (Q37383) | |
| has use (P366) | fertilizer (Q83323) | stated in (P248) Q51379688 |
| has use (P366) | fodder (Q211439) | stated in (P248) Q51379688 |
| exact match (P2888) | `https://jimclifford.ca/spark-drive-archive/id/led/led_groundnut_cake/#concept` | |

```
CREATE
LAST	Len	"groundnut cake"
LAST	Den	"press cake left after extracting oil from peanuts; used as cattle feed and as a manure"
LAST	Aen	"peanut cake"
LAST	Aen	"ground nut cake"
LAST	Aen	"groundnut poonac"
LAST	Aen	"peanut meal"
LAST	Aen	"groundnut oil cake"
LAST	P279	Q513720
LAST	P186	Q3621199
LAST	P1582	Q37383
LAST	P366	Q83323	S248	Q51379688
LAST	P366	Q211439	S248	Q51379688
```

## 3. Copra cake / coconut poonac (`htc:led_coconut_poonac`)

I suggest "copra cake" as the English label because that is the term used outside Ceylon. Keep "coconut poonac" as an alias. Avoid "coconut cake" as the label: Q5139845 is the dessert.

- **Label (en):** copra cake
- **Description (en):** press cake left after extracting oil from copra; used as cattle feed and as a manure
- **Aliases (en):** coconut poonac; poonac; copra meal; coconut oil cake; coconut cake

| Property | Value | Reference |
|---|---|---|
| subclass of (P279) | press cake (Q513720) | |
| made from material (P186) | copra (Q193726) | |
| natural product of taxon (P1582) | Cocos nucifera (Q13187) | |
| has use (P366) | fodder (Q211439) | stated in (P248) Q51379688 |
| has use (P366) | fertilizer (Q83323) | stated in (P248) Q51379688 |
| different from (P1889) | coconut cake (Q5139845) | |
| exact match (P2888) | `https://jimclifford.ca/spark-drive-archive/id/led/led_coconut_poonac/#concept` | |

```
CREATE
LAST	Len	"copra cake"
LAST	Den	"press cake left after extracting oil from copra; used as cattle feed and as a manure"
LAST	Aen	"coconut poonac"
LAST	Aen	"poonac"
LAST	Aen	"copra meal"
LAST	Aen	"coconut oil cake"
LAST	Aen	"coconut cake"
LAST	P279	Q513720
LAST	P186	Q193726
LAST	P1582	Q13187
LAST	P366	Q211439	S248	Q51379688
LAST	P366	Q83323	S248	Q51379688
LAST	P1889	Q5139845
```

## 4. Sesame oil cake / gingelly poonac (`htc:led_gingelly_poonac`)

"Sesame cake" is the label of several Chinese pastries (for example Q5926033), so I suggest "sesame oil cake" as the label.

- **Label (en):** sesame oil cake
- **Description (en):** press cake left after extracting oil from sesame seed; used chiefly as cattle feed
- **Aliases (en):** gingelly poonac; gingelly cake; gingly poonac; sesame cake; sesame meal; til cake

| Property | Value | Reference |
|---|---|---|
| subclass of (P279) | press cake (Q513720) | |
| made from material (P186) | sesame seed (Q12000036) | |
| natural product of taxon (P1582) | Sesamum indicum (Q2763698) | |
| has use (P366) | fodder (Q211439) | stated in (P248) Q51379688 |
| exact match (P2888) | `https://jimclifford.ca/spark-drive-archive/id/led/led_gingelly_poonac/#concept` | |

```
CREATE
LAST	Len	"sesame oil cake"
LAST	Den	"press cake left after extracting oil from sesame seed; used chiefly as cattle feed"
LAST	Aen	"gingelly poonac"
LAST	Aen	"gingelly cake"
LAST	Aen	"gingly poonac"
LAST	Aen	"sesame cake"
LAST	Aen	"sesame meal"
LAST	Aen	"til cake"
LAST	P279	Q513720
LAST	P186	Q12000036
LAST	P1582	Q2763698
LAST	P366	Q211439	S248	Q51379688
```

The Blue Books enter gingelly cake under oil seed cake, not Fertilizers. The journal mentions it once, in 1909. A "has use: fertilizer" claim would therefore rest on weak evidence, so the draft leaves it out.
