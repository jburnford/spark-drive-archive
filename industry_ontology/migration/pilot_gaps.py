"""Seven-process pilot (2026-12-17): links read for the gaps the first pass left open.

Knowledge first: what each gap should hold was drafted before searching, then the OCR we hold
(/home/jic823/ocr_relay_all, the Britannica article data) was searched for passages that confirm and date it.
Every quote below was read in the OCR and checked for an earlier printing (none found unless the notes say so).

  - lime burning, 1840 and 1890: stone in, coal as kiln fuel, quicklime out (Ure 1839 s.v. LIMESTONE and LIMEKILN;
    Thorpe 1890 s.v. CALCIUM); the 1907 chalk link gets the whole Census sentence, so "the same purpose" is named;
  - worsted spinning, 1840 and 1890: the combed sliver (tops) goes to drawing and spinning (Britannica 1842 s.v. WOOL;
    Spons 1882 s.v. WOOLLEN MANUFACTURES);
  - soft soap, 1890: soft soap out, with linseed oil and coconut oil in, and fish oil as a former Scottish practice
    (Hurst 1898).
Grain milling in 1890 stays open: the volumes we hold for 1870-99 give milling only as chemical analysis.
Idempotent: a link id already present is skipped; a change already tagged is skipped.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
DATE = "2026-12-17"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
TAG = f"Pilot gap reading ({DATE})"

URE39 = ("A. Ure, A Dictionary of Arts, Manufactures, and Mines (London, 1839), s.v. LIMESTONES and LIMEKILN, "
         "pp. 772-773 (OCR scan pp. 791-792) [b2930345x]")
THORPE90 = ("T. E. Thorpe, A Dictionary of Applied Chemistry, 1st ed., vol. 1 (London, 1890), s.v. CALCIUM, p. 397 "
            "(OCR scan p. 410) [b21713595_0001]")
EB42 = ("Encyclopaedia Britannica, 7th ed. (Edinburgh, 1842), vol. 21, s.v. WOOL, AND ITS MANUFACTURES, pp. 919-937 "
        "(NLS images 894-912; page within the article to confirm) [EB.15 193819045]")
SPONS = ("Spons' Encyclopaedia of the Industrial Arts, Manufactures, and Raw Commercial Products, ed. C. G. W. Lock, "
         "vol. II (London, 1882), s.v. WOOLLEN MANUFACTURES, p. 2090 (OCR scan p. 997) [b21780572_0002]")
HURST = ("G. H. Hurst, Soaps: a practical manual of the manufacture of domestic, toilet and other soaps (London, 1898), "
         "p. {p} (OCR scan p. {s}) [soapsapractical01hursgoog]")

Q_URE = ("Three bushels of calcined limestone, or lime-shells, are produced on an average for every bushel of coals "
         "consumed.")
Q_URE_IN = ("The chief use of calcareous stones is for procuring quicklime by calcination in proper furnaces")
Q_TH = "Lime is prepared on the large scale by burning chalk or limestone (impure carbonate) in egg-shaped kilns."
Q_TH_COAL = "About one bushel of coal is required to make five or six bushels of lime"
Q_EB = ("The sliver is now ready for the drawing frame; but here our task is at an end. The operations of the drawing "
        "frame, the roving frame, and the spinning throstle, have been minutely described in the articles COTTON "
        "MANUFACTURE AND SPINNING")
Q_SP = ("The process of drawing is partly intended to complete or perfect that of combing, namely to secure the parallel "
        "arrangement of the fibres of the wool")
Q_SP2 = "The sliver is also attenuated and reduced to fit it for the spinning process."
Q_LIN = "Linseed oil is the basis from which nearly all the soft soaps of commerce are made"
Q_COCO = "coconut oil is largely used for making white soft soap in conjunction with tallow"
Q_FISH = ("This oil used at one time to be largely employed in the manufacture of soft soap, especially in Scotland, "
          "the home of the fish oils, but of late its use even for this purpose has decreased considerably.")

LB = ("proc:lime_burning", "trade:limestone_quarries_and_lime_kilns")
WS = ("proc:worsted_alpaca_mohair_spinning", "trade:woollen_and_worsted")
SS = ("proc:soft_soap_boiling", "trade:soap_and_candle")


def link(lid, pt, direction, relation, yk, mat, label, sl, year, cit, quote, ev="works_practice", place="",
         ys="", practice="", note=""):
    return dict(link_id=lid, process_id=pt[0], trade_id=pt[1], direction=direction, relation=relation, yield_kind=yk,
                role_basis="", material_ids=mat, material_label=label, slice=sl, source_year=year,
                source_citation=cit, quote=quote, evidence_kind=ev, quote_checked=f"ocr_read_pilot_{DATE.replace('-', '')}",
                place_scope=place, year_scope=ys, practice=practice, mix_varies="", placement_basis=f"pilot gap reading {DATE}",
                notes=f"{TAG}: {note}".strip(), v4_process_id="")


NEW = [
    link("E1238", LB, "input", "transforms", "", "mat:limestone", "Limestone (calcareous stones)", "s1840", "1839",
         URE39, Q_URE_IN, note="first printing; carried into Ure-Hunt 1861 ii (scan p. 715)."),
    link("E1239", LB, "input", "uses_as_auxiliary", "", "mat:coal", "Coals (kiln fuel)", "s1840", "1839", URE39, Q_URE,
         note="draw-kilns, 'perpetual' because worked continuously."),
    link("E1240", LB, "output", "yields", "main", "mat:lime", "Quicklime (lime-shells)", "s1840", "1839", URE39, Q_URE),
    link("E1241", LB, "input", "transforms", "", "mat:limestone", "Limestone", "s1890", "1890", THORPE90, Q_TH),
    link("E1242", LB, "input", "transforms", "", "mat:chalk", "Chalk", "s1890", "1890", THORPE90, Q_TH),
    link("E1243", LB, "input", "uses_as_auxiliary", "", "mat:coal", "Coal (kiln fuel)", "s1890", "1890", THORPE90,
         Q_TH_COAL, note="the same page: in continuous kilns 'a waggon load of limestone, then a charge of coal'."),
    link("E1244", LB, "output", "yields", "main", "mat:lime", "Lime (quicklime)", "s1890", "1890", THORPE90, Q_TH),
    link("E1245", WS, "input", "transforms", "", "mat:tops", "Combed sliver (tops)", "s1840", "1842", EB42, Q_EB,
         ys="c. 1842", note="the article follows the combed wool from the comb to the drawing frame; the 'top' is "
         "the combed sliver (Spons 1882, scan p. 995). Not in the earlier editions."),
    link("E1246", WS, "input", "transforms", "", "mat:tops", "Combed sliver (tops)", "s1890", "1882", SPONS,
         Q_SP + "; ... " + Q_SP2, note="the drawing frames take the sliver from the combing machine."),
    link("E1247", SS, "output", "yields", "main", "mat:soft_soap", "Soft soaps of commerce", "s1890", "1898",
         HURST.format(p=141, s=155), Q_LIN, note="the 1890 slice had no current soft-soap output (R1715 is carried)."),
    link("E1248", SS, "input", "transforms", "", "mat:linseed_oil", "Linseed oil", "s1890", "1898",
         HURST.format(p=141, s=155), Q_LIN),
    link("E1249", SS, "input", "transforms", "", "mat:coconut_oil", "Coconut oil (white soft soap)", "s1890", "1898",
         HURST.format(p=131, s=145), Q_COCO),
    link("E1250", SS, "input", "transforms", "", "mat:fish_oil", "Fish (train) oil", "s1890", "1898",
         HURST.format(p=148, s=162), Q_FISH, place="Scotland", practice="former",
         note="practice: former ('used at one time ... of late its use ... has decreased considerably')."),
]

RL = dict(v4_status="lead", trade_id="trade:grain_milling", process_candidates="proc:grain_milling",
          v4_process_id="")
READING = [
    dict(RL, reading_id="E1251", direction="output", relation="yields", material_ids="mat:flour",
         material_label="Households (best flour of red wheat)",
         where_to_look="P. L. Simmonds, The Commercial Dictionary of Trade Products (1892), s.v. HOUSEHOLDS, "
                       "RUBBLES, SHARPS (OCR scan pp. 209, 333, 349) [b21780535]; compare the 1858 and 1872 editions "
                       "(not in the corpus)",
         lead="HOUSEHOLDS, a technical name among millers for the best flour made from red wheat, with a small portion "
              "of white wheat mixed.",
         notes=f"{TAG}: British millers' terms for flour and offals, but Simmonds' text is partly from the 1850s (see "
               "E006), so the 1890 slice cannot rest on it until an earlier edition is compared."),
    dict(RL, reading_id="E1252", direction="input", relation="transforms", material_ids="mat:wheat",
         material_label="Wheat (roller milling)",
         where_to_look="Encyclopaedia Britannica, 9th ed., s.v. FLOUR (1879) and MILLS (1883) (not in the corpus; "
                       "public domain, on the Internet Archive)",
         lead="", notes=f"{TAG}: the 1870-99 volumes we hold give wheat milling only as chemical analysis (Thorpe 1890 "
                        "s.v. CEREALS: Lawes and Gilbert's 1857 millstone products; Richardson's American roller "
                        "products). Knowledge proposes roller mills at the ports on imported wheat by the 1880s; a "
                        "dated British passage is still to find."),
]

CHANGES = {
    "R2357": ({"quote": "In addition to the 2,740,000 tons of limestone used for lime-burning, about 320,000 tons of "
                        "chalk were used for the same purpose."},
              "quote extended to the whole sentence (OCR scan p. 518), so the purpose is named"),
}


def main():
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys()); L = {l["link_id"]: l for l in links}
    mats = {m["material_id"] for m in rd(CUR / "curated_v5_materials.tsv")}
    n = 0
    for new in NEW:
        assert new["material_ids"] in mats, new["material_ids"]
        assert set(new) == set(cols), set(new) ^ set(cols)
        if new["link_id"] not in L:
            links.append(new); n += 1
    for lid, (fields, why) in CHANGES.items():
        l = L[lid]; tag = f"{TAG}: {why}."
        if tag in l["notes"]:
            continue
        was = l["quote"]; l.update(fields)
        l["notes"] = (l["notes"] + f" {tag} Earlier quote: \"{was[:120]}\".").strip(); n += 1
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    rl = rd(CUR / "curated_v5_reading_list.tsv"); rcols = list(rl[0].keys()); have = {r["reading_id"] for r in rl}
    for r in READING:
        assert set(r) == set(rcols), set(r) ^ set(rcols)
        if r["reading_id"] not in have:
            rl.append(r); n += 1
    with open(CUR / "curated_v5_reading_list.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rcols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rl)
    print(f"{n} changes; {len(links)} links; {len(rl)} reading-list rows")


if __name__ == "__main__":
    main()
