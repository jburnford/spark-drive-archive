# CUST 4 (1899) flows and the ports Urquhart (1910) says export the same goods

Made by `scripts/link_cust4_urquhart_ports.py`. See README.md (section *Supplying ports*) for the method.

The 1899 ledger, lines mapped to a commodity, without the abstract for all countries: 7,206 flows (origin and commodity), £483,024,191 declared value, from 112 origins.

## Coverage by value

| link_status | value | share |
|---|---:|---:|
| ports_found | £456,073,037 | 94.4% |
| no_port_exports_it | £24,381,285 | 5.0% |
| ports_without_export_lists | £876,408 | 0.2% |
| region_without_ports | £0 | 0.0% |
| no_urquhart_ports | £1,693,461 | 0.4% |

| strongest match | value | share |
|---|---:|---:|
| same_concept | £147,747,784 | 30.6% |
| same_commodity | £20,190,599 | 4.2% |
| includes_kind | £6,767,846 | 1.4% |
| term_covers_group | £45,372,175 | 9.4% |
| same_group | £196,757,439 | 40.7% |
| term_covers_sector | £17,311,720 | 3.6% |
| residual_heading_in_group | £21,925,474 | 4.5% |
| none | £26,951,154 | 5.6% |

Origins with no port in Urquhart: Channel Islands (£1,526,618); Madeira (£64,444); Gibraltar (£48,805); Whale Fisheries:- Northern (£35,592); Western coast of Africa not particularly designated (£11,316); Western Coast of Africa not particularly designated (£4,327); Spanish Possessions in Western Africa (Including Fernando Po) (£2,113); St. Helena (£246)

## The largest flows

The fifty largest flows by declared value, with the ports Urquhart names as exporting the same concept, or goods of its group (strong evidence). *Share* is the flow's share of all UK imports of the commodity.

