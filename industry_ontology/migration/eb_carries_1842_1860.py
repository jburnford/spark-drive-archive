"""Britannica 1842/1853-60 check (2026-12-17): links quoting the 7th and 8th editions whose text was printed earlier.

reading/eb_earlier_printings.py --cited EB.15 and --cited EB.16 searched every earlier edition for the passages these
links quote. Under the slice rule in eligibility.py, text first printed inside its slice still counts, dated by its
first printing (1824 supplement, 1842 edition); text first printed before 1820 does not.

Every trigram match was read beside the earlier text by eye (2026-12-17):
  - three were false, a shared formula rather than the passage: E900 and E902 ("to moderate the action of the") and
    E935 ("dissolved in a sufficient quantity of"); for these the earliest exact match is used;
  - in seven the passage was revised and the claim changed, so the link is not carried; its notes give the earlier
    form (REVISED below);
  - the rest are the same passage, with spelling, transcription and naming differences (oxymuriatic acid gas /
    chlorine gas, peroxide of tin / stannic acid).

The check took tanning's main 1840 output away: E1236 (1842 TANNING, "The leather tanned in England is generally
divided ... into three kinds") is the 1810 text. Ure (1839) s.v. LEATHER replaces it (E1253): its sentences are in no
earlier Britannica and not in Davy (Phil. Trans. 1803, ocr_8), whom Ure cites. Review rows for both are added.

Idempotent: every change appends "Britannica 1842/1853-60 check (2026-12-17): ..." to the link's notes; a tagged link
is skipped. Run after eb1823_carries.py.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
FOUND = [ONT / "reading" / "eb_earlier_printings_EB15.tsv", ONT / "reading" / "eb_earlier_printings_EB16.tsv"]
TAG = "Britannica 1842/1853-60 check (2026-12-17):"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

FALSE_TRIGRAM = {"E900", "E902", "E935"}
REVISED = {
    "E810": "the 1824 supplement has the same discharge on Turkey red with citric acid and \"oxymuriate of lime\"; the "
            "tartaric acid is the 1850s text's",
    "E957": "the 1842 text has \"Brazil wood or peach wood ... instead of madder\"; sapanwood and garancine are the "
            "1850s text's",
    "E1140": "the 1831 export figures are in the 1842 text; the 1845 United States crop is added in the 1850s",
    "E1144": "the passage is in the 1842 text, but the 1850s text brings its figures up to 1853",
    "E1145": "the passage is in the 1842 text, but the 1850s text brings its figures up to 1853",
    "E1131": "the 1824 supplement says the short-stapled cotton \"is now mixed\" with longer wools; the 1842 text "
             "rewrites it as a discovery",
    "E1142": "the 1824 supplement says the short-stapled cotton \"is now mixed\" with longer wools; the later text "
             "rewrites it as a discovery",
}


URE39 = ("A. Ure, A Dictionary of Arts, Manufactures, and Mines (London, 1839), s.v. LEATHER, p. 764 (OCR scan p. 783) "
         "[b2930345x]")
NEW = [dict(link_id="E1253", process_id="proc:tanning", trade_id="trade:leather",
            direction="output", relation="yields", yield_kind="main", role_basis="",
            material_ids="mat:leather_undressed", material_label="Tanned leather (hides and skins)", slice="s1840",
            source_year="1839", source_citation=URE39,
            quote="In this country all tanned leather is distinguished into two kinds, called *hides* and *skins*; the "
                  "former term being appropriated to that made from the larger animals, as bulls, buffaloes, oxen, and "
                  "cows, into thick strong sole leather",
            evidence_kind="works_practice", quote_checked="ocr_read_eb_check_20261217", place_scope="Britain (\"this "
            "country\")", year_scope="", practice="", mix_varies="", placement_basis="Britannica 1842/1853-60 check "
            "2026-12-17", notes=f"{TAG} replaces E1236 (1810 text) as tanning's 1840 output. The same page: \"These "
            "crop hides form the principal part of the sole leather used for home consumption in England.\" Not in "
            "any earlier Britannica, nor in Davy 1803 (Phil. Trans.), whom Ure cites.", v4_process_id="")]
URE39_KELP = ("A. Ure, A Dictionary of Arts, Manufactures, and Mines (London, 1839), s.v. KELP, pp. 724-725 (OCR scan "
              "pp. 743-744) [b2930345x]")
Q_KELP = ("KELP; (*Varec*, Fr.; *Wareck*, Germ.), is the crude alkaline matter produced by incinerating various species "
          "of fuci, or *sea-weed*. They are cut with sickles from the rocks in the summer season, dried and then "
          "burned, with much stirring of the pasty ash.")
KELP_NOTE = (f"{TAG} replaces E853/E854 (1842 text first printed in 1778-1810) for 1840 kelp burning. Ure analysed "
             "kelp from Heisker and Rona in the Isle of Skye (p. 725) and adds that cheap soda ash \"has nearly "
             "superseded the use of kelp, and rendered its manufacture utterly unprofitable — a great misfortune to the "
             "Highlands and Islands of Scotland\": a practice in decline in 1839, not yet former. The sentence is in no "
             "earlier Britannica or other volume we hold; only Ure's later editions repeat it.")
for lid, direction, relation, yk, mat, label in [
        ("E1254", "input", "transforms", "", "mat:seaweed", "Sea-weed (fuci) cut from the rocks"),
        ("E1255", "output", "yields", "main", "mat:kelp", "Kelp")]:
    NEW.append(dict(NEW[0], link_id=lid, process_id="proc:kelp_burning",
                    trade_id="trade:chemicals_coal_tar_products_drugs_and_perfumery", direction=direction,
                    relation=relation, yield_kind=yk, material_ids=mat, material_label=label, source_citation=URE39_KELP,
                    quote=Q_KELP, place_scope="Scotland (Isle of Skye kelp, p. 725)", notes=KELP_NOTE))
REVIEWS = [
    dict(link_id="E1236", process_id="proc:tanning", review_round="eb_check_20261217", reviewer="claude",
         reviewed_on="2026-12-17", grade="T", finding="the 1842 sentence is the 1810 4th-edition text: the relation "
         "holds, but it is not evidence for 1820-69", action="carried (year_scope); replaced by E1253"),
    dict(link_id="E1253", process_id="proc:tanning", review_round="eb_check_20261217", reviewer="claude",
         reviewed_on="2026-12-17", grade="B", finding="new: Ure 1839, leather tanned 'in this country', sole leather "
         "for home consumption in England", action="added"),
    *[dict(link_id=i, process_id="proc:kelp_burning", review_round="eb_check_20261217", reviewer="claude",
           reviewed_on="2026-12-17", grade="B", finding="new: Ure 1839 s.v. KELP, Skye specimens; manufacture declining "
           "as soda ash replaced it", action="added") for i in ("E1254", "E1255")],
]


def pointer(r, pre=""):
    page = f", article from p. {r[pre + 'article_page']}" if r[pre + "article_page"] else ""
    return (f"Britannica {r[pre + 'earliest_edition' if not pre else pre + 'edition']}, vol. {r[pre + 'volume']}, "
            f"s.v. {r[pre + 'headword']}{page} [{r[pre + 'earliest_code' if not pre else pre + 'code']} "
            f"{r[pre + 'identifier']}]")


def main():
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys()); L = {l["link_id"]: l for l in links}
    n = {"carried": 0, "revised": 0}
    for path in FOUND:
        for r in rd(path):
            l = L[r["link_id"]]
            if TAG in l["notes"] or not r["earliest_code"] or l["year_scope"].startswith("text carried over"):
                continue
            if r["link_id"] in FALSE_TRIGRAM:
                if not r["exact_code"]:
                    continue
                ed, where, how = r["exact_edition"], pointer(r, "exact_"), f"exact match {r['exact_score']}"
            else:
                ed, where, how = r["earliest_edition"], pointer(r), f"{r['method']} match {r['score']}"
            if r["link_id"] in REVISED:
                note = (f"{TAG} an earlier form is in {where}, but the passage was revised: {REVISED[r['link_id']]}. "
                        f"Not carried: the link is dated by its own printing.")
                n["revised"] += 1
            else:
                was = l["year_scope"] or "(blank)"
                l["year_scope"] = f"text carried over from Britannica {ed}"
                note = (f"{TAG} the passage is already in Britannica {ed} ({how}). Earlier printing: {where} (not "
                        f"linked separately). Was: year_scope {was}.")
                n["carried"] += 1
            l["notes"] = (l["notes"] + " " + note).strip()
    for new in NEW:
        assert set(new) == set(cols), set(new) ^ set(cols)
        if new["link_id"] not in L:
            links.append(new); n["new"] = n.get("new", 0) + 1
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    rv = rd(CUR / "curated_v5_link_reviews.tsv"); rcols = list(rv[0].keys())
    have = {(r["link_id"], r["review_round"]) for r in rv}
    for r in REVIEWS:
        assert set(r) == set(rcols), set(r) ^ set(rcols)
        if (r["link_id"], r["review_round"]) not in have:
            rv.append(r)
    with open(CUR / "curated_v5_link_reviews.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, rcols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rv)
    print(f"{n['carried']} carried, {n['revised']} revised (noted, not carried), {n.get('new', 0)} new; "
          f"{len(links)} links, {len(rv)} review rows")


if __name__ == "__main__":
    main()
