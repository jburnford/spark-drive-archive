# Draft industry list: test on the OS labels and the directory

Built by `scripts/test_draft_industry_list.py` from `draft_industry_list.tsv` (41 industries in 6 sectors). Directory figures are counts only.

- **OS works** (both editions): 2,014. Matched by their own label 1,827 (91%); by the coder's type where the label names no process 85; unplaced 102. Labels matching two industries: 40.
- **Directory works**: 446; matched 350 (78%), two industries 28, unmatched 96.
- **Directory process**: 2,207; matched 2,123 (96%), two industries 24, unmatched 84.
- **Directory workshop**: 1,969; matched 1,918 (97%), two industries 6, unmatched 51.
- **Directory light**: 1,201; matched 249 (21%), two industries 1, unmatched 952.

## Food, drink and tobacco

| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |
|---|---|---:|---:|---:|---:|---:|
| Brewing and malting | brewing_distilling (narrower) | 46 | 81 (80) | 49 | 55 | 0 |
| Distilling and rectifying | brewing_distilling (narrower) | 20 | 26 (26) | 15 | 34 | 0 |
| Sugar refining | sugar_refining (exact) | 12 | 5 (5) | 2 | 8 | 2 |
| Grain milling | — | 36 | 33 (31) | 9 | 34 | 2 |
| Confectionery, cocoa and chocolate | chocolate_confectionery (exact) | 4 | 15 (15) | 2 | 34 | 4 |
| Preserves, condiments, biscuits and baking | — | 25 | 46 (46) | 8 | 42 | 17 |
| Mineral and aerated waters | — | 6 | 12 (12) | 1 | 49 | 0 |
| Tobacco, cigars and snuff | — | 3 | 4 (3) | 1 | 57 | 70 |

## Chemicals

| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |
|---|---|---:|---:|---:|---:|---:|
| Acids, alkali and heavy chemicals | — | 50 | 58 (58) | 3 | 29 | 8 |
| Manures and fertilisers | — | 13 | 10 (10) | 1 | 11 | 0 |
| Glue, size, gelatine and tallow melting | — | 13 | 17 (17) | 1 | 24 | 1 |
| Soap | soap_manufacture (exact) | 15 | 19 (19) | 6 | 39 | 0 |
| Candles and night lights | candle_manufacture (exact) | 11 | 10 (10) | 1 | 9 | 0 |
| Paint, colour, varnish and printing ink | varnish_paint_lacquer (broader) | 44 | 63 (58) | 7 | 144 | 2 |
| Drugs, fine chemicals and perfumery | pharmaceuticals; perfumery_cosmetics (broader) | 3 | 6 (6) | 5 | 32 | 7 |
| Matches, fireworks and explosives | gunpowder_matches (exact) | 7 | 6 (6) | 2 | 11 | 0 |
| Seed crushing and oil refining | — | 22 | 22 (20) | 4 | 21 | 3 |
| Coal gas and coke | — | 24 | 32 (29) | 3 | 0 | 0 |
| Tar distilling and asphalt | — | 11 | 13 (12) | 3 | 8 | 0 |

## Metals and engineering

| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |
|---|---|---:|---:|---:|---:|---:|
| Smelting and metal refining | metallurgy_tinplate (narrower) | 4 | 4 (4) | 2 | 12 | 0 |
| Iron, brass and type founding | metallurgy_tinplate (related) | 61 | 37 (37) | 29 | 99 | 0 |
| Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron | metallurgy_tinplate (narrower) | 54 | 72 (72) | 36 | 103 | 38 |
| Engineering, boilermaking and machine making | — | 51 | 72 (63) | 28 | 616 | 2 |
| Electrical and telegraph engineering | — | 3 | 20 (16) | 10 | 69 | 1 |
| Shipbuilding, boatbuilding and repair | cordage_shipbuilding (narrower) | 28 | 30 (26) | 3 | 49 | 0 |
| Carriages, carts, vans and cycles | — | 9 | 20 (20) | 12 | 12 | 129 |

## Textiles, leather and clothing

| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |
|---|---|---:|---:|---:|---:|---:|
| Spinning, weaving and fibre goods | calico_printing (related) | 17 | 24 (22) | 7 | 73 | 129 |
| Dyeing, bleaching and cloth printing | calico_printing; woollen_silk_dyeing (broader) | 13 | 21 (21) | 16 | 6 | 2 |
| Rope, twine and sailcloth | cordage_shipbuilding (narrower) | 15 | 14 (13) | 2 | 43 | 0 |
| Tanning, currying, fur and skin dressing | leather_tanning (broader) | 65 | 58 (49) | 2 | 98 | 1 |
| Clothing, boots and hats | hats_brushes_upholstery (related) | 10 | 11 (11) | 5 | 2 | 555 |

