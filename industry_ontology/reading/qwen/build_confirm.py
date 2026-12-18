"""Build Qwen confirmation packets from the knowledge-first draft (draft/proposed_matched.tsv).

usage: python3 industry_ontology/reading/qwen/build_confirm.py OUT.jsonl [--only proc:a,proc:b] [--max-chars 34000]

One section per process and slice that still has unconfirmed proposals.
- Documents: the slice's volumes page by page, and in s1840 the Britannica articles cut into page-sized pieces.
- A material is present in a text when every word of one of its names (the label split at commas and "and", or a
  period synonym from SYN) occurs as a whole word. Matching is by whole word, plural allowed.
- Documents are ranked by the process search score (process_terms.tsv) plus a bonus for each distinct proposed
  material present. From each document the windows holding the most distinct proposed materials are kept (not the
  document's opening).
- Every proposal whose material appears in some process document gets at least one passage that names it; each
  question records whether its material is in the packet at all (meta.proposals[q].in_packet).
- In s1907 the trade's own Cd. 6320 pages come first: its report text and its output and materials tables (cd_pages.py).
- The header gives the process's scope: its sibling processes (passages about them do not count), or that the trade
  has this process only (so Census lines about the trade count for it). Drafted notes are not shown.
"""
import argparse, json, re
from collections import defaultdict
from build_sections import HERE, ONT, VOLS, CD, Index, pages, eb_articles, rd, words
from cd_pages import trade_pages

SL = {"4": "s1840", "9": "s1890", "7": "s1907"}
ROLE = {"in": ("input", "transforms"), "aux": ("input", "uses_as_auxiliary"), "out": ("output", "yields, main"), "by": ("output", "yields, by_product")}
GENERIC = set("raw refined sawn hewn undressed dressed home grown imported crude pieces goods kind stated sorts british foreign "
              "fresh dried waste ground cut wrought made unmanufactured manufactured fine common best other various".split())
BOILER = set("compounds except than made including incl other kinds sorts articles goods parts".split())
# period synonyms: the same goods under other names, mostly the later chemical names Thorpe 1912 prints
SYN = {
    "muriatic_acid": ["hydrochloric acid", "spirit of salt"], "sulphuric_acid": ["oil of vitriol", "vitriol"],
    "bichromate_of_potash": ["potassium dichromate", "bichromate"], "caoutchouc": ["india rubber", "india-rubber", "rubber"],
    "spelter": ["zinc"], "prussiate_of_potash": ["ferrocyanide", "yellow prussiate"], "soda_ash": ["sodium carbonate", "carbonate of soda"],
    "caustic_soda": ["sodium hydroxide", "hydrate of soda"], "sal_ammoniac": ["ammonium chloride", "muriate of ammonia"],
    "saltpetre": ["nitre", "potassium nitrate", "nitrate of potash"], "nitrate_of_soda": ["sodium nitrate", "chili saltpetre", "cubic nitre"],
    "brimstone": ["sulphur"], "pearl_and_pot_ashes": ["potash", "pearl ashes", "potassium carbonate"], "white_lead": ["carbonate of lead", "ceruse"],
    "litharge": ["lead oxide", "protoxide of lead"], "minium": ["red lead"], "blue_vitriol": ["copper sulphate", "sulphate of copper"],
    "copperas": ["green vitriol", "ferrous sulphate", "sulphate of iron"], "sugar_of_lead": ["lead acetate", "acetate of lead"],
    "chlorate_of_potash": ["potassium chlorate"], "glycerine": ["glycerol", "glycerin"], "alizarine": ["alizarin"],
    "coal_tar_dyes": ["aniline dyes", "aniline colours", "coal-tar colours"], "quicksilver": ["mercury"], "plumbago": ["graphite", "black lead", "blacklead"],
    "bleaching_powder": ["chloride of lime"], "salt_cake": ["sodium sulphate", "sulphate of soda"], "lime": ["quicklime", "slaked lime"],
    "pig_iron": ["cast iron", "pig-iron"], "steel_ingots": ["steel ingots", "ingots"], "raw_sugar": ["raw sugar", "cane sugar", "muscovado"],
    "refined_sugar": ["sugar"], "cotton_raw": ["raw cotton", "cotton wool"], "tanning_bark": ["oak bark"], "creosote": ["creosote oil"],
    "carbolic_acid": ["phenol"], "nitric_acid": ["aqua fortis"], "acetic_acid": ["pyroligneous acid"], "naphtha": ["solvent naphtha"],
    "stale_urine": ["urine", "lant"], "wood_charcoal": ["charcoal"], "animal_charcoal": ["bone black", "char"], "coal_gas": ["gas"],
}


