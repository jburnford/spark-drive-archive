"""Build draft v2: apply the Fable review patches to the knowledge-first draft.

usage: python3 industry_ontology/draft/apply_v2.py

Reads draft/proposed_*.tsv (v1), draft/new_material_label_map.tsv, draft/new_materials_proposed.tsv and the curated
materials, then applies draft/v2/materials_patch.tsv (relabel, merge, family) and the link patches
draft/v2/patch_*.tsv in order. Link patch ops (columns op, process, role, material, slices, note, ref):
  add       add a proposal (or widen an existing one's slices)
  drop      remove a proposal
  slices    set a proposal's slices;  addslice / unslice  add or remove slices
  role      move a proposal to another role (the slices column holds the new role)
  note      append to a proposal's note;  pnote  note on the whole process
Material: a curated or proposed id without "mat:", or +Label (looked up in the label map, curated and proposed labels,
else minted as a new proposed material). Targets of drop/role/slices/note may name a word of the id or label.
Writes draft/v2/proposed_<sector>.tsv, new_material_label_map.tsv, new_materials_proposed.tsv, process_notes.tsv and
apply_report.tsv (one row per op with its outcome).
"""
import csv, glob, re
from collections import defaultdict, Counter
from pathlib import Path
ONT = Path(__file__).resolve().parent.parent
D1, V2 = ONT / "draft", ONT / "draft/v2"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
norm = lambda s: re.sub(r"\s+", " ", s.strip().lower())
slug = lambda s: re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", s.lower().replace("'", ""))).strip("_")[:40].rstrip("_")
ORDER = "497"

cur = {r["material_id"][4:]: r for r in rd(ONT / "curated/curated_v5_materials.tsv")}
prop = {r["material_id"][4:]: dict(r) for r in rd(D1 / "new_materials_proposed.tsv")}
lmap = [dict(r) for r in rd(D1 / "new_material_label_map.tsv")]
procs = {r["process_id"][5:] for r in rd(ONT / "curated/curated_v5_processes.tsv")}
report = []
alias = {}

def final(i):
    seen = set()
    while i in alias and i not in seen:
        seen.add(i); i = alias[i]
    return i

def exists(i): return i in cur or i in prop

def by_label(label):
    n = norm(label)
    for r in lmap:
        if norm(r["label"]) == n: return final(r["material_id"][4:])
    for i, r in cur.items():
        if norm(r["material_label"]) == n: return i
    for i, r in prop.items():
        if norm(r["material_label"]) == n: return final(i)
    return None

def mint(label, src):
    i = final(slug(re.sub(r"\(.*?\)", "", label)) or slug(label))
    if exists(i):   # same slug as an existing material: the same goods under another wording
        lmap.append({"from": "V2", "label": label, "material_id": "mat:" + i})
        report.append(["mint", "", "", label, i, "reused_by_slug", src])
        return i
    if not exists(i):
        prop[i] = {"material_id": "mat:" + i, "material_label": label, "family": "other", "from": "V2", "uses": "0", "merged_labels": ""}
    lmap.append({"from": "V2", "label": label, "material_id": "mat:" + i})
    report.append(["mint", "", "", label, i, "minted", src])
    return i

def resolve(m, src, allow_mint=True):
    if m.startswith("+"):
        i = by_label(m[1:])
        return i if i else (mint(m[1:], src) if allow_mint else None)
    if m.endswith("*"):
        hits = [i for i in list(cur) + list(prop) if i.startswith(m[:-1])]
        return hits[0] if len(hits) == 1 else None
    i = final(m)
    return i if exists(i) else None

# ---- materials patch ----
for p in rd(V2 / "materials_patch.tsv"):
    op, a, b, c, ref = p["op"], p["a"], p["b"], p["c"], p["ref"]
    if op == "relabel":
        t = resolve(c, ref)
        hit = [r for r in lmap if r["from"] == a and r["label"] == b]
        for r in hit: r["material_id"] = "mat:" + t
        report.append([op, a, "", b, t, "applied" if hit else "label_not_found", ref])
    elif op == "merge":
        ids = [resolve(x, ref, False) or x for x in a.split(",")]
        live = [i for i in ids if exists(i)]
        if len(live) < 2:
            report.append([op, "", "", a, ",".join(live), "fewer_than_two_found", ref]); continue
        tgt = next((i for i in live if i in cur), live[0])
        for i in live:
            if i != tgt:
                alias[i] = tgt
                if i in prop:
                    old = prop.pop(i)
                    if tgt in prop:
                        prop[tgt]["merged_labels"] = "; ".join(x for x in [prop[tgt]["merged_labels"], old["material_label"], old["merged_labels"]] if x)
        report.append([op, "", "", a, tgt, "applied" + ("" if len(live) == len(ids) else f" (missing {set(ids)-set(live)})"), ref])
    elif op == "family":
        for x in a.split(","):
            i = final(x)
            if i in prop: prop[i]["family"] = b; st = "applied"
            elif i in cur: st = "curated_family_unchanged" if cur[i]["family"] == b else f"curated_is_{cur[i]['family']}"
            else: st = "not_found"
            report.append([op, "", "", x, b, st, ref])
for r in lmap: r["material_id"] = "mat:" + final(r["material_id"][4:])
dmap = {r["label"]: r["material_id"][4:] for r in lmap if r["from"] == "D"}

