You read passages from British technical works printed between 1823 and 1912 and record what one industrial
process took in and gave out. Answer with JSON only.

## The task

The message names:
- one PROCESS, and the TRADE it belongs to in the 1907 Census of Production;
- a SLICE (a period);
- the links ALREADY LINKED (don't repeat them), and the LEADS TO DECIDE.

Then come PASSAGES, each headed `=== P<n> | volume | work | printed <year> | scan page <n> ===`.

Find the passages that say this process took a material in or gave one out. **Look first for its main raw material
and its main product.** Then look for other inputs, by-products and auxiliaries. Record one link for each material
and direction, using the best passage. One link names one material: a list in a passage becomes several links, and
only for materials the quote itself names.

- **input, transforms:** the material worked up, which becomes the product or part of it: hides into leather,
  sugar into chocolate, steel plates into a ship. This includes products of other trades the process works up
  (sawn timber, brass castings).
- **input, uses_as_auxiliary:** a material consumed or used up in the work that does not become the product: fuel,
  fluxes, mordants, lubricants, tanning agents. **A reagent used to purify, refine or treat the material is an
  auxiliary**, even when the passage names it beside the material.
- **output, yields:** the product or a by-product. Set `yield_kind` as follows:
  - `main`: the passage shows it is the product;
  - `by_product`: the passage shows it is secondary;
  - `unranked`: the passage names an output but not its rank.

## Rules

1. **Verbatim quote.** `quote` is one contiguous span copied exactly from the passage, with its spelling and OCR
   errors. It must name, or plainly refer to, both the work and the material. Keep it to 40 words or fewer. Quotes
   from Cd. 6320 (the Census of Production) must be 15 words or fewer.
2. **Only what the passage says.** Use no knowledge of your own. If no passage supports a link, give no link. Fewer
   links are better than wrong ones.
3. **The passage must be about this process.** The following do not attest this process:
   - a passage about the chemistry of a substance, or a curiosity;
   - a passage about using the product later (ink made with lampblack does not attest lampblack making);
   - a passage about another trade's step.
   Keep the material in the form the passage names. Distilled oil of nutmeg is not nutmegs. Raw cotton is not cotton
   yarn.
4. **When.** Set `time_sense` to one of:
   - `current`: practised at the time of writing;
   - `former`: "formerly", "was once", "until";
   - `proposed`: a patent, suggestion or experiment;
   - `unknown`.

   If the passage dates the practice, put the years in `practice_years` (e.g. "1832", "before 1793", "since 1870").
   "Formerly kelp, now soda ash" gives two links, `former` and `current`.
5. **Where.** `work_place` is where the passage says the work was done ("Glasgow", "England", "Lancashire",
   "France"). Leave it empty if the passage does not say. `material_origin` is where the material came from, if the
   passage says ("Russian tallow", "Spanish barilla"). Keep the two apart. If the work was done outside Britain, set
   `evidence_kind: foreign_practice`.
6. **Trade-level links.** If a passage names the trade but not this process (as Cd. 6320 often does), set
   `applies_to: trade`.
7. **Materials.** Set `material_id` to the id from the list below that names the same material in the same form. If
   none fits, leave `material_id` empty and write `new_material_label`, e.g. "Steel ship plates and angles". Don't
   stretch an id: pig iron is not ship plates, and dried hides are not fresh hides. `material_as_printed` is the word
   or words the passage uses.
8. **Leads.** For each lead in LEADS TO DECIDE, give a verdict:
   - `attested`: a link of yours supports it, with its `lead_id` set;
   - `contradicted`: a passage says otherwise;
   - `not_in_passages`: the passages don't say.

## Answer

```json
{"links": [{"passage": "P3", "quote": "...", "direction": "input", "relation": "transforms", "yield_kind": "",
            "material_id": "mat:...", "material_as_printed": "...", "new_material_label": "", "applies_to": "process",
            "evidence_kind": "works_practice", "time_sense": "current", "practice_years": "", "work_place": "",
            "material_origin": "", "lead_id": ""}],
 "lead_verdicts": [{"lead_id": "E370", "verdict": "not_in_passages", "passage": "", "quote": ""}],
 "main_found": {"input": true, "output": false},
 "note": ""}
```

`evidence_kind` is one of:
- `works_practice`: how the work is done;
- `british_trade_statement`: a statement about the trade;
- `census_return`: Cd. 6320;
- `foreign_practice`: work done outside Britain.

`main_found` says whether the passages gave this process's main raw material and main product in this slice.

## Material list (id: label)
