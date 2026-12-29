"""Celluloid making and its inputs, and what happened to the camphor trade after 1870 (2026-12-27).

usage: python3 industry_ontology/migration/camphor_after_1870.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Drafted at the user's direction, 2026-12-27.

Why: CUST 4 stops naming camphor after 1870, so the chain seemed to end there. By 1907 most of the world's camphor went into celluloid, which
v5 worked (proc:ivory_turnery) but did not make. Crude camphor came mainly from Formosa, then Japan, then Formosa again.
The change of ledger heading is recorded where headings belong, in the material-commodity crosswalk (aggregate, from 1871). It is not a change
in the use of camphor, so it is not a change statement.
Role: transforms if it stays in the product, otherwise uses_as_auxiliary (role rule of eb1911_links.py).
Grade: B where the passage states British practice, otherwise T.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402
from stranded_imports import cd, spons, thorpe, thorpe12  # noqa: E402

ROUND, ON, FIRST_ID = "camphor_20261227", "2026-12-27", 3919   # after fine_chemicals.py; ids to R3999 are reserved for this work
BASIS, TRADE, CASE = "proposed (2026-12-27); Thorpe 1890 and 1912 s.v. CELLULOID", "trade:ivory_bone_horn_picture_frame_and_fancy_articles", "camphor"


def cnd(day, page, item):
    return f"The Chemist and Druggist (London), {day}, {page} [{item}]"


def davidson(page, mark):
    return f"J. W. Davidson, The Island of Formosa, Past and Present (London and Yokohama, 1903), p. {page} (OCR page marker {mark}) [islandofformosap00daviuoft]"


T, A, O = ("input", "transforms", ""), ("input", "uses_as_auxiliary", ""), ("output", "yields", "main")
SP, T90, T90B, T12 = spons(1, "CELLULOID", 610, 623), thorpe(1, 1890, 449, 462, "b21713595_0001"), thorpe(1, 1890, 450, 463, "b21713595_0001"), thorpe12(1, 705, 714, "dictionaryofappl01thoruoft")
C06, C10 = cnd("1 September 1906", "scan page 19", "b19974760M1457"), cnd("16 April 1910", "scan page 66", "b19974760M1653")
ACID90 = "is immersed for about twenty minutes in a mixture of 2 parts of nitric acid and 5 parts of sulphuric acid"
CAM90 = "The usual method, however, is to dissolve the camphor in the least possible quantity of alcohol and sprinkle the solution over the dry pyroxylin"
ACID12 = "The nitrocellulose employed is preferably made from tissue paper, in the form of shreds or strips, by subjecting it for 20 minutes to the action of a bath of mixed sulphuric and nitric acids"
CAM06 = "Thus, camphor is used as the denaturant in the case of celluloid"
GRADE_CAM = "The passage does not say whether the camphor was refined or crude."
# process, material, role, slice, year, citation, quote, place, grade, note
LINKS = [
    ("celluloid_making", "paper", T, "s1890", 1890, T90, "Thin paper, either in small pieces or in sheets, is immersed for about twenty minutes in a mixture", "", "T", "Turned into nitrocellulose (pyroxylin)."),
    ("celluloid_making", "cotton_waste", T, "s1890", 1882, SP, "such as disintegrated cotton waste, paper, &c., is fed into an open vessel", "", "T", "Turned into nitrocellulose (pyroxylin)."),
    ("celluloid_making", "nitric_acid", T, "s1890", 1890, T90, ACID90, "", "T", "Its nitrogen stays in the nitrocellulose."),
    ("celluloid_making", "sulphuric_acid", A, "s1890", 1890, T90, ACID90, "", "T", "Washed out afterwards."),
    ("celluloid_making", "camphor_refined", T, "s1890", 1890, T90, CAM90, "", "T", "The usual proportion is one part of camphor to two of nitrocellulose. " + GRADE_CAM),
    ("celluloid_making", "spirits", A, "s1890", 1890, T90, CAM90, "", "T", "Dries off."),
    ("celluloid_making", "celluloid", O, "s1890", 1890, T90, "is an intimate mechanical mixture of pyroxylin (gun-cotton or collodion-cotton) with camphor", "", "T", ""),
    ("celluloid_making", "paper", T, "s1907", 1912, T12, ACID12, "", "T", "Tissue paper."),
    ("celluloid_making", "nitric_acid", T, "s1907", 1912, T12, ACID12, "", "T", ""),
    ("celluloid_making", "sulphuric_acid", A, "s1907", 1912, T12, ACID12, "", "T", ""),
    ("celluloid_making", "camphor_refined", T, "s1907", 1906, C06, CAM06, "United Kingdom", "B",
     "On the Excise rules for duty-free spirit, naming the British Xylonite Co. Thorpe 1912, vol. 1, p. 705, gives 35 parts of camphor to 100 of nitrocellulose. " + GRADE_CAM),
    ("celluloid_making", "spirits", A, "s1907", 1906, C06, CAM06, "United Kingdom", "B", "Duty-free spirit under the privilege of 1902, made undrinkable with the camphor itself."),
    ("celluloid_making", "celluloid", O, "s1907", 1910, C10, "Xylonite is the trade-name for the celluloid made by the British Xylonite Co.", "United Kingdom", "B", ""),
    ("ivory_turnery", "celluloid", T, "s1890", 1890, T90B, "celluloid is extensively used as a substitute for horn and ivory in the manufacture of knife-handles and combs", "", "T", ""),
    ("ivory_turnery", "celluloid", T, "s1907", 1912, cd(803), "Articles of Ivory, Bone, Horn, Jet, Celluloid, &c. (including handles, combs, and fancy goods).", "United Kingdom (national returns)", "B", ""),
    ("photographic_materials", "celluloid", T, "s1907", 1911,
     "Encyclopaedia Britannica, 11th ed. (1910-11), vol. 21, s.v. PHOTOGRAPHY, pp. 485-523 [https://britannica11.org/article/21-0507-9aa15b]",
     "thin films or sheets of celluloid coated with sensitive emulsions can be used", "", "T", ""),
]
MATERIALS = {
    "celluloid": ("Celluloid (xylonite)", "other", "A hard, mouldable stuff made of nitrocellulose and camphor, worked into imitation ivory, horn and tortoise-shell and into photographic film.",
                  "Celluloid, xylonite and the earlier Parkesine, in sheets, rods, tubes and blocks.",
                  "Not the articles made from it. Not collodion or gun-cotton, which hold no camphor. Not vulcanite (ebonite).", "xylonite; Parkesine"),
}
HEADING = ("ledger heading \"Drugs, Unenumerated\" from 1871, when CUST 4 drops camphor's own line; before that the heading is other drugs. The Chemist and Druggist, "
           "16 January 1892, p. 81, presumes camphor is \"lumped together\" there, and the drugs from Japan and Hong Kong peak in camphor's dear years, 1890 and 1895. "
           "Probable, not shown for 1871-1874. The heading holds many other drugs.")
FALL = "the trade fell away, until, in 1885, the export practically ceased, amounting to only 3 piculs (about 400 lbs.) for the year"
CHANGES = [
    dict(kind="supply_shift", older_id="mat:camphor_crude", older_label="crude camphor from Formosa", newer_id="mat:camphor_crude", newer_label="crude camphor from Japan", extent="mostly",
         when_stated="1880-1885", from_year="1880", to_year="1885", date_basis="stated", place="Formosa", reason="war on the forest frontier between the Chinese and the island's Indigenous people",
         older_after="returned: Formosa led again by 1893", source_year="1903", source_citation=davidson(405, 466), quote=FALL,
         check_note="Davidson's table (p. 443), lb. from Japan and from Formosa: 622,644 and 1,593,473 in 1868; 2,666,586 and 1,837,395 in 1878; 6,456,274 and 438,767 in 1883. "
                    "So Japan had passed Formosa by 1878, before the collapse. The British ledgers do not name camphor after 1870."),
    dict(kind="supply_shift", older_id="mat:camphor_crude", older_label="crude camphor from Japan", newer_id="mat:camphor_crude", newer_label="crude camphor from Formosa", extent="mostly",
         when_stated="1887-1899", from_year="1887", to_year="1899", date_basis="stated", place="Japan", reason="too few trees left within reach in Japan", older_after="continued, much reduced",
         source_year="1903", source_citation=davidson(439, 504),
         quote="The Japan production which, in 1887, reached 8,615,740 lbs., has rapidly decreased until only some three hundred thousand pounds were produced in 1899.",
         check_note="Davidson's table (p. 443), lb. from Japan and from Formosa: 3,308,355 and 5,321,463 in 1893; 2,976,939 and 6,935,285 in 1895. His figures from 1896 are partly estimates. "
                    "Much Formosan camphor was exported by way of Hong Kong or Japan, so the port of shipment is not the place of growth."),
    dict(kind="supply_shift", older_id="mat:camphor_crude", older_label="Formosan camphor sold by private merchants", newer_id="mat:camphor_crude",
         newer_label="Formosan camphor sold by the Japanese government through one agent", extent="mostly", when_stated="5 August 1899", from_year="1899", to_year="1899", date_basis="stated",
         place="Formosa", reason="government monopoly", older_after="continued for some months: private stocks already in the island were left alone", source_year="1903",
         source_citation=davidson(438, 501), quote="The enforcement of the monopoly dates from August 5th (1899)",
         check_note="A change in who sold it, not where it grew. The agent, an English firm, had to sell at London, Hamburg, New York and Hong Kong."),
    dict(kind="supply_shift", process_id="proc:camphor_refining", older_id="mat:camphor_refined", older_label="camphor refined at Amsterdam", newer_id="mat:camphor_refined",
         newer_label="camphor refined at London, Hamburg and elsewhere", extent="mostly", when_stated="by 1887", to_year="1887", date_basis="printing", place="Europe",
         older_after="not known: the article says only that the city has lost its lead", source_year="1887", source_citation=cnd("21 May 1887", "p. 625 (scan 71)", "b19974760M0412"),
         quote="Formerly nearly all the crude camphor was shipped to Amsterdam to be refined, but that city has now lost its supremacy in this respect.",
         check_note="The page before says that of the crude sent to Europe 'London receives the largest share, Hamburg, where there are several refineries, being second in importance'."),
    dict(kind="joined", process_id="proc:celluloid_making", older_id="mat:wood_naphtha", older_label="wood naphtha and oils as solvent and softener", newer_id="mat:camphor_refined",
         newer_label="camphor", extent="partly", when_stated="by 1882", to_year="1882", date_basis="printing", place="United States",
         older_after="continued: Spons still describes the older solvents", source_year="1882", source_citation=spons(1, "CELLULOID", 615, 628),
         quote="A modification worth mentioning consists in employing camphor as the solvent of the pyroxylene.",
         check_note="Told as an American advance on Parkes's product. By 1890 Thorpe defines celluloid by its camphor."),
    dict(kind="joined", process_id="proc:ivory_turnery", older_id="mat:ivory", older_label="ivory and horn", newer_id="mat:celluloid", newer_label="celluloid", extent="partly",
         when_stated="by 1890", to_year="1890", date_basis="printing", older_after="continued: the 1907 census returns ivory, bone and horn beside celluloid", source_year="1890",
         source_citation=T90B, quote="celluloid is extensively used as a substitute for horn and ivory in the manufacture of knife-handles and combs",
         check_note="No place is given. It put a forest product of Formosa and Japan in the place of an animal one."),
    dict(kind="joined", process_id="proc:celluloid_making", older_id="mat:camphor_refined", older_label="natural camphor", newer_label="synthetic camphor", extent="partly",
         when_stated="by 1912", to_year="1912", date_basis="printing", reason="great fluctuations in the price of camphor", older_after="continued", source_year="1912", source_citation=T12,
         quote="Synthetic camphor in commercial quantities is an accomplished fact, and is the equivalent of the natural product.",
         check_note="The entry gives no share of the market."),
]


def main():
    names = ("processes", "process_trades", "materials", "definitions", "material_commodity_crosswalk", "links", "link_reviews", "changes")
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in names}
    rows = {n: v[1] for n, v in tabs.items()}

    def add(table, key, **row):
        if not any(all(r[k] == row[k] for k in key) for r in rows[table]):
            rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    pid = "proc:celluloid_making"
    add("processes", ["process_id"], process_id=pid, process_label="Celluloid making", home_trade_id=TRADE, production_function="processing", function_basis="proposed; to check",
        historical_development="newly_introduced", development_basis="Thorpe 1912 vol. 1 p. 705: first made by Daniel Spill of Hackney; Spons 1882 p. 615: shown by Parkes before him; to check")
    add("process_trades", ["trade_id", "process_id"], trade_id=TRADE, process_id=pid, placement="in", printed_products="Xylonite and Celluloid Manufactures", printed_page="804",
        printed_basis="Xylonite and Celluloid Manufactures (exports set beside this trade's output)", note="The report names celluloid articles, not the making of the stuff. Placed here by decision of the project lead (2026-12-29).")
    add("definitions", ["concept_id"], concept_id=pid, definition="Making celluloid by turning paper or cotton into nitrocellulose with acids and working it with camphor and spirit into sheets and blocks.",
        scope_note="Nitrating, washing, mixing with camphor and spirit, rolling, pressing and seasoning. Xylonite is the British name.",
        exclusion_note="Not working celluloid into combs and handles (proc:ivory_turnery). Not coating it for photographs (proc:photographic_materials). Not gun-cotton for explosives (proc:high_explosives).",
        alt_labels="xylonite making; celluloid manufacture", definition_basis=BASIS)
    for k, (lab, fam, d, sc, ex, alt) in MATERIALS.items():
        add("materials", ["material_id"], material_id="mat:" + k, material_label=lab, kind="substance", family=fam, note="Added 2026-12-27. No customs heading linked yet.")
        add("definitions", ["concept_id"], concept_id="mat:" + k, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt, definition_basis=BASIS)
    for m in ("camphor_crude", "camphor_refined"):
        add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id="mat:" + m, concept_id="htc:0122", relation="aggregate", basis=HEADING)
    for r in rows["definitions"]:
        if r["concept_id"] == "mat:camphor_crude" and "Borneo" not in r["exclusion_note"]:
            r["exclusion_note"] += " Not Borneo camphor (htc:jnl_borneo_camphor), from another tree and sold mainly to China."
        if r["concept_id"] == "proc:camphor_refining":
            r["exclusion_note"] = r["exclusion_note"].replace("Not celluloid making, which uses it.", "Not celluloid making (proc:celluloid_making), which uses it.")
        if r["concept_id"] == "proc:ivory_turnery" and "celluloid_making" not in r["exclusion_note"]:
            r["exclusion_note"] += " Not making the celluloid itself (proc:celluloid_making)."

    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    trade = {r["process_id"]: r["home_trade_id"] for r in rows["processes"]}
    byid = {l["link_id"]: l for l in rows["links"]}
    held = json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"]
    reserved = {(byid[i]["process_id"], m) for i in held if i in byid for m in byid[i]["material_ids"].split("; ")}
    tag, have = f"reading pass {ROUND}, claim ", {l["placement_basis"] for l in rows["links"]}
    n, added, left_out = FIRST_ID, 0, 0
    for i, (p, m, (direction, relation, yk), sl, year, cite, quote, place, grade, note) in enumerate(LINKS, 1):
        p, mid = "proc:" + p, "mat:" + m
        if (p, mid) in reserved:   # kept for the held-out test
            left_out += 1
            continue
        lid, n = f"R{n}", n + 1
        if tag + str(i) in have:
            continue
        added += 1
        add("links", ["link_id"], link_id=lid, process_id=p, trade_id=trade[p], direction=direction, relation=relation, yield_kind=yk, material_ids=mid, material_label=label[mid],
            slice=sl, source_year=str(year), source_citation=cite, quote=quote, evidence_kind="census_return" if "Cd. 6320" in cite else "works_practice",
            quote_checked=f"ocr_exact_{ROUND}", place_scope=place, placement_basis=tag + str(i), notes=note)
        add("link_reviews", ["link_id", "review_round"], link_id=lid, process_id=p, review_round=ROUND, reviewer="Claude (claude-opus-5-6)", reviewed_on=ON, grade=grade,
            finding="British practice in the passage" if grade == "B" else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")

    done, last, skipped = {c["quote"] for c in rows["changes"] if c["case"] == CASE}, max(int(c["change_id"][2:]) for c in rows["changes"]), 0
    for c in CHANGES:
        if any((c.get("process_id"), c.get(k)) in reserved for k in ("older_id", "newer_id")):
            skipped += 1
        elif c["quote"] not in done:
            last += 1
            add("changes", ["change_id"], change_id=f"CH{last:03d}", case=CASE, first_printed=c["source_year"], check_result="not checked", **c)
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added, {left_out} left out; {skipped} changes left out")


if __name__ == "__main__":
    main()
