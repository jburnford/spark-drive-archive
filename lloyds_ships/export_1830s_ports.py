"""Write the repo's extract of the 1830s Lloyd's Register places: ports/lloyds_1830s_ports.tsv.

One row per name as printed, with how many ship entries give it as the port the ship belongs to, as the
destined voyage, and as where the ship was built. Kept: names linked to a gazetteer port by an exact name, a
vowel-dropping contraction, an apostrophe contraction, a form cut short with a full stop, or a curated
decision; curated names that are not ports; and curated ports new to the gazetteer, with their Wikidata entry.
Left out: names linked only by the two looser rules, and unlinked names (they stay in the working table)."""
import csv, sys, collections
OUT = sys.argv[1]
STRONG = {"exact", "vowels_dropped", "apostrophe", "cut_short", "curated_port"}
NEW = {r["means"]: r for r in csv.DictReader(open("curated_1830s_new_ports.tsv", encoding="utf-8"), delimiter="\t")}
A = {}
for r in csv.DictReader(open("places_1830s.tsv", encoding="utf-8"), delimiter="\t"):
    b = r["link_basis"]
    if b == "curated_port_not_in_gazetteer" and r["linked_name"] in NEW:
        n = NEW[r["linked_name"]]; r.update(link_basis="curated_new_port", wikidata_qid=n["wikidata_qid"], linked_name=n["wd_label"], lat=n["lat"], lon=n["lon"]); r["wd_description"] = n["wd_description"]
    elif not (b in STRONG or b in ("curated_region", "curated_trade", "curated_not_a_place")): continue
    a = A.setdefault(r["place_as_printed"], {"port_belonging_to": 0, "destined_voyage": 0, "built_where": 0, "years": collections.Counter(), "r": r})
    a[r["role"]] += int(r["entries"])
    for y in r["entries_by_year"].split(): a["years"][y.split(":")[0]] += int(y.split(":")[1])
rows = []
for name, a in A.items():
    r = a["r"]; b = r["link_basis"]
    rows.append([name, a["port_belonging_to"], a["destined_voyage"], a["built_where"], " ".join(sorted(a["years"])), b,
                 r["gazetteer_port_id"], r["wikidata_qid"] if b == "curated_new_port" else "", r["linked_name"], r.get("wd_description", ""),
                 r["lat"] if b == "curated_new_port" else "", r["lon"] if b == "curated_new_port" else ""])
rows.sort(key=lambda x: (-(x[1] + x[2] + x[3]), x[0]))
with open(OUT, "w", newline="", encoding="utf-8") as fh:
    fh.write("# Places named in Lloyd's Register of Shipping, 1830 (Shipowners' book), 1833 (Underwriters' book), 1834 and 1838.\n"
             "# PROVISIONAL: one machine reading (Chandra OCR) of four volumes, not checked by hand; more volumes are expected to correct it.\n"
             "# The registers contract most names (Sndrlnd, Liverp'l). link_basis says how a printed form was read; the registers print no positions.\n")
    w = csv.writer(fh, delimiter="\t", lineterminator="\n")
    w.writerow("place_as_printed home_port_entries destination_entries built_entries volumes link_basis gazetteer_port_id wikidata_qid linked_name wd_description lat lon".split())
    w.writerows(rows)
c = collections.Counter(r[5] for r in rows); print(len(rows), "rows", dict(c))
