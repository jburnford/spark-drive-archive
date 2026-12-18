"""Write the whole v5 ontology as one Markdown file for an outside reviewer.

usage: python3 industry_ontology/export_review_bundle.py [OUT.md]   (default build/v5_review_bundle.md)

Run build_v5.py first. The bundle holds what the reviewer needs and nothing else: what to test, the weaknesses we
already know, the counts, the rules, every curated table in full (TSV blocks), the coverage table, the design notes
(PLAN_v5.md, the RDF sketch and shapes) and the links still waiting on new materials.
"""
import json, sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUR, OUT = HERE / "curated", HERE / "build"
PLAN = Path("/home/jic823/spark-drive-archive/reviews/2026-12-13/industry_ontology/PLAN_v5.md")

TABLES = [
    ("curated_v5_trades.tsv", "Trades: the 1907 Census of Production headings, merged bodies, and three industries outside it"),
    ("curated_v5_processes.tsv", "Processes, with production function and historical development (each with its basis)"),
    ("curated_v5_process_trades.tsv", "Placements of processes in trades, with the products Cd. 6320 prints"),
    ("curated_v5_links.tsv", "Links: process (or trade), material, direction, slice, one quote and its citation"),
    ("curated_v5_materials.tsv", "Materials"),
    ("curated_v5_material_commodity_crosswalk.tsv", "Materials to customs commodity concepts (htc:)"),
    ("curated_v5_sectors.tsv", "Sectors (Cd. 6320 sections)"),
    ("curated_v5_census_headings.tsv", "Population-census occupation headings related to processes"),
    ("curated_v5_reading_list.tsv", "Reading list: leads that are not evidence"),
    ("curated_v5_withdrawn_links.tsv", "Links withdrawn after review, with the reason (their ids are never reused)"),
    ("curated_v5_retired_ids.tsv", "Draft process ids folded or split, and their replacements"),
    ("curated_v5_link_assignments.tsv", "How each v4 link of a split process was placed"),
]


