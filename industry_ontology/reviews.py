"""Review events and the current grade of a link (round-three review, Astra 2026-12-17).

curated_v5_link_reviews.tsv is a log: one row per review event, never overwritten. The current grade of a link is the
grade of its latest event, latest by ROUND_ORDER (then by row order within a round), chosen here and nowhere else.
E (assignment corrected) is an action: a link whose latest event is E has not been graded as it now stands, and
current() refuses it. A new review round must be added to ROUND_ORDER before its rows are read.

Grades (Astra codebook, 2026-12-16): B British place and time stated; C census context; T technical relationship
only; U insufficient. Methods: mechanical (a logged string match), model_reviewed (read by a model), human_adjudicated.
"""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLE = HERE / "curated" / "curated_v5_link_reviews.tsv"
ROUND_ORDER = ["pilot_20261217", "pilot_gaps_20261217", "eb_check_20261217", "u_recheck_20261217",
               "regrade_20261217", "round3_fixes_20261217", "paragraph_rule_20261218", "stage2_20261221",
               "eb1911_20261223", "eb1911_neon_20261225", "eb1797_20261225",
               "change_model_20261226", "baking_20261226", "dairy_20261226",
               "same_quote_20261226", "coffee_tea_20261226",
               "stranded_imports_20261227", "fine_chemicals_20261227", "soya_20261227", "camphor_20261227",
               "price_lists_20261231", "products_20270101", "product_buyers_20270101"]
GRADES = {"B", "C", "T", "U"}
METHODS = {"mechanical", "model_reviewed", "human_adjudicated"}


def events(path=TABLE):
    rows = list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"))
    for i, r in enumerate(rows):
        if r["review_round"] not in ROUND_ORDER:
            raise ValueError(f"review round {r['review_round']!r} ({r['link_id']}) not in reviews.ROUND_ORDER")
        r["_order"] = (ROUND_ORDER.index(r["review_round"]), i)
    return rows


def history(path=TABLE):
    """link_id -> its review events, oldest first."""
    h = {}
    for r in sorted(events(path), key=lambda r: r["_order"]):
        h.setdefault(r["link_id"], []).append(r)
    return h


def current(path=TABLE):
    """link_id -> the event that sets its current grade. Raises if that event is an E or has no known grade."""
    cur = {lid: ev[-1] for lid, ev in history(path).items()}
    bad = sorted(f"{lid} ({r['grade']})" for lid, r in cur.items() if r["grade"] not in GRADES)
    if bad:
        raise ValueError("links whose latest review is not a grade of the current record: " + ", ".join(bad))
    return cur
