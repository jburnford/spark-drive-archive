"""Change records read from The Economist's annual reviews and the Board of Trade Journal (2026-12-27).

A model read both sources whole (industry_ontology/reading/qwen/) and its findings were used only as leads.
Each record below was then read on the page. Adds to curated_v5_changes.tsv; safe to run again.

    python3 industry_ontology/migration/annual_reviews.py            # add the records
    python3 industry_ontology/migration/annual_reviews.py --check    # also find every quote in the page text (needs build/)
"""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TSV = ROOT / "industry_ontology" / "curated" / "curated_v5_changes.tsv"
SECTIONS = [ROOT / "build" / s / "sections.jsonl" for s in ("econ_history", "botj")]
OTHER = ROOT / "build" / "other_pages"   # text of the few pages cited from other books


def econ(printed, review, head, page):
    return f"The Economist (London), {printed}, Commercial History and Review of {review}, s.v. {head}, scan image {page}"


def botj(printed, about, page, item):
    return f"Board of Trade Journal (London), {printed}, {about}, scan image {page} [{item}]"


B = "sim_great-britain-board-of-trade-board-of-trade-journal_"
CHANGES = [
    dict(case="ship timber", kind="declined", older_label="African oak (African teak) from Sierra Leone, in private shipyards", extent="mostly",
         when_stated="1863", from_year="1863", to_year="1863", date_basis="stated", place="Britain",
         older_after="continued on a small scale: a few deliveries for Government and engineering work, once prices were cut", source_year="1864",
         source_citation=econ("20 February 1864", 1863, "Oak Timber", 17),
         quote="For African oak, as the timber of Sierra Leone is properly called, there has been no use in private shipbuilding",
         check_note="Demand had gone from private yards while the Government still took a little. The report gives no reason, but the next paragraph speaks of doubt whether navy ships would be of wood or iron and of more iron merchant ships. CH046 gives scarcity in the forests instead; both may be true."),
    dict(case="ship timber", kind="persisted", newer_label="East Indian teak, used with iron plates in ships",
         when_stated="1863", from_year="1863", to_year="1863", date_basis="stated", place="Britain", source_year="1864",
         source_citation=econ("20 February 1864", 1863, "East Indian Teake", 17),
         quote="it is not unsatisfactory to report the extensive use of teake in contact with iron plates",
         check_note="Iron ships did not end the use of teak. The teak named came from Moulmein and Rangoon."),
    dict(case="ship timber", kind="declined", older_label="teak in Europe", newer_label="other materials, for the decks of ships", extent="partly",
         when_stated="1913", from_year="1913", to_year="1913", date_basis="stated", place="Europe", reason="price: demand in India, China and Japan",
         older_after="continued: 'practically confined to shipbuilding and rolling-stock exigencies'", source_year="1914",
         source_citation=econ("21 February 1914", 1913, "Teak", 37),
         quote="its use for decking first-class commercial ships is being increasingly curtailed by the substitution of other materials",
         check_note="The report does not name the other materials for 1913."),
    dict(case="rape", kind="declined", older_id="mat:rape_seed", older_label="rape seed in English manufacture", extent="partly",
         when_stated="1890", from_year="1890", to_year="1890", date_basis="stated", place="England", older_after="continued: rape oil was still an industrial oil in 1910 (CH072)",
         source_year="1891", source_citation=econ("21 February 1891", 1890, "Rape and Oilseeds", 16),
         quote="The use of this article in England for manufacturing purposes seems to be rapidly declining",
         check_note="The writer says 'seems' and gives no cause. It places the fall in use, not only in supply. It gives imports of 458,000 quarters in 1889 and 225,000 in 1890; the ledger has about 450,000 and 200,000.", check_result="agrees"),
    dict(case="rape", kind="declined", older_id="mat:rape_seed", older_label="rape seed grown in Belgium", extent="mostly",
         when_stated="1886", from_year="1886", to_year="1886", date_basis="stated", place="Belgium", reason="low prices", older_after="continued on a small scale",
         source_year="1886", source_citation=botj("November 1886", "United States Consul at Antwerp on Belgian agriculture", 56, f"1886_{B}the-board-of-trade-journ_1886-11_1_4"),
         quote="The culture of rape-seed has been almost entirely abandoned on account of the low prices obtained therefor.",
         check_note="Low prices suggest weak demand rather than short harvests, but the consul does not say so."),
    dict(case="olive oil", kind="persisted", newer_id="mat:olive_oil", newer_label="olive oil in the woollen industry",
         when_stated="1909", from_year="1909", to_year="1909", date_basis="printing", place="United Kingdom", source_year="1909",
         source_citation=botj("6 May 1909", "on olive oil in Asia Minor", 19, f"1909_{B}1909-05-06_65_649"),
         quote="The oil is mainly used for the woollen industry, and, in a lesser degree, for machinery purposes, paints and other commercial uses.",
         check_note="Soap is not named among the British uses. The report gives British imports of 18,980 tuns in 1902 and 12,152 in 1908."),
    dict(case="red dye", kind="gained_on", older_label="ready-dyed red cotton yarn, mostly German", newer_label="artificial substitute for cochineal, from Germany", extent="partly",
         when_stated="by 1904", to_year="1904", date_basis="printing", place="Damascus", reason="cheaper to dye the yarn on the spot",
         older_after="continued, reduced: 8,000 bundles, against as much as 25,000 a few years before", source_year="1904",
         source_citation=botj("22 September 1904", "on the yarn and textile trade of Damascus", 29, f"1904_{B}1904-09-22_46_408"),
         quote="the artificial substitute for cochineal imported from Germany enables the Damascene to dye the white yarn red here at much less cost",
         check_note="What lost ground was imported red yarn. The page does not say the dyers had used cochineal before."),
]


