"""What each process makes: products for the processes that had inputs and no output, and seven wrong "new" labels (2027-01-01).

usage: python3 industry_ontology/migration/process_products.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Drafted at the user's direction, 2027-01-01.

Why: 182 processes with evidence recorded what went in and not what came out, so no chain could be followed past them. Most make
finished goods that the 1907 Census of Production lists in its output tables. inputs/census_products_20270101.tsv gives, for each, the product,
the heading as printed and the scan page (the printed page number is not on every scan). The rest take their product from a quote already held.
Services with no product of their own say so in the process note, so that they are not read as gaps.
Grade: B where the passage states British practice (the census does), otherwise T.
"""
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON, FIRST_ID = "products_20270101", "2027-01-01", 4001
WHO = "Claude (claude-opus-5-6)"
BASIS = "proposed (2027-01-01); "
CENSUS = "Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), scan p. {} [cd6320_1912_final_report_census_of_production_1907]"
SCOPE = {  # for products named by no census heading
    "abrasive_paper": "Emery paper, emery cloth, glass paper and sandpaper.", "linoleum": "Painted floorcloth, linoleum and cork carpet.", "felt": "Felted cloth, hair felt and felt for hats in the piece.",
    "wallpaper": "Paper hangings printed by block or machine, flocked and embossed papers.", "mirrors": "Looking-glasses and silvered plate glass.",
    "blended_tea": "Tea mixed by wholesale dealers and packers.", "sewage_manure": "Dried and pressed sewage sold as manure, including poudrette.",
    "patent_fuel": "Briquettes and other manufactured fuel.",
}

