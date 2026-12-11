"""Keeps the two curated tables that carry uk-trade-db's printed labels to this layer's concepts up to date:

  curated_uktrade_article_groups.tsv    article_key, article_example, group, basis, reason
  curated_uktrade_label_crosswalk.tsv   group_key, article_key, unit, printed_example, lines, concept_id,
                                        concept_label, relation, ledger_heading, basis, reason

Rows with basis 'curated' are written by hand and are never touched (a hand row with an empty group, or with
relation 'none', keeps a label out). The other rows are made here by rules that look at words and units only, never
at figures, and are rewritten on each run:

  article groups, basis 'ledger_group': the article, put under a group of the ledger, is word for word one ledger
      heading of 1870-1899 with one concept, and under no other group is it a ledger heading. Such an article
      names its own group, so a row that carries it under any other heading was filed by a stale heading.
  crosswalk, basis 'same_words': the repaired printed label (group and article) has the same words as a ledger
      heading of 1870-1899 with one concept (relation: that heading's own relation to its concept, and the heading
      is named as the line it is compared with), or as a label of that concept in Layer 1's registry (relation
      exact). A printed unit that measures something else than every unit the ledger gives the heading is a reason
      to doubt the label, and the row is written with relation 'none'.
  crosswalk, basis 'same_words', relation 'same_heading': the label has the same words as a ledger heading of
      1870-1899 that has no concept yet; it is compared with the ledger lines of that heading only.

Labels that reach no concept are listed, most frequent first, in cust4_uktrade_labels_unmapped.tsv with the nearest
ledger headings by shared words, for curating by hand.

Run: python3 scripts/build_uktrade_label_crosswalk.py
"""
import csv
import gzip
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import cust4_uktrade_labels as U  # noqa: E402

OBS = U.OUT / "cust4_observations.tsv.gz"
REGISTRY = ROOT / "human_trade" / "layer1_human" / "grounding" / "htc_id_registry.tsv"
UNMAPPED = U.OUT / "cust4_uktrade_labels_unmapped.tsv"
AG_COLS = ["article_key", "article_example", "group", "keep_under", "basis", "reason"]
XW_COLS = ["group_key", "article_key", "unit", "printed_example", "lines", "concept_id", "concept_label", "relation",
           "ledger_heading", "basis", "reason"]


def ledger_vocabulary():
    """The mapped ledger headings of the comparison years by word signature, and the ledger years."""
    heads = defaultdict(lambda: {"n": 0, "units": Tally(), "concepts": Tally(), "rel": Tally(),
                                 "wording": Tally(), "groups": Tally()})
    bare = defaultdict(lambda: {"n": 0, "units": Tally(), "wording": Tally()})  # headings with no concept yet
    years = set()
    with gzip.open(OBS, "rt", encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter="\t"):
            if r["row_kind"] != "entry" or not ("1868" <= r["year"] <= "1900"):
                continue
            years.add(int(r["year"]))
            if not r["concept_id"]:
                if U.sig(r["heading_full"]):
                    bare[U.sig(r["heading_full"])]["n"] += 1
                    bare[U.sig(r["heading_full"])]["units"][U.unit_key(r["unit_norm"])] += 1
                    bare[U.sig(r["heading_full"])]["wording"][r["heading_full"]] += 1
                continue
            h = heads[U.sig(r["heading_full"])]
            h["n"] += 1
            h["units"][U.unit_key(r["unit_norm"])] += 1
            h["concepts"][(r["concept_id"], r["concept_label"])] += 1
            h["rel"][r["mapping_relation"]] += 1
            h["wording"][r["heading_full"]] += 1
            h["groups"][r["commodity_group_as_printed"]] += 1
    return heads, {k: v for k, v in bare.items() if k not in heads}, sorted(years)


class Tally(Counter):
    """A Counter whose commonest key does not depend on the order things were read in (ties go to the first in
    sorted order), so the generated rows are the same on every run."""

    def top(self):
        return min(self.items(), key=lambda t: (-t[1], sorted(t[0]) if isinstance(t[0], frozenset) else t[0]))[0]


