"""Draw and freeze the student benchmark holdout (Astra round three, 2026-12-17, "Student review and final evaluation").

    python3 industry_ontology/benchmark/make_holdout.py           # writes holdout_v1.tsv and holdout_v1.json once
    python3 industry_ontology/benchmark/make_holdout.py --check    # verify the frozen files; changes nothing

Design (Astra): about 300 links judged by students, two samples reported separately.
  - 200 probability-sampled links, stratified by source group (Britannica, Ure, Thorpe, Spons, Cd. 6320, ...) and
    slice. The unit drawn is a passage family; one link is then drawn from the family. Selection probabilities are
    written per link so that any population estimate can be weighted.
  - 100 hard cases by category: carried text, revised passages, formulas, census headings, several materials, place
    taken from context, estimates, failed or former practice.
  - 30 of each sample are marked for independent double scoring.
A passage family joins links that quote the same page of the same work, or whose quotes share most of their word
trigrams (the same text in another edition or title). Families holding a pilot link (the adjudicated regression set,
curated_v5_link_reviews.tsv) are excluded. Every link of a selected family is held out: no model grading, no Claude
review and no prompt example may use it until the students have scored it (held_out()).
Freezing: the files are written once, with the seed and the sha256 of curated_v5_links.tsv; rerunning refuses to
overwrite them. A later draw is holdout_v2, never an edit of v1.
"""
import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ONT = HERE.parent
LINKS = ONT / "curated" / "curated_v5_links.tsv"
REVIEWS = ONT / "curated" / "curated_v5_link_reviews.tsv"
OUT_TSV, OUT_JSON = HERE / "holdout_v1.tsv", HERE / "holdout_v1.json"
SEED, N_SAMPLE, N_HARD, N_DOUBLE = 20261218, 200, 100, 30
REVISED = {"E810", "E957", "E1140", "E1144", "E1145", "E1131", "E1142"}   # eb_carries_1842_1860.py: revised, not carried
HARD_QUOTA = [("carried text", 16), ("revised passage", 7), ("formula", 10), ("census heading", 15),
              ("several materials", 15), ("place from context", 14), ("estimate", 10), ("failed or former practice", 13)]
COLS = ["link_id", "sample", "stratum", "family_id", "family_links", "selection_prob", "hard_reason", "double_score",
        "process_id", "trade_id", "slice", "source_group"]
sys.path.insert(0, str(ONT))
from eligibility import CARRIED  # noqa: E402


def source_group(c):
    for pat, g in [(r"\[EB\.|Britannica", "Britannica"), (r"Ure", "Ure"), (r"Thorpe|thoruoft|b2171359|b3135508", "Thorpe"),
                   (r"Spons|b2178057", "Spons"), (r"6320", "Cd. 6320"), (r"Simmonds", "Simmonds"),
                   (r"Directory", "directory"), (r"Hurst|Muspratt|Lock|Richardson|Cooley|McCulloch", "other manual")]:
        if re.search(pat, c):
            return g
    return "other"


def page_key(c):
    work = (re.search(r"\[([^\]]+)\]", c) or re.search(r"^([^,(]+)", c)).group(1).strip()
    m = re.search(r"(?:scan p\.|scan|NLS image|OCR page marker|p\.|row)\s*([\w.]+)", c)
    return f"{work}|{m.group(1)}" if m else None     # no page: joined to others only by its words


def trigrams(q):
    w = re.findall(r"[a-z]+", re.sub(r"<[^>]+>", " ", q.lower()))
    return {tuple(w[i:i + 3]) for i in range(len(w) - 2)}


def families(links):
    parent = {l["link_id"]: l["link_id"] for l in links}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    def join(a, b):
        parent[find(a)] = find(b)
    by_page = defaultdict(list)
    for l in links:
        k = page_key(l["source_citation"])
        if k:
            by_page[k].append(l["link_id"])
    for ids in by_page.values():
        for x in ids[1:]:
            join(ids[0], x)
    tg = {l["link_id"]: trigrams(l["quote"]) for l in links}
    index = defaultdict(set)
    for k, t in tg.items():
        for x in t:
            index[x].add(k)
    for k, t in tg.items():
        if len(t) < 4:
            continue
        cand = Counter(o for x in t for o in index[x] if o != k)
        for o, n in cand.items():
            if n / min(len(t), len(tg[o]) or 1) >= 0.6:     # most of the shorter quote's trigrams
                join(k, o)
    fam = defaultdict(list)
    for l in links:
        fam[find(l["link_id"])].append(l["link_id"])
    return {lid: sorted(ids)[0] for ids in fam.values() for lid in ids}, {sorted(ids)[0]: ids for ids in fam.values()}


def hard_reasons(l):
    q, r = l["quote"], []
    if l["year_scope"].startswith(CARRIED):
        r.append("carried text")
    if l["link_id"] in REVISED:
        r.append("revised passage")
    if re.search(r"\b[A-Z][a-z]?\d*(?:[A-Z][a-z]?\d*)+\b|=", q) and re.search(r"\d", q):
        r.append("formula")
    if l["evidence_kind"] == "census_return":
        r.append("census heading")
    if ";" in l["material_ids"]:
        r.append("several materials")
    pl = l["place_scope"]
    if pl and pl.lower() not in ("not placed",) and not any(w.lower() in q.lower()
                                                           for w in re.findall(r"[A-Z][a-z]{3,}", pl)):
        r.append("place from context")
    if re.search(r"\b(estimated|about|probably|nearly|approximately|some)\b[^.]{0,40}\d", q, re.I):
        r.append("estimate")
    if l["practice"] in ("failed", "former"):
        r.append("failed or former practice")
    return r


