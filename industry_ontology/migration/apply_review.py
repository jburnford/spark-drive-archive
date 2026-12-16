#!/usr/bin/env python3
"""Step 2 of PLAN_v5, run once: apply the process-split review to the v5 drafts and write the curated v5 tables.

Order of authority for each draft row (trade + process):
  1. the user's verdict on the review page (inputs/review/user_verdicts_20261215.tsv);
  2. a materials-rule decision (inputs/review/decisions.tsv; rule agreed by the user 2026-12-15);
  3. the census-evidence readers' suggestion (out_A..D, second reader fable_out). Rows the readers did not mark
     for the user are accepted by default: the user answered the six questions marked for them and left the rest.
Then the eleven census industries missing from the drafts (inputs/review/gaps.json) are folded into existing processes
as census headings, or (paper staining) added as a process, as agreed with the user on 2026-12-15.

Writes, under industry_ontology/curated/:
  curated_v5_trades.tsv, curated_v5_processes.tsv, curated_v5_process_trades.tsv,
  curated_v5_census_headings.tsv, curated_v5_retired_ids.tsv
and migration/review_applied.tsv (one row per draft row: verdict, its basis, and what it did).
After this runs, the curated tables are the source of truth; edit them, not the drafts.
"""
import csv
import json
import re
from collections import OrderedDict, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN = HERE / "inputs"
RV = IN / "review"
CUR = HERE.parent / "curated"

DATE = "2026-12-15"
B_USER = f"user verdict on the review page, {DATE}"
B_RULE = f"materials rule (agreed by the user {DATE})"
B_READ = (f"census-evidence readers' suggestion, accepted by default ({DATE}: the user answered the questions "
          "marked for them and left the rest)")
B_GAP = f"census industry missing from the drafts; folded as agreed with the user, {DATE}"


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8"), delimiter="\t"))


def write(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fields, delimiter="\t", lineterminator="\n", extrasaction="raise")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


STOP = {"and", "the", "of", "for", "with", "other", "a", "an", "in", "including", "&"}


def slug(label):
    base = re.sub(r"\([^)]*\)", " ", label.lower())
    base = base.replace("'", "").replace("’", "")
    words = [w for w in re.findall(r"[a-z0-9]+", base) if w not in STOP]
    return "proc:" + "_".join(words[:6])


# ---------------------------------------------------------------- inputs
T = read(IN / "v5_trades_draft.tsv")
P = read(IN / "v5_processes_draft.tsv")
sectors = {s["section"]: s["sector_id"] for s in read(IN / "curated_v4_sectors.tsv")}
trade_by_label = {t["trade_label"]: t["trade_id"] for t in T}
trade_by_id = {t["trade_id"]: t for t in T}

# row keys exactly as the review page made them (v5_verdicts/make_data.py)
seen = set()
for p in P:
    tid = p["trade_id"] or "trade:outside_census"
    k = tid + "+" + p["process_id"]
    n = 2
    while k in seen:
        k = f"{tid}+{p['process_id']}+{n}"
        n += 1
    seen.add(k)
    p["k"] = k

first = {}
for g in "ABCD":
    for r in read(RV / f"out_{g}.tsv"):
        first[r["k"]] = r
second = {r["k"]: r for r in read(RV / "fable_out.tsv")}
decisions = {r["k"]: r for r in read(RV / "decisions.tsv")}
user = {r["k"]: r for r in read(RV / "user_verdicts_20261215.tsv") if r["kind"] == "process"}

# The user's verdicts answer the questions in decisions.tsv; "fold" on animal charcoal answers
# "its own process, or part of bone boiling?"; "move" on abrasive paper takes the readers' suggested trade.
USER_TARGET = {
    "trade:outside_census+proc:animal_charcoal": "proc:bone_boiling",
}


def verdict(p):
    k = p["k"]
    r, s, d, u = first.get(k), second.get(k), decisions.get(k), user.get(k)
    sg, tg, why = (r["suggest"], r["target"], r["reason"]) if r else ("keep", "", "no reader row")
    if s and s["suggest"] != sg:
        why += f" [second reader: {s['suggest']} {s['target']}]".rstrip()
    basis = B_READ
    if d and d["suggest"]:
        sg, tg, why, basis = d["suggest"], d["target"], d["rule"], B_RULE
    if u:
        v = u["verdict"]
        if v == "keep":
            tg = ""
        elif v == "fold":
            tg = USER_TARGET.get(k, tg)
        elif v in ("split", "move"):
            tg = tg or (d or {}).get("target", "")
        q = (d or {}).get("question", "")
        sg, why, basis = v, (f"Question: {q}" if q else why), B_USER
    return sg, tg, why, basis