| origin | commodity | value | share | match | ports (strong evidence) |
|---|---|---:|---:|---|---|
| United States of America: Ports on the Atlantic | Cotton Raw | £19,163,530 | 69% | same_concept | Boston | Brunswick | Fernandina | Galveston | Mobile | New Orleans | New York | Newport News | Norfolk | Pensacola | Philadelphia | Port Arthur | Sabine | Savan |
| United States of America: Ports on the Atlantic | Wheat | £9,696,331 | 44% | same_concept | Baltimore | Boston | Buffalo | Chicago | Galveston | Mobile | New Orleans | New York | Newport News | Norfolk | Pensacola | Philadelphia | Port Arthur | Portlan |
| United States of America: Ports on the Atlantic | Wheat Meal and Flour | £8,365,704 | 78% | term_covers_group | Baltimore | Boston | Buffalo | Chicago | Galveston | Mobile | New Orleans | New York | Newport News | Norfolk | Pensacola | Philadelphia | Port Arthur | Portlan |
| United States of America: Ports on the Atlantic | Indian Corn or Maize | £8,105,167 | 63% | same_commodity | Baltimore | Boston | Buffalo | Chicago | Galveston | Mobile | New Orleans | New York | Newport News | Norfolk | Pensacola | Philadelphia | Port Arthur | Portlan |
| Egypt | Cotton Raw | £7,743,611 | 28% | same_group | Alexandria | Damietta | Port Said | Port Sudan | Suakin |
| Denmark (including Iceland and Greenland) | Butter | £7,553,436 | 44% | same_concept | Aalborg | Aarhuus | Assens | Bornholm | Copenhagen (Kjöbenhavn) | Elsinore | Esbjerg | Fredericia | Frederikshavn | Horsens | Kolding | Korsör | Nakskov | Nybor |
| France | Silk Manufactures Broad Stuffs of Silk or Satin | £6,768,856 | 84% | same_group | Boulogne | Calais | Dieppe | Havre |
| Germany | Sugar Other Sorts including Sugar Candy | £6,663,791 | 71% | same_group | Brake | Bremen | Danzig | Hamburg | Itzehoe | Königsberg | Lübeck | Stettin | Stralsund | Wismar |
| United States of America: Ports on the Atlantic | Bacon | £6,552,180 | 63% | same_group | Boston | Buffalo | New York | Philadelphia |
| United States of America: Ports on the Atlantic | Beef Fresh | £5,711,525 | 78% | same_group | Boston | Buffalo | New York | Philadelphia |
| Australasia: New South Wales | Wool Sheep and Lambs | £5,692,949 | 24% | same_group | Newcastle | Norfolk Island | Sydney |
| United States of America: Ports on the Atlantic | Oxen and Bulls | £5,522,666 | 65% | term_covers_group | Boston | Mobile | New York | Portland (Maine) |
| Bengal | Tea | £5,400,385 | 51% | same_concept | Calcutta | Chittagong |
| France | Woollen Manufactures | £4,717,126 | 75% | same_group | Boulogne | Calais | Dieppe | Havre |
| Spain | Iron Ore Including Chrome | £4,598,636 | 86% | same_concept | Agua Amarga | Aguilas | Almeria | Cartagena | Castro Urdiales | Corunna | Garrucha | Gijon | Huelva | Marbella | Mazarron | Motril | Málaga | Parazuelos | Pasag |
| Sweden | Wood and Timber Fir - Sawn or Split, Planed or Dressed | £4,399,748 | 28% | term_covers_group | Falkenburg | Figeholm | Gefle | Halmstad | Hernosand | Hudiksvall | Kalmar | Karlstad | Ljusne | Neder Calix | Norrköping | Norrtelje | Ornskoldsvik | Pataholm  |
| Australasia: New Zealand | Wool Sheep and Lambs | £4,343,592 | 18% | same_group | Auckland | Bluff Harbour | Chatham Islands | Dunedin | Foxton | Gisborne | Mokau River | Napier | Nelson | Oamaru | Opunake | Patea | Picton | Port Lyttelton |  |
| Cape of Good Hope | Precious Stones Diamonds | £4,115,582 | 100% | same_concept | Cape Town (Table Bay) | Port Elizabeth (Algoa Bay) |
| Canada: Ports on the Atlantic | Wood and Timber Fir - Sawn or Split, Planed or Dressed | £4,087,074 | 26% | term_covers_group | Annapolis Royal | Bathurst | Bridgewater | Buctouche | Caraquet | Chicoutimi | Cocagne | Dalhousie | Digby | Gaspé | Grand Pabos | Halifax | Hantsport | Jordan  |
| Russia: Northern Ports | Wood and Timber Fir - Sawn or Split, Planed or Dressed | £4,050,710 | 26% | term_covers_group | Archangel | Björneborg | Cronstadt And St. Petersburg | Fredrikshamn | Gamla Carleby | Hangö | Libau | Lovisa | Narva | Nye Carleby | Nystad | Onega | Pernau |  |
| United States of America: Ports on the Atlantic | Hams | £3,781,007 | 92% | same_group | Boston | Buffalo | New York | Philadelphia |
| France | Silk Manufactures Unenumerated | £3,740,864 | 85% | residual_heading_in_group |  |
| Ceylon | Tea | £3,730,936 | 35% | same_concept | Colombo | Point De Galle |
| Argentine Republic (including the Atlantic Coast of Patagonia) | Wheat | £3,622,063 | 16% | same_concept | Bahia Blanca | Baradero | Buenos Aires | Campana | Colastiné | Diamante | Parana | Port Madryn | Rosario De Santa Fé | San Lorenzo And Puerto San Martin | San N |
| Bengal | Jute | £3,595,833 | 98% | same_concept | Chittagong |
| Brazil | Caoutchouc | £3,089,499 | 52% | same_commodity | Cameta | Ceára | Maceió | Natal | Pará | Santos |
| United States of America: Ports on the Atlantic | Tobacco Unmanufactured Unstemmed | £3,054,129 | 86% | same_group | Baltimore | New York | Newport News | Norfolk | Pensacola | Philadelphia |
| Canada: Ports on the Atlantic | Cheese | £3,014,211 | 55% | same_concept | Halifax |
| Australasia: Victoria | Wool Sheep and Lambs | £2,966,297 | 13% | same_group | Geelong | Melbourne | Port Fairy | Portland | Warrnambool |
| Denmark (including Iceland and Greenland) | Bacon | £2,945,757 | 28% | same_concept | Aarhuus | Bornholm | Copenhagen (Kjöbenhavn) | Elsinore | Esbjerg | Faaborg | Frederikshavn | Kolding | Nyborg | Randers | Reykjavik |
| United States of America: Ports on the Atlantic | Lard | £2,909,122 | 95% | same_concept | Boston | Brunswick | Buffalo | New Orleans | Norfolk |
| United States of America: Ports on the Atlantic | Petroleum Illuminating | £2,707,892 | 76% | same_group | Boston | Buffalo | Mobile | New York | Newport News | Norfolk | Pensacola | Perth Amboy | Philadelphia | Texas City |
| United States of America: Ports on the Atlantic | Machinery Manufactures | £2,609,364 | 77% | same_concept | Boston | Buffalo | New York | Wilmington (Del.) |
| Germany | Sugar Unrefined Beetroot | £2,522,393 | 54% | same_group | Brake | Bremen | Danzig | Hamburg | Itzehoe | Königsberg | Lübeck | Stettin | Stralsund | Wismar |
| Australasia: New Zealand | Mutton Fresh | £2,491,404 | 46% | same_group | Auckland | Bluff Harbour | Dunedin | Gisborne | Napier | Oamaru | Patea | Picton | Port Lyttelton | Tauranga | Timaru | Waitara Harbour | Wanganui | Wellington |
| Cape of Good Hope | Wool Sheep and Lambs | £2,426,183 | 10% | same_group | Cape Town (Table Bay) | East London | Hondeklip Bay | Mossel Bay | Port Alfred | Port Elizabeth (Algoa Bay) | Port St. Johns |
| Straits Settlements | Tin in Blocks Ingots Bars or Slabs | £2,409,615 | 73% | same_concept | Penang | Singapore |
| Holland | Margarine | £2,379,044 | 93% | same_concept | Dordrecht |
| France | Goods Unenumerated Manufactured | £2,284,972 | 25% | term_covers_sector |  |
| United States of America: Ports on the Atlantic | Goods Unenumerated Manufactured | £2,221,553 | 25% | residual_heading_in_group |  |
| United States of America: Ports on the Pacific | Wheat | £2,115,869 | 10% | same_concept | Astoria | Monterey | Port Townsend | Portland (Oregon) | San Diego Harbour | San Francisco | Seattle | Tacoma | Umpqua River |
| United States of America: Ports on the Atlantic | Leather Dressed | £2,084,926 | 52% | same_group | New York | Wilmington (Del.) |
| Russia: Southern Ports | Barley | £1,958,677 | 40% | same_concept | Anakria | Anapa | Batoum | Berdiansk | Eupatoria | Ghenitch | Horli | Kertch | Kherson | Mariupol | Nicolaieff | Novorossiisk | Odessa | Otchemtchyry | Poti | R |
| France | Wine in Bottles Sparkling Champagne | £1,940,350 | 100% | same_group | Ajaccio | Bastia | Blaye | Bordeaux and Pauillac | Boulogne | Calais | Cette | Dieppe | Havre | Hennebont | Honfleur | La Ciotat | La Rochelle | Marennes | Mars |
| Spain | Oranges | £1,919,035 | 88% | same_concept | Adra | Aguilas | Algeciras | Alicante | Almeria | Burriana | Cadiz | Castellon De La Plana | Corunna | Cullera | Denia | Estepona | Garrucha | Gijon | Huelva |  |
| Bombay | Wheat | £1,909,152 | 9% | same_concept | Bombay | Karachi | Surat |
| France | Butter | £1,908,848 | 11% | same_concept | Bordeaux and Pauillac | Boulogne | Carentan | Cherbourg | Dieppe | Honfleur | Isigny | Landerneau | Morlaix | Rouen | St. Malo And St. Servan | St. Nazaire | St |
| United States of America: Ports on the Atlantic | Oats | £1,841,347 | 44% | term_covers_group | Baltimore | Boston | Buffalo | Chicago | Galveston | Mobile | New Orleans | New York | Newport News | Norfolk | Pensacola | Philadelphia | Port Arthur | Portlan |
| Egypt | Cotton Seeds | £1,839,921 | 90% | same_concept | Alexandria | Port Said | Port Sudan |
| Canada: Ports on the Atlantic | Wheat | £1,801,953 | 8% | same_group | Halifax | Montreal | Quebec |

