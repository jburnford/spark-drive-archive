# London industrial sites linked to the vocabulary

Built by `scripts/build_london_industry_sites.py`. Source: the industry layers of the swipe-map project, digitised from the Ordnance Survey large-scale London maps (see `README.md`).

## Entities

- **1402 sites** (plots), from 888 works on the c.1865–75 map and 1131 on the c.1893–95 map. Works whose footprints overlap by at least half of the smaller one are one site.
- On both maps: **567 sites**. Same works: 425; same industry, new name: 49; **changed use: 93**.
- Only on the earlier map: 289. Only on the later map: 546.
- The original coder marked 443 early works as gone by 1889. 258 of them have no overlapping 1890s footprint. The others share a plot with an 1890s works: under a changed use 86, the same industry under a new name 57, and the same name 42.
- Disagreements to review: 60 sites carry the same name on the same footprint in both editions, but the coder dated the 1890s works as new. Generic names (*Saw Mill*, *Brewery*) may be a new firm on an old plot; named works are more likely a coding slip.

## Links to the ontology

- c.1865-75 (OS first series): 446 of 888 works placed in an industry of the scheme; 578 linked to at least one commodity named in the label or Products field.
- c.1893-95 (OS 1890s revision): 512 of 1131 works placed in an industry of the scheme; 685 linked to at least one commodity named in the label or Products field.
- Industry links: 857 from words in the label, 153 from the coder's Type class alone.
- Commodity links: 1379, to 134 distinct concepts or substance groups.

### By industry of the scheme (works per map)

| Industry | c.1865–75 | c.1893–95 | Inputs in the end-use network |
|---|---:|---:|---:|
| Metallurgy, Smelting, Brass & Tinplate | 121 | 119 | 22 |
| Brewing, Malting & Distilling | 68 | 109 | 11 |
| Leather Tanning, Tawing & Currying | 64 | 57 | 19 |
| Varnish, Paint & Lacquer | 42 | 53 | 28 |
| Shipbuilding, Rope, Cordage & Sailcloth | 45 | 46 | 9 |
| Soap Manufacture | 28 | 36 | 23 |
| Candle Manufacture | 22 | 26 | 5 |
| Glassmaking, Pottery & Porcelain | 14 | 20 | 15 |
| India-Rubber, Gutta-Percha & Waterproofing | 15 | 18 | 4 |
| Paper Making & Cardboard | 11 | 13 | 11 |
| Gunpowder, Explosives & Lucifer Matches | 12 | 11 | 7 |
| Chocolate & Confectionery | 4 | 16 | 15 |
| Hat-Making, Brushes, Upholstery & Turnery | 7 | 9 | 16 |
| Sugar Refining | 11 | 3 | 4 |
| Pharmaceuticals & Druggists' Preparations | 3 | 3 | 44 |
| Calico Cloth & Calico Printing | 1 | 1 | 48 |
| Woollen, Silk & Worsted Dyeing | 1 | 1 | 23 |
| Perfumery, Pomades & Essential Oils | 0 | 0 | 16 |

### Industries the scheme lacks

Works the label and Type class cannot place in any of the 18 industries, by the candidate industry their Type class suggests. These are the gaps to fill, working from the industries back to their inputs, before these sites can join the commodity chains.

| Candidate industry | c.1865–75 | c.1893–95 |
|---|---:|---:|
| Chemical manufacture (acids, alkali, manures) | 91 | 117 |
| (none: General/Error class) | 54 | 118 |
| Sawmilling and timber | 54 | 65 |
| Engineering and machine making | 47 | 69 |
| Flour and rice milling | 35 | 32 |
| Food preserving, condiments and confectionery | 21 | 43 |
| Gas manufacture (coal gas, coke, tar) | 24 | 32 |
| Cooperage | 25 | 11 |
| Building materials (cement, lime, brick) | 15 | 19 |
| Printing and publishing | 8 | 26 |
| Clothing and textile making | 20 | 11 |
| Oil refining and seed crushing | 14 | 15 |
| Electrical and telegraph engineering | 4 | 20 |
| Furniture, floorcloth and furnishings | 10 | 14 |
| Tar distilling and asphalt | 10 | 13 |
| Fibre spinning and matting (jute, hemp, coir) | 5 | 10 |
| Tobacco and snuff manufacture | 3 | 4 |
| (storage, not an industry) | 2 | 0 |

### Most-linked commodities

| Commodity | Role | Works |
|---|---|---:|
| Iron (substance group) (`htc:sub_metals_sem_wd_q677`) | made_or_worked | 141 |
| Lumber (substance group) (`htc:sub_sawn_lumbe_wd_q354757`) | made_or_worked | 117 |
| Beer (substance group) (`htc:sub_alcoholic__wd_q44`) | made | 102 |
| Spirits (`htc:0697`) | made | 46 |
| Flour (`htc:0009`) | made | 44 |
| Painters Colours And Pigments (substance group) (`htc:sub_natural_dy_hd_painters_colours_and_pigments`) | made | 39 |
| Casks Empty (`htc:1305`) | made | 37 |
| Soap (`htc:0094`) | made | 34 |
| Dye (substance group) (`htc:sub_natural_dy_wd_q189720`) | made_or_worked | 30 |
| Rope (substance group) (`htc:sub_yarns_cord_wd_q31029`) | made | 27 |
| Lead (substance group) (`htc:sub_metals_sem_wd_q708`) | made_or_worked | 26 |
| India Rubber (`htc:0142`) | worked | 23 |
| Tar (`htc:0207`) | made_or_worked | 22 |
| Manure Unenumerated (`htc:0448`) | made | 20 |
| Varnish (`htc:1902`) | made | 19 |
| Candles (`htc:0148`) | made | 18 |
| Aerated and Mineral Waters (`htc:1574`) | made | 18 |
| Painters Colours and Pigments White Lead (`htc:1683`) | made | 18 |
| Cereal (substance group) (`htc:sub_cereals_gr_wd_q12117`) | worked | 17 |
| Cement (`htc:0540`) | made | 17 |
| Floorcloth Linoleum and Kamptulicon (`htc:1811`) | made | 17 |
| Earthenware (substance group) (`htc:sub_glass_cera_wd_q1377111`) | made | 15 |
| Seed Oil (substance group) (`htc:sub_vegetable__wd_q7445643`) | made | 14 |
| Sugar (`htc:0360`) | made_or_worked | 14 |
| Ink (`htc:1656`) | made | 14 |
| Whiting (`htc:2039`) | made | 13 |
| Carriage (substance group) (`htc:sub_metal_mach_wd_q235356`) | made | 13 |
| Leather (substance group) (`htc:sub_tanned_lea_wd_q286`) | made_or_worked | 13 |
| Confectionery (`htc:0483`) | made | 12 |
| Starch (`htc:0168`) | made | 11 |

## Review queue

`london_industry_review_queue.tsv`: 294 labels with no link from their own words (generic names such as *Chemical Works* or *Phoenix Works*, or terms not yet curated), and 30 commodity-gazetteer hits that the curated terms do not use. Many leads are false (*Phoenix* → Dates, *West Ham* → Hams); they are leads for new terms, never links.

## What these links do and do not say

- A link says the map names the works by a word for that industry or commodity, in that edition. *made* and *worked* follow the word (a *Glue Works* made glue; a *Rice Mill* worked rice).
- The inputs that the end-use network gives for an industry come from the commercial dictionaries. They say what the industry used, not what any one factory bought. Firm-level inputs need the business records.
