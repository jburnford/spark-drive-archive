# Human grading of the v5 holdout

`holdout_v1` (300 links, frozen 2026-12-18) is graded blind by four people: the project lead and three students. Their
grades give the published accuracy of the pipeline (Qwen first pass, Claude review). No held-out link gets a review
event until the humans have graded it (release test 15).

| File | What it does |
|---|---|
| `make_holdout.py` | drew the holdout (do not rerun; a new draw is `holdout_v2`) |
| `make_packet.py` | builds one grader's packet: a self-contained HTML page and its key |
| `packet_template.html` | the page: claim, definitions, quote, the page around it with the quote highlighted, codebook |
| `assign_students.py` | splits the holdout among the graders and builds their packets |
| `score_packets.py` | scores returned answers: against the expert, between students, and the pipeline against humans |

Packets hold OCR excerpts and keys map item numbers to links: both stay outside the repository
(`reviews/2026-12-13/industry_ontology/session_20261218/packets/`). Graders see item numbers only, never link ids,
grades or our place and period notes, so they cannot look an answer up in the published data.

## Rounds

1. **Round 0 (expert, 40 links).** `make_packet.py --grader NAME --draw-round0 40 --out DIR` draws 24 links from the
   probability sample and 16 hard cases (two of each hard category, four census rows) and builds the packet. The
   expert grades them and records, for each, the knowledge used beyond the passage. That tells us whether students can
   grade without it.
2. **Round 1 (all four).** `assign_students.py --students "EXPERT,A,B,C" --expert "EXPERT" --anchor DIR/round0_links.txt
   --out DIR`. The three students grade the round-0 links too (the anchor); the other 260 links are shared out, with the
   54 remaining double-scored links spread over all six pairs. Each grader does about 118 links in all.
3. **Return.** Each grader clicks "Export answers (TSV)" and sends the file back. Answers also save in the browser as
   they go; "Load saved TSV" restores them on another machine.
4. **Score.** `score_packets.py DIR --expert "EXPERT"`: grades, knowledge used and time per grader; agreement and kappa
   against the expert; kappa on the double-scored links. Add `--pipeline GRADES.tsv` (link_id, grade) once the pipeline
   has graded the holdout, for B precision and recall weighted by selection probability (hard cases apart).

## The page

One item at a time: the claim (process with its definition, trade, direction and role, material with its definition,
period, source, printing and first printing), the quote, and the page around it with the quote highlighted. The grader
picks B, C, T, U, E or undecided (keys B C T U E ?), writes the reason, the place and time the passage gives, the
knowledge used beyond the passage (none, some, essential, and what), and confidence. The codebook and rules are behind
"Codebook (?)". Time on each item is recorded.
