"""Pilot regrade under the paragraph rule (decided 2026-12-18). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/paragraph_rule_regrade.py   (after carry_reconcile.py, before review_history.py)

The rule. B needs the words that place a practice in Britain to be in the quote or in its own paragraph, and to govern
the operation and material the quote describes. A sentence that introduces a passage as British practice ("There are
four kinds of soap manufactured here", "The principal soaps of our own manufacture ... The process of making each of
these shall now be described", "Varieties of Leather.—The leather tanned in England ...") governs the descriptions it
introduces; a footnote is governed by the sentence it hangs from. Britain named elsewhere in the article (another
paragraph, another page, a yard described before, the country a material is imported into) gives T.

Carried text is graded on its place alone, as Astra's codebook has it ("Carry excludes the later date independently of
the grade"): the period it speaks for comes from its first printing (eligibility.dating), and the slice rule keeps it
out of a later slice. The pilot had graded some carried passages T for being carried and others B (E779 T and E780 B
on the same 1810 list); they are made consistent here.

Read by Claude against the quote and its page, for the 78 pilot links on which Qwen (prompts v1 and v2) disagreed with
the current grade, or whose text is carried; 24 grades change (18 T to B, 6 B to T). Round paragraph_rule_20261218.
"""
import csv
import sys
from pathlib import Path

ONT = Path(__file__).resolve().parents[1]
CUR = ONT / "curated"
sys.path.insert(0, str(ONT))
import reviews  # noqa: E402

ROUND = "paragraph_rule_20261218"
WHO = "claude-opus-5-5 (Claude)"
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))

S_SOAP_1810 = "in the list introduced by 'In Britain ... There are four kinds of soap manufactured here'"
S_SOAP_1797 = ("in the descriptions introduced by 'The principal soaps of our own manufacture are the soft, the hard, "
               "and the ball soap. The process of making each of these shall now be described'")
CARRIED = "; carried text, dated by its first printing"
REGRADE = {
    # T -> B: the quote or its governing sentence places the practice in Britain
    "E012": ("B", "'The oil employed for making soft soap in this country is whale oil'" + CARRIED),
    "E778": ("B", "item 1 " + S_SOAP_1810 + CARRIED),
    "E779": ("B", "item 3 " + S_SOAP_1810 + CARRIED),
    "E1232": ("B", "item 3 " + S_SOAP_1810 + CARRIED),
    "E819": ("B", "hard soap, " + S_SOAP_1797 + CARRIED),
    "E820": ("B", "graining hard soap with salt, " + S_SOAP_1797 + CARRIED),
    "E1231": ("B", "hard soap, " + S_SOAP_1797 + CARRIED),
    "E822": ("B", "green soft soap (as E821), " + S_SOAP_1797 + CARRIED),
    "E823": ("B", "green soft soap (as E821), " + S_SOAP_1797 + CARRIED),
    "E1183": ("B", "in the section opened by 'Varieties of Leather.—The leather tanned in England is generally divided "
                   "into three kinds', which the butt and its head skin describe"),
    "E1224": ("B", "the sentence after 'The leather tanned in England is generally divided by the manufacturer into "
                   "three kinds', describing the butt it names"),
    "E1236": ("B", "'The leather tanned in England'" + CARRIED),
    "R1769": ("B", "the article's opening paragraph: 'This art has been practised for many centuries in Britain'"
                   + CARRIED),
    "E827": ("B", "the yellow-soap passage, whose lye is made in the soda vats, says 'The great soaperies of "
                  "Lancashire and Cheshire ... produce most of the yellow soap made in England'"),
    "R0005": ("B", "liquorice roots 'are also employed in brewing, and are pretty extensively grown for these purposes "
                   "in some parts of England'"),
    "R1715": ("B", "'Soft soaps are usually made in this country' and 'as in Great Britain'" + CARRIED),
    "R1963": ("B", "'The ingredients used in the manufacture of English beer are ... hops, and yeast'" + CARRIED),
    "R2287": ("B", "'The ingredients used in the manufacture of English beer are ... hops and yeast'"),
    # B -> T: Britain is named outside the quote's paragraph, or only as the country a material is imported into
    "E1228": ("T", "'now imported for the purpose' names no country; the yard placed earlier in the article (Nailsea) "
                   "is another passage. British use of valonia is E1197"),
    "E1229": ("T", "'now imported for the purpose' names no country; the yard placed earlier in the article (Nailsea) "
                   "is another passage. British use of terra japonica is E1199"),
    "E1254": ("T", "Ure's KELP paragraph names no place; the Skye specimens are on another page"),
    "E1255": ("T", "Ure's KELP paragraph names no place; the Skye specimens are on another page"),
    "E202": ("T", "the Spanish ore is 'now imported in large quantities'; its smelting is not placed (the Northamptonshire "
                  "and Lincolnshire sentence is about another brown haematite)"),
    "E847": ("T", "the alum-making passage names no place for the works that take the soap-makers' muriate of potash"),
}


def main():
    if ROUND not in reviews.ROUND_ORDER:
        sys.exit(f"add {ROUND} to reviews.ROUND_ORDER first")
    cur = reviews.current()
    rv = rd(CUR / "curated_v5_link_reviews.tsv"); cols = list(rv[0].keys())
    done = {r["link_id"] for r in rv if r["review_round"] == ROUND}
    n = 0
    for lid, (grade, finding) in REGRADE.items():
        if lid in done:
            continue
        before = cur[lid]["grade"]
        if before == grade:
            sys.exit(f"{lid}: already {grade}; nothing to regrade")
        rv.append({c: "" for c in cols} | {
            "link_id": lid, "process_id": cur[lid]["process_id"], "review_round": ROUND, "reviewer": WHO,
            "reviewed_on": "2026-12-18", "grade": grade, "finding": f"paragraph rule ({before} to {grade}): {finding}",
            "action": "regrade of the current record", "method": "model_reviewed", "target_version": ""})
        n += 1
    with open(CUR / "curated_v5_link_reviews.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rv)
    print(f"review events {len(rv)}; paragraph-rule regrades added {n} of {len(REGRADE)}")


if __name__ == "__main__":
    main()