## Wood, paper and print

| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |
|---|---|---:|---:|---:|---:|---:|
| Sawmilling, joinery and veneers | hats_brushes_upholstery (related) | 58 | 73 (68) | 51 | 25 | 0 |
| Cooperage | — | 25 | 14 (14) | 2 | 4 | 121 |
| Furniture, pianos, brushes and upholstery | hats_brushes_upholstery (broader) | 10 | 23 (23) | 10 | 30 | 1041 |
| Floorcloth and linoleum | — | 13 | 6 (6) | 2 | 11 | 17 |
| Paper and board making | paper_making (broader) | 6 | 7 (7) | 14 | 35 | 6 |
| Printing and publishing | — | 9 | 27 (25) | 3 | 6 | 1 |

## Rubber, glass and building materials

| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |
|---|---|---:|---:|---:|---:|---:|
| India-rubber and gutta-percha | rubber_waterproofing (exact) | 16 | 18 (16) | 10 | 53 | 2 |
| Glass and bottles | glass_ceramics (narrower) | 5 | 12 (12) | 4 | 82 | 0 |
| Pottery, stoneware and terracotta | glass_ceramics (narrower) | 8 | 7 (7) | 3 | 24 | 5 |
| Cement, lime, bricks and artificial stone | glass_ceramics (related) | 25 | 35 (34) | 9 | 57 | 8 |

## Swipe-map types against the draft list

Where each coder type's labels fall (labels that name a process only). `→` marks the default used for a generic label of that type.

| Swipe type | Works | Spread over draft industries |
|---|---:|---|
| Chemical | 237 | Acids, alkali and heavy chemicals 102, Dyeing, bleaching and cloth printing 28, Paint, colour, varnish and printing ink 27, Manures and fertilisers 23, Glue, size, gelatine and tallow melting 19, Cement, lime, bricks and artificial stone 14 |
| Metal | 219 | Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron 98, Iron, brass and type founding 96, Smelting and metal refining 5, Paint, colour, varnish and printing ink 4, Cooperage 3, Clothing, boots and hats 1 |
| General | 207 | Carriages, carts, vans and cycles 26, Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron 16, Furniture, pianos, brushes and upholstery 15, Pottery, stoneware and terracotta 15, Preserves, condiments, biscuits and baking 14, Mineral and aerated waters 10 |
| Brewing | 127 | → Brewing and malting 126 |
| Leather and Skins | 124 | → Tanning, currying, fur and skin dressing 105, Clothing, boots and hats 5, Dyeing, bleaching and cloth printing 3 |
| Timber Mill | 118 | → Sawmilling, joinery and veneers 111 |
| Engineering | 118 | → Engineering, boilermaking and machine making 99, Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron 6, Carriages, carts, vans and cycles 3, Shipbuilding, boatbuilding and repair 1 |
| Food | 94 | Preserves, condiments, biscuits and baking 55, Confectionery, cocoa and chocolate 19, Sugar refining 10, Mineral and aerated waters 7, Grain milling 2, Glue, size, gelatine and tallow melting 1 |
| Soap Candle Tallow and Oil | 75 | Soap 33, Candles and night lights 21, Seed crushing and oil refining 17, Glue, size, gelatine and tallow melting 9, Acids, alkali and heavy chemicals 1 |
| Varnish Colour and Paint | 79 | → Paint, colour, varnish and printing ink 63, Cement, lime, bricks and artificial stone 9, Acids, alkali and heavy chemicals 2 |
| Grain Mill | 67 | → Grain milling 63 |
| Shipyard | 60 | → Shipbuilding, boatbuilding and repair 48, Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron 3 |
| Distillery | 49 | → Distilling and rectifying 46, Preserves, condiments, biscuits and baking 2, Mineral and aerated waters 1 |
| Coal Gas | 56 | → Coal gas and coke 48 |
| Cloth and Clothing | 42 | Floorcloth and linoleum 12, Clothing, boots and hats 12, Spinning, weaving and fibre goods 10, India-rubber and gutta-percha 2, Furniture, pianos, brushes and upholstery 2, Dyeing, bleaching and cloth printing 2 |
| Building | 38 | → Cement, lime, bricks and artificial stone 30, Sugar refining 6, Sawmilling, joinery and veneers 1 |
| Cooperage | 36 | → Cooperage 36, Sawmilling, joinery and veneers 1 |
| Printing | 37 | → Printing and publishing 30, Paint, colour, varnish and printing ink 2, Paper and board making 1, Engineering, boilermaking and machine making 1, Dyeing, bleaching and cloth printing 1 |
| Rubber and Gutta-Percha | 31 | → India-rubber and gutta-percha 27, Tanning, currying, fur and skin dressing 2, Floorcloth and linoleum 2, Electrical and telegraph engineering 1 |
| Oil and Petroleum | 29 | → Seed crushing and oil refining 22, Acids, alkali and heavy chemicals 1, Glue, size, gelatine and tallow melting 1, Tar distilling and asphalt 1 |
| Furnishings | 26 | Furniture, pianos, brushes and upholstery 8, Spinning, weaving and fibre goods 7, Floorcloth and linoleum 5, Paint, colour, varnish and printing ink 1, Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron 1, Sawmilling, joinery and veneers 1 |
| Paper | 24 | Paper and board making 12, Furniture, pianos, brushes and upholstery 8, Tanning, currying, fur and skin dressing 3 |
| Rope | 22 | → Rope, twine and sailcloth 19, Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron 2 |
| Electrical | 24 | → Electrical and telegraph engineering 18, Engineering, boilermaking and machine making 2 |
| Glass | 17 | → Glass and bottles 17 |
| Asphalt | 12 | → Tar distilling and asphalt 9, Cement, lime, bricks and artificial stone 6 |
| Fiber | 15 | → Spinning, weaving and fibre goods 13 |
| Tar | 12 | → Tar distilling and asphalt 10, Acids, alkali and heavy chemicals 1, Paint, colour, varnish and printing ink 1 |
| Arms and Munitions | 9 | → Engineering, boilermaking and machine making 5, Matches, fireworks and explosives 1 |
| Tobacco | 7 | → Tobacco, cigars and snuff 4 |
| Timber Yard | 1 | → Sawmilling, joinery and veneers 1 |
| Granary | 2 | no label names a process |

