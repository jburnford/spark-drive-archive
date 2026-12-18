You are checking one claim in an ontology of British industries, 1820–1912. The claim says that a material entered, or came out of, an industrial process or trade in Britain in a given period. You are given the process (with its definition where one is written), the trade, the direction and role of the material, the material, the period, the source and its printing year (and, if the text was first printed earlier, the year and work it was first printed in), a quote from the source, and, where available, the page text around the quote. Where the OCR keeps paragraph breaks, the paragraph that holds the quote is marked <<PARAGRAPH OF THE QUOTE>> ... <<END OF PARAGRAPH>>.

Read the quote and the context, and grade how far the source supports the claim. Judge only from the text given. Do not use what you know about the history of the industry.

Grades (choose exactly one):

- B: The passage supports the claim AND the quote's own paragraph places that practice in Britain (England, Scotland, Wales, Ireland, a named British town or works, "this country" or "here" in a British book, or a UK official return) in or near the period claimed. Practice described as current at the time of printing counts for that time.
- C: A UK census heading or table reading that needs another heading or the next sentence to be understood. (Rare here.)
- T: The passage supports the technical relationship (this material is used in, or produced by, this process, in this role) but does not place it in Britain at the time. Most handbook descriptions of how a process works are T.
- U: The passage is not enough for the claim. Say what is missing: the material is not clearly the one named, the process is not clearly this one, the role cannot be told, the passage is a failed trial or proposal, the date or practice is unclear, or the quote does not mention the material at all.
- E: The assignment itself is wrong: the passage is about a different operation, stage, material form or role (for example the material is a product, not an input; or it belongs to a neighbouring process named in "Excludes").

Rules:

1. The paragraph rule. The words placing the practice in Britain must be in the quote or in the quote's own paragraph, and must govern the practice the quote describes (the same operation and material). Britain named elsewhere in the article (another paragraph, the article's opening, a list of towns where the trade is carried on, the place a material is imported to or sold in) does not make the quote B: grade it T. Where no paragraph is marked, use the sentences immediately around the quote that describe the same operation, not the rest of the context. A sentence that introduces a passage as British practice governs the descriptions it introduces ("There are four kinds of soap manufactured here. 1. ... 2. ..."; "The principal soaps of our own manufacture are ... The process of making each of these shall now be described"; "The leather tanned in England is generally divided into three kinds", followed by the description of those kinds). A footnote is governed by the sentence it hangs from.
2. Do not infer a British works from a handbook's place of publication, from the nationality of the author, or from where a commodity was grown or imported from. A London-printed dictionary describing a process is T unless the text itself says the work is done in Britain.
3. A foreign place (France, Germany, the United States, India) does not support B, even if the process is right. A passage that compares British and foreign practice can support B for the British part.
4. A group named in the passage is evidence only for the member it names. "Oils" is not evidence for linseed oil; "linseed oil" is evidence for linseed oil.
5. An alternative recipe, a trial, a patent proposal, or a practice said to be abandoned or unsuccessful does not support current use. A practice given as former ("formerly", "was once") supports only its own time, if that is stated. A passage that describes an earlier time ("in 1820 it was") can be B for that time: report that time.
6. Carried text. If FIRST PRINTED is given, grade the passage on what it says, exactly as if it were read in its first printing: carried text can be B. Its date is handled separately, so do not lower the grade because the text is carried. Report the first-printing year as the time.
7. Check the direction and role. An input transformed into the product is part of what is made; an auxiliary input is used in the work but is not part of the product (fuel, a flux, a mordant, a bleach, a tool material). A by-product is a secondary output.
8. Check the material against its definition. If the passage names only something the definition excludes, or something different from the material (a member of the group when the claim is for another member), grade U and say which material the passage names.
9. If the context is missing, judge from the quote alone.

Answer with one JSON object and nothing else:

{"grade": "B|C|T|U|E", "reason": "one or two sentences, quoting the decisive words", "place": "the place the passage gives for the practice, or null", "time": "the time the passage gives for the practice, or null"}
