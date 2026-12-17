"""Turn Qwen's raw answers into the input of check_quotes.py.

usage: python3 industry_ontology/reading/qwen/parse_raw.py SECTIONS.jsonl RUN_DIR OUT.json

RUN_DIR holds raw*.jsonl from run_extract.py. Each answer's links get their source (volume, year, citation, scan page)
from the passage they cite. Lead verdicts are written beside OUT as OUT_leads.tsv; sections with no usable answer are
listed in OUT_unanswered.txt.
"""
import json, re, sys
from pathlib import Path

CD = "cd6320_1912_final_report_census_of_production_1907"


def slice_of(y):
    return "s1840" if y <= 1869 else "s1890" if y <= 1899 else "s1907"


def answer(content):
    content = re.sub(r"<think>.*?</think>", "", content or "", flags=re.S)
    m = re.search(r"\{.*\}", content, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except ValueError:
        return None


def main(sections, run_dir, out):
    secs = {s["section_id"]: s for s in map(json.loads, open(sections, encoding="utf-8"))}
    raws = {}
    for f in sorted(Path(run_dir).glob("raw*.jsonl")):
        for line in open(f, encoding="utf-8"):
            try: r = json.loads(line)
            except ValueError: continue
            if "content" in r: raws[r["section_id"]] = r
    links, leads, unanswered, mains = [], [], [], []
    for sid, s in secs.items():
        a = answer(raws.get(sid, {}).get("content"))
        if a is None:
            unanswered.append(sid); continue
        meta = s["meta"]
        for l in a.get("links") or []:
            p = meta["passages"].get(l.get("passage", ""))
            if not p: continue
            yr = int(p["year"])
            cd = p["volume"] == CD
            cit = (f"Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), scan p. {p['scan']} [{CD}]"
                   if cd else f"{p['work']} (scan p. {p['scan']}) [{p['volume']}]")
            links.append({
                "process_id": "" if l.get("applies_to") == "trade" else meta["process_id"], "trade_id": meta["trade_id"],
                "direction": l.get("direction", ""), "relation": l.get("relation", ""),
                "yield_kind": "" if (l.get("yield_kind") or "") == "unranked" else (l.get("yield_kind") or ""),
                "material_ids": l.get("material_id") or "", "new_material_label": l.get("new_material_label") or "",
                "material_label": l.get("material_as_printed") or l.get("new_material_label") or "",
                "slice": slice_of(yr), "source_volume_id": p["volume"], "source_year": str(yr), "source_citation": cit,
                "printed_page": "", "scan_page": str(p["scan"] or ""), "quote": l.get("quote", ""),
                "evidence_kind": "census_return" if cd else (l.get("evidence_kind") or "works_practice"),
                "place_scope": l.get("work_place") or "", "lead_id": l.get("lead_id") or "",
                "year_scope": "; ".join(x for x in (l.get("time_sense") or "", l.get("practice_years") or "") if x),
                "notes": " ".join(x for x in (
                    f"Qwen first pass, section {sid}, passage {l.get('passage')}.",
                    "Output rank not stated in the passage." if l.get("yield_kind") == "unranked" else "",
                    f"Material origin as printed: {l['material_origin']}." if l.get("material_origin") else "") if x)})
        mf = a.get("main_found") or {}
        mains.append((sid, str(mf.get("input", "")), str(mf.get("output", ""))))
        for v in a.get("lead_verdicts") or []:
            leads.append((sid, v.get("lead_id", ""), v.get("verdict", ""), v.get("passage", ""), (v.get("quote") or "").replace("\t", " ")))
    json.dump([{"group": "qwen", "links": links}], open(out, "w", encoding="utf-8"), ensure_ascii=False)
    base = str(out).rsplit(".", 1)[0]
    with open(base + "_leads.tsv", "w", encoding="utf-8") as f:
        f.write("section_id\tlead_id\tverdict\tpassage\tquote\n")
        f.writelines("\t".join(x) + "\n" for x in leads)
    with open(base + "_main_found.tsv", "w", encoding="utf-8") as f:
        f.write("section_id\tmain_input\tmain_output\n"); f.writelines("\t".join(x) + "\n" for x in mains)
    Path(base + "_unanswered.txt").write_text("\n".join(unanswered) + "\n")
    print(f"{len(secs)} sections, {len(secs) - len(unanswered)} answered, {len(links)} links, {len(leads)} lead verdicts")


if __name__ == "__main__":
    main(*sys.argv[1:4])
