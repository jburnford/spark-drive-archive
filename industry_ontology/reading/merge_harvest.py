"""Merge OCR-checked reading-pass links into the curated tables (run once per harvest).

usage: python3 industry_ontology/reading/merge_harvest.py CHECKED.tsv TAG [BASIS]

CHECKED.tsv is check_quotes.py output. A link is merged when its quote was found, its ids are valid, all its materials
are already in curated_v5_materials.tsv, and it is not already linked (same process or trade, material, direction and
slice). Links that need a new material go to reading/<TAG>_new_materials.tsv for review; the rest that fail go to
reading/<TAG>_rejected.tsv with the reason. Reading-list leads attested by a merged link leave the reading list (kept in
reading/<TAG>_leads_attested.tsv).
"""
import csv, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
CUR = HERE / "curated"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))


def wr(p, cols, rows):
    with open(p, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader(); w.writerows(rows)


def slice_of(year):
    ys = re.findall(r"\d{4}", year)
    if not ys:
        return None
    y = int(ys[-1])
    return "s1840" if y <= 1869 else "s1890" if y <= 1899 else "s1907"


def main(checked, tag, basis="Claude readers"):
    rows = rd(checked)
    P = {p["process_id"] for p in rd(CUR / "curated_v5_processes.tsv")}
    T = {t["trade_id"] for t in rd(CUR / "curated_v5_trades.tsv")}
    M = {m["material_id"] for m in rd(CUR / "curated_v5_materials.tsv")}
    links_path = CUR / "curated_v5_links.tsv"
    cols = list(csv.DictReader(open(links_path, encoding="utf-8"), delimiter="\t").fieldnames)
    links = rd(links_path)
    have = {(l["process_id"] or l["trade_id"], m, l["direction"], l["slice"]) for l in links for m in l["material_ids"].split("; ")}
    wd = CUR / "curated_v5_withdrawn_links.tsv"   # withdrawn ids are never reused
    used = [l["link_id"] for l in links] + ([w["link_id"] for w in rd(wd)] if wd.exists() else [])
    n = 1 + max([int(i[1:]) for i in used if re.fullmatch(r"R\d+", i)] or [0])
    merged, newmat, rejected = [], [], []
    for r in rows:
        mids = [m.strip() for m in r["material_ids"].replace(",", ";").split(";") if m.strip()]
        why = []
        if r["keep"] != "yes":
            why.append("quote check: " + (r["check_note"] or "failed"))
        if r["process_id"] and r["process_id"] not in P:
            why.append("unknown process")
        if r["trade_id"] not in T:
            why.append("unknown trade")
        if (r["direction"] == "output") != (r["relation"] == "yields"):
            why.append("direction does not match relation")
        s = slice_of(r["source_year"])
        if s and s != r["slice"]:
            why.append(f"slice {r['slice']} but printed {r['source_year']}")
        if why:
            rejected.append({**r, "reason": "; ".join(why)}); continue
        if not mids or any(m not in M for m in mids):
            newmat.append(r); continue
        keys = [(r["process_id"] or r["trade_id"], m, r["direction"], r["slice"]) for m in mids]
        if all(k in have for k in keys):
            rejected.append({**r, "reason": "already linked in this slice"}); continue
        have.update(keys)
        notes = [r["notes"]] if r["notes"] else []
        if r["page_ok"] == "no":
            notes.append(f"Quote found on scan p. {r['hit_scan_page']}, not the scan page the reader gave ({r['scan_page']}).")
        if r["lead_id"]:
            notes.append(f"Attests reading-list lead {r['lead_id']}.")
        merged.append({"link_id": f"R{n:04d}", "process_id": r["process_id"], "trade_id": r["trade_id"],
                       "direction": r["direction"], "relation": r["relation"],
                       "yield_kind": r["yield_kind"],
                       "role_basis": "draft" if "role not stated in the passage" in r["notes"] else "",
                       "material_ids": "; ".join(mids), "material_label": r["material_label"], "slice": r["slice"],
                       "source_year": r["source_year"], "source_citation": r["source_citation"], "quote": r["quote"],
                       "evidence_kind": r["evidence_kind"], "quote_checked": f"ocr_exact_{tag}",
                       "place_scope": r["place_scope"], "year_scope": r.get("year_scope", ""), "practice": "", "mix_varies": "",
                       "placement_basis": f"reading pass {tag} ({basis}; quote matched in the OCR, reading not yet reviewed)",
                       "notes": " ".join(notes), "v4_process_id": ""})
        n += 1
    wr(links_path, cols, links + merged)
    rcols = list(rows[0].keys()) if rows else []
    sys.path.insert(0, str(HERE / "draft"))
    from resolve_labels import HELD_PREFIX
    pre = HELD_PREFIX.get(re.sub(r"_\d{8}$", "", tag))
    if not pre:
        sys.exit(f"no held-id letter for pass {tag!r}: add one to HELD_PREFIX in draft/resolve_labels.py")
    for i, r in enumerate(newmat):
        r["held_id"] = f"{pre}{i + 1:04d}"
    wr(HERE / "reading" / f"{tag}_new_materials.tsv", ["held_id"] + rcols, newmat)
    wr(HERE / "reading" / f"{tag}_rejected.tsv", rcols + ["reason"], rejected)
    # leads attested by a merged link leave the reading list
    attested = {re.search(r"lead (\S+)\.", m["notes"]).group(1) for m in merged if "Attests reading-list lead" in m["notes"]}
    rl_path = CUR / "curated_v5_reading_list.tsv"
    rcols2 = list(csv.DictReader(open(rl_path, encoding="utf-8"), delimiter="\t").fieldnames)
    rl = rd(rl_path)
    wr(HERE / "reading" / f"{tag}_leads_attested.tsv", rcols2, [x for x in rl if x["reading_id"] in attested])
    wr(rl_path, rcols2, [x for x in rl if x["reading_id"] not in attested])
    print(f"merged {len(merged)}; need a new material {len(newmat)}; rejected {len(rejected)}; leads attested {len(attested)}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
