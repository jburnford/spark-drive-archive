"""Build one grader's packet: a self-contained HTML page for grading held-out links blind, plus its key.

usage:
  python3 -I industry_ontology/benchmark/make_packet.py --grader NAME --links LIST.txt --out DIR [--round R]
  python3 -I industry_ontology/benchmark/make_packet.py --grader NAME --draw-round0 40 --out DIR

--links       one link id per line (from benchmark/holdout_v1.tsv; anything else is refused)
--draw-round0 draw N links from holdout_v1 for an expert first round (writes DIR/round0_links.txt, then builds)

Writes DIR/<packet_id>.html (send to the grader) and DIR/<packet_id>.key.tsv (keep: maps item numbers to links).
The page shows, per item, what the claim says (process and its definition, trade, direction and role, material and its
definition, period, source, printing and first printing), the quote, and the page around it with the quote marked.
It never shows a grade, a place or period note, or the link id: items are numbered, and the order is shuffled per
grader. The grader's answers save in the browser as they go and export as a TSV to send back (score_packets.py).
Packets hold OCR excerpts: write them outside the repository.
"""
import argparse
import csv
import hashlib
import html
import json
import random
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ONT = HERE.parent
sys.path.insert(0, str(ONT)); sys.path.insert(0, str(ONT / "reading")); sys.path.insert(0, str(ONT / "reading/qwen/grade"))
import build_grade_items as items  # noqa: E402
from eligibility import dating  # noqa: E402

HOLDOUT = HERE / "holdout_v1.tsv"
TEMPLATE = HERE / "packet_template.html"
rd = items.rd

CODEBOOK = [
    ("B", "British practice", "The passage supports the claim, and the quote or its own paragraph places that practice "
     "in Britain (England, Scotland, Wales, Ireland, a British town or works, “this country” or “here” in "
     "a British book, a UK official return)."),
    ("C", "Census context", "A UK census heading or table row that can only be read with another heading or the next "
     "line. Say which."),
    ("T", "Technical only", "The passage supports the relationship (this material goes into, or comes out of, this "
     "process, in this role) but does not place it in Britain."),
    ("U", "Not enough", "The passage cannot carry the claim: the material or process is not clearly the one named, the "
     "role cannot be told, it is a trial, proposal or failure, or the quote does not mention the material. Say what is missing."),
    ("E", "Wrong assignment", "The passage is about a different operation, stage, material form or role, or something "
     "the definition excludes. Say what it should be."),
]
RULES = [
    "Paragraph rule: the words placing the practice in Britain must be in the quote or its own paragraph, and must "
    "govern the operation and material the quote describes. Britain named elsewhere in the article gives T.",
    "A sentence that introduces a passage as British practice governs what it introduces (“There are four kinds of "
    "soap manufactured here. 1. …”). A footnote is governed by the sentence it hangs from.",
    "Do not place a practice from the book’s place of publication, the author’s nationality, or where a "
    "material was grown or imported from.",
    "A foreign place (France, Germany, the United States, India) never gives B. A passage comparing British and "
    "foreign practice can give B for the British part.",
    "A group is evidence only for the member it names: “oils” is not evidence for linseed oil.",
    "A trial, proposal, patent, alternative recipe, or a practice said to have failed or been given up does not "
    "support use. A former practice speaks for its own time only.",
    "Text carried from an earlier printing (FIRST PRINTED is shown) is graded on its place alone; its date is handled "
    "separately. Note the time it describes.",
    "Check the role: an input transformed becomes part of the product; an auxiliary is used in the work but is not in "
    "the product (fuel, flux, mordant, bleach); a by-product is a secondary output.",
    "Check the material against its definition, and the process against its includes and excludes.",
    "Judge from the passage. Your own knowledge helps you read it, but cannot supply a place or a use the passage "
    "does not state. Record in “knowledge used” what you brought to it.",
]


WIDE = 5000          # characters of page text either side of the quote (neighbouring pages included)
HEAD = re.compile(r"^\s*(\d{1,4})?\s*([A-Z][A-Z0-9 ,.'&()\-]{2,60}?)\.?\s*(\d{1,4})?\s*$")
SECTION = [re.compile(r"^#{1,6}\s*(.{2,90}?)\s*$"),                       # markdown heading
           re.compile(r"^\*\*([^*]{2,80}?)\*\*[.:\u2014-]?\s*$"),             # bold line
           re.compile(r"^\*{1,2}([^*]{2,60}?)\.?\*{1,2}\.?\s*[\u2014-]")]       # run-in head: *Depilation.*\u2014
VOLUMES = {r["volume_id"]: r for r in rd("curated_v5_source_volumes.tsv")}


def running_head(text):
    """(article, printed page) from a page's first line, e.g. '188ACIDS.' or 'BREAD.181'."""
    first = text.strip().split("\n", 1)[0] if text.strip() else ""
    m = HEAD.match(first)
    if not m or not (m.group(1) or m.group(3)):
        return "", ""
    return m.group(2).strip(" ."), m.group(1) or m.group(3)