def e(case, kind, older, newer, extent, year, printed, head, page, quote, note, place="", reason="", after="", result="not checked", by=False):
    """One record from an annual review. older and newer are 'material id|label', or just a label. `by`: true by then, start not stated."""
    (oi, ol), (ni, nl) = (("mat:" + x.split("|")[0], x.split("|")[1]) if "|" in x else ("", x) for x in (older, newer))
    return dict(case=case, kind=kind, older_id=oi, older_label=ol, newer_id=ni, newer_label=nl, extent=extent, when_stated=f"by {year}" if by else str(year),
                from_year="" if by else str(year), to_year=str(year), date_basis="stated", place=place, reason=reason, older_after=after,
                source_year=printed[-4:], source_citation=econ(printed, year, head, page), quote=quote, check_result=result, check_note=note)


# Second round: the findings on one good taking another's place
CHANGES += [
    e("olive oil", "gained_on", "olive_oil|olive oil", "mineral oils and other cheaper substitutes", "partly", 1884, "21 February 1885", "Olive Oils", 21,
      "The consumption is evidently greatly on the decrease, mineral and other cheaper substitutes taking its place to a large extent.",
      "The review of 1882 (24 February 1883, scan image 24) already speaks of 'the many substitutes in the way of mineral oils'. Ledger, tuns a year on average: about 26,000 in 1869-82 and 20,000 in 1883-99 (1870 and 1895 not read), so the step down falls where the reviews put it. The page does not say which uses were lost.",
      place="London", reason="cheaper", after="continued: still used in the woollen industry in 1909 (CH085)", result="agrees"),
    e("lubricants", "gained_on", "spermaceti|sperm and other fish oils", "lubricating_oils|lubricating oils", "mostly", 1870, "11 March 1871", "Fish Oils", 14,
      "Most descriptions have been comparatively driven out of consumption by the free substitution of lubricating oils, which can be produced at much lower rates.",
      "'This applies more particularly to sperm.' The page does not say what the new oils were made from. The review of 1869 (12 March 1870, scan image 20) already blames dear sperm for 'increased use of substitutes'.",
      place="London", reason="cheaper", after="continued: bottlenose oil was still sold as a substitute for sperm in 1882 (CH052)"),
    e("lubricants", "joined", "other oils on machinery", "lubricating_oils|mineral lubricating oils, from petroleum or shale", "mostly", 1883, "23 February 1884", "Oil Trade", 21,
      "mineral lubricating oils are in universal request, finding their way wherever machinery is in use, and are considered safer than other oils",
      "Written to defend the petroleum trade against a safety bill, so it may overstate. Shale oil was Scottish; petroleum was imported.",
      place="United Kingdom", reason="cheaper and safer from spontaneous combustion", after="continued: olive oil was still used on machinery in 1909 (CH085)", by=True),
    e("lamp oils", "gained_on", "burning oil refined from coal or shale in Britain", "petroleum|American petroleum", "mostly", 1873, "14 March 1874", "Refined Coal Oil", 19,
      "manufacturers found it impossible to compete, and since the month of May it has been almost entirely excluded from English and Irish ports",
      "A home product lost to an imported one for a time: the review of 1875 (11 March 1876, scan image 15) says British refiners had cut their costs and could sell 'at a much lower rate than ever they were before'.",
      place="England and Ireland", reason="low price of American oil; dear coal, labour and chemicals", after="continued, reduced: recovering by 1875"),
    e("petroleum carriage", "gained_on", "casks|barrels", "tank-ships", "mostly", 1887, "18 February 1888", "Russian Petroleum", 18,
      "Almost the whole of the imports for the year have been brought over in tank-ships",
      "Russian oil only. American oil was still counted in barrels that year.", place="London", reason="faster, and no leakage", after="continued for American oil"),
    e("red dye", "gained_on", "old process of Turkey-red dyeing", "alizarine|alizarine, or short process", "partly", 1887, "18 February 1888", "Turkey-red Dyeing", 27,
      "is increasingly wanted, and has too firm a hold now not to be taken into account. In some quarters almost little else is taken",
      "The old process was still in use beside it. The page does not name madder, so it is not evidence about madder at this date.", place="Scotland", reason="the colour was much improved", after="continued"),
    e("building timber", "gained_on", "timber_hewn|hewn timber", "timber_sawn|sawn deals", "mostly", 1871, "16 March 1872", "Timber", 22,
      "hewn timber giving place in nearly all building to sawn deals, and what hewn timber is required being generally Dantzic or Memel for high-class building purposes or for piles",
      "Said of Swedish fir timber on the London market: 2,500 loads came in 1871, against a usual 20,000 or more.", place="United Kingdom", after="continued for high-class building and piles"),
    e("building timber", "gained_on", "timber_sawn|deals and battens", "boards planed and unplaned, ready for use", "partly", 1890, "21 February 1891", "Timber", 18,
      "timber in the log giving place to deals and battens, and the latter in their turn being largely superseded by boards planed and unplaned",
      "The page does not say where the planing was done; for Norway the review of 1868 does (the mills there, scan image 21). The review of 1871 (16 March 1872, scan image 23) already has prepared flooring from Norway driving out battens from Wyburg.",
      place="United Kingdom", after="continued"),
    e("building timber", "declined", "timber_sawn|sawn and planed wood", "other materials, such as ferro-concrete", "partly", 1912, "22 February 1913", "Timber", 33,
      "The continued depression in the building trade and the substitution of other materials for wood in recent years, combined with increased cost of production and keen foreign competition for available supplies, caused a diminution in imports.",
      "Ferro-concrete is named in the review of 1911 (17 February 1912, s.v. Timber), which blames high wood prices.", place="United Kingdom", reason="dear wood", after="continued"),
    e("furniture wood", "gained_on", "rosewood|rosewood", "other lower priced woods", "mostly", 1872, "15 March 1873", "Rosewood", 32,
      "at one time, highly esteemed wood is now being superseded in a great measure by other lower priced woods",
      "The report does not name the other woods.", place="London", reason="price", after="continued, reduced"),
    e("paper", "joined", "rags and esparto", "wood_pulp|wood pulp", "partly", 1871, "16 March 1872", "Wood Pulp", 24,
      "The whole of this large quantity has gone into consumption for paper making, as a kind of mixture with rags and esparto.",
      "About 1,800 tons shipped to London and Hull. An early date for wood pulp in British paper, and as an addition.", place="United Kingdom", after="continued"),
    e("paper", "persisted", "", "esparto|esparto", "", 1888, "16 February 1889", "Esparto", 16,
      "esparto consumption is progressing, and has not been affected by the competition of wood and straw pulps",
      "The year before CH059. The two materials grew together.", place="United Kingdom"),
    e("paper", "supply_shift", "esparto|esparto from Spain", "esparto|esparto from North Africa", "partly", 1909, "19 February 1910", "Esparto", 29,
      "there is little doubt that this description is losing its hold on the market, owing entirely to the wide difference in value between it and the best African",
      "The shift is much older than the report. Ledger, tons: 87,000 from Spain and 57,000 from Algeria, Tunis and Tripoli in 1871; 44,000 and 156,000 in 1885; 61,000 and 156,000 in 1895. Spain kept its trade while Africa took the growth.",
      place="United Kingdom", reason="price", after="continued: 57,000 tons in 1899", result="agrees"),
    e("paper", "declined", "rags|foreign cotton rags", "other cheap fibres", "mostly", 1883, "23 February 1884", "Rags and Fibres", 22,
      "home paper makers are almost independent of foreign rags, having abundant supply of other cheap fibres",
      "The ledger does not bear this out: imports of linen and cotton rags were about 21,000 tons in 1882, 31,000 in 1883 and 41,000 in 1888. The report describes a bad year for rag importers.",
      place="United Kingdom", after="continued", result="conflict"),
    e("linen", "joined", "flax|flax", "hemp|Italian hemp", "partly", 1868, "13 March 1869", "Flax", 32,
      "Italian hemp is already being used to a large extent in England and Ireland in substitution for flax",
      "A swing with price: the review of 1869 (12 March 1870) says the use of substitutes was 'greatly reduced' once flax fell.", place="England and Ireland", reason="flax dear and scarce", after="continued"),
    e("sailcloth", "joined", "flax|flax canvas", "cotton canvas", "partly", 1877, "9 March 1878", "Flax", 19,
      "in some cases, cotton canvas is being used in substitution for flax", "", place="United Kingdom", after="continued: demand for sailcloth 'on the whole' steady"),
    e("sulphuric acid", "gained_on", "brimstone|brimstone (Sicilian sulphur)", "pyrites|pyrites", "mostly", 1876, "10 March 1877", "Chemical Trade", 17,
      "has, to a large extent, displaced sulphur vitriol, but there is still an important and growing demand for both",
      "The next year's review (9 March 1878, scan image 22) says pyrites acid 'can now be used for almost every purpose'. Ledger: brimstone 1,007,503 cwt in 1860, 876,490 in 1876, 431,218 in 1899; pyrites 93,689 tons in 1861, 504,752 in 1876, 701,174 in 1899.",
      place="United Kingdom", after="continued, reduced slowly", result="agrees"),
    e("explosives", "joined", "saltpetre|saltpetre from India", "saltpetre made in Europe from nitrate of soda and muriate of potash", "partly", 1868, "13 March 1869", "Saltpetre", 13,
      "the competition of an European-manufactured article made from nitrate of soda and muriate of potash",
      "One salt from three places: nitrate from the South American coast and potash from Europe made what Bengal had supplied. Filed with explosives, though the page names no use.", place="London market", after="continued: rose again when an earthquake struck the nitrate ports"),
    e("fertilisers", "joined", "mineral_phosphate|mineral phosphates", "basic_slag|basic slag from steel works", "partly", 1887, "18 February 1888", "Chemicals", 11,
      "The utilisation of basic slag, for the sake of its phosphoric acid, continues to increase rapidly on the Continent, and is also being adopted in this country",
      "A waste of home industry added to imported phosphate.", place="Britain", after="continued"),
    e("rubber", "gained_on", "caoutchouc|wild rubber from Para", "caoutchouc|plantation rubber from the East", "partly", 1911, "17 February 1912", "Rubber", 17,
      "the use of the plantation product now successfully extends to many purposes for which it was formerly thought less fitted than the Para varieties",
      "The report singles out tyres, 'which use more rubber than any other single section of the trade'.", place="United Kingdom", after="continued"),
    e("wool", "gained_on", "wool|lustre wools (long English wools)", "wool|finer wools", "mostly", 1882, "24 February 1883", "Wool", 26,
      "Lustre wools have probably been permanently dislodged by their finer rivals", "The same issue puts the loss of Bradford's lustre fabrics down to a change of fashion. 'Probably' is the writer's.", place="Britain", reason="fashion", after="continued, at lower prices"),
    e("wool", "joined", "mohair_alpaca|mohair", "artificial silk", "partly", 1911, "17 February 1912", "Worsted", 49,
      "There is no doubt that artificial silk has operated adversely in relation to mohairs", "Also being put into furnishing cloths.", place="Bradford", reason="cheaper", after="continued"),
    e("copper", "joined", "copper_ore|copper ore and regulus from abroad", "copper from burnt pyrites", "partly", 1872, "15 March 1873", "Copper", 33,
      "The enormous development of the pyrites trade continues to add to our supplies of copper.", "A second use of the pyrites that acid makers burned for sulphur.", place="United Kingdom", after="continued"),
    e("tallow", "supply_shift", "tallow|tallow from Russia (St Petersburg yellow candle)", "tallow|tallow from Australia", "mostly", 1879, "13 March 1880", "Tallow", 17,
      "St Petersburg yellow candle can no longer be taken as our standard, the import, consumption, or prices of such ceasing in any material degree to influence the value of other descriptions",
      "'Australian taking the lead.' Ledger, cwt from Russia and from Australia and New Zealand: 676,417 and 66,621 in 1861; 48,401 and 360,535 in 1879; 3,532 and 1,804,249 in 1895. The United States sent more than either in 1879 (565,881).",
      place="London", after="continued on a very small scale", result="agrees"),
    e("soap fats", "gained_on", "coconut_oil|coconut oil", "tallow|tallow and other soapmaking products", "partly", 1885, "20 February 1886", "Cocoanut Oil", 21,
      "The exceptionally low values of tallow and other soapmaking products seriously crippled the trade in this article.",
      "A swing with price: soap makers moved between fats. The review of 1886 (19 February 1887, scan image 23) says low tallow and kernel oil 'again greatly restricted' coconut oil, which revived only when they hardened in summer and autumn.", place="United Kingdom", reason="tallow very cheap", after="continued"),
    e("soap fats", "gained_on", "cottonseed_oil|pale cotton oil", "other substitutes, not named", "partly", 1907, "22 February 1908", "Cotton Oil", 26,
      "compelling soapmakers, and other large consumers of pale cotton oil, to find other substitutes",
      "Shows cotton oil as an ordinary soap fat before the corner in the Hull market.", place="Hull", reason="speculators cornered the oil", after="continued: prices fell back within the year"),
    e("military leather", "persisted", "", "tanned and curried leather for army boots", "", 1914, "20 February 1915", "Leather", 91,
      "it is hoped the trade will soon know whether chrome leather is in future to be used, or whether there will be a reversion to the old-fashioned tanned and curried leather",
      "The writer says the old leather 'seems on the whole to have given better results in actual wear at the front'. Undecided when written.", place="Britain"),
    dict(case="tanning", kind="gained_on", older_id="mat:mimosa_bark", older_label="wattle bark from Natal", newer_label="mallet bark from Western Australia", extent="partly", when_stated="1905", from_year="1905", to_year="1905",
         date_basis="stated", place="Hamburg", older_after="continued: exports from Natal rose in the year, at lower prices", source_year="1906",
         source_citation=botj("24 May 1906", "on the Natal wattle bark trade", 40, f"1906_{B}1906-05-24_53_495"),
         quote="the mallet bark competition, foreshadowed in last year’s report, practically upset the European markets",
         check_note="About 20,000 tons went to Hamburg. Mallet bark came from Eucalyptus occidentalis in the 'virgin forests' of Western Australia. Not evidence about British tanners."),
    dict(case="camphor", kind="gained_on", older_id="mat:camphor_crude", older_label="natural camphor", newer_label="synthetic camphor", extent="partly", when_stated="1907 to 1909", from_year="1907", to_year="1909",
         date_basis="stated", place="Ceylon", older_after="continued: the price of the synthetic depended on turpentine", source_year="1909",
         source_citation=botj("25 March 1909", "on the crops of Ceylon", 40, f"1909_{B}1909-03-25_64_643"),
         quote="The price has fallen from 400s. to 135s. per cwt. during the last two years owing to the introduction of synthetic camphor.",
         check_note="Seen from a planting colony. The report ties the price of the synthetic to that of turpentine."),
]


