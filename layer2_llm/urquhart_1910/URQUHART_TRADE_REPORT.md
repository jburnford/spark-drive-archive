# Urquhart (1910): import and export lists linked to the commodity vocabulary

Source: G. D. Urquhart, Dues and Charges on Shipping in Foreign and Colonial Ports, 14th ed. (1910). Machine transcription of the page images; not checked by hand.

Made by `scripts/build_urquhart_trade_layer.py`. See README.md for how a term reaches a concept.

## Coverage

- Lists read: 2,307 (972 import lists, 1,335 export lists) from 1,371 ports.
- Items: 12,542, of which 400 name goods too loosely to place (*general merchandise*, *oil*) and 0 name no goods.
- Items that name goods and reach the vocabulary: 11,074 of 12,142 (91.2%).
- Ports with at least one item linked: 1,355 of 1,371.
- Distinct terms: 1,702; in the review queue: 911 (1,056 items).

## By basis

| mapping_basis | items | share |
|---|---:|---:|
| concept_label | 6,009 | 47.9% |
| curated_crosswalk | 4,308 | 34.3% |
| unmapped | 1,056 | 8.4% |
| gazetteer_form | 753 | 6.0% |
| unspecific | 400 | 3.2% |
| new_concept_needed | 12 | 0.1% |
| curated_port_reading | 4 | 0.0% |

## Linked items by level of the target

| target_level | items |
|---|---:|
| concept | 9,138 |
| group | 1,211 |
| sector | 725 |

## Lists

| flag | lists |
|---|---:|
| list_open_ended | 809 |
| text_after_list_dropped | 13 |
| list_end_curated | 4 |
| list_of_basse_terre_saint_kitts | 1 |
| list_of_trebizonde | 1 |
| list_of_suva | 1 |

Lists that only refer to another port ('See Suva') are read as that port's list (flag `list_of_<port>`). Not resolved: 0.

## Linked items by sector

| sector | import items | export items |
|---|---:|---:|
| Food, Drink & Stimulants | 1,427 | 2,411 |
| Minerals, Fuels, Metals & Industrial Manufactures | 1,748 | 820 |
| Textile Fibres, Yarns, Fabrics & Apparel | 680 | 549 |
| Latexes, Resins, Dyes, Drugs & Chemicals | 345 | 657 |
| Timber, Lumber & Forest Products | 327 | 669 |
| Oils, Fats, Oilseeds, Waxes & Soap | 81 | 453 |
| Hides, Skins, Furs, Leather & Tanning Materials | 58 | 438 |
| Livestock, Draft Animals & Animal Feed | 81 | 260 |
| Unenumerated & Residual Customs Categories | 7 | 63 |

## Most frequent terms still in the review queue

