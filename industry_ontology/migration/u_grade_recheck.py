"""Recheck of the pilot's U-graded links (2026-12-17), with E012, flagged for the same reason.

Each was read again against the OCR, the earlier editions of its work, and the other links of its process:
  - R0006 cocculus indicus in brewing: Morrice's direction is undated, but the same 1861 article (Hunt's edition; not
    in Ure 1839) quotes Pereira on 1834: the greater part imported is consumed for adulterating beer and ale. That
    dated British statement becomes the quote. An illegal adulterant (prohibited by act of parliament, same article,
    already in 1839): kept as an input of brewing, as the sources describe it, with the illegality in the notes.
  - E006 palm oil in soap (Simmonds 1892): the entry, import figure included, is word for word in Simmonds' 1863
    edition (archive.org cihm_47512), so it is carried text and does not speak for 1870-99. E1256 (Thorpe 1893,
    "Bleached palm oil, London make" among typical soda soaps) gives hard soap its 1890 palm oil.
  - E012 whale oil in soft soap (McCulloch 1880): the sentence is word for word in the 1834, 1859 and 1869 editions
    (archive.org dictionarypract00mccu, india.history.resource.70583, cihm_25275): carried, not 1870-99 evidence.
    Hurst 1898 (E1248) names linseed oil as the basis of soft soap and fish oil as declining (E1250).
  - E829 "crude soda" lye mottling London soap (Britannica 1860): the article itself calls soda-ash "crude carbonate
    of soda", and Ure 1839 (s.v. SOAP) explains the mottling by soda "which contains sulphurets". By the black-ash
    definition, crude soda is black ash only when the passage says so: reassigned to soda ash.
  - E731 potash for the soap-boiler: carried text (first printed in the 1st ed., 1771, s.v. POT-ASH); no change.
  - E1230 divi-divi "has excited attention" (1842): stays a possible practice; actual use by 1842 is attested by
    E1198 (s.v. LEATHER, "others Terra japonica, vallonea, or divi-divi").

The Internet Archive texts were read in the session scratchpad; nothing from them is kept but these pointers.
Idempotent: every change appends "U-grade recheck (2026-12-17): ..." to the link's notes; a tagged link is skipped.
Run after eb_carries_1842_1860.py.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
TAG = "U-grade recheck (2026-12-17):"
ROUND = "u_recheck_20261217"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

Q_PEREIRA = ("From a druggist's private books I find that in 1834 above 2500 bags entered—and this probably is much "
             "below the quantity imported. The greater part is consumed for illegal practices—principally for "
             "adulterating beer and ale.")
CHANGES = {
    "R0006": ({"quote": Q_PEREIRA, "year_scope": "describing 1834 (Pereira, quoted in the 1861 edition)",
               "place_scope": "Britain (bags entered, 1834)", "quote_checked": "ocr_read_u_recheck_20261217"},
              "the quote is now Pereira's dated statement (same article, OCR scan p. 801). Morrice's direction (three "
              "pounds to ten quarters of malt for porter) is undated in the source; Hunt adds that he saw a large "
              "quantity of the extract in the London docks \"some years since\". An illegal adulterant: its use in "
              "beer is \"prohibited by act of parliament\" (same article, already in Ure 1839)"),
    "E006": ({"year_scope": "text carried over from Simmonds, Dictionary of Trade Products (1863)"},
             "the entry, import figure included, is word for word in the 1863 edition. Earlier printing: P. L. "
             "Simmonds, A Dictionary of Trade Products (London, 1863), s.v. PALM-OIL, https://archive.org/details/"
             "cihm_47512 (not linked separately)"),
    "E012": ({"year_scope": "text carried over from McCulloch, Dictionary of Commerce (1834)"},
             "the sentence is word for word in the 1834 edition, and in 1859 and 1869. Earlier printing: J. R. "
             "McCulloch, A Dictionary, Practical, Theoretical, and Historical, of Commerce (London, 1834), s.v. "
             "SOAP, https://archive.org/details/dictionarypract00mccu (not linked separately)"),
    "E829": ({"material_ids": "mat:soda_ash", "material_label": "Crude soda (soda ash) lye, for mottling"},
             "\"crude soda\" is not said to be black ash: the article calls soda-ash \"crude carbonate of soda\", and "
             "Ure 1839 s.v. SOAP explains the mottling by soda \"which contains sulphurets\" (OCR scan p. 1162). "
             "Reassigned to soda ash"),
    "E731": ({}, "no change: carried text, first printed in the 1st ed. (1771), vol. 3, s.v. POT-ASH "
                 "(reading/eb_earlier_printings_EB11.tsv)"),
    "E1230": ({}, "no change: interest, not practice; divi-divi in use by 1842 is attested by E1198 (s.v. LEATHER)"),
}
THORPE93 = ("T. E. Thorpe, A Dictionary of Applied Chemistry, vol. III (London, 1893), s.v. SOAP, p. 421, table "
            "'Analyses of various typical kinds of soda soap' (OCR scan p. 434) [b21713595_0003]")
NEW = dict(link_id="E1256", process_id="proc:soap_making", trade_id="trade:soap_and_candle", direction="input",
           relation="transforms", yield_kind="", role_basis="", material_ids="mat:palm_oil",
           material_label="Palm oil (bleached)", slice="s1890", source_year="1893", source_citation=THORPE93,
           quote="Analyses of various typical kinds of soda soap. ... Bleached palm oil, London make",
           evidence_kind="works_practice", quote_checked="ocr_read_u_recheck_20261217",
           place_scope="London (\"London make\")", year_scope="", practice="", mix_varies="",
           placement_basis="U-grade recheck 2026-12-17",
           notes=f"{TAG} replaces E006 (1863 text) for palm oil in hard soap, 1870-99. The quote joins the table's "
                 "caption and a column heading; the same table has \"Best tallow cured, London make\" and Lant "
                 "Carpenter's mottled soaps. The article also names palm oil with tallow and resin in Dunn's process "
                 "(OCR scan p. 429).", v4_process_id="")
GRADES = {"R0006": ("B", "dated British statement (1834) replaces the undated Morrice direction; illegal adulterant"),
          "E006": ("T", "1863 text: true, but not evidence for 1870-99"),
          "E012": ("T", "1834 text: true, but not evidence for 1870-99"),
          "E829": ("E", "material corrected: crude soda read as soda ash, not black ash"),
          "E731": ("T", "carried text (1771); the relation holds, no slice"),
          "E1230": ("U", "confirmed: interest, not practice; use attested by E1198"),
          "E1256": ("B", "new: Thorpe 1893, palm oil soap of London make")}


def main():
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys()); L = {l["link_id"]: l for l in links}
    procs = {r["link_id"]: r["process_id"] for r in links}
    n = 0
    for lid, (fields, why) in CHANGES.items():
        l = L[lid]
        if TAG in l["notes"]:
            continue
        was = {k: l[k] for k in fields if l[k] != fields[k] and k != "quote_checked"}
        l.update(fields)
        note = f"{TAG} {why}."
        if "quote" in was:
            note += " Earlier quote: \"" + was.pop("quote")[:160] + "\"."
        if was:
            note += " Was: " + "; ".join(f"{k} {v or '(blank)'}" for k, v in was.items()) + "."
        l["notes"] = (l["notes"] + " " + note).strip(); n += 1
    assert set(NEW) == set(cols), set(NEW) ^ set(cols)
    if NEW["link_id"] not in L:
        links.append(NEW); procs[NEW["link_id"]] = NEW["process_id"]; n += 1
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    rv = rd(CUR / "curated_v5_link_reviews.tsv"); rcols = list(rv[0].keys())
    have = {(r["link_id"], r["review_round"]) for r in rv}
    for lid, (grade, finding) in GRADES.items():
        if (lid, ROUND) not in have:
            rv.append(dict(link_id=lid, process_id=procs[lid], review_round=ROUND, reviewer="claude",
                           reviewed_on="2026-12-17", grade=grade, finding=finding,
                           action="added" if lid == NEW["link_id"] else "see link notes"))
    with open(CUR / "curated_v5_link_reviews.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rcols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rv)
    print(f"{n} changes; {len(links)} links; {len(rv)} review rows")


if __name__ == "__main__":
    main()