# ---------------------------------------------------------------- headings from the readers
def parse_heading(cell):
    parts = [x.strip() for x in cell.split("|")]
    if len(parts) < 2 or parts[0].lower() == "none":
        return None
    return {"census": parts[0], "heading": parts[1], "order": parts[2] if len(parts) > 2 else "",
            "cite": parts[3] if len(parts) > 3 else "", "match": parts[4] if len(parts) > 4 else ""}


def headings_for(k):
    out = []
    for src, tab in (("reader", first), ("second reader", second)):
        r = tab.get(k)
        if not r:
            continue
        for c in ("census_1", "census_2", "census_3"):
            h = parse_heading(r.get(c, "") or "")
            if h and (h["census"], h["heading"]) not in {(x["census"], x["heading"]) for x in out}:
                h["source"] = f"{src} {DATE}"
                out.append(h)
    return out


# ---------------------------------------------------------------- apply
procs = OrderedDict()          # process_id -> row
placements = []                # trade_id, process_id, ...
headings = defaultdict(list)   # process_id -> heading rows
retired = []                   # old_id -> new ids
log = []

DEV_FIELDS = ("production_function", "function_basis", "historical_development", "development_basis")


def scope_status(scope):
    s = scope.strip()
    if s in ("historical", "overseas", "to_place"):
        return s
    if s == "overseas_or_historical":
        return "overseas;historical"
    return ""


def ensure_proc(pid, label, src, split_from=""):
    if pid not in procs:
        row = {"process_id": pid, "process_label": label, "census_status": scope_status(src["scope"]),
               "v4_process_ids": "", "split_from": split_from, "note": ""}
        for f in DEV_FIELDS:
            row[f] = src[f]
        procs[pid] = row
    return procs[pid]


def add_v4(pid, v4ids):
    have = [x for x in procs[pid]["v4_process_ids"].split(";") if x]
    for v in re.split(r"[;,]\s*", v4ids or ""):
        v = v.strip()
        if v and v not in have:
            have.append(v)
    procs[pid]["v4_process_ids"] = ";".join(have)


def place(trade_id, pid, src, kind, note=""):
    if not trade_id:
        return
    for pl in placements:
        if pl["trade_id"] == trade_id and pl["process_id"] == pid:
            if note:
                pl["note"] = (pl["note"] + " " + note).strip()
            return
    placements.append({"trade_id": trade_id, "process_id": pid, "placement": kind,
                       "printed_products": src["printed_products"], "printed_page": src["printed_page"],
                       "printed_basis": src["printed_basis"], "note": note or src["notes"]})


def placement_kind(p):
    return "merged_establishment" if p["scope"].startswith("merge") else "in"


def parse_split(tg):
    parts = []
    for part in [x.strip() for x in tg.split("|") if x.strip()]:
        m = re.match(r"^(.*?)\s*->\s*(proc:\w+)$", part)
        if m:
            parts.append((m.group(2), m.group(1), "existing"))
            continue
        m = re.match(r"^(proc:\w+)\s*(\(.*\))?$", part)
        if m:
            words = m.group(1)[5:].replace("_", " ")
            label = words[0].upper() + words[1:] + (" " + m.group(2) if m.group(2) else "")
            parts.append((m.group(1), label, "named"))
            continue
        parts.append((slug(part), part, "new"))
    return parts


def assign_headings(hs, children):
    """Give each heading to the split child whose label shares a word with it; otherwise to every child."""
    for h in hs:
        hw = set(re.findall(r"[a-z]{4,}", h["heading"].lower()))
        hits = [c for c in children if hw & set(re.findall(r"[a-z]{4,}", procs[c]["process_label"].lower()))]
        for c in (hits or children):
            h2 = dict(h, note=("matched to the process before it was split" if not hits else ""))
            headings[c].append(h2)


