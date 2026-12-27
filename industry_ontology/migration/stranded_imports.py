"""Imported goods British industry used that the ontology could not name: materials, links and heading matches (2026-12-27).

usage: python3 industry_ontology/migration/stranded_imports.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Drafted at the user's direction, 2026-12-27.

How they were found: every CUST 4 import heading without a material was sorted by hand; those that name something industry
worked up were searched for in about 30 period manuals, the 7th, 8th and 11th Britannica and Cd. 6320.
Goods still without a usable passage are listed in industry_ontology/OPEN_QUESTIONS.md.
Role: transforms if it stays in the product, otherwise uses_as_auxiliary (role rule of eb1911_links.py).
Grade: B where the passage states British practice, otherwise T. An ore, skin or beast "exported to England" for working is B.
Carried-over text names its earlier printing and is marked in year_scope.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON, FIRST_ID = "stranded_imports_20261227", "2026-12-27", 3721   # ids from R3721
BASIS = "proposed (knowledge)"
S, N, J, G = "same_goods", "narrower", "joint_heading", "aggregate"

# key: (label, family, definition, scope note, exclusion note, alt labels, [(concept, relation, heading)])
MATERIALS = {
    "oats": ("Oats", "starch_grain", "The grain of the oat, in the husk.", "Home and foreign oats, bought for milling, feeding or distilling.",
             "Not oatmeal (mat:oatmeal).", "oat grain", [("0003", S, "Oats")]),
    "rye": ("Rye", "starch_grain", "The grain of rye.", "Home and foreign rye, bought for distilling or milling.", "Not rye meal or flour (mat:rye_meal).", "rye grain",
            [("0095", S, "Rye")]),
    "beans": ("Beans", "starch_grain", "Dried field beans, whole.", "Horse and tick beans and other dried beans, bought for splitting and grinding.",
              "Not peas. Not vanilla beans (mat:vanilla), cocoa beans (mat:cocoa) or locust beans (mat:locust_beans).", "field beans; horse beans",
              [("0032", S, "Beans"), ("1293", N, "Beans not Kidney Haricot Locust or French")]),
    "buckwheat": ("Buckwheat", "starch_grain", "The seed of buckwheat (Fagopyrum esculentum).", "Whole seed, bought for distilling or starch making.",
                  "Not buckwheat meal.", "", [("0463", S, "Buckwheat"), ("1387", J, "Buckwheat and Bere")]),
    "tapioca": ("Tapioca and cassava", "starch_grain", "The starch or meal of the cassava (manioc) root.", "Pearl and flake tapioca, and cassava powder.",
                "Not sago (mat:sago) or arrowroot (mat:arrowroot).", "cassava; manioc starch", [("0960", N, "Tapioca"), ("led_cassava_powder", N, "Cassava Powder")]),
    "dates": ("Dates", "foods", "The dried fruit of the date palm.", "Dried dates as imported.", "Not other dried fruit.", "", [("1042", S, "Dates")]),
    "locust_beans": ("Locust beans", "starch_grain", "The sweet pods of the carob tree.", "Whole or kibbled pods.", "Not beans (mat:beans).", "carob; carob beans",
                     [("1253", S, "Locust Beans")]),
    "prunes": ("Prunes and dried plums", "foods", "Dried plums, French or other.", "Prunes, prunelloes, French plums and other dried plums.", "Not fresh plums (mat:fresh_fruit).",
               "French plums; prunelloes", [("0454", N, "Prunes"), ("0544", N, "Plums Dried or Preserved"), ("0888", N, "Plums French and Prunelloes")]),
    "hay": ("Hay", "other", "Dried grass and clover for fodder.", "Hay bought whole for chopping into provender.", "Not straw (mat:straw).", "", [("0061", S, "Hay")]),
    "straw": ("Straw", "other", "The dried stalks of cereals, sold in bulk.", "Straw bought for chopping into provender.",
              "Not selected straw for plaiting (mat:plaiting_straw). Not flax straw (mat:flax).", "", [("0167", S, "Straw"), ("1867", N, "Straw For Agricultural purposes")]),
    "tin_ore": ("Tin ore", "metals_ores", "Tinstone (cassiterite), dressed for the smelter.", "Black tin from Cornwall and imported tin ore.", "Not tin metal (mat:tin).",
                "black tin; tinstone; cassiterite", [("0457", S, "Tin Ore"), ("1857", J, "Tin Ore and Regulus")]),
    "silver_ore": ("Silver ore", "metals_ores", "Ore worked mainly for its silver.", "Imported silver ores for extraction.", "Not argentiferous lead ore sold as lead ore (mat:lead_ore).", "",
                   [("0491", S, "Silver Ore"), ("0374", S, "Silver Ore or Ore of which the greater part in value is Silver")]),
    "chrome_iron_ore": ("Chrome iron ore", "metals_ores", "Native oxide of chromium and iron (chromite).", "The ore from which chromates are made.",
                        "Not the bichromate made from it (mat:bichromate_of_potash). Not iron ore (mat:iron_ore).", "chromate of iron; chromite; chrome ore",
                        [("1793", S, "Chromate of Iron")]),
    "nickel": ("Nickel", "metals_ores", "Refined metallic nickel.", "Nickel in cubes, grains or slabs, bought for alloying.", "Not nickel ore or matte (mat:nickel_ore).", "metallic nickel",
               [("1490", J, "Metallic Nickel and Oxide of and Arseniate of")]),
    "petroleum": ("Petroleum", "mineral_oils", "Natural mineral oil from wells and springs, crude or refined.", "Burmese (Rangoon) petroleum, American petroleum and Barbadoes tar.",
                  "Not shale oil products (mat:shale_naphtha), coal-tar naphtha (mat:coal_tar_naphtha) or paraffin wax (mat:paraffin_wax).",
                  "rock oil; Rangoon tar; Burmese naphtha; Barbadoes tar",
                  [("0742", S, "Petroleum"), ("1010", N, "Petroleum Refined"), ("1148", N, "Petroleum Unrefined"), ("1462", N, "Petroleum Illuminating"),
                   ("led_barbadoes_tar", N, "Barbadoes Tar")]),
    "emery": ("Emery", "minerals_clays", "Granular corundum mixed with iron oxide, a hard abrasive stone.", "Emery stone and the graded powder ground from it.", "Not pumice (mat:pumice) or sand (mat:sand).",
              "emery stone; emery powder", [("1602", S, "Stones Emery Stones")]),
    "pumice": ("Pumice stone", "minerals_clays", "Porous volcanic glass used for rubbing surfaces smooth.", "Lump and ground pumice.", "Not emery (mat:emery).", "pumice",
               [("doc_pumice_stone", S, "Pumice Stone")]),
    "puzzolana_trass": ("Puzzolana and trass", "minerals_clays", "Volcanic earths that make lime mortar set under water.", "Italian puzzolana and Rhenish or Dutch trass (tarras).",
                        "Not cement (mat:cement).", "puzzolana; pozzolana; trass; tarras", [("led_tarras", N, "Tarras")]),
    "marble": ("Marble", "minerals_clays", "Limestone that takes a polish, in blocks or slabs.", "Rough blocks and sawn slabs.", "Not common limestone (mat:limestone).", "",
               [("0946", S, "Stones Marble"), ("1855", N, "Stones Marble Rough"), ("1711", N, "Stones Marble Sawn")]),
    "mother_of_pearl": ("Mother-of-pearl shell", "ivory_horn_shell", "The nacreous shell of the pearl oyster and like shells.", "Pearl shell as imported.",
                        "Not pearls. Not tortoise-shell (mat:tortoise_or_turtle_shell_unmanufactured).", "pearl shell; nacre",
                        [("0861", S, "Mother of Pearl Shells"), ("0294", G, "Shells of all kinds")]),
    "vegetable_ivory": ("Vegetable ivory", "ivory_horn_shell", "The hard white seed of the South American palm Phytelephas.", "Corozo nuts as imported.", "Not elephant ivory (mat:ivory).",
                        "corozo nuts; ivory nuts", [("0805", S, "Vegetable Ivory")]),
    "jet": ("Jet", "other", "A hard black fossil wood that can be carved and polished.", "Whitby and imported jet, rough.", "Not coal (mat:coal).", "", [("led_jet", S, "Jet")]),
    "gold_leaf": ("Gold leaf", "metals_ores", "Gold beaten to a thin leaf.", "Leaf in books, for gilding and lettering.", "Not leaf of other metals. Not bronze powder (mat:bronze_powder).", "leaf gold",
                  [("0773", S, "Gold Leave")]),
    "bronze_powder": ("Bronze powder", "dyestuffs_pigments", "Metallic or metallic-looking powder used to imitate gold.", "Powdered metal leaf, and the bisulphuret of tin (mosaic gold) sold under the name.",
                      "Not gold leaf (mat:gold_leaf).", "mosaic gold", [("doc_bronze_powder", S, "Bronze powder")]),
    "fur_skins": ("Fur skins", "hides_skins", "Skins of wild fur-bearing animals, undressed, to be dressed with the hair on.", "Marten, sable, fox, bear, otter, musquash, mink, squirrel, ermine and like skins.",
                  "Not beaver (mat:skins_furs_pelts_beaver), rabbit and hare (mat:skins_furs_pelts_rabbit) or seal (mat:seal_skins).", "peltry; furs undressed", "FUR"),
    "seal_skins": ("Seal skins", "hides_skins", "Skins of hair seals and fur seals, undressed.", "Fur-seal skins for the furrier and hair-seal skins for the tanner; the ledgers do not separate them.",
                   "Not other fur skins (mat:fur_skins).", "sealskins", [("0052", S, "Skins Furs Pelts Seal"), ("0184", S, "Seal Skins Undressed")]),
    "bed_feathers": ("Bed feathers and down", "animal_fibres_hair", "Feathers and down of geese, ducks and other fowl, for stuffing.", "Undressed feathers and down for beds, cushions and upholstery.",
                     "Not ornamental feathers (mat:ornamental_feathers) or quills (mat:quills). Not kapok (mat:kapok).", "feathers for beds; goose feathers; down",
                     [("0243", N, "Feathers for Beds"), ("1642", N, "Down"), ("0247", G, "Feathers")]),
    "ornamental_feathers": ("Ostrich and other ornamental feathers", "animal_fibres_hair", "Plumes for dress and decoration, undressed.", "Ostrich plumes and other showy feathers.",
                            "Not bed feathers (mat:bed_feathers).", "ostrich feathers; plumes", [("0268", S, "Feathers Ornamental"), ("1650", N, "Feathers Ostrich Undressed")]),
    "quills": ("Quills", "animal_fibres_hair", "Wing quills of geese, swans and other birds.", "Quills for pens and for mounting small brushes.", "Not feathers for stuffing (mat:bed_feathers).", "goose quills; swan quills",
               [("0945", N, "Quills Goose"), ("1958", N, "Quills Swan"), ("1959", S, "Quills Unrated")]),
    "plaiting_straw": ("Straw for plaiting", "raw_fibres", "Selected cereal straw and grass for plaiting.", "Whole or split straws of wheat and other cereals, and grass.",
                       "Not finished plait (mat:straw_plait). Not bulk straw (mat:straw).", "", [("led_straw_and_grass_for_platting", S, "Straw and Grass for Platting")]),
    "straw_plait": ("Straw plait", "raw_fibres", "Straw, chip and like material plaited in lengths for hats and bonnets.", "Home and imported plait.", "Not the unplaited straw (mat:plaiting_straw). Not finished hats (mat:hats).",
                    "straw plat; platting", [("0433", S, "Straw Platting for Hats"), ("1087", N, "Platting of other kinds for Hats")]),
    "osiers": ("Osiers", "raw_fibres", "Willow rods for basket-making.", "Peeled (white) and unpeeled rods.", "Not canes and rattans (mat:canes_rattans_not_ground). Not willow bark (mat:willow_bark).",
               "willow rods; basket rods; withies", [("1411", S, "Willows and Rods for making Baskets"), ("1176", N, "Basket Rods Peeled"), ("1241", N, "Basket Rods Unpeeled")]),
    "rushes": ("Rushes", "raw_fibres", "Dried stems of rushes and bulrushes.", "Rushes for chair bottoms, matting and caulking casks.", "Not osiers (mat:osiers).", "bulrushes", [("led_rushes", S, "Rushes")]),
    "mahogany": ("Mahogany", "timber_wood", "Timber of Swietenia and like trees, sold as mahogany.", "Cuban, Honduras and other mahogany in logs, planks and veneers.", "Not other furniture woods.", "",
                 [("0182", S, "Mahogany - Furniture, Hardwoods or Veneers")]),
    "rosewood": ("Rosewood", "timber_wood", "Dark, scented hardwood, chiefly from Brazil.", "Logs, planks and veneers.", "Not mahogany (mat:mahogany).", "", [("1205", S, "Wood and Timber Hardwoods Rosewood")]),
    "walnut_wood": ("Walnut wood", "timber_wood", "Timber of the walnut tree.", "Logs, planks, veneers and rough gun-stocks.", "Not walnut peels for dyeing (mat:walnut_peels). Not the nuts.", "",
                    [("1274", S, "Wood and Timber Hardwoods Walnut"), ("0133", S, "Timber Walnut"), ("1037", N, "Gunstocks in the rough, or Wood"), ("1901", N, "Gun stocks")]),
    "pencil_cedar": ("Cedar", "timber_wood", "Scented softwood sold as cedar, above all the American red (pencil) cedar.", "Pencil cedar (Juniperus virginiana) and the cedar of the timber trade.", "Not pine or deal.",
                     "pencil cedar; red cedar", [("0619", G, "Wood and Timber Hardwoods Cedar")]),
    "boxwood": ("Boxwood", "timber_wood", "The hard, close-grained wood of the box tree.", "Turkey and other box.", "Not lignum vitae (mat:lignum_vitae).", "box wood", [("1104", S, "Wood and Timber Hardwoods Boxwood")]),
    "lignum_vitae": ("Lignum vitae", "timber_wood", "The very hard, heavy wood of Guaiacum trees.", "Logs for sheaves, rollers and bowls.", "Not lignum quassia (mat:lignum_quassia).", "", [("1132", S, "Lignum Vitae")]),
    "ash_timber": ("Ash timber", "timber_wood", "Tough, elastic wood of the ash tree.", "Home and American ash.", "Not wood ashes (mat:wood_ashes).", "ash wood", [("0252", S, "Timber Ash")]),
    "elm_timber": ("Elm timber", "timber_wood", "Wood of the elm, hard to split.", "Home and American elm, including wych elm.", "Not other hardwoods.", "elm wood; wych elm", [("0137", S, "Timber Elm")]),
    "gum_animi": ("Gum animi", "resins_gums", "A hard fossil resin of East African origin.", "Zanzibar animi, long shipped through Bombay.", "Not copal (mat:gum_copal), though the trade often confused them.", "animé; anime",
                  [("1213", S, "Gum Animi")]),
    "dragons_blood": ("Dragon's blood", "resins_gums", "A dark red resin, chiefly from the fruit of rattan palms.", "Lump, stick and reed dragon's blood.", "Not other red colours.", "", [("doc_dragon_s_blood", S, "Dragon's Blood")]),
    "balsam_peru": ("Balsam of Peru", "resins_gums", "A dark, fragrant balsam from a tree of San Salvador.", "Balsam as imported.", "Not balsam of Tolu or copaiba. Not storax (mat:storax).", "Peru balsam",
                    [("1532", S, "Balsam Peru"), ("0143", G, "Balsam")]),
    "anchovies": ("Anchovies", "fish_marine", "Small Mediterranean fish, cured in salt.", "Anchovies in barrels as imported.", "Not other fish (mat:fish).", "", [("1374", S, "Anchovies")]),
    "fish": ("Fish for curing", "fish_marine", "Herrings, cod, salmon and other fish bought for smoking, salting, potting or tinning.", "Fresh fish and fish already salted that is smoked or packed afterwards.",
             "Not anchovies (mat:anchovies). Not fish oil (mat:fish_oil).", "herrings; cod-fish", "FISH"),
    "pepper": ("Pepper", "spices_aromatics", "The dried berries of Piper nigrum, black or white, and long pepper.", "Whole pepper as imported.", "Not Cayenne pepper (mat:capsicum) or pimento (mat:pimento).",
               "black pepper; white pepper; peppercorns", [("0149", S, "Pepper (Spice)"), ("doc_long_pepper", N, "Long Pepper")]),
    "capsicum": ("Capsicum and chillies", "spices_aromatics", "The dried pungent pods of capsicum plants.", "Chillies and capsicum pods, whole.", "Not pepper (mat:pepper).", "chillies; Guinea pepper", [("doc_capsicum", S, "Capsicum")]),
    "grains_of_paradise": ("Grains of paradise", "spices_aromatics", "Pungent West African seeds of the ginger family.", "Seeds as imported from the Guinea coast.", "Not cardamoms (mat:cardamom).", "Guinea grains",
                           [("doc_grains_of_paradise", S, "Grains of paradise")]),
    "mustard_seed": ("Mustard seed", "spices_aromatics", "Seed of black and white mustard.", "Home-grown and imported seed.", "Not rape seed (mat:rape_seed).", "", [("1231", S, "Mustard Seeds"), ("1950", G, "Mustard")]),
    "live_animals": ("Live cattle, sheep and pigs", "foods", "Animals brought alive to be slaughtered.", "Imported and home beasts sold for slaughter.", "Not the meat (mat:meat).", "livestock; fat stock",
                     [("0037", N, "Swine"), ("0552", N, "Calves"), ("0345", N, "Sheep and Lambs"), ("0069", N, "Cows"), ("0201", N, "Oxen and Bulls"), ("0017", N, "Sheep"), ("0624", N, "Swine and Hogs"),
                      ("0680", N, "Cows and Oxen"), ("0952", N, "Oxen Bulls and Cows")]),
    "meat": ("Beef, pork and mutton", "foods", "Butchers' meat, fresh or salted, bought to be worked up.", "Fresh, frozen and salted meat for preserving, potting and sausages.",
             "Not live animals (mat:live_animals). Not lard (mat:lard) or finished bacon and hams.", "butchers' meat", "MEAT"),
    "pickling_vegetables": ("Onions, cucumbers and other vegetables for pickling", "foods", "Vegetables bought to be pickled in vinegar.", "Onions, cucumbers, cauliflowers and cabbages, fresh or already in brine.",
                            "Not potatoes (mat:potatoes). Not finished pickles in vinegar.", "onions; cucumbers",
                            [("0154", N, "Onions"), ("0080", G, "Vegetables"), ("0085", G, "Vegetables Unenumerated"), ("1243", J, "Pickles and Vegetables preserved in Salt"), ("2009", N, "Cucumbers Pickled")]),
    "rennet": ("Rennet", "slaughterhouse_residues", "The prepared stomach of the sucking calf, or its extract, used to curdle milk.", "Dried and salted calves' stomachs (velves or vells) and rennet extract.", "Not sour milk or whey (mat:sour_milk_whey).",
               "calves' vells", [("led_rennet_and_calves_velves", S, "Rennet and Calves' Velves")]),
    "cocoa_butter": ("Cocoa butter", "fats_oils", "The fat pressed from cocoa beans.", "Cocoa butter bought in, home-pressed or imported.", "Not cocoa (mat:cocoa) or coconut oil (mat:coconut_oil).", "cacao butter", [("1461", S, "Cocoa Butter")]),
    "citrate_of_lime": ("Citrate of lime", "fruit_wine_acids", "The lime salt of citric acid, precipitated from lemon juice.", "Crude citrate from Sicily for citric acid making.", "Not lime juice (mat:lime_juice) or citric acid (mat:citric_acid).",
                        "calcium citrate", [("2012", S, "Citrate of Lime")]),
    "zinc_white": ("Zinc white", "dyestuffs_pigments", "Oxide of zinc, a white pigment and filler.", "Dry oxide, and oxide ground in oil.", "Not white lead (mat:white_lead) or zinc metal (mat:spelter).", "oxide of zinc; zinc oxide", [("1352", S, "Zinc Oxide or White of")]),
    "vegetable_tallow": ("Vegetable tallow", "fats_oils", "Hard fat from the seeds of the Chinese tallow tree.", "Chinese vegetable tallow as imported.", "Not animal tallow (mat:tallow).", "Chinese tallow", [("doc_vegetable_tallow", S, "Vegetable Tallow")]),
    "ground_nuts": ("Ground nuts", "oilseeds", "The seed of Arachis hypogaea, crushed for oil.", "Nuts in the shell or shelled.", "Not the oil (mat:arachis_oil).", "earth nuts; pea-nuts; arachis nuts", [("1391", S, "Nuts and Kernels Ground Nuts")]),
    "camel_hair": ("Camel hair", "animal_fibres_hair", "Hair of the camel, for spinning.", "Raw hair as imported.", "Not the squirrel-hair brushes sold as camel hair. Not mohair or alpaca (mat:mohair_alpaca).", "camels' hair", [("1555", S, "Camels Hair")]),
    "fresh_fruit": ("Fresh fruit", "foods", "Raw fruit for jam and preserves.", "Apples, plums, cherries, berries and other raw fruit.", "Not dried fruit. Not lemons and oranges (mat:lemons_oranges).", "raw fruit", "FRUIT"),
}
# headings that belong to a material the ontology already has: (material, concept, relation, heading)
COVERED = [
    ("canes_rattans_not_ground", "2011", N, "Canes Bamboo"), ("canes_rattans_not_ground", "1036", N, "Canes or Sticks Unenumerated"),
    ("skins_furs_pelts_rabbit", "0728", N, "Skins Furs Pelts Coney"), ("skins_furs_pelts_rabbit", "0873", N, "Furs Hare"),
    ("skins_furs_pelts_rabbit", "0734", N, "Coney Wool"), ("skins_furs_pelts_rabbit", "led_hares_and_musquash_wool", J, "Hares' and Musquash Wool"),
    ("skins_furs_pelts_beaver", "1770", N, "Wool Beaver"), ("kid_skins", "0235", N, "Skins Furs Pelts Lamb Undressed"),
    ("kid_skins", "1005", J, "Sheep and Lamb Skins"), ("hides", "1336", N, "Hides Raw Horse"),
    ("sapan_wood", "0751", N, "Wood and Timber Dye Woods Nicaragua Wood"), ("camwood", "doc_barwood", N, "Barwood"),
    ("wood_and_timber_dye_woods_brazil_wood", "1833", N, "Wood Brazilletto"),
]
# long heading lists: narrower headings of one broad material
HEADS = {
    "FUR": [
        ("0589", G, "Skins Furs Pelts Unenumerated Other Sorts"), ("0174", N, "Skins - Furs - Pelts Bear"), ("0222", N, "Skins Furs Pelts Musquash"),
        ("0343", N, "Skins Furs and Pelts Fisher"), ("0234", N, "Skins Furs Pelts Fox other sorts"), ("0161", N, "Skins Furs Pelts Marten"),
        ("0545", G, "Skins Furs Pelts Unenumerated Other Sorts Undressed"), ("0455", N, "Skins Furs Pelts Squirrel or Calabar"),
        ("0249", N, "Skins Furs Pelts Racoon"), ("0563", N, "Skins Furs Pelts Ermine"),
        ("led_skins_and_furs_of_leopard_tiger_lion_and_panther", N, "Skins and Furs of Leopard, Tiger, Lion and Panther"), ("0411", N, "Cat Furs"),
        ("0437", N, "Skins Undressed Wolf"), ("0829", N, "Badger Furs"), ("0522", N, "Skins Furs Pelts Fitch"), ("0582", N, "Skins Furs Pelts Nutria"),
        ("0461", N, "Wolverine Furs"), ("1136", N, "Weasel Furs"), ("0662", N, "Skins Furs Pelts Sable"), ("0325", G, "Skins Unenumerated Undressed"),
        ("1206", N, "Skins Furs Pelts Chinchilla"), ("0519", N, "Skins Undressed Otter"), ("0406", N, "Mink Furs"), ("0100", G, "Furs and skins"),
        ("0660", N, "Skins Undressed Mink"), ("1035", N, "Marten Tails Undressed"), ("0520", N, "Skins Furs Pelts Lynx"), ("1916", N, "Skins Furs Pelts Kolinski"),
        ("0279", N, "Skins Furs Pelts Otter common"), ("0458", N, "Furs or Skins of Fish"),
        ("led_furs_and_skins_minor_kinds", N, "Furs and Skins, minor kinds (Dog, Goose, Kangaroo, Mole, Wolf)"), ("0310", G, "Skins Furs Pelts Furs Unenumerated"),
        ("0887", N, "Animal Tails"), ("0488", G, "Furs Unenumerated"), ("0844", N, "Skins Furs Pelts Fox Silver"), ("0968", N, "Skins Furs Pelts Otter Sea"),
        ("0099", G, "Furs"),
    ],
    "MEAT": [
        ("0341", N, "Beef Salted"), ("0645", N, "Pork Salted"), ("0555", N, "Pork Fresh"), ("0450", G, "Meat Unenumerated Salted or Fresh"),
        ("1067", N, "Beef Fresh or Slightly Salted"), ("0927", G, "Meats"), ("0593", N, "Beef Fresh"), ("0018", N, "Pork"), ("0031", N, "Beef"),
        ("0632", N, "Pork Salted not Hams"), ("0510", N, "Mutton Fresh"), ("2048", G, "Meat Salted or Fresh not otherwise described"), ("0446", N, "Mutton"),
        ("1447", N, "Pork Salted and Fresh"),
    ],
    "FRUIT": [
        ("0058", N, "Apples Raw"), ("0086", N, "Pears Raw"), ("1159", N, "Cherries Raw"), ("0673", N, "Grapes"), ("0402", N, "Fruit Raw unenumerated"),
        ("0331", N, "Cranberries"), ("0606", N, "Berries"), ("led_medlars_and_quinces", N, "Medlars and Quinces"), ("0987", G, "Fruit"), ("0163", N, "Apples"),
        ("0720", G, "Fruit Raw or otherwise not described"), ("1014", N, "Plums Raw"),
    ],
    "FISH": [
        ("0752", G, "Fish"), ("0313", N, "Salmon"), ("0431", N, "Codfish"), ("1088", G, "Fish Cured or Salted Unenumerated"), ("1083", G, "Fish Unenumerated"),
        ("led_fish_minor_kinds", N, "Fish, minor kinds (Caplin, Eels, Stockfish)"), ("0443", N, "Fish Herrings"), ("1084", N, "Fish Mackerel"),
        ("1597", N, "Fish including turtle not being fresh fish of british taking"), ("0324", G, "Fish Unenumerated Fresh"), ("0422", N, "Fish Cured or Salted"),
        ("1119", N, "Fresh Herrings"), ("0152", N, "Fish Fresh"), ("1956", N, "Fish Sturgeon"), ("1545", N, "Herrings Fresh and Cured"),
        ("1728", N, "Salmon Fresh and Cured"), ("1640", N, "Herrings White"), ("1799", N, "Cod and Ling Fresh and Cured"), ("0317", N, "Salmon Fresh"),
        ("0635", N, "Fish Fresh Not of British Taking"), ("0038", N, "Fish Pickled"),
    ],
}
T, A, O = ("input", "transforms", ""), ("input", "uses_as_auxiliary", ""), ("output", "yields", "main")


def thorpe(vol, year, page, mark, doc):
    return f"T. E. Thorpe, A Dictionary of Applied Chemistry, 1st ed., vol. {vol} ({year}), p. {page} (OCR page marker {mark}) [{doc}]"


def thorpe12(vol, page, mark, doc):
    return f"T. E. Thorpe, A Dictionary of Applied Chemistry, rev. ed. (1912), vol. {vol}, p. {page} (OCR page marker {mark}) [{doc}]"


def ure(head, page, mark):
    return f"A. Ure, A Dictionary of Arts, Manufactures, and Mines (London, 1839), s.v. {head}, p. {page} (OCR page marker {mark}) [b2930345x]"


def hunt(vol, head, page, mark):
    return f"Ure's Dictionary of Arts, Manufactures, and Mines, ed. R. Hunt (London, 1861), vol. {'I' * vol}, s.v. {head}, p. {page} (OCR page marker {mark}) [b21780559_000{vol}]"


def hunt78(doc, head, page, mark):
    return f"Ure's Dictionary of Arts, Manufactures, and Mines, ed. R. Hunt (IA date 1878), s.v. {head}, p. {page} (OCR page marker {mark}) [b21780560_{doc}]"


def spons(vol, head, page, mark):
    return (f"Spons' Encyclopaedia of the Industrial Arts, Manufactures, and Raw Commercial Products, ed. C. G. W. Lock, vol. {'I' * vol} (London, 1882), "
            f"s.v. {head}, p. {page} (OCR page marker {mark}) [b21780572_000{vol}]")


def simmonds(head, page, mark):
    return f"P. L. Simmonds, The Commercial Dictionary of Trade Products, new ed. (London, 1892), s.v. {head}, p. {page} (OCR page marker {mark}) [b21780535]"


def wat(head, page, mark):
    return (f"W. Waterston, A Cyclopaedia of Commerce, Mercantile Law, Finance, Commercial Geography, and Navigation, new ed. (London, 1847), "
            f"s.v. {head}, p. {page} (OCR page marker {mark}) [acyclopdiacomme00mccugoog]")


def eb8(vol, head, page, vid):
    return f"Encyclopaedia Britannica, 8th ed. (Edinburgh, 1853-60), vol. {vol}, s.v. {head}, article from p. {page} [EB.16 {vid}]"


def eb11(vol, head, pages, art):
    return f"Encyclopaedia Britannica, 11th ed. (1910-11), vol. {vol}, s.v. {head}, pp. {pages} [https://britannica11.org/article/{art}]"


def eb9(year, vol, head, page, kp):
    return f"Encyclopaedia Britannica, 9th ed. (Edinburgh, {year}), vol. {vol}, s.v. {head}, article beginning p. {page} [Nineteenth-Century Knowledge Project transcription, {kp}]"


def cd(page):
    return f"Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), p. {page} [cd6320_1912_final_report_census_of_production_1907]"


ALC90, ALC12 = thorpe(1, 1890, 36, 49, "b21713595_0001"), ("T. E. Thorpe, A Dictionary of Applied Chemistry, rev. ed. (1912), vol. 1, p. 59 (OCR page marker 68) [dictionaryofappl01thoruoft]")
ALC90_Q = ("The materials used in the manufacture of alcohol in the United Kingdom are chiefly malt, maize, rice, barley, rye, oats, sugar, and molasses, "
           "but occasionally dates and locust beans have been employed.")
ALC12_Q = ALC90_Q.replace("maize, rice, barley", "maize, rice, sago, tapioca, barley")
UK, EN = "United Kingdom", "England"
MOP_Q = ("mother of pearl is largely employed for buttons, counters, card-cases, knife-handles, and a great variety of trivial ornaments. "
         "Large quantities are used by the manufacturers of Birmingham and Sheffield.")
MOP91 = thorpe(2, 1891, 623, 636, "b21713595_0002")
WHEEL_Q = "The timber used in an ordinary carriage wheel is wych elm for the naves, heart of oak for the spokes, and ash for the felloes."
CARR = eb11(5, "CARRIAGE", "401-406", "05-0418-a063e1")
CAB_Q = "such well-known woods as mahogany (which has been used in this country as a cabinet wood since the middle of the last century), walnut, etc."
JACK = "J. R. Jackson, Commercial Botany of the Nineteenth Century (London, 1890), p. 152 (OCR page marker 163) [commercialbotan00jack]"
VT_Q = "The bulk of the vegetable tallow is used in the candle and soap industries."
VT = thorpe12(2, 5, 16, "b31355080_0002")
VT_N = "The sentence before gives the United Kingdom's imports in 1907, 4000 tons."
CITR_Q = "some crude Calcium citrate, prepared in Sicily by precipitating lemon juice with chalk, is exported into England."
TIN_Q = "The charge of ore, which weighs 20 to 25 cwts., is mixed with rather less than one-fifth of its weight of anthracite powder, and spread uniformly over the furnace bottom."
FUR11 = eb11(11, "FUR", "346-357", "11-0359-cee609")

# (process, material, role, slice, year, citation, quote, place, grade, note); carried-over text is in CARRIED
LINKS = [
    # corn and pulse mills, feed
    ("oatmeal_milling", "oats", T, "s1840", 1855, eb8(9, "FOOD", 755, "193322700"), "When ground the dust constitutes oatmeal, and it is found in practice that oats afford about half their original weight of meal", "", "T", ""),
    ("oatmeal_milling", "oats", T, "s1890", 1878, hunt78("0002", "GROATS", 740, 755), "When oats are deprived of their integuments, they are called *groats*, and when these are crushed, they are known as *Embden groats*. Oatmeal is prepared by grinding the grains.", "", "T", ""),
    ("oatmeal_milling", "oats", T, "s1907", 1911, eb11(19, "OAT", "937-938", "19-0975-a17a53"), "Oatmeal is made from the kiln-dried grain from which the husks have been removed", "", "T", ""),
    ("provender_making", "oats", T, "s1907", 1907, cd(447), "Crushed Oats and other Animal and Poultry Feeding Stuffs.", UK, "B", "Output line of the grain-milling trade; it names what the product is made of."),
    ("provender_making", "hay", T, "s1907", 1907, cd(447), "Provender (chiefly chopped Hay and Straw).", UK, "B", "Output line of the grain-milling trade; it names what the product is made of."),
    ("provender_making", "straw", T, "s1907", 1907, cd(447), "Provender (chiefly chopped Hay and Straw).", UK, "B", "Output line of the grain-milling trade; it names what the product is made of."),
    ("meal_milling_other", "beans", T, "s1907", 1907, cd(447), "Bean Meal and Split Beans", UK, "B", "Output line of the grain-milling trade; it names what the product is made of."),
    ("meal_milling_other", "barley", T, "s1907", 1907, cd(447), "Barley Meal and Flour", UK, "B", "Output line of the grain-milling trade; it names what the product is made of."),
    # distilling and starch
    *[("patent_still_distilling", m, T, "s1890", 1890, ALC90, ALC90_Q, UK, "B", n) for m, n in
      (("rye", ""), ("oats", ""), ("dates", "Occasional use."), ("locust_beans", "Occasional use."))],
    *[("patent_still_distilling", m, T, "s1907", 1912, ALC12, ALC12_Q, UK, "B", n) for m, n in
      (("sago", "Not in the 1890 printing of the sentence."), ("tapioca", "Not in the 1890 printing of the sentence."), ("rye", ""), ("oats", ""))],
    ("patent_still_distilling", "buckwheat", T, "s1890", 1890, thorpe(1, 1890, 383, 401, "b21713595_0001"), "is now being largely used in France and in this country in distilleries.", UK, "B", "Printed as: buckwheat (s.v.)."),
    ("patent_still_distilling", "buckwheat", T, "s1840", 1861, hunt(1, "BUCKWHEAT", 467, 482), "is now being largely used in France and in this country in distilleries.", UK, "B", "Printed as: buckwheat (s.v.)."),
    ("starch_making", "buckwheat", T, "s1890", 1882, spons(2, "STARCH", 1823, 730), "A few English firms prepare starch from buckwheat", EN, "B", ""),
    ("rectifying_compounding", "prunes", A, "s1840", 1839, ure("DISTILLATION", 405, 424), "the spirits are rectified from bruised prunes, or the lees of the cognac distilleries, whereby they acquire additional flavour.", "", "B", "On imitating brandy from British spirits."),
    ("rectifying_compounding", "grains_of_paradise", T, "s1840", 1861, hunt(2, "GRAINS OF PARADISE", 399, 406), "They are used to give a factitious strength and pungency to beer and cordials.", "", "T",
     "The entry adds that brewers were forbidden to hold them (56 Geo. III c. 58), so the lawful use is in cordials."),
    # metals and minerals
    ("tin_smelting", "tin_ore", T, "s1840", 1839, ure("TIN", 1247, 1266), "The smelting of tin ores is effected by two different methods:", "", "T", ""),
    ("tin_smelting", "tin_ore", T, "s1890", 1893, thorpe(3, 1893, 836, 849, "b21713595_0003"), TIN_Q, EN, "B", "Under the heading \"Tin smelting in England\"."),
    ("tin_smelting", "tin_ore", T, "s1907", 1912, thorpe12(5, 486, 497, "b31355080_0005"), TIN_Q.replace("20 to 25", "20-25"), EN, "B", "Under the heading \"Tin smelting in England\"."),
    ("silver_refining", "silver_ore", T, "s1840", 1854, eb8(6, "CHILE", 541, "193109113"), "upwards of 5000 tons were exported to England during 1852, as the natives are unable to extract the silver by the usual plan of amalgamation", EN, "B", "Chilean gray ore."),
    ("chemicals_nes", "chrome_iron_ore", T, "s1890", 1893, thorpe(3, 1893, 295, 308, "b21713595_0003"), "The manufacture of bichromate of potash from chrome iron ore is always founded on the fact that chrome oxide", "", "T", "The census printed no separate chromate trade."),
    ("chemicals_nes", "chrome_iron_ore", T, "s1907", 1912, thorpe12(2, 55, 66, "b31355080_0002"), "by the action of oxidising agents upon *chrome iron ore*", "", "T", "The census printed no separate chromate trade."),
    ("brass_founding", "nickel", T, "s1840", 1847, wat("ALBATA", 11, 148), "a compound of tin, copper, and nickel, now extensively used in this country in the manufacture of a variety of articles which were formerly plated or made entirely of silver.", UK, "B", "Albata, British plate or German silver."),
    ("candle_making", "petroleum", T, "s1840", 1861, hunt(3, "MINERAL CANDLES", 86, 93), "In the commercial processes, as carried out at the Sherwood and Belmont Works, the crude naphtha is first distilled with steam at a temperature of 212° Fahr.", "London", "B", "Burmese petroleum, distilled at the candle works for its solid paraffin."),
    ("abrasive_paper", "emery", T, "s1890", 1878, hunt78("0002", "EMERY", 267, 282), "Emery paper is prepared by brushing the paper over with thin glue, and dusting the emery-powder over it from a sieve.", "", "T", ""),
    ("abrasive_paper", "emery", T, "s1840", 1861, hunt(2, "EMERY", 123, 130), "Emery paper is prepared by brushing the paper over with thin glue, and dusting the emery-powder over it from a sieve.", "", "T", ""),
    ("floorcloth_linoleum", "pumice", A, "s1840", 1861, hunt(2, "FLOOR-CLOTH MANUFACTURE", 276, 283), "it is brushed over with glue size, and rubbed smooth with pumice stones", "", "T", "The canvas is woven chiefly at Dundee."),
    ("leather_japanning", "pumice", A, "s1907", 1911, eb11(16, "LEATHER", "330-345", "16-0350-bc6df4"), "the coating is then pumiced smooth", "", "T", ""),
    ("cement_lime", "puzzolana_trass", T, "s1890", 1892, simmonds("PUZZOLANA", 308, 319), "volcanic ashes imported from Sicily and the Mediterranean, used in mixing with mortar to make hydraulic cement.", "", "T", ""),
    ("stone_dressing", "marble", T, "s1840", 1839, ure("MARBLE", 801, 820), "The sawing of moderate pieces is performed by hand, but that of large slabs is most economically done by a proper mill.", "", "T", ""),
    # buttons, ornament, gilding
    ("nonmetal_button_making", "mother_of_pearl", T, "s1840", 1839, ure("BUTTON MANUFACTURE", 199, 218), "is intended to be used for buttons made from pearl-shell, horn, wood, paper, or other substances.", "", "T", ""),
    ("nonmetal_button_making", "mother_of_pearl", T, "s1890", 1891, MOP91, MOP_Q, "Birmingham; Sheffield", "B", ""),
    ("cutlery_making", "mother_of_pearl", T, "s1890", 1891, MOP91, MOP_Q, "Birmingham; Sheffield", "B", "Knife handles."),
    ("nonmetal_button_making", "vegetable_ivory", T, "s1890", 1882, spons(1, "BUTTONS", 571, 584), "consumes about 15 to 20 tons of Corozo nut a week, for making vegetable ivory buttons.", "Birmingham", "B", ""),
    ("nonmetal_button_making", "vegetable_ivory", T, "s1907", 1911, eb11(15, "IVORY", "92-98", "15-0108-62691d"), "Of vegetable ivory Great Britain imported in 1904 1200 tons, of which about 400 tons were re-exported, principally to Germany. It is mainly and largely used for coat buttons.", "Great Britain", "B", ""),
    ("jewellery_making", "jet", T, "s1907", 1912, thorpe12(3, 188, 199, "b31355080_0003"), "the pieces of jet are sawn into suitable sizes and handed over to the carver or turner.", "Whitby", "B", "On Whitby jet."),
    ("jewellery_making", "jet", T, "s1890", 1891, thorpe(2, 1891, 375, 388, "b21713595_0002"), "the pieces of jet are sawn into suitable sizes and handed over to the carver or turner", "Whitby", "B", "On Whitby jet."),
    ("bookbinding", "gold_leaf", T, "s1840", "1853-60", eb8(5, "BOOKBINDING", 12, "193108324"), "the metal may be applied only partially to the patterns, or they may be executed wholly in gold-leaf.", "London", "B", "The passage goes on to James Hayday of London."),
    ("bookbinding", "gold_leaf", T, "s1890", 1878, hunt78("0002", "GILDING", 638, 653), "*Gold lettering*, on bound books, is given without size, by laying the gold-leaf on the leather", "", "T", ""),
    ("picture_frame_making", "gold_leaf", T, "s1840", 1839, ure("GOLD", 613, 632), "In this country, *Burnished gilding* is practised by first giving a ground of size whiting, in several successive coats; next applying gilding size; and then the gold leaf", UK, "B", "Gilding of wood in general, of which frames were the chief part."),
    ("paper_staining", "bronze_powder", T, "s1840", 1847, wat("MOSAIC GOLD", 483, 620), "It is chiefly imported from Germany, and under the name of *bronze powder* is much used for ornamental work, particularly paper-hangings.", "", "B", "Imported, so the use described is British."),
    ("letterpress_printing", "bronze_powder", T, "s1840", "1853-60", eb8(18, "PRINTING", 520, "193108326"), "For inferior gold-printing bronze-powder is extensively used.", "", "T", ""),
    # skins, feathers
    ("fur_dressing_dyeing", "fur_skins", T, "s1840", 1856, eb8(10, "FUR TRADE", 345, "193109115"), "the method which has been practised in Paris and London has been so far successful, that the permanence of the colour in the dyed sable is frequently found of equal durability to that of skins of the natural colour.", "London", "B", ""),
    ("fur_dressing_dyeing", "fur_skins", T, "s1907", 1911, FUR11, "In England, for instance, the dressing of sables, martens, foxes, otters, seals, bears, lions, tigers and leopards is first rate", EN, "B", ""),
    ("fur_dressing_dyeing", "seal_skins", T, "s1890", 1877, "P. L. Simmonds, Animal Products: Their Preparation, Commercial Uses, and Value (London, 1877), p. 280 (OCR page marker 306) [animalproductst00simmgoog]", "They are then packed for transportation to London, where all the fur seals are dressed.", "London", "B", ""),
    ("fur_dressing_dyeing", "seal_skins", T, "s1907", 1911, FUR11, "In England, for instance, the dressing of sables, martens, foxes, otters, seals, bears, lions, tigers and leopards is first rate", EN, "B", ""),
    ("tanning", "seal_skins", T, "s1907", 1911, eb11(16, "LEATHER", "330-345", "16-0350-bc6df4"), "The tannage of seal skins is now an important department of the leather industry of the United Kingdom.", UK, "B", ""),
    ("tanning", "seal_skins", T, "s1890", 1882, eb9(1882, 14, "LEATHER", 380, "kp-eb0914-038004-0397m"), "The tanning of seal skins is now an important department of the leather industry of the United Kingdom", UK, "B", ""),
    ("feather_dressing", "bed_feathers", T, "s1840", 1855, eb8(9, "FEATHERS", 495, "193322700"), "The best method of curing the smaller feathers, such as those used for bedding, is to expose them in a dry room to the sun, and, when they are dried, to put them in bags and beat them well with poles", "", "T", ""),
    ("feather_dressing", "bed_feathers", T, "s1890", 1878, hunt78("0002", "DESICCATION", 15, 30), "Feathers treated in this manner have their bulk and elasticity so much increased, that a second tick is found almost invariably necessary to put the feathers into.", "", "T", ""),
    ("ornamental_feather_dressing", "ornamental_feathers", T, "s1890", 1882, spons(1, "FEATHERS", 908, 921), "Before use, the plumes are either bleached or dyed. They are first washed in soap lather, rubbed well with the hands, and passed through clean scalding water.", "", "T", "Ostrich plumes."),
    ("brush_making", "quills", T, "s1840", 1839, ure("HAIR PENCILS", 633, 652), "Nothing now remains to be done but to mount the pencils in quill or tin-plate tubes", "", "T", ""),
    # straw, willow, rushes
    ("straw_plait_making", "plaiting_straw", T, "s1840", 1847, wat("STRAW-PLAT", 636, 773), "consists generally of the stalks of wheat, but sometimes also of those of rice, rye, or darnel grass, which are platted in order to be made up into hats or bonnets.", "", "T", "The article goes on to the English manufacture."),
    ("straw_plait_making", "straw_plait", O, "s1840", 1847, wat("STRAW-PLAT", 636, 773), "consists generally of the stalks of wheat, but sometimes also of those of rice, rye, or darnel grass, which are platted in order to be made up into hats or bonnets.", "", "T", "The article goes on to the English manufacture."),
    ("straw_hat_bonnet_making", "straw_plait", T, "s1840", 1847, wat("STRAW-PLAT", 636, 773), "which are platted in order to be made up into hats or bonnets.", "", "T", ""),
    ("straw_hat_bonnet_making", "straw_plait", T, "s1907", 1907, cd(401), "firms making straw hats were asked to state voluntarily the value of the straw plait and chip braid used by them in the censal year.", UK, "B", "The same page gives net imports of plaiting in 1907, 5,937,000 lbs."),
    ("straw_hat_bonnet_making", "straw_plait", T, "s1907", 1911, eb11(25, "STRAW AND STRAW MANUFACTURES", "1004-1005", "25-1030-420571"), "now vast quantities of plaits are imported at a very cheap rate from Italy, China and Japan. The result is that, while the Luton trade in the manufacture of straw and fancy hats of every description has largely extended", "Luton", "B", ""),
    ("basket_making", "osiers", T, "s1840", 1847, wat("BASKETS", 73, 210), "In England, the osier willow (*Viminalis salix*) is recognised as a most useful material for basketwork of all descriptions.", EN, "B", ""),
    ("basket_making", "osiers", T, "s1907", 1911, eb11(3, "BASKET", "481-483", "03-0498-c9be01"), "Willows for basket-work are extensively grown on the continent of Europe, whence large quantities are exported to Great Britain and the United States", "Great Britain", "B", ""),
    ("basket_making", "osiers", T, "s1890", 1875, eb9(1875, 3, "BASKET", 421, "kp-eb0903-042104-0436m"), "Willows for basket-work are extensively grown in Holland, Belgium, France, and Germany, whence large quantities are exported to Great Britain", "Great Britain", "B", ""),
    ("cooperage", "rushes", T, "s1840", 1847, wat("BULRUSH", 119, 256), "much used for putting between the staves of barrels, and for chair-bottoms and matting. It is imported from Russia and Holland", "", "B", "Imported, so the use described is British."),
    # timber
    ("cabinet_making", "mahogany", T, "s1840", 1847, wat("MAHOGANY", 461, 598), "it has become the principal timber for furniture and cabinet making, having entirely supplanted the walnut, formerly in general use for the same purposes.", UK, "B", ""),
    ("cabinet_making", "mahogany", T, "s1890", 1890, JACK, CAB_Q, UK, "B", ""),
    ("cabinet_making", "walnut_wood", T, "s1890", 1890, JACK, CAB_Q, UK, "B", ""),
    ("wooden_shipbuilding", "mahogany", T, "s1840", 1861, hunt(3, "MAHOGANY", 17, 24), "During the last year the British government required 12,000 tons, paying 10*l.* 17*s.* 6*d.* per ton.", UK, "B", "For the dockyards; private builders were reluctant because of Lloyd's rules."),
    ("cabinet_making", "rosewood", T, "s1840", 1847, wat("ROSEWOOD", 583, 720), "Rosewood is used for cabinet-work, either solid or cut into veneers, nine to an inch; and, next to mahogany, is now the wood most in use for such work. About 1600 tons are annually imported, chiefly from Brazil.", UK, "B", ""),
    ("small_arms_making", "walnut_wood", T, "s1840", 1856, eb8(11, "GUN-MAKING", 96, "193469392"), "Gun-stocks are made almost exclusively of the wood of the walnut tree", "Britain", "B", "The passage compares British and Continental practice."),
    ("pencil_making", "pencil_cedar", T, "s1840", 1861, hunt(1, "CEDAR", 639, 654), "It is imported from America in pieces from 6 to 10 inches square. The grain of the wood is remarkably regular and soft, on which account principally it is used for the manufacture of pencils", "", "B", "Imported, so the use described is British."),
    ("plate_block_engraving", "boxwood", T, "s1840", 1861, hunt(1, "BOX WOOD", 387, 402), "Box wood is exclusively employed by the wood engraver.", "", "T", ""),
    ("wood_turning", "lignum_vitae", T, "s1840", "1853-60", eb8(4, "BLOCK-MACHINERY", 783, "193696086"), "The wood generally used for making sheaves is lignumvitæ", "Portsmouth", "B", "Ships' blocks at Portsmouth dockyard."),
    ("carriage_building", "elm_timber", T, "s1907", 1911, CARR, WHEEL_Q, "", "T", ""),
    ("carriage_building", "ash_timber", T, "s1907", 1911, CARR, WHEEL_Q, "", "T", ""),
    # resins, dyes, pigments, chemicals
    ("varnish_making", "gum_animi", T, "s1890", 1893, thorpe(3, 1893, 898, 911, "b21713595_0003"), "Animé is occasionally substituted for copal, the resulting varnish being harder", "", "T", ""),
    ("varnish_making", "dragons_blood", T, "s1840", 1839, ure("DRAGON'S BLOOD", 408, 427), "Dragon's blood is used chiefly for tingeing spirit and turpentine varnishes, for preparing gold lacquer", "", "T", ""),
    ("varnish_making", "dragons_blood", T, "s1907", 1912, thorpe12(4, 279, 290, "b31355080_0004"), "Dragon's blood is mostly used as a colouring ingredient for varnishes, wood stains, French polish, and the like.", "", "T", ""),
    ("perfumery", "balsam_peru", T, "s1907", 1911, eb11(3, "BALSAM", "285-286", "03-0302-cf0286"), "It is used in perfumery.", "", "T", ""),
    ("perfumery", "balsam_peru", T, "s1890", 1875, eb9(1875, 3, "BALSAM", 292, "kp-eb0903-029207-0307m"), "It is used in perfumery, and in medicine as a stimulant application to indolent sores", "", "T", ""),
    ("dyeing", "sapan_wood", A, "s1840", 1861, hunt(3, "NICARAGUA WOOD", 243, 250), "This wood, and a variety called Peach wood, are sent to this country for the use of the dyers.", UK, "B", "Printed as: Nicaragua wood; Peach wood. The ontology files both with sapan wood."),
    ("paint_colour", "zinc_white", T, "s1840", 1857, eb8(13, "LEAD", 298, "193916150"), "The innocuous oxide of zinc has been introduced as a white paint, in the place of white lead, but it has failed", "", "T", "Tried and given up, by this account."),
    ("paint_colour", "zinc_white", T, "s1907", 1911, eb11(24, "SHIPBUILDING", "922-981", "24-0984-420571"), "Red and white lead, oxide of iron and oxide of zinc form the bases of most of the paints used on steel ships.", "", "T", "After a passage on British Admiralty practice."),
    ("rubber_goods", "zinc_white", T, "s1890", 1882, spons(2, "INDIARUBBER MANUFACTURES", 1148, 65), "A little oxide of zinc, or whiting, is used for white or light-coloured goods", "", "T", ""),
    ("fine_chemicals", "citrate_of_lime", T, "s1890", 1890, thorpe(1, 1890, 565, 578, "b21713595_0001"), CITR_Q, EN, "B", "For citric acid."),
    ("fine_chemicals", "citrate_of_lime", T, "s1907", 1912, thorpe12(2, 73, 84, "b31355080_0002"), CITR_Q, EN, "B", "For citric acid."),
    ("candle_making", "vegetable_tallow", T, "s1907", 1912, VT, VT_Q, "", "T", VT_N),
    ("soap_making", "vegetable_tallow", T, "s1907", 1912, VT, VT_Q, "", "T", VT_N),
    ("seed_crushing", "ground_nuts", T, "s1890", 1882, spons(2, "NUTS", 1358, 275), "for the sake of this oil, they are largely imported to Marseilles, London, and Hamburg.", "London", "B", ""),
    ("woollen_carding_spinning", "camel_hair", T, "s1890", 1882, spons(2, "WOOLLEN MANUFACTURES", 2048, 955), "All varieties of sheep's-wool, alpaca, mohair, goats' hair, and camels' hair", "Great Britain", "B", "Raw materials of the British wool industry as a whole, woollen and worsted."),
    # foods
    ("sauce_condiment_making", "anchovies", T, "s1840", 1861, hunt(1, "ANCHOVY", 158, 173), "a small fish, common in the Mediterranean Sea, employed in the manufacture of anchovy sauce.", "", "T", ""),
    ("spice_grinding", "pepper", T, "s1840", 1861, hunt(3, "PEPPER", 423, 430), "sometimes used in England to manufacture white pepper.", EN, "B", "Penang pepper."),
    ("spice_grinding", "capsicum", T, "s1890", 1892, simmonds("CHILLIES", 87, 98), "when pounded and ground, form Cayenne pepper.", "", "T", ""),
    ("spice_grinding", "mustard_seed", T, "s1840", "1853-60", eb8(15, "MUSTARD", 745, "193592632"), "Large mills are employed for grinding the seed, and for converting it into flour of mustard, the condiment so universally used at our tables.", EN, "B", ""),
    ("spice_grinding", "mustard_seed", T, "s1890", 1878, hunt78("0004", "MUSTARD", 382, 389), "The seeds of black and white mustard are first crushed between rollers and then pounded in mortars.", "", "T", ""),
    ("spice_grinding", "mustard_seed", T, "s1907", 1911, eb11(19, "MUSTARD", "97-98", "19-0112-36f36e"), "Several grades of pure mustard are made containing nothing but the farina of mustard-seed", UK, "B", "The passage describes table mustard as sold in the United Kingdom."),
    ("slaughtering", "live_animals", T, "s1890", 1877, "P. L. Simmonds, Animal Products: Their Preparation, Commercial Uses, and Value (London, 1877), p. 5 (OCR page marker 31) [animalproductst00simmgoog]",
     "we have thus an annual supply of 8,700,000 cwts. of meat per annum, besides 1,000,000 imported animals, which will give about 450,000 cwts.", UK, "B", "Sheep."),
    ("slaughtering", "live_animals", T, "s1907", 1912, "J. T. Critchell and J. Raymond, A History of the Frozen Meat Trade (London, 1912), p. 405 (OCR page marker 544) [historyoffrozenm00crituoft]",
     "can be landed only at specified foreign animals wharves for the purpose of slaughter at the wharf within ten days.", "Birkenhead; Deptford; Glasgow", "B", ""),
    ("meat_fish_preserving", "meat", T, "s1907", 1907, cd(460), "Meat, Poultry, Game, and Fish, preserved, tinned, potted, or bottled", UK, "B", "Output line of the preserved meat trade; it names what the product is made of."),
    ("meat_fish_preserving", "fish", T, "s1907", 1907, cd(460), "Meat, Poultry, Game, and Fish, preserved, tinned, potted, or bottled", UK, "B", "Output line of the preserved meat trade; it names what the product is made of."),
    ("fish_smoking", "fish", T, "s1840", 1855, eb8(9, "FISHERIES", 589, "193322700"), "There is a certain period during which herrings may be removed at once from the pickle to the smoking-house", "Britain", "B", ""),
    ("fish_smoking", "fish", T, "s1907", 1907, cd(465), "Herrings, including Kippers, Bloaters, and Reds", UK, "B", "Output line of the fish-curing trade; it names what the product is made of."),
    ("pickle_making", "pickling_vegetables", T, "s1907", 1911, eb11(21, "PICKLE", 584, "21-0610-a4561d").replace("pp.", "p."), "Domestic pickles are made from small cucumbers, onions, cauliflowers, cabbages, mangoes and unripe walnuts", "", "T", ""),
    ("jam_fruit_preserving", "lemons_oranges", T, "s1907", 1911, eb11(20, "ORANGE", "148-151", "20-0174-ef0ebb"), "The fruit is imported into Great Britain and the United States in considerable quantities for the manufacture of orange marmalade", "Great Britain", "B", ""),
    ("jam_fruit_preserving", "lemons_oranges", T, "s1890", 1884, eb9(1884, 17, "ORANGE", 810, "kp-eb0917-081002-0873m"), "The fruit is imported into Great Britain and the United States in considerable quantities for the manufacture of the favourite confection known as orange marmalade", "Great Britain", "B", ""),
    ("jam_fruit_preserving", "fresh_fruit", T, "s1907", 1911, eb11(11, "FRUIT AND FLOWER FARMING", "260-270", "11-0273-7a322f"), "some is sent to a neighbouring jam factory at Histon", "Histon", "B", "English-grown fruit."),
    ("cheese_making", "rennet", A, "s1840", "1853-60", eb8(7, "DAIRY", 621, "193109114"), "To produce cheese of the best quality, it is indispensable that the rennet be sweet and good", "", "T", ""),
    ("cheese_making", "rennet", A, "s1907", 1912, "T. E. Thorpe, A Dictionary of Applied Chemistry, rev. ed. (1912), vol. 1, p. 744 (OCR page marker 753) [dictionaryofappl01thoruoft]", "in the majority of cheeses, rennet is used to precipitate the casein.", "", "T", ""),
    ("cocoa_chocolate_making", "cocoa_butter", T, "s1907", 1912, thorpe12(2, 47, 58, "b31355080_0002"), "best chocolates contain cacao butter only.", "", "T", ""),
]
# (process, material, slice) -> (work and year it was carried over from, citation of that printing)
CARRIED = {
    ("oatmeal_milling", "oats", "s1890"): ("Ure-Hunt (1861)", hunt(2, "GROATS", 413, 420)),
    ("oatmeal_milling", "oats", "s1907"): ("Britannica 9th ed. (1884)", eb9(1884, 17, "OAT", 696, "kp-eb0917-069601-0753m")),
    ("patent_still_distilling", "rye", "s1907"): ("Thorpe, Dictionary of Applied Chemistry (1890)", ALC90),
    ("patent_still_distilling", "oats", "s1907"): ("Thorpe, Dictionary of Applied Chemistry (1890)", ALC90),
    ("patent_still_distilling", "buckwheat", "s1890"): ("Ure-Hunt (1861)", hunt(1, "BUCKWHEAT", 467, 482)),
    ("tin_smelting", "tin_ore", "s1907"): ("Thorpe, Dictionary of Applied Chemistry (1893)", thorpe(3, 1893, 836, 849, "b21713595_0003")),
    ("chemicals_nes", "chrome_iron_ore", "s1907"): ("Thorpe, Dictionary of Applied Chemistry (1890)", thorpe(1, 1890, 555, 568, "b21713595_0001")),
    ("abrasive_paper", "emery", "s1890"): ("Ure-Hunt (1861)", hunt(2, "EMERY", 123, 130)),
    ("jewellery_making", "jet", "s1907"): ("Thorpe, Dictionary of Applied Chemistry (1891)", thorpe(2, 1891, 375, 388, "b21713595_0002")),
    ("bookbinding", "gold_leaf", "s1890"): ("Ure, Dictionary of Arts (1839)", ure("GOLD", 614, 633)),
    ("letterpress_printing", "bronze_powder", "s1840"): ("Britannica 7th ed. (1842)", "Britannica 7th ed. (1842), s.v. PRINTING"),
    ("feather_dressing", "bed_feathers", "s1890"): ("Ure-Hunt (1861)", hunt(2, "DESICCATION", 12, 19)),
    ("cement_lime", "puzzolana_trass", "s1890"): ("Simmonds, Dictionary of Trade Products (1863)", "P. L. Simmonds, A Dictionary of Trade Products (London, 1863), s.v. PUZZOLANA, https://archive.org/details/cihm_47512"),
    ("tanning", "seal_skins", "s1907"): ("Britannica 9th ed. (1882)", eb9(1882, 14, "LEATHER", 380, "kp-eb0914-038004-0397m")),
    ("basket_making", "osiers", "s1907"): ("Britannica 9th ed. (1875)", eb9(1875, 3, "BASKET", 421, "kp-eb0903-042104-0436m")),
    ("wood_turning", "lignum_vitae", "s1840"): ("Britannica 7th ed. (1842)", "Britannica 7th ed. (1842), vol. 4, s.v. BLOCK-MACHINERY, p. 705"),
    ("perfumery", "balsam_peru", "s1907"): ("Britannica 9th ed. (1875)", eb9(1875, 3, "BALSAM", 292, "kp-eb0903-029207-0307m")),
    ("fine_chemicals", "citrate_of_lime", "s1907"): ("Thorpe, Dictionary of Applied Chemistry (1890)", thorpe(1, 1890, 565, 578, "b21713595_0001")),
    ("spice_grinding", "capsicum", "s1890"): ("Simmonds, Dictionary of Trade Products (1863)", "P. L. Simmonds, A Dictionary of Trade Products (London, 1863), s.v. CHILLIES, https://archive.org/details/cihm_47512"),
    ("spice_grinding", "mustard_seed", "s1890"): ("Ure-Hunt (1861)", hunt(3, "MUSTARD", 215, 222)),
    ("spice_grinding", "mustard_seed", "s1907"): ("Britannica 9th ed. (1884)", eb9(1884, 17, "MUSTARD", 112, "kp-eb0917-011201-0123m")),
    ("jam_fruit_preserving", "lemons_oranges", "s1907"): ("Britannica 9th ed. (1884)", eb9(1884, 17, "ORANGE", 810, "kp-eb0917-081002-0873m")),
}


def main():
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in ("materials", "definitions", "material_commodity_crosswalk", "links", "link_reviews")}
    rows = {n: v[1] for n, v in tabs.items()}

    def add(table, key, **row):
        if not any(all(r[k] == row[k] for k in key) for r in rows[table]):
            rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    for k, (lab, fam, d, sc, ex, alt, heads) in MATERIALS.items():
        mid = "mat:" + k
        add("materials", ["material_id"], material_id=mid, material_label=lab, kind="substance", family=fam, note="Added from the review of import headings without a material (2026-12-27).")
        add("definitions", ["concept_id"], concept_id=mid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt, definition_basis=BASIS)
        for c, rel, h in (HEADS[heads] if isinstance(heads, str) else heads):
            add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id=mid, concept_id="htc:" + c, relation=rel, basis=f'heading "{h}"')
    for m, c, rel, h in COVERED:
        add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id="mat:" + m, concept_id="htc:" + c, relation=rel, basis=f'heading "{h}"')
    for r in rows["definitions"]:
        if r["concept_id"] == "mat:tin":
            r["exclusion_note"] = r["exclusion_note"].replace("which has no material id and is the output", "mat:tin_ore, the output")

    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    trade = {r["process_id"]: r["home_trade_id"] for r in read(CUR / "curated_v5_processes.tsv")[1]}
    byid = {l["link_id"]: l for l in rows["links"]}
    held = json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"]
    reserved = {(byid[i]["process_id"], m) for i in held if i in byid for m in byid[i]["material_ids"].split("; ")}
    tag, have = f"reading pass {ROUND}, claim ", {l["placement_basis"] for l in rows["links"]}
    n, added, left_out = FIRST_ID, 0, 0
    for i, (p, m, (direction, relation, yk), sl, year, cite, quote, place, grade, note) in enumerate(LINKS, 1):
        pid, mid = "proc:" + p, "mat:" + m
        if (pid, mid) in reserved:   # kept for the held-out test
            left_out += 1
            continue
        lid, n = f"R{n}", n + 1
        if tag + str(i) in have:
            continue
        added += 1
        work, first = CARRIED.get((p, m, sl), ("", ""))
        scope, earlier = (f"text carried over from {work}", f"Earlier printing: {first}.") if work else ("", "")
        add("links", ["link_id"], link_id=lid, process_id=pid, trade_id=trade[pid], direction=direction, relation=relation, yield_kind=yk, material_ids=mid,
            material_label=label[mid], slice=sl, source_year=str(year), source_citation=cite, quote=quote,
            evidence_kind="census_return" if "Cd. 6320" in cite else "works_practice", quote_checked=f"ocr_exact_{ROUND}", place_scope=place, year_scope=scope,
            practice="failed" if (p, m, sl) == ("paint_colour", "zinc_white", "s1840") else "", placement_basis=tag + str(i), notes=" ".join(x for x in (note, earlier) if x))
        add("link_reviews", ["link_id", "review_round"], link_id=lid, process_id=pid, review_round=ROUND, reviewer="Claude (claude-opus-5-6)", reviewed_on=ON, grade=grade,
            finding="British practice in the passage" if grade == "B" else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added, {left_out} left out")


if __name__ == "__main__":
    main()
