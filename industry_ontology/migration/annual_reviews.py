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


def main():
    if "--check" in sys.argv:
        text = "\n".join(json.loads(l)["text"] for f in SECTIONS for l in open(f, encoding="utf-8"))
        flat = " ".join(text.split())
        missing = [c["quote"] for c in CHANGES if c["quote"] not in flat]
        print(f"{len(CHANGES) - len(missing)}/{len(CHANGES)} quotes found on the page", *missing, sep="\n")
        if missing:
            sys.exit(1)
    with open(TSV, encoding="utf-8", newline="") as f:
        rd = csv.DictReader(f, delimiter="\t")
        cols, rows = rd.fieldnames, list(rd)
    have, last, added = {r["quote"] for r in rows}, max(int(r["change_id"][2:]) for r in rows), 0
    for c in CHANGES:
        if c["quote"] in have:
            continue
        last, added = last + 1, added + 1
        rows.append({**dict.fromkeys(cols, ""), "change_id": f"CH{last:03d}", "first_printed": c["source_year"], "check_result": "not checked", **c})
    with open(TSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"{added} added, {len(rows)} change records")


if __name__ == "__main__":
    main()