# Third round, after Jim Clifford's reading of the timber and soap trades: woodwork came in ready made, and soap makers changed fats with price
CHANGES += [
    e("building timber", "gained_on", "timber_sawn|battens from Norway", "flooring boards and building scantling, planed and dressed at Norwegian mills", "mostly", 1868, "13 March 1869", "Timber", 21,
      "the abolition of all import duties on sawn and manufactured wood has induced the millowners of Norway to prepare and dress their ordinary small timber in the form and shape of flooring and building scantling",
      "Called 'the great and novel feature in foreign shipments', about four million pieces. Logs once cut into battens went to flooring, and battens were cut from smaller trees. This moves the planing from Britain to Norway.",
      place="United Kingdom", reason="import duties on sawn and manufactured wood abolished", after="continued, cut from smaller and poorer trees"),
    e("building timber", "persisted", "", "joinery|joiners' work made up in Britain", "", 1870, "11 March 1871", "Timber", 16,
      "Sawn scantlings, dressed mouldings, architraves, skirting, and finished joiners' work, have not been appreciated in our wholesale trade",
      "Said of foreign goods on the London market; that the work was therefore still done in Britain is our reading. It did not last. The ledger heading house frames, fittings and joiners' work rises from 23,477 pounds in 1871 to 71,797 in 1876 and 271,496 in 1885, "
      "mostly from Sweden at first and from the United States in most years from 1878. Cabinet work joins the heading in 1886, so later values (1,445,495 in 1899) cannot be compared. The ledger does not name doors.",
      place="London"),
    dict(case="soap fats", kind="gained_on", older_id="mat:coconut_oil", older_label="coconut oil in soap", newer_id="mat:palm_kernel_oil", newer_label="palm kernel oil and earth-nut oil", extent="mostly", when_stated="by 1898", to_year="1898",
         date_basis="printing", place="England and the Continent", older_after="continued: still prized for its whiteness and quick process, and the basis of marine soap", source_year="1898",
         source_citation=botj("February 1898", "quoting 'Capital' (Calcutta) on the products of the cocoanut tree", 54, f"1898_{B}the-board-of-trade-journ_1898-02_24_139"),
         quote="as have palm kernel oil and earth-nut oil in the case of soap-making",
         check_note="The writer says 'to a great extent superseded', and also that demand for coconut oil varies with the prices of the other oils it competes with. Written in Calcutta, not by a soap maker."),
    dict(case="candle fats", kind="gained_on", older_id="mat:coconut_oil", older_label="coconut oil in candles", newer_id="mat:palm_oil", newer_label="palm oil, and later other materials", extent="mostly", when_stated="by 1898", to_year="1898",
         date_basis="printing", place="England and the Continent", older_after="continued on a smaller scale", source_year="1898",
         source_citation=botj("February 1898", "quoting 'Capital' (Calcutta) on the products of the cocoanut tree", 54, f"1898_{B}the-board-of-trade-journ_1898-02_24_139"),
         quote="palm oil and subsequently other materials having to a great extent superseded it for this purpose",
         check_note="Says only that this happened since 'former days'. Written in Calcutta."),
    e("soap fats", "gained_on", "oils suitable for soap making, not named", "tallow|tallow", "partly", 1910, "18 February 1911", "Tallow", 28,
      "the increased demand for tallow, owing to the high prices for oils suitable for soap making",
      "The reverse of 1885, when cheap tallow took the place of coconut oil. Tallow in turn reached its highest price since 1883.", place="United Kingdom", reason="oils dear", after="continued"),
]


