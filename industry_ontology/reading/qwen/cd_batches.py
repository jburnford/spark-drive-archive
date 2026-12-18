"""Cd. 6320 confirmation by Claude readers: group build_confirm --cd-only sections by trade, and collect the answers.

usage:
  python3 cd_batches.py make SECTIONS.jsonl OUT_DIR [--trades t1,t2 | --batches N]
  python3 cd_batches.py collect SECTIONS.jsonl OUT_DIR RUN_DIR

make: one batch file per group of trades. Each trade's Cd. 6320 pages are printed once, followed by every process of
the trade with its scope and the proposals whose material is named on those pages (meta in_packet). Proposals whose
material is not on the pages are not asked; collect answers them not_in_passages.
collect: reads OUT_DIR/answers_*.json ({section_id: {verdicts, additions, note}}) and writes RUN_DIR/raw.jsonl in the
form parse_confirm.py reads. The packets hold ProQuest text: keep OUT_DIR outside the repository.
"""
import json, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROMPT = (HERE / "prompt_v5_confirm.md").read_text(encoding="utf-8")


def load(p):
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def head_and_passages(s):
    h, _, body = s["text"].partition("\n\nPASSAGES\n\n")
    return h, body


def make(sections, out, trades=None, batches=12):
    secs = load(sections); out = Path(out); out.mkdir(parents=True, exist_ok=True)
    by = defaultdict(list)
    for s in secs: by[s["meta"]["trade_id"]].append(s)
    tids = sorted(by) if not trades else [t for t in trades if t in by]
    groups = [tids] if trades else [tids[i::batches] for i in range(batches)]
    for k, g in enumerate(groups, 1):
        parts, nq = [], 0
        for tid in g:
            ss = by[tid]; _, body = head_and_passages(ss[0])
            blk = [f"########## TRADE {tid}", "", "CENSUS PAGES FOR THIS TRADE (passage ids are shared by all its processes)", "", body, ""]
            for s in ss:
                h = s["text"].partition("\n\nPASSAGES\n\n")[0].split("\n")
                qs = [q for q, p in s["meta"]["proposals"].items() if p.get("in_packet")]
                keep = [l for l in h if not l.startswith("Q") or l.split(":")[0] in qs]
                keep = [l if not l.startswith("PROPOSALS TO CHECK") else f"PROPOSALS TO CHECK ({len(qs)} asked; answer only these):" for l in keep]
                blk += [f"---------- SECTION {s['section_id']}", *keep, ""]
                nq += len(qs)
            parts.append("\n".join(blk))
        (out / f"batch_{k:02d}.md").write_text("\n\n".join(parts), encoding="utf-8")
        print(f"batch_{k:02d}.md: {len(g)} trades, {sum(len(by[t]) for t in g)} sections, {nq} questions, "
              f"{sum(len(p) for p in parts):,} chars")
    (out / "instructions.md").write_text(PROMPT + """

## This run: several processes per file

The batch file holds several trades. For each trade come its Cd. 6320 pages (P1, P2, … for that trade only), then
one SECTION per process of the trade, each with its own SCOPE and its own numbered proposals. Answer each section
separately, using that trade's passages. All passages here are from Cd. 6320, so every quote must be 15 words or
fewer. Write one JSON object mapping each section id to its answer:

{"proc:x:s1907": {"verdicts": [...], "additions": [...], "note": ""}, ...}

Give a verdict for every proposal listed under a section, and an entry for every section, even with no proposals
(it may still have additions).
""", encoding="utf-8")


def collect(sections, out, run):
    secs = {s["section_id"]: s for s in load(sections)}; run = Path(run); run.mkdir(parents=True, exist_ok=True)
    ans = {}
    for f in sorted(Path(out).glob("answers_*.json")): ans.update(json.load(open(f, encoding="utf-8")))
    n = 0
    with open(run / "raw.jsonl", "w", encoding="utf-8") as w:
        for sid, a in ans.items():
            s = secs.get(sid)
            if not s: print("unknown section", sid); continue
            got = {v.get("q") for v in a.get("verdicts") or []}
            for q, p in s["meta"]["proposals"].items():
                if q not in got and not p.get("in_packet"):
                    a.setdefault("verdicts", []).append({"q": q, "verdict": "not_in_passages", "note": "material not named on the census pages"})
            w.write(json.dumps({"section_id": sid, "model": "claude-sonnet (Claude Code agent)", "content": json.dumps(a)}) + "\n"); n += 1
    print(n, "sections answered of", len(secs), "->", run / "raw.jsonl")


if __name__ == "__main__":
    cmd, a = sys.argv[1], sys.argv[2:]
    if cmd == "make":
        tr = a[a.index("--trades") + 1].split(",") if "--trades" in a else None
        nb = int(a[a.index("--batches") + 1]) if "--batches" in a else 12
        make(a[0], a[1], tr, nb)
    else:
        collect(*a[:3])
