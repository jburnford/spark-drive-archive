"""Check and tabulate the answers of the Britannica 1911 pass.

usage: python3 parse_eb11.py PACKETS.jsonl RUN_DIR[,RETRY_DIR] OUT_STEM

Writes OUT_STEM_claims.tsv (one row per claim), OUT_STEM_additions.tsv, OUT_STEM_materials.tsv and OUT_STEM_heldout.tsv.
Nothing the reader said is taken on trust: the quote must stand in the passage cited (letters and figures compared), have
four words or more, and hold the material's printed words; words that place a practice must stand in the same passage,
else the place falls back to general. A row that fails says so in `check`. Rows on links held out for the graders go to
the held-out file only: they are not to be read or reported before the grading is done.
"""
import csv, json, re, sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from eb11 import loose
from parse_raw import answer

CC = ["concept_id", "q", "role", "material_id", "label", "verdict", "role_found", "place", "place_words", "sourced_links", "draft_slices",
      "material_as_printed", "quote", "citation", "authors", "check", "flag"]
AC = ["concept_id", "status", "role_found", "material_id", "material_as_printed", "place", "place_words", "quote", "citation", "authors", "check"]
MC = ["concept_id", "kind", "value", "detail", "status", "quote", "citation", "authors", "check"]


def checked(meta, v, needs=""):
    """(passage or None, problem)"""
    p = meta["passages"].get(v.get("passage") or ""); q = v.get("quote") or ""
    if not p or not q: return None, "no passage or quote"
    t = loose(p["text"])
    if loose(q) not in t:
        other = [x for x in meta["passages"].values() if loose(q) in loose(x["text"])]
        if not other: return p, "quote not in the text"
        p = other[0]
    if len(q.split()) < 4: return p, "quote too short"
    if needs and loose(needs) not in loose(q): return p, "material not in the quote"
    return p, ""


def placed(p, v):
    pl = v.get("place") or "general"
    if pl != "general" and not (p and v.get("place_words") and loose(v["place_words"]) in loose(p["text"])): return "general", ""
    return pl, v.get("place_words") or ""


PAST = re.compile(r"\b(was|were|had|consisted|formerly|used to|took place|became)\b")


NOW = re.compile(r"\b(is|are|has|have|may|can|must|now)\b")


def history(text, quote):
    """True when the text around a quote is told mostly in the past tense: the practice may be an old one."""
    q = " ".join(quote.split()[:4]); i = text.find(q)
    if i < 0: return False
    w = text[max(0, i - 350): i + len(quote) + 350]
    return len(PAST.findall(w)) > len(NOW.findall(w))


def write(path, cols, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore"); w.writeheader()
        w.writerows({k: " ".join(str(x).split()) for k, x in r.items()} for r in rows)


def main(packets, run, stem):
    raw = {}
    for f in [f for d in run.split(",") for f in Path(d).glob("raw*.jsonl")]:
        for line in open(f, encoding="utf-8"):
            r = json.loads(line)
            if answer(r.get("content")) is not None: raw[r["section_id"]] = r
    cl, ad, mt, held, un = [], [], [], [], []
    for line in open(packets, encoding="utf-8"):
        s = json.loads(line); m = s["meta"]; cid = m["concept_id"]; a = answer(raw.get(s["section_id"], {}).get("content"))
        if a is None: un.append(s["section_id"]); continue
        src = lambda p: {"citation": p["citation"], "authors": "; ".join(p["authors"])} if p else {}
        got = {v.get("q"): v for v in a.get("verdicts") or []}
        for q, c in m["claims"].items():
            v = got.get(q) or {"verdict": "no_answer"}
            r = {"concept_id": cid, "q": q, "role": c["role"], "material_id": c["material_id"], "label": c["label"], "verdict": v.get("verdict"),
                 "sourced_links": " ".join(f"{i}:{sl}" for i, sl, no in c["links"] if not no), "draft_slices": c["draft_slices"]}
            if v.get("verdict") in ("confirmed", "former", "contradicted"):
                p, bad = checked(m, v, v.get("material_as_printed") if v["verdict"] != "contradicted" else "")
                pl, pw = placed(p, v)
                if v["verdict"] == "confirmed" and not bad and (PAST.search(v["quote"]) or history(p["text"], v["quote"])): r["flag"] = "told in the past tense"
                r.update(role_found=v.get("role_found"), place=pl, place_words=pw, quote=v.get("quote"), material_as_printed=v.get("material_as_printed"), check=bad, **src(p))
            (held if c["held"] else cl).append(r)
        hm = {c["material_id"] for c in m["claims"].values() if c["held"]}
        for v in a.get("additions") or []:
            p, bad = checked(m, v, v.get("material_as_printed")); pl, pw = placed(p, v)
            r = {"concept_id": cid, "status": v.get("status"), "role_found": v.get("role"), "material_id": v.get("material_id"), "place": pl, "place_words": pw,
                 "material_as_printed": v.get("material_as_printed"), "quote": v.get("quote"), "check": bad, **src(p)}
            (held if v.get("material_id") in hm else ad).append(r)
        if cid.startswith("mat:"):
            d = a.get("definition") or {}
            p, bad = checked(m, d) if d.get("verdict") in ("supported", "conflict") else (None, "")
            mt.append({"concept_id": cid, "kind": "definition", "value": d.get("verdict"), "detail": d.get("problem"), "quote": d.get("quote"), "check": bad, **src(p)})
            for kind, key, det in (("names", "name", ""), ("places", "place", "stage"), ("britain", "what", ""), ("change", "", "")):
                for v in a.get(kind) or []:
                    p, bad = checked(m, v, v.get(key) if kind in ("names", "places") else "")
                    mt.append({"concept_id": cid, "kind": kind, "value": v.get(key), "detail": v.get(det), "status": v.get("status"), "quote": v.get("quote"), "check": bad, **src(p)})
    for n, cols, rows in (("claims", CC, cl), ("additions", AC, ad), ("materials", MC, mt), ("heldout", CC, held)):
        if rows: write(f"{stem}_{n}.tsv", cols, rows)
    Path(f"{stem}_unanswered.txt").write_text("\n".join(un))
    ok = [r for r in cl if not r.get("check")]
    print("claims", len(cl), dict(Counter(r["verdict"] for r in ok)), "| failed check", dict(Counter(r["check"] for r in cl if r.get("check"))))
    print("place of confirmed", dict(Counter(r.get("place") for r in ok if r["verdict"] == "confirmed")), "| held out, not shown:", len(held))
    print("additions", len(ad), dict(Counter(r["check"] or "ok" for r in ad)), "| materials", dict(Counter((r["kind"], r["check"] or "ok") for r in mt)), "| unanswered", un)


if __name__ == "__main__":
    main(*sys.argv[1:4])