# Fourth round: the annual reviews of 1895-1899, which reached the OCR on 27-28 December 2026
CHANGES += [
    e("building timber", "gained_on", "timber_sawn|battens from Sweden", "prepared boards, planed in Swedish mills before shipment", "partly", 1897, "19 February 1898", "Timber", 17,
      "The Swedish production of batten sizes is now largely reserved for conversion into prepared boards before shipment.",
      "The writer ties this to 'the multiplication of planing mills, especially in Sweden', and says battens were becoming dear against deals as a result. CH114 has the same for Norway in 1868.", place="United Kingdom", after="continued, scarcer"),
    e("building timber", "gained_on", "whitewood and the lowest redwood from the Baltic", "american_spruce|spruce from Canada", "partly", 1897, "19 February 1898", "Timber", 17,
      "The way in which all British markets for foreign whitewood, and for the lowest classes of redwood, have been influenced and spoilt by the greatly increased supplies of Canadian spruce",
      "The review of 1898 (18 February 1899, scan image 15) blames the same competition for a fall in Swedish prices. Baltic is our reading of 'foreign'. In the ledger Canada's share of sawn fir by value hardly moved (26% in 1890, 28% in 1897, 26% in 1899): it grew with the whole trade.",
      place="United Kingdom", after="continued: Sweden still sent as much as Canada"),
    e("furniture wood", "joined", "mahogany|mahogany from Central America, Mexico and the West Indies", "mahogany|mahogany from Africa", "partly", 1897, "19 February 1898", "Mahogany", 17,
      "A special feature in the import last year was the heavy increase in shipments from Africa, which adversely affected other descriptions", "In the ledger African origins sent under 1% of mahogany by value in 1890, 31% in 1895, 36% in 1897 and 45% in 1899, mostly from the Gold Coast and French West Africa, and from Lagos in 1899. That the 'other descriptions' were American is from the ledger, not the page.",
      place="United Kingdom", after="continued", result="agrees"),
    e("tanning", "joined", "tanned goat skins", "chrome-tanned goat skins", "partly", 1897, "19 February 1898", "Leather", 14,
      "America still leads in this department, but the merits of the product are gaining a share of appreciation both here and on the Continent.",
      "The review adds that chrome tanning raised the demand for goat skins in the hair. The review of 1898 found fears for the East Indian tanned goat skin trade borne out only by less trade with America.", place="United Kingdom", after="continued"),
    e("blue dye", "persisted", "", "indigo|indigo", "", 1895, "22 February 1896", "Indigo", 15,
      "although it is certain that substitutes have in late years largely displaced Indigo in certain classes of trade, the article still holds its ground in the more important branches",
      "The substitutes are not named. The review of 1898 (18 February 1899, scan image 13) speaks of a 'scare caused by the reported discovery of an efficient substitute', synthetic indigo, but puts the fall in price mainly down to too large crops.", place="United Kingdom"),
    e("potash", "joined", "caustic potash made by the old process", "caustic_potash|caustic potash made by electrolysis", "partly", 1896, "20 February 1897", "Chemicals", 12,
      "the higher strengths of the latter article being now more freely produced by electrolysis", "'The latter article' is caustic potash. The review of 1898 says makers by the old process had been 'rather scared' by it.", place="United Kingdom", after="continued"),
    e("soap alkali", "persisted", "", "soda made by the Leblanc process", "", 1899, "17 February 1900", "Chemicals", 12,
      "the Leblanc process appears latterly to have taken a new lease of life; the ammonia soda process pursues an even course, unaffected, apparently, by any competing method",
      "The same sentence says electrolysis 'continues to gain ground'. Three processes side by side in 1899. The page gives no reason; bleaching powder, a Leblanc product, had risen from 4l. 5s. to 6l. since June.", place="United Kingdom"),
    e("nitrogen manures", "joined", "nitrate_of_soda|nitrate of soda", "sulphate_of_ammonia|sulphate of ammonia, now also from blast furnaces", "partly", 1896, "20 February 1897", "Chemicals", 12,
      "The production of sulphate of ammonia has been increasing, with the large quantities now turned out from the blast-furnaces, and a determined effort is being made to increase its use as a fertiliser in place of nitrate of soda",
      "An effort, not a result: the review of 1898 (scan image 11) says nitrate 'now holds the nitrogen field both in importance of quantity and in cheapness'.", place="United Kingdom", reason="better value at present prices", after="continued, still ahead in 1898"),
    e("prussiate", "joined", "", "prussiate_of_potash|prussiates of potash and soda made from gas refuse", "partly", 1896, "20 February 1897", "Chemicals", 12,
      "the decline of about 2½d per lb in values of prussiates of potash and soda, caused through over-production from gas refuse", "The older way of making them is not named on the page.", place="United Kingdom"),
    e("cordage", "joined", "hemp|Manila hemp", "Mauritius and New Zealand hemp", "partly", 1898, "18 February 1899", "Hemp", 12,
      "Considerable purchases have been made of Mauritius hemp by manufacturers who, in ordinary years, ignore it altogether.",
      "The next paragraph says dear Manila also gave 'more scope to the New Zealand hemp growers'. A swing with price during the war in the Philippines, not a lasting change.", place="United Kingdom", reason="Manila hemp dear", after="continued as the main fibre"),
    e("fish oils", "gained_on", "fish_oil|low quality fish oils", "cottonseed_oil|cotton oil", "partly", 1896, "20 February 1897", "Fish Oils", 16,
      "The low price of cotton oil has considerably interfered with the trade in low quality fish oils", "The better seal and whale oils kept their price.", place="London", reason="cotton oil cheap", after="continued"),
    e("fish oils", "supply_shift", "fish_oil|medium qualities of other fish oils", "fish_oil|fish oil from Japan, in tank steamers", "mostly", 1895, "22 February 1896", "Fish Oils", 18,
      "This description of oil has supplanted to a great extent the medium qualities of other fish oils", "Shipments from Japan fell off again in 1896 (20 February 1897, scan image 16). Seal and whale oils were not affected.", place="London", after="continued"),
    e("paper", "persisted", "", "esparto|esparto", "", 1897, "19 February 1898", "Esparto", 15,
      "That it has not only survived, but, in point of quantity, recovered nearly its fullest former vigour, is a proof of its commercial vitality, and capacity of adjustment to new conditions.",
      "Written by a broker in the trade. It survived wood pulp by getting cheaper: Spanish from 8l. 12s. 6d. in 1883 to between 4l. 10s. and 5l. 7s. 6d. a ton. Scotland used 113,399 tons, over half the import.", place="United Kingdom"),
    e("ship materials", "gained_on", "iron in new ships", "steel in new ships", "mostly", 1895, "22 February 1896", "Shipbuilding", 24,
      "No iron sailing vessel appears to have been launched during the year.",
      "Lloyd's Register figures for the United Kingdom: 98.8% of new steam tonnage was steel and 1.2% iron, mostly trawlers. Of new sailing tonnage 97% was steel and 3% wood. New ships only: older iron and wooden ships were still at sea.", place="United Kingdom", after="continued in trawlers"),
    e("rape", "supply_shift", "rape_oil|rape oil pressed in England", "rape_oil|rape oil from abroad", "mostly", 1897, "19 February 1898", "Rape Oil", 16,
      "The supply of English-made oil has, however, again fallen far short of requirements, and the trade has, as is now unfortunately the rule, to depend chiefly upon foreign importations",
      "Bears on CH083: less rape seed used in England need not mean less rape oil used.", place="United Kingdom", after="continued"),
    e("tallow", "persisted", "", "tallow|tallow from Russia (P.Y.C., Petersburg yellow candle)", "", 1896, "20 February 1897", "Tallow", 16,
      "P.Y.C., which is quite a special article, and only used now in small quantities", "The last of the shift in CH108. Priced at 48s. against 21s. to 22s. for fine mutton tallow.", place="London"),
    e("jute", "joined", "jute_yarn|jute yarn spun in Dundee", "jute_yarn|jute yarn spun in Calcutta", "partly", 1896, "20 February 1897", "Jute", 25,
      "the introduction for the first time of Calcutta jute yarn for sale to manufacturers here", "The writer thought it 'not likely to become a permanent factor of the trade'.", place="Dundee", reason="Dundee yarn dear", after="continued"),
    e("silk", "gained_on", "raw_silk|raw silk from Bengal", "raw_silk|raw silk from Canton, filature reeled", "mostly", 1898, "18 February 1899", "Silk", 15,
      "The bulk of the Canton silk is now filature reeled, and in this shape has very largely taken the place of Bengals",
      "Two years earlier the same review had Canton silk so poor that 'manufacturers have no inducement to resume its use', and Bengal in favour (20 February 1897, scan image 17). The change was in the reeling, and Bengal could not supply enough.", place="United Kingdom", reason="better reeling; short supply from Bengal", after="continued"),
    e("ship timber", "supply_shift", "wood_and_timber_hewn_teak|teak from Burma", "wood_and_timber_hewn_teak|teak from Bangkok", "partly", 1895, "22 February 1896", "Teak", 19,
      "although consumers continue to find the Burmah shipments more reliable for shipbuilding and other constructive purposes, a very sensible difference in price will often cause the substitution of the cheaper wood",
      "It did not last. In the ledger Siam sent 23% of teak by value in 1895, 13% in 1897 and 2% in 1899; Burma 73%, 78% and 87%.", place="United Kingdom", reason="cheaper", after="continued, still the main supply", result="agrees"),
    e("linseed", "joined", "linseed|linseed from India", "linseed|linseed from the River Plate", "partly", 1895, "22 February 1896", "Linseed", 17,
      "The La Plata crop fully made up for the deficiency in the East",
      "Short crops in India. The ledger has Argentina at about 8% of linseed by value in 1893, 36% in 1895, 22% in 1897 and 18% in 1899, with India ahead again by 1898: a swing between harvests that left a larger Argentine share.", place="United Kingdom", reason="short crops in India", after="continued", result="agrees"),
    e("building frames", "joined", "brick walls", "rolled steel beams and steel frames", "partly", 1899, "17 February 1900", "Engineering", 21,
      "the construction of modern hotels and warehouses in this way as independent steel structures enclosed by brick walls is becoming more frequent", "That brick walls had carried the load before is our reading.", place="United Kingdom", after="continued as the outer wall"),
]


