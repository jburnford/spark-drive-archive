"""Soya beans and soya oil: two materials, seven links and five dated changes (2026-12-27).

usage: python3 industry_ontology/migration/soya.py   (then iri_register.py, build_v5.py, export_rdf.py, release_tests.py)
Idempotent. Drafted at the user's direction, 2026-12-27.

Why: The Economist quotes soya oil for years and the Board of Trade Journal reports the Manchurian bean trade from 1909, but v5 could only
file the oil under "seed oils (kind not stated)". British mills took the bean up in 1908-09, and by 1912-14 it had fallen back.
Role: transforms if it stays in the product (role rule of eb1911_links.py).
Grade: B where the passage states British practice, otherwise T.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from eb1911_links import CUR, read, write  # noqa: E402

ROUND, ON, FIRST_ID = "soya_20261227", "2026-12-27", 3500   # ids R3500-R3699 are this branch's
BASIS = "proposed (2026-12-27); Thorpe v 1913 s.v. SOYA BEAN OIL pp. 100-101"
MATERIALS = {
    "soya_beans": ("Soya beans", "oilseeds", "The seed of the soya plant (Glycine soja), grown mainly in Manchuria, crushed for oil and cake or ground to flour.",
                   "Yellow, green and black beans, as bought by the seed crusher. Called Manchurian, Chinese or simply 'beans' in market reports.",
                   "Not field beans (mat:beans). Not the oil (mat:soya_oil) or the cake (mat:oil_cake). Not soy, the sauce.",
                   "soy beans; soja beans; Manchurian beans", ("doc_soy_bean", "Soy Bean")),
    "soya_oil": ("Soya oil", "fats_oils", "The oil pressed or extracted from soya beans, a weak drying oil, crude or refined.",
                 "Crude and refined soya oil, pressed in Britain or imported, used in margarine and rubber substitutes and in place of linseed or cotton oil when those were dear.",
                 "Not the bean (mat:soya_beans). Not other seed oils (mat:linseed_oil, mat:cottonseed_oil, mat:seed_oils).",
                 "soya bean oil; soy-bean oil; bean oil; Chinese bean oil", ("jnl_soya_oil", "Soya Oil")),
}


def econ(day, year, s, img):
    return f"The Economist (London), {day}, Commercial History and Review of {year}, s.v. {s}, scan image {img}"


def botj(day, s, img, vol):
    return f"Board of Trade Journal (London), {day}, {s}, scan image {img} [{vol}]"


J = "1910_sim_great-britain-board-of-trade-board-of-trade-journal_"
E10L = econ("19 February 1910", 1909, "Linseed Oil", 25)
OIL_FIRM = botj("20 October 1910", "Openings for British Trade, Canada", 3, J + "1910-10-20_71_725")
OIL_FIRM_Q = "A Yorkshire firm manufacturing **crude and refined soya oil** wish to get into communication with soap and paint and varnish manufacturers in Canada"
CRUSH_Q = "a great proportion of the crushing power in the United Kingdom has been employed upon soya beans"
# process, material, direction, relation, yield, year, citation, quote, place, grade, note
LINKS = [
    ("seed_crushing", "soya_beans", "input", "transforms", "", 1910, E10L, CRUSH_Q, "United Kingdom", "B", "Said of 1909, the first full year of the trade."),
    ("seed_crushing", "soya_oil", "output", "yields", "main", 1910, OIL_FIRM, OIL_FIRM_Q, "Yorkshire", "B", "The firm is not named."),
    ("oil_refining", "soya_oil", "input", "transforms", "", 1910, OIL_FIRM, OIL_FIRM_Q, "Yorkshire", "B", "The firm sold both crude and refined oil. It is not named."),
    ("meal_milling_other", "soya_beans", "input", "transforms", "", 1910, botj("1 September 1910", "Openings for British Trade", 0, J + "1910-09-01_70_718"),
     "A Hull firm manufacturing flour from the Manchurian soya bean for the purposes of human food", "Hull", "B", "The firm is not named; it was looking for buyers in India."),
    ("margarine_making", "soya_oil", "input", "transforms", "", 1912, "Thorpe, Dictionary of Applied Chemistry, rev. ed., vol. 3 (London, 1912), s.v. MARGARINE, p. 401 (scan p. 412) [b31355080_0003]",
     "Amongst the vegetable oils, cotton-seed oil and cotton-seed stearine, sesamé oil, arachis oil, and recently even soya-bean oil, are preferred.", "", "T", "Same passage as R1430."),
    ("rubber_reclaiming", "soya_oil", "input", "transforms", "", 1912, "Thorpe, Dictionary of Applied Chemistry, rev. ed., vol. 3 (London, 1912), s.v. OILS (FIXED) AND FATS, p. 758 (scan p. 773) [b31355080_0003]",
     "To manufacture the white substitutes a suitable oil, especially rape oil, castor oil, soya bean oil, maize (corn) oil (also sesamé or arachis oil), is dissolved in carbon tetrachloride", "", "T", "Same passage as R2142."),
    ("paint_colour", "soya_oil", "input", "transforms", "", 1913, "Thorpe, Dictionary of Applied Chemistry, rev. ed., vol. 4 (London, 1913), s.v. PAINT OILS, p. 68 (scan p. 79) [b31355080_0004]",
     "although when the price of linseed oil was high it was largely used as a substitute for linseed oil or to adulterate linseed oil", "", "T", "Thorpe calls it unsuitable as a paint oil; it was used when linseed oil was dear."),
]
CASE = "soya"
CHANGES = [
    dict(kind="joined", process_id="proc:seed_crushing", older_id="mat:linseed", older_label="linseed", newer_id="mat:soya_beans", newer_label="soya beans", extent="partly",
         when_stated="1909", from_year="1909", to_year="1909", date_basis="stated", place="United Kingdom",
         older_after="continued: linseed oil had to be brought in from the Continent that year", source_year="1910", source_citation=E10L, quote=CRUSH_Q,
         check_note="Soya took over mill capacity, not the uses of linseed oil."),
    dict(kind="persisted", newer_id="mat:cottonseed_oil", newer_label="cotton oil", when_stated="1909", from_year="1909", to_year="1909", date_basis="stated", place="United Kingdom",
         reason="America took the bean oil in place of its own short supply of cotton oil", source_year="1910", source_citation=econ("19 February 1910", 1909, "Cotton Oil", 26),
         quote="it was anticipated that soya oil would usurp the place of cotton oil to a very large extent, and would cause a marked decline in the value of the latter commodity, but such has not proved to be the case",
         check_note="An expected substitution that did not happen in the first year."),
    dict(kind="gained_on", older_id="mat:soya_oil", older_label="soya oil, wood oil and others", newer_id="mat:linseed_oil", newer_label="linseed oil", extent="partly", when_stated="1912",
         from_year="1912", to_year="1912", date_basis="stated", place="United Kingdom", reason="linseed oil cheaper again", older_after="continued: a swing with price", source_year="1913",
         source_citation=econ("22 February 1913", 1912, "Linseed", 32),
         quote="there is a large trade for linseed oil, which is now cheaper than soya oil, wood oil, &c., which have been largely used as substitutes during the last few years",
         check_note="The reverse of CH073 a year later."),
    dict(kind="supply_shift", older_label="Manchurian beans shipped from Vladivostok to Europe", newer_label="the same beans shipped to Japan and China", extent="mostly", when_stated="1912",
         from_year="1912", to_year="1912", date_basis="stated", place="Vladivostok", reason="high freights and the state of the British oil-seed market", older_after="continued on a small scale", source_year="1914",
         source_citation=botj("26 February 1914", "on the trade of Vladivostok", 34, "1914_sim_great-britain-board-of-trade-board-of-trade-journal_1914-02-26_84_900"),
         quote="In 1912 the bulk of the beans exported went, on account of high prevailing freights and the condition of the oil seed market in the United Kingdom, to Japan and China",
         check_note="Vladivostok only; Dairen and Newchwang are reported separately."),
    dict(kind="declined", process_id="proc:seed_crushing", older_id="mat:soya_beans", older_label="soya beans", extent="partly", when_stated="1914", from_year="1914", to_year="1914", date_basis="stated",
         place="a British seed-crushing port the page does not name", reason="high price of the beans", older_after="continued on a small scale", source_year="1915",
         source_citation=econ("20 February 1915", 1914, "Seed Crushing and Oils", 32),
         quote="The import of soya beans remained small, and ceased for the time being to be an important factor in the crushing trade of the port",
         check_note="The same report says the beans 'ruled at high prices and the trade was unprofitable'. The writer calls it temporary."),
]


def main():
    names = ("materials", "definitions", "material_commodity_crosswalk", "links", "link_reviews", "changes")
    tabs = {n: read(CUR / f"curated_v5_{n}.tsv") for n in names}
    rows = {n: v[1] for n, v in tabs.items()}
    procs = {r["process_id"]: r for r in read(CUR / "curated_v5_processes.tsv")[1]}

    def add(table, key, **row):
        if not any(all(r[k] == row[k] for k in key) for r in rows[table]):
            rows[table].append({**dict.fromkeys(tabs[table][0], ""), **row})

    for k, (lab, fam, d, sc, ex, alt, (concept, head)) in MATERIALS.items():
        mid = "mat:" + k
        add("materials", ["material_id"], material_id=mid, material_label=lab, kind="substance", family=fam, note="Added 2026-12-27 from The Economist, the Board of Trade Journal and Thorpe 1912-13.")
        add("definitions", ["concept_id"], concept_id=mid, definition=d, scope_note=sc, exclusion_note=ex, alt_labels=alt, definition_basis=BASIS)
        add("material_commodity_crosswalk", ["material_id", "concept_id"], material_id=mid, concept_id="htc:" + concept, relation="same_goods", basis=f'heading "{head}"')
    for r in rows["definitions"]:
        if r["concept_id"] == "mat:seed_oils":
            r["scope_note"] = r["scope_note"].replace("hempseed, sesame, soya-bean and similar", "hempseed, sesame and similar")
            r["exclusion_note"] = r["exclusion_note"].replace("arachis oil (mat:arachis_oil), palm", "arachis oil (mat:arachis_oil), soya oil (mat:soya_oil), palm")
        if r["concept_id"] == "mat:oil_cake":
            r["scope_note"] = r["scope_note"].replace("cotton-seed, rape and other", "cotton-seed, rape, soya and other")

    byid = {l["link_id"]: l for l in rows["links"]}
    held = json.load(open(HERE.parent / "benchmark" / "holdout_v1.json"))["held_out_links"]
    reserved = {(byid[i]["process_id"], m) for i in held if i in byid for m in byid[i]["material_ids"].split("; ")}
    tag, have = f"reading pass {ROUND}, claim ", {l["placement_basis"] for l in rows["links"]}
    n = FIRST_ID
    for i, (p, m, direction, relation, yk, year, cite, quote, place, grade, note) in enumerate(LINKS, 1):
        pid, mid = "proc:" + p, "mat:" + m
        if (pid, mid) in reserved:   # kept for the held-out test
            continue
        lid, n = f"R{n}", n + 1
        if tag + str(i) in have:
            continue
        add("links", ["link_id"], link_id=lid, process_id=pid, trade_id=procs[pid]["home_trade_id"], direction=direction, relation=relation, yield_kind=yk, material_ids=mid,
            material_label=MATERIALS[m][0], slice="s1907", source_year=str(year), source_citation=cite, quote=quote,
            evidence_kind="british_trade_statement" if grade == "B" else "works_practice", quote_checked=f"ocr_exact_{ROUND}", place_scope=place, year_scope="current",
            placement_basis=tag + str(i), notes=note)
        add("link_reviews", ["link_id", "review_round"], link_id=lid, process_id=pid, review_round=ROUND, reviewer="Claude (claude-opus-5-6)", reviewed_on=ON, grade=grade,
            finding="British practice in the passage" if grade == "B" else "describes the technique; no British place for this step", method="model_reviewed", target_version=f"{lid}; {lid}__q1")

    quotes, last = {c["quote"] for c in rows["changes"] if c["case"] == CASE}, max(int(c["change_id"][2:]) for c in rows["changes"])
    for c in CHANGES:
        if c["quote"] not in quotes:
            last += 1
            add("changes", ["change_id"], change_id=f"CH{last:03d}", case=CASE, first_printed=c["source_year"], check_result="not checked", **c)
    for c in rows["changes"]:
        if c["change_id"] == "CH073":
            c["newer_id"] = "mat:soya_oil"
            c["check_note"] = "Of the oils that joined linseed, only soya is named."
    for name, (cols, _) in tabs.items():
        write(CUR / f"curated_v5_{name}.tsv", cols, rows[name])
    print("done")


if __name__ == "__main__":
    main()
