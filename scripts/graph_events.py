"""Slice 3 of the working graph: The Economist's events, in two tiers that are never mixed.

  Event  {id: event:NN-n}  one thing that happened to a commodity, trade or place, drafted from the passage by one reader and tested against
                           it by another (review_status checked_two_readers; both read the OCR text, not the page image)
  Lead   {id: lead:...}    the same kind of record written by a local model (Qwen) and read by nobody (review_status qwen_lead_unread).
                           A lead says where to look. Leads with a `set_aside` reason (market talk, forecasts) stay in the table and are not loaded. It is not evidence: read its page before using it, and never count leads as events.

  (Event)-[:ABOUT {side, relation, as_stated}]->(Commodity|Substance)      side: good | older | newer; relation: names | made_of ("cotton goods")
  (Event)-[:AT_PLACE {role, relation, as_stated}]->(Place)                 role: source | market | works | route | place
  (Event)-[:BEARS_ON {relation}]->(Change)                                 supports | earlier_sign | later_sign | elsewhere
  (Event)-[:IN]->(Source)
  (Lead)-[:LEAD_ABOUT]->, (Lead)-[:LEAD_AT]->, (Lead)-[:LEAD_IN]->         the same, under their own names, so that no query on events, claims
                                                                           or flows picks up a lead without asking for one
Tables: layer2_llm/economist/economist_events*.tsv and economist_leads*.tsv.gz (scripts/build_economist_events.py).
"""
import csv, gzip, re
from collections import Counter

R3 = [":START_ID", ":END_ID", ":TYPE"]
FIELDS = "type relation good older newer where when extent cause span status certainty said_by summary quote review_status".split()


def rd(p):
    with (gzip.open if p.suffix == ".gz" else open)(p, "rt", encoding="utf-8", newline="") as h:
        return list(csv.DictReader((l for l in h if not l.startswith("#")), delimiter="\t"))


def add(W, root, known, changes, place):
    """`known`: ids of the Commodity and Substance nodes; `changes`: ids of the Change nodes; `place` registers a place node."""
    eco, st = root / "layer2_llm" / "economist", Counter()
    for tier, lab, ext, about, at, in_ in (("events", "Event", ".tsv", "ABOUT", "AT_PLACE", "IN"), ("leads", "Lead", ".tsv.gz", "LEAD_ABOUT", "LEAD_AT", "LEAD_IN")):
        if not (eco / f"economist_{tier}{ext}").exists():
            continue
        node, extra = lab.lower(), ["doubts"] if tier == "leads" else []
        ids = set()
        aside = set()
        for r in rd(eco / f"economist_{tier}{ext}"):
            if r.get("set_aside"): aside.add(r["id"]); st["leads_set_aside_not_loaded"] += 1; continue
            ids.add(r["id"])
            W.write(node, ["id:ID", "issue_date", "issue_year:int", "volume_id", "scan_page:int", "page_url"] + FIELDS + extra + [":LABEL"],
                    [r["id"], r["issue_date"], r["issue_date"][-4:], r["volume_id"], r["scan_page"], f"https://archive.org/details/{re.sub(r'^[0-9]{4}_', '', r['volume_id'])}/page/n{r['scan_page']}"]
                    + [r[k] for k in FIELDS + extra] + [lab])
            W.write(f"rel_{node}_in", R3, [r["id"], "src:economist", in_]); st[tier] += 1
        for r in rd(eco / f"economist_{tier}_goods{ext}"):
            if r["id"] in aside: continue
            assert r["id"] in ids
            if r["concept_id"] not in known: st[f"{tier}_goods_not_in_graph"] += 1; continue
            W.write(f"rel_{node}_about", R3 + ["side", "relation", "as_stated"], [r["id"], r["concept_id"], about, r["side"], r["relation"], r["form"]]); st[f"{tier}_goods"] += 1
        for r in rd(eco / f"economist_{tier}_places{ext}"):
            if r["id"] in aside: continue
            assert r["id"] in ids
            place(r["place_id"], r["place_label"], r["lat"], r["lon"], r["place_id"] if r["place_id"].startswith("Q") else "")
            W.write(f"rel_{node}_place", R3 + ["role", "relation", "as_stated"], [r["id"], r["place_id"], at, r["role"], r["relation"], r["as_stated"]]); st[f"{tier}_places"] += 1
        if tier == "events":
            for r in rd(eco / "curated_economist_event_changes.tsv"):
                assert r["event_id"] in ids and r["change_id"] in changes, r
                W.write("rel_event_change", R3 + ["relation", "rationale"], [r["event_id"], r["change_id"], "BEARS_ON", r["relation"], r["rationale"]]); st["events_on_a_change"] += 1
    return st