def section_before(texts):
    """The last section heading in the texts (latest last), skipping running heads."""
    for t in reversed(texts):
        lines = t.split("\n")
        for ln in reversed(lines):
            if ln is lines[0] and HEAD.match(ln.strip() or "x"):
                continue
            for rx in SECTION:
                m = rx.match(ln.strip())
                if m:
                    h = re.sub(r"[*#]", "", m.group(1)).strip(" .:")
                    if h and not h.lower().startswith(("table", "fig", "literature", "references", "bibliography")):
                        return h
    return ""


def split_sentence(before, after):
    """Cut the rest of the quote's sentence off before and after it, so the page can shade it."""
    cut = max(before.rfind(". "), before.rfind(".\n"), before.rfind("\n\n"), before.rfind("? "))
    pre_at = cut + 2 if cut >= 0 and len(before) - cut < 600 else len(before)
    m = re.search(r"[.?!](?=\s|$)", after)
    post_at = m.end() if m and m.start() < 600 else 0
    return before[:pre_at], before[pre_at:], after[:post_at], after[post_at:]


def wide_context(l):
    """Page text around the quote, its neighbouring pages, and where it sits (work, article, section, page)."""
    info = {"work": "", "article": "", "section": "", "page": "", "scan": "", "where": ""}
    lq = items.loose(l["quote"])
    c = l["source_citation"]
    m = re.search(r"\[EB\.\d+\s+(\d{6,})\]", c)
    if m:
        for a in items.eb_articles(m.group(1)):
            lt, idx = items.mapped(a["body_text"])
            k = lt.find(lq) if len(lq) >= 20 else -1
            if k < 0:
                k = lt.find(lq[:60]) if len(lq) >= 60 else -1
            if k >= 0:
                t = a["body_text"]; qa, qb = idx[k], idx[min(k + len(lq), len(idx)) - 1] + 1
                lo, hi = max(0, qa - WIDE), qb + WIDE
                info.update(article=a["headword"], page=str(a.get("printed_page_start") or ""),
                            scan=str(a.get("image_page_start") or ""), where="Britannica article " + a["headword"])
                return ("\u2026" if lo else "") + t[lo:qa], t[qa:qb], t[qb:hi] + ("\u2026" if hi < len(t) else ""), info
        info["where"] = "Britannica article not found"
        return "", "", "", info
    m = re.search(r"\[([^\]\s;]+)", c)
    vol = m.group(1) if m else items.volume_index().get(lq[:80])
    if vol in VOLUMES:
        info["work"] = VOLUMES[vol]["citation"]
    pages = items.volume_pages(vol) if vol else None
    if not pages:
        info["where"] = "no OCR for this source"
        return "", "", "", info
    for i, (scan, text) in enumerate(pages):
        lt, idx = items.mapped(text)
        k = lt.find(lq) if len(lq) >= 20 else -1
        if k < 0:
            continue
        qa, qb = idx[k], idx[k + len(lq) - 1] + 1
        prev = pages[i - 1] if i else None; nxt = pages[i + 1] if i + 1 < len(pages) else None
        bar = lambda sc: f"\n\n\u2500\u2500\u2500\u2500  scan page {sc}  \u2500\u2500\u2500\u2500\n\n"
        before = (prev[1].strip() + bar(scan) if prev else "") + text[:qa]
        after = text[qb:] + (bar(nxt[0]) + nxt[1].strip() if nxt else "")
        art, pg = running_head(text)
        info.update(article=art, page=pg, scan=str(scan), where=f"scan page {scan}, with the pages either side",
                    section=section_before([p[1] for p in pages[max(0, i - 1):i]] + [text[:qa]]))
        return ("\u2026" if len(before) > WIDE else "") + before[-WIDE:], text[qa:qb], \
            after[:WIDE] + ("\u2026" if len(after) > WIDE else ""), info
    info["where"] = "quote not found in the OCR"
    return "", "", "", info


