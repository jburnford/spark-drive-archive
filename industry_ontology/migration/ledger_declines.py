"""Explain falls the CUST 4 ledgers show (user, 2026-12-26). Rerunnable: a second run changes nothing.

    python3 industry_ontology/migration/ledger_declines.py

A screen of every CUST 4 heading found long declines the ontology did not explain. CH031-CH042 are from the
Encyclopaedia Britannica, 11th ed. (1910-11), and give the cause its articles state; CH043-CH050 are from the sources cited. The check notes say what the ledgers
show. A ledger shows the shape of a fall in imports: never its cause, and never what was still used at home.
Also corrects CH010's note: the article's figures for indigo are values in pounds sterling, not weights.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "curated" / "curated_v5_changes.tsv"
A = {  # article: volume, pages, id
    "ALIZARIN": ("1", "673-674", "01-0715-eac9d0"), "BORAX": ("4", "243", "04-0258-569614"),
    "CANARY ISLANDS": ("5", "172-174", "05-0185-4d6f22"), "COCHINEAL": ("6", "621", "06-0642-5e71e1"),
    "DYEING": ("8", "744-755", "08-0771-eba11d"), "LIGHTHOUSE": ("16", "627-651", "16-0647-420571"),
    "MANURES AND MANURING": ("17", "610-618", "17-0627-e703f1"), "SILK": ("25", "96-107", "25-0112-420571"),
    "WHALEBONE": ("28", "570", "28-0590-307aa0"), "WHALE-FISHERY": ("28", "570-573", "28-0590-c59325")}
F = ["change_id", "case", "kind", "process_id", "older_id", "older_label", "newer_id", "newer_label", "extent", "when_stated",
     "from_year", "to_year", "date_basis", "place", "reason", "older_after", "article", "quote", "check_result", "check_note"]
S = [
 ("CH031", "red dye", "declined", "", "mat:cochineal", "cochineal", "mat:coal_tar_dyes", "azo scarlets", "mostly", "by 1911", "", "1911", "printing", "", "azo scarlets from coal tar",
  "continued, reduced: 'still pursued'", "DYEING",
  "The rearing of cochineal was once a large and important industry, and although still pursued, it has seriously declined, in consequence of the discovery of the azo scarlets derived from coal-tar.",
  "agrees", "Ledger: about 55,000 cwt at the peak in 1871, under 4,000 cwt in 1899."),
 ("CH032", "red dye", "declined", "", "mat:cochineal", "cochineal from the Canary Islands", "", "sugar-cane, later bananas and other crops", "mostly", "later 19th century", "1873", "1900", "stated", "Canary Islands", "",
  "supplanted on the land by sugar-cane, then by bananas, tomatoes, potatoes and onions", "CANARY ISLANDS",
  "This industry declined in the later years of the 19th century, and was supplanted by the cultivation of sugar-cane, and afterwards of bananas, tomatoes, potatoes and onions.",
  "agrees", "'This industry' is the production of cochineal, which took the place of vines after the grape disease of 1853. The newer things are crops on the same land, not dyes. Ledger imports from all places fall in the same years."),
 ("CH033", "red dye", "persisted", "", "", "", "mat:cochineal", "cochineal for lake and carmine", "partly", "by 1911", "", "1911", "printing", "", "",
  "", "COCHINEAL",
  "a natural dye-stuff used for the production of scarlet, crimson, orange and other tints, and for the preparation of lake and carmine",
  "agrees", "The dye trade shrank, but the pigments made from cochineal were still described as current."),
 ("CH034", "guano", "declined", "", "mat:peruvian_guano", "Peruvian guano", "", "", "mostly", "by 1911", "", "1911", "printing", "Peru", "the deposits were exhausted",
  "continued, reduced: some fresh deposits still forming", "MANURES AND MANURING",
  "This material, though once a name to conjure with, has now not much more than an academic interest, owing to the rapid exhaustion of the supplies.",
  "agrees", "A supply that ran out, not one given up. Ledger (guano of all kinds): over 230,000 tons in 1863, under 27,000 tons in 1899."),
 ("CH035", "guano", "gained_on", "", "mat:peruvian_guano", "nitrogenous guano", "mat:phosphatic_guano", "phosphatic guano", "mostly", "by 1911", "", "1911", "printing", "", "the richer deposits were worked out",
  "continued, reduced", "MANURES AND MANURING",
  "so that the highly nitrogenous guanos were no longer forthcoming and deposits more phosphatic in character took their place",
  "unclear", "The ledgers enter guano in one line, so they cannot show the change of kind."),
 ("CH036", "silk", "supply_shift", "", "mat:raw_silk", "Eastern silk landed at London", "mat:raw_silk", "Eastern silk landed at Genoa and Marseilles", "partly", "after 1860", "1860", "1911", "stated", "London", "continental demand",
  "continued, reduced", "SILK",
  "Up to the year 1860 the bulk of the silks from the East was shipped to London, but subsequently, owing to the importance of continental demands, a large portion of the supplies has been unshipped at Genoa and Marseilles",
  "agrees", "The article warns that the fall in raw silk imports does not measure the fall in British silk making, since London had been the centre of distribution. Ledger: raw silk falls from the 1860s to the 1890s."),
 ("CH037", "silk", "supply_shift", "", "mat:raw_silk", "raw silk from Bengal", "mat:raw_silk", "raw silk from Japan", "mostly", "after 1857", "1857", "1911", "stated", "", "preferred to native-reeled Bengal silk",
  "continued, reduced: only the best European filatures of Bengal", "SILK",
  "In 1857 commenced the exportation of Japan silk, which became so fierce a competitor with Bengal silk as gradually to displace it in favour",
  "not checked", "The ledger imports of raw silk by origin have not been compared with this."),
 ("CH038", "whale products", "gained_on", "proc:umbrella_making", "mat:whale_fins", "whalebone", "", "flexible steel", "mostly", "by 1911", "", "1911", "printing", "", "",
  "continued: whalebone 'still in large demand among dressmakers and milliners'", "WHALEBONE",
  "It has been found practicable to employ flexible steel for several purposes to which whalebone was formerly applied, especially in the umbrella and corset industries, in which steel is now almost exclusively used.",
  "agrees", "The article gives no date for the change. It is a change in corsets and umbrellas, not in every use."),
 ("CH039", "whale products", "declined", "", "mat:whale_fins", "whalebone", "", "", "mostly", "by 1911", "", "1911", "printing", "", "less whaling",
  "continued, scarce and dear: upwards of £2,000 a ton", "WHALEBONE",
  "with the decrease in whaling the article has become very scarce, and upwards of £2000 per ton is now paid for Greenland whalebone",
  "agrees", "Ledger: 'Whalefins' to 1881 and 'Whalebone' from 1882, over 900 tons in 1814 and 1821, 173 tons in 1899."),
 ("CH040", "whale products", "gained_on", "", "mat:spermaceti", "sperm oil in English lighthouses", "mat:rape_oil", "colza oil", "mostly", "about 1846", "1846", "1846", "stated", "England", "less than half the price",
  "not known in lighthouses after 1846; sperm oil still imported for other uses", "LIGHTHOUSE",
  "Sperm oil, costing 5s. to 8s. per gallon, was used in English lighthouses until 1846, but about that year colza oil was employed generally at a cost of 2s. 9d. per gallon.",
  "agrees", "One use only. Ledger imports of sperm oil do not fall for good until the late 1870s; rape seed imports climb from the 1850s."),
 ("CH041", "whale products", "supply_shift", "", "mat:spermaceti", "sperm oil from British whalers", "mat:spermaceti", "sperm oil bought from abroad", "wholly", "since 1853", "1853", "1911", "stated", "Britain", "",
  "ended as a British fishery; sperm oil still imported to 1899", "WHALE-FISHERY",
  "After this there was a steady decline till 1830, when only 31 vessels were thus employed; and since 1853 sperm-whaling has ceased to be a British industry.",
  "agrees", "The article says the British fishery ended; that the oil then came from others is read from the ledgers, which still enter sperm oil every decade to 1899."),
 ("CH042", "borax", "supply_shift", "", "mat:tincal", "tincal from Tibet", "", "borates from California, Nevada and the Atacama", "mostly", "by 1911", "", "1911", "printing", "", "",
  "not known: the article speaks of the export to Europe as past", "BORAX",
  "The Tibetan mineral deposits have been known since very early times, and formerly the crude material was exported to Europe, under the name of tincal, for the preparation of pure borax and other boron salts.",
  "agrees", "Later in the article: 'More recently, the extensive deposits of borates ... in the Mohave desert on the borders of California and Nevada, and in the Atacama desert in South America, have been the chief commercial sources of boron compounds.' Ledger: unrefined borax falls away after 1855; its line ends in 1870."),
]


# From other sources (user's leads on cinchona and African teak, 2026-12-26): each is the statement, the year printed, and the citation.
S2 = [
 (("CH043", "cinchona", "declined", "", "mat:cinchona_bark", "cinchona bark from Ceylon", "", "tea on the same land", "mostly", "1886-1890", "1886", "1890", "stated", "Ceylon", "disease of the trees, falling quality, and tea",
  "continued, reduced: the felled trees' bark was sent to London, which glutted the market first",
  "when cinchona began to fail from disease and depreciation in quality, the Ceylon planters turned their attention to tea-planting with such energy that they cut down their cinchona trees to make way for tea bushes",
  "agrees", "Tea took the land, not the use. Ledger, bark from Ceylon: 114,932 cwt in 1886, 72,638 in 1890, 8,298 in 1895, 8,150 in 1899. Madras bark held up longer: 29,853 cwt in 1893 and 21,694 in 1898, so this is Ceylon's fall and not all British India's."),
  "1890", "Tropical Agriculturist (Colombo), vol. 9, April 1890, p. 696, Annual report on the Government Cinchona Plantation and Factory in Bengal for 1888-89 [https://archive.org/details/tropicalagricult9188ceyl]"),
 (("CH044", "cinchona", "supply_shift", "", "mat:cinchona_bark", "South American bark", "mat:cinchona_bark", "bark from Ceylon plantations", "mostly", "by 1888", "", "1888", "printing", "London", "price driven below what South American bark cost to gather",
  "continued, reduced",
  "so far has the fall in price gone, that South American bark has been practically driven out of the market",
  "agrees", "Ledger: bark from Colombia 70,944 cwt in 1881 and 379 in 1888; from Ceylon 7,452 and 104,634. Small lots from Ecuador, Peru and Chile continue to 1899."),
  "1888", "Tropical Agriculturist (Colombo), vol. 7, May 1888, p. 775, Royal Gardens, Kew: Pure sulphate of quinine [https://archive.org/details/tropicalagricult7188ceyl]"),
 (("CH045", "cinchona", "supply_shift", "", "mat:cinchona_bark", "bark from Ceylon and India", "mat:cinchona_bark", "bark and quinine from Java", "mostly", "by 1911", "", "1911", "printing", "", "better seed and skilful management",
  "continued, reduced",
  "Later seed of the best cinchona was obtained, and under skilful management Java has become the chief producer of quinine in the world.",
  "agrees", "Little Java bark came straight to Britain before 1900 (1,832 cwt in 1899): its market was Amsterdam (same work, s.v. QUININE). Printed trade tables: Java sends 10,036 of 20,401 cwt of bark in 1911, and Holland and Java together 2,843,710 of 3,291,960 oz of quinine sulphate. The ledgers have no quinine line after 1870."),
  "1911", "Encyclopaedia Britannica, 11th ed. (1910-11), vol. 15, s.v. JAVA, pp. 284-294 [https://britannica11.org/article/15-0309-420571]"),
 (("CH046", "ship timber", "declined", "", "", "African teak, or African oak, from Sierra Leone", "", "", "mostly", "by 1863", "", "1863", "printing", "Sierra Leone", "the timber was growing scarce near the rivers",
  "continued, reduced",
  "It is every year becoming more scarce, and has to be brought from a long distance in the interior.",
  "agrees", "Commodity htc:led_african_teak. Ledger, loads: 20,761 in 1837, 7,131 in 1843, 9,674 in 1852, 4,673 in 1859, 378 in 1865. Some is entered as hewn oak from 1862 (636 loads in 1864), too little to change the fall. The end of wooden warships fits the last drop, but no source read so far says so, and Indian teak imports did not fall."),
  "1863", "Waterston, Cyclopaedia of Commerce, new ed. with a supplement by P. L. Simmonds (London: Bohn, 1863), supplement, s.v. TEAK, scan image 997 [https://archive.org/details/acyclopaediacom00wategoog]"),
]


S3 = [  # naval stores, 2026-12-26
 (("CH047", "turpentine", "supply_shift", "", "", "crude turpentine distilled in England", "mat:turpentine_oil", "spirits and rosin distilled in the American pine woods", "mostly", "by 1880", "", "1880", "printing", "United States", "distilled near where the trees were tapped",
  "continued, reduced: the crude import had almost ended by 1871",
  "This distillation is carried on mainly on the streams near the localities of production.",
  "agrees", "Raw turpentine is commodity htc:0684. Ledger, cwt: raw 481,465 in 1852, 185,474 in 1860, 6,650 in 1871, 66 in 1881; spirits 12,355 in 1852, 130,010 in 1860, 175,615 in 1871, 495,808 in 1899; rosin 273,643 in 1852 and 1,708,630 in 1899. So the fall is in where it was distilled, not in use. The Economist's price lists put a 5s duty on foreign spirits while English distillers worked raw turpentine (5 May 1849, scan image 25); the duty is gone from the lists by the end of 1855. That its removal helped the shift is an inference. The same page of Spons says large quantities of crude came to England during the Civil War; the ledger shows the reverse (3,120 cwt from the United States in 1862)."),
  "1882", "Spons' Encyclopaedia of the Industrial Arts, Manufactures, and Commercial Products (London: Spon, 1879-82), p. 1688, s.v. Resinous and Gummy Substances: Common Turpentine [https://archive.org/details/cu31924014800613]"),
 (("CH048", "turpentine", "supply_shift", "", "mat:turpentine_oil", "American spirits of turpentine", "mat:turpentine_oil", "French spirits of turpentine", "mostly", "1862-1865", "1862", "1865", "stated", "London", "blockade of the Confederate ports",
  "returned: American spirits lead again by 1867",
  "As the Federal Government will now have more leisure and power to make the blockade of the Confederate States more effectual, an advance in value has taken place.",
  "agrees", "The end date is from the ledger. Spirits, cwt, from the United States and from France: 127,084 and 29 in 1860; 761 and 83,194 in 1863; 478 and 104,715 in 1865; 95,756 and 53,425 in 1867. Rosin moves the same way (France 355,953 of 385,722 cwt in 1863)."),
  "1862", "The Economist (London), 11 January 1862, market report s.v. TURPENTINE, scan image 20"),
 (("CH049", "turpentine", "gained_on", "", "mat:turpentine_oil", "spirits of turpentine", "", "petroleum spirit", "partly", "1862", "1862", "", "stated", "London", "turpentine scarce and dear in the American Civil War",
  "continued: turpentine imports passed their pre-war level by 1867",
  "We understand that the extract from petroleum, now being used as a substitute for turpentine, is daily increasing in favour.",
  "agrees", "Ledger: spirits of turpentine 130,010 cwt in 1860, 66,533 in 1862, 154,464 in 1867. The ledger cannot show how much petroleum spirit was used this way."),
  "1862", "The Economist (London), 13 December 1862, p. 1389, market report"),
 (("CH050", "tar", "declined", "", "mat:tar", "wood tar from Russia, Sweden and America", "", "", "partly", "1877-1880", "1877", "1880", "stated", "United Kingdom", "",
  "continued, reduced",
  "The imports show a gradual diminution in quantity from 174,679 bar. in 1877; and in value, from 152,969l. in 1876.",
  "agrees", "No source read gives a cause. Ledger, average barrels a year: 168,000 in 1864-74, 162,000 in 1875-84, 136,000 in 1885-94, 116,000 in 1895-99; so a slow fall of about a third, back to the level of the 1820s. The larger fall in value is price: about 34s a barrel in 1862, in the American Civil War, and 10s in 1887. Wooden shipbuilding for the British register fell much earlier and faster, from 166,210 tons in 1865 to 19,938 in 1880 (Encyclopaedia Britannica, 11th ed., s.v. SHIP), so new ships alone do not explain it; old wooden ships still afloat, rope and other uses would fit."),
  "1882", "Spons' Encyclopaedia of the Industrial Arts, Manufactures, and Commercial Products (London: Spon, 1879-82), p. 1683, s.v. Resinous and Gummy Substances: Tars [https://archive.org/details/cu31924014800613]"),
]


def main():
    with open(OUT, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter="\t"); cols, rows = r.fieldnames, list(r)
    have = {x["change_id"] for x in rows}
    for s in S:
        d = dict(zip(F, s)); v, pp, i = A[t := d.pop("article")]
        if d["change_id"] not in have:
            rows.append(d | {"source_year": "1911", "first_printed": "1911", "source_citation":
                        f"Encyclopaedia Britannica, 11th ed. (1910-11), vol. {v}, s.v. {t}, pp. {pp} [https://britannica11.org/article/{i}]"})
    for s, y, cite in S2 + S3:
        d = dict(zip([c for c in F if c != "article"], s))
        if d["change_id"] not in have:
            rows.append(d | {"source_year": y, "first_printed": y, "source_citation": cite})
    for x in rows:
        if x["change_id"] == "CH010":
            x["check_note"] = ("The article's own table, from the Board of Trade returns, gives the value of natural indigo imported into England as "
                               "£986,090 in 1899 and £136,882 in 1908, against £134,052 of synthetic indigo in 1908. The first figure is the CUST 4 ledger's for 1899.")
    with open(OUT, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n", restval=""); w.writeheader(); w.writerows(rows)
    print(len(rows), "change statements")


main()