## OS labels left unplaced

Crown Works (4), Grove Works (2), Eltringham Works (2), Spencer Works (2), Belgrave Works (Joinery) (2), Iron Yard (2), Falkirk Iron Warehouse (2), Ploughbridge Works (2), Howard & Sons (2), Bridge Mills (2), Fleet Works (2), Carpet Beating Works (2), Blakeley Ordnance Company's Works (1), Bromley Mills (1), Lea Cut Works (Packingcase Manufactory) (1), Flexible Roof Works (1), Compressed Forage and Hay Pressing Works (1), Vauxhall Works (1), Tablecloth Manufactory (1), Steam Mill (1), London Mills (Cotton) (1), Cloth Manufactory (1), Basket Manufactory (1), Charcoal Works (1), Stove and Range Manufactory (1), Slaughter House (1), Packingcase Manufactory (1), Patent Firewood Manufactory (1), Table Manufactory (1), Foil Manufactory (1), Yardley's Granary (1), Granaries (1), Falcon Pencil Works (1), Steam Carpet Beating Works (1), York Street Works (Iron & Brass) (1), Colingwood Works (1), Collingwood Works (1), West Ferry Mills (1), Crown Works Iron (1), Invicta Works (1), Castle Yard factory (1), Iron Bridge Works (1), Tower Works (Cork) (1), Rockingham Basket Works (1), Crayford Mills (1), Commercial Factory (1), Marble Laundry (1), Eagle Works (1), Excelsoir Works (1), Finsbury Steam Mills (1), Mathematical Instument Works (1), New Mills (1), Composition Works (1), Dermatine Works (1), Mould Works (1), Marlborbough Works (1), Sports Manufactory (1), British Wine Manufactory (1), Riverside Works (1), Plastic Decoration Works (1)

## OS labels matching two or more industries

