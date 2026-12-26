"""One rule for which sourced links count as evidence of practice in their slice.

Used by build_v5.py (coverage), draft/match_proposals.py (proposal matching) and export_review_bundle.py, so the
coverage table, the draft's statuses and any query agree. A link that does not count stays in the tables and on the
page; it is only kept out of the counts.

A practice said to be declining still counts: less is not none (user, 2026-12-26). It keeps practice = declining, so no
query need read it as plain use; the decline itself is a row of curated_v5_changes.tsv.

A link does not count when:
  - it describes foreign practice (evidence_kind foreign_practice);
  - its text was carried over from a printing before its slice (year_scope "text carried over from WORK (YEAR)",
    YEAR before the slice starts, or no year given). Text first printed inside the slice counts, dated by that first
    printing: an 1842 Britannica passage first printed in 1823 speaks for 1820-69; one first printed in 1810 does not;
  - the passage says the practice was former, failed, proposed or merely possible (column `practice`);
  - the passage describes a period before its slice (year_scope "describing 1800", "1820s (told in 1893)").

The first slice opens with the first Britannica (1768-71), so a 1797 passage that repeats it counts for s1797, dated by
that first printing. What the sources of the time believed about why a practice worked is no part of a link.

Roles are separate from eligibility: role() gives the role a link can confirm. An output with no rank (yield_kind
blank) and a role the reader did not find stated (role_basis "draft") confirm no role of their own: they mark the
slice "other role", never "confirmed".
"""
import re

SLICE_FROM = {"s1797": 1768, "s1840": 1820, "s1890": 1870, "s1907": 1900}
PRACTICE = {"", "former", "failed", "proposed", "possible", "declining"}   # declining: still in use, less than before; it counts
ROLE_BASIS = {"", "draft"}
CARRIED = "text carried over"
_TOLD = re.compile(r"\b(1\d{3})s?\s*\(told in")
_DESCRIBING = re.compile(r"describing\D{0,12}(1\d{3})")
_FIRST_PRINTED = re.compile(r"\((1\d{3})")


def described_year(year_scope):
    """Earliest year the passage describes, when year_scope says it describes an earlier time; else None."""
    m = _TOLD.search(year_scope) or _DESCRIBING.search(year_scope)
    return int(m.group(1)) if m else None


def carried_from(year_scope):
    """Year of the earlier printing named in "text carried over from WORK (YEAR)"; None if not carried or no year."""
    if not year_scope.startswith(CARRIED):
        return None
    years = _FIRST_PRINTED.findall(year_scope)
    return int(years[-1]) if years else None


SLICE_TO = {"s1797": 1819, "s1840": 1869, "s1890": 1899, "s1907": 1912}   # s1907 closes with the Census report (Cd. 6320, 1912)
_YEAR = re.compile(r"\b(1\d{3})(s)?(?:-(\d{2,4}))?(?!\d)")
_CONT = re.compile(r"\b(from|since|after|onwards)\b")


def _span(m):
    """(from, to) of one year match: 1850 -> (1850, 1850); 1850s -> (1850, 1859); 1853-60 -> (1853, 1860)."""
    y = int(m.group(1))
    if m.group(2):
        return y, y + 9
    if m.group(3):
        t = m.group(3)
        return y, int(str(y)[:4 - len(t)] + t)
    return y, y


def printing(link):
    """(from, to) of the printing the link cites (source_year), or (None, None)."""
    m = _YEAR.search(link.get("source_year", "") or "")
    return _span(m) if m else (None, None)


def _clause(c, p):
    """Intervals one clause of year_scope states: [(from, to, continuing)]. from is None for an upper bound only."""
    c = c.strip()
    if not c:
        return []
    if c == "current":
        return [(p[0], p[1], True)]
    yrs = list(_YEAR.finditer(c))
    if not yrs:
        return []
    if re.search(r"\b\d{4}s?\s+to\s+(the\s+)?1\d{3}", c):        # a range: 1841 to 1878
        return [(_span(yrs[0])[0], _span(yrs[-1])[1], False)]
    pre = c[:yrs[0].start()]
    if re.search(r"\bto\s+(the\s+)?$", pre):
        return [(*_span(yrs[0]), False)]                                # to the 1890s: the practice reached them
    if re.search(r"\bbefore\s+(c\.\s*)?$", pre):
        if re.search(r"of late years|last few years|lately|recently", c):
            return [(_span(yrs[0])[1] - 10, _span(yrs[0])[1], False)]  # "of late years" before 1893: the decade before
        return [(None, _span(yrs[0])[1], False)]                       # before 1800: no lower bound
    if _CONT.search(c):
        return [(_span(yrs[0])[0], p[1], True)]                         # from 1864, since 1816, after 1860
    return [(*_span(m), False) for m in yrs]                           # 1861 and 1886, by 1893, c. 1880