def write(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def article_groups(rows, heads):
    hand = [r for r in U.read_tsv(U.ARTICLE_GROUPS) if r["basis"] == "curated"] if U.ARTICLE_GROUPS.exists() else []
    held = {r["article_key"] for r in hand}
    by_group = defaultdict(set)  # ledger group -> heading signatures under it
    for s, h in heads.items():
        for g in h["groups"]:
            if g.strip():
                by_group[g].add(s)
    arts, seen = defaultdict(Tally), defaultdict(set)
    for r in rows:
        if r["article"] and U.lkey(r["country"]) != "total":
            arts[U.lkey(r["article"])][r["article"]] += 1
            seen[U.lkey(r["article"])].add(U.lkey(r["group"]))
    names = U.load_group_names()
    cls = {}  # a ledger group wording -> the first wording of its class
    for wordings in names.values():
        for w in wordings:
            cls.setdefault(U.sig(w), U.sig(wordings[0]))

    def klass(g):  # the class of a printed group key or a ledger group wording
        w = names.get(U.lkey(g))
        return cls.get(U.sig(w[0]), U.sig(w[0])) if w else cls.get(U.sig(g), U.sig(g))

    def keep_under(a, group, target):
        """Printed groups the article is left under: the ledger has, in that group, a longer heading with the
        article's words (Drugs has 'Bark, Peruvian'), so the printed group may be right and the article a short
        form of that heading rather than the heading of the group named here."""
        kept = []
        for pg in sorted(seen[a]):
            if not pg or klass(pg) == klass(group):
                continue
            for w in names.get(pg, []) + [pg]:
                base = U.sig(a) | U.sig(w)
                if any(s > base and s != target and any(klass(g) == klass(pg) for g in heads[s]["groups"])
                       for s in heads):
                    kept.append(pg)
                    break
        return " | ".join(kept)

    out = list(hand)
    for a, ex in sorted(arts.items()):
        if a in held or a in U.REGION_ARTICLES:
            continue
        sa = U.sig(a)
        found = {(g, sa | U.sig(g)) for g, sigs in by_group.items() if (sa | U.sig(g)) in sigs}
        classes = {cls.get(U.sig(g), U.sig(g)) for g, _ in found}
        if found and (len(classes) == 1 or len({s for _, s in found}) == 1):
            group = Tally({g: heads[s]["groups"][g] for g, s in found}).top()
            s = Tally({s: heads[s]["n"] for _, s in found}).top()
            out.append({"article_key": a, "article_example": ex.top(), "group": group,
                        "keep_under": keep_under(a, group, s), "basis": "ledger_group",
                        "reason": f"Under this group it is the ledger heading '{heads[s]['wording'].top()}'"
                                  f"; under no other group is it a ledger heading."})
    write(U.ARTICLE_GROUPS, AG_COLS, out)
    return out


def crosswalk(rows, heads, bare, years):
    hand = [r for r in U.read_tsv(U.LABEL_CROSSWALK) if r["basis"] == "curated"] if U.LABEL_CROSSWALK.exists() else []
    held = {(r["group_key"], r["article_key"], r["unit"]) for r in hand}
    registry = defaultdict(set)
    reg_label = {}
    for r in U.read_tsv(REGISTRY):
        registry[U.sig(r["commodity_as_printed"])].add(r["concept_id"])
        reg_label.setdefault(r["concept_id"], r["commodity_as_printed"])
    labels = defaultdict(lambda: {"n": 0, "ex": Tally()})
    for r in rows:
        if r["year"] in years and not r["skip"] and U.lkey(r["country"]) != "total":
            d = labels[(U.lkey(r["group"]), U.lkey(r["article"]), U.unit_key(r["unit"]))]
            d["n"] += 1
            d["ex"][f'{r["group"] or ""} / {r["article"] or ""}'.strip(" /")] += 1
    names = U.load_group_names()
    out, unmapped = list(hand), []
    for (g, a, u), d in sorted(labels.items(), key=lambda t: (t[0][0], t[0][1], t[0][2])):
        if (g, a, u) in held or (g, a, "*") in held:
            continue
        s = U.sig(f"{g} {a}")
        row = {"group_key": g, "article_key": a, "unit": u, "printed_example": d["ex"].top(),
               "lines": d["n"], "basis": "same_words"}
        # the label's own words, then the article under each ledger wording of its group
        tries = [s] + [U.sig(a) | U.sig(w) for w in names.get(g, [])]
        found = [t for i, t in enumerate(tries) if t in heads and t not in tries[:i]]
        h = heads.get(s)
        if found:
            concepts = sorted({c for t in found for c in heads[t]["concepts"]})
            rels = {heads[t]["rel"].top() for t in found}
            wordings = [heads[t]["wording"].top() for t in found]
            units = {k for t in found for k in heads[t]["units"]}
            rel = "exact" if rels == {"exact"} and len(concepts) == 1 else \
                next((x for x in ("narrower", "broader") if x in rels), "narrower")
            row.update(concept_id=" | ".join(c for c, _ in concepts), concept_label=" | ".join(l for _, l in concepts),
                       relation=rel, ledger_heading=" | ".join(wordings),
                       reason="Same words as the ledger heading " + " / ".join(f"'{w}'" for w in wordings) +
                              ("" if s in found else " (the article under the ledger's wording of the group)") +
                              ("; the ledger files it under more than one concept." if len(concepts) > 1 else "."))
            if all(U.units_conflict(u, lu) for lu in units):
                row.update(relation="none", reason=row["reason"] + f" But the printed unit ({u}) measures something "
                           f"else than the ledger's ({', '.join(k or 'none' for k in sorted(units))}): not mapped.")
            out.append(row)
        elif s in bare and not h and not registry.get(s):
            # the label is word for word a ledger heading that has no concept yet: compared by that heading alone
            b = bare[s]
            w = b["wording"].top()
            row.update(concept_id="", concept_label="", relation="same_heading", ledger_heading=w,
                       reason=f"Same words as the ledger heading '{w}', which has no concept yet; compared with "
                              f"that heading only.")
            if all(U.units_conflict(u, lu) for lu in b["units"]):
                row.update(relation="none", reason=row["reason"] + f" But the printed unit ({u}) measures something "
                           f"else than the ledger's ({', '.join(k or 'none' for k in sorted(b['units']))}): not mapped.")
            out.append(row)
        elif len(registry.get(s, ())) == 1 and not h:
            cid = next(iter(registry[s]))
            row.update(concept_id=cid, concept_label=reg_label[cid], relation="exact", ledger_heading="",
                       reason=f"Same words as a label of this concept in Layer 1's registry.")
            out.append(row)
        else:
            unmapped.append((d["n"], g, a, u, d["ex"].top(), s))
    write(U.LABEL_CROSSWALK, XW_COLS, out)
    # the nearest ledger headings by shared words, for the hand
    unmapped.sort(key=lambda t: -t[0])
    lines = []
    for n, g, a, u, ex, s in unmapped:
        near = sorted(((len(s & hs) / len(s | hs), hs) for hs in heads if s & hs), key=lambda t: -t[0])[:3]
        lines.append({"lines": n, "group_key": g, "article_key": a, "unit": u, "printed_example": ex,
                      "nearest_ledger_headings": " | ".join(
                          f"{heads[hs]['wording'].top()} "
                          f"[{'/'.join(sorted(c[0] for c in heads[hs]['concepts']))} "
                          f"{heads[hs]['rel'].top()} "
                          f"{','.join(k or '-' for k, _ in heads[hs]['units'].most_common(2))}] {sc:.2f}"
                          for sc, hs in near if sc >= 0.34)})
    write(UNMAPPED, ["lines", "group_key", "article_key", "unit", "printed_example", "nearest_ledger_headings"], lines)
    return out, unmapped


def main():
    heads, bare, years = ledger_vocabulary()
    rows = U.read_printed(years)
    origins = U.Origins()
    U.apply_group_repairs(rows)
    U.apply_group_aliases(rows)
    U.apply_region_articles(rows, origins.stands_alone)
    ag = article_groups(rows, heads)
    U.apply_article_groups(rows)
    U.flag_repeated_labels(rows)
    xw, unmapped = crosswalk(rows, heads, bare, set(years))
    c = Tally((r["basis"], r["relation"]) for r in xw)
    print(f"article groups: {len(ag):,} ({Tally(r['basis'] for r in ag)})")
    print(f"crosswalk rows: {len(xw):,} " + ", ".join(f"{b} {r} {n:,}" for (b, r), n in sorted(c.items())))
    print(f"lines mapped: {sum(int(r['lines'] or 0) for r in xw if r['relation'] != 'none'):,}; "
          f"labels left: {len(unmapped):,} ({sum(t[0] for t in unmapped):,} lines)")


if __name__ == "__main__":
    main()