# African mahogany, followed through the other layers after the review of 1897 pointed to it
CHANGES += [
    dict(case="furniture wood", kind="introduced", newer_id="mat:mahogany", newer_label="mahogany from the Gold Coast", when_stated="1891", from_year="1891", to_year="1891", date_basis="stated",
         place="Gold Coast", source_year="1924", source_citation="S. J. Duly, Timber and Timber Products (The Resources of the Empire, vol. II; London, 1924), p. 89",
         quote="It began in the year 1891, when 112,000 cubic feet were exported.",
         check_note="Written a generation later, but earlier figures bear it out. Ledger, mahogany from the Gold Coast: 45 pounds in 1890, 11,305 in 1891, 36,246 in 1892, 150,455 in 1899. "
                    "Morel (1902, p. 366) gives West African mahogany landed at Liverpool as 259,000 superficial feet in 1890 and 1,600,000 in 1891. Duly says small samples went in the three years before. "
                    "The wood is Khaya and Entandrophragma, not American mahogany (Swietenia).", check_result="agrees"),
    dict(case="furniture wood", kind="joined", older_id="mat:mahogany", older_label="mahogany from the Gold Coast", newer_id="mat:mahogany", newer_label="mahogany from the Ivory Coast", extent="partly",
         when_stated="1896", from_year="1896", to_year="1896", date_basis="stated", place="Ivory Coast", older_after="continued", source_year="1897",
         source_citation=botj("August 1897", "quoting the 'Quinzaine Coloniale' on the Ivory Coast", 93, f"1897_{B}the-board-of-trade-journ_1897-08_23_133"),
         quote="the exportation of mahogany is becoming an important industry on the Ivory Coast",
         check_note="Mainly from Assinie and Grand Bassam, 'cut by the natives', and bought by England and Germany. The Gold Coast as the older source is from the ledger, which has French West Africa at 50,299 pounds in 1896 and 127,481 in 1897. "
                    "Urquhart lists mahogany at no African port in 1892, and at Assinie, Grand Bassam, Grand Lahou, Sassandra, Lagos, Forcados and Cape Lopez in 1910.", check_result="agrees"),
    dict(case="furniture wood", kind="declined", older_id="mat:mahogany", older_label="mahogany from the Gold Coast", extent="partly", when_stated="1901", from_year="1901", to_year="1901", date_basis="stated",
         place="Gold Coast", reason="workers drawn to the gold mines and the railway; the Ashanti War", older_after="continued: over 3,000,000 cubic feet in 1917 (Duly 1924, p. 89)", source_year="1902",
         source_citation="E. D. Morel, Affairs of West Africa (London, 1902), ch. XXI, p. 205",
         quote="In the Gold Coast the falling off which has occurred is due, in the first place, to labour being attracted from the timber to the gold-mining industry, and to the needs of railway construction.",
         check_note="A check, not an end. Merchants also blamed high freights. Morel names Axim, Twin Rivers, Sekondi and Chama as the Gold Coast centres, and says logs were shipped both by European merchants and by African merchants on commission."),
]


