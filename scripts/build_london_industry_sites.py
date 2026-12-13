#!/usr/bin/env python3
"""London industrial sites, c.1865-75 and c.1893-95, linked to the Open Empire vocabulary.

Source: the two industry layers digitised from the Ordnance Survey large-scale London
maps (first series, 1860s-70s, and the 1890s revision), copied from the swipe-map
project into `industry_sites/london/source/` (see the README there).

What this builds, all under `industry_sites/london/`:

* `london_industry_records.tsv`   one row per works as one map edition labels it.
* `london_industry_sites.tsv`     one row per plot: works whose footprints overlap
                                  across the two editions are one site (principle 5:
                                  one entity, not two records). The works on a plot can
                                  change between editions; the site row says so.
* `london_industry_links.tsv`     record -> industry (`oe:ind_*`) and record -> commodity
                                  (`htc:*`) links. Every link cites the words that
                                  support it: the map label, the Products field, or the
                                  original coder's Type class. No link comes from
                                  outside knowledge of the firm.
* `london_industry_review_queue.tsv`  labels left unplaced, and commodity-gazetteer hits
                                  in labels that the curated terms do not cover (leads
                                  for new terms, not links).
* `london_industry_sites.geojson` the records with their site and links, for the map.
* `LONDON_INDUSTRY_REPORT.md`     counts by entity, the industries the scheme lacks,
                                  and what the end-use network adds at industry level.

Curated inputs (hand-edited, each row with a note):
* `curated_site_types.tsv`   the coder's 31 Type classes -> industries of the scheme,
                             or a candidate industry the scheme lacks.
* `curated_label_terms.tsv`  words in the labels -> industries and commodities, with
                             the role the word gives the commodity (made / worked).

Commodity inputs that a factory's industry used (from the end-use network) are an
industry-level reading from the commercial dictionaries, not evidence about any one
factory; the report keeps them apart from the site links.

Run: python scripts/build_london_industry_sites.py   (needs shapely; deterministic)
"""
from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from shapely.geometry import mapping, shape
from shapely.strtree import STRtree
from shapely.validation import make_valid

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "industry_sites" / "london"
SRC = DIR / "source"
GROUNDING = ROOT / "human_trade" / "layer1_human" / "grounding"

EDITIONS = [
    # (edition key, label, source file)
    ("1865", "c.1865-75 (OS first series)", "Industry_1865-75.geojson"),
    ("1893", "c.1893-95 (OS 1890s revision)", "Industry_1893-95.geojson"),
]
OVERLAP_SAME_PLOT = 0.5  # intersection / smaller footprint


def read_tsv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def write_tsv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, delimiter="\t", lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in fields})


def clean(v) -> str:
    return "" if v is None else str(v).strip()


def norm_name(s: str) -> str:
    s = s.lower().replace("`", "'")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def area_m2(g) -> float:
    lat = g.centroid.y
    return g.area * 111_320.0 * math.cos(math.radians(lat)) * 110_574.0


# ---------------------------------------------------------------- vocabulary
def load_vocab() -> tuple[set[str], dict[str, dict]]:
    """Valid htc ids (concepts, substance groups, commodity groups) and the industries."""
    valid: set[str] = set()
    for r in read_tsv(GROUNDING / "commodity_gazetteer.tsv"):
        valid.add(r["concept_id"])
        valid.add(r["commodity_group"])
    with (GROUNDING / "commodities_concepts.jsonl").open(encoding="utf-8") as fh:
        for line in fh:
            o = json.loads(line)["ontology"]
            for k in ("broader_id", "group_id"):
                if o.get(k):
                    valid.add(o[k])
    industries = json.loads((GROUNDING / "end_use_industries.json").read_text(encoding="utf-8"))
    return valid, industries


