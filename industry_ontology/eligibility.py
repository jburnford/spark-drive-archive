"""One rule for which sourced links count as evidence of practice in their slice.

Used by build_v5.py (coverage), draft/match_proposals.py (proposal matching) and export_review_bundle.py, so the
coverage table, the draft's statuses and any query agree. A link that does not count stays in the tables and on the
page; it is only kept out of the counts.

A link does not count when:
  - it describes foreign practice (evidence_kind foreign_practice);
  - its text was carried over from a printing before its slice (year_scope "text carried over from WORK (YEAR)",
    YEAR before the slice starts, or no year given). Text first printed inside the slice counts, dated by that first
    printing: an 1842 Britannica passage first printed in 1823 speaks for 1820-69; one first printed in 1810 does not;
  - the passage says the practice was former, failed, proposed or merely possible (column `practice`);
  - the passage describes a period before its slice (year_scope "describing 1800", "1820s (told in 1893)").

Roles are separate from eligibility: role() gives the role a link can confirm. An output with no rank (yield_kind
blank) and a role the reader did not find stated (role_basis "draft") confirm no role of their own: they mark the
slice "other role", never "confirmed".
"""
import re

SLICE_FROM = {"s1840": 1820, "s1890": 1870, "s1907": 1900}
PRACTICE = {"", "former", "failed", "proposed", "possible"}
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


def why_not(link):
    """'' when the link counts for its slice; otherwise the reason it does not."""
    if link.get("evidence_kind") == "foreign_practice":
        return "foreign practice"
    ys = link.get("year_scope", "") or ""
    if ys.startswith(CARRIED):
        y = carried_from(ys)
        if y is None or link.get("slice") not in SLICE_FROM or y < SLICE_FROM[link["slice"]]:
            return "text carried over"
    if link.get("practice"):
        return link["practice"] + " practice"
    y = described_year(ys)
    if y is not None and link.get("slice") in SLICE_FROM and y < SLICE_FROM[link["slice"]]:
        return f"describes {y}, before the slice"
    return ""


def counts(link):
    return not why_not(link)


def role(link):
    """in, aux, out or by when the source states it; in?, aux?, out? when the role is not stated."""
    if link["relation"] == "yields":
        return {"main": "out", "by_product": "by"}.get(link.get("yield_kind", ""), "out?")
    r = "aux" if link["relation"] == "uses_as_auxiliary" else "in"
    return r + "?" if link.get("role_basis") == "draft" else r
