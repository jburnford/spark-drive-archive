#!/usr/bin/env python3
"""Check Qwen's records (prompt_econ_leads.md) and write those that hold as leads. Standard library only.

    python3 parse_leads.py raw.jsonl --sections sections.jsonl --out leads.tsv

A record is kept only if its quote stands word for word in the section and its type is known. What a script can doubt is written in `doubts`:
older_not_in_text / newer_not_in_text / place_not_in_text (none of its main words stand in the section), older_without_change, future_words
(marked happened, though the quote says will, would, proposed...), figure_not_in_text. Everything here is a lead: read the passage before using it.
"""
import argparse, csv, json, re
from collections import Counter

TYPES = "change shock rule opening labour route method use".split()
REL = "replaced gained_on joined supply_shift introduced expanded declined ended persisted".split()
ENUM = {"span": "lasting years season passing".split(), "status": "happened planned expected".split(), "certainty": "stated claimed opinion".split()}
COL = "lead_id volume_id issue_date section_id scan_page type relation good older newer places when extent cause span status certainty said_by summary quote doubts".split()
STOP = set("the and for with from other than into its their own new old use used more less foreign home some made".split())
W = lambda s: re.findall(r"[a-z0-9]+", re.sub(r"\$.*?\$|<[^>]+>|\*", "", s.lower().replace("’", "'").replace("'", "")))
stem = lambda w: re.sub(r"(ies|es|s|n|ns|ese|ish|ed|ing)$", "", w) if len(w) > 4 else w
FUT = re.compile(r"\b(will|would|shall|propos\w+|intend\w*|contemplat\w+|likely|expected|hoped?|projected|to be (?:opened|built|erected|constructed|established))\b", re.I)


def main():
    ap = argparse.ArgumentParser(description=__doc__); ap.add_argument("raw"); ap.add_argument("--sections", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(); c, rows, ans = Counter(), [], {}
    for l in open(a.raw, encoding="utf-8"):
        r = json.loads(l)
        if not r.get("error") or r["section_id"] not in ans: ans[r["section_id"]] = r
    for l in open(a.sections, encoding="utf-8"):
        s = json.loads(l); r = ans.get(s["section_id"])
        if not r: continue
        if r.get("error"): c["sections with an error"] += 1; continue
        try: got = json.loads(r["content"])["records"]; assert isinstance(got, list)
        except Exception: c["sections not JSON"] += 1; continue
        c["sections"] += 1; c["sections with none"] += not got
        toks, page, pg = [], [], s["page_from"]
        for line in s["text"].split("\n"):
            m = re.match(r"\[p\. (\d+)\]", line)
            if m: pg = int(m[1]); continue
            w = W(line); toks += w; page += [pg] * len(w)
        hay = " " + " ".join(toks) + " "; have = {stem(x) for x in toks + W(s["heading"])}; seen = set()
        for f in got:
            c["records"] += 1
            if not isinstance(f, dict) or f.get("type") not in TYPES: c["bad type"] += 1; continue
            t = lambda k: re.sub(r"\s+", " ", str(f.get(k) or "")).strip()
            q = W(t("quote")); at = hay.find(" " + " ".join(q) + " ") if len(q) >= 6 else -1
            if at < 0: c["quote not in the text"] += 1; continue
            key = (at, f["type"], t("good").lower())
            if key in seen: c["repeated"] += 1; continue
            seen.add(key); d = []
            missing = lambda x: bool(x) and not any(stem(w) in have for w in W(x) if len(w) > 2 and w not in STOP)
            rel = t("relation") if f["type"] == "change" else ""
            if f["type"] == "change" and rel not in REL: d.append("no_relation"); rel = ""
            for k in ("older", "newer"):
                if missing(t(k)): d.append(k + "_not_in_text")
            pl = [(re.sub(r"\s+", " ", str(p.get("name"))).strip(), str(p.get("role") or "place")) for p in f.get("places") or [] if isinstance(p, dict) and p.get("name")]
            if any(missing(n) for n, _ in pl): d.append("place_not_in_text")
            if any(x not in toks for x in re.findall(r"\d{2,}", re.sub(r"(?<=\d),(?=\d)", " ", t("extent")))): d.append("figure_not_in_text")
            v = {k: t(k) if t(k) in e else "" for k, e in ENUM.items()}
            if not all(v.values()): d.append("bad_value")
            if v["status"] == "happened" and FUT.search(t("quote")): d.append("future_words")
            for x in d: c["doubt: " + x] += 1
            c["kept"] += 1; c["kept: " + f["type"]] += 1; c["kept without doubts"] += not d
            row = {k: t(k) for k in COL}; row.update(v)
            row.update(lead_id=f"{s['section_id']}.{len(seen)}", volume_id=s["volume_id"], issue_date=s["issue_date"], section_id=s["section_id"], relation=rel,
                       scan_page=page[hay.count(" ", 0, at + 1) - 1], places="; ".join(f"{n} ({r})" for n, r in pl), doubts=" ".join(d))
            rows.append(row)
    with open(a.out, "w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, COL, delimiter="\t", lineterminator="\n"); w.writeheader(); w.writerows(rows)
    for k, v in c.items(): print(f"{v:7,}  {k}")


if __name__ == "__main__":
    main()
