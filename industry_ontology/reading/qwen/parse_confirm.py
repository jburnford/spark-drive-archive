"""Turn Qwen's confirmation answers into verdicts and into the input of check_quotes.py.

usage: python3 industry_ontology/reading/qwen/parse_confirm.py SECTIONS.jsonl RUN_DIR OUT.json

Writes OUT.json (confirmed proposals and additions, as links for check_quotes.py), OUT_verdicts.tsv (one row per
proposal and slice: confirmed / contradicted / not_in_passages / unanswered, or a confirmation downgraded:
foreign_use, former_use, proposed_use, form_not_in_quote, confirmed_without_source) and OUT_unanswered.txt.
"""
import json, re, sys
from pathlib import Path
from parse_raw import answer, CD, slice_of

ROLE = {"in": ("input", "transforms", ""), "aux": ("input", "uses_as_auxiliary", ""), "out": ("output", "yields", "main"), "by": ("output", "yields", "by_product")}


def source(meta, pid):
    p = meta["passages"].get(pid or "")
    if not p: return None
    yr = int(p["year"]); cd = p["volume"] == CD
    cit = (f"Final Report on the First Census of Production of the United Kingdom (1907), Cd. 6320 (1912), scan p. {p['scan']} [{CD}]"
           if cd else f"{p['work']} (scan p. {p['scan']}) [{p['volume']}]")
    return {"slice": slice_of(yr), "source_volume_id": p["volume"], "source_year": str(yr), "source_citation": cit,
            "printed_page": "", "scan_page": str(p["scan"] or ""), "cd": cd}


def norm(x):
    return re.sub(r"[^a-z0-9]+", " ", (x or "").lower()).strip()


def downgrade(v):
    """Rules 3 and 4 of the prompt, enforced: former, proposed and foreign uses do not confirm."""
    if v.get("foreign"): return "foreign_use"
    if v.get("time_sense") in ("former", "proposed"): return v["time_sense"] + "_use"
    pr = norm(v.get("material_as_printed"))
    if pr and pr not in norm(v.get("quote")): return "form_not_in_quote"
    return ""


def link(meta, sid, v, src, direction, relation, yk, mid, newlab, printed, how):
    trade_level = v.get("applies_to") == "trade" and not meta.get("single_process_trade")
    return {"process_id": "" if trade_level else meta["process_id"], "trade_id": meta["trade_id"],
            "direction": direction, "relation": relation, "yield_kind": yk, "material_ids": mid, "new_material_label": newlab,
            "material_label": printed or newlab, "quote": v.get("quote", ""),
            "evidence_kind": "census_return" if src["cd"] else ("foreign_practice" if v.get("foreign") else "works_practice"),
            "place_scope": v.get("work_place") or "", "lead_id": "",
            "year_scope": "; ".join(x for x in (v.get("time_sense") or "", v.get("practice_years") or "") if x),
            "notes": " ".join(x for x in (f"Qwen confirmation pass, section {sid}, passage {v.get('passage')}, {how}.",
                                          f"Material origin as printed: {v['material_origin']}." if v.get("material_origin") else "") if x),
            **{k: src[k] for k in ("slice", "source_volume_id", "source_year", "source_citation", "printed_page", "scan_page")}}


def main(sections, run_dir, out):
    secs = {s["section_id"]: s for s in map(json.loads, open(sections, encoding="utf-8"))}
    raws = {}
    for f in sorted(Path(run_dir).glob("raw*.jsonl")):
        for line in open(f, encoding="utf-8"):
            try: r = json.loads(line)
            except ValueError: continue
            if "content" in r: raws[r["section_id"]] = r
    links, rows, unanswered = [], [], []
    for sid, s in secs.items():
        meta = s["meta"]; a = answer(raws.get(sid, {}).get("content"))
        if a is None:
            unanswered.append(sid)
            rows += [(sid, q, p["role"], p["material_id"], p["label"], "unanswered", "", "", "", "", p.get("in_packet", "")) for q, p in meta["proposals"].items()]
            continue
        got = {v.get("q"): v for v in a.get("verdicts") or []}
        for q, p in meta["proposals"].items():
            v = got.get(q) or {"verdict": "no_verdict"}
            src = source(meta, v.get("passage"))
            verdict = v.get("verdict", "")
            if verdict == "confirmed":
                if not (src and v.get("quote")): verdict = "confirmed_without_source"
                else: verdict = downgrade(v) or verdict
            stated = v.get("role_found") in ROLE
            role = v["role_found"] if stated else p["role"]
            rows.append((sid, q, p["role"], p["material_id"], p["label"], verdict, (role if stated else "not_stated") if verdict == "confirmed" else "",
                         v.get("passage", ""), (v.get("quote") or "").replace("\t", " ").replace("\n", " "), v.get("time_sense", ""),
                         p.get("in_packet", "")))
            if verdict == "confirmed":
                d, rel, yk = ROLE[role]
                if not stated: yk = ""
                links.append(link(meta, sid, v, src, d, rel, yk, p["material_id"], "" if p["material_id"] else p["label"],
                                  v.get("material_as_printed", ""), f"confirms draft {q} ({p['role']} {p['label']})"
                                  + ("; role not stated in the passage, direction from the draft" if not stated else "" if role == p["role"] else f"; role found {role}")))
        for v in a.get("additions") or []:
            src = source(meta, v.get("passage"))
            if not src or not v.get("quote") or downgrade(v): continue
            yk = "" if (v.get("yield_kind") or "") == "unranked" else (v.get("yield_kind") or "")
            links.append(link(meta, sid, v, src, v.get("direction", ""), v.get("relation", ""), yk, v.get("material_id") or "",
                              v.get("new_material_label") or "", v.get("material_as_printed", ""), "addition (not in the draft)"))
    json.dump([{"group": "qwen_confirm", "links": links}], open(out, "w", encoding="utf-8"), ensure_ascii=False)
    base = str(out).rsplit(".", 1)[0]
    with open(base + "_verdicts.tsv", "w", encoding="utf-8") as f:
        f.write("section_id\tq\trole\tmaterial_id\tlabel\tverdict\trole_found\tpassage\tquote\ttime_sense\tin_packet\n")
        f.writelines("\t".join(map(str, x)) + "\n" for x in rows)
    Path(base + "_unanswered.txt").write_text("\n".join(unanswered) + "\n")
    from collections import Counter
    print(f"{len(secs)} sections, {len(secs) - len(unanswered)} answered; verdicts {dict(Counter(r[5] for r in rows))}; {len(links)} links")


if __name__ == "__main__":
    main(*sys.argv[1:4])
