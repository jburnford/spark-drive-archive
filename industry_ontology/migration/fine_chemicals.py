"""Camphor refining, and more inputs for fine chemicals, ammonia salts and sugar of lead (2026-12-27).

usage: python3 industry_ontology/migration/fine_chemicals.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Drafted at the user's direction, 2026-12-27.

Why: CUST 4 has unrefined camphor under several headings, but v5 had only refined camphor and no process that refined it; tartaric acid,
citric acid, sugar of lead and carbonate of ammonia were inputs that nothing made; and fine chemicals lacked most of its raw materials.
Read in Ure 1839, Ure-Hunt 1861, Spons 1882, Thorpe 1890-93 and 1912, and the 8th and 11th Britannica.
Role: transforms if it stays in the product, otherwise uses_as_auxiliary (role rule of eb1911_links.py).
Grade: B where the passage states British practice, otherwise T. Text carried over from an earlier printing is marked in year_scope.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402
from stranded_imports import eb11, hunt, spons, thorpe, thorpe12, ure  # noqa: E402

ROUND, ON, FIRST_ID = "fine_chemicals_20261227", "2026-12-27", 3840   # ids from R3840
BASIS, TRADE = "proposed (knowledge)", "trade:chemicals_coal_tar_products_drugs_and_perfumery"
S = "same_goods"
MATERIALS = {
    "camphor_crude": ("Camphor, crude", "drugs_botanicals", "The unrefined camphor of Formosa, Japan and China, in greyish or pinkish grains, as imported.",
                      "Unrefined camphor in tubs and chests, bought by the refiner.", "Not refined camphor (mat:camphor_refined). Not oil of camphor.",
                      "crude camphor; unrefined camphor", [("1791", S, "Camphor Unrefined"), ("1935", S, "Camphire Unrefined")]),
    "bromine": ("Bromine", "alkali_acid", "The dark red liquid element got from the mother-liquors of salt and potash works and of kelp.",
                "Bromine from Stassfurt, America and Scotland, bought to make bromides.", "Not iodine (mat:iodine). Not the bromides made from it.", "",
                [("doc_bromine", S, "Bromine")]),
}
COVERED = [("camphor_refined", "1890", S, "Camphire Refined")]

T, A = ("input", "transforms", ""), ("input", "uses_as_auxiliary", "")
UK, EN = "United Kingdom", "England"

CAM39 = ure("CAMPHOR", 245, 264)
CAM82 = spons(1, "CAMPHOR", 575, 588)
CAM82_Q = ("In England, the operation is performed as follows:—The impure camphor is broken up, mixed with 3 to 5 per cent. of highly slaked lime, "
           "and 1 to 2 per cent. of iron filings.")
CAM11 = eb11(5, "CAMPHORS", "135-136", "05-0147-4c530e")
CAM11_Q = "It is purified by mixing with a little charcoal, sand, iron filings or quicklime and subliming"
TAR39 = ure("TARTARIC ACID", 1227, 1246)
TAR39_Q = "This is prepared by adding gradually to a boiling-hot solution of 100 parts of tartar, in a large copper boiler, 26 of chalk, made into a smooth pap with water."
TAR93 = thorpe(3, 1893, 784, 797, "b21713595_0003")
TAR93_Q = ("The process employed in England for treating tartar (*v.* Warrington, *J. Soc. Arts*, 1876, 371) consists in gradually adding the tartar to boiling water "
           "in which whiting is suspended, until the whiting is consumed and the tartar neutralised.")
TAR12 = thorpe12(5, 405, 416, "b31355080_0005")
TAR12_Q = "A suitable mode of procedure in the case of an argol is to mix the powdered argol with water, add hydrochloric acid and boil"
CIT39 = ure("CITRIC ACID", 297, 316)
CIT_Q = "A proper quantity of whiting (levigated chalk) is mixed with water, and heated by steam in a wooden vat provided with a revolving agitator;"
CIT12 = thorpe12(2, 73, 84, "b31355080_0002")
QUI61 = hunt(3, "QUININE", 567, 574)
QUI_PET_Q = "powdered, and exhausted in an extraction apparatus with boiling petroleum"
KI61 = hunt(3, "POTASSIUM, IODIDE OF", 484, 491)
KI61_Q = "Iodide of potassium is usually prepared by digesting 2 parts of iodine, and 1 part of pure iron filings, in 10 parts of water"
KI91, KI12 = thorpe(2, 1891, 347, 360, "b21713595_0002"), thorpe12(3, 152, 163, "b31355080_0003")
KI91_I = "Iodide of iron is first prepared by the addition of iron borings, and iodine to water;"
KI91_P = "the solution is filtered, mixed with potassium carbonate and the iron precipitate washed and filter-pressed."
KI_C = "Iodine is dissolved in solution of caustic potash."
CHL90 = thorpe(1, 1890, 548, 561, "b21713595_0001")
CHL12 = thorpe12(2, 45, 56, "b31355080_0002")
METH_Q = "chloroform is prepared not only from 'rectified spirit,' but also from the duty-free 'methylated spirit,'"
BIS90, BIS12 = thorpe(1, 1890, 313, 326, "b21713595_0001"), thorpe12(1, 463, 472, "dictionaryofappl01thoruoft")
ROC93, ROC12 = thorpe(3, 1893, 787, 800, "b21713595_0003"), thorpe12(5, 411, 422, "b31355080_0005")
ROC93_Q = "is prepared by neutralising a boiling solution of cream of tartar with sodium carbonate."
ROC12_Q = "is prepared by neutralising potassium hydrogen tartrate with sodium carbonate or hydroxide."
BEN90, BEN12 = thorpe(1, 1890, 304, 317, "b21713595_0001"), thorpe12(1, 448, 457, "dictionaryofappl01thoruoft")
BEN_Q = "In order to obtain the acid from gum benzoïn by sublimation, the gum, broken up into small pieces, is introduced into a flat iron vessel"
BRO_Q = "can be made in various ways, always starting from the bromine, obtained in America, in Scotland, or at Stassfurt."
BRO93, BRO12 = thorpe(3, 1893, 278, 291, "b21713595_0003"), thorpe12(4, 350, 361, "b31355080_0004")
ACT90 = thorpe(1, 1890, 4, 17, "b21713595_0001")
ACT12, ACT_Q = thorpe12(1, 7, 16, "dictionaryofappl01thoruoft"), "is prepared by heating together glacial acetic acid and aniline for some time."
AMC39 = ure("CARBONATE OF AMMONIA", 256, 275)
AMC39_Q = r"It is generally prepared by mixing from $1\frac{1}{4}$ to $1\frac{1}{2}$ parts of well-washed dry chalk, with 1 of sal-ammoniac"
AMC61, AMC61_Q = hunt(1, "AMMONIA, CARBONATE OF", 136, 151), ("The carbonate of ammonia of commerce is obtained by submitting to sublimation a mixture either of sal ammoniac "
                                                           "or sulphate of ammonia with chalk.")
AMC90 = thorpe(1, 1890, 101, 114, "b21713595_0001")
AMC90_Q = r"It is usually made by mixing 1 part of ammonium sulphate with $1\frac{1}{2}$ or 2 parts of calcium carbonate (ground chalk) and heating in horizontal cast-iron cylinders"
AMC12 = thorpe12(1, 151, 160, "dictionaryofappl01thoruoft")
AMC12_Q = "It is usually prepared by subliming a mixture of about 1 part of ammonium sulphate with 1.5 to 2 parts of chalk in retorts"
SOL39, SOL39_Q = ure("SUGAR OF LEAD", 1212, 1231), "is prepared by dissolving pure litharge, with heat, in strong vinegar, made of malt, wood, or wine, till the acid be saturated."
SOL82, SOL82_Q = spons(1, "ACETIC ACID", 22, 35), "the crystals of sugar of lead obtained by treating litharge with acetic acid"


def out(kind="main"):
    return ("output", "yields", kind)


# (process, material, role, slice, year, citation, quote, place, grade, note); carried-over text is in CARRIED
LINKS = [
    # camphor
    ("camphor_refining", "camphor_crude", T, "s1840", 1839, CAM39, "now France, England, Holland, and Germany refine it for their own markets.", EN, "B", ""),
    ("camphor_refining", "lime", A, "s1840", 1839, CAM39, "The substance is mixed, as intimately as possible, with 2 per cent. of quicklime", "", "T", ""),
    ("camphor_refining", "animal_charcoal", A, "s1840", 1839, CAM39, "If, to the mixture of 100 parts of crude camphor and 2 of quicklime, 2 parts of bone-black, in fine powder, be added", "", "T",
     "Optional: it holds back the colour."),
    ("camphor_refining", "camphor_refined", out(), "s1840", 1839, CAM39, "now France, England, Holland, and Germany refine it for their own markets.", EN, "B", ""),
    ("camphor_refining", "camphor_crude", T, "s1890", 1882, CAM82, CAM82_Q, EN, "B", ""),
    ("camphor_refining", "lime", A, "s1890", 1882, CAM82, CAM82_Q, EN, "B", ""),
    ("camphor_refining", "scrap_iron", A, "s1890", 1882, CAM82, CAM82_Q, EN, "B", "Iron filings."),
    ("camphor_refining", "camphor_refined", out(), "s1890", 1882, CAM82, "but it is now carried on largely in England, Holland, Hamburg, and Paris", EN, "B", "\"It\" is the refining of camphor."),
    ("camphor_refining", "camphor_crude", T, "s1907", 1910, CAM11, CAM11_Q, "", "T", ""),
    ("camphor_refining", "lime", A, "s1907", 1910, CAM11, CAM11_Q, "", "T", "One of four choices."),
    # tartaric acid
    ("fine_chemicals", "argol", T, "s1840", 1839, TAR39, TAR39_Q, "", "T", "Tartaric acid. The entry before calls argol crude tartar."),
    ("fine_chemicals", "chalk", A, "s1840", 1839, TAR39, TAR39_Q, "", "T", "Tartaric acid; the lime leaves as gypsum."),
    ("fine_chemicals", "tartaric_acid", out(), "s1840", 1839, TAR39, "is converted into sulphate of lime and tartaric acid.", "", "T", ""),
    ("fine_chemicals", "argol", T, "s1890", 1893, TAR93, TAR93_Q, EN, "B", "Tartaric acid."),
    ("fine_chemicals", "chalk", A, "s1890", 1893, TAR93, TAR93_Q, EN, "B", "Tartaric acid; whiting is ground chalk."),
    ("fine_chemicals", "animal_charcoal", A, "s1890", 1893, TAR93, "heated with animal charcoal which has been freed from calcium phosphate by digestion with hydrochloric acid", "", "T", "Tartaric acid, to take out the colour."),
    ("fine_chemicals", "tartaric_acid", out(), "s1890", 1893, thorpe(3, 1893, 783, 796, "b21713595_0003"), "About 1,200 tons of the acid were made in England in 1890", EN, "B", ""),
    ("fine_chemicals", "argol", T, "s1907", 1912, TAR12, TAR12_Q, "", "T", "Tartaric acid."),
    ("fine_chemicals", "muriatic_acid", A, "s1907", 1912, TAR12, TAR12_Q, "", "T", "Tartaric acid."),
    ("fine_chemicals", "sulphuric_acid", A, "s1907", 1912, TAR12, "The calcium tartrate is then mixed with water and decomposed with dilute sulphuric acid", "", "T", "Tartaric acid; it leaves as gypsum."),
    ("fine_chemicals", "tartaric_acid", out(), "s1907", 1912, TAR12, "The calcium tartrate is then mixed with water and decomposed with dilute sulphuric acid", "", "T", "From the entry TARTARIC ACID, Preparation and manufacture."),
    # citric acid
    ("fine_chemicals", "lime_juice", T, "s1840", 1839, CIT39, "Scheele first procured this acid in its pure state from lemon juice, by the following process.", "", "T", "Citric acid."),
    ("fine_chemicals", "citric_acid", out(), "s1840", 1839, CIT39, "dilute citric acid will float above, and sulphate of lime will be found at the bottom.", "", "T", ""),
    ("fine_chemicals", "lime_juice", T, "s1890", 1890, thorpe(1, 1890, 564, 577, "b21713595_0001"), "the first of these is the principal source of citric acid. Concentrated lemon juice is chiefly imported from Sicily;", UK, "B", "Citric acid."),
    ("fine_chemicals", "citric_acid", out(), "s1890", 1890, thorpe(1, 1890, 566, 579, "b21713595_0001"), "The manufacture of citric acid from concentrated lemon juice is extremely simple.", "", "T", ""),
    ("fine_chemicals", "lime_juice", T, "s1907", 1912, CIT12, "The manufacture of citric acid from concentrated lemon juice is extremely simple.", "", "T", "Citric acid."),
    ("fine_chemicals", "chalk", A, "s1907", 1912, CIT12, CIT_Q, "", "T", "Citric acid; the lime leaves as gypsum."),
    ("fine_chemicals", "citric_acid", out(), "s1907", 1912, CIT12, "The manufacture of citric acid from concentrated lemon juice is extremely simple.", "", "T", ""),
    # quinine and strychnine
    ("fine_chemicals", "cinchona_bark", T, "s1840", 1861, QUI61, "The coarsely-powdered bark is digested with hot dilute sulphuric or hydrochloric acid for one or two hours;", "", "T", "Quinine."),
    ("fine_chemicals", "soda_ash", A, "s1840", 1861, QUI61, "carbonate of soda is the best to be used for this purpose.", "", "T", "Quinine, to throw down the alkaloids."),
    ("fine_chemicals", "animal_charcoal", A, "s1840", 1861, QUI61, "this solution is then digested with animal charcoal, filtered, evaporated, and allowed to cool", "", "T", "Quinine."),
    ("fine_chemicals", "quinine_sulphate", out(), "s1840", 1861, QUI61, "The sulphate is the only salt of quinine which is manufactured for commercial purposes", "", "T", ""),
    ("fine_chemicals", "petroleum", A, "s1890", 1893, thorpe(3, 1893, 924, 937, "b21713595_0003"), QUI_PET_Q, "", "T", "Quinine; alcohol and amyl alcohol are the other solvents named."),
    ("fine_chemicals", "petroleum", A, "s1907", 1912, thorpe12(5, 666, 677, "b31355080_0005"), QUI_PET_Q, "", "T", "Quinine; alcohol and amyl alcohol are the other solvents named."),
    ("fine_chemicals", "nux_vomica", T, "s1840", 1861, hunt(3, "STRYCHNINE", 791, 798), "It is usually extracted for commercial purposes from the *nux vomica* bean", "", "T", "Strychnine."),
    # ether and chloroform
    ("fine_chemicals", "spirits", T, "s1840", 1839, ure("ETHER", 441, 460), "Mix equal weights of alcohol at spec. grav. 0.830, and sulphuric acid at 1.842", "", "T", "Ether."),
    ("fine_chemicals", "methylated_spirit", T, "s1840", 1861, hunt(1, "ALCOHOL", 55, 70), "are now made of a quality quite unobjectionable from the methylated spirit;", UK, "B", "Ether and chloroform. Methylated spirit was a British duty-free article from 1855."),
    ("fine_chemicals", "methylated_spirit", T, "s1890", 1890, CHL90, METH_Q, EN, "B", "Chloroform; the sentence begins \"In England\"."),
    ("fine_chemicals", "spirits", T, "s1890", 1890, CHL90, METH_Q, EN, "B", "Chloroform; the sentence begins \"In England\"."),
    ("fine_chemicals", "bleaching_powder", T, "s1890", 1890, CHL90, "Chloroform is chiefly prepared by distilling a mixture of bleaching powder, water, and alcohol", "", "T", "Chloroform."),
    ("fine_chemicals", "methylated_spirit", T, "s1907", 1912, CHL12, METH_Q, EN, "B", "Chloroform; the sentence begins \"In England\"."),
    # iodides and bromides
    ("fine_chemicals", "iodine", T, "s1840", 1861, KI61, KI61_Q, "", "T", "Potassium iodide."),
    ("fine_chemicals", "scrap_iron", A, "s1840", 1861, KI61, KI61_Q, "", "T", "Potassium iodide; iron filings, thrown down and removed."),
    ("fine_chemicals", "pearl_and_pot_ashes", T, "s1840", 1861, KI61, "This solution is decomposed with exactly the requisite quantity of carbonate of potash", "", "T", "Potassium iodide."),
    ("fine_chemicals", "iodine", T, "s1890", 1891, KI91, KI91_I, "", "T", "Potassium iodide."),
    ("fine_chemicals", "scrap_iron", A, "s1890", 1891, KI91, KI91_I, "", "T", "Potassium iodide; iron borings, thrown down and removed."),
    ("fine_chemicals", "pearl_and_pot_ashes", T, "s1890", 1891, KI91, KI91_P, "", "T", "Potassium iodide."),
    ("fine_chemicals", "caustic_potash", T, "s1890", 1891, KI91, KI_C, "", "T", "Potassium iodide."),
    ("fine_chemicals", "iodine", T, "s1907", 1912, KI12, KI_C, "", "T", "Potassium iodide."),
    ("fine_chemicals", "caustic_potash", T, "s1907", 1912, KI12, KI_C, "", "T", "Potassium iodide."),
    ("fine_chemicals", "bromine", T, "s1890", 1893, BRO93, BRO_Q, "", "T", "Potassium bromide."),
    ("fine_chemicals", "bromine", T, "s1907", 1912, BRO12, BRO_Q, "", "T", "Potassium bromide."),
    # metal salts
    ("fine_chemicals", "corrosive_sublimate", out(), "s1840", 1839, ure("MERCURY, BICHLORIDE OF", 811, 830), "is made by subliming a mixture of equal parts of persulphate of mercury, prepared as above described, and sea-salt", "", "T", ""),
    ("fine_chemicals", "nitric_acid", T, "s1840", 1861, hunt(3, "SILVER, NITRATE OF", 699, 706), "It is prepared by digesting metallic silver with moderately strong nitric acid;", "", "T", "Nitrate of silver."),
    ("fine_chemicals", "nitrate_of_silver", out(), "s1840", 1861, hunt(3, "SILVER, NITRATE OF", 699, 706), "It is prepared by digesting metallic silver with moderately strong nitric acid;", "", "T", ""),
    ("fine_chemicals", "bismuth", T, "s1890", 1890, BIS90, "Dissolve 2 parts of bismuth in 4 parts nitric acid", "", "T", "Subnitrate of bismuth for pharmacy."),
    ("fine_chemicals", "nitric_acid", T, "s1890", 1890, BIS90, "Dissolve 2 parts of bismuth in 4 parts nitric acid", "", "T", "Subnitrate of bismuth for pharmacy."),
    ("fine_chemicals", "bismuth", T, "s1907", 1912, BIS12, "Dissolve 2 parts of bismuth in 4 parts nitric acid", "", "T", "Subnitrate of bismuth for pharmacy."),
    ("fine_chemicals", "nitric_acid", T, "s1907", 1912, BIS12, "Dissolve 2 parts of bismuth in 4 parts nitric acid", "", "T", "Subnitrate of bismuth for pharmacy."),
    # Rochelle salt, benzoic acid, acetanilide
    ("fine_chemicals", "cream_of_tartar", T, "s1890", 1893, ROC93, ROC93_Q, "", "T", "Rochelle salt."),
    ("fine_chemicals", "soda_ash", T, "s1890", 1893, ROC93, ROC93_Q, "", "T", "Rochelle salt."),
    ("fine_chemicals", "cream_of_tartar", T, "s1907", 1912, ROC12, ROC12_Q, "", "T", "Rochelle salt."),
    ("fine_chemicals", "soda_ash", T, "s1907", 1912, ROC12, ROC12_Q, "", "T", "Rochelle salt."),
    ("fine_chemicals", "gum_benzoin", T, "s1840", 1861, hunt(1, "BENZOIC ACID", 294, 309), "This acid may be obtained by placing benzoin powdered with sand in an evaporating basin", "", "T", "Benzoic acid."),
    ("fine_chemicals", "gum_benzoin", T, "s1890", 1890, BEN90, BEN_Q, "", "T", "Benzoic acid."),
    ("fine_chemicals", "gum_benzoin", T, "s1907", 1912, BEN12, BEN_Q, "", "T", "Benzoic acid."),
    ("fine_chemicals", "aniline", T, "s1890", 1890, ACT90, ACT_Q, "", "T", "Acetanilide (antifebrin)."),
    ("fine_chemicals", "acetic_acid", T, "s1890", 1890, ACT90, ACT_Q, "", "T", "Acetanilide (antifebrin)."),
    ("fine_chemicals", "aniline", T, "s1907", 1912, ACT12, ACT_Q, "", "T", "Acetanilide (antifebrin)."),
    ("fine_chemicals", "acetic_acid", T, "s1907", 1912, ACT12, ACT_Q, "", "T", "Acetanilide (antifebrin)."),
    # carbonate of ammonia
    ("ammonia_salts", "sal_ammoniac", T, "s1840", 1839, AMC39, AMC39_Q, "", "T", "Carbonate of ammonia."),
    ("ammonia_salts", "chalk", T, "s1840", 1839, AMC39, AMC39_Q, "", "T", "Carbonate of ammonia; its carbonic acid stays in the salt."),
    ("ammonia_salts", "sulphate_of_ammonia", T, "s1840", 1861, AMC61, AMC61_Q, "", "T", "Carbonate of ammonia."),
    ("ammonia_salts", "carbonate_of_ammonia", out(), "s1840", 1861, AMC61, AMC61_Q, "", "T", ""),
    ("ammonia_salts", "sulphate_of_ammonia", T, "s1890", 1890, AMC90, AMC90_Q, "", "T", "Carbonate of ammonia."),
    ("ammonia_salts", "chalk", T, "s1890", 1890, AMC90, AMC90_Q, "", "T", "Carbonate of ammonia; its carbonic acid stays in the salt."),
    ("ammonia_salts", "carbonate_of_ammonia", out(), "s1890", 1890, AMC90, AMC90_Q, "", "T", "From the entry Commercial ammonium carbonate."),
    ("ammonia_salts", "sulphate_of_ammonia", T, "s1907", 1912, AMC12, AMC12_Q, "", "T", "Carbonate of ammonia."),
    ("ammonia_salts", "chalk", T, "s1907", 1912, AMC12, AMC12_Q, "", "T", "Carbonate of ammonia; its carbonic acid stays in the salt."),
    ("ammonia_salts", "carbonate_of_ammonia", out(), "s1907", 1912, AMC12, AMC12_Q, "", "T", "From the entry Ammonium Carbonate (Sal-Volatile)."),
    # sugar of lead
    ("chemicals_nes", "litharge", T, "s1840", 1839, SOL39, SOL39_Q, "", "T", "Sugar of lead."),
    ("chemicals_nes", "vinegar", T, "s1840", 1839, SOL39, SOL39_Q, "", "T", "Sugar of lead."),
    ("chemicals_nes", "sugar_of_lead", out(), "s1840", 1839, SOL39, SOL39_Q, "", "T", ""),
    ("chemicals_nes", "litharge", T, "s1890", 1882, SOL82, SOL82_Q, "", "T", "Sugar of lead."),
    ("chemicals_nes", "acetic_acid", T, "s1890", 1882, SOL82, SOL82_Q, "", "T", "Sugar of lead."),
    ("chemicals_nes", "sugar_of_lead", out(), "s1890", 1882, SOL82, SOL82_Q, "", "T", ""),
]
W90, W91, W93 = "Thorpe, 1st ed. (1890)", "Thorpe, 1st ed. (1891)", "Thorpe, 1st ed. (1893)"
CIT90 = thorpe(1, 1890, 566, 579, "b21713595_0001")
# (process, material, slice) -> (work and year it was carried over from, citation of that printing)
CARRIED = {
    **{("fine_chemicals", m, "s1907"): (W90, CIT90) for m in ("lime_juice", "chalk", "citric_acid")},
    ("fine_chemicals", "petroleum", "s1907"): (W93, thorpe(3, 1893, 924, 937, "b21713595_0003")),
    ("fine_chemicals", "methylated_spirit", "s1907"): (W90, CHL90),
    **{("fine_chemicals", m, "s1907"): (W91, KI91) for m in ("iodine", "caustic_potash")},
    ("fine_chemicals", "bromine", "s1907"): (W93, BRO93),
    **{("fine_chemicals", m, "s1907"): (W90, BIS90) for m in ("bismuth", "nitric_acid")},
    ("fine_chemicals", "gum_benzoin", "s1907"): (W90, BEN90),
    **{("fine_chemicals", m, "s1907"): (W90, ACT90) for m in ("aniline", "acetic_acid")},
}


def main():
    names = ("processes", "process_trades", "materials", "definitions", "material_commodity_crosswalk", "links", "link_reviews")
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in names}
    rows = {n: v[1] for n, v in tabs.items()}

    def add(table, key, **row):
        if not any(all(r[k] == row[k] for k in key) for r in rows[table]):
            rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    add("processes", ["process_id"], process_id="proc:camphor_refining", process_label="Camphor refining", home_trade_id=TRADE, production_function="processing",
        function_basis="proposed; to check", historical_development="established",
        development_basis="Ure 1839 p. 245 already has it refined in England, after a Venetian monopoly; to check")
    add("process_trades", ["trade_id", "process_id"], trade_id=TRADE, process_id="proc:camphor_refining", placement="in",
        printed_basis="Cd. 6320 does not name camphor; placed with the chemical and drug trades", note="Added at the user's direction, 2026-12-27.")
    add("definitions", ["concept_id"], concept_id="proc:camphor_refining",
        definition="Purifying imported crude camphor by mixing it with a little lime, iron filings or charcoal and subliming it in glass flasks into cakes.",
        scope_note="Mixing, subliming on the sand bath, and breaking the flasks to free the cakes (bells).",
        exclusion_note="Not the first distilling of camphor from the wood in Formosa, Japan and China. Not synthetic camphor. Not celluloid making, which uses it.",
        alt_labels="camphor refiner; camphor subliming", definition_basis=BASIS)
    for k, (lab, fam, d, sc, ex, alt, heads) in MATERIALS.items():
        mid = "mat:" + k
        add("materials", ["material_id"], material_id=mid, material_label=lab, kind="substance", family=fam, note="Added with camphor refining and the fine-chemical inputs (2026-12-27).")
        add("definitions", ["concept_id"], concept_id=mid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt, definition_basis=BASIS)
        for c, rel, h in heads:
            add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id=mid, concept_id="htc:" + c, relation=rel, basis=f'heading "{h}"')
    for m, c, rel, h in COVERED:
        add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id="mat:" + m, concept_id="htc:" + c, relation=rel, basis=f'heading "{h}"')
    for r in rows["definitions"]:
        if r["concept_id"] == "mat:camphor_refined":
            r["exclusion_note"] = r["exclusion_note"].replace("Not crude camphor, which is the unrefined import.", "Not crude camphor (mat:camphor_crude), the unrefined import.")
        if r["concept_id"] == "proc:fine_chemicals" and "camphor_refining" not in r["exclusion_note"]:
            r["exclusion_note"] += " Not camphor refining (proc:camphor_refining)."
        if r["concept_id"] == "proc:chemicals_nes":
            r["scope_note"] = r["scope_note"].replace("prussiates, boiler", "prussiates, sugar of lead, boiler")

    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    trade = {r["process_id"]: r["home_trade_id"] for r in rows["processes"]}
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
            material_label=label[mid], slice=sl, source_year=str(year), source_citation=cite, quote=quote, evidence_kind="works_practice",
            quote_checked=f"ocr_exact_{ROUND}", place_scope=place, year_scope=scope, placement_basis=tag + str(i), notes=" ".join(x for x in (note, earlier) if x))
        add("link_reviews", ["link_id", "review_round"], link_id=lid, process_id=pid, review_round=ROUND, reviewer="Claude (claude-opus-5-6)", reviewed_on=ON, grade=grade,
            finding="British practice in the passage" if grade == "B" else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added, {left_out} left out")


if __name__ == "__main__":
    main()