def load_curated(valid: set[str], industries: dict) -> tuple[dict, list[dict]]:
    types = {}
    for r in read_tsv(DIR / "curated_site_types.tsv"):
        ids = [x for x in r["industry_ids"].split(";") if x]
        for i in ids:
            if i not in industries:
                raise SystemExit(f"curated_site_types: unknown industry {i}")
        types[r["map_type"]] = {**r, "ids": ids}
    terms = []
    seen = set()
    for r in read_tsv(DIR / "curated_label_terms.tsv"):
        if r["term_id"] in seen:
            raise SystemExit(f"curated_label_terms: duplicate term_id {r['term_id']}")
        seen.add(r["term_id"])
        t = r["target_id"]
        if t.startswith("oe:ind_"):
            if t not in industries:
                raise SystemExit(f"curated_label_terms: unknown industry {t}")
            if r["role"] != "industry":
                raise SystemExit(f"curated_label_terms: {r['term_id']} industry target needs role industry")
        elif t not in valid:
            raise SystemExit(f"curated_label_terms: {r['term_id']} target {t} not in the vocabulary")
        if r["role"] not in {"industry", "made", "worked", "made_or_worked"}:
            raise SystemExit(f"curated_label_terms: {r['term_id']} bad role {r['role']}")
        r["rx"] = re.compile(r["pattern"], re.I)
        r["ex"] = re.compile(r["exclude"], re.I) if r["exclude"] else None
        terms.append(r)
    return types, terms


# ---------------------------------------------------------------- records
def load_records() -> list[dict]:
    recs = []
    for ed, ed_label, fname in EDITIONS:
        data = json.loads((SRC / fname).read_text(encoding="utf-8"))
        for i, f in enumerate(data["features"], start=1):
            p = f["properties"]
            g = shape(f["geometry"])
            if not g.is_valid:
                g = make_valid(g)
            c = g.representative_point()
            recs.append({
                "record_id": f"os{ed}_{i:04d}",
                "edition": ed,
                "edition_label": ed_label,
                "map_name": clean(p.get("Map_Name")),
                "map_type": clean(p.get("Type")),
                "products_field": clean(p.get("Products")),
                "short_name": clean(p.get("Short_name")),
                "web_reference": clean(p.get("Web_refere")),
                "coder_first_date": clean(p.get("First_Date")),
                "coder_last_date": clean(p.get("Last_Date")),
                "coder_quality": clean(p.get("QualityCon")),
                "lon": f"{c.x:.6f}",
                "lat": f"{c.y:.6f}",
                "area_m2": f"{area_m2(g):.0f}",
                "_geom": g,
                "_feature_geom": f["geometry"],
            })
    return recs


def build_sites(recs: list[dict]) -> dict[str, list[dict]]:
    early = [r for r in recs if r["edition"] == "1865"]
    late = [r for r in recs if r["edition"] == "1893"]
    parent = {r["record_id"]: r["record_id"] for r in recs}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    tree = STRtree([r["_geom"] for r in late])
    for e in early:
        ge = e["_geom"]
        for j in tree.query(ge):
            gl = late[int(j)]["_geom"]
            inter = ge.intersection(gl).area
            if inter and inter / min(ge.area, gl.area) >= OVERLAP_SAME_PLOT:
                a, b = find(e["record_id"]), find(late[int(j)]["record_id"])
                if a != b:
                    parent[max(a, b)] = min(a, b)
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in recs:
        groups[find(r["record_id"])].append(r)
    sites = {}
    for root, members in groups.items():
        sid = "ldn_site_" + min(m["record_id"] for m in members)
        for m in members:
            m["site_id"] = sid
        sites[sid] = sorted(members, key=lambda m: m["record_id"])
    return dict(sorted(sites.items()))


# ---------------------------------------------------------------- links
def link_record(r: dict, types: dict, terms: list[dict], industries: dict) -> list[dict]:
    text_parts = [("map_label", r["map_name"]), ("products_field", r["products_field"])]
    links = []
    label_inds = set()
    for t in terms:
        for basis, text in text_parts:
            if not text:
                continue
            m = t["rx"].search(text)
            if not m or (t["ex"] and t["ex"].search(text)):
                continue
            links.append({
                "target_id": t["target_id"],
                "target_label": t["target_label"],
                "role": t["role"],
                "basis": basis,
                "evidence": text,
                "matched": m.group(0),
                "term_id": t["term_id"],
                "relation": "",
            })
            if t["role"] == "industry":
                label_inds.add(t["target_id"])
            break  # one link per term per record; the label wins over the Products field
    ty = types.get(r["map_type"])
    if ty is None and r["map_type"]:
        raise SystemExit(f"map type {r['map_type']!r} missing from curated_site_types.tsv")
    if ty and ty["ids"]:
        if label_inds:
            # The label names the process; keep the class only where it agrees.
            for i in ty["ids"]:
                if i in label_inds:
                    for ln in links:
                        if ln["target_id"] == i:
                            ln["relation"] = "label_and_type_agree"
        else:
            for i in ty["ids"]:
                links.append({
                    "target_id": i,
                    "target_label": industries[i]["label"],
                    "role": "industry",
                    "basis": "map_type",
                    "evidence": r["map_type"],
                    "matched": r["map_type"],
                    "term_id": "",
                    "relation": ty["relation"],
                })
    # dedupe by target (keep first: label before products before type)
    seen, out = set(), []
    for ln in links:
        if ln["target_id"] in seen:
            continue
        seen.add(ln["target_id"])
        out.append(ln)
    return out