## Commodities

The thirty largest commodities, and the share of their value whose origin has at least one port that Urquhart names as exporting the concept or goods of its group.

| commodity | UK imports | with strong evidence |
|---|---:|---:|
| Cotton Raw | £27,672,396 | 100% |
| Wool Sheep and Lambs | £23,714,861 | 98% |
| Wheat | £22,271,716 | 100% |
| Butter | £17,213,606 | 95% |
| Wood and Timber Fir - Sawn or Split, Planed or Dressed | £15,603,740 | 98% |
| Indian Corn or Maize | £12,918,025 | 100% |
| Wheat Meal and Flour | £10,700,955 | 100% |
| Tea | £10,620,127 | 98% |
| Bacon | £10,399,664 | 93% |
| Sugar Other Sorts including Sugar Candy | £9,417,758 | 100% |
| Goods Unenumerated Manufactured | £8,980,956 | 0% |
| Oxen and Bulls | £8,470,767 | 100% |
| Silk Manufactures Broad Stuffs of Silk or Satin | £8,042,123 | 100% |
| Beef Fresh | £7,345,264 | 98% |
| Woollen Manufactures | £6,283,992 | 99% |
| Caoutchouc | £5,929,435 | 83% |
| Cheese | £5,503,025 | 75% |
| Mutton Fresh | £5,439,917 | 100% |
| Iron Ore Including Chrome | £5,374,888 | 99% |
| Eggs | £5,014,402 | 99% |
| Barley | £4,949,332 | 100% |
| Sugar Unrefined Beetroot | £4,672,308 | 97% |
| Silk Manufactures Unenumerated | £4,390,828 | 0% |
| Skins Furs Pelts Unenumerated Other Sorts | £4,362,593 | 12% |
| Leather Undressed | £4,310,895 | 47% |
| Copper Unwrought | £4,277,377 | 99% |
| Oats | £4,199,724 | 100% |
| Precious Stones Diamonds | £4,115,582 | 100% |
| Hams | £4,093,894 | 93% |
| Leather Dressed | £4,009,056 | 80% |
