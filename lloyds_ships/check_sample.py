"""Draw a sample of links (and refused pairs) from a linker run, and make one image per pair from the page scans.

    python3 check_sample.py runs/r5_plus_gapfill.tsv  N_PER_KIND  SEED      -> check/sample.tsv, check/render.sh
    (run check/render.sh, which renders the pages on spark and copies them back)
    python3 check_sample.py --crop                                           -> check/pair_NN.jpg

Kinds: links on the same name, on a name one letter apart, twins (name differs), on the official number alone,
gap-filled, and pairs the guard refused. Volumes of 1830-33 are left out: their page can only be estimated."""
import csv, random, sys, os, subprocess, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from locate_entry import locate
OUT = "check"
PDFROOT = "/mnt/data/jic823/Lloyd's Register of Ships/Volumes"
REMOTE = "/mnt/data/jic823/lloyds_1830s/check/linkreview"
def kind(r):
    if r.get("refused_because"): return "refused_by_guard"
    ev = r["evidence"]
    if "same_volume_repeat" in ev: return None
    if "gap_fill" in ev: return "gap_fill"
    return {"same": "same_name", "one_letter_apart": "one_letter_apart", "name_differs": "twin_name_differs", "official_number": "official_number_alone", "renamed": "renamed"}[r["name_match"]]
def sample(run, n, seed):
    os.makedirs(OUT, exist_ok=True)
    base = run[:-4]
    links = list(csv.DictReader(open(LINKS, encoding="utf-8"), delimiter="\t"))
    refused = list(csv.DictReader(open(base + ".refused.tsv", encoding="utf-8"), delimiter="\t"))
    early = lambda e: e[:4] <= "1833"
    by = collections.defaultdict(list)
    for r in links + refused:
        k = kind(r)
        if k and not early(r["entry_a"]) and not early(r["entry_b"]): by[k].append(r)
    random.seed(seed); pick = []
    for k in os.environ.get("KINDS", "same_name,one_letter_apart,twin_name_differs,official_number_alone,gap_fill,refused_by_guard").split(","):
        pick += [(k, r) for r in random.sample(by[k], min(n, len(by[k])))]
    ent = {}
    for r in csv.DictReader(open(run, encoding="utf-8"), delimiter="\t"): ent[r["entry_id"]] = r
    with open(f"{OUT}/sample.tsv", "w", newline="", encoding="utf-8") as fh, open(f"{OUT}/render.sh", "w") as sh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["pair", "kind", "score", "evidence", "entry", "page", "frac", "how", "ship_name", "rig", "master", "tons", "built_where", "built_when", "owners", "port", "verdict", "note"])
        sh.write(f"#!/bin/bash\nssh spark 'mkdir -p {REMOTE}'\n")
        pages = set()
        for n_, (k, r) in enumerate(pick):
            for e in (r["entry_a"], r["entry_b"]):
                loc = locate(e); x = ent.get(e, {})
                v, d, pg, frac, how = loc if loc else ("", "", "", "", "not located")
                w.writerow([f"{n_:02d}", k, r["score"], r["evidence"] + (" | " + r["refused_because"] if r.get("refused_because") else ""), e, pg, frac, how,
                            x.get("ship_name", ""), x.get("rig", ""), x.get("master", ""), x.get("tons", ""), x.get("built_where", ""), x.get("built_when", ""), x.get("owners", ""), x.get("port_belonging_to", ""), "", ""])
                if loc: pages.add((v, d, pg))
        for v, d, pg in sorted(pages):
            year = v[:4]
            sh.write(f"""ssh spark 'P=$(ls "{PDFROOT}/{year}/"*"[{d}"*.pdf | head -1); pdftoppm -r 150 -f {pg} -l {pg} -singlefile -jpeg "$P" {REMOTE}/{v}_p{pg}'\n""")
        sh.write(f"mkdir -p {OUT}/pages && rsync -a 'spark:{REMOTE}/' {OUT}/pages/\n")
    print(len(pick), "pairs,", len(pages), "pages to render;", dict(collections.Counter(k for k, r in pick)))
def crop():
    from PIL import Image
    rows = list(csv.DictReader(open(f"{OUT}/sample.tsv", encoding="utf-8"), delimiter="\t"))
    by = collections.defaultdict(list)
    for r in rows: by[r["pair"]].append(r)
    for p, rs in by.items():
        parts = []
        for r in rs:
            f = f"{OUT}/pages/{r['entry'].rsplit('_', 1)[0]}_p{r['page']}.jpg"
            if not os.path.exists(f): continue
            im = Image.open(f); W, H = im.size; c = float(r["frac"] or .5)
            y0 = max(0, int(H * (0.04 + 0.92 * c) - 0.13 * H)); y1 = min(H, y0 + int(0.26 * H))
            parts.append(im.crop((0, y0, W, y1)))
        if not parts: continue
        out = Image.new("RGB", (max(x.size[0] for x in parts), sum(x.size[1] for x in parts) + 12 * (len(parts) - 1)), "red")
        y = 0
        for x in parts: out.paste(x, (0, y)); y += x.size[1] + 12
        out.save(f"{OUT}/pair_{p}.jpg", quality=85)
    print("cropped", len(by), "pairs")
if __name__ == "__main__":
    if sys.argv[1] == "--crop": crop()
    else:
        LINKS = sys.argv[4] if len(sys.argv) > 4 else sys.argv[1].replace(".tsv", "") + "_links.tsv"
        sample(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