all_ids = {p["process_id"] for p in P}
for p in P:
    sg, tg, why, basis = verdict(p)
    pid, tid = p["process_id"], p["trade_id"]
    label = p["process_label"]
    did = ""
    if sg in ("keep", "rename", "move"):
        if not pid:
            did = "no process of its own; nothing placed"
        else:
            if sg == "rename":
                label = tg
            row = ensure_proc(pid, label, p)
            if sg == "rename":
                row["process_label"] = tg
            add_v4(pid, p["v4_process_ids"])
            if sg == "move":
                tid = trade_by_label[tg]
                row["census_status"] = ""
                did = f"placed in {tid}"
            place(tid, pid, p, placement_kind(p))
            headings[pid].extend(h for h in headings_for(p["k"]) if h not in headings[pid])
            did = did or ("renamed" if sg == "rename" else "kept")
    elif sg == "fold":
        target = tg.strip()
        assert target in all_ids, (p["k"], target)
        ensure_proc(target, next(x["process_label"] for x in P if x["process_id"] == target),
                    next(x for x in P if x["process_id"] == target))
        add_v4(target, p["v4_process_ids"])
        if p["scope"] != "to_place":
            place(tid, target, p, placement_kind(p), note=f"{pid or 'whole trade'} folded here")
        headings[target].extend(headings_for(p["k"]))
        if pid and pid != target:
            retired.append({"old_id": pid, "action": "fold", "new_ids": target, "basis": basis, "reason": why})
        did = f"folded into {target}"
    elif sg == "split":
        children = []
        for cid, clabel, how in parse_split(tg):
            if how == "existing":
                assert cid in all_ids, (p["k"], cid)
                src = next(x for x in P if x["process_id"] == cid)
                ensure_proc(cid, src["process_label"], src)
            else:
                ensure_proc(cid, clabel, p, split_from="" if cid == pid else pid)
            place(tid, cid, p, placement_kind(p), note=f"split from {pid}")
            children.append(cid)
        for c in children:
            if procs[c]["split_from"] == pid or c == pid:
                add_v4(c, p["v4_process_ids"])
        assign_headings(headings_for(p["k"]), children)
        if pid and pid not in children:
            retired.append({"old_id": pid, "action": "split", "new_ids": ";".join(children), "basis": basis,
                            "reason": why})
        did = "split into " + "; ".join(children)
    else:
        raise SystemExit(f"unknown verdict {sg} for {p['k']}")
    log.append({"k": p["k"], "verdict": sg, "target": tg, "basis": basis, "reason": why, "result": did})

# ---------------------------------------------------------------- retired ids placed by other rows
# A process folded or split in its own trade can still be placed by a merged establishment's row
# (railways -> engine and boiler building). Point those placements at what replaced it.
repl = {r["old_id"]: r["new_ids"].split(";") for r in retired}
fixed = []
for pl in placements:
    if pl["process_id"] in repl:
        for nid in repl[pl["process_id"]]:
            if not any(x["trade_id"] == pl["trade_id"] and x["process_id"] == nid for x in fixed):
                fixed.append(dict(pl, process_id=nid, note=(pl["note"] + f" (was {pl['process_id']})").strip()))
    else:
        fixed.append(pl)
placements[:] = fixed
for old, new in repl.items():
    if old in procs:
        for nid in new:
            add_v4(nid, procs[old]["v4_process_ids"])
        del procs[old]
    for nid in new:
        headings[nid].extend(h for h in headings.pop(old, []) if h not in headings[nid])

