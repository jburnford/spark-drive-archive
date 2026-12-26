"""The Britannica 3rd edition (1797) and its supplement (1801) as reading passages. Same functions as eb11.py.

Text: the parsed all-editions corpus (NLS scans, own OCR), exported to eb3_articles.jsonl; it stays outside the repository.
EB3_JSONL names the file (made on spark from /mnt/data/jic823/britannica_mcp/corpus.sqlite). The edition gives its
articles no subject, so `making` is judged from the words: an article that speaks of making, growing or working goods, and does
not open as a place or a life. Article page ranges come with the text; check_trace3.py finds the exact page.
"""
import json, os, re
from functools import lru_cache
from pathlib import Path
from eb11 import loose, pieces                                   # noqa: F401  (same cutting, same comparison)

SRC = Path(os.environ.get("EB3_JSONL", "/mnt/data/jic823/oe_trial/eb1797/eb3_articles.jsonl"))
WORK = re.compile(r"\b(ma(?:de|king)|manufactur\w+|boil\w+|melt\w+|burn(?:t|ing)|mix\w+|dye\w*|spun|woven|weav\w+|forge\w*|smelt\w+|distil\w+|"
                  r"ferment\w+|cultivat\w+|sown|dug|mines?|ore|import\w+|used (?:in|for|by)|workmen|artificers?|furnace|kiln|mills?|timber|"
                  r"bark|leather|wool|cotton|silk|linen|soap|glass|iron|copper|lead|tin|oil|sugar|dress(?:ed|ing))\b", re.I)
LAND = re.compile(r"^[^.]{0,90}?\b(?:an?|the|one of the|large|small|considerable|ancient|capital|market|borough|sea-?port)[ -](?:\w+[ -]){0,3}?"
                  r"(town|city|village|county|shire|province|kingdom|islands?|country|district|river|parish|borough|sea-?port|territory|republic|empire|"
                  r"peninsula|continent|lake|mountain|bay|cape|colony|division|state)s?\b", re.I | re.S)
LIFE = re.compile(r"\b(was born|were born|in fabulous history|in ancient geography|anc\. geog|in mythology|in pagan)\b|^[^.]{0,120}?\b(son of|king of|"
                  r"emperor|goddess|an? (?:\w+ ){0,3}(?:poet|philosopher|physician|historian|divine|painter|bishop|saint|lawyer|writer|heretic|martyr))\b", re.I)


@lru_cache(maxsize=1)
def articles():
    keep = SRC.with_suffix(".selected.json")                       # the choice takes half a minute: made once
    if keep.exists() and keep.stat().st_mtime > max(SRC.stat().st_mtime, Path(__file__).stat().st_mtime):
        return {a["id"]: a for a in json.load(open(keep, encoding="utf-8"))}
    out = {}
    for line in open(SRC, encoding="utf-8"):
        d = json.loads(line); t = d["text"].strip()
        if len(t) < 150: continue
        head = " ".join(t[:260].split())
        n = len(WORK.findall(t[:40000])); big = d["type"] == "treatise"
        land = bool(LAND.search(head)) and not big
        life = bool(LIFE.search(head)) and not land and not big
        if life: continue
        making = big or not land and (n >= 2 and n * 1100 > min(len(t), 40000) or n >= 12)
        if not (making or land): continue
        out[d["n"]] = {"id": d["n"], "title": d["headword"], "ed": d["ed"], "vol": d["vol"], "p0": d["page_from"], "p1": d["page_to"], "text": t,
                       "making": making, "untyped": False, "land": land, "authors": [], "url": d["url"], "overlap": d["overlap"]}
    json.dump(list(out.values()), open(keep, "w", encoding="utf-8"), ensure_ascii=False)
    return out


def cite(a):
    pp = f"p. {a['p0']}" if a["p0"] == a["p1"] else f"pp. {a['p0']}-{a['p1']}"
    ed = "3rd ed. (Edinburgh, 1797)" if a["ed"] == "3" else "Supplement to the 3rd ed. (Edinburgh, 1801)"
    return f"Encyclopaedia Britannica, {ed}, vol. {a['vol']}, s.v. {a['title'].upper()}, {pp} [{a['url']}]"