def build_items(ids):
    L = {l["link_id"]: l for l in rd("curated_v5_links.tsv")}
    procs = {p["process_id"]: p for p in rd("curated_v5_processes.tsv")}
    trades = {t["trade_id"]: t for t in rd("curated_v5_trades.tsv")}
    mats = {m["material_id"]: m for m in rd("curated_v5_materials.tsv")}
    defs = {d["concept_id"]: d for d in rd("curated_v5_definitions.tsv")}
    out = []
    for lid in ids:
        l = L[lid]
        d = {}
        if l["process_id"]:
            p = procs[l["process_id"]]; df = defs.get(l["process_id"], {})
            d["process"] = {"label": p["process_label"], "definition": df.get("definition", ""),
                            "includes": df.get("scope_note", ""), "excludes": df.get("exclusion_note", "")}
        d["trade"] = trades[l["trade_id"]]["trade_label"] if l["trade_id"] else ""
        d["trade_level"] = not l["process_id"]
        role = items.ROLE.get((l["direction"], l["yield_kind"] if l["direction"] == "output" else l["relation"]),
                              l["relation"])
        d["role"] = role + (" (role proposed, not read in the source)" if l["role_basis"] == "draft" else "")
        d["materials"] = []
        for m in [m.strip() for m in l["material_ids"].split(";") if m.strip() in mats]:
            df = defs.get(m, {})
            d["materials"].append({"label": mats[m]["material_label"], "definition": df.get("definition", ""),
                                   "includes": df.get("scope_note", ""), "excludes": df.get("exclusion_note", "")})
        d["printed_as"] = l["material_label"]
        d["period"] = items.SLICE[l["slice"]]
        d["source"] = l["source_citation"]
        d["printed"] = l["source_year"]
        dt = dating(l)
        d["first_printed"] = (f"{dt['first_from']} ({dt['first_work']})" if dt["first_work"] and dt["first_from"]
                              and dt["printed_from"] and dt["first_from"] < dt["printed_from"] else "")
        d["quote"] = l["quote"]
        before, d["marked"], after, info = wide_context(l)
        d["before"], d["pre"], d["post"], d["after"] = split_sentence(before, after) if d["marked"] else (before, "", "", after)
        d.update(info)
        out.append((lid, d))
    return out


def draw_round0(n, seed):
    """n held-out links for an expert first round: about 60% from the probability sample (spread over source groups
    and slices), the rest hard cases (spread over their reasons), at least four census (Cd. 6320) links."""
    H = list(csv.DictReader(open(HOLDOUT, encoding="utf-8"), delimiter="\t"))
    rnd = random.Random(seed)
    samp = [h for h in H if h["sample"] == "probability"]; hard = [h for h in H if h["sample"] == "hard"]
    n_s = round(n * 0.6); n_h = n - n_s
    pick = []
    for pool, k, key in ((samp, n_s, lambda h: (h["source_group"], h["slice"])),
                         (hard, n_h, lambda h: h["hard_reason"].split(";")[0])):
        cells = {}
        for h in sorted(pool, key=lambda h: h["link_id"]):
            cells.setdefault(key(h), []).append(h)
        for v in cells.values():
            rnd.shuffle(v)
        order = sorted(cells, key=lambda c: (-len(cells[c]), c))
        got = []
        while len(got) < k and any(cells.values()):
            for c in order:
                if cells[c] and len(got) < k:
                    got.append(cells[c].pop())
        pick += got
    census = [h for h in pick if h["source_group"] == "Cd. 6320"]
    spare = [h for h in samp + hard if h["source_group"] == "Cd. 6320" and h not in pick]
    rnd.shuffle(spare)
    while len(census) < 4 and spare:          # swap census rows in for the largest non-census cell
        new = spare.pop(); out = next(h for h in reversed(pick) if h["source_group"] != "Cd. 6320" and h["sample"] == new["sample"])
        pick[pick.index(out)] = new; census.append(new)
    return sorted(h["link_id"] for h in pick)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--grader", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--links"); ap.add_argument("--draw-round0", type=int); ap.add_argument("--round", default="")
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    held = {h["link_id"] for h in csv.DictReader(open(HOLDOUT, encoding="utf-8"), delimiter="\t")}
    if a.draw_round0:
        ids = draw_round0(a.draw_round0, seed=20261218)
        (out / "round0_links.txt").write_text("\n".join(ids) + "\n")
        rnd_name = a.round or "round0"
    else:
        ids = [x.strip() for x in open(a.links) if x.strip()]
        rnd_name = a.round or Path(a.links).stem
    bad = [i for i in ids if i not in held]
    if bad:
        sys.exit(f"not in holdout_v1: {', '.join(bad[:10])}")
    slug = re.sub(r"[^a-z0-9]+", "_", a.grader.lower()).strip("_")
    pid = f"holdout_v1_{rnd_name}_{slug}"
    seed = int(hashlib.sha1(pid.encode()).hexdigest()[:8], 16)
    built = build_items(ids)
    random.Random(seed).shuffle(built)
    data = {"packet_id": pid, "grader": a.grader, "round": rnd_name, "made": date.today().isoformat(),
            "codebook": CODEBOOK, "rules": RULES,
            "items": [dict(d, n=k + 1) for k, (lid, d) in enumerate(built)]}
    blob = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page = TEMPLATE.read_text(encoding="utf-8").replace("/*PACKET*/null", blob).replace(
        "<!--TITLE-->", html.escape(f"Grading packet · {a.grader} · {rnd_name}"))
    (out / f"{pid}.html").write_text(page, encoding="utf-8")
    with open(out / f"{pid}.key.tsv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        w.writerow(["packet_id", "item", "link_id"])
        for k, (lid, _) in enumerate(built):
            w.writerow([pid, k + 1, lid])
    n_ctx = sum(bool(d["marked"]) for _, d in built)
    print(f"{pid}: {len(built)} items ({n_ctx} with the quote marked on its page) -> {out / (pid + '.html')}")


if __name__ == "__main__":
    main()