# ---- v1 draft rows ----
rows = {}   # (process, role, id) -> dict
sector_of = {}
for f in sorted(glob.glob(str(D1 / "proposed_*.tsv"))):
    if f.endswith("_matched.tsv"): continue
    sec = Path(f).stem[len("proposed_"):]
    for r in rd(f):
        i = final(dmap[r["material"][1:]]) if r["material"].startswith("+") else final(r["material"])
        k = (r["process"], r["role"], i)
        sector_of.setdefault(r["process"], sec)
        if k in rows:
            rows[k]["slices"] |= set(r["slices"].split())
            if r["note"] and r["note"] not in rows[k]["note"]: rows[k]["note"] += "; " + r["note"]
        else:
            rows[k] = {"slices": set(r["slices"].split()), "note": r["note"], "refs": []}

def label_of(i): return (cur.get(i) or prop.get(i) or {}).get("material_label", "")

def find(proc, role, m, ref):
    cands = [k for k in rows if k[0] == proc and (not role or k[1] == role)]
    i = resolve(m, ref, False)
    hit = [k for k in cands if k[2] == i] if i else []
    if hit: return hit
    w = norm(m.lstrip("+").rstrip("*"))
    hit = [k for k in cands if w in k[2].replace("_", " ") or w in norm(label_of(k[2])) or w.replace(" ", "_") in k[2]]
    return hit

pnotes = []
for f in sorted(glob.glob(str(V2 / "patch_*.tsv"))):
    for p in rd(f):
        op, proc, role, m, sl, note, ref = (p[c] for c in ("op", "process", "role", "material", "slices", "note", "ref"))
        out = [op, proc, role, m, sl, "", ref]
        if proc not in procs:
            out[5] = "unknown_process"; report.append(out); continue
        if op == "pnote":
            pnotes.append([proc, note.strip(), ref]); out[5] = "applied"; report.append(out); continue
        if op == "add":
            i = resolve(m, ref)
            if not i: out[5] = "unknown_material"; report.append(out); continue
            k = (proc, role, i); out[4] = i
            if k in rows:
                rows[k]["slices"] |= set(sl.split()); rows[k]["refs"].append(ref); out[5] = "widened"
            else:
                rows[k] = {"slices": set(sl.split()), "note": note, "refs": [ref]}; out[5] = "added"
            sector_of.setdefault(proc, "added"); report.append(out); continue
        hit = find(proc, role, m, ref)
        if len(hit) != 1:
            out[5] = "not_found" if not hit else "ambiguous: " + ",".join(k[2] for k in hit); report.append(out); continue
        k = hit[0]; r = rows[k]; out[4] = k[2]
        if op == "drop":
            del rows[k]; out[5] = "dropped"
        elif op in ("slices", "addslice", "unslice"):
            s = set(sl.split())
            r["slices"] = s if op == "slices" else r["slices"] | s if op == "addslice" else r["slices"] - s
            r["refs"].append(ref)
            if not r["slices"]: del rows[k]; out[5] = "emptied_and_dropped"
            else: out[5] = "applied"
        elif op == "role":
            nk = (proc, sl, k[2]); del rows[k]
            if nk in rows: rows[nk]["slices"] |= r["slices"]; rows[nk]["refs"] += r["refs"] + [ref]
            else: r["refs"].append(ref); rows[nk] = r
            out[5] = "applied"
        elif op == "note":
            r["note"] = (r["note"] + "; " if r["note"] else "") + note; r["refs"].append(ref); out[5] = "applied"
        else:
            out[5] = "unknown_op"
        report.append(out)

# printed names of materials in sourced links (Qwen passes) -> ids: draft/v2/material_label_aliases.tsv
# (target =id, +Label to find or mint with the given family, or - for a name that names no particular material)
for a in rd(V2 / "material_label_aliases.tsv"):
    t = a["target"]
    if t.startswith("-"): continue
    i = resolve(t if t.startswith("+") else t[1:], "alias")
    if not i: report.append(["alias", "", "", a["label"], t, "not_found", "alias"]); continue
    if a["family"] and i in prop and prop[i].get("from") == "V2" and prop[i]["family"] == "other": prop[i]["family"] = a["family"]
    lmap.append({"from": "Q", "label": a["label"], "material_id": "mat:" + i})
for r in lmap: r["material_id"] = "mat:" + final(r["material_id"][4:])

# ---- write ----
for f in glob.glob(str(V2 / "proposed_*.tsv")): Path(f).unlink()
by_sec = defaultdict(list)
for (proc, role, i), r in sorted(rows.items(), key=lambda kv: (kv[0][0], "in aux out by".split().index(kv[0][1]), kv[0][2])):
    by_sec[sector_of.get(proc, "added")].append([proc, role, i, " ".join(sorted(r["slices"], key=ORDER.index)), r["note"], " ".join(r["refs"])])
for sec, rr in by_sec.items():
    with open(V2 / f"proposed_{sec}.tsv", "w", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(["process", "role", "material", "slices", "note", "review_refs"]); w.writerows(rr)
used = Counter(i for (_, _, i) in rows)
for i, r in prop.items(): r["uses"] = str(used.get(i, 0)) if r.get("from") == "V2" else r["uses"]
def wt(name, head, data):
    with open(V2 / name, "w", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(head); w.writerows(data)
wt("new_materials_proposed.tsv", ["material_id", "material_label", "family", "from", "uses", "merged_labels"],
   [[r["material_id"], r["material_label"], r["family"], r["from"], r["uses"], r["merged_labels"]] for _, r in sorted(prop.items())])
wt("new_material_label_map.tsv", ["from", "label", "material_id"], [[r["from"], r["label"], r["material_id"]] for r in lmap])
wt("process_notes.tsv", ["process", "note", "ref"], pnotes)
wt("apply_report.tsv", ["op", "process", "role", "material", "resolved", "outcome", "ref"], report)
print(len(rows), "proposals in v2 (v1 had 2076);", len(prop), "proposed materials;",
      dict(Counter(r[5].split(":")[0].split(" (")[0] for r in report)))
