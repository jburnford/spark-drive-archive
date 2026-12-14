# Draft: an industry list for London's works, 1860s–1890s

A two-level list of 41 industries in 6 sectors, drafted to replace the swipe-map coder types for the London works and to classify the directory's works and factories. Draft for review; nothing downstream uses it yet.

Files: `draft_industry_list.tsv` (the list, with the words that place a works in each industry and the link to Open Empire's 18 end-use industries) and `DRAFT_INDUSTRY_TEST.md` (the test, rebuilt by `scripts/test_draft_industry_list.py`).

## How it is built

1. **An industry is a process carried on at a works.** Trading, storage and services are out: timber merchants' yards, granaries, wharves, waterworks, builders' yards, laundries, carpet beating, retail shops (chemists, oilmen, tobacconists, confectioners).
2. **The sources' own words decide.** Each industry has the words that put a works in it, read from the OS map's labels and the directory's trades. The industries are cut where those words separate. A label that names two processes (*Soap and Candle Works*) takes both.
3. **Scale is separate from industry.** Boot, cabinet, cigar and cooperage workshops sit in the same industry as the factories. The directory tier (named works, factory trade, workshop) carries the scale, so the list doesn't need a factory and a workshop version of each trade.
4. **Open Empire's 18 industries stay as the commodity view.** Each draft industry records its relation to them: exact, narrower, broader or related. *New* means the 18 have nothing for it: grain milling, engineering, gas, heavy chemicals and food preserving among them. Those will need their own input lists before they join the commodity chains.
5. **Railways are one line.** Locomotive and carriage works sit under engineering. Grace's Guide's dozen railway categories serve a different question.
6. **A census scheme comes next.** A crosswalk to a census occupational scheme (the Wrigley/Shaw-Taylor PST coding, or Booth–Armstrong) would let London be compared with other places. It has to be built from the schemes' own documents, not from memory, so it is not done here.

## The list

Counts: OS works on the 1893–95 map; directory sites in the OS area (named works + factory trade / workshop).

### Food, drink and tobacco

| Industry | OS 1893–95 | Directory | Open Empire 18 | Scope |
|---|---:|---:|---|---|
| Brewing and malting | 81 | 103 / 0 | brewing_distilling (narrower) | Beer and malt. Brewing-materials makers and brewers' engineers belong elsewhere. |
| Distilling and rectifying | 27 | 49 / 0 | brewing_distilling (narrower) | Spirits. Tar, water and turpentine distilling are not here. |
| Sugar refining | 3 | 10 / 0 | sugar_refining (exact) | Cane and beet sugar refining; glucose. |
| Grain milling | 33 | 42 / 2 | — | Flour, corn and rice mills. Storage granaries are not an industry. |
| Confectionery, cocoa and chocolate | 15 | 33 / 4 | chocolate_confectionery (exact) | Retail confectioners are shops and are left out. |
| Preserves, condiments, biscuits and baking | 43 | 47 / 13 | — | Food made in works rather than shops. Starch works (rice and wheat starch) are placed here for now. |
| Mineral and aerated waters | 11 | 50 / 0 | — |  |
| Tobacco, cigars and snuff | 4 | 57 / 69 | — | Tobacconists are shops; tobacco pipe makers are clay-pipe makers under pottery. |

### Chemicals

| Industry | OS 1893–95 | Directory | Open Empire 18 | Scope |
|---|---:|---:|---|---|
| Acids, alkali and heavy chemicals | 57 | 32 / 8 | — | Bulk chemicals and dyestuffs. Fine chemicals and drugs are separate; dyeing cloth is under textiles. |
| Manures and fertilisers | 10 | 12 / 0 | — | Artificial manures, bone dust, superphosphate. |
| Glue, size, gelatine and tallow melting | 17 | 25 / 1 | — | The trades that render carcasses and bones; they supplied soap, candle, glue and manure makers. |
| Soap | 19 | 44 / 0 | soap_manufacture (exact) |  |
| Candles and night lights | 10 | 9 / 0 | candle_manufacture (exact) |  |
| Paint, colour, varnish and printing ink | 62 | 148 / 2 | varnish_paint_lacquer (broader) | Adds printing ink and blacking, which used the same lampblack, oils and resins. |
| Drugs, fine chemicals and perfumery | 4 | 11 / 32 | pharmaceuticals, perfumery_cosmetics (broader) | Retail chemists and druggists are shops and are left out. |
| Matches, fireworks and explosives | 6 | 14 / 0 | gunpowder_matches (exact) | Small arms are under engineering. |
| Seed crushing and oil refining | 22 | 25 / 3 | — | Vegetable oil from seed, and refining of animal, vegetable and mineral oils. Oilmen were shops. |
| Coal gas and coke | 32 | 3 / 0 | — | Gasfitters and gas engineers are trades, not works. |
| Tar distilling and asphalt | 13 | 11 / 0 | — | The by-products of gas making, and natural asphalt for paving. |

### Metals and engineering

| Industry | OS 1893–95 | Directory | Open Empire 18 | Scope |
|---|---:|---:|---|---|
| Smelting and metal refining | 4 | 13 / 0 | metallurgy_tinplate (narrower) | Primary metal from ore, matte or scrap. |
| Iron, brass and type founding | 37 | 124 / 0 | metallurgy_tinplate (related) | Castings, brass work, bells and printers' type. |
| Metal goods: lead pipe, wire, tinplate, galvanised and wrought iron | 63 | 136 / 37 | metallurgy_tinplate (narrower) | Working metal into goods. Small tinplate and wire workers are shops. |
| Engineering, boilermaking and machine making | 71 | 634 / 1 | — | Railway locomotive and carriage works are one line here, not a separate industry. Civil and consulting engineers are offices. |
| Electrical and telegraph engineering | 21 | 79 / 1 | — | Includes generating stations. |
| Shipbuilding, boatbuilding and repair | 30 | 49 / 0 | cordage_shipbuilding (narrower) |  |
| Carriages, carts, vans and cycles | 19 | 23 / 125 | — | Road vehicles. Railway carriages are under engineering. |

### Textiles, leather and clothing

| Industry | OS 1893–95 | Directory | Open Empire 18 | Scope |
|---|---:|---:|---|---|
| Spinning, weaving and fibre goods | 24 | 81 / 127 | calico_printing (related) | Cloth and fibre making. Carpet beating is a cleaning trade, left out. |
| Dyeing, bleaching and cloth printing | 21 | 22 / 2 | calico_printing, woollen_silk_dyeing (broader) | Dyeing and finishing cloth. Dyers and cleaners are mostly shop receiving offices. |
| Rope, twine and sailcloth | 13 | 45 / 0 | cordage_shipbuilding (narrower) | Wire rope is under metal goods. |
| Tanning, currying, fur and skin dressing | 58 | 99 / 1 | leather_tanning (broader) | Adds fur and skin dressing, which shared the yards and the hide trade. |
| Clothing, boots and hats | 11 | 7 / 549 | hats_brushes_upholstery (related) | Mostly workshop and outwork trades; counted only where the entry says manufacturer, works or factory. |

### Wood, paper and print

| Industry | OS 1893–95 | Directory | Open Empire 18 | Scope |
|---|---:|---:|---|---|
| Sawmilling, joinery and veneers | 72 | 76 / 0 | hats_brushes_upholstery (related) | Timber merchants' yards are trade and storage and are left out. |
| Cooperage | 14 | 6 / 119 | — | Small coopers are workshops; scale is in the directory tier. |
| Furniture, pianos, brushes and upholstery | 22 | 39 / 1035 | hats_brushes_upholstery (broader) | Mostly workshops, with some large factories (pianos in Camden Town, cabinet works in the East End). |
| Floorcloth and linoleum | 6 | 14 / 17 | — | Painted canvas, linoleum (oxidised linseed oil and cork) and cork cutting. |
| Paper and board making | 4 | 49 / 4 | paper_making (broader) | Adds paper bags, boxes and envelopes. |
| Printing and publishing | 27 | 9 / 1 | — | Plain printers are mostly jobbing shops; scale is in the directory tier. |

### Rubber, glass and building materials

| Industry | OS 1893–95 | Directory | Open Empire 18 | Scope |
|---|---:|---:|---|---|
| India-rubber and gutta-percha | 18 | 61 / 2 | rubber_waterproofing (exact) |  |
| Glass and bottles | 12 | 86 / 0 | glass_ceramics (narrower) |  |
| Pottery, stoneware and terracotta | 7 | 27 / 4 | glass_ceramics (narrower) | Includes clay tobacco pipes. |
| Cement, lime, bricks and artificial stone | 36 | 64 / 7 | glass_ceramics (related) |  |

## Test

- **OS works** (both editions): 2,014. Matched by their own label 1,797 (89%); by the coder's type where the label names no process 91; unplaced 126. Labels matching two industries: 40.
- **Directory works**: 442; matched 344 (78%), two industries 28, unmatched 98.
- **Directory process**: 2,148; matched 2,064 (96%), two industries 25, unmatched 84.
- **Directory workshop**: 1,950; matched 1,899 (97%), two industries 6, unmatched 51.
- **Directory light**: 1,211; matched 260 (21%), two industries 1, unmatched 951.

- The swipe types split cleanly where the labels say what was made: *Chemical* spreads over heavy chemicals, cloth dyeing, manures, paint, glue and matches; *Metal* over founding, metal goods and smelting; *General* over vehicles, furniture and pianos, pottery, food and mineral waters.
- What stays unplaced is mostly generic names with no process in them (*Crown Works*, *Grove Works*, *Bridge Mills*). Those keep the coder's type, or wait for a firm name from the directory.
- The directory's "other manufacturer" tier is mostly left out on purpose: trimmings, fancy boxes, feathers, buttons. These are workshop goods outside the list.

## Decisions for you

1. **Food:** one bucket for preserves, condiments, biscuits and baking (43 OS works), or split it into preserves and condiments versus biscuits and baking?
2. **Chemicals:** heavy chemicals takes dyestuff makers (aniline, orchil, logwood extract). Keep them there, or give them their own industry?
3. **Workshop industries:** keep clothing and furniture in the list as industries, with scale carried by the tier? Or leave them out as trades?
4. **Industries to drop:** sugar refining has 3 works on the 1890s map against 11 on the 1860s map, and pottery and smelting have 4–8. Keep them for the commodity chains, which I'd recommend, or merge them?
5. **Census crosswalk:** which census occupational scheme should the list map to?
