#!/usr/bin/env python3
"""Distance from each placed directory entry of a test-work firm to the works on the map.

Reads the 50-works test (sample50.tsv, verdicts50.tsv) and entries_placed.tsv from
build_london_street_layer.py; prints one line per firm and a summary. Internal use."""
import argparse, csv, math, re
import pandas as pd
import pyproj


def norm(t):
    t = re.sub(r"\b(?:lim(?:ited)?|ltd|co|company|and|the|sons?)\b\.?", " ", t.lower())
    return re.sub(r"[^a-z]", "", t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--test-dir", required=True)
    ap.add_argument("--placed", required=True)
    args = ap.parse_args()
    tr = pyproj.Transformer.from_crs(4326, 27700, always_xy=True)
    sample = {r["test_id"]: r for r in csv.DictReader(open(f"{args.test_dir}/sample50.tsv"),
                                                      delimiter="\t")}
    P = pd.read_csv(args.placed, sep="\t", keep_default_na=False)
    P["n"] = P.name.map(norm)
    out = []
    for v in csv.DictReader(open(f"{args.test_dir}/verdicts50.tsv"), delimiter="\t"):
        if v["verdict"] not in ("match", "probable") or not v["firm"]:
            continue
        s = sample[v["test_id"]]
        wx, wy = tr.transform(float(s["lon"]), float(s["lat"]))
        firms = [re.split(r",\s+(?=[a-z(])|\s+\(", f.strip())[0]
                 for f in re.split(r";|\bor\b", v["firm"]) if f.strip()]
        best = None
        for f in firms:
            nf = norm(f)
            if len(nf) < 4:
                continue
            hit = P[P.n.str.startswith(nf[:12])]
            for _, r in hit.iterrows():
                d = math.hypot(r.x - wx, r.y - wy)
                if best is None or d < best[0]:
                    best = (d, r)
        if best is None:
            out.append((v["test_id"], v["verdict"], v["firm"][:40], None, "", "", ""))
        else:
            d, r = best
            out.append((v["test_id"], v["verdict"], v["firm"][:40], round(d), r.street_key,
                        r.precision, r.src))
    for o in out:
        print("\t".join("" if x is None else str(x) for x in o))
    ds = [o[3] for o in out if o[3] is not None]
    if ds:
        ds.sort()
        print(f"\n{len(out)} firms; placed {len(ds)}; median {ds[len(ds)//2]} m; "
              f"within 100 m {sum(d <= 100 for d in ds)}, within 250 m {sum(d <= 250 for d in ds)}")


if __name__ == "__main__":
    main()
