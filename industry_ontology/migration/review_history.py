"""Review history kept apart from the current grade (round-three review, Astra 2026-12-17, blocker 4), and R1365's
failure clause attached to R1368 (blocker 5). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/review_history.py   (then iri_register.py, for R1368's new quote)

curated_v5_link_reviews.tsv is a log of review events, not a table of grades. Each event now says how it was made
(method: mechanical, model_reviewed or human_adjudicated) and which assertion and quote keys it judged (target_version,
from curated_v5_iri_register.tsv). E ("assignment corrected") records an action, never the grade of the corrected record:
every link whose latest event is E gets a regrade event, read against the current quote. reviews.current() picks the
latest event by round order and refuses an E.

R1368 (manganese ore added to the charge) quoted only the first clause of a sentence whose second clause says the
attempt failed; the quote now runs to "has not succeeded", as R1365's does, so a reader sees what failed.
"""
import csv
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
REV = CUR / "curated_v5_link_reviews.tsv"
LINKS = CUR / "curated_v5_links.tsv"
REG = CUR / "curated_v5_iri_register.tsv"
ROUND = "regrade_20261217"
WHO = "claude-opus-5-5 (Claude)"
TAG = "Round-three review (2026-12-17):"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

REGRADE = {   # link: (grade, finding) -- the current record, read against its current quote
    "E142": ("B", "Liverpool soap makers used black ash in lieu of kelp; British, but it describes the 1820s"),
    "E646": ("B", "Bradford worsted trade's raw materials: long wools, mohair, alpaca"),
    "E777": ("T", "barilla from Spain used in soap making; no British place or time of use"),
    "E778": ("T", "a recipe (Alicante soda, varech, tallow), French in its terms; no British place"),
    "E829": ("B", "London soaperies water the mass with a lye of crude soda (soda ash)"),
    "E851": ("T", "barilla imports declined after artificial soda; the quote does not name soap"),
    "E1086": ("T", "long combing wool is the wool of the worsted manufacture; no place in the quote"),
    "E1089": ("B", "colonial and foreign combing wool in the estimate of the British worsted trade, 1860"),
    "E1158": ("U", "wool more fitted for combing is a quality of the wool, not evidence of combing"),
    "E1161": ("B", "alpaca bales sorted at Bradford, 1861"),
    "E1193": ("T", "Russia leather: birch-bark oil in a foreign practice"),
    "R0007": ("T", "beer as the product of brewing, by definition; no place"),
    "R1078": ("T", "water, barley and hops as the materials of brewing; no place"),
    "R1696": ("T", "soda ash crutched in as a hardening agent; no place"),
    "R1698": ("B", "large English soap-makers make their own soda from common salt"),
    "R1700": ("B", "large English soap-makers make their own soda from salt-cake"),
    "R2312": ("C", "yeast among the brewing returns of the 1907 census; rank left open"),
    "R0006": ("T", "B withheld: an illegal adulterant (Pereira 1834) belongs to the trade, not to the process"),
}
R1368_QUOTE = ("wherever true ores of manganese have been added to the usual charge of the blast-furnace, in the "
               "expectation of obtaining *spiegeleisen* rich in manganese, that this has not succeeded")


def seed_keys():
    """link -> its keys as the register first minted them from the seed commit (recomputed in memory: minting is
    deterministic, so these are the keys the pilot review read)."""
    import subprocess
    import sys
    sys.path.insert(0, str(ONT))
    from iri_register import SEED_COMMIT, Register
    seed = list(csv.DictReader(subprocess.run(
        ["git", "show", f"{SEED_COMMIT}:industry_ontology/curated/curated_v5_links.tsv"], cwd=ONT,
        capture_output=True, text=True, check=True).stdout.splitlines(), delimiter="\t"))
    reg = Register([]); reg.apply(seed, {}, "", "seed")
    out = {}
    for r in sorted(reg.rows, key=lambda r: (r["kind"], r["key"])):
        out.setdefault(r["link_id"], []).append(r["key"])
    return {k: "; ".join(v) for k, v in out.items()}


SEED = None


def keys(reg, lid, seeded):
    """Assertion and quote keys of a link: as first seeded (the pilot review read those), or current."""
    global SEED
    if seeded:
        SEED = SEED if SEED is not None else seed_keys()
        if lid in SEED:
            return SEED[lid]
    rows = [r for r in reg if r["link_id"] == lid and r["status"] == "current"]
    return "; ".join(r["key"] for r in sorted(rows, key=lambda r: (r["kind"], r["key"])))


def main():
    links = rd(LINKS)
    for l in links:
        if l["link_id"] == "R1368" and l["quote"] != R1368_QUOTE:
            l["quote"] = R1368_QUOTE
            l["notes"] = f"{l['notes']} {TAG} quote runs to the failure clause, as R1365's does.".strip()
    cols = list(links[0].keys())
    with open(LINKS, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(links)

    reg = rd(REG)
    rows = rd(REV)
    cols = list(rows[0].keys())
    for c in ("method", "target_version"):
        if c not in cols:
            cols.append(c)
    by = {r["link_id"]: r for r in rows}
    for r in rows:
        r.setdefault("method", ""); r.setdefault("target_version", "")
        r["method"] = r["method"] or ("model_reviewed" if "claude" in r["reviewer"].lower() else "human_adjudicated")
        if True:   # recomputed on every run from the register, so it follows the register's rules
            seeded = r["review_round"] == "pilot_20261217" and r["link_id"] not in ("E626", "R2357")
            r["target_version"] = keys(reg, r["link_id"], seeded)
            if r["review_round"] == "pilot_20261217" and r["link_id"] in ("E626", "R2357"):
                # the pilot graded the extended quote it asked for (quote substituted the same day)
                r["target_version"] = keys(reg, r["link_id"], False)
    done = {r["link_id"] for r in rows if r["review_round"] == ROUND}
    n = 0
    for lid, (grade, finding) in REGRADE.items():
        if lid in done:
            continue
        prev = by[lid]
        rows.append({c: "" for c in cols} | {
            "link_id": lid, "process_id": prev["process_id"], "review_round": ROUND, "reviewer": WHO,
            "reviewed_on": "2026-12-17", "grade": grade, "finding": finding,
            "action": "regrade of the current record", "method": "model_reviewed",
            "target_version": keys(reg, lid, False)})
        n += 1
    with open(REV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    print(f"review events {len(rows)}; regrade events added {n}")


if __name__ == "__main__":
    main()