# process, material, label, family, link whose quote and source are used again (or a source of its own), note
URE39 = ("s1840", "1839", "Ure, Dict. of Arts, Manufactures and Mines (London, 1839), p. 921 (scan 940) [b2930345x]", "The English first imported and began to imitate the Chinese paper-hangings", "United Kingdom")
URE78 = ("s1890", "1878", "Ure-Hunt 1878 iv (scan p. 485) [b21780560_0004]", "The English first imported and began to imitate the Chinese paper-hangings", "United Kingdom")
QUOTED = [
    ("abrasive_paper", "abrasive_paper", "Emery paper, glass paper and emery cloth", "finished_goods", "R0638", ""),
    ("abrasive_paper", "abrasive_paper", "", "", "R2573", ""),
    ("floorcloth_linoleum", "linoleum", "Floorcloth and linoleum", "finished_goods", "E037", "The passage is from the section on the linoleum industry."),
    ("felt_making", "felt", "Felt", "animal_fibres_hair", "R0387", ""),
    ("felt_making", "felt", "", "", "R0388", "Printed as: felted cloth."),
    ("paper_staining", "wallpaper", "Wallpaper (paper hangings)", "finished_goods", URE39, "Ure adds that the excise duty held the English makers back."),
    ("paper_staining", "wallpaper", "", "", URE78, "Earlier printing: Ure, Dict. of Arts, Manufactures and Mines (London, 1839), p. 921 (scan 940) [b2930345x]."),
    ("mirror_silvering", "mirrors", "Mirrors and silvered glass", "finished_goods", "R0709", ""),
    ("mirror_silvering", "mirrors", "", "", "R0710", ""),
    ("slaughtering", "meat", "", "", "R3819", ""),
    ("tea_blending", "blended_tea", "Blended and packed tea", "foods", "R3719", "The census names the process, not the product."),
    ("sewage_manure_making", "sewage_manure", "Sewage manure", "manure_materials", "R1675", "Printed as: poudrette."),
]
DEFS = {  # where the label does not explain itself
    "smiths_work": "Horseshoes, gates, railings, hinges and other iron work forged by hand by smiths.",
    "slag_wool": "Blast-furnace slag blown by steam into fine fibres, used to hold heat in boilers and pipes.",
    "textile_finishing_materials": "Prepared sizes, softeners and dressings sold to bleachers, sizers and finishers of cloth.",
    "whiting": "Chalk ground, washed and dried into a soft white powder for paint, putty and polishing.",
    "flocks": "Torn-up wool and cotton waste used to stuff bedding and furniture.",
    "water_gas": "Gas made by passing steam over glowing coke, often enriched with oil and mixed with coal gas.",
    "reclaimed_rubber": "Rubber recovered from old rubber goods and waste for use again.",
    "solder_white_metal": "Soft alloys of tin, lead and antimony: solders, and the white metals used to line bearings.",
    "printing_blocks_plates": "Engraved, etched or cast blocks, plates and rollers that carry the pattern or text to be printed.",
    "pins_smallwares": "Pins, hooks and eyes, buckles and other small metal fastenings.",
    "black_plates": "Thin iron or steel sheets before they are coated with tin or enamel.",
    "wrought_copper": "Copper rolled or drawn into plates, sheets, rods and tubes.",
    "rolled_steel": "Steel rolled or forged into plates, rails, sheets, rods, sections and forgings.",
    "gold_silver_sheet_wire": "Gold and silver alloyed, cast and worked into sheet, wire, stampings and coin.",
    "patent_fuel": "Blocks of small coal pressed together with pitch.",
    "oil_shale": "Dark shale that gives oil when heated in retorts, mined in Scotland.",
    "boiled_linseed_oil": "Linseed oil heated with driers so that it dries quickly in paint and varnish.",
    "scoured_wool": "Wool sorted, blended and washed free of grease, ready for carding or combing.",
    "artificial_silk": "Lustrous thread made from dissolved cellulose.",
    "felt": "Cloth made by matting wool or hair with heat, moisture and pressure, without spinning or weaving.",
    "abrasive_paper": "Paper or cloth coated with emery, glass or sand in glue, for rubbing down metal and wood.",
    "linoleum": "Floor coverings of canvas coated with oil paint, or with oxidised linseed oil mixed with cork.",
    "creosoted_timber": "Sleepers, piles and poles soaked with creosote so that they do not rot.",
    "mixed_manures": "Compound and other artificial manures, apart from superphosphate sold by itself.",
    "roofing_felt": "Felt soaked in tar or bitumen for covering roofs.",
    "coated_paper": "Paper coated, coloured, gummed, waxed or waterproofed after it was made.",
    "blacking_polishes": "Blacking for boots, blacklead for grates, and metal and furniture polishes.",
    "terracotta": "Fired clay blocks and facings for buildings, plain or glazed.",
    "stoneware_sanitary_ware": "Pots, pipes, jars, sinks and closets of red ware and stoneware.",
    "engines": "Steam and other engines made to drive ships, mills, mines and railways.",
    "blended_tea": "Teas of several growths mixed and packed for sale.",
}
SERVICE = "No product of its own: "
SERVICES = {
    "bottling": "it puts drink made elsewhere into bottles.", "garment_cleaning_dyeing": "it cleans goods that belong to others.", "laundry_work": "it washes goods that belong to others.",
    "building_construction": "it puts up buildings on the spot.", "civil_engineering": "it builds works on the spot.", "water_supply": "it delivers water.",
    "ship_repairing": "it repairs goods that belong to others.", "cycle_motor_repairing": "it repairs goods that belong to others.", "watch_clock_repairing": "it repairs goods that belong to others.",
}
EB97 = "Encyclopaedia Britannica, 3rd ed. (Edinburgh, 1797)"
LABELS = {  # marked as new in the nineteenth century, but described in 1797
    "ammonia_salts": ("established", f"{EB97}, s.v. CHEMISTRY: a sal-ammoniac work in Edinburgh \"for several years past\" (R2770). Sulphate of ammonia from gas liquor is the newer branch"),
    "ammunition_making": ("established", f"{EB97}, s.v. BOMB and GUNNERY: filled shells, fuses and cartridges (R2771-R2774). Percussion caps and metal cartridges are newer"),
    "leather_japanning": ("established", f"{EB97}, s.v. JAPANNING: wood or leather japanned with coarse varnish (R3072, R3073)"),
    "meat_fish_preserving": ("established", f"{EB97}, s.v. SALTING MEAT FOR THE USE OF THE NAVY (R3088-R3090). Sealing in tins is the newer branch"),
    "paper_coating": ("established", f"{EB97}, s.v. PAPER: coloured grounds of whiting and size laid on paper (R3118, R3122)"),
    "coke_byproduct_recovery": ("expanded", f"{EB97}, s.v. COALERY: ovens built to make coke and collect the tar and alkali \"generally lost by the usual method\" (R2852). Thorpe 1890 still knows only \"several\" such works in England (R1161)"),
}
MOVED, TO = ["R2942", "R2943", "R2944", "R2945", "R2946"], "proc:scientific_instrument_making"   # friction machines and jars, not dynamos
FINISHED = ["hats", "brushes", "matches", "ships"]


