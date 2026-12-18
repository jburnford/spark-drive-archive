"""Keep the register of assertion and quote IRIs, so that an IRI once given never moves to other content.
Rerunnable; run it after any change to curated_v5_links.tsv and before export_rdf.py, which refuses to run on a link
the register does not cover.

    python3 industry_ontology/iri_register.py           # update curated/curated_v5_iri_register.tsv
    python3 industry_ontology/iri_register.py --check   # fail if the register is out of date (changes nothing)

Round-three review (Astra, 2026-12-17, blocker 7): numbering the materials of a link by their position, and keeping
one quote id whatever the quote, would let a published IRI come to mean something else. So:
  - an assertion key belongs to one (link, material) pair. The first material of a link gets the bare link id, any
    later one the next unused __mN, whatever its position in material_ids. Reordering materials changes nothing.
  - a quote key belongs to one quote text (whitespace-normalised hash). A substituted quote gets the next __qN and the
    old key is marked superseded, pointing to the new one.
  - a material taken off a link, or a withdrawn link, keeps its key as withdrawn; a material replaced by another is
    superseded by the new pair's key. Keys are never deleted or reused.
The register was first seeded (2026-12-17) from the links as committed in 2b208ccb, the last state before the pilot
changed quotes and materials, so the pilot's own substitutions (R0006, R2357 quotes; E829 material) are recorded.
"""
import argparse
import csv
import hashlib
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
CUR = HERE / "curated"
REG = CUR / "curated_v5_iri_register.tsv"
SEED_COMMIT = "2b208ccb"
COLS = ["key", "kind", "link_id", "material_id", "quote_sha1", "status", "replaced_by", "changed_on", "note"]


def qhash(q):
    return hashlib.sha1(re.sub(r"\s+", " ", q).strip().encode("utf-8")).hexdigest()[:16]


def mats(l):
    return [m.strip() for m in l["material_ids"].split(";") if m.strip()]


def rd(text):
    return list(csv.DictReader(text.splitlines(), delimiter="\t"))


class Register:
    def __init__(self, rows):
        self.rows, self.by_key, self.idx = [], {}, {}
        for r in rows:
            self.add(**r)

    def keys(self, kind, lid):
        return self.idx.get((kind, lid), [])

    def mint(self, kind, lid, suffix):
        taken = {r["key"] for r in self.keys(kind, lid)}
        if kind == "assertion" and lid not in taken:
            return lid
        n = 2 if kind == "assertion" else 1
        while f"{lid}__{suffix}{n}" in taken:
            n += 1
        return f"{lid}__{suffix}{n}"

    def add(self, **kw):
        r = {c: "" for c in COLS} | kw
        self.rows.append(r); self.by_key[r["key"]] = r
        self.idx.setdefault((r["kind"], r["link_id"]), []).append(r)
        return r

    def apply(self, links, withdrawn, today, why):
        """Bring the register up to the given links; return the number of rows added or changed."""
        n = 0
        live_ids = {l["link_id"] for l in links}
        for l in links:
            lid = l["link_id"]
            # assertions: one key per (link, material)
            cur = {r["material_id"]: r for r in self.keys("assertion", lid) if r["status"] == "current"}
            want = mats(l)
            new_keys = []
            for m in want:
                if m not in cur:
                    k = self.mint("assertion", lid, "m")
                    self.add(key=k, kind="assertion", link_id=lid, material_id=m, status="current",
                             changed_on=today, note=why); n += 1
                    new_keys.append(k)
            gone = [r for m, r in cur.items() if m not in want]
            for r in gone:
                r["status"] = "superseded" if len(gone) == len(new_keys) == 1 else "withdrawn"
                r["replaced_by"] = new_keys[0] if r["status"] == "superseded" else ""
                r["changed_on"] = today; r["note"] += f"; material no longer on the link ({why})"; n += 1
            # quote: one key per quote text
            h = qhash(l["quote"])
            curq = [r for r in self.keys("evidence", lid) if r["status"] == "current"]
            if not curq or curq[0]["quote_sha1"] != h:
                k = self.mint("evidence", lid, "q")
                self.add(key=k, kind="evidence", link_id=lid, quote_sha1=h, status="current",
                         changed_on=today, note=why); n += 1
                for r in curq:
                    r["status"], r["replaced_by"], r["changed_on"] = "superseded", k, today
                    r["note"] += f"; quote substituted ({why})"; n += 1
        for r in self.rows:
            if r["status"] == "current" and r["link_id"] not in live_ids:
                r["status"], r["changed_on"] = "withdrawn", today
                r["note"] += "; link withdrawn" + (f": {withdrawn[r['link_id']]}" if r["link_id"] in withdrawn else "")
                n += 1
        return n


def load(path):
    return {r["link_id"]: r for r in csv.DictReader(open(path, encoding="utf-8"), delimiter="\t")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--reseed", action="store_true", help="rebuild from the seed commit (only before anything is published)")
    a = ap.parse_args()
    links = list(load(CUR / "curated_v5_links.tsv").values())
    withdrawn = {k: v["reason"] for k, v in load(CUR / "curated_v5_withdrawn_links.tsv").items()}
    today = date.today().isoformat()
    if REG.exists() and not a.reseed:
        reg = Register(list(csv.DictReader(open(REG, encoding="utf-8"), delimiter="\t")))
        seeded = 0
    else:
        if a.check:
            sys.exit(f"{REG.name} missing: run iri_register.py")
        seed = rd(subprocess.run(["git", "show", f"{SEED_COMMIT}:industry_ontology/curated/curated_v5_links.tsv"],
                                 cwd=HERE, capture_output=True, text=True, check=True).stdout)
        reg = Register([])
        seeded = reg.apply(seed, {}, today, f"seeded from {SEED_COMMIT}")
    n = reg.apply(links, withdrawn, today, "curated_v5_links.tsv")
    if a.check:
        if n:
            sys.exit(f"{REG.name} is out of date ({n} change(s)): run iri_register.py")
        print(f"{REG.name} up to date")
        return
    # sanity: keys unique; each current link/material and quote has exactly one current key
    keys = [r["key"] for r in reg.rows]
    assert len(keys) == len(set(keys)), "duplicate key"
    with open(REG, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLS, delimiter="\t", lineterminator="\n")
        w.writeheader(); w.writerows(sorted(reg.rows, key=lambda r: (r["link_id"], r["kind"], r["key"])))
    st = {}
    for r in reg.rows:
        st[(r["kind"], r["status"])] = st.get((r["kind"], r["status"]), 0) + 1
    print(f"{REG.name}: seeded {seeded}, changed {n}; " + ", ".join(f"{k[0]} {k[1]} {v}" for k, v in sorted(st.items())))


if __name__ == "__main__":
    main()
