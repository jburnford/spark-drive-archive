"""Official numbers for the 1872-1885 volumes, which the early parser leaves inside the name cell or the notes.

Reads ships_<year>_lloyds_register.tsv, writes official_nos_1870s.tsv (entry_id, official_no, where_found).
The number is the first free-standing number of 3 to 5 digits in the name cell; failing that, in the first note
(the small type under the name). Horse-power ("80HP"), "No. 6715" (a re-naming warrant) and dates are passed over.
Nothing is corrected. A number found this way is only a candidate: use it where volumes agree."""
import csv, re
NUM = re.compile(r"(?<![\d.,/])(?<!No\. )(?<!No\.)(\d{3,5})(?![\d,./]|\s?HP|\s?yrs|\s?mo)")
def find(text):
    for m in NUM.finditer(text):
        n = m.group(1)
        if text[max(0, m.start() - 4):m.start()].strip().lower().endswith(("no", "no.")): continue
        return n
    return ""
F1883 = re.compile(r"(\d{3,6})(?:\s+[A-Z]\.?\s?[A-Z]\.?\s?[A-Z]\.?\s?[A-Z]\.?)?")          # signal letters with stops, or without (1885: "29847 QHJS")
def official_1883(row):
    """1877-1885 print the official number as the first note, alone or before the signal letters ("14458 L.N.F.T.").
    Tonnage figures there come in pairs ("141 134") and are not taken."""
    rest = row["rest"]
    if "notes:" not in rest: return "", ""
    m = F1883.fullmatch(rest.split("notes:", 1)[1].split("¦")[0].strip())
    return (m.group(1), "first_note") if m else ("", "")
def official(row):
    name = row["name_rig_master"].split("¦")[0]
    n = find(name)
    if n: return n, "name_cell"
    rest = row["rest"]
    if "notes:" in rest:
        first = rest.split("notes:", 1)[1].split("¦")[0]
        n = find(first)
        if n: return n, "first_note"
    return "", ""
if __name__ == "__main__":
    with open("official_nos_1870s.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(["entry_id", "official_no", "where_found"])
        for y in (1872, 1873, 1874, 1875, 1876, 1877, 1878, 1879, 1880, 1881, 1882, 1883, 1884, 1885):
            rows = list(csv.DictReader(open(f"ships_{y}_lloyds_register.tsv", encoding="utf-8"), delimiter="\t")); k = 0
            for n, r in enumerate(rows):
                o, src = official_1883(r) if y >= 1877 else official(r)
                if o: w.writerow([f"{y}_{n:05d}", o, src]); k += 1
            print(y, len(rows), "rows,", k, f"with a candidate official number ({100*k/len(rows):.0f}%)")