def dating(link):
    """Structured dates of a link (round-three review, 2026-12-17). Three questions kept apart:
      printed_from/to    when the cited wording was printed (source_year);
      first_from/to      the earliest printing of the same wording found (carried text), else the cited printing;
      described          when the practice is said to occur, as intervals: stated in year_scope, or inferred from the
                         first printing when the passage speaks of its own time (described_basis says which).
    year_scope is kept as written; these fields are read from it, and from nothing else."""
    ys = (link.get("year_scope", "") or "").strip()
    p = printing(link)
    d = {"printed_from": p[0], "printed_to": p[1], "first_from": p[0], "first_to": p[1], "first_work": "",
         "described": [], "described_basis": ""}
    if ys.startswith(CARRIED):
        m = re.search(r"from (.*)\(([^()]*)\)\s*$", ys)
        yrs = list(_YEAR.finditer(m.group(2))) if m else []
        d["first_from"], d["first_to"] = _span(yrs[-1]) if yrs else (None, None)
        d["first_work"] = m.group(1).strip() if m else ""
        d["described"], d["described_basis"] = [(d["first_from"], d["first_to"], False)], "inferred_from_first_printing"
        return d
    also = re.search(r"text also in the (1\d{3}) edition", ys)
    if also and int(also.group(1)) < (p[0] or 9999):
        d["first_from"] = d["first_to"] = int(also.group(1))
    told = re.search(r"\(told in\D*(1\d{3})", ys)
    text = re.search(r"text (?:c\.\s*|dated |updated to )(1\d{3})", ys)
    desc = re.search(r"describing\s*(.*?)\)?$", ys)
    if text:
        d["described"] = [(int(text.group(1)), int(text.group(1)), False)]
    elif desc:
        d["described"] = _clause(re.sub(r"\(told in[^)]*\)?", "", desc.group(1)), p) or [(None, told and int(told.group(1)) or p[1], False)]
    elif told:
        d["described"] = _clause(ys[:told.start()], p) or [(None, int(told.group(1)), False)]
    else:
        body = re.sub(r"\(text also in the 1\d{3} edition\)|\((?:7th|8th) ed[^)]*\)|\bprinted\b", " ", ys)
        for c in re.split(r";|\band\b", body):
            d["described"] += _clause(re.sub(r"\([^)]*\)", " ", c), p)
    if d["described"]:
        d["described_basis"] = ("stated" if all(f is not None for f, _, _ in d["described"]) else
                                "undated_retrospective" if (told or desc) else "upper_bound_only")
    elif told or desc:
        d["described_basis"] = "undated_retrospective"
    else:
        d["described"], d["described_basis"] = [(d["first_from"], d["first_to"], False)], "inferred_from_first_printing"
    return d


def why_not(link):
    """'' when the link counts for its slice; otherwise the reason it does not. Both bounds of the slice are tested:
    a described interval counts when it lies inside the slice, or when the practice continues to a printing inside
    the slice ("current", "from 1864"); a period that crosses a slice boundary, or one with no lower bound, is held
    back until reviewed."""
    if link.get("evidence_kind") == "foreign_practice":
        return "foreign practice"
    sl = link.get("slice")
    lo_s, hi_s = SLICE_FROM.get(sl), SLICE_TO.get(sl)
    if lo_s is None:
        return "no slice"
    d = dating(link)
    if (link.get("year_scope", "") or "").startswith(CARRIED) and (d["first_from"] is None or d["first_from"] < lo_s):
        return CARRIED
    if link.get("practice") and link["practice"] != "declining":
        return link["practice"] + " practice"
    iv = d["described"]
    if any(f is not None and lo_s <= f and t <= hi_s for f, t, _ in iv):
        return ""
    if any(c and t is not None and lo_s <= t <= hi_s and (f is None or f <= hi_s) for f, t, c in iv):
        return ""
    if iv and all(t is not None and t < lo_s for _, t, _ in iv):
        first = min(f if f is not None else t for f, t, _ in iv)
        return f"describes {first}, before the slice"
    if iv and all(f is not None and f > hi_s for f, _, _ in iv):
        return f"describes {min(f for f, _, _ in iv)}, after the slice"
    if not iv or any(f is None for f, _, _ in iv):
        return "described period not dated"
    return "period crosses the slice boundary"


def counts(link):
    return not why_not(link)


def role(link):
    """in, aux, out or by when the source states it; in?, aux?, out? when the role is not stated."""
    if link["relation"] == "yields":
        return {"main": "out", "by_product": "by"}.get(link.get("yield_kind", ""), "out?")
    r = "aux" if link["relation"] == "uses_as_auxiliary" else "in"
    return r + "?" if link.get("role_basis") == "draft" else r
