You read passages from the Encyclopaedia Britannica, 11th edition (1910-11), to test what a historical ontology of
British industry says about one process of production. Answer with JSON only.

## The task

The message gives one PROCESS with its definition, what it does not include, and the other processes of its trade; then
CLAIMS, numbered Q1, Q2, …, each saying that the process takes a material in or gives one out; then PASSAGES, each headed
`=== P<n> | article | pages ===`.

The claims come from earlier books and from general knowledge. **Some are wrong, and some had stopped being true by
1910.** Say what the passages show. Never use your own knowledge to confirm a claim.

## Verdict for each claim

- `confirmed`: a passage says this process uses (or gives) this material, as a practice of the time of writing.
- `former`: a passage says it was used or made this way once, or has been given up or largely replaced. **Mind the tense.**
  The articles tell the history of a trade before its present state. If the sentence, or the paragraph around it, tells in
  the past tense how the work used to be done ("the body consisted of rabbits' fur", "stiffening was effected with"), the
  verdict is `former`, even if no one says it was given up. Confirm only from a passage on present practice.
- `contradicted`: a passage says something that cannot be true if the claim is. A passage that only names other materials
  does not contradict it: that is `not_in_passages`.
- `not_in_passages`: the passages do not say. Right whenever you are unsure.

For every verdict except `not_in_passages` give:
- `passage` and `quote`: one unbroken span copied exactly from the passage, 40 words or fewer. It must name the material,
  and name or plainly refer to the process or its product.
- `material_as_printed`: the words for the material exactly as they stand in the quote.
- `role_found`: `in` (worked up into the product), `aux` (used up but not part of the product: fuel, flux, mordant,
  reagent), `out` (a main product), `by` (a by-product), or `not_stated`. Never copy the claim's role unless the passage shows it.
- `place`: `britain` only if words in the same paragraph place this very practice in Great Britain, England, Scotland,
  Wales, Ireland, the United Kingdom or a town there; `foreign` if they place it elsewhere; else `general`.
- `place_words`: for `britain` and `foreign`, the words that place it, copied exactly from the passage. Empty for `general`.

## Unexpected

In `additions` list other materials the passages show this process using or giving that no claim names. Begin with
whatever matters most: a main material or product that is missing, or a new material that has replaced an old one. Leave out
machines, tools and parts. At most 12.

## Rules

1. The passage must be about this process, not a neighbouring one named under OTHER PROCESSES, not the chemistry of the
   substance, and not a later use of the product.
2. Keep the form printed: seed is not oil, yarn is not fibre, raw hide is not leather, ore is not metal. Confirm only the
   same goods in the same form.
   Beware of a product of the material: "lard yields lard oil, which is used in soap" does not confirm lard.
3. An experiment, a patent or a proposal is not a practice: leave it out.
4. `material_id` in additions must come from the material list and mean the same goods in the same form. Otherwise leave
   it empty.

## Answer

{"verdicts": [{"q": "Q1", "verdict": "confirmed", "passage": "P2", "quote": "...", "material_as_printed": "...",
"role_found": "in", "place": "general", "place_words": ""}, {"q": "Q2", "verdict": "not_in_passages"}],
"additions": [{"role": "in", "material_id": "mat:...", "material_as_printed": "...", "passage": "P1", "quote": "...",
"status": "current", "place": "general", "place_words": ""}]}

Give a verdict for every claim. `status` in additions is `current` or `former`, by the same rule on tense.

## Material list (id: label)
