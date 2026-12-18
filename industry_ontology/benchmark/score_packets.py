"""Score returned grading packets: each grader against the expert, double-scored pairs, and (later) the pipeline.

usage: python3 -I industry_ontology/benchmark/score_packets.py DIR --expert "NAME" [--pipeline GRADES.tsv] [--tsv OUT.tsv]

DIR holds the packets' key files (*.key.tsv) and the answers the graders sent back (*.answers.tsv).
- Per grader: items graded, grades, knowledge used beyond the passage, median seconds per item.
- Against the expert (the expert's round-0 links, which every student also grades): agreement, Cohen's kappa, and
  the items where they differ, with both reasons.
- Double-scored links: agreement and kappa between the two students.
- --pipeline (link_id, grade): the pipeline's grades against the consensus human grade, with B precision and recall
  on the probability sample weighted by 1 / selection probability (hard cases reported apart).
Undecided (?) and blank grades are left out of every comparison and counted.
"""
import argparse
import collections
import csv
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
GRADES = ["B", "C", "T", "U", "E"]
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def kappa(pairs):
    pairs = [(x, y) for x, y in pairs if x in GRADES and y in GRADES]
    n = len(pairs)
    if not n:
        return None, 0
    po = sum(x == y for x, y in pairs) / n
    cx = collections.Counter(x for x, _ in pairs); cy = collections.Counter(y for _, y in pairs)
    pe = sum(cx[g] * cy[g] for g in GRADES) / n / n
    return (po - pe) / (1 - pe) if pe < 1 else 1.0, n


def load(d):
    key = {}
    for f in Path(d).glob("*.key.tsv"):
        for r in rd(f):
            key[r["packet_id"], r["item"]] = r["link_id"]
    ans = []
    for f in Path(d).glob("*.answers.tsv"):
        for r in rd(f):
            lid = key.get((r["packet_id"], r["item"]))
            if lid is None:
                raise SystemExit(f"{f.name}: item {r['item']} of {r['packet_id']} has no key file")
            ans.append(r | {"link_id": lid, "grade": r["grade"].strip().upper()})
    return ans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir"); ap.add_argument("--expert", required=True); ap.add_argument("--pipeline"); ap.add_argument("--tsv")
    a = ap.parse_args()
    ans = load(a.dir)
    H = {h["link_id"]: h for h in rd(HERE / "holdout_v1.tsv")}
    by = collections.defaultdict(dict)                     # grader -> link -> answer (latest packet wins)
    for r in ans:
        by[r["grader"]][r["link_id"]] = r
    print("== graders")
    for g, m in sorted(by.items()):
        done = [r for r in m.values() if r["grade"] in GRADES]
        secs = [int(r["seconds"]) for r in done if r["seconds"].isdigit() and int(r["seconds"]) > 0]
        know = collections.Counter(r["knowledge"] or "not said" for r in done)
        print(f"{g}: {len(done)} graded, {sum(r['grade'] == '?' for r in m.values())} undecided, "
              f"{sum(not r['grade'] for r in m.values())} blank; grades {dict(collections.Counter(r['grade'] for r in done))}; "
              f"knowledge {dict(know)}; median {statistics.median(secs) if secs else '-'} s/item")
    ex = by.get(a.expert, {})
    if ex:
        print(f"\n== against the expert ({a.expert})")
        for g, m in sorted(by.items()):
            if g == a.expert:
                continue
            common = sorted(set(m) & set(ex))
            k, n = kappa([(ex[l]["grade"], m[l]["grade"]) for l in common])
            if not n:
                continue
            agree = sum(ex[l]["grade"] == m[l]["grade"] for l in common if ex[l]["grade"] in GRADES and m[l]["grade"] in GRADES)
            print(f"{g}: {agree}/{n} agree ({agree / n:.0%}), kappa {k:.2f}")
            for l in common:
                if ex[l]["grade"] in GRADES and m[l]["grade"] in GRADES and ex[l]["grade"] != m[l]["grade"]:
                    print(f"   {l} expert {ex[l]['grade']} / {g} {m[l]['grade']}: {m[l]['reason'][:120]}")
    print("\n== double-scored links (students)")
    pairs = []
    for l, h in H.items():
        if h["double_score"] != "yes":
            continue
        gs = [m[l]["grade"] for g, m in by.items() if g != a.expert and l in m]
        if len(gs) >= 2:
            pairs.append((gs[0], gs[1]))
    k, n = kappa(pairs)
    if n:
        print(f"{n} links scored twice: {sum(x == y for x, y in pairs if x in GRADES and y in GRADES)}/{n} agree, kappa {k:.2f}")
    else:
        print("none returned yet")
    if a.pipeline:
        pipe = {r["link_id"]: r["grade"].strip().upper() for r in rd(a.pipeline)}
        human = {}
        for l in H:                                      # consensus: expert if graded, else the students' majority
            if l in ex and ex[l]["grade"] in GRADES:
                human[l] = ex[l]["grade"]; continue
            gs = collections.Counter(m[l]["grade"] for g, m in by.items() if l in m and m[l]["grade"] in GRADES)
            if gs:
                top = gs.most_common()
                if len(top) == 1 or top[0][1] > top[1][1]:
                    human[l] = top[0][0]
        for part in ("probability", "hard"):
            ls = [l for l in human if l in pipe and H[l]["sample"] == part]
            w = {l: (1 / float(H[l]["selection_prob"]) if part == "probability" and H[l]["selection_prob"] else 1.0) for l in ls}
            pb = sum(w[l] for l in ls if pipe[l] == "B"); tb = sum(w[l] for l in ls if human[l] == "B")
            hit = sum(w[l] for l in ls if pipe[l] == "B" and human[l] == "B")
            agree = sum(w[l] for l in ls if pipe[l] == human[l]) / sum(w.values()) if ls else 0
            print(f"\n== pipeline vs humans, {part} ({len(ls)} links{', weighted' if part == 'probability' else ''}): "
                  f"agreement {agree:.0%}; B precision {hit / pb:.0%}; B recall {hit / tb:.0%}" if pb and tb else
                  f"\n== pipeline vs humans, {part}: {len(ls)} links, too few B to score")
    if a.tsv:
        cols = ["grader", "packet_id", "item", "link_id", "grade", "reason", "place", "time", "knowledge",
                "knowledge_note", "confidence", "seconds", "saved_at"]
        with open(a.tsv, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
            w.writeheader(); w.writerows(sorted(ans, key=lambda r: (r["grader"], r["link_id"])))


if __name__ == "__main__":
    main()
