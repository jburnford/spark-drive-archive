"""Compare a model's grades with the current review grades: confusion matrix, B precision and recall, disagreements.

usage: python3 -I industry_ontology/reading/qwen/grade/compare_grades.py RAW.jsonl [--tsv OUT.tsv]
RAW.jsonl is run_extract.py's output (one answer per link). The gold grade is reviews.current()'s (E never: it is an
action; a corrected link carries the grade given after the correction).
"""
import argparse
import collections
import csv
import json
import re
import sys
from pathlib import Path

ONT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ONT))
import reviews as review_log  # noqa: E402

GRADES = "BCTUE"


def answer(content):
    m = re.search(r"\{.*\}", content or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    g = str(d.get("grade", "")).strip().upper()[:1]
    return (g if g in GRADES else "?"), d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("raw"); ap.add_argument("--tsv")
    a = ap.parse_args()
    cur = review_log.current()
    rows, cm = [], collections.Counter()
    for line in open(a.raw, encoding="utf-8"):
        r = json.loads(line)
        if "content" not in r:
            continue
        g, d = answer(r["content"])
        gold = cur[r["section_id"]]["grade"]
        cm[gold, g] += 1
        rows.append({"link_id": r["section_id"], "gold": gold, "model": g, "reason": d.get("reason", ""),
                     "place": d.get("place") or "", "time": d.get("time") or "",
                     "gold_finding": cur[r["section_id"]].get("finding", "")})
    n = sum(cm.values())
    cols = [c for c in GRADES + "?" if any(cm[x, c] for x in GRADES)]
    print(f"{n} links; rows = current grade, columns = model grade")
    print("     " + "".join(f"{c:>5}" for c in cols) + "  total")
    for x in GRADES:
        if any(cm[x, c] for c in cols):
            print(f"{x:>4} " + "".join(f"{cm[x, c]:>5}" for c in cols) + f"{sum(cm[x, c] for c in cols):>7}")
    agree = sum(cm[x, x] for x in GRADES)
    print(f"agreement {agree}/{n} = {agree / n:.0%}")
    pb = sum(cm[x, "B"] for x in GRADES); tb = sum(cm["B", c] for c in cols)
    if pb:
        print(f"B precision {cm['B', 'B']}/{pb} = {cm['B', 'B'] / pb:.0%}; B recall {cm['B', 'B']}/{tb} = {cm['B', 'B'] / tb:.0%}")
    if a.tsv:
        with open(a.tsv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter="\t")
            w.writeheader()
            w.writerows(sorted(rows, key=lambda r: (r["gold"] == r["model"], r["gold"], r["model"], r["link_id"])))


if __name__ == "__main__":
    main()