def main():
    if "--check" in sys.argv:
        text = "\n".join(json.loads(l)["text"] for f in SECTIONS for l in open(f, encoding="utf-8"))
        text += "\n" + "\n".join(f.read_text(encoding="utf-8") for f in OTHER.glob("*.txt"))
        flat = " ".join(text.split())
        missing = [c["quote"] for c in CHANGES if c["quote"] not in flat]
        print(f"{len(CHANGES) - len(missing)}/{len(CHANGES)} quotes found on the page", *missing, sep="\n")
        if missing:
            sys.exit(1)
    with open(TSV, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        cols, rows = rd.fieldnames, list(rd)
    have, last, added = {r["quote"] for r in rows}, max(int(r["change_id"][2:]) for r in rows), 0
    links = {l["link_id"]: l for l in csv.DictReader(open(TSV.with_name("curated_v5_links.tsv"), encoding="utf-8", newline=""), delimiter="\t")}
    held = json.load(open(TSV.parents[1] / "benchmark" / "holdout_v1.json", encoding="utf-8"))["held_out_links"]
    reserved = {(links[i]["process_id"], m) for i in held if i in links for m in links[i]["material_ids"].split("; ")}
    for c in CHANGES:
        if c["quote"] in have or any((c.get("process_id", ""), c.get(k, "")) in reserved for k in ("older_id", "newer_id")):
            continue   # there already, or kept for the held-out test
        last, added = last + 1, added + 1
        rows.append({**dict.fromkeys(cols, ""), "change_id": f"CH{last:03d}", "first_printed": c["source_year"], "check_result": "not checked", **c})
    with open(TSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{added} added, {len(rows)} change records")


if __name__ == "__main__":
    main()