def continuity(members: list[dict]) -> str:
    eds = {m["edition"] for m in members}
    if eds == {"1865"}:
        return "early_only"
    if eds == {"1893"}:
        return "late_only"
    e = [m for m in members if m["edition"] == "1865"]
    l = [m for m in members if m["edition"] == "1893"]
    if {norm_name(m["map_name"]) for m in e} & {norm_name(m["map_name"]) for m in l}:
        return "same_works"
    ei = {i for m in e for i in m["_industries"]} | {m["map_type"] for m in e}
    li = {i for m in l for i in m["_industries"]} | {m["map_type"] for m in l}
    if ei & li:
        return "same_use_renamed"
    return "changed_use"


# ---------------------------------------------------------------- main
def main() -> None:
    valid, industries = load_vocab()
    types, terms = load_curated(valid, industries)
    recs = load_records()
    sites = build_sites(recs)

    link_rows = []
    for r in recs:
        links = link_record(r, types, terms, industries)
        r["_links"] = links
        r["_industries"] = [l["target_id"] for l in links if l["role"] == "industry"]
        r["_commodities"] = [l["target_id"] for l in links if l["role"] != "industry"]
        for l in links:
            link_rows.append({"record_id": r["record_id"], "site_id": r["site_id"],
                              "edition": r["edition"], "map_name": r["map_name"], **l})

    # records
    rec_fields = ["record_id", "site_id", "edition", "edition_label", "map_name", "map_type",
                  "products_field", "short_name", "web_reference", "coder_first_date",
                  "coder_last_date", "coder_quality", "lon", "lat", "area_m2",
                  "industry_ids", "commodity_ids", "candidate_industry"]
    for r in recs:
        r["industry_ids"] = ";".join(r["_industries"])
        r["commodity_ids"] = ";".join(r["_commodities"])
        ty = types.get(r["map_type"], {})
        r["candidate_industry"] = "" if r["_industries"] else ty.get("candidate_industry", "")
    write_tsv(DIR / "london_industry_records.tsv", recs, rec_fields)

    # sites
    site_rows = []
    for sid, members in sites.items():
        cont = continuity(members)
        e = [m for m in members if m["edition"] == "1865"]
        l = [m for m in members if m["edition"] == "1893"]
        # what the original coder said: an 1890s record dated 1860 was on the first map
        coder = ""
        if l:
            coder = "continuous" if any(m["coder_first_date"] not in ("", "0") and int(m["coder_first_date"]) < 1890 for m in l) else "new_by_1890s"
        g = members[0]["_geom"].centroid
        site_rows.append({
            "site_id": sid,
            "continuity": cont,
            "coder_reading": coder,
            "records_1865": ";".join(m["record_id"] for m in e),
            "names_1865": " | ".join(m["map_name"] for m in e),
            "types_1865": " | ".join(m["map_type"] for m in e),
            "records_1893": ";".join(m["record_id"] for m in l),
            "names_1893": " | ".join(m["map_name"] for m in l),
            "types_1893": " | ".join(m["map_type"] for m in l),
            "industry_ids": ";".join(sorted({i for m in members for i in m["_industries"]})),
            "commodity_ids": ";".join(sorted({c for m in members for c in m["_commodities"]})),
            "lon": f"{g.x:.6f}", "lat": f"{g.y:.6f}",
        })
    write_tsv(DIR / "london_industry_sites.tsv", site_rows,
              ["site_id", "continuity", "coder_reading", "records_1865", "names_1865", "types_1865",
               "records_1893", "names_1893", "types_1893", "industry_ids", "commodity_ids", "lon", "lat"])

    write_tsv(DIR / "london_industry_links.tsv", link_rows,
              ["record_id", "site_id", "edition", "map_name", "target_id", "target_label", "role",
               "basis", "relation", "matched", "evidence", "term_id"])

    # review queue: unplaced labels, and gazetteer leads not covered by the terms
    gaz = defaultdict(set)
    for g in read_tsv(GROUNDING / "commodity_gazetteer.tsv"):
        gaz[g["surface_norm"]].add((g["concept_id"], g["pref_label"]))
    unplaced = Counter()
    unplaced_eg = {}
    leads = Counter()
    for r in recs:
        if not r["_commodities"] and not any(l["basis"] != "map_type" for l in r["_links"]):
            key = (r["map_name"], r["map_type"])
            unplaced[key] += 1
            unplaced_eg.setdefault(key, r["record_id"])
        words = norm_name(r["map_name"] + " " + r["products_field"]).split()
        got = set(r["_commodities"])
        # words a curated term already read (perhaps at substance-group level) are not leads
        read = " | ".join(norm_name(l["matched"]) for l in r["_links"] if l["term_id"])
        for n in (3, 2, 1):
            for i in range(len(words) - n + 1):
                k = " ".join(words[i:i + n])
                if re.search(r"\b" + re.escape(k) + r"\b", read):
                    continue
                for cid, lab in gaz.get(k, ()):
                    if cid not in got:
                        leads[(k, cid, lab)] += 1
    q = []
    for (name, ty), c in sorted(unplaced.items(), key=lambda x: (-x[1], x[0])):
        q.append({"kind": "unplaced_label", "text": name, "map_type": ty, "records": c,
                  "example_record": unplaced_eg[(name, ty)], "lead_id": "", "lead_label": ""})
    for (k, cid, lab), c in sorted(leads.items(), key=lambda x: (-x[1], x[0])):
        q.append({"kind": "gazetteer_lead", "text": k, "map_type": "", "records": c,
                  "example_record": "", "lead_id": cid, "lead_label": lab})
    write_tsv(DIR / "london_industry_review_queue.tsv", q,
              ["kind", "text", "map_type", "records", "example_record", "lead_id", "lead_label"])

    # geojson for the map
    feats = []
    for r in recs:
        feats.append({"type": "Feature", "geometry": r["_feature_geom"], "properties": {
            "record_id": r["record_id"], "site_id": r["site_id"], "edition": r["edition"],
            "map_name": r["map_name"], "map_type": r["map_type"], "products": r["products_field"],
            "industries": r["_industries"], "commodities": r["_commodities"],
            "candidate_industry": r["candidate_industry"]}})
    (DIR / "london_industry_sites.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8")

    write_report(recs, sites, site_rows, link_rows, types, industries, q)


