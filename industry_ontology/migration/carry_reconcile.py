"""Carried-text provenance reconciled with the earlier-printing searches (round-three review, Astra 2026-12-17,
blocker 1). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/carry_reconcile.py

pilot_fixes.py carried twelve 1823 links before reading/eb_earlier_printings.py existed, and eb1823_carries.py left
them alone. Compared with the search (reading/eb_earlier_printings_EB11.tsv), three keep a later first printing than an
exact match shows: E731 is printed word for word in the 1st ed. (1771), E821 and E822 in the 3rd ed. (1797). They now
name the earliest printing. E778 goes the other way: the search's earliest is the 5th ed. (1817), but the 4th ed. (1810)
prints it with other spellings (Alicante, Varenne), read by eye in the pilot; 1810 stays, logged as an override.
E1109 (Linlithgow wool-combing) was carried from 1810, its earliest exact match; the 3rd ed. (1797) states the same claim
in other words, so the claim is first attested in 1797 (a revision of wording, not of the claim).
Every decision that departs from the search, or corrects a curated year, is a row in curated_v5_dating_overrides.tsv.
Whether the link counts does not change: every printing named here is before 1820.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
TAG = "Round-three review (2026-12-17):"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
OV_COLS = ["link_id", "field", "search_value", "curated_value", "witness", "decision", "reason", "decided_on"]

FIX = {  # link: (new year_scope, witness, search value)
    "E731": ("text carried over from Britannica 1st ed. (1771)",
             "Britannica 1st ed. (1771), vol. 3, s.v. POT-ASH, article p. 506 [EB.1 144133903] (exact 1.0)", "1771"),
    "E821": ("text carried over from Britannica 3rd ed. (1797)",
             "Britannica 3rd ed. (1797), vol. 17, s.v. SOAP, article p. 566 [EB.5 191253800] (exact 1.0)", "1797"),
    "E822": ("text carried over from Britannica 3rd ed. (1797)",
             "Britannica 3rd ed. (1797), vol. 17, s.v. SOAP, article p. 566 [EB.5 191253800] (exact 1.0)", "1797"),
    "E1109": ("text carried over from Britannica 3rd ed. (1797)",
              "Britannica 3rd ed. (1797), vol. 10, s.v. LINLITHGOW, p. 83 [EB.5 149982692] (trigram 0.74, read: \"It also "
              "employs many hands in dressing of flax; also in wool-combing, the wool for which is brought from the "
              "borders\", the same claim reworded; exact match from 1810)", "1797"),
}
OVERRIDES = [
    {"link_id": "E778", "field": "first_printed", "search_value": "1817 (EB.10 exact 0.98)", "curated_value": "1810",
     "witness": "Britannica 4th ed. (1810), s.v. BLEACHING (read by eye in the pilot, 2026-12-17)",
     "decision": "keep curated",
     "reason": "the 1810 printing has the passage with other spellings (Alicante / Alicant, Varenne / Varech), which "
               "both searches miss", "decided_on": "2026-12-17"},
] + [{"link_id": k, "field": "first_printed", "search_value": v[2], "curated_value": v[2], "witness": v[1],
      "decision": "curated year corrected to the search",
      "reason": ("the same claim, reworded, is printed earlier than the earliest exact match" if k == "E1109" else
                 "pilot_fixes.py named a later printing; the exact match is earlier"), "decided_on": "2026-12-17"}
     for k, v in FIX.items()]


def main():
    links = rd(CUR / "curated_v5_links.tsv"); cols = list(links[0].keys())
    n = 0
    for l in links:
        if l["link_id"] in FIX and l["year_scope"] != FIX[l["link_id"]][0]:
            old = l["year_scope"]
            l["year_scope"] = FIX[l["link_id"]][0]
            l["notes"] = (f"{l['notes']} {TAG} Earlier printing: {FIX[l['link_id']][1]}; year_scope was "
                          f"\"{old}\".").strip()
            n += 1
    with open(CUR / "curated_v5_links.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)
    with open(CUR / "curated_v5_dating_overrides.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, OV_COLS, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(OVERRIDES)
    print(f"carries corrected {n}; overrides logged {len(OVERRIDES)}")


if __name__ == "__main__":
    main()
