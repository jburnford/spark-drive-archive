"""Britannica 1823 check (2026-12-17): every link quoting the 6th edition (1823) repeats text printed earlier.

reading/eb_earlier_printings.py --cited EB.11 searched the 1st to 5th editions and the 1801 supplement for each of
the 110 passages quoted from the 1823 printing. All 110 were printed before:
  - 79 first in the 4th ed. (1810), chiefly BLEACHING and DYEING, and 7 more there with transcription differences;
  - 10 in the 3rd (1797), 6 in the 2nd (1778-83), 5 in the 1st (1771), 3 in the 5th (1817).
The 6th edition reprinted these articles, so none of the passages counts for the 1820-69 slice
(eligibility.why_not: "text carried over"). Each link now says where the text was first printed.

Rows matched by trigram under 0.9 were read beside the earlier text by eye: E761, E869, E873, E906-E908 (1810
BLEACHING and DYEING; differences are spelling and transcription: oxyds/oxides, ombalodes/omphalodes) and E1044,
E1045 (1817 Staining of LINEN: "four strong beer" for "sour strong beer").

Links already carried by migration/pilot_fixes.py (12) keep their notes. One citation is corrected: E1109 quotes the
LINLITHGOW gazetteer entry, not Staining of LINEN.

Idempotent: every change appends "Britannica 1823 check (2026-12-17): ..." to the link's notes; a tagged link is
skipped. Run after pilot_fixes.py and pilot_gaps.py.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
FOUND = ONT / "reading" / "eb_earlier_printings_EB11.tsv"
TAG = "Britannica 1823 check (2026-12-17):"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

EXTRA = {
    "E1176": " The 1st ed. (1771), vol. 2, s.v. FLAX-DRESSING, already has the sentence in an earlier form (the "
             "water-mill invented \"about forty years ago\"); the 1810 text dates it \"about the year 1750\".",
}
CITATION = {
    "E1109": ("s.v. Staining of LINEN, p. 31", "s.v. LINLITHGOW, p. 31",
              "EB.11/191689064/99.html", "EB.11/191689064/104.html"),
}


def main():
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys()); L = {l["link_id"]: l for l in links}
    n = 0
    for r in rd(FOUND):
        l = L[r["link_id"]]
        if TAG in l["notes"] or not r["earliest_code"]:
            continue
        notes = []
        if r["link_id"] in CITATION:
            a, b, ua, ub = CITATION[r["link_id"]]
            if a in l["source_citation"]:
                l["source_citation"] = l["source_citation"].replace(a, b).replace(ua, ub)
                notes.append(f"citation corrected: the passage is in the LINLITHGOW entry, not {a.split(',')[0][5:]}.")
        if not l["year_scope"].startswith("text carried over"):
            ed = r["earliest_edition"]
            was = l["year_scope"] or "(blank)"
            l["year_scope"] = f"text carried over from Britannica {ed}"
            page = f", article from p. {r['article_page']}" if r["article_page"] else ""
            notes.append(f"the passage is already in Britannica {ed} ({r['method']} match {r['score']}).{EXTRA.get(r['link_id'], '')} "
                         f"Earlier printing: Britannica {ed}, vol. {r['volume']}, s.v. {r['headword']}{page} "
                         f"[{r['earliest_code']} {r['identifier']}] (not linked: printed before the slices). "
                         f"Was: year_scope {was}.")
        if notes:
            l["notes"] = (l["notes"] + " " + TAG + " " + " ".join(notes)).strip(); n += 1
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    print(f"{n} links changed; {len(links)} links")


if __name__ == "__main__":
    main()
