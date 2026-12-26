"""Packets for the Britannica 1911 pass: every process and material of the ontology against the 11th edition.

usage: EB11_JSONL=... python3 -m ... build_eb11.py pick OUT.jsonl [--only ids]      which articles? (prompt_eb11_pick.md)
       EB11_JSONL=... python3 build_eb11.py read OUT.jsonl PICK_RUN_DIR [--only ids] [--max-chars 45000]
                                                     (prompt_eb11_process.md for proc:, prompt_eb11_material.md for mat:)

The model proposes articles from the titles; the text decides. To the picked articles are added the pieces the search
finds elsewhere, so a bad pick cannot hide a passage. For materials the search also covers the articles on countries.
Claims for a process are every draft proposal (draft/v2) and every curated link, in any period: the reader is not told
which are sourced, nor when each is expected to hold. meta keeps that, and whether the claim rests on a held-out link.
"""
import argparse, csv, json, re, sys
from collections import defaultdict
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from build_sections import Index, HERE, ONT, words
from build_confirm import names, present, SYN, GENERIC
import importlib, os
EB = importlib.import_module(os.environ.get("EB_SOURCE", "eb11"))      # eb11, or eb3 for the 1797 pass
articles, pieces, cite = EB.articles, EB.pieces, EB.cite
from parse_raw import answer
from eligibility import why_not

BATCH = 18     # claims in one packet: with more, the reader runs out of room before it has answered them all


def wre(t):
    """Whole words, with a plain plural (lac, lacs; not laces)."""
    return r"\b" + re.escape(t).replace(r"\ ", r"[\s\-]+") + (r"(?:es)?\b" if re.search(r"(?:s|x|ch|sh)$", t) else r"s?\b")


rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
C = ONT / "curated"
ROLE = {"in": "takes in", "aux": "uses up", "out": "gives as a main product", "by": "gives as a by-product"}
REL = {("input", "transforms"): "in", ("input", "uses_as_auxiliary"): "aux"}


def load():
    k = {"proc": {p["process_id"]: p for p in rd(C / "curated_v5_processes.tsv")},
         "mat": {m["material_id"]: m for m in rd(C / "curated_v5_materials.tsv")},
         "defs": {d["concept_id"]: d for d in rd(C / "curated_v5_definitions.tsv")}}
    k["label"] = {**{i: p["process_label"] for i, p in k["proc"].items()}, **{i: m["material_label"] for i, m in k["mat"].items()}}
    k["trade"] = defaultdict(set)
    for x in rd(C / "curated_v5_process_trades.tsv"): k["trade"][x["trade_id"]].add(x["process_id"])
    return k


def alts(k, cid):
    return [x.strip() for x in k["defs"][cid]["alt_labels"].split(";") if x.strip()]


def claims(k, pid):
    """[{role, material_id, label, slices, sourced, held}] for one process, drafts and curated links together."""
    held = set(json.load(open(ONT / "benchmark/holdout_v1.json"))["held_out_links"])
    out = {}
    for r in k.setdefault("_draft", rd(ONT / "draft/v2/proposed_matched.tsv")):
        if "proc:" + r["process"] != pid: continue
        m = "mat:" + r["material"]
        lab = k["label"].get(m) or k.setdefault("_new", {x["material_id"]: x["material_label"] for x in rd(ONT / "draft/v2/new_materials_proposed.tsv")}).get(m, r["material"].replace("_", " "))
        out[r["role"], m] = {"role": r["role"], "material_id": m, "label": lab, "draft_slices": r["slices"], "links": [], "held": False}
    for l in k.setdefault("_links", rd(C / "curated_v5_links.tsv")):
        if l["process_id"] != pid: continue
        role = REL.get((l["direction"], l["relation"])) or ("by" if l["yield_kind"] == "by_product" else "out")
        for m in filter(None, (x.strip() for x in l["material_ids"].split(";"))):
            c = out.setdefault((role, m), {"role": role, "material_id": m, "label": k["label"].get(m, m), "draft_slices": "", "links": [], "held": False})
            c["links"].append([l["link_id"], l["slice"], why_not(l) or ""])
            c["held"] |= l["link_id"] in held
    return sorted(out.values(), key=lambda c: (list(ROLE).index(c["role"]), c["label"]))


