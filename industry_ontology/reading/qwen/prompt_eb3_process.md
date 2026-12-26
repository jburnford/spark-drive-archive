You read passages from the Encyclopaedia Britannica, 3rd edition (1797) and its supplement (1801), to test what a historical ontology of
British industry says about one process of production. Answer with JSON only.

## The task

The message gives one PROCESS with its definition, what it does not include, and the other processes of its trade; then
CLAIMS, numbered Q1, Q2, …, each saying that the process takes a material in or gives one out; then PASSAGES, each headed
`=== P<n> | article | pages ===`.

The claims come mostly from books of 1840 to 1912 and from general knowledge. **Many had not begun in 1797, and some are
wrong.** Expect `not_in_passages` often. Say what the passages show. Never use your own knowledge to confirm a claim.

## The language and the science of 1797

- The scan reads some long s as f: "foap" is soap, "fait" may be salt. Copy the quote as it stands.
- Names differ: fossil or mineral alkali, natron = soda; vegetable alkali = potash; volatile alkali = ammonia; vitriolic acid, oil of
  vitriol = sulphuric acid; marine acid = hydrochloric acid; aqua fortis = nitric acid; green vitriol, copperas = iron sulphate; fixed
  air = carbonic acid; dephlogisticated marine acid = chlorine; calx = oxide; sugar of lead = lead acetate; ley = lye.
- Report **practice**, never theory. What a workman put in, took out or made is evidence. Why it worked (phlogiston, affinities, salts and
  sulphurs, medical virtues) is the belief of the time: never quote it as proof of a claim.
- "It is said", a hope, a premium offered, an experiment, or a plan ("might be made") is not a practice.

## Verdict for each claim

- `confirmed`: a passage says this process uses (or gives) this material, as a practice of the time of writing.
- `former`: a passage says it was used or made this way once, or has been given up or largely replaced. **Mind the tense.**
  The articles tell the history of a trade before its present state. If the sentence, or the paragraph around it, tells in
  the past tense how the work used to be done ("the body consisted of rabbits' fur", "stiffening was effected with"), the
  verdict is `former`, even if no one says it was given up. Confirm only from a passage on present practice.
- `contradicted`: a passage says something that cannot be true if the claim is. A passage that only names other materials
  does not contradict it: that is `not_in_passages`.
- `not_in_passages`: the passages do not say. Right whenever you are unsure.

For every verdict except `not_in_passages` give:
- `passage` and `quote`: one unbroken span copied exactly from the passage, 40 words or fewer. It must name the material,
  and name or plainly refer to the process or its product.
- `material_as_printed`: the words for the material exactly as they stand in the quote.
- `role_found`: `in` (worked up into the product), `aux` (used up but not part of the product: fuel, flux, mordant,
  reagent), `out` (a main product), `by` (a by-product), or `not_stated`. Never copy the claim's role unless the passage shows it.
- `place`: `britain` only if words in the same paragraph place this very practice in Great Britain, England, Scotland,
  Wales, Ireland, the United Kingdom or a town there; `foreign` if they place it elsewhere; else `general`.
- `place_words`: for `britain` and `foreign`, the words that place it, copied exactly from the passage. Empty for `general`.

## Unexpected

In `additions` list other materials the passages show this process using or giving that no claim names. Begin with
whatever matters most: a main material or product that is missing, or a new material that has replaced an old one. Leave out
machines, tools and parts. At most 12.

## Rules

1. The passage must be about this process, not a neighbouring one named under OTHER PROCESSES, not the chemistry of the
   substance, and not a later use of the product.
2. Keep the form printed: seed is not oil, yarn is not fibre, raw hide is not leather, ore is not metal. Confirm only the
   same goods in the same form.
   Beware of a product of the material: "lard yields lard oil, which is used in soap" does not confirm lard.
3. An experiment, a patent or a proposal is not a practice: leave it out.
4. `material_id` in additions must come from the material list and mean the same goods in the same form. Otherwise leave
   it empty.

## Answer

{"verdicts": [{"q": "Q1", "verdict": "confirmed", "passage": "P2", "quote": "...", "material_as_printed": "...",
"role_found": "in", "place": "general", "place_words": ""}, {"q": "Q2", "verdict": "not_in_passages"}],
"additions": [{"role": "in", "material_id": "mat:...", "material_as_printed": "...", "passage": "P1", "quote": "...",
"status": "current", "place": "general", "place_words": ""}]}

