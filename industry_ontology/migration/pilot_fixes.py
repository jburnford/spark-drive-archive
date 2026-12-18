"""Seven-process pilot (2026-12-17): fixes from reading every link of brewing, lime burning, iron smelting, grain
milling, worsted spinning, hard and soft soap, and tanning against its quote.

The grade of every pilot link, with the finding behind each change here, is in curated/curated_v5_link_reviews.tsv.
Idempotent: every change appends its reason to the link's notes ("Pilot review (2026-12-17): ..."), and a link that
already carries the tag is skipped.

What the reading found, by kind:
  - stage: raw combing wool and alpaca entered worsted *spinning*, though the passages speak of the whole worsted
    manufacture (moved to the trade) or of combing (moved to wool combing); barley entered brewing, though malting is
    its own process (moved to the trade, which covers both);
  - role: barilla, kelp and black ash coded as auxiliaries of hard soap, although the soda becomes part of the soap
    (as the soda-ash and caustic-soda links already say); soda ash crutched into finished soap is a hardening agent;
  - process: salt and salt-cake went to the soap-makers' own soda making, which is Leblanc alkali making;
  - carried text: five 1912 Thorpe rows repeat the 1891 text unchanged; the 1823 Britannica soap passages were first
    printed in 1797-1817 (3rd-5th editions), and the 1842 TANNING definition in 1810;
  - one foreign practice (Russia leather), one interest that was not yet practice (divi-divi in 1842), one output
    ranked that the return does not rank (yeast), one output that was an input (malt in beer);
  - two outputs added from passages already linked, so 1840 hard soap and tanning keep a current output.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
DATE = "2026-12-17"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

CARRY_1891 = "text carried over from Thorpe 1891 ii (1891)"
T1891 = "Thorpe 1891 ii (scan p. {p}) [b21713595_0002] (not linked separately)"
EB4_BLEACH = ("Britannica 4th ed. (1810), vol. 3, s.v. BLEACHING [EB.9 191809866] (not linked: printed before the "
              "slices)")
EB4_POTASH = ("Britannica 4th ed. (1810), vol. 17, s.v. POTASH [EB.9 191320559] (not linked: printed before the "
              "slices)")
EB3_SOAP = "Britannica 3rd ed. (1797), vol. 17, s.v. SOAP [EB.5 191253800] (not linked: printed before the slices)"
EB5_SOAP = "Britannica 5th ed. (1817), vol. 19, s.v. SOAP [EB.10 192200899] (not linked: printed before the slices)"
EB4_TAN = "Britannica 4th ed. (1810), vol. 20, s.v. TANNING [EB.9] (not linked: printed before the slices)"

WORSTED_TRADE = ("the passage speaks of the wool the whole worsted manufacture uses, not of what the spinner takes in "
                 "(tops, after sorting and combing); moved to the trade")


def carry(src, ptr):
    return {"year_scope": f"text carried over from {src}"}, f"the sentence is already in {src}. Earlier printing: {ptr}"


CHANGES = {
    # worsted: stage
    "E1086": ({"process_id": ""}, WORSTED_TRADE),
    "E1089": ({"process_id": ""}, WORSTED_TRADE),
    "E646": ({"process_id": ""}, WORSTED_TRADE),
    "E1161": ({"process_id": ""}, "the table gives the yield of alpaca bales at Bradford, which is sorting, not "
              "spinning; moved to the trade"),
    "E1158": ({"process_id": "proc:wool_combing"}, "British wool made \"more fitted for combing purposes\": the input "
              "of wool combing, not of spinning"),
    # brewing
    "R1078": ({"process_id": ""}, "barley enters brewing as malt (R1076) or as unmalted grain (R1077); a list of the "
              "materials of brewing in general belongs to the trade, which includes malting"),
    "R0007": ({"material_ids": "mat:beer", "material_label": "Beer"}, "malt is an input of brewing, not an output; "
              "the definition names germinated barley as what beer is made from"),
    "R2312": ({"yield_kind": ""}, "the return gives yeast as a product line without ranking it against beer; rank "
              "left open"),
    "E626": ({"quote": "The rest of the malt made for sale (9,797,000 cwts., valued at £5,753,000) was probably sold "
              "to brewers (with the exception of a comparatively small portion sold to distillers and to manufacturers "
              "of malt extract), and its value is included in the value of their beer.",
              "source_citation": "Final Report on the First Census of Production of the United Kingdom (1907), "
              "Cd. 6320 (1912), p. 476 (OCR scan p. 433) [cd6320_1912_final_report_census_of_production_1907]"},
             "quote extended to the whole sentence (verified against the OCR, scan p. 433), so that it says where "
             "the malt went"),
    # iron smelting
    "R1363": ({"year_scope": "describing Neilson's first hot-blast trials at the Clyde Iron Works (told in 1861)"},
              "the passage tells how the hot blast was introduced, not the 1861 practice"),
    # hard soap: role and process
    **{i: ({"relation": "transforms"}, "the soda of the ash becomes part of the soap (as E826 soda ash and E631 "
           "caustic soda); not an auxiliary") for i in ("E777", "E778", "E851", "E142")},
    "R1696": ({"relation": "uses_as_auxiliary"}, "soda ash is crutched into the finished soap \"as diluting or "
              "hardening agents\", not saponified"),
    **{i: ({"process_id": "proc:alkali_making", "trade_id": "trade:chemicals_coal_tar_products_drugs_and_perfumery"},
           "the soap-makers \"make their own soda\" from salt or salt-cake: Leblanc alkali making, carried on here "
           "in English soap works (the 1907 Census has no alkali line in the soap trade, so the link takes the "
           "process's own trade)")
       for i in ("R1698", "R1700")},
    # tanning
    "E1193": ({"evidence_kind": "foreign_practice", "place_scope": "Russia (Russia leather)"},
              "Russia leather was made in Russia; the passage does not say British tanners used birch oil"),
    "E1230": ({"practice": "possible"}, "divi-divi \"has excited attention\": interest, not yet practice"),
}
# Carried text: a separate table, because E777 and E778 also change role above.
CARRIES = {
    "R0447": carry("Thorpe 1891 ii (1891)", T1891.format(p=370)),
    "R0724": carry("Thorpe 1891 ii (1891)", T1891.format(p=467)),
    "R0725": carry("Thorpe 1891 ii (1891)", T1891.format(p=469)),
    "R0726": carry("Thorpe 1891 ii (1891)", "R0719"),
    "R2180": carry("Thorpe 1891 ii (1891)", T1891.format(p=465)),
    "R1769": carry("Britannica 4th ed. (1810)", EB4_TAN),
    **{i: carry("Britannica 4th ed. (1810)", EB4_BLEACH) for i in ("E777", "E778", "E779", "E780", "E1232")},
    "E731": carry("Britannica 4th ed. (1810)", EB4_POTASH),
    **{i: carry("Britannica 3rd ed. (1797)", EB3_SOAP) for i in ("E819", "E820", "E823", "E1231")},
    **{i: carry("Britannica 5th ed. (1817)", EB5_SOAP) for i in ("E821", "E822")},
}

MERGED = {}
for table in (CHANGES, CARRIES):
    for lid, change in table.items():
        MERGED.setdefault(lid, []).append(change)

TAN1842 = ("Encyclopaedia Britannica, 7th ed. (Edinburgh, 1842), vol. 21, s.v. TANNING, p. 74 (NLS image 83) "
           "[EB.15 193819045]")
NEW = [
    dict(link_id="E1236", of="E1223", direction="output", relation="yields", yield_kind="main",
         material_ids="mat:leather_undressed", material_label="Leather tanned in England (butts, hides, skins)",
         quote="The leather tanned in England is generally divided by the manufacturer into three kinds; butts or "
               "backs, hides, and skins.",
         source_citation=TAN1842, evidence_kind="works_practice", place_scope="England", year_scope="c. 1842",
         quote_checked="eb_text_pilot_20261217",
         notes=f"Pilot review ({DATE}): the 1842 article's opening definition (R1769) is carried from 1810; this "
               "sentence of the same article is new in 1842 and places the work in England."),
    dict(link_id="E1237", of="E825", direction="output", relation="yields", yield_kind="main",
         material_ids="mat:hard_soap", material_label="Yellow (hard) soap",
         notes=f"Pilot review ({DATE}): output read from the passage of E825; the 1823 hard-soap outputs (E1231, "
               "E1232) are carried from 1797-1810."),
]


def main():
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys()); L = {l["link_id"]: l for l in links}
    n = 0
    for lid, items in MERGED.items():
        l = L[lid]
        for fields, why in items:
            tag = f"Pilot review ({DATE}): {why}."
            if tag in l["notes"]:
                continue
            was = {k: l[k] for k in fields if l[k] != fields[k]}
            l.update(fields)
            if "quote" in was:
                tag += " Earlier quote: \"" + was.pop("quote")[:120] + "\"."
            if was:
                tag += " Was: " + "; ".join(f"{k} {v or '(blank)'}" for k, v in was.items()) + "."
            l["notes"] = (l["notes"] + " " + tag).strip(); n += 1
    for new in NEW:
        if new["link_id"] in L:
            continue
        base = {k: v for k, v in L[new["of"]].items()}
        row = {**base, "role_basis": "", "practice": "", "quote_checked": base["quote_checked"],
               **{k: v for k, v in new.items() if k != "of"}, "placement_basis": f"pilot review {DATE}"}
        links.append(row)
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    print(f"{n} changes; {len(links)} links")


if __name__ == "__main__":
    main()
