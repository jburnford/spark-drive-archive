"""Former and later names printed with an entry: "(ex William D. Lawrence)", "(late Atlantic)", "Now named Joquina".

Writes renamings.tsv: entry_id, vol, kind (former | later), other_name, text (the note as read).
The entry ids follow the same row numbering as entries_<vol>.tsv: ships_split.py numbers the rows of
ships_<year>_<book>.tsv, and parse_late.py the rows of ships_late_<key>.tsv.
link_ships.py reads this file for its renaming pass. Nothing is corrected here: names are as Chandra read them,
with dates, notes and quotes trimmed."""
import csv, re, glob, collections, sys
csv.field_size_limit(10**9)

FORMER = re.compile(r"\((?:ex|late)\.?\s*([^)]{2,90})\)|\blate ([A-Z][^¦;()]{1,40})|(?<![A-Za-z])ex[- ]([A-Z][^¦;()]{1,40})")
LATER = re.compile(r"\b(?:[Nn]ow|[Nn]ew) named,?\s*([^¦;]{2,50})")
NOT_NAME = re.compile(r"^(?:steamer|sailing ?vessel|sail|ship|barque|brig|schooner|yacht|hulk|steam|sv|ss|s\.s\.|s)\b", re.I)

def clean(s):
    s = re.split(r"\s+[—–-]\s*See\b|\bSee No\b|[—–]\s*$", s)[0]
    s = re.sub(r"[\"'“”‘’]", "", s)
    s = re.sub(r"\s*\b\d{2}\s*-\s*\d{2}\b.*$|\s*-\d{2}\b.*$|\s+\d{2,4}\b.*$", "", s)      # "-88", "75-88", trailing numbers
    s = re.sub(r"\s+(?:[FfRrZz]\.? ?&|Y\.?M\.|pt\b|I\.B\.|c\.f\.|Srprs|Drp\.).*$", "", s)    # survey notes run on
    s = re.sub(r"[\s,.;:]+$", "", s).strip()
    return s

def names(text, rx, kind):
    out = []
    for m in rx.finditer(text):
        raw = next(g for g in m.groups() if g)
        for part in re.split(r",\s*(?:ex\.?\s*)?|;\s*|\s+ex\s+", raw):
            n = clean(part)
            if len(re.sub(r"[^A-Za-z]", "", n)) >= 3 and not NOT_NAME.match(n) and re.match(r"[A-Z]", n): out.append((kind, n, m.group(0)[:80]))
    return out

def rows_early():
    for f in sorted(glob.glob("ships_18*_*.tsv")):
        rows = list(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t"))
        if not rows: continue
        vol = rows[0]["year"] + {"shipowners": "S", "underwriters": "U"}.get(rows[0]["book"], "")
        for n, r in enumerate(rows): yield f"{vol}_{n:05d}", vol, r["name_rig_master"] + " ¦ " + r["rest"]

def rows_late():
    for f in sorted(glob.glob("ships_late_*.tsv")):
        key = f[len("ships_late_"):-4]
        for n, r in enumerate(csv.DictReader(open(f, encoding="utf-8"), delimiter="\t")):
            yield f"{key}_{n:05d}", key, " ¦ ".join(v for k, v in r.items() if k not in ("volume", "chunk", "year", "table") and v)

if __name__ == "__main__":
    out = []; st = collections.Counter()
    for eid, vol, text in list(rows_early()) + list(rows_late()):
        seen = set()
        for kind, n, raw in names(text, FORMER, "former") + names(text, LATER, "later"):
            if (kind, n) in seen: continue
            seen.add((kind, n)); out.append((eid, vol, kind, n, raw)); st[kind] += 1
    with open("renamings.tsv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n"); w.writerow(["entry_id", "vol", "kind", "other_name", "text"]); w.writerows(out)
    print(f"{len(out):,} names from {len({o[0] for o in out}):,} entries", dict(st))
    print("by volume:", dict(collections.Counter(o[1] for o in out)))
