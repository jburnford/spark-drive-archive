# Drafting definitions for the v5 industry ontology

You are drafting SKOS definitions and scope notes for one batch of concepts in a historical ontology of British
industry, 1840–1912: the processes of production (`proc:`) and the raw and intermediate materials they use
(`mat:`). Text-mining readers will use these notes to decide whether a passage in a period source (Ure, Thorpe,
the Britannica, Spons, the 1907 Census of Production, Cd. 6320) is about this concept or a neighbouring one. Write
for that reader: the notes must draw boundaries, not just describe.

Work from your own knowledge of nineteenth-century British industry. This is a knowledge-first draft: the
sources will confirm, date and correct it later.

## Inputs

- Your packet (a Markdown file): each concept with its home trade, the 1907 Census of Production products, census
  occupation headings (1841–1901), the materials linked to it with counts, and a few quotes from period works.
- `existing.tsv`: the 34 definitions already accepted (the seven-process pilot). **They are the style model.**
  Match their length, register and the way exclusion notes name neighbours by id.
- `all_processes.tsv` and `all_materials.tsv`: every id and label, for cross-references.

## Output

A TSV file (tab-separated, UTF-8, header row, one row per concept in your packet, in packet order), columns:

`concept_id	definition	scope_note	exclusion_note	alt_labels	hidden_labels	definition_basis	flag`

- **definition**: one sentence, present tense, saying what the process does (method and product) or what the
  material is (substance, source, form). Period terms first, modern gloss in brackets only if needed
  ("carbonic acid (carbon dioxide)"). No dates of invention, no statistics.
- **scope_note**: what the concept includes: the stages, operations, kinds and products for a process; the forms,
  grades and trade names for a material. Say where method changed across 1840–1912 if it matters for reading
  (millstones to rollers, pot to tank furnace, Leblanc to ammonia-soda), without dating it beyond what you know
  for certain. One to three sentences.
- **exclusion_note**: what it is not, naming each neighbour by its exact id from `all_processes.tsv` or
  `all_materials.tsv` in brackets. Cover the confusions a reader of period text would actually make (the same
  material in a different form; the stage before and after; the same trade name used for a different thing). Only
  ids that exist in the lists. If the neighbour has no id, describe it in words. One to four sentences.
- **alt_labels**: period names a source might print, separated by `; `. Take them from the census headings, the
  trade's printed products, the labels on links, the printed forms and your knowledge of period usage. No modern
  scientific names unless period sources used them. Do not repeat the concept's own label.
- **hidden_labels**: leave EMPTY unless a variant spelling or OCR misreading appears in your packet's printed
  forms or labels. Never invent misreadings.
- **definition_basis**: always begins `proposed (knowledge)`. You may add `; ` and a source only if it is one of the
  quotes in your packet: give its link id and citation as printed there, e.g.
  `proposed (knowledge); R0055 Thorpe 1890 i s.v. AERATED WATERS p. 24`. Never cite a work from memory.
- **flag**: empty, or a short note for the editor when something in the model looks wrong: the process seems to
  be two processes with different raw materials (the materials rule: split only where the parts use different raw
  materials), two concepts seem to be the same thing, a linked material looks misplaced, the label is misleading,
  or you are unsure of the period meaning. Do not change ids or labels yourself; flag instead.

Keep every field on one line: no tabs or newlines inside fields. Do not put quotation marks around fields.

## Rules

- **Britain, 1840–1912.** Define the concept as practised in British works. Mention foreign or colonial practice
  only to exclude it or where the material itself is foreign-grown.
- **Processes are operations, not trades.** A trade (a census heading) may contain several processes; define the
  operation and let the exclusion note send the neighbouring stages to their own ids.
- **Materials by form.** Keep raw, semi-processed and finished forms apart (raw wool / tops / yarn; hides / leather
  undressed / leather). Say in the exclusion note which form is which id.
- **Equipment is not a material.** Machines, furnaces and tools are not inputs; do not list them as scope.
- **No invention.** If you do not know what a period term meant, say so in `flag` and keep the definition general.
  No dates, people, patents or figures you are not sure of.
- Length: definition ≤ 35 words; scope_note ≤ 70; exclusion_note ≤ 80.

When done, check that the file has one row per packet concept, eight fields per row, and that every `proc:` or
`mat:` id you named exists in the lists. Report the counts and your flags in your final message (one line per flag).
