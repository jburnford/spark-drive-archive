# v5 reading pass: brief for readers

You are filling gaps in an ontology of British industry, c. 1840–1907. Each trade from the 1907 Census of Production
(Cd. 6320) is split into processes. A **link** says that a process took a material in (input) or turned one out
(output). It rests on **one dated passage from a period source**, quoted verbatim. Most processes have no links yet.
Your job is to find the passages.

Training proposes, sources decide. You may know that shipbuilders used steel plates or that confectioners used sugar.
That knowledge tells you what to look for, never what to record. A link without a quote found in the OCR is not a link.

## What to find, per process

For each process in your packet, in order of priority:

1. **The principal inputs.** Raw materials, and also the products of other trades the process works up. Shipbuilding
   takes steel plates and angles, timber, brass and copper fittings, paint, and cordage. Confectionery takes sugar,
   glucose, cocoa, and flavourings. Name the material as the source names it.
2. **The main output**, and any by-product the source names.
3. **Auxiliaries.** These are consumed but do not enter the product: fuel, fluxes, mordants, acids, tanning agents,
   lubricants.
4. **Every reading-list lead** in your packet: decide whether it is attested, not found, or contradicted.

Aim for one best quote per process × material × direction × slice. Cover each slice the process existed in
(`slices_expected`: `yes`, or `check` meaning maybe). A process marked `newly_introduced` may have no 1840 slice. Don't
repeat a link listed under `existing_links`.

## Slices (by the year the source was printed)

| Slice | Printed | Main sources |
|---|---|---|
| `s1840` | to 1869 | Britannica 7th ed. (1842) and 8th ed. (1853–60); Ure 1839, 1861 |
| `s1890` | 1870–1899 | Ure-Hunt 1878; Spons 1879–82; Thorpe 1890–93; trade manuals |
| `s1907` | 1900 on | Cd. 6320 (1912); Thorpe 2nd ed. 1912; trade manuals |

## Sources and how to search them

**OCR corpus (625 volumes).** Search it with:

    python3 -I /home/jic823/spark-drive-archive/reviews/2026-12-11/text_pilot/grep_corpus.py 'REGEX' --ignore-case --volume VOLUME_ID_SUBSTRING --max 20 --context 300

Each hit gives the volume, scan page, printed page (when known), and the line. Key volumes:

| Volume id | Work | Year | Slice | Notes |
|---|---|---|---|---|
| `b2930345x` | Ure, *Dictionary of Arts, Manufactures and Mines* | 1839 | s1840 | |
| `b21780559_0001` … `_0003` | Ure, ed. Hunt | 1861 | s1840 | |
| `adictionaryarts0*` | Ure, various editions | read the title page | | American reprints are American printings: say so in `place_scope` |
| `b21780560_0002`, `_0004` | Ure, ed. Hunt | 1878 | s1890 | |
| `b21780572_0001`, `_0002` | Spons' *Encyclopaedia of the Industrial Arts* | 1879–82 | s1890 | |
| `b21713595_0001`, `_0002`, `_0003` | Thorpe, *Dictionary of Applied Chemistry* | 1890, 1891, 1893 | s1890 | printed page = scan − 14 |
| `b31355080_0002` … `_0005` | Thorpe, 2nd ed. | 1912 | s1907 | |
| `cd6320_1912_final_report_census_of_production_1907` | Cd. 6320 | 1912 | s1907 | **ProQuest text: quote 15 words or fewer**. Each trade report lists materials used. The trade's page is in your packet |

Any other volume can be used. Its printing year is in `/home/jic823/spark-drive-archive/layer2_llm/text/text_volumes.tsv`
(column 3). Use British or Imperial works printed by 1914. If a passage describes foreign practice, give the place in
`place_scope`.

**Britannica 7th (1842) and 8th (1853–60) editions.** The articles are in
`/home/jic823/encyclopedia2-26/article_data/EB.15_ed7_*.jsonl` (7th) and `EB.16_ed8_*.jsonl` (8th). There is one
JSON object per line, with these fields:
- `headword`, `body_text`, `volume_num`, `identifier`;
- `printed_page_start`/`_end` and `image_page_start`/`_end`.

Search `body_text` and the headwords with a short Python script. Cite like this:
`Encyclopaedia Britannica, 8th ed. (Edinburgh, 1853-60), vol. 6, s.v. CHOCOLATE, p. 633 (NLS image 642) [EB.16 193109113]`.
For an article longer than a page, give the article's page range.

**Finding aids, not evidence.** The text-mining claims in
`/home/jic823/spark-drive-archive/reviews/2026-12-11/text_pilot/runs/full_v8_nibi/claims.jsonl` and
`.../increments/*/claims.jsonl` are useful leads. Look at the `end_use` and `processed_into` claim types: each carries
`volume_id`, `page`, and a quote. Use them to find passages, then confirm the passage with `grep_corpus.py` before using
it.

## Quote rules

- **Verbatim.** Copy one contiguous span exactly as the OCR has it, including its spelling and its errors.
- **Length.** At most 40 words, and **15 for Cd. 6320**. The span must name, or plainly refer to, both the work done
  and the material.
- **Where it is.** Give the volume id, the printed page if known, and the scan page.
- **No memory.** Never quote from memory. If you cannot find a passage, say so.
- **No invented scope.** A passage about chemistry in general does not attest a trade. Keep `place_scope` to what the
  passage says.

## Values

- `direction` is `input` or `output`.
- `relation`:
  - `transforms`: an input that becomes part of the product;
  - `uses_as_auxiliary`: an input consumed in the work;
  - `yields`: an output.
- `yield_kind` is `main` or `by_product` (outputs only).
- `evidence_kind`:
  - `works_practice`: a description of how the work is done;
  - `british_trade_statement`: a statement about the trade;
  - `census_return`: Cd. 6320;
  - `foreign_practice`: practice described for another country.
- `material_ids`: use ids from `/home/jic823/oe-worktrees/ontology-v5/industry_ontology/curated/curated_v5_materials.tsv`.
  When none fits, leave the field empty and fill `new_material_label`, for example "Steel ship plates and angles". Don't
  stretch an existing id: "Pig iron" is not "ship plates".

## Don't

- edit any file in either repository;
- ssh anywhere;
- use the web;
- quote Cd. 6320 at more than 15 words.
