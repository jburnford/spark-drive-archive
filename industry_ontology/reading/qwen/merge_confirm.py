"""Merge quote-checked Qwen confirmation links into the curated tables, with three extra checks.

usage: python3 industry_ontology/reading/qwen/merge_confirm.py TAG CHECKED.tsv [CHECKED.tsv ...] [--reader "Claude Sonnet readers"]

--reader names who read the passages when it was not Qwen on OpenRouter (it replaces "Qwen" in the link notes).

CHECKED.tsv files are check_quotes.py output for parse_confirm.py results. Before the usual merge (merge_harvest.py):
  - page: the quote must be on the scan page Qwen cited, or the page next to it; found elsewhere in the volume, it is
    rejected (the passage Qwen read was not the one quoted);
  - length: quotes under six words are rejected, except a row of the trade's own Cd. 6320 table (a census return
    prints its products and materials as table rows; the link notes that it rests on a table row);
  - carried-over text: a quote printed in a later slice that the OCR also finds, word for word, in an earlier printing
    (Ure 1839 and Ure-Hunt 1861 behind Ure-Hunt 1878; Thorpe 1890-93 behind Thorpe 1912) is not evidence of practice
    in the later slice. Its year_scope is set to "text carried over from WORK (YEAR)", which match_proposals.py does not
    count, and a second link cites the earliest printing in that printing's slice.
Writes reading/<TAG>_prepared.tsv, then merges it (curated links, <TAG>_new_materials.tsv, <TAG>_rejected.tsv).
"""
import csv, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from build_sections import VOLS, CD, pages
from merge_harvest import main as merge

ONT = Path(__file__).resolve().parents[2]
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
norm = lambda s: re.sub(r"[^a-z]", "", s.lower())
ORDER = ["s1840", "s1890", "s1907"]


def corpus():
    """Per slice: list of (year, work, volume, joined normalised text, [(offset, scan page)])."""
    out = {}
    for sl, vols in VOLS.items():
        out[sl] = []
        for v, yr, short in vols:
            parts, offs, n = [], [], 0
            for sp, tx in pages(v):
                t = norm(tx); offs.append((n, sp)); parts.append(t); n += len(t)
            out[sl].append((yr, short, v, "".join(parts), offs))
    return out


def earliest(q, before, C):
    """Earliest printing, in a slice before `before`, whose OCR holds the middle of quote q."""
    t = norm(q)
    if len(t) < 40: return None
    core = t[len(t) // 2 - 20: len(t) // 2 + 20] if len(t) < 90 else t[len(t) // 2 - 35: len(t) // 2 + 35]
    hits = []
    for sl in ORDER[:ORDER.index(before)]:
        for yr, short, v, text, offs in C[sl]:
            i = text.find(core)
            if i >= 0:
                sp = max((o for o in offs if o[0] <= i), default=(0, None))[1]
                hits.append((yr, sl, short, v, sp))
    return min(hits) if hits else None


def main(tag, *files, reader=""):
    rows = [r for f in files for r in rd(f)]
    if reader:
        for r in rows: r["notes"] = r["notes"].replace("Qwen confirmation pass", f"{reader} confirmation pass")
    cols = list(rows[0].keys()) + (["year_scope"] if "year_scope" not in rows[0] else [])
    C = corpus(); extra = []; n = {"page": 0, "short": 0, "carried": 0, "table": 0}
    for r in rows:
        r.setdefault("year_scope", "")
        if r["keep"] != "yes": continue
        hp, sp = r["hit_scan_page"], r["scan_page"]
        if r["page_ok"] == "no" and hp.isdigit() and sp.isdigit() and abs(int(hp) - int(sp)) > 1:
            r["keep"], r["check_note"] = "no", f"quote is on scan p. {hp}, not the cited p. {sp}"; n["page"] += 1; continue
        if int(r["words"] or 0) < 6:
            if r["source_volume_id"] == CD and (r.get("trade_id") or r.get("process_id")):
                r["notes"] = "Rests on a row of the trade's own Cd. 6320 table. " + r["notes"]; n["table"] += 1
            else:
                r["keep"], r["check_note"] = "no", "quote under six words"; n["short"] += 1; continue
        if r["slice"] != "s1840" and (e := earliest(r["quote"], r["slice"], C)):
            yr, sl, short, v, page = e
            r["year_scope"] = f"text carried over from {short} ({yr})"; n["carried"] += 1
            extra.append({**r, "slice": sl, "source_year": str(yr), "source_volume_id": v, "scan_page": str(page or ""),
                          "hit_scan_page": str(page or ""), "printed_page": "", "page_ok": "yes", "year_scope": "",
                          "source_citation": f"{short} (scan p. {page}) [{v}]",
                          "notes": f"Earliest printing of a passage the Qwen pass quoted from {r['source_citation']}. " + r["notes"]})
    prep = ONT / "reading" / f"{tag}_prepared.tsv"
    with open(prep, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cols, delimiter="\t", lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rows + extra)
    print(f"{len(rows)} links; rejected {n['page']} off the cited page, {n['short']} under six words; "
          f"{n['carried']} carried over from an earlier printing (+{len(extra)} links citing it); "
          f"{n['table']} short Cd. 6320 table rows kept")
    merge(prep, tag, f"{reader} confirmation pass" if reader else "Qwen confirmation pass on OpenRouter")


if __name__ == "__main__":
    a = sys.argv[1:]; rdr = ""
    if "--reader" in a: i = a.index("--reader"); rdr = a[i + 1]; a = a[:i] + a[i + 2:]
    main(*a, reader=rdr)