def block(path):
    return "```tsv\n" + path.read_text(encoding="utf-8").rstrip("\n") + "\n```\n"


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "v5_review_bundle.md"
    counts = json.loads((OUT / "v5_counts.json").read_text())
    links = (CUR / "curated_v5_links.tsv").read_text(encoding="utf-8").splitlines()[1:]
    import csv as _csv
    L = list(_csv.DictReader(open(CUR / "curated_v5_links.tsv", encoding="utf-8"), delimiter="\t"))
    pre1840 = sum(1 for l in L if l["source_year"][:4].isdigit() and int(l["source_year"][:4]) < 1840)
    early = sum(1 for l in L if l["slice"] == "s1840")
    qwen = sum("Qwen confirmation pass" in l for l in links)
    sonnet = sum("Claude Sonnet Cd. 6320" in l for l in links)
    inherited = sum(l.startswith("E") for l in links)
    carried = sum("text carried over" in l for l in links)
    harvest = len(links) - inherited - qwen - sonnet
    pending = sorted((HERE / "reading").glob("*_new_materials.tsv"))
    parts = [f"""# Industry ontology v5: review bundle ({date.today().isoformat()})

This file is the whole v5 industry ontology of the Global Ghost Acres project, for review. It joins British
industries, c. 1840-1907, to the materials they took in and gave out. Every link rests on one dated passage from a
period source, quoted verbatim, so that the project can follow each input back to the places that produced it (the
customs ledgers, port lists and text claims join through the material's commodity concept).

## What we ask the reviewer to test

1. **Frame.** Is every trade of the 1907 Census of Production (Cd. 6320) here, and is the split of each trade into
   processes sound (split only where the parts take different raw materials)?
2. **Evidence.** Does each link's quote say what the link says: this process (not chemistry in general, not another
   country) took in or gave out this material? Is the relation right (transforms, auxiliary, yields)?
3. **Dating.** Is each link in the right slice? Slices go by the printing year of the source: s1840 to 1869, s1890
   1870-99, s1907 from 1900.
4. **Gaps.** Which processes, slices or inputs are missing or thin (see the coverage table), and is any absence being
   read as evidence?
5. **Model.** Do the RDF sketch and shapes (appendix) express the tables faithfully?

## Weaknesses we already know

- **{len(links) - inherited} of {len(links)} links are machine-read and not yet reviewed by a person**: {harvest} by Claude
  readers (the pass reviewed on 16 December), {qwen} by Qwen (OpenRouter) confirming the draft against technical works,
  and {sonnet} by Claude Sonnet reading the 1907 Census pages. A script checked that each quote is verbatim on the cited
  scan page (or the next); whether it supports the link was spot-checked only (16 Qwen confirmations, all sound).
- **One rule for what counts** (`eligibility.py`, used by coverage, proposal matching and the release tests): a link
  does not count for its slice when it describes foreign practice, quotes text carried over from an earlier printing
  ({carried} links; each points to that printing in its notes), describes a former, failed, proposed or merely
  possible practice (column `practice`), or describes a time before its slice ("1823 (told in 1891)"). Not counted:
  {dict(counts.get('links_not_counted', {}))}.
- **Roles not stated:** {counts.get('links_role_not_stated', 0)} links confirm a material the passage names without
  stating its role (`role_basis` draft), and {counts.get('outputs_unranked', 0)} outputs have no rank; neither confirms a
  role in the draft matching.
- **Census table rows:** some Cd. 6320 links rest on a row label of the trade's own output or materials table, not on
  a sentence; their notes say so.
- **The s1840 slice has no lower bound.** {pre1840} of its {early} links come from works printed before 1840 (Ure
  1839, the 1823 Britannica); they are kept as earlier evidence.
- **Some materials are period-specific forms filed under a general id** (e.g. "sour strong beer" for iron liquor is
  filed as Beer).
- **Coverage is thin:** {counts['processes_covered']} of {counts['processes']} processes have inputs and outputs in
  every slice they existed in; {counts['processes_with_any_link']} have any link.
- **New materials:** links whose material is not yet in the list are held back, not merged (appendix C).
- **Page references:** some machine-read links give a scan page that differs from where the quote was found; their
  notes say so.
- **Not yet built:** the RDF export, and the link from each material to its commodity concept is partial.

## Counts

```json
{json.dumps(counts, indent=1)}
```

## Rules

{(HERE / 'README.md').read_text(encoding='utf-8').split('## Build', 1)[0].split('\n', 1)[1].strip()}

- A link is an input (`transforms`: becomes part of the product; `uses_as_auxiliary`: consumed in the work) or an
  output (`yields`, `main` or `by_product`).
- A link sits on a process; where the quote names no process it sits on the trade (`process_id` empty).
- Cd. 6320 is a ProQuest text: links quote passages from it, never whole pages.
- Training proposes, sources decide: a model's knowledge is a lead (reading list), never a link.

# Tables
"""]
    for name, title in TABLES:
        p = CUR / name
        parts.append(f"\n## {title}\n\n`{name}`\n\n{block(p)}")
    parts.append(f"\n## Coverage by process and slice (built)\n\n`build/v5_coverage.tsv`\n\n{block(OUT / 'v5_coverage.tsv')}")
    parts.append("\n# Appendices\n")
    if PLAN.exists():
        parts.append("\n## A. Design notes (PLAN_v5.md)\n\n" + PLAN.read_text(encoding="utf-8").replace("\n# ", "\n### ") + "\n")
    for name in ("v5_ontology_sketch.ttl", "v5_shapes.ttl"):
        parts.append(f"\n## B. {name}\n\n```turtle\n" + (HERE / "migration/inputs" / name).read_text(encoding="utf-8") + "\n```\n")
    for p in pending:
        parts.append(f"\n## C. Links held back for new materials (`reading/{p.name}`)\n\n{block(p)}")
    D = HERE / "draft" / "v2"
    if D.exists():
        parts.append("""
## D. The knowledge-first draft (draft v2)

Links proposed from what is known about each process, before reading (training proposes, sources decide). They are
not evidence. Draft v1 was reviewed by Fable; v2 applies that review (`draft/v2/patch_*.tsv`, `materials_patch.tsv`).
Each proposal was then matched against the sourced links: `confirmed` (a sourced link in every slice proposed, same
stated role), `confirmed_other_role`, `other_role`, `partly` (some slices exact), `partly_other_role` (some slices, other
roles only), `unconfirmed`; `confirmed_by` says whether the exact slices rest on curated links, held-back links or both.
Links that do not count under `eligibility.py` are left out. Materials are plain ids; ids not in the curated table are proposed
materials (D.2).
""")
        for name, title in (("proposed_matched.tsv", "D.1 Proposals and how far the sources confirm them"),
                            ("new_materials_proposed.tsv", "D.2 Materials the draft proposes"),
                            ("sourced_not_proposed.tsv", "D.3 Sourced links that match no proposal (candidate omissions)")):
            if (D / name).exists(): parts.append(f"\n## {title}\n\n`draft/v2/{name}`\n\n{block(D / name)}")
    out.write_text("".join(parts), encoding="utf-8")
    print(f"{out} {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
