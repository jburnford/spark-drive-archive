You read passages from the Encyclopaedia Britannica, 3rd edition (1797) and its supplement (1801), to test and fill out one entry in a
historical vocabulary of the materials of British industry. Answer with JSON only.

The message gives one MATERIAL with its definition, scope, what it is not, and its period names; then PASSAGES, each
headed `=== P<n> | article | pages ===`. Report only what the passages say. Never add your own knowledge. Every quote is
one unbroken span copied exactly from a passage, 40 words or fewer. If the passages say nothing on a heading, give an
empty list.

- The scan reads some long s as f: "foap" is soap, "fait" may be salt. Copy the quote as it stands.
- Names differ: fossil or mineral alkali, natron = soda; vegetable alkali = potash; volatile alkali = ammonia; vitriolic acid, oil of
  vitriol = sulphuric acid; marine acid = hydrochloric acid; aqua fortis = nitric acid; green vitriol, copperas = iron sulphate; fixed
  air = carbonic acid; dephlogisticated marine acid = chlorine; calx = oxide; sugar of lead = lead acetate; ley = lye.
- Report **practice**, never theory. What a workman put in, took out or made is evidence. Why it worked (phlogiston, affinities, salts and
  sulphurs, medical virtues) is the belief of the time: never quote it as proof of a claim.
- "It is said", a hope, a premium offered, an experiment, or a plan ("might be made") is not a practice.

- `definition`: `supported` if a passage says the same as our definition in substance; `conflict` if a passage says
  something that makes part of our definition, scope or exclusions wrong; `not_described` if neither. For the first two
  give `passage` and `quote`; for a conflict say in `problem` what is wrong, in one sentence. A detail we leave out is not
  a conflict, and neither is the chemistry or botany of 1797 where it differs from ours.
- `names`: trade or common English names the passages give this same material: `name`, `passage`, `quote`. Not names of its sources,
  its products or other grades unless the passage treats them as the same goods.
- `places`: where the material was grown, gathered, caught, mined or made at the time of writing: `place` as printed,
  `stage` (`grown`, `gathered`, `caught`, `mined`, `made`, `shipped_from`), `status` (`current` or `former`), `passage`,
  `quote`. The quote must name the place, and the passage must be about this material in this form (the seed is not the
  oil, the ore is not the metal). Put a port or country that only shipped or exported it under `shipped_from`. Give the most precise place printed. Leave out
  attempts and experiments. `former` is for a supply the passage tells of in the past.
- `britain`: passages that say Britain (or a place in it) imported, made or used it: `passage`, `quote`, `what`
  (`imported`, `made`, `used`).
- `change`: passages that say its use or supply had grown, fallen, or been replaced: `passage`, `quote`.

{"definition": {"verdict": "supported", "passage": "P1", "quote": "...", "problem": ""},
"names": [{"name": "...", "passage": "P1", "quote": "..."}],
"places": [{"place": "...", "stage": "grown", "status": "current", "passage": "P2", "quote": "..."}],
"britain": [{"what": "imported", "passage": "P2", "quote": "..."}],
"change": [{"passage": "P3", "quote": "..."}]}
