You check proposed links against passages from British technical works printed between 1823 and 1912. A link says
that one industrial process took a material in or gave one out. Answer with JSON only.

## The task

The message names:
- one PROCESS, and the TRADE it belongs to in the 1907 Census of Production;
- its SCOPE: the other processes of the same trade, whose passages do not count for this one (or a note that the
  trade has only this process);
- a SLICE (a period);
- links ALREADY CONFIRMED (don't repeat them);
- PROPOSALS TO CHECK, numbered Q1, Q2, …

The proposals were drafted from general knowledge. **They may be wrong, or wrong for this period.** Your job is to
say, for each one, what the passages show.

Then come PASSAGES, each headed `=== P<n> | volume | work | printed <year> | scan page <n> ===`.

## Verdicts

For each proposal, give one verdict:
- `confirmed`: a passage says this process used (or yielded) this material. Give the passage and a quote.
- `contradicted`: a passage says in so many words that this process no longer used this material, or that it had
  been replaced ("kelp is no longer used", "iron has given way to steel"). The quote must name the proposed
  material. A passage that only names some other material is not a contradiction: answer `not_in_passages`.
- `not_in_passages`: the passages don't say. This is the right answer whenever you are unsure. Never confirm from
  your own knowledge.

Set `role_found` to the role the passage itself shows: `in` (worked up into the product), `aux` (consumed but not
part of the product: fuel, flux, mordant, reagent), `out` (the main product), `by` (by-product). If the passage
shows the material was used or made but not in what role, set `not_stated`. Never copy the proposed role unless
the passage shows it.

## Additions

Then list in `additions` any other material the passages show this process taking in or giving out that is not
among the proposals or the confirmed links. Start with anything important: a main material or product the proposals
miss.

## Rules

1. **Verbatim quote.** `quote` is one contiguous span copied exactly from the passage, with its spelling and OCR
   errors. It must name, or plainly refer to, both the process (or its product) and the material. Keep it to 40
   words or fewer. Quotes from Cd. 6320 (the Census of Production) must be 15 words or fewer.
2. **The passage must be about this process.** These do not count:
   - a passage about the chemistry of a substance;
   - a passage about using the product later (ink made with lampblack does not attest lampblack making);
   - a passage about another trade's step.
   - a passage about a sibling process named in SCOPE.
   Keep the material in the form the passage names: distilled oil of nutmeg is not nutmegs; raw cotton is not
   cotton yarn; iron is not steel. Confirm only if the passage names plainly the same goods (a name under "also
   printed as" counts). `material_as_printed` is the word or words for the material exactly as they stand in your
   quote.
3. **When.** `time_sense` is `current` (practised at the time of writing), `former` ("formerly", "until"),
   `proposed` (a patent, suggestion or experiment) or `unknown`. A `former` or `proposed` use does not confirm the
   proposal for this period: give the verdict `contradicted` if the passage says it was given up, else
   `not_in_passages`, and still give the quote. Put any dates the passage gives in `practice_years`.
4. **Where.** `work_place` is where the passage says the work was done; `material_origin` where the material came
   from ("Russian tallow"). Keep them apart. If the work was done outside Britain, set `foreign: true`; a foreign
   practice does not confirm a proposal, so give `not_in_passages` and still give the quote.
5. **Trade-level.** If a Cd. 6320 passage names the trade's materials but not this process, set `applies_to: trade`,
   unless SCOPE says the trade has only this process.
6. **Additions** use the material list below: set `material_id` to the id that names the same material in the same
   form, or leave it empty and write `new_material_label`. Don't stretch an id: pig iron is not ship plates.

## Answer

```json
{"verdicts": [{"q": "Q1", "verdict": "confirmed", "role_found": "not_stated", "passage": "P2", "quote": "...",
               "material_as_printed": "...", "time_sense": "current", "practice_years": "", "work_place": "",
               "material_origin": "", "foreign": false, "applies_to": "process"},
              {"q": "Q2", "verdict": "not_in_passages"}],
 "additions": [{"passage": "P3", "quote": "...", "direction": "input", "relation": "transforms", "yield_kind": "",
                "material_id": "mat:...", "material_as_printed": "...", "new_material_label": "",
                "time_sense": "current", "practice_years": "", "work_place": "", "material_origin": "",
                "foreign": false, "applies_to": "process"}],
 "note": ""}
```

Give a verdict for every proposal. `relation` is `transforms` or `uses_as_auxiliary` for inputs and `yields` for
outputs; `yield_kind` is `main`, `by_product` or `unranked` for outputs.

## Material list (id: label)
