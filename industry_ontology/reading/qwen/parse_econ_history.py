#!/usr/bin/env python3
"""Check Qwen's answers for the Economist's annual reviews, or the Board of Trade Journal, and write the findings that hold.

    python3 industry_ontology/reading/qwen/parse_econ_history.py raw.jsonl [--sections S.jsonl] [--out findings.tsv]

A finding is kept only if its quote stands word for word in the section (case, markup, spacing and punctuation aside) and its kind is
known. The page comes from where the quote stands, not from the model. `good_in_quote` says whether the good is named in the quote,
its paragraph or only elsewhere in the section: the last are the ones to doubt. Everything here is a machine first pass, not a finding.

For the Journal (--sections build/botj/sections.jsonl) item_id and item_source name the printed item the quote stands in and whom it quotes,
as sorted by parse_board_of_trade_journal.py; said_by is the model's reading. Compare them before counting two reports as two witnesses.
"""
import argparse, csv, json, re, sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
KINDS = {"supply_shift", "substitution", "use", "process", "obstacle", "holding_on",
         "supply_change", "opening", "rule", "labour", "route"}   # the last five: whole issues only (prompt_econ_articles.md)
FIELDS = ["finding_id", "volume_id", "review_year", "page", "kind", "good", "other", "direction", "places", "used_in", "cause", "extent",
          "time", "certainty", "good_in_quote", "quote", "issue_date", "item_id", "item_source", "said_by", "span"]


def words(s):
    return re.findall(r"[a-z0-9]+", re.sub(r"\$.*?\$|<[^>]+>", " ", s.lower().replace("’", "'").replace("'", "")))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("raw"); ap.add_argument("--sections", default=str(ROOT / "build/econ_history/sections.jsonl"))
    ap.add_argument("--out", default="")
    a = ap.parse_args()
    secs = {s["section_id"]: s for s in map(json.loads, open(a.sections, encoding="utf-8"))}
    ans = {}
    for l in open(a.raw, encoding="utf-8"):
        r = json.loads(l)
        if not r.get("error") or r["section_id"] not in ans:
            ans[r["section_id"]] = r
    c, rows, seen = Counter(), [], set()
    for sid, r in ans.items():
        if r.get("error"):
            c["sections with an error"] += 1; continue
        try:
            got = json.loads(r["content"])["findings"]; assert isinstance(got, list)
        except Exception:
            c["sections not JSON"] += 1; continue
        c["sections answered"] += 1; c["sections with none"] += not got
        toks, page, para = [], [], []        # every word of the section, with its page and paragraph
        pg = secs[sid]["page_from"]; lines = secs[sid]["text"].split("\n")
        for i, line in enumerate(lines):
            m = re.match(r"\[p\. (\d+)\]", line)
            if m:
                pg = int(m.group(1)); continue
            w = words(line); toks += w; page += [pg] * len(w); para += [i] * len(w)
        hay = " " + " ".join(toks) + " "
        for f in got:
            c["findings"] += 1
            if not isinstance(f, dict) or f.get("kind") not in KINDS:
                c["bad kind"] += 1; continue
            q = words(str(f.get("quote", "")))
            at = hay.find(" " + " ".join(q) + " ") if len(q) >= 6 else -1
            if at < 0:
                c["quote not in the text"] += 1; continue
            k = hay.count(" ", 0, at + 1) - 1
            good = [w.rstrip("s") for w in words(str(f.get("good", ""))) if len(w) > 2]
            near = lambda ws: bool(good) and any(g in {x.rstrip("s") for x in ws} for g in good)
            where = ("quote" if near(q) else "paragraph" if near(words(lines[para[k]])) else "section" if near(toks) else "no")
            key = (sid, " ".join(q), str(f.get("good")).lower())
            if key in seen:
                c["repeated"] += 1; continue
            seen.add(key); c["kept"] += 1; c["kept: " + f["kind"]] += 1; c["good named in: " + where] += 1
            item = next((x for x in reversed(secs[sid].get("items", [])) if x["line"] <= para[k]), {})
            pl = "; ".join(f"{p.get('name')} ({p.get('role')})" for p in f.get("places") or [] if isinstance(p, dict) and p.get("name"))
            clean = lambda x: re.sub(r"\s+", " ", str(x or "")).strip()
            rows.append([f"{sid}.{len(rows)}", secs[sid]["volume_id"], secs[sid].get("review_year", ""), page[k], f["kind"]] +
                        [clean(f.get(x)) for x in ("good", "other", "direction")] + [clean(pl)] +
                        [clean(f.get(x)) for x in ("used_in", "cause", "extent", "time", "certainty")] + [where, clean(f["quote"]), secs[sid]["issue_date"], item.get("item_id", ""), clean(item.get("quoted_from")), clean(f.get("said_by")), clean(f.get("span"))])
    out = Path(a.out or Path(a.raw).with_name("findings.tsv"))
    with open(out, "w", encoding="utf-8", newline="") as h:
        w = csv.writer(h, delimiter="\t", lineterminator="\n"); w.writerow(FIELDS); w.writerows(rows)
    for k, v in c.items():
        print(f"{v:7,}  {k}")
    print("not yet answered:", len(secs.keys() - ans.keys())); print(out)


if __name__ == "__main__":
    main()