def draw(links, pilot):
    fam_of, fam = families(links)
    banned = {fam_of[x] for x in pilot if x in fam_of}
    L = {l["link_id"]: l for l in links}
    rng = random.Random(SEED)
    open_fams = sorted(f for f in fam if f not in banned)
    # --- probability sample: families stratified by (source group, slice) of their first link -------------------
    cell = defaultdict(list)
    for f in open_fams:
        l = L[f]; cell[(source_group(l["source_citation"]), l["slice"])].append(f)
    total = sum(len(v) for v in cell.values())
    alloc = {k: max(1, round(N_SAMPLE * len(v) / total)) for k, v in cell.items()}
    while sum(alloc.values()) > N_SAMPLE:      # trim the largest cells to the target
        alloc[max(alloc, key=lambda k: alloc[k] - N_SAMPLE * len(cell[k]) / total)] -= 1
    while sum(alloc.values()) < N_SAMPLE:
        alloc[max(alloc, key=lambda k: N_SAMPLE * len(cell[k]) / total - alloc[k])] += 1
    rows, used = [], set()
    for k in sorted(cell):
        for f in rng.sample(sorted(cell[k]), min(alloc[k], len(cell[k]))):
            lid = rng.choice(sorted(fam[f]))
            p = alloc[k] / len(cell[k]) / len(fam[f])
            rows.append({"link_id": lid, "sample": "probability", "stratum": f"{k[0]} | {k[1]}", "family_id": f,
                         "family_links": len(fam[f]), "selection_prob": f"{p:.6f}", "hard_reason": ""})
            used.add(f)
    # --- hard cases: by category, from families not already drawn ---------------------------------------------------
    by_reason = defaultdict(list)
    for f in open_fams:
        for lid in sorted(fam[f]):
            for r in hard_reasons(L[lid]):
                by_reason[r].append((f, lid))
    hard, pools = [], {}
    for reason, _ in HARD_QUOTA:
        pools[reason] = list(by_reason[reason]); rng.shuffle(pools[reason])
    def take(reason):
        while pools[reason]:
            f, lid = pools[reason].pop()
            if f not in used:
                hard.append({"link_id": lid, "sample": "hard", "stratum": reason, "family_id": f,
                             "family_links": len(fam[f]), "selection_prob": "",
                             "hard_reason": "; ".join(hard_reasons(L[lid]))})
                used.add(f)
                return True
        return False
    for reason, quota in HARD_QUOTA:            # each category up to its quota
        for _ in range(quota):
            if not take(reason):
                break
    while len(hard) < N_HARD and any(pools.values()):   # small categories fall short: fill round robin
        for reason, _ in HARD_QUOTA:
            if len(hard) < N_HARD:
                take(reason)
    rows += hard
    for grp in ("probability", "hard"):
        ids = [r["link_id"] for r in rows if r["sample"] == grp]
        dbl = set(rng.sample(ids, min(N_DOUBLE, len(ids))))
        for r in rows:
            if r["sample"] == grp:
                r["double_score"] = "yes" if r["link_id"] in dbl else ""
    for r in rows:
        l = L[r["link_id"]]
        r.update(process_id=l["process_id"], trade_id=l["trade_id"], slice=l["slice"],
                 source_group=source_group(l["source_citation"]))
    held = sorted({lid for f in used for lid in fam[f]})
    return rows, held, {"families": len(fam), "families_excluded_pilot": len(banned), "families_open": len(open_fams),
                        "cells": {f"{k[0]} | {k[1]}": [len(v), alloc[k]] for k, v in sorted(cell.items())},
                        "hard_available": {r: len(v) for r, v in by_reason.items()}}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def held_out():
    """Link ids no model or reviewer may grade, or use as an example, until the students have scored them."""
    return set(json.load(open(OUT_JSON, encoding="utf-8"))["held_out_links"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        m = json.load(open(OUT_JSON, encoding="utf-8"))
        ok = sha(OUT_TSV) == m["holdout_sha256"]
        print("holdout_v1 frozen and unchanged" if ok else "holdout_v1.tsv differs from its manifest")
        sys.exit(0 if ok else 1)
    if OUT_TSV.exists() or OUT_JSON.exists():
        sys.exit("holdout_v1 is frozen; draw holdout_v2 instead of redrawing v1")
    links = list(csv.DictReader(open(LINKS, encoding="utf-8"), delimiter="\t"))
    pilot = {r["link_id"] for r in csv.DictReader(open(REVIEWS, encoding="utf-8"), delimiter="\t")}
    rows, held, stats = draw(links, pilot)
    with open(OUT_TSV, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    manifest = {"version": "holdout_v1", "frozen_on": date.today().isoformat(), "seed": SEED,
                "links_sha256_at_freeze": sha(LINKS), "holdout_sha256": sha(OUT_TSV),
                "probability_sample": sum(r["sample"] == "probability" for r in rows),
                "hard_cases": sum(r["sample"] == "hard" for r in rows),
                "double_scored": sum(r["double_score"] == "yes" for r in rows),
                "held_out_links": held, **stats}
    json.dump(manifest, open(OUT_JSON, "w", encoding="utf-8"), indent=1)
    print(f"holdout_v1: {manifest['probability_sample']} sampled + {manifest['hard_cases']} hard, "
          f"{manifest['double_scored']} double; {len(held)} links held out in {len({r['family_id'] for r in rows})} "
          f"families; {stats['families']} families ({stats['families_excluded_pilot']} with pilot links excluded)")


if __name__ == "__main__":
    main()