Give a verdict for every claim. `status` in additions is `current` or `former`, by the same rule on tense.

## Material list (id: label)

mat:abaca: Abaca
mat:acetic_acid: Acetic acid and acetates (wood distillation)
mat:albumen: Albumen
mat:alder_bark: Alder bark
mat:alizarine: Alizarine (artificial)
mat:alkali: Alkali (kind not stated)
mat:alkali_waste: Alkali waste (tank waste)
mat:alkanet: Alkanet
mat:almond_oil: Almond Oil
mat:almonds: Almonds
mat:aloes: Aloes
mat:alum: Alum (common, made in Britain)
mat:alum_roach: Alum Roach
mat:alum_slate: Alum-slate (Whitby alum shale)
mat:alum_stone: Alum-stone (alunite, Tolfa)
mat:aluminous_coal_shale: Bituminous shale and slate-clay of the coal measures (alum ore)
mat:amber: Amber
mat:ambergris: Ambergris
mat:american_spruce: American spruce
mat:american_white_pine: American white pine (Weymouth pine)
mat:ammoniacal_liquor: Ammoniacal (gas) liquor
mat:aniline: Aniline
mat:animal_charcoal: Animal charcoal (bone black, char)
mat:aniseed: Aniseed
mat:annatto_flag: Annatto Flag
mat:anthracene: Anthracene
mat:antimony: Antimony (regulus)
mat:antimony_ore: Antimony Ore
mat:arachis_oil: Arachis Oil
mat:archil: Archil (prepared lichen dye paste)
mat:argol: Argol
mat:arsenic: Arsenic
mat:asbestos: Asbestos (raw fibre)
mat:asbestos_goods: Asbestos goods (packing, cloth, millboard)
mat:asphalt_or_bitumen: Asphalt or Bitumen
mat:atropa_belladonna: Atropa Belladonna
mat:ball_clay: Ball clay (pipe clay)
mat:bar_iron: Bar iron (wrought iron in merchant bars)
mat:barilla: Barilla
mat:barilla_plants: Barilla plants (Salsola, Salicornia)
mat:bark_quercitron: Bark Quercitron
mat:barley: Barley
mat:basic_slag: Basic slag
mat:beer: Beer
mat:bees_wax: Bees Wax
mat:beet_sugar: Beet sugar (refining state not stated)
mat:benzol: Benzol
mat:bergamot: Bergamot
mat:berries_yellow: Berries Yellow
mat:bicarbonate_of_soda: Bicarbonate of soda
mat:bichromate_of_potash: Bichromate of Potash
mat:birch_bark_oil: Oil of birch bark (for Russia leather)
mat:bismuth: Bismuth
mat:black_ash: Black ash
mat:blast_furnace_slag: Blast-furnace slag
mat:bleaching_powder: Bleaching powder
mat:blister_steel: Blister steel (cemented bar)
mat:blood: Blood
mat:blue_vitriol: Blue Vitriol
mat:boiled_off_liquor: Boiled-off liquor (silk soap liquor)
mat:bone_ash: Bone ash (calcined bones in powder)
mat:bone_fat: Bone fat (bone grease)
mat:bone_tar: Bone tar
mat:bones: Bones
mat:boots_shoes: Boots and shoes
mat:boracic_acid: Boracic acid
mat:borate_of_lime: Borate of lime (boronatrocalcite, pandermite, colemanite)
mat:borax: Borax
mat:brass: Brass
mat:brewers_grains: Brewers' grains
mat:brimstone: Brimstone (sulphur)
mat:bristles: Bristles
mat:brushes: Brushes and brooms
mat:burnt_ore: Burnt pyrites (burnt ore, purple ore)
mat:calf_skins: Calf skins and kips (untanned)
mat:calomel: Calomel
mat:camphor_refined: Camphor Refined
mat:camwood: Camwood (African red dyewood)
mat:candles: Candles
mat:canes_rattans_not_ground: Canes Rattans not Ground
mat:caoutchouc: Caoutchouc (india-rubber)
mat:carbolic_acid: Carbolic Acid
mat:cardamom: Cardamom
mat:casks: Casks, barrels and tubs
mat:cassia_buds: Cassia Buds
mat:cattle_foods: Cattle foods (compound cakes and meals)
mat:caustic_potash: Caustic potash
mat:caustic_soda: Caustic soda
mat:cement: Portland cement
mat:chalk: Chalk
mat:chay_root: Chay root (Indian madder-like red root)
mat:china_clay: China clay
mat:china_earthenware: China and earthenware
mat:china_grass: China grass (rhea, ramie)
mat:chlorate_of_potash: Chlorate of Potash
mat:cinchona_alkaloids_other: Cinchona alkaloids other than quinine
mat:cinchona_bark: Cinchona bark (Peruvian bark)
mat:citric_acid: Citric Acid
mat:clay: Clay (brick clay or kind not stated)
mat:coal: Coal
mat:coal_gas: Coal gas
mat:coal_tar: Coal tar
mat:coal_tar_dyes: Coal-tar dyes
mat:coal_tar_naphtha: Coal-tar naphtha
mat:coal_tar_pitch: Coal-tar pitch
mat:cobalt_ore: Cobalt Ore
mat:cocculus_indicus: Cocculus Indicus
mat:cochineal: Cochineal
mat:cocoa: Cocoa
mat:cocoa_chocolate: Cocoa and chocolate
mat:coconut_oil: Coconut oil
mat:coir_fibre: Coir fibre (coconut fibre)
mat:coir_yarn: Coir yarn
mat:coke: Coke
mat:colour_lakes: Coal-tar colour lakes
mat:copper: Copper (unwrought)
mat:copper_ore: Copper ore
mat:copper_regulus: Copper regulus (matte) and precipitate
mat:copperas: Copperas
mat:cordage: Cordage, ropes and twine
mat:cordage_and_cables_coir: Coir cordage and cables
mat:coriander: Coriander
mat:cork: Cork (unmanufactured)
mat:cork_tree_bark: Cork-tree (inner) bark
mat:cornish_stone: Cornish stone (china stone)
mat:corrosive_sublimate: Corrosive sublimate (mercuric chloride)
mat:cotton_piece_goods: Cotton piece goods (grey)
mat:cotton_raw: Raw cotton
mat:cotton_seed: Cotton seed
mat:cotton_waste: Cotton waste
mat:cotton_yarn: Cotton yarn
mat:cottonseed_oil: Cottonseed oil
mat:cow_dung: Cow dung (dung beck)
mat:cream_of_tartar: Cream of Tartar
mat:creosote: Creosote
mat:cudbear: Cudbear
mat:curled_hair: Curled hair
mat:cut_corks: Cut corks and cork manufactures
mat:cutch: Cutch
mat:dammer: Dammer
mat:dextrine: Dextrine (British gum)
mat:divi_divi: Divi Divi
mat:dried_blood: Dried blood
mat:dung_substitute: Dung substitutes (silicate, arseniate or phosphate of soda)
mat:dye_woods_logwood: Dye Woods Logwood
mat:egg_yolks: Egg yolks
mat:elemi: Elemi
mat:esparto: Esparto
mat:explosives: Explosives and propellants
mat:finished_piece_goods: Bleached, dyed and printed yarns and piece goods
mat:fireclay: Fireclay
mat:fish_oil: Fish Oil
mat:flax: Flax
mat:flax_tow: Flax tow (codilla)
mat:flint_glass: Flint glass
mat:flints: Flints (raw: chalk and beach flints)
mat:flour: Wheat flour
mat:flummery: Flummery (wheat-starch scum)
mat:fresh_milk: Fresh Milk
mat:fullers_earth: Fuller's earth
mat:galls: Galls
mat:galvanized_sheets: Galvanized sheets
mat:gamboge: Gamboge
mat:ganister: Ganister
mat:gentian: Gentian
mat:glass: Glass (window, plate and bottle)
mat:glucose: Glucose
mat:glue: Glue
mat:glue_pieces: Glue pieces (hide parings)
mat:glycerine: Glycerine
mat:grain_unmalted: Unmalted grain (for distilling)
mat:greaves_for_dogs: Greaves for Dogs
mat:ground_cornish_stone: Ground Cornish stone (ground china stone)
mat:ground_flint: Ground flint (calcined, flint powder)
mat:gum_arabic: Gum Arabic
mat:gum_benzoin: Gum Benzoin
mat:gum_copal: Gum Copal
mat:gum_mastic: Gum Mastic
mat:gum_senegal: Gum Senegal
mat:gum_tragacanth: Gum tragacanth
mat:gunpowder: Gunpowder
mat:gut_strings: Gut strings (catgut)
mat:guts: Guts (raw intestines)
mat:gypsum: Gypsum (raw)
mat:hard_soap: Hard soap (soda soap: curd, mottled, yellow)
mat:hats: Hats, bonnets and caps
mat:hemp: Hemp
mat:hides: Hides (raw)
mat:honey: Honey
mat:hops: Hops
mat:horns_hoofs: Horns and hoofs
mat:horse_hair: Horse Hair
mat:human_hair: Human hair
mat:indigo: Indigo
mat:invert_sugar: Invert sugar
mat:iodine: Iodine
mat:iron_liquor: Iron liquor (acetate/pyrolignite of iron)
mat:iron_ore: Iron ore
mat:isinglass: Isinglass
mat:ivory: Ivory (elephants' teeth)
mat:ivory_articles: Articles of ivory, bone and horn
mat:jalap: Jalap
mat:joinery: Joinery and other wood manufactures
mat:juniper_berries: Juniper Berries
mat:junk: Junk (old rope)
mat:junk_and_oakum: Junk and Oakum
mat:jute: Jute
mat:jute_waste: Jute waste and cuttings
mat:jute_yarn: Jute yarn
mat:kapok: Kapok
mat:kelp: Kelp
mat:kermes: Kermes (grain)
mat:kid_skins: Kid and lamb skins (for gloves)
mat:lac_dye: Lac dye
mat:lamp_black: Lamp black and vegetable black
mat:larch_bark: Larch bark
mat:lard: Lard
mat:lead_ore: Lead ore
mat:leather: Leather (form not stated)
mat:leather_dressed: Leather, dressed (curried or tawed)
mat:leather_japanned: Leather, varnished, japanned or enamelled
mat:leather_undressed: Leather, undressed (tanned hides and skins)
mat:lignum_quassia: Lignum Quassia
mat:lime: Lime
mat:lime_juice: Lime (lemon) juice
mat:limestone: Limestone
mat:linen_piece_goods: Linen piece goods
mat:linen_yarn: Linen yarn
mat:linseed: Linseed
mat:linseed_oil: Linseed oil
mat:liquorice: Liquorice
mat:litharge: Litharge
mat:litmus: Litmus
mat:lubricating_oils: Lubricating oils and greases
mat:madder: Madder
mat:madder_garancine: Madder Garancine
mat:madder_munjeet: Madder Munjeet
mat:maize: Maize
mat:malt: Malt
mat:manganese_ore: Manganese Ore
mat:margarine: Margarine
mat:masts: Masts
mat:matches: Matches
mat:methylated_spirit: Methylated spirit
mat:mica: Mica (sheet and ground mica of commerce)
mat:mica_clay: Fine mica (mica clay) from china-clay washing
mat:mimosa_bark: Mimosa Bark
mat:mineral_phosphate: Mineral phosphate (phosphate of lime)
mat:mineral_pigment_iron_oxides_ochres_c: Mineral Pigment Iron Oxides Ochres &c
mat:minium: Minium
mat:mohair_alpaca: Mohair, alpaca and other hair
mat:molasses: Molasses
mat:morphia: Morphia
mat:muriate_of_potash: Muriate of potash (potassium chloride)
mat:muriatic_acid: Muriatic Acid
mat:musk: Musk
mat:myrabolans: Myrobalans
mat:myrrh: Myrrh
mat:naphtha: Naphtha (kind not stated)
mat:neem_oil: Neem Oil
mat:new_zealand_flax: New Zealand flax (Phormium tenax)
mat:nickel_ore: Nickel Ore
mat:niger_seed: Niger Seed
mat:nitrate_of_lead: Nitrate of lead
mat:nitrate_of_silver: Nitrate of silver (marking ink)
mat:nitrate_of_soda: Nitrate of soda (cubic nitre)
mat:nitric_acid: Nitric acid
mat:nitrobenzol: Nitro-benzol
mat:noils: Noils
mat:northern_pine: Northern pine (Scotch or Baltic fir; red or yellow deal)
mat:nutmeg_and_mace_oils: Essential oils of nutmeg and mace
mat:nux_vomica: Nux Vomica
mat:oakum: Oakum
mat:oil_cake: Oil cake
mat:oil_castor: Oil Castor
mat:oil_fish_cod_liver: Oil Fish Cod Liver
mat:oil_kind_not_stated: Oil (kind not stated)
mat:oil_lard: Oil Lard
mat:old_copper_brass: Old copper and scrap brass
mat:oleine: Oleine (commercial oleic acid, "red oil", "wool oil")
mat:oleo_margarine_or_oleo_oil: Oleo Margarine or Oleo Oil
mat:olibanum: Olibanum
mat:olive_oil: Olive Oil
mat:opium: Opium
mat:orchal: Orchal
mat:orpiment: Orpiment (yellow sulphide of arsenic)
mat:otto_of_roses: Otto of Roses
mat:oxalic_acid: Oxalic Acid
mat:paints_colours: Paints and colours (manufactured)
mat:palm_kernel_oil: Palm-kernel oil
mat:palm_kernels: Palm kernels
mat:palm_oil: Palm oil
mat:paper: Paper and board
mat:paraffin_wax: Paraffin wax
mat:pearl_and_pot_ashes: Pearl and Pot Ashes
mat:peat: Peat
mat:peruvian_guano: Peruvian (nitrogenous) guano
mat:phosphatic_guano: Phosphatic guano
mat:phosphorus: Phosphorus
mat:piassava_fibre_and_other_fibres_for_brush_making: Piassava Fibre and other Fibres for Brush Making
mat:pig_iron: Pig iron
mat:pig_lead: Pig lead
mat:pigeon_dung: Pigeons' and dogs' dung (bate, puer)
mat:plaster_of_paris: Plaster of Paris (burnt gypsum)
mat:plumbago: Plumbago
mat:prussian_blue: Prussian Blue
mat:prussiate_of_potash: Prussiate of potash (yellow)
mat:puddled_bars: Puddled bars
mat:pulled_wool: Fellmongers' (skin) wool
mat:pyrites: Pyrites
mat:quicksilver: Quicksilver (mercury)
mat:quillaia_bark: Quillaia (soap) bark
mat:quinine_sulphate: Quinine sulphate
mat:radix_ipecacoanhoe: Radix Ipecacoanhoe
mat:rags: Linen and cotton rags
mat:rape_oil: Rape oil
mat:rape_seed: Rape seed
mat:raw_silk: Raw silk
mat:raw_sugar: Raw sugar
mat:red_liquor: Red liquor (acetate/pyrolignite of alumina)
mat:red_sanders: Red sanders (red sandal wood)
mat:refined_sugar: Refined sugar
mat:rhubarb: Rhubarb
mat:rice: Rice
mat:rosin: Rosin
mat:rosin_oil: Rosin oil
mat:rough_fat: Rough fat from slaughterhouses
mat:rubber_goods: India-rubber goods
mat:rye_meal: Rye meal
mat:safflower: Safflower
mat:saffron: Saffron
mat:sal_ammoniac: Sal ammoniac
mat:salt: Salt
mat:salt_cake: Salt cake (sulphate of soda)
mat:saltpetre: Saltpetre (nitre)
mat:sand: Sand
mat:sandal_wood: Sandal wood
mat:sandalwood_oil: Sandalwood oil (santal oil)
mat:sandarac: Sandarac
mat:sapan_wood: Sapan wood and peachwood
mat:sarsaparilla: Sarsaparilla
mat:scammony: Scammony
mat:scrap_iron: Scrap iron and steel
mat:seaweed: Sea-weed (wrack, fucus) for kelp
mat:seed_oils: Seed oils (kind not stated)
mat:senna: Senna
mat:shale_naphtha: Shale naphtha
mat:sheep_dung: Sheep dung
mat:sheepskins: Sheepskins (undressed)
mat:shellac: Shellac
mat:ships: Ships
mat:shoddy_mungo: Shoddy and mungo (pulled wool from rags)
mat:shumach: Shumach
mat:silk_cocoons: Silk cocoons
mat:silk_noils: Silk combing refuse (silk noils)
mat:size_gelatine: Size and gelatine
mat:skins_furs_pelts_beaver: Skins Furs Pelts Beaver
mat:skins_furs_pelts_goat_undressed: Skins Furs Pelts Goat undressed
mat:skins_furs_pelts_rabbit: Skins Furs Pelts Rabbit
mat:smalts: Smalts
mat:soap: Soap (kind not stated)
mat:soapers_salts_and_waste: Soapers' Salts and Waste
mat:soda_ash: Soda ash
mat:soda_compounds: Soda compounds (as the 1907 Census groups them)
mat:soft_soap: Soft soap (potash soap)
mat:sour_milk_whey: Sour milk, buttermilk and sour whey (bleachers' sours)
mat:spelter: Spelter (zinc)
mat:spent_madder: Spent (partly exhausted) madder
mat:spent_oxide: Spent oxide of the gasworks
mat:spent_shale: Spent shale (retort residue)
mat:spent_tan: Spent tan
mat:spermaceti: Spermaceti and sperm oil
mat:spices_cassia_lignea: Spices Cassia Lignea
mat:spices_cinnamon: Spices Cinnamon
mat:spices_cloves: Spices Cloves
mat:spices_nutmegs: Spices Nutmegs
mat:spiegeleisen: Spiegeleisen and ferro-manganese
mat:spirits: Spirits
mat:spun_silk_yarn: Spun silk yarn
mat:stale_urine: Stale urine (lant)
mat:starch: Starch
mat:staves: Staves
mat:stearic_acid: Candle stearine (stearic and palmitic acids)
mat:stearine: Stearine (pressed fat)
mat:stearine_pitch: Stearine pitch (from cotton-oil foots)
mat:steel_ingots: Steel ingots
mat:steel_ingots_bars: Steel blooms, billets and bars
mat:storax: Storax
mat:sugar: Sugar (form not stated)
mat:sugar_of_lead: Sugar of Lead
mat:sulphate_of_alumina: Sulphate of alumina
mat:sulphate_of_ammonia: Sulphate of ammonia
mat:sulphate_of_potash: Sulphate of potash
mat:sulphate_of_zinc: Sulphate of zinc (white vitriol)
mat:sulphuret_of_lime: Sulphuret of lime (calcareous hepar: lime boiled with brimstone)
mat:sulphuric_acid: Sulphuric acid
mat:superphosphate: Superphosphate
mat:tallow: Tallow
mat:tanning_bark: Tanning bark (oak and other)
mat:tar: Tar
mat:tarred_hemp_yarn: Tarred hemp yarn
mat:tartaric_acid: Tartaric acid
mat:teazles: Teazles (fuller's thistle, Dipsacus fullonum)
mat:thames_mud: Alluvial mud and clay (cement)
mat:thrown_silk: Thrown silk
mat:timber_hewn: Timber, hewn (fir, oak and other)
mat:timber_oak: Timber Oak
mat:timber_sawn: Sawn timber (deals, battens, planks)
mat:tin: Tin (block tin)
mat:tin_foil: Tin foil
mat:tin_salts: Tin salts and spirits (proto- and perchloride of tin, stannate of soda)
mat:tincal: Tincal (crude borax)
mat:tinplate: Tinplate
mat:tobacco_leaf: Tobacco, unmanufactured
mat:tobacco_manufactured: Manufactured tobacco, cigars and cigarettes
mat:tops: Tops (combed wool)
mat:tortoise_or_turtle_shell_unmanufactured: Tortoise or Turtle Shell Unmanufactured
mat:turmeric: Turmeric
mat:turpentine_oil: Oil of turpentine
mat:umber: Umber
mat:valonia: Valonia
mat:vanilla: Vanilla
mat:varnish: Varnish
mat:verdigris: Verdigris
mat:vermillion: Vermillion
mat:vinegar: Vinegar
mat:walnut_peels: Walnut peels and root
mat:waste_silk: Waste silk (floss, husks and throwsters' refuse)
mat:weld: Weld
mat:weld_extract: Weld extract (yellow colour)
mat:whale_fins: Whale Fins
mat:whale_oil: Whale oil (train oil)
mat:wheat: Wheat
mat:wheat_offals: Wheat offals (bran, sharps)
mat:white_deal: White deal (Norway spruce)
mat:white_lead: White lead
mat:wigs_and_hair_work: Wigs and hair work
mat:willow_bark: Willow bark
mat:woad: Woad
mat:wood_and_timber_dye_woods_brazil_wood: Wood and Timber Dye Woods Brazil Wood
mat:wood_and_timber_dye_woods_fustic: Wood and Timber Dye Woods Fustic
mat:wood_and_timber_hewn_teak: Wood and Timber Hewn Teak
mat:wood_ashes: Wood ashes (for pot and pearl ash)
mat:wood_charcoal: Wood charcoal
mat:wood_for_distilling: Wood for distilling
mat:wood_naphtha: Wood naphtha (wood spirit)
mat:wood_pitch: Wood pitch
mat:wood_pulp: Wood pulp
mat:wool: Wool (sheep and lambs')
mat:woollen_cloth: Woollen cloth (including shoddy cloths)
mat:woollen_rags: Woollen rags
mat:worsted_yarn: Worsted yarn
mat:yeast: Yeast
mat:zaffre: Zaffre
mat:zinc_ore: Zinc ore (blende, calamine)