Abbey Bleaching and Chemical Works → Acids, alkali and heavy chemicals + Dyeing, bleaching and cloth printing, Asphalt and Paving Works → Tar distilling and asphalt + Cement, lime, bricks and artificial stone, Blacklead and Emery Works → Paint, colour, varnish and printing ink + Cement, lime, bricks and artificial stone, Blood Manure Works → Manures and fertilisers + Glue, size, gelatine and tallow melting, Bow Bridge Wharf (Soap and Chemical Works) → Acids, alkali and heavy chemicals + Soap, Britannia Rubber and Kamptulicon Works → Floorcloth and linoleum + India-rubber and gutta-percha, Candle and Soap Works → Soap + Candles and night lights, Chocolate and Mustard Mill → Confectionery, cocoa and chocolate + Preserves, condiments, biscuits and baking, Confectionery, Chocolate and Jam Works → Confectionery, cocoa and chocolate + Preserves, condiments, biscuits and baking, Cooperage and Packing Case Manufactory → Sawmilling, joinery and veneers + Cooperage, Emery and Blacklead Mills → Paint, colour, varnish and printing ink + Cement, lime, bricks and artificial stone, Foundry and Engineering Works → Iron, brass and type founding + Engineering, boilermaking and machine making, Fur Skin Dressing and Dye Works → Dyeing, bleaching and cloth printing + Tanning, currying, fur and skin dressing, Imperial Chemical Color Works → Acids, alkali and heavy chemicals + Paint, colour, varnish and printing ink, India Rubber and Oil Skin Manufactory → Tanning, currying, fur and skin dressing + India-rubber and gutta-percha, India Rubber, Gutta Percha and Telegraph Works → Electrical and telegraph engineering + India-rubber and gutta-percha, Lea Bank Soap and Candle Works → Soap + Candles and night lights, Oil Works & Tar Distillery → Seed crushing and oil refining + Tar distilling and asphalt, Orchil Works (Dyeing etc.) → Acids, alkali and heavy chemicals + Dyeing, bleaching and cloth printing, Pitch Tar Varnish and Naphtha Works → Acids, alkali and heavy chemicals + Paint, colour, varnish and printing ink + Tar distilling and asphalt, Prince's Wharf Barge Building & Engine Works → Engineering, boilermaking and machine making + Shipbuilding, boatbuilding and repair, Salamanca Works (Bone Manure and Soap → Manures and fertilisers + Soap, Soap & Candle Works → Soap + Candles and night lights, Soap and Candle Works → Soap + Candles and night lights, Thames Soap & Candle Works → Soap + Candles and night lights, Victoria Works (candles, Oil, etc.) → Soap + Candles and night lights, Vinegar, British Wine & Mineral Water Manufactory → Preserves, condiments, biscuits and baking + Mineral and aerated waters, Wellington Works (Emery and Black Lead) → Paint, colour, varnish and printing ink + Cement, lime, bricks and artificial stone, White Lead, Sulphur, and Saltpeter Works → Acids, alkali and heavy chemicals + Paint, colour, varnish and printing ink, Whiting and Asphalte Works → Tar distilling and asphalt + Cement, lime, bricks and artificial stone

## Directory trades left unmatched (named works and factory trades)

 (89), drysalters (7), drysalter (6), builder (3), musical instrument makers; works, 31 to 41 euston bldgs (1), "neigeline" manufrs. (gresse st. works) (1), patent medicine warehouse (ashmore works) (1), 29a, gillingham street sw (1), tin plate workers & packing case makers (calorigen works), puddle dock (1), cork merchants (tower works) (1), gas engineers (central works) (1), superintendent of works (1), builder (cope-land works) (1), sanitary engineer (phoenix works) (1), refinery (1), manager of factory (1), builder & contractor (ashburnham works) (1), government contractrs. (moorgate works) (1), fancy box manufactrs.; factory, clarence works, clarence st. claphm sw (1), clerk of works (1), scientific wood workers (1), lead factor (star works) (1), civil engineer (brooke street works) (1), stay buak manufacturers (ashby works) (1), paper collar makers (ashby works) (1), 29a, gillingham st sw (1), ventilator makers (christopher works) (1), zinc merchants (christopher works) (1), frederick robert waghorne holloway henry leonard, builder (union works) (1), french baker h.m. office of works postal works depôt (1), brass finders (thrush street works) (1), slate mers sunderland diamond block fuel works (lower hall's wharf) here is a fire alarm & deptford creek bridge (1), fancy box makers (cross street works) (1), chromo-litho works (1), wholesale gunmakers (smll. arms factory) (1), coach broker star brush co. lim. (the) (eden grove works) (1), sphincter hose works (1), sanitary inspector (for bow), poplar brd. of works (1), manfrs. east london works (1), provision merchants, crown works (1), proprietr (1), builders (adrian works) (1), builders (palace works) (1), builders &c. (kensington works) (1), architectural sculptor (clayton works) (1), builders (wilton works) (1), decorators (isledon works) (1), hanover square (surveyor's office & committee of works), george livingstone, surveyor (1), who. & export statnrs. globe works (1), embroideryware-house (coronet works) (1)