# ---------------------------------------------------------------- the eleven census industries (gaps.json)
GAP_FOLDS = {
    "gap:fulling": ["proc:woollen_weaving_milling"],
    "gap:spindle_making": ["proc:machinery_making"],
    "gap:burnishing": ["proc:silversmithing"],
    "gap:accoutrements": ["proc:pin_smallware_making"],
    "gap:embroidery": ["proc:hand_lace_making"],
    "gap:berlin_wool": ["proc:hand_lace_making"],
    "gap:textile_smallwares": ["proc:cotton_weaving", "proc:silk_weaving"],
    "gap:weighing_apparatus": ["proc:machinery_making"],
    "gap:coprolite_digging": ["proc:chalk_flint_sand_gravel"],
    "gap:chicory": ["proc:spice_grinding"],
    "gap:paper_staining": ["proc:paper_staining"],   # a process of its own in the Paper trade
}
for g in json.load(open(RV / "gaps.json")):
    targets = GAP_FOLDS[g["k"]]
    if g["k"] == "gap:paper_staining":
        procs["proc:paper_staining"] = {
            "process_id": "proc:paper_staining", "process_label": "Paper staining (wallpaper making)",
            "census_status": "", "v4_process_ids": "", "split_from": "",
            "production_function": "processing", "function_basis": "proposed; to check",
            "historical_development": "undetermined", "development_basis": "proposed; to check",
            "note": "Cd. 6320's paper trade prints 'Printed and Coated Papers (not Hangings)'; where the report "
                    "returns paper hangings is still to check."}
        placements.append({"trade_id": "trade:paper", "process_id": "proc:paper_staining", "placement": "in",
                           "printed_products": "", "printed_page": "", "printed_basis": "",
                           "note": "added from the census; no Cd. 6320 product line found yet"})
    m = re.match(r"(\d{4}) (E&W|GB|SCO|IRE) ?([\d.]*): (.*?) \((\d+) pp\.\)", g["e"])
    cz, area, order, head, npg = m.groups()
    for t in targets:
        assert t in procs, (g["k"], t)
        headings[t].append({"census": f"{cz}_{area.replace('&', '')}", "heading": head, "order": order,
                            "cite": "", "match": "part" if len(targets) > 1 else "narrower",
                            "source": f"census heading list, {g['e']}",
                            "note": g["l"] + ("; ended before 1907" if g["k"] == "gap:coprolite_digging" else "")})
    log.append({"k": g["k"], "verdict": "fold" if g["k"] != "gap:paper_staining" else "add", "target": ";".join(targets),
                "basis": B_GAP, "reason": g["e"], "result": "census heading attached to " + ";".join(targets)})

# ---------------------------------------------------------------- trades
trades = []
for t in T:
    est = t["establishment"]
    status = "outside_cop" if est == "outside_cop" else ("merged" if t["scope"] == "merge" else "in_cop")
    trades.append({"trade_id": t["trade_id"], "trade_label": t["trade_label"], "section": t["section"],
                   "sector_id": sectors[t["section"]], "report_page": t["report_page"], "establishment": est,
                   "census_status": status, "merge_into": t["merge_into"], "v4_industry_id": t["v4_industry_id"],
                   "source": t["source"]})

# home trade: the first trade the process is placed in as a trade of its own
home = {}
for pl in placements:
    if pl["placement"] == "in" and trade_by_id[pl["trade_id"]]["scope"] != "merge":
        home.setdefault(pl["process_id"], pl["trade_id"])
for pl in placements:   # a process only a merged body carries on (sewage manure, local authorities)
    if pl["placement"] == "in":
        home.setdefault(pl["process_id"], pl["trade_id"])
for pid, row in procs.items():
    row["home_trade_id"] = home.get(pid, "")

# processes no placement reaches (to_place) keep an empty home trade; anything else is an error
orphans = [pid for pid, r in procs.items() if not r["home_trade_id"] and "to_place" not in r["census_status"]
           and not any(pl["process_id"] == pid for pl in placements)]
assert not orphans, orphans

# dedupe headings per process
hrows = []
for pid, hs in headings.items():
    if pid not in procs:
        continue
    keyset = set()
    for h in hs:
        key = (h["census"], h["heading"])
        if key in keyset:
            continue
        keyset.add(key)
        hrows.append(dict(h, process_id=pid))

# ---------------------------------------------------------------- write
write(CUR / "curated_v5_trades.tsv",
      ["trade_id", "trade_label", "section", "sector_id", "report_page", "establishment", "census_status",
       "merge_into", "v4_industry_id", "source"], trades)
write(CUR / "curated_v5_processes.tsv",
      ["process_id", "process_label", "home_trade_id", "census_status", "production_function", "function_basis",
       "historical_development", "development_basis", "v4_process_ids", "split_from", "note"],
      sorted(procs.values(), key=lambda r: r["process_id"]))
write(CUR / "curated_v5_process_trades.tsv",
      ["trade_id", "process_id", "placement", "printed_products", "printed_page", "printed_basis", "note"],
      placements)
write(CUR / "curated_v5_census_headings.tsv",
      ["process_id", "census", "heading", "order", "cite", "match", "source", "note"], hrows)
write(CUR / "curated_v5_retired_ids.tsv", ["old_id", "action", "new_ids", "basis", "reason"], retired)
write(HERE / "review_applied.tsv", ["k", "verdict", "target", "basis", "reason", "result"], log)

print(f"trades {len(trades)}; processes {len(procs)}; placements {len(placements)}; "
      f"census headings {len(hrows)}; retired ids {len(retired)}; log rows {len(log)}")
