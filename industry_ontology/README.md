# Industry ontology v5

Which trades and processes used which materials, and when. v5 replaces the v4 frame (54 trades grown out of the
18-industry end-use network) with every trade in the 1907 Census of Production (Cd. 6320), split into processes from
each trade's own output statement, and keeps v4's quote-checked evidence. The plan and the model decisions are in
`reviews/2026-12-13/industry_ontology/PLAN_v5.md`. The model is in `migration/inputs/v5_ontology_sketch.ttl`, and its
checks in `v5_shapes.ttl`.

## Build

    python3 industry_ontology/build_v5.py

It reads only `curated/`, checks it, and writes `build/`. The build stops on a failed check. Fix the curated table,
never an output.

## Curated tables (the source of truth)

| Table | One row per |
|---|---|
| `curated_v5_trades.tsv` | Cd. 6320 trade heading (118 in the census, 18 government or company bodies merged into a private trade), plus four industries the census misses: slaughtering, felt making, charcoal burning, and coffee, chicory and tea (`census_status = outside_cop`) |
| `curated_v5_processes.tsv` | process, with its home trade, `production_function` and `historical_development` (each with its basis; "proposed" until a dated quote), and `census_status` (historical, overseas, to_place) only where it differs from its trade |
| `curated_v5_process_trades.tsv` | placement of a process in a trade, with the products Cd. 6320 prints for it. A process done the same way in two trades (letterpress printing) is one process placed twice |
| `curated_v5_census_headings.tsv` | population-census occupation heading related to a process (headings name workers, processes name work: `skos:relatedMatch`) |
| `curated_v5_links.tsv` | attested link: a process (or, where the quote names no process, a trade), a material, input or output, a slice, and one quote with its citation. Ids are v4's (E001 …) and never reused |
| `curated_v5_link_assignments.tsv` | how each link of a v4 process that v5 splits was placed, by reading its quote |
| `curated_v5_reading_list.tsv` | lead that is not yet evidence (v4 hypotheses and unread candidates): where to look, and what to look for |
| `curated_v5_retired_ids.tsv` | draft process id folded or split by the review, and what replaced it |
| `curated_v5_materials.tsv`, `curated_v5_material_commodity_crosswalk.tsv`, `curated_v5_sectors.tsv` | material, its mapping to a commodity heading, sector; carried over from v4, with materials since split, added and remapped by the scripts in `migration/` |
| `curated_v5_change_places.tsv` | place of a change statement: where it was felt (`felt_at`), and where the goods came from before and after (`older_source`, `newer_source`), as the polity of its time; `relation = wider` where the place is wider than the words |
| `curated_v5_definitions.tsv` | definition, scope note, exclusion note and period names of a process or material |
| `curated_v5_changes.tsv` | change statement: one source saying something was introduced, joined, gained on another, replaced it, declined, ended, moved its supply, changed its function or persisted; with the quote, how its date is known, what became of the older thing, and a check against other evidence |
| `curated_v5_meanings.tsv` | sense of a word that meant different things at different times (soda, terra japonica, finery, steel) |
| `curated_v5_link_reviews.tsv` | review event of a link (a log; `reviews.py` picks the current grade) |

## Slices

A link belongs to the slice of its source's printing year: `s1797` (c. 1797, printed 1768–1819; read from the
Britannica 3rd edition), `s1840` (c. 1840–60, printed 1820–1869), `s1890` (c. 1890,
printed 1870–1899), `s1907` (1907, printed 1900 on; Cd. 6320 was printed in 1912). For a multi-volume edition cited
by its span, the span's last year is used. `s1797` rests on one work, so a process with nothing there is not a gap.
Its links say what was done, never why it was thought to work: the chemistry and botany of 1797 are not our claims.

## Change

Links say what was used, and when. Change statements say that something altered. Rules:

- **Most changes were partial, so overlap is the default.** A newer material `joined` the older one or `gained_on` it.
  `replaced` needs a source saying the older one ended, and the build checks this. `older_after` says what is known of it.
- **A decline is still use.** A link whose quote reports a decline has `practice = declining`: it counts, marked as reduced.
- **Silence is not an ending.** `build/v5_states.tsv` gives each process and material, by slice, as attested, declining,
  said ended (with the statement) or not known.
- **A statement is a claim.** Sources disagree and both stay, with `check_result`. A date from the printing means "by then".
- An ending has a scope: one works, one use, or everywhere. A law is a cause, with its own statement.

The first statements cover four cases (soap alkali, blue dye, wrought iron, tanning). A second set explains falls the CUST 4 ledgers show
(`migration/ledger_declines.py`): a ledger gives the shape of a fall in imports, never its cause. They are not yet in the RDF export.

## Rights

Cd. 6320 is a ProQuest text. Quotes from it are short passages of up to 60 words, never whole pages, and the build
fails on a longer one. An earlier limit of 15 words cut 24 v4 quotes, as each link's notes say; most have not been
restored yet.

## Outputs

`build/v5_coverage.tsv` drives the reading passes. It gives, for each process and slice, the attested inputs and
outputs, the sources, and the reading-list leads. A process is covered when every slice it existed in has both. The
industry network page reads `build/graph.json`.

## Migration (run once, 2026-12-16)

`migration/apply_review.py` applied the process-split review, in this order of authority:

1. the user's verdicts;
2. the materials rule;
3. the census-evidence readers' suggestions, accepted by default.

It then folded in the eleven census industries missing from the drafts. The log is `migration/review_applied.tsv`.

`migration/assign_split_links.py` and `migration/migrate_v4.py` carried the v4 links over. Don't rerun them over
edited curated tables: they would overwrite the edits.

## Reading it for errors

`python3 industry_ontology/build_industry_view.py` writes `build/industry_view.html`: one file, to open in a browser.
It shows sectors and trades against families of materials, each trade as a grid of materials by process with the four
periods in every cell, and each material with what makes it and what uses it. The checks tab lists entries picked out by
rule; a listed entry is not known to be wrong. Marks are saved as a table of pairs and link ids, for correction in the
curated tables. `--public` leaves out the checks, the marks and the unread leads. Needs `build/graph.json` and, for the
places and the newspaper goods, the working graph's files (`scripts/build_graph.py`).