def write_report(recs, sites, site_rows, link_rows, types, industries, queue) -> None:
    by_ed = Counter(r["edition"] for r in recs)
    cont = Counter(s["continuity"] for s in site_rows)
    both = [s for s in site_rows if s["records_1865"] and s["records_1893"]]
    agree = Counter((s["continuity"] != "early_only", s["coder_reading"]) for s in both)
    site_cont = {s["site_id"]: s["continuity"] for s in site_rows}
    coder_gone = Counter(site_cont[r["site_id"]] for r in recs
                         if r["edition"] == "1865" and r["coder_last_date"] == "1889")
    early_n = sum(coder_gone.values())
    same_but_new = sum(1 for s in both if s["continuity"] == "same_works" and s["coder_reading"] == "new_by_1890s")

    def placed(r):
        return bool(r["_industries"])

    lines = []
    A = lines.append
    A("# London industrial sites linked to the vocabulary")
    A("")
    A("Built by `scripts/build_london_industry_sites.py`. Source: the industry layers of the swipe-map "
      "project, digitised from the Ordnance Survey large-scale London maps (see `README.md`).")
    A("")
    A("## Entities")
    A("")
    A(f"- **{len(sites)} sites** (plots), from {by_ed['1865']} works on the c.1865–75 map and "
      f"{by_ed['1893']} on the c.1893–95 map. Works whose footprints overlap by at least half of the "
      f"smaller one are one site.")
    A(f"- On both maps: **{len(both)} sites**. Same works: {cont['same_works']}; same industry, new name: "
      f"{cont['same_use_renamed']}; **changed use: {cont['changed_use']}**.")
    A(f"- Only on the earlier map: {cont['early_only']}. Only on the later map: {cont['late_only']}.")
    A(f"- The original coder marked {early_n} early works as gone by 1889. {coder_gone['early_only']} of them "
      f"have no overlapping 1890s footprint. The others share a plot with an 1890s works: under a changed use "
      f"{coder_gone['changed_use']}, the same industry under a new name {coder_gone['same_use_renamed']}, and "
      f"the same name {coder_gone['same_works']}.")
    A(f"- Disagreements to review: {same_but_new} sites carry the same name on the same footprint in both "
      f"editions, but the coder dated the 1890s works as new. Generic names (*Saw Mill*, *Brewery*) may be a "
      f"new firm on an old plot; named works are more likely a coding slip.")
    A("")
    A("## Links to the ontology")
    A("")
    for ed, label, _ in EDITIONS:
        rs = [r for r in recs if r["edition"] == ed]
        A(f"- {label}: {sum(placed(r) for r in rs)} of {len(rs)} works placed in an industry of the "
          f"scheme; {sum(bool(r['_commodities']) for r in rs)} linked to at least one commodity named in "
          f"the label or Products field.")
    basis = Counter((l["role"] == "industry", l["basis"]) for l in link_rows)
    A(f"- Industry links: {basis[(True, 'map_label')] + basis[(True, 'products_field')]} from words in the "
      f"label, {basis[(True, 'map_type')]} from the coder's Type class alone.")
    A(f"- Commodity links: {sum(v for (ind, b), v in basis.items() if not ind)}, "
      f"to {len({l['target_id'] for l in link_rows if l['role'] != 'industry'})} distinct concepts or "
      f"substance groups.")
    A("")
    A("### By industry of the scheme (works per map)")
    A("")
    A("| Industry | c.1865–75 | c.1893–95 | Inputs in the end-use network |")
    A("|---|---:|---:|---:|")
    eun = Counter(r["industry_id"] for r in read_tsv(GROUNDING / "end_use_network_links.tsv"))
    ind_counts = Counter((r["edition"], i) for r in recs for i in r["_industries"])
    for iid, meta in sorted(industries.items(), key=lambda x: -(ind_counts[("1865", x[0])] + ind_counts[("1893", x[0])])):
        A(f"| {meta['label']} | {ind_counts[('1865', iid)]} | {ind_counts[('1893', iid)]} | {eun[iid]} |")
    A("")
    A("### Industries the scheme lacks")
    A("")
    A("Works the label and Type class cannot place in any of the 18 industries, by the candidate "
      "industry their Type class suggests. These are the gaps to fill, working from the industries "
      "back to their inputs, before these sites can join the commodity chains.")
    A("")
    A("| Candidate industry | c.1865–75 | c.1893–95 |")
    A("|---|---:|---:|")
    cand = Counter((r["edition"], r["candidate_industry"] or "(none: General/Error class)") for r in recs if not r["_industries"])
    for c in sorted({k[1] for k in cand}, key=lambda c: (-(cand[("1865", c)] + cand[("1893", c)]), c)):
        A(f"| {c} | {cand[('1865', c)]} | {cand[('1893', c)]} |")
    A("")
    A("### Most-linked commodities")
    A("")
    A("| Commodity | Role | Works |")
    A("|---|---|---:|")
    cc = Counter((l["target_id"], l["target_label"], l["role"]) for l in link_rows if l["role"] != "industry")
    for (cid, lab, role), c in cc.most_common(30):
        A(f"| {lab} (`{cid}`) | {role} | {c} |")
    A("")
    A("## Review queue")
    A("")
    kinds = Counter(q["kind"] for q in queue)
    A(f"`london_industry_review_queue.tsv`: {kinds['unplaced_label']} labels with no link from their own "
      f"words (generic names such as *Chemical Works* or *Phoenix Works*, or terms not yet curated), and "
      f"{kinds['gazetteer_lead']} commodity-gazetteer hits that the curated terms do not use. Many leads "
      f"are false (*Phoenix* → Dates, *West Ham* → Hams); they are leads for new terms, never links.")
    A("")
    A("## What these links do and do not say")
    A("")
    A("- A link says the map names the works by a word for that industry or commodity, in that edition. "
      "*made* and *worked* follow the word (a *Glue Works* made glue; a *Rice Mill* worked rice).")
    A("- The inputs that the end-use network gives for an industry come from the commercial dictionaries. "
      "They say what the industry used, not what any one factory bought. Firm-level inputs need the "
      "business records.")
    (DIR / "LONDON_INDUSTRY_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