def wre(t):
    return r"\b" + re.escape(t).replace(r"\ ", r"[\s\-]+") + r"(?:e?s)?\b"


def names(label, mid):
    """Alternative names of a material, each a list of the words that must all be present."""
    lab = re.sub(r"\(.*?\)", " ", label.lower())
    items = [x.strip() for x in re.split(r",|\band\b|;|/", lab) if x.strip()]
    out = []
    for it in items + SYN.get(mid, []):
        ws = [w.strip("'-") for w in re.findall(r"[a-z][a-z'\-]+", it)]
        ws = [w for w in ws if len(w) > 2 and w not in GENERIC and w not in ("the", "for", "with", "from")]
        if ws: out.append(ws)
    return out or [[w] for w in words(label)[:1]]


def present(low, nm):
    """Positions in low where some name of the material is present (all its words within 160 characters)."""
    pos = []
    for ws in nm:
        first = [m.start() for m in re.finditer(wre(ws[0]), low)]
        if len(ws) == 1: pos += first; continue
        rest = [re.compile(wre(w)) for w in ws[1:]]
        for p in first:
            seg = low[max(0, p - 160): p + 160]
            if all(r.search(seg) for r in rest): pos.append(p)
    return pos


def best_windows(text, mpos, ppos, half=650, cap=5000):
    """Windows centred on material hits, ranked by distinct materials inside (plus one if a process term is near)."""
    scored = []
    for c in {p for ps in mpos.values() for p in ps}:
        a, b = max(0, c - half), min(len(text), c + half)
        ms = {q for q, ps in mpos.items() if any(a <= p < b for p in ps)}
        near = any(a <= p < b for p in ppos)
        scored.append((len(ms) + (1 if near else 0), a, b, ms))
    scored.sort(key=lambda x: (-x[0], x[1]))
    chosen, n, got = [], 0, set()
    for s, a, b, ms in scored:
        if n >= cap: break
        if any(not (b <= x[0] or a >= x[1]) for x in chosen): continue
        if not (ms - got) and chosen: continue
        chosen.append((a, b)); n += b - a; got |= ms
    chosen.sort()
    return " […] ".join(text[a:b] for a, b in chosen), got


