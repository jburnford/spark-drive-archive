"""Split holdout_v1 among the student graders and build their packets.

usage: python3 -I industry_ontology/benchmark/assign_students.py --students "Expert,A,B,C" --expert "Expert" \
           --anchor DIR/round0_links.txt --out DIR

- Anchor links (the expert's first round) go to every other grader, so each can be scored against the expert. The
  expert is one of the graders: the anchor counts as the expert's first share, and the rest is balanced so everyone
  grades about the same number in all.
- The other held-out links go to one student each, except the double-scored ones, which go to two; the pairs are
  spread evenly over every pair of students.
- Links are dealt in order of source group, slice and stratum, so each student gets a similar mix.
Writes DIR/assignments.tsv (student, link_id, role) and one packet per student (make_packet.py, round "round1").
Seeded: rerunning with the same students and anchor gives the same split.
"""
import argparse
import csv
import itertools
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261218


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--students", required=True); ap.add_argument("--anchor"); ap.add_argument("--out", required=True)
    ap.add_argument("--no-packets", action="store_true"); ap.add_argument("--expert")
    a = ap.parse_args()
    names = [s.strip() for s in a.students.split(",") if s.strip()]
    if len(names) < 2 or len(set(names)) != len(names):
        sys.exit("give at least two distinct student names")
    H = list(csv.DictReader(open(HERE / "holdout_v1.tsv", encoding="utf-8"), delimiter="\t"))
    anchor = [x.strip() for x in open(a.anchor)] if a.anchor else []
    anchor = [x for x in anchor if x]
    held = {h["link_id"] for h in H}
    if set(anchor) - held:
        sys.exit("anchor links not in holdout_v1: " + ", ".join(sorted(set(anchor) - held)))
    rnd = random.Random(SEED)
    rest = [h for h in H if h["link_id"] not in set(anchor)]
    rest.sort(key=lambda h: (h["source_group"], h["slice"], h["stratum"], h["link_id"]))
    if a.expert and a.expert not in names:
        sys.exit("--expert must be one of --students")
    # the expert has graded the anchor already (round 0); everyone else grades it in round 1
    load = {s: 0 for s in names}
    rows = [(s, x, "anchor") for s in names if s != a.expert for x in anchor]
    pairs = list(itertools.combinations(names, 2)); rnd.shuffle(pairs)
    pc = itertools.cycle(pairs)
    for h in [h for h in rest if h["double_score"] == "yes"]:
        for s in next(pc):
            rows.append((s, h["link_id"], "double")); load[s] += 1
    singles = [h for h in rest if h["double_score"] != "yes"]
    for h in singles:                      # deal to the least loaded student, ties in a fixed shuffled order
        order = sorted(names, key=lambda s: (load[s], names.index(s)))
        rows.append((order[0], h["link_id"], "single")); load[order[0]] += 1
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    with open(out / "assignments.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n"); w.writerow(["student", "link_id", "role"]); w.writerows(rows)
    for s in names:
        mine = [r for r in rows if r[0] == s]
        done0 = len(anchor) if s == a.expert else 0
        print(f"{s}: {len(mine)} links in round 1{f' (plus {done0} in round 0)' if done0 else ''} ({sum(r[2] == 'anchor' for r in mine)} anchor, "
              f"{sum(r[2] == 'double' for r in mine)} double-scored, {sum(r[2] == 'single' for r in mine)} single)")
        if not a.no_packets:
            lst = out / f"round1_{s.lower().replace(' ', '_')}.txt"
            lst.write_text("\n".join(r[1] for r in mine) + "\n")
            subprocess.run([sys.executable, "-I", str(HERE / "make_packet.py"), "--grader", s, "--links", str(lst),
                            "--round", "round1", "--out", str(out)], check=True)
    covered = {r[1] for r in rows}
    print(f"{len(covered)} of {len(H)} held-out links assigned; {len(rows)} gradings in all")


if __name__ == "__main__":
    main()