| term | items | candidates |
|---|---:|---|
| bread | 3 | htc:doc_guarana_bread Guarana Bread ; htc:0251 Biscuit and Bread |
| briquettes | 3 |  |
| dyes | 3 | htc:0765 Dye Stuffs Bark ; htc:0096 Dye Woods Logwood ; htc:0088 Dye Woods Unenumerated ; htc:0054 Dye Stuffs Unenumerat |
| agricultural | 2 | htc:1867 Straw For Agricultural purposes ; htc:0194 Agricultural Products Unenumerated ; htc:0227 Manufactures Agricultu |
| All kinds of European merchandise | 2 |  |
| American bread-stuffs | 2 | htc:doc_curry_stuff Curry Stuff ; htc:doc_guarana_bread Guarana Bread ; htc:0251 Biscuit and Bread ; htc:doc_american_ve |
| animals | 2 | htc:0570 Animal Oil ; htc:jnl_animal_meal Animal meal ; htc:0887 Animal Tails ; htc:led_galls_of_animals Galls of Animal |
| antimony | 2 | htc:0911 Antimony Ore ; htc:led_regulus_of_antimony Regulus of Antimony |
| areca nuts | 2 | htc:0962 Nuts ; htc:doc_kola_nuts Kola Nuts ; htc:doc_betel_nut Betel Nut ; htc:doc_physic_nut Physic Nut |
| Arms | 2 | htc:1299 Small Arms Ammunition ; htc:1694 Other Parts of Small Arms ; htc:0598 Arms and Ammunition Gunpowder ; htc:2063  |
| arms and ammunition | 2 | htc:1299 Small Arms Ammunition ; htc:0598 Arms and Ammunition Gunpowder ; htc:2063 Small Arms Ammunition Military ; htc: |
| arrack | 2 |  |
| Bags | 2 | htc:2026 Bags, Empty |
| bar silver | 2 | htc:1919 Gold Bars ; htc:0233 Iron Bars ; htc:0491 Silver Ore ; htc:1835 Capston Bars |
| black antimony | 2 | htc:doc_bone_black Bone Black ; htc:1267 Lead Black ; htc:doc_black_amber Black Amber ; htc:0911 Antimony Ore |
| bog ore | 2 | htc:0457 Tin Ore ; htc:0427 Zinc Ore ; htc:0258 Lead Ore ; htc:1873 Cobalt Ore |
| boots | 2 | htc:0213 Boots and Shoes ; htc:0657 Boots and Shoes of Caoutchouc ; htc:1635 Boots and Shoes of other Materials ; htc:09 |
| box shooks | 2 | htc:0404 Shooks Box ; htc:1417 Sugar Box Shooks ; htc:0808 Boxes ; htc:0395 Sugar Boxes |
| boxwood | 2 | htc:1104 Wood and Timber Hardwoods Boxwood |
| brooms | 2 | htc:doc_broom_corn Broom Corn ; htc:2034 Corn Brooms ; htc:0863 Brooms and Brushes |
| brown-ware | 2 | htc:led_spa_ware Spa Ware ; htc:1821 Sanitary Ware ; htc:1340 Lacquered Ware ; htc:1332 Red Pottery Stoneware Brown and  |
| building timber | 2 | htc:0252 Timber Ash ; htc:0137 Timber Elm ; htc:0029 Timber Oak ; htc:1022 Timber Pine |
| bullocks | 2 |  |
| calcium carbide | 2 | htc:1225 Carbide of Calcium ; htc:led_calcium_cyanamide Calcium cyanamide |
| canned meat | 2 | htc:0429 Meats Canned ; htc:0927 Meats ; htc:1567 Fish Canned ; htc:1866 Canned Beans |
| cedar logs | 2 | htc:doc_cedar Cedar ; htc:1124 Logs Elm ; htc:0813 Oak Logs ; htc:0119 Saw Logs |
| chinaware | 2 | htc:1000 Porcelain Chinaware and Parian |
| chocolate | 2 | htc:0985 Cocoa Paste or Chocolate ; htc:2059 Cocoa Prepared or Chocolate of All Kinds ; htc:0733 Cocoa or Chocolate grou |
| chrome | 2 | htc:doc_chrome_yellow Chrome Yellow ; htc:0196 Iron Ore Including Chrome ; htc:1929 Leather Dressed Chrome Tanned |
| Chrome ore | 2 | htc:0196 Iron Ore Including Chrome ; htc:0457 Tin Ore ; htc:0427 Zinc Ore ; htc:0258 Lead Ore |
| Citrons | 2 | htc:1224 Lemons Limes and Citrons ; htc:led_citron_and_peel_preserved_in_salt Citron and Peel preserved in Salt |
| clover | 2 | htc:0241 Clover Seeds ; htc:0316 Clover and Grass Seeds |
| cod-roe | 2 | htc:2030 Cod Sounds ; htc:0286 Fish Oil Cod ; htc:0930 Oil Fish Cod Liver ; htc:1800 Fish Oil Refined Cod |
| codilla | 2 | htc:0831 Flax Tow or Codilla of Flax ; htc:0537 Hemp Tow or Codilla of Hemp |
| coir matting | 2 | htc:1819 Coir Yarn ; htc:1543 Coir Fibre ; htc:0495 Mats and Matting ; htc:1443 Cordage and Cables Coir |
| cotton-seed oil | 2 | htc:1743 Cotton Seed Oil Refined ; htc:1813 Cotton Seed Oil Unrefined ; htc:0741 Oil Seed Cake Cotton Seed ; htc:1504 Oi |
| creosote oil | 2 | htc:doc_creosote Creosote ; htc:jnl_soya_oil Soya Oil ; htc:doc_tung_oil Tung Oil ; htc:doc_rusa_oil Rusa Oil |
| crockery ware | 2 | htc:led_spa_ware Spa Ware ; htc:1821 Sanitary Ware ; htc:1340 Lacquered Ware ; htc:1098 Plated and Gilt Ware |
| cross-ties | 2 | htc:0120 Railroad ties ; htc:0318 Sleepers and Railroad Ties ; htc:1030 Iron Railroad Rails and Tie Rods |
| Crude oil | 2 | htc:1802 Oil Mineral or Earth Crude ; htc:1056 Oil Mineral Coal and Kerosene Crude ; htc:1613 oils, mineral, coal and ke |