def main():
    names = ("processes", "materials", "definitions", "links", "link_reviews")
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in names}
    rows = {n: v[1] for n, v in tabs.items()}

    def add(table, key, **row):
        if not any(all(r[k] == row[k] for k in key) for r in rows[table]):
            rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    P = {r["process_id"]: r for r in rows["processes"]}
    byid = {l["link_id"]: l for l in rows["links"]}
    held = json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"]
    reserved = {(byid[i]["process_id"], m) for i in held if i in byid for m in byid[i]["material_ids"].split("; ")}

    todo = []   # process, material, label, family, slice, year, citation, quote, place, evidence kind, grade, note
    for r in csv.DictReader(open(HERE / "inputs" / "census_products_20270101.tsv", encoding="utf-8"), delimiter="\t"):
        todo.append((r["process"], r["material"], r["label"], r["family"], "s1907", "1912", CENSUS.format(r["scan_page"]), r["heading"],
                     "United Kingdom (national returns)", "census_return", "B", r["note"], "current; 1907"))
    for p, m, lab, fam, src, note in QUOTED:
        if isinstance(src, str):
            l = byid[src]
            note = " ".join(x for x in (note, *re.findall(r"Earlier printing: .*", l["notes"])) if x)
            b = [r["grade"] for r in rows["link_reviews"] if r["link_id"] == src]
            todo.append((p, m, lab, fam, l["slice"], l["source_year"], l["source_citation"], l["quote"], l["place_scope"], l["evidence_kind"],
                         "B" if (b and b[-1] == "B") or src == "E037" else "T", note, l["year_scope"]))
        else:
            todo.append((p, m, lab, fam, *src, "works_practice", "B", note, "text carried over from Ure 1839 (1839)" if src is URE78 else ""))

    have_m = {r["material_id"] for r in rows["materials"]}
    for p, m, lab, fam, *_, in todo:
        mid, pid = "mat:" + m, "proc:" + p
        if mid in have_m:
            continue
        assert lab and fam, mid
        have_m.add(mid)
        makers = sorted({"proc:" + t[0] for t in todo if t[1] == m})
        heads = list(dict.fromkeys(t[7] for t in todo if t[1] == m and t[9] == "census_return" and m != "patent_fuel"))
        heads = [h if len(h) < 90 else h.split(" (")[0].split(", preserved")[0].split(" for tinning")[0] for h in heads]
        add("materials", ["material_id"], material_id=mid, material_label=lab, kind="substance", family=fam, note="Added 2027-01-01 as the product of a process. No customs heading linked yet.")
        add("definitions", ["concept_id"], concept_id=mid, definition=DEFS.get(m, f"{lab}, as made and sold in the United Kingdom."),
            scope_note=("The 1907 census prints it as: " + "; ".join(heads) + ".").replace("..", ".") if heads else SCOPE[m],
            exclusion_note=f"Not the making ({', '.join(makers)}).", definition_basis=BASIS + ("1907 Census of Production headings" if heads else "the quotes on its links"))

    # a product's own name no longer stands as another name of the process
    norm = lambda x: re.sub(r"[^a-z0-9]+", " ", x.lower()).strip()
    new = {norm(r["material_label"]) for r in rows["materials"] if r["note"].startswith("Added 2027-01-01")}
    for r in rows["definitions"]:
        if r["concept_id"].startswith("proc:"):
            r["alt_labels"] = "; ".join(a for a in r["alt_labels"].split("; ") if norm(a) not in new)
    label = {r["material_id"]: r["material_label"] for r in rows["materials"]}
    have, added, left = {l["placement_basis"] for l in rows["links"]}, 0, 0
    for i, (p, m, _, _, sl, year, cite, quote, place, kind, grade, note, scope) in enumerate(todo, 1):
        pid, mid, tag = "proc:" + p, "mat:" + m, f"reading pass {ROUND}, claim {i}"
        if (pid, mid) in reserved:   # kept for the held-out test
            left += 1
            continue
        if tag in have:
            continue
        added += 1
        lid = f"R{FIRST_ID + i - 1}"
        add("links", ["link_id"], link_id=lid, process_id=pid, trade_id=P[pid]["home_trade_id"], direction="output", relation="yields", yield_kind="main", material_ids=mid,
            material_label=label[mid], slice=sl, source_year=year, source_citation=cite, quote=quote, evidence_kind=kind, quote_checked=f"ocr_exact_{ROUND}", place_scope=place, year_scope=scope,
            placement_basis=tag, notes=note)
        add("link_reviews", ["link_id", "review_round"], link_id=lid, process_id=pid, review_round=ROUND, reviewer=WHO, reviewed_on=ON, grade=grade,
            finding="British practice in the passage" if grade == "B" else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")

    for p, why in SERVICES.items():
        r = P["proc:" + p]
        if SERVICE not in r["note"]:
            r["note"] = (r["note"].rstrip() + " " + SERVICE + why).strip()
    for p, (dev, basis) in LABELS.items():
        P["proc:" + p].update(historical_development=dev, development_basis=basis)
    moved = 0
    for lid in MOVED:
        l = byid[lid]
        if l["process_id"] == TO or (TO, l["material_ids"]) in reserved or lid in held:
            continue
        l.update(process_id=TO, trade_id=P[TO]["home_trade_id"], notes=(l["notes"] + " Electrical machines and jars of the friction kind, sold by instrument makers.").strip())
        ver = f"{lid}; {lid}__q1"
        rows["link_reviews"].append({**dict.fromkeys(tabs["link_reviews"][0], ""), "link_id": lid, "process_id": TO, "review_round": ROUND, "reviewer": WHO, "reviewed_on": ON, "grade": "E",
                                     "finding": "a friction machine or Leyden jar of the 1790s, not a dynamo or telegraph", "action": "moved to scientific instrument making", "method": "model_reviewed", "target_version": ver})
        rows["link_reviews"].append({**dict.fromkeys(tabs["link_reviews"][0], ""), "link_id": lid, "process_id": TO, "review_round": ROUND, "reviewer": WHO, "reviewed_on": ON, "grade": "T",
                                     "finding": "describes the technique; no British place for this step", "method": "model_reviewed", "target_version": ver})
        moved += 1
    for r in rows["definitions"]:
        if r["concept_id"] == TO and "friction" not in r["scope_note"]:
            r["scope_note"] += " Includes the electrical machines and jars of the friction kind made before the dynamo."
        if r["concept_id"] == "proc:electrical_machinery_instrument_making" and "friction" not in r["exclusion_note"]:
            r["exclusion_note"] += f" Not electrical machines of the friction kind ({TO})."
    for r in rows["materials"]:
        if r["material_id"][4:] in FINISHED:
            r["family"] = "finished_goods"
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print(f"{added} links added, {left} left out; {moved} links moved")


if __name__ == "__main__":
    main()