def picks(run):
    out = {}
    for f in Path(run).glob("raw*.jsonl"):
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if "content" in r: out[r["section_id"].split("pick:")[1]] = (answer(r["content"]) or {}).get("articles") or []
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("step", choices=["pick", "read"]); ap.add_argument("out"); ap.add_argument("picks", nargs="?")
    ap.add_argument("--only"); ap.add_argument("--max-chars", type=int, default=45000)
    a = ap.parse_args(); k = load(); A = articles()
    ids = a.only.split(",") if a.only else [*k["proc"], *k["mat"]]
    assert not (bad := [i for i in ids if i not in k["defs"]]), bad

    def entry(cid):
        d = k["defs"][cid]
        return [f"{'PROCESS' if cid.startswith('proc:') else 'MATERIAL'}: {k['label'][cid]}", f"DEFINITION: {d['definition']}", f"INCLUDES: {d['scope_note']}",
                f"NOT: {re.sub(r' ?[(](?:proc|mat|trade):[^)]*[)]', '', d['exclusion_note'])}", f"PERIOD NAMES: {'; '.join(alts(k, cid)) or 'none listed'}"]

    if a.step == "pick":
        titles = sorted({x["title"] for x in A.values() if x["making"] and not x["untyped"]})
        head = "ARTICLE TITLES:\n" + "; ".join(titles)
        with open(a.out, "w", encoding="utf-8") as f:
            for c in ids:
                f.write(json.dumps({"section_id": f"pick:{c}", "volume_id": c, "headings": [], "text": head + "\n\n" + "\n".join(entry(c))}, ensure_ascii=False) + "\n")
        print(len(ids), "picks over", len(titles), "titles"); return

    P = picks(a.picks); by = defaultdict(list)
    for x in A.values(): by[x["title"].upper()].append(x)
    docs = {"making": [], "all": []}
    for x in A.values():
        for i, t in enumerate(pieces(x)):
            d = {"text": t, "headword": x["title"] if i == 0 else "", "art": x, "i": i}
            docs["all"].append(d)
            if x["making"]: docs["making"].append(d)
    ix = {s: Index(d) for s, d in docs.items()}
    terms = {r["process_id"]: r for r in rd(HERE / "process_terms.tsv")}
    global make
    def make(job):
        c, b, nb = job; proc = c.startswith("proc:")
        if proc:
            qs = claims(k, c)[b::nb]; nms = {i: names(q["label"], q["material_id"][4:]) for i, q in enumerate(qs)}
            ts = [t.strip().lower() for t in terms.get(c, {}).get("terms", "").split(";") if t.strip()] or words(k["label"][c])
            ts += [x.lower() for x in alts(k, c)]
        else:
            # full names only: a word of a material's name ("oil", "white") finds nothing useful
            base = re.sub(r"\(.*?\)", "", k["label"][c]).lower()
            ts = [x.strip() for x in [base, *[x.lower() for x in alts(k, c)], *SYN.get(c[4:], [])] if x.strip() and x.strip() not in GENERIC]
            qs, nms = [], {0: [[t] for t in ts]}
        rx = re.compile("|".join(wre(t) for t in ts), re.I)
        chosen, got, n = [], set(), 0
        picked = [x for t in P.get(c, []) for x in by.get(t.upper(), []) if x["making"]]

        def value(t):
            low = t.lower()
            return len(rx.findall(low)) + 3 * sum(bool(present(low, nm)) for nm in nms.values()) if proc else 3 * len(rx.findall(low))

        def take(art, i, t):
            nonlocal n
            if (art["id"], i) in got or n >= a.max_chars: return
            got.add((art["id"], i)); chosen.append((art, i, t)); n += len(t)
        for art in picked:                       # picked articles: whole if short, else their best pieces
            ps = list(enumerate(pieces(art)))
            keep = ps if len(ps) <= 4 else sorted(sorted(ps, key=lambda p: -value(p[1]))[:6])
            for i, t in keep:
                if n < a.max_chars * 0.75 and (value(t) or i == 0): take(art, i, t)
        found = [(s, d) for s, d in ix["making" if proc and EB.__name__ == "eb11" else "all"].search(ts, [k["label"][c].lower()], top=60)]
        found = sorted(((value(d["text"]) + s / 10, d) for s, d in found if value(d["text"])), key=lambda x: -x[0])
        for s, d in found[: 12 if not proc else 6]: take(d["art"], d["i"], d["text"])
        if not chosen: return None
        chosen.sort(key=lambda x: ([p["id"] for p in picked].index(x[0]["id"]) if x[0] in picked else 99, x[0]["id"], x[1]))
        text = entry(c)
        if proc:
            home = k["proc"][c]["home_trade_id"]
            text += ["OTHER PROCESSES of its trade, which do not count: " + ("; ".join(sorted(k["label"][x] for x in k["trade"][home] if x != c)) or "none"), "CLAIMS:"]
            text += [f"Q{i}: {ROLE[q['role']]}: {q['label']}" + (f" (also printed as: {', '.join(s)})" if (s := SYN.get(q['material_id'][4:])) else "") for i, q in enumerate(qs, 1)]
        text += ["", "PASSAGES", ""]
        meta = {"concept_id": c, "claims": {f"Q{i}": q for i, q in enumerate(qs, 1)}, "picked": [x["title"] for x in picked], "passages": {}}
        for j, (art, i, t) in enumerate(chosen, 1):
            text.append(f"=== P{j} | {art['title']} | vol. {art['vol']}, pp. {art['p0']}-{art['p1']} ===\n{t}\n")
            meta["passages"][f"P{j}"] = {"article": art["title"], "article_id": art["id"], "piece": i, "citation": cite(art), "authors": art["authors"], "text": t}
        return json.dumps({"section_id": f"{c}#{b}" if nb > 1 else c, "volume_id": c, "headings": [k["label"][c]], "text": "\n".join(text), "meta": meta}, ensure_ascii=False)

    jobs = []
    for c in ids:
        nb = -(-len(claims(k, c)) // BATCH) or 1 if c.startswith("proc:") else 1
        jobs += [(c, b, nb) for b in range(nb)]
    import multiprocessing as mp
    with mp.get_context("fork").Pool(5) as pool, open(a.out, "w", encoding="utf-8") as f:
        res = pool.map(run_job, jobs, chunksize=4)
        f.writelines(r + "\n" for r in res if r)
    print(f"{sum(map(bool, res))} packets; no passage for: {[j[0] for j, r in zip(jobs, res) if not r]}")


def run_job(job):
    return make(job)


if __name__ == "__main__":
    main()
