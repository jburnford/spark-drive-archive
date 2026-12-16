#!/usr/bin/env python3
"""Step 3 of PLAN_v5, part 2, run once: carry the v4 links into v5.

- Attested v4 links keep their ids (E001 ...) and become curated/curated_v5_links.tsv, each on one v5 process
  (or, where curated_v5_link_assignments.tsv says so, on its trade only).
- Hypotheses and unread candidates leave the graph and become curated/curated_v5_reading_list.tsv.
- Each link gets the slice of its source's printing year:
    s1840  c. 1840-60 baseline   printed to 1869
    s1890  c. 1890               printed 1870-1899
    s1907  1907                  printed 1900 on (Cd. 6320 was printed in 1912)
- Cd. 6320 is a ProQuest text: quotes from it are cut to the 15-word span that names the material.
After this runs, the curated tables are the source of truth.
"""
import csv
import re
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUR = HERE.parent / "curated"


def read(p):
    return list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def write(p, fields, rows):
    with open(p, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def slice_of(year):
    y = int(year) if str(year).isdigit() else None
    if y is None:
        return ""
    return "s1840" if y <= 1869 else ("s1890" if y <= 1899 else "s1907")


def short_quote(quote, material, limit=15):
    words = quote.split()
    if len(words) <= limit:
        return quote, ""
    keys = {w for w in re.findall(r"[a-z]{4,}", material.lower())}
    best, best_score = 0, -1
    for i in range(0, len(words) - limit + 1):
        win = " ".join(words[i:i + limit]).lower()
        score = sum(1 for k in keys if k in win)
        if score > best_score:
            best, best_score = i, score
    span = " ".join(words[best:best + limit]).strip(" ,;.")
    span = span.replace('"', "")
    return span, f"quote cut from {len(words)} to {limit} words (Cd. 6320 is a ProQuest text: short quotes only)"


# Spans chosen by reading, where the material's own name is not in the quote.
SPAN = {"E087": "between soda compounds and soap, coal tar products and disinfectants, oils and paints"}


def year_of(e):
    """The printing year; for a multi-volume edition cited by its span (Edinburgh, 1830-1842), the span's end."""
    if e["source_year"].isdigit():
        return e["source_year"], ""
    m = re.search(r"\((?:[A-Z][a-z]+, )?(1[6-9]\d\d)[-–](\d{2}|1[6-9]\d\d)\)", e["source_citation"])
    if m:
        a, b = m.group(1), m.group(2)
        end = b if len(b) == 4 else a[:2] + b
        return end, f"slice from the edition's last year ({a}-{end})"
    return "", ""


DIRECTION = {"transforms": "input", "uses_as_auxiliary": "input", "yields": "output"}


def main():
    trades = read(CUR / "curated_v5_trades.tsv")
    procs = {p["process_id"]: p for p in read(CUR / "curated_v5_processes.tsv")}
    placed = defaultdict(set)
    for pl in read(CUR / "curated_v5_process_trades.tsv"):
        placed[pl["process_id"]].add(pl["trade_id"])
    v4trade = {}
    for t in trades:
        for v in re.split(r"[;,]\s*", t["v4_industry_id"]):
            if v.strip():
                v4trade[v.strip()] = t["trade_id"]
    v4to5 = defaultdict(set)
    for pid, p in procs.items():
        for v in p["v4_process_ids"].split(";"):
            if v:
                v4to5[v].add(pid)
    assigned = {r["edge_id"]: r for r in read(CUR / "curated_v5_link_assignments.tsv")}

    links, reading, problems = [], [], []
    for e in read(HERE / "inputs" / "industry_material_edges.tsv"):
        cands = sorted(v4to5.get(e["process_id"]) or ({e["process_id"]} if e["process_id"] in procs else set()))
        v4_trade = v4trade.get(e["industry_id"], "")
        if e["status"] != "attested":
            lead = e["quote"]
            if "6320" in e["source_citation"]:
                lead = short_quote(lead, e["material_label"])[0]
            reading.append({
                "reading_id": e["edge_id"], "v4_status": e["status"],
                "trade_id": v4_trade or (procs[cands[0]]["home_trade_id"] if len(cands) == 1 else ""),
                "process_candidates": ";".join(cands), "direction": DIRECTION[e["relation"]],
                "relation": e["relation"], "material_ids": e["material_ids"], "material_label": e["material_label"],
                "where_to_look": e["source_citation"], "lead": lead, "notes": e["notes"],
                "v4_process_id": e["process_id"]})
            continue
        note_extra = []
        if e["edge_id"] in assigned:
            a = assigned[e["edge_id"]]
            pid, basis = a["process_id"], a["basis"]
            tid = a["trade_id"] or v4_trade
        elif len(cands) == 1:
            pid, basis = cands[0], "v4 process carried over"
            tid = v4_trade if v4_trade in placed[pid] else procs[pid]["home_trade_id"]
        else:
            problems.append((e["edge_id"], cands))
            continue
        if not tid and not (pid and "to_place" in procs[pid]["census_status"]):
            problems.append((e["edge_id"], "no trade"))
            continue
        quote, cut = e["quote"], ""
        if "6320" in e["source_citation"]:
            quote, cut = short_quote(e["quote"], e["material_label"])
            if e["edge_id"] in SPAN:
                quote = SPAN[e["edge_id"]]
                assert quote in e["quote"]
        year, ybasis = year_of(e)
        if ybasis:
            note_extra.append(ybasis)
        if cut:
            note_extra.append(cut)
        links.append({
            "link_id": e["edge_id"], "process_id": pid, "trade_id": tid,
            "direction": DIRECTION[e["relation"]], "relation": e["relation"], "yield_kind": e["yield_kind"],
            "material_ids": e["material_ids"], "material_label": e["material_label"],
            "slice": slice_of(year), "source_year": year,
            "source_citation": e["source_citation"], "quote": quote, "evidence_kind": e["evidence_kind"],
            "quote_checked": e["quote_checked"], "place_scope": e["place_scope"], "year_scope": e["year_scope"],
            "mix_varies": e["mix_varies"], "placement_basis": basis,
            "notes": " ".join([e["notes"]] + note_extra).strip(), "v4_process_id": e["process_id"]})
    assert not problems, problems[:10]

    write(CUR / "curated_v5_links.tsv",
          ["link_id", "process_id", "trade_id", "direction", "relation", "yield_kind", "material_ids", "material_label",
           "slice", "source_year", "source_citation", "quote", "evidence_kind", "quote_checked", "place_scope",
           "year_scope", "mix_varies", "placement_basis", "notes", "v4_process_id"], links)
    write(CUR / "curated_v5_reading_list.tsv",
          ["reading_id", "v4_status", "trade_id", "process_candidates", "direction", "relation", "material_ids",
           "material_label", "where_to_look", "lead", "notes", "v4_process_id"], reading)
    # materials and their commodity crosswalk carry over unchanged (PLAN_v5: "All 403 materials, and the
    # material-to-CUST 4 crosswalk")
    import shutil
    shutil.copyfile(HERE / "inputs" / "curated_v4_materials.tsv", CUR / "curated_v5_materials.tsv")
    shutil.copyfile(HERE / "inputs" / "curated_v4_material_commodity_crosswalk.tsv",
                    CUR / "curated_v5_material_commodity_crosswalk.tsv")
    shutil.copyfile(HERE / "inputs" / "curated_v4_sectors.tsv", CUR / "curated_v5_sectors.tsv")
    by_slice = defaultdict(int)
    for l in links:
        by_slice[l["slice"]] += 1
    print(f"links {len(links)} ({dict(by_slice)}); trade-level {sum(1 for l in links if not l['process_id'])}; "
          f"reading list {len(reading)}; Cd. 6320 quotes cut {sum(1 for l in links if 'ProQuest' in l['notes'])}")


if __name__ == "__main__":
    main()
