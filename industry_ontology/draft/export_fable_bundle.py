"""Write build/fable_review_bundle.md: the knowledge-first draft, its new materials and the confirmation method, for review.

usage: python3 industry_ontology/draft/export_fable_bundle.py
"""
import csv
from collections import defaultdict
from pathlib import Path
ONT = Path(__file__).resolve().parent.parent
rd = lambda p: list(csv.DictReader(open(ONT / p, encoding="utf-8"), delimiter="\t"))
SLN = {"4": "1840", "9": "1890", "7": "1907"}
sl = lambda s: ",".join(SLN[c] for c in s.split())
procs = {p["process_id"][5:]: p for p in rd("curated/curated_v5_processes.tsv")}
trades = {t["trade_id"]: t for t in rd("curated/curated_v5_trades.tsv")}
secs = {s["sector_id"]: s for s in rd("curated/curated_v5_sectors.tsv")}
mats = {m["material_id"][4:]: m["material_label"] for m in rd("curated/curated_v5_materials.tsv")}
lmap = {r["label"]: r["material_id"][4:] for r in rd("draft/new_material_label_map.tsv") if r["from"] == "D"}
newm = {m["material_id"][4:]: m for m in rd("draft/new_materials_proposed.tsv")}
lab = lambda m: (f"{m[1:]} [NEW {lmap[m[1:]]}]" if m.startswith("+") else f"{mats.get(m, '?' + m)} [{m}]")
mlab = lambda m: mats.get(m) or (newm[m]["material_label"] + " [NEW]" if m in newm else m)
out = []
w = out.append
w("""# Knowledge-first draft of the v5 industry ontology: review bundle (2026-12-16)

## What this is

The v5 industry ontology describes British industry between about 1840 and 1907. Its frame is the 118 trades of the
1907 Census of Production (Cd. 6320, 1912), split into 400 processes. Each process gets links to the materials it
takes in and gives out, in three periods ("slices"), each dated by the printing year of its source:
1840 = c. 1840–69, 1890 = 1870–99, 1907 = 1900–12.

So far, links were found by reading sources (Ure, Spons, Thorpe, Britannica, Cd. 6320); call these SOURCED links. That
left big gaps (shipbuilding had nothing; cocoa had no sugar). We have changed method: **knowledge first**. We drafted
from general historical knowledge the links each process should have (its main inputs and product, by-products, key
auxiliaries, and changes over time), and are now checking each one against the sources with a language model
(Qwen) that marks it confirmed, contradicted or not found and lists anything else the passages show.

The draft (part B) was written quickly by one model from memory. **It has not been checked by anyone.**

## Roles and codes

- `in`: input worked up into the product (hides into leather; steel plates into a ship).
- `aux`: input consumed but not part of the product (fuel, flux, mordant, reagent, tanning agent).
- `out`: the main product. `by`: a by-product.
- periods: which of 1840, 1890, 1907 the link should hold in. A process that did not exist yet should not be
  proposed for that period (e.g. no aniline dyes in 1840).
- status: `confirmed` (a sourced link exists for every proposed period), `partly`, `unconfirmed`. Status says only
  whether the first reading pass found it, not whether it is right.
- `[NEW id]` marks a material not yet in the curated material table (part D lists them).

## What we want from you

Flag possible **errors** and **omissions**, each with a short reason. Be concrete: name the process, role, material
and period. Use your own historical knowledge; say how confident you are (high / medium / low), and where a fact is
uncertain or debated, say so. Don't rewrite the draft, and don't flag pure wording.

1. **Errors in the draft (part B):** a material the process didn't use; wrong role (`in` vs `aux`, `out` vs `by`);
   wrong period (anachronism, or a practice that had ended); a link on the wrong process; a material that is too
   broad or too narrow (the Census of Production form matters: pig iron is not ship plates); a doubtful note.
2. **Omissions in the draft:** missing main inputs or products above all; then important by-products, auxiliaries
   and changes over time (new materials replacing old ones between 1840 and 1907; imported vs home supply where it
   changed the material). Part C lists sourced links the draft did not propose: say which of them the draft should
   have had (true omissions) and which look like misreadings or are trivial.
3. **New materials (part D):** wrong merges (two different goods under one id), missed merges (two ids for the same
   goods, or a new id duplicating an existing material in part E), bad labels, and obviously wrong families.
4. **Anything structural** you notice: a process whose whole entry is wrong-headed, a missing process, an input-output
   chain that doesn't connect (something used that no process makes, where a British trade did make it).

""")
w("## Part A. Processes (id: label — trade)\n")
by_sec = defaultdict(list)
for pid, p in procs.items():
    t = trades.get(p["home_trade_id"], {})
    by_sec[t.get("sector_id", "")].append((t.get("trade_label", ""), pid, p["process_label"]))
for s in sorted(by_sec):
    w(f"\n### {secs.get(s, {}).get('sector_label', s or 'no sector')}\n")
    for tl, pid, pl in sorted(by_sec[s]): w(f"- {pid}: {pl} — {tl}")
w("\n## Part B. The draft: proposed links by process\n\nFormat: `role | material [id] | periods | status | note`.\n")
rows = defaultdict(list)
for r in rd("draft/proposed_matched.tsv"): rows[r["process"]].append(r)
for s in sorted(by_sec):
    w(f"\n### {secs.get(s, {}).get('sector_label', s or 'no sector')}\n")
    for tl, pid, pl in sorted(by_sec[s]):
        w(f"\n**{pid}** — {pl}")
        for r in rows.get(pid, []):
            w(f"- {r['role']} | {lab(r['material'])} | {sl(r['slices'])} | {r['status']}" + (f" | {r['note']}" if r["note"] else ""))
w("\n## Part C. Sourced links the draft did not propose\n\nFormat: `direction | material | periods`. These come from the "
  "reading passes (quote checked against the OCR, reading not reviewed).\n")
cur = None
for r in rd("draft/sourced_not_proposed.tsv"):
    if r["process"] != cur:
        cur = r["process"]; w(f"\n**{cur}** — {procs.get(cur, {}).get('process_label', '(trade-level link)')}")
    w(f"- {r['direction']} | {mlab(r['material'])} | {','.join(SLN.get(c, c) for c in r['slices'].split())}")
w("\n## Part D. New materials (proposed ids)\n\nFormat: `id | label | family | from (D draft, H reading harvest) | uses | labels merged into it`.\n")
for m in rd("draft/new_materials_proposed.tsv"):
    w(f"- {m['material_id'][4:]} | {m['material_label']} | {m['family']} | {m['from']} | {m['uses']}" + (f" | {m['merged_labels']}" if m["merged_labels"] else ""))
w("\n## Part E. Existing curated materials (id: label)\n")
w("; ".join(f"{k}: {v}" for k, v in sorted(mats.items())))
(ONT / "build/fable_review_bundle.md").write_text("\n".join(out) + "\n", encoding="utf-8")
print(len("\n".join(out)), "chars")
