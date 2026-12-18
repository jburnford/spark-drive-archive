"""Shared lookup: sourced links that wait on new materials (reading/*_new_materials.tsv) -> material ids.

A row resolves through its material_ids, else its printed label: the draft's label map (any source), the curated and
proposed material labels, the same label without brackets or a plural s, or a period synonym (build_confirm.SYN, read
backwards: "hydrochloric acid" -> muriatic_acid). Rows that resolve nowhere are returned as unmapped, for review.
"""
import csv, glob, re, sys
from pathlib import Path
ONT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ONT / "reading/qwen"))
rd = lambda p: list(csv.DictReader(open(p, encoding="utf-8"), delimiter="\t"))
norm = lambda s: re.sub(r"\s+", " ", s.strip().lower())
HELD_PREFIX = {"harvest": "H", "qwen_or": "Q", "sonnet_cd6320": "S"}   # add a letter before merging a new pass
key = lambda s: re.sub(r"[^a-z]", "", re.sub(r"\(.*?\)", "", s.lower())).rstrip("s")


def table(dr="draft"):
    lab = {}
    for r in rd(ONT / dr / "new_material_label_map.tsv"): lab.setdefault(norm(r["label"]), r["material_id"])
    for r in rd(ONT / "curated/curated_v5_materials.tsv"): lab.setdefault(norm(r["material_label"]), r["material_id"])
    for r in rd(ONT / dr / "new_materials_proposed.tsv"): lab.setdefault(norm(r["material_label"]), r["material_id"])
    kk = {}
    for l, i in lab.items(): kk.setdefault(key(l), i)
    try:
        from build_confirm import SYN
        for i, names in SYN.items():
            for n in names: kk.setdefault(key(n), "mat:" + i)
    except ImportError:
        pass
    return lab, kk


def sourced_new(dr="draft"):
    """[(held id, row, material id or None)] for every kept row of reading/*_new_materials.tsv.

    Held ids are stored in the files (column held_id): H harvest, Q Qwen on OpenRouter, S Sonnet on Cd. 6320; one
    letter per reading pass (HELD_PREFIX), so an id never names two rows."""
    lab, kk = table(dr); out = []
    known = set(lab.values()) | set(kk.values())
    seen = set()
    for f in sorted(glob.glob(str(ONT / "reading/*_new_materials.tsv"))):
        for i, r in enumerate(rd(f)):
            hid = r.get("held_id") or ""
            if not hid: raise SystemExit(f"{f}: row {i + 1} has no held_id (merge_harvest.py assigns them)")
            if hid in seen: raise SystemExit(f"{f}: held_id {hid} also used in another file")
            seen.add(hid)
            if r.get("keep", "yes") != "yes": continue
            if "role not stated in the passage" in r.get("notes", ""): r["role_basis"] = "draft"
            ids = [m.strip() for m in r.get("material_ids", "").replace(",", ";").split(";") if m.strip() in known]   # ids Qwen guessed are dropped
            L = r.get("new_material_label", "")
            mid = ids[0] if ids else lab.get(norm(L)) or kk.get(key(L)) if L.strip() else None
            out.append((hid, r, mid))
    return out
