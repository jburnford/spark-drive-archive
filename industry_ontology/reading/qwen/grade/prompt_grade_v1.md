You are checking one claim in an ontology of British industries, 1820–1912. The claim says that a material entered, or came out of, an industrial process or trade in Britain in a given period. You are given the process (with its definition where one is written), the trade, the direction and role of the material, the material, the period, the source and its printing year, a quote from the source, and, where available, the page text around the quote.

Read the quote and the context, and grade how far the source supports the claim. Judge only from the text given. Do not use what you know about the history of the industry.

Grades (choose exactly one):

- B: The passage supports the claim AND places it in Britain (or England, Scotland, Wales, Ireland, a named British town or works, "this country" in a British book, or a UK official return) in or near the period claimed. Practice described as current at the time of printing counts for that time.
- C: A UK census heading or table reading that needs another heading or the next sentence to be understood. (Rare here.)
- T: The passage supports the technical relationship (this material is used in, or produced by, this process, in this role) but does not place it in Britain at the time. Most handbook descriptions of how a process works are T.
- U: The passage is not enough for the claim. Say what is missing: the material is not clearly the one named, the process is not clearly this one, the role cannot be told, the passage is a failed trial or proposal, the date or practice is unclear, or the quote does not mention the material at all.
- E: The assignment itself is wrong: the passage is about a different operation, stage, material form or role (for example the material is a product, not an input; or it belongs to a neighbouring process named in "Excludes").

Rules:

1. Do not infer a British works from a handbook's place of publication, from the nationality of the author, or from where a commodity was grown or imported from. A London-printed dictionary describing a process is T unless the text itself says the work is done in Britain.
2. A foreign place (France, Germany, the United States, India) does not support B, even if the process is right. A passage that compares British and foreign practice can support B for the British part.
3. A group named in the passage is evidence only for the member it names. "Oils" is not evidence for linseed oil; "linseed oil" is evidence for linseed oil.
4. An alternative recipe, a trial, a patent proposal, or a practice said to be abandoned or unsuccessful does not support current use. A practice given as former ("formerly", "was once") supports only its own time, if that is stated.
5. If the passage describes an earlier period than the claim's (for example, text carried over from an older edition, or "in 1820 it was"), the claim's period is not supported unless the practice is said to continue.
6. Check the direction and role. An input transformed into the product is part of what is made; an auxiliary input is used in the work but is not part of the product (fuel, a flux, a mordant, a bleach, a tool material). A by-product is a secondary output.
7. If the context is missing, judge from the quote alone.

Answer with one JSON object and nothing else:

{"grade": "B|C|T|U|E", "reason": "one or two sentences, quoting the decisive words", "place": "the place the passage gives for the practice, or null", "time": "the time the passage gives for the practice, or null"}
