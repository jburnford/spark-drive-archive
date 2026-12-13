"""Test the draft industry list on the two sources it has to serve: the OS map's works labels
(swipe-map layers) and the directory industrial sites.

For each industry it counts the OS works and directory sites whose own words match it, shows
how the swipe-map types spread across the new industries, and lists what is left unmatched.
Directory figures are counts only; no directory rows are written (they are CC BY-NC).

Usage: test_draft_industry_list.py --list draft_industry_list.tsv
       --records london_industry_records.tsv --dir-sites directory_industry_sites.tsv
       --out DRAFT_INDUSTRY_TEST.md
"""
import argparse, re, sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from compare_directory_industry import norm_trade  # noqa: E402


def matcher(T):
    rules = [(r.industry_id, re.compile(r.pattern), re.compile(r.exclude) if r.exclude else None)
             for r in T.itertuples()]

    def match(text):
        # "Brush Manufactory" is a brush works; the patterns name works, makers and manufacturers
        text = re.sub(r"\bmanufactor(y|ies)\b", "works", text)
        out = []
        for iid, pat, exc in rules:
            if pat.search(text) and not (exc and exc.search(text)):
                out.append(iid)
        return out
    return match


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True)
    ap.add_argument("--records", required=True)
    ap.add_argument("--dir-sites", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    T = pd.read_csv(a.list, sep="\t", keep_default_na=False)
    match = matcher(T)
    label = dict(zip(T.industry_id, T.label))

    # OS works: the label (and the coder's Products field) decides
    R = pd.read_csv(a.records, sep="\t", keep_default_na=False, dtype=str)
    R = R[R.map_type != "Error"]
    R["text"] = (R.map_name + " " + R.products_field).str.lower().str.replace("`", "'")
    R["inds"] = R.text.map(match)
    # where the label names no process, the coder's type is the only lead
    by_type = defaultdict(Counter)
    for r in R[R.inds.map(len) > 0].itertuples():
        for i in r.inds:
            by_type[r.map_type][i] += 1
    default = {t: c.most_common(1)[0][0] for t, c in by_type.items()
               if c.most_common(1)[0][1] >= 0.6 * sum(c.values())}
    R["via"] = ["label" if i else ("type" if default.get(t) else "none") for i, t in zip(R.inds, R.map_type)]
    R["inds"] = [i if i else ([default[t]] if default.get(t) else []) for i, t in zip(R.inds, R.map_type)]

    # directory sites
    S = pd.read_csv(a.dir_sites, sep="\t", keep_default_na=False, low_memory=False)
    S = S[S.in_os_area.astype(str) == "True"]
    S["text"] = [norm_trade(t) + (" " + norm_trade(e) if tier == "works" else "")
                 for t, e, tier in zip(S.trade, S.entry_text, S.tier)]
    S["inds"] = S.text.map(match)

    rows = []
    for r in T.itertuples():
        i = r.industry_id
        os65 = R[(R.edition == "1865") & R.inds.map(lambda x: i in x)]
        os93 = R[(R.edition == "1893") & R.inds.map(lambda x: i in x)]
        d = S[S.inds.map(lambda x: i in x)]
        rows.append(dict(sector=r.sector, industry=r.label, oe18=r.oe18, relation=r.oe18_relation,
                         os1865=len(os65), os1893=len(os93), os1893_by_label=int((os93.via == "label").sum()),
                         dir_works=int((d.tier == "works").sum()), dir_factory_trade=int((d.tier == "process").sum()),
                         dir_workshop=int(d.tier.isin(["workshop", "light"]).sum())))
    C = pd.DataFrame(rows)

    def share(df, col="inds"):
        n = len(df)
        k = df[col].map(len)
        return n, int((k >= 1).sum()), int((k > 1).sum()), int((k == 0).sum())

    L = []
    L.append("# Draft industry list: test on the OS labels and the directory\n")
    L.append(f"Built by `scripts/test_draft_industry_list.py` from `{Path(a.list).name}` "
             f"({len(T)} industries in {T.sector.nunique()} sectors). Directory figures are counts only.\n")
    n, one, multi, none = share(R)
    nl = int((R.via == "label").sum()); nt = int((R.via == "type").sum())
    L.append(f"- **OS works** (both editions): {n:,}. Matched by their own label {nl:,} "
             f"({nl / n:.0%}); by the coder's type where the label names no process {nt:,}; "
             f"unplaced {none:,}. Labels matching two industries: {multi:,}.")
    for t in ("works", "process", "workshop", "light"):
        n, one, multi, none = share(S[S.tier == t])
        L.append(f"- **Directory {t}**: {n:,}; matched {one:,} ({one / max(n, 1):.0%}), two industries {multi:,}, unmatched {none:,}.")
    L.append("")
    for sec, g in C.groupby("sector", sort=False):
        L.append(f"## {sec}\n")
        L.append("| Industry | OE 18 | OS 1865–75 | OS 1893–95 (by label) | Dir. named works | Dir. factory trade | Dir. workshop |")
        L.append("|---|---|---:|---:|---:|---:|---:|")
        for r in g.itertuples():
            oe = "—" if r.oe18 == "none" else f"{r.oe18.replace('oe:ind_', '')} ({r.relation})"
            L.append(f"| {r.industry} | {oe} | {r.os1865} | {r.os1893} ({r.os1893_by_label}) | "
                     f"{r.dir_works} | {r.dir_factory_trade} | {r.dir_workshop} |")
        L.append("")
    L.append("## Swipe-map types against the draft list\n")
    L.append("Where each coder type's labels fall (labels that name a process only). "
             "`→` marks the default used for a generic label of that type.\n")
    L.append("| Swipe type | Works | Spread over draft industries |")
    L.append("|---|---:|---|")
    for t, c in sorted(by_type.items(), key=lambda kv: -sum(kv[1].values())):
        tot = int((R.map_type == t).sum())
        parts = ", ".join(f"{'→ ' if default.get(t) == i else ''}{label[i]} {k}" for i, k in c.most_common(6))
        L.append(f"| {t} | {tot} | {parts} |")
    no = sorted(set(R.map_type) - set(by_type))
    if no:
        L.append(f"| {', '.join(no)} | {int(R.map_type.isin(no).sum())} | no label names a process |")
    L.append("")
    L.append("## OS labels left unplaced\n")
    un = R[R.inds.map(len) == 0]
    L.append(", ".join(f"{k} ({v})" for k, v in Counter(un.map_name).most_common(60)))
    L.append("")
    L.append("## OS labels matching two or more industries\n")
    mu = R[(R.via == "label") & (R.inds.map(len) > 1)]
    L.append(", ".join(f"{k} → {' + '.join(label[i] for i in ii)}" for k, ii in
                       sorted({(m, tuple(i)) for m, i in zip(mu.map_name, mu.inds)})[:60]))
    L.append("")
    L.append("## Directory trades left unmatched (named works and factory trades)\n")
    ud = S[(S.inds.map(len) == 0) & S.tier.isin(["works", "process"])]
    L.append(", ".join(f"{k} ({v})" for k, v in Counter(ud.trade.str.lower().str.strip(" .,")).most_common(50)))
    Path(a.out).write_text("\n".join(L) + "\n")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
