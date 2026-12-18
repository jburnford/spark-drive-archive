"""Check readers' quotes against the OCR they cite.

usage: python3 industry_ontology/reading/check_quotes.py RESULTS.json OUT.tsv

RESULTS.json is a list of reader results ({group, links: [...]}). Each link is checked:
  found      the quote occurs in the cited volume (after normalising case, whitespace, markup and OCR hyphenation);
  page_ok    the hit lies within 2 scan pages of the scan page the reader gave (blank when no page was given);
  cd_words   Cd. 6320 quotes must be 15 words or fewer.
A link is kept only when found is yes and the Cd. 6320 rule holds; page mismatches are kept and flagged.
"""
import glob, json, re, sys
from functools import lru_cache
from pathlib import Path

RELAY = Path("/home/jic823/ocr_relay_all")   # OCR relay copied out of a session scratchpad (2026-12-16)
EB = Path("/home/jic823/encyclopedia2-26/article_data")
MARK = re.compile(r"^(\d+)-{6,}\s*$")


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = s.replace("—", "-").replace("–", "-").replace("ſ", "s")
    s = re.sub(r"<[^>]+>", " ", s)
    s = re.sub(r"[*_#`|\\]", "", s)
    s = re.sub(r"-\s*\n\s*", "", s)          # hyphen at a line end
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def loose(s):
    return re.sub(r"[^a-z0-9]+", "", norm(s))


@lru_cache(maxsize=64)
def volume_pages(vol):
    """[(scan_page, text)] for a relay volume."""
    d = RELAY / vol
    if not d.is_dir():
        return None
    md = sorted(d.glob("*/*.md")) or sorted(d.glob("*.md"))
    if not md:
        return None
    pages, cur, buf = [], 0, []
    for line in open(md[0], encoding="utf-8", errors="replace"):
        m = MARK.match(line)
        if m:
            pages.append((cur, "".join(buf))); cur, buf = int(m.group(1)), []
        else:
            buf.append(line)
    pages.append((cur, "".join(buf)))
    return pages


@lru_cache(maxsize=1)
def eb_index():
    idx = {}
    for fp in sorted(EB.glob("EB.1[56]_*.jsonl")):
        for line in open(fp, encoding="utf-8"):
            d = json.loads(line)
            idx.setdefault(d["identifier"], []).append(d)
    return idx


def find(link):
    q, vol = link["quote"], link["source_volume_id"].strip()
    lq = loose(q)
    if len(lq) < 12:
        return "no", "", "quote too short"
    m = re.search(r"EB\.1[56]\s+(\d{6,})", vol + " " + link.get("source_citation", ""))
    if m or vol.startswith("EB"):
        ident = m.group(1) if m else re.sub(r"\D", "", vol)
        arts = eb_index().get(ident, [])
        for a in arts:
            if lq in loose(a["body_text"]):
                return "yes", str(a.get("image_page_start", "")), a["headword"]
        # the reader may have given the volume, not the article: search the edition's whole volume file
        return "no", "", f"not in EB {ident} ({len(arts)} articles)"
    pages = volume_pages(vol)
    if pages is None:
        return "no", "", f"volume {vol!r} not in the OCR relay"
    cited = str(link.get("scan_page", "")).strip()
    for scan, text in pages:                    # the cited page first: table labels repeat across a volume
        if str(scan) == cited and lq in loose(text):
            return "yes", str(scan), ""
    for i, (scan, text) in enumerate(pages):
        if lq in loose(text):
            return "yes", str(scan), ""
    for i in range(len(pages) - 1):            # quote running over a page break
        if lq in loose(pages[i][1][-3000:] + pages[i + 1][1][:3000]):
            return "yes", str(pages[i][0]), "runs over a page break"
    return "no", "", "not found in volume"


def main():
    res = json.load(open(sys.argv[1]))
    rows = []
    for r in res:
        if not r:
            continue
        for l in r.get("links", []):
            found, hit, note = find(l)
            sp = re.sub(r"\D", "", l.get("scan_page", "") or "")
            page_ok = "" if not (sp and hit and found == "yes" and hit.isdigit()) else ("yes" if abs(int(sp) - int(hit)) <= 2 else "no")
            cd = "cd6320" in l["source_volume_id"] or "Cd. 6320" in l.get("source_citation", "")
            words = len(l["quote"].split())
            keep = found == "yes" and (not cd or words <= 15)
            rows.append({**l, "group": r["group"], "found": found, "hit_scan_page": hit, "page_ok": page_ok,
                         "words": words, "keep": "yes" if keep else "no", "check_note": note})
    cols = ["group", "keep", "found", "page_ok", "hit_scan_page", "words", "check_note", "process_id", "trade_id", "direction",
            "relation", "yield_kind", "material_ids", "new_material_label", "material_label", "slice", "source_volume_id",
            "source_year", "source_citation", "printed_page", "scan_page", "quote", "evidence_kind", "place_scope", "year_scope", "lead_id", "notes"]
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        f.write("\t".join(cols) + "\n")
        for r in rows:
            f.write("\t".join(str(r.get(c, "")).replace("\t", " ").replace("\n", " ") for c in cols) + "\n")
    k = sum(r["keep"] == "yes" for r in rows)
    print(f"{len(rows)} links, {k} kept, {sum(r['found'] != 'yes' for r in rows)} quotes not found, "
          f"{sum(r['page_ok'] == 'no' for r in rows)} page mismatches")


if __name__ == "__main__":
    main()