def eb_pieces(size=5000):
    for ed, d in eb_articles():
        body = d["body_text"]; n = max(1, round(len(body) / size))
        i0 = int(d["image_page_start"] or 0); i1 = int(d["image_page_end"] or i0 or 0)
        cuts = [0]
        for k in range(1, n):
            j = body.find("\n", k * len(body) // n)
            cuts.append(j if j > 0 else k * len(body) // n)
        cuts.append(len(body))
        for k in range(n):
            pg = i0 + round((i1 - i0) * cuts[k] / max(1, len(body)))
            yield {"volume": f"EB.{'15' if ed.startswith('7') else '16'} {d['identifier']}", "year": 1842 if ed.startswith("7") else 1860,
                   "work": f"Britannica {ed} vol. {d['volume_num']} s.v. {d['headword']}" + (f" (part {k + 1} of {n})" if n > 1 else ""),
                   "scan": pg, "text": body[cuts[k]:cuts[k + 1]], "headword": d["headword"] if k == 0 else ""}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--only"); ap.add_argument("--max-chars", type=int, default=34000)
    ap.add_argument("--matched", default="draft/proposed_matched.tsv", help="matched draft, relative to industry_ontology/")
    ap.add_argument("--labels", help="extra material labels (draft/v2/new_materials_proposed.tsv) for proposed ids")
    ap.add_argument("--skip-asked", help="matched draft already sent; its proposal-slices are left out (ids via its folder's label map)")
    ap.add_argument("--no-cd", action="store_true", help="leave out Cd. 6320 pages (ProQuest text stays on our cluster)")
    ap.add_argument("--cd-only", action="store_true", help="s1907 only, with the trade's Cd. 6320 pages as the only passages")
    a = ap.parse_args()
    procs = {p["process_id"]: p for p in rd(ONT / "curated/curated_v5_processes.tsv")}
    trades = {t["trade_id"]: t for t in rd(ONT / "curated/curated_v5_trades.tsv")}
    in_trade = defaultdict(set)
    for x in rd(ONT / "curated/curated_v5_process_trades.tsv"): in_trade[x["trade_id"]].add(x["process_id"])
    mlab = {m["material_id"][4:]: m["material_label"] for m in rd(ONT / "curated/curated_v5_materials.tsv")}
    terms = {r["process_id"]: ([t.strip().lower() for t in r["terms"].split(";") if t.strip() and t.strip().lower() not in BOILER],
                               [t.strip().lower() for t in r["headwords"].split(";") if t.strip()]) for r in rd(HERE / "process_terms.tsv")}
    if a.labels: mlab.update({m["material_id"][4:]: m["material_label"] for m in rd(ONT / a.labels)})
    asked = set()
    if a.skip_asked:
        old = ONT / a.skip_asked
        lm = {r["label"]: r["material_id"][4:] for r in rd(old.parent / "new_material_label_map.tsv") if r["from"] == "D"}
        for r in rd(old):
            mo = lm.get(r["material"][1:], r["material"]) if r["material"].startswith("+") else r["material"]
            for c in r["slices_unconfirmed"].split(): asked.add((r["process"], r["role"], mo, c))
    todo, done = defaultdict(list), defaultdict(list)
    for r in rd(ONT / a.matched):
        pid = "proc:" + r["process"]; m = r["material"]
        mid = "" if m.startswith("+") else m
        label = m[1:] if m.startswith("+") else mlab.get(m, m)
        for c in r["slices"].split():
            item = {"role": r["role"], "material": m, "material_id": "mat:" + mid if mid else "", "label": label, "syn": SYN.get(mid, [])}
            if c in r["slices_unconfirmed"].split():
                if (r["process"], r["role"], m, c) not in asked: todo[(pid, SL[c])].append(item)
            else: done[(pid, SL[c])].append(item)
    if a.only:
        keep = set(a.only.split(",")); todo = {k: v for k, v in todo.items() if k[0] in keep}

    if a.cd_only: todo = {k: v for k, v in todo.items() if k[1] == "s1907"}
    idx = {}
    for sl, vols in ({} if a.cd_only else VOLS).items():
        docs = [{"volume": v, "year": yr, "work": short, "scan": sp, "text": tx} for v, yr, short in vols for sp, tx in pages(v)]
        if sl == "s1840": docs += list(eb_pieces())
        idx[sl] = Index(docs); print(sl, len(docs), "documents indexed", flush=True)

    cdp = pages(CD)
    tp = trade_pages(trades, cdp)   # the trade's report text and its output and materials tables (cd_pages.py)
    def cd_pages(tid): return tp.get(tid, [])
    def flat(tx):   # HTML tables to one line per row, cells split by " | " (check_quotes ignores tags and bars)
        tx = re.sub(r"</t[dh]>\s*<t[dh][^>]*>", " | ", tx)
        tx = re.sub(r"</tr>", "\n", tx)
        return re.sub(r"[ \t]*\n[ \t\n]*", "\n", re.sub(r"<[^>]+>", "", tx))

    n_sec = n_q = empty = 0; inpk = [0, 0]
    with open(a.out, "w", encoding="utf-8") as out:
        for (pid, sl), props in sorted(todo.items()):
            p = procs[pid]; tid = p["home_trade_id"]
            ts, hs = terms.get(pid, ([], []))
            if not ts and not a.cd_only: continue
            nms = {f"Q{i}": names(q["label"], q["material"].lstrip("+")) for i, q in enumerate(props, 1)}
            prx = re.compile("|".join(wre(t) for t in ts))
            cands = []
            for sc, d in ([] if a.cd_only else idx[sl].search(ts, hs, top=120)):
                if sc <= 8: continue
                low = d["text"].lower()
                mpos = {q: ps for q, nm in nms.items() if (ps := present(low, nm))}
                if mpos: cands.append((sc + 12 * len(mpos), d, low, mpos))
            cands.sort(key=lambda x: -x[0])
            passages, covered = [], set(); n = 0
            if sl == "s1907" and not a.no_cd:
                for i in cd_pages(tid):
                    if 0 <= i < len(cdp):
                        tx = flat(cdp[i][1])[:6000]
                        passages.append({"id": f"P{len(passages)+1}", "volume": CD, "year": 1912, "work": "Cd. 6320 (1912), Census of Production 1907", "scan": cdp[i][0], "text": tx})
                        n += len(tx); covered |= {q for q, nm in nms.items() if present(tx.lower(), nm)}
            def take(d, low, mpos):
                nonlocal n
                w, got = best_windows(d["text"], mpos, [m.start() for m in prx.finditer(low)])
                passages.append({"id": f"P{len(passages)+1}", "volume": d["volume"], "year": d["year"], "work": d["work"], "scan": d["scan"], "text": w})
                n += len(w); covered.update(got)
            for sc, d, low, mpos in cands:
                if n >= a.max_chars or len(passages) >= 10: break
                if set(mpos) - covered or len(passages) < 3: take(d, low, mpos)
            for q in nms:     # a passage for every question whose material a process document names
                if q in covered or len(passages) >= 14: continue
                hit = next(((d, low, mpos) for sc, d, low, mpos in cands if q in mpos), None)
                if hit: take(hit[0], hit[1], {q: hit[2][q]})
            if not passages: empty += 1; continue
            sib = sorted({procs[x]["process_label"] for x in in_trade.get(tid, set()) if x != pid and x in procs})
            scope = (f"SCOPE: only {p['process_label']}. Other processes of this trade, whose passages do not count: " + "; ".join(sib) + "."
                     if sib else "SCOPE: this trade has only this process, so passages about the trade count for it." if a.no_cd else "SCOPE: this trade has only this process, so Census lines about the trade count for it.")
            qs = []
            for i, q in enumerate(props, 1):
                d, rel = ROLE[q["role"]]
                q["in_packet"] = f"Q{i}" in covered
                qs.append(f"Q{i}: {d}, {rel}: {q['label']}" + (f" [{q['material_id']}]" if q["material_id"] else " [new material]")
                          + (f" (also printed as: {', '.join(q['syn'])})" if q["syn"] else ""))
                inpk[q["in_packet"]] += 1
            conf = [f"{ROLE[q['role']][0]} {q['label']}" for q in done[(pid, sl)]]
            head = [f"PROCESS {pid}: {p['process_label']}", f"TRADE {tid}: {trades.get(tid, {}).get('trade_label', '')}", scope, f"SLICE {sl}",
                    "ALREADY CONFIRMED (no need to repeat): " + ("; ".join(conf) if conf else "none"), "PROPOSALS TO CHECK:", *qs]
            body = "\n\n".join(f"=== {x['id']} | {x['volume']} | {x['work']} | printed {x['year']} | scan page {x['scan']} ===\n{x['text']}" for x in passages)
            sec = {"section_id": f"{pid}:{sl}", "volume_id": pid, "headings": [p["process_label"]], "text": "\n".join(head) + "\n\nPASSAGES\n\n" + body,
                   "meta": {"process_id": pid, "trade_id": tid, "slice": sl, "single_process_trade": not sib,
                            "proposals": {f"Q{i}": q for i, q in enumerate(props, 1)},
                            "passages": {x["id"]: {k: x[k] for k in ("volume", "year", "work", "scan")} for x in passages}}}
            out.write(json.dumps(sec, ensure_ascii=False) + "\n"); n_sec += 1; n_q += len(props)
    print(f"{n_sec} sections, {n_q} proposals ({inpk[1]} with their material in the packet, {inpk[0]} without); {empty} process-slices had no passage -> {a.out}")


if __name__ == "__main__":
    main()
