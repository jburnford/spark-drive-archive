"""The Britannica 11th edition (1910-11) as reading passages: article text, pieces, search, exact quote checks.

Text: britannica11.org corpus (CC BY-SA; the printed text is public domain). It stays outside the repository:
EB11_JSONL names the articles.jsonl (on spark: /mnt/data/jic823/britannica_later_editions/ed11/text_britannica11/).
Only an article's page range is known, so a citation gives the range; the exact page is to be read from the scans.
"""
import json, os, re
from functools import lru_cache
from pathlib import Path

SRC = Path(os.environ.get("EB11_JSONL", "/mnt/data/jic823/britannica_later_editions/ed11/text_britannica11/articles.jsonl"))
# subject classes that can describe how goods were made
MAKING = ("industries", "engineering", "chemistry", "art/minor-arts", "miscellaneous/costume", "geology/mineralogy", "geology/subjects",
          "biology/botany", "economics-and-social-science/subjects", "physics/electricity", "physics/light", "biology/subjects",
          "biology/zoology/natural-history", "medical-science/pharm", "geography/general", "geology/petrology", "art/architecture/subjects",
          "military-and-naval/general", "physics/weights", "miscellaneous/manners", "art/music/instruments", "art/subjects")
LANDS = re.compile(r"^geography/.*(countries|divisions|west-indies|africa|states|general-list|canada|australasia)")


def clean(t):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", t)                    # pictures
    t = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", t)                 # links keep their words
    t = re.sub(r"</t[dh]>\s*<t[dh][^>]*>", " | ", t); t = re.sub(r"</tr>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("*", "")
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()


@lru_cache(maxsize=1)
def articles():
    out = {}
    for line in open(SRC, encoding="utf-8"):
        d = json.loads(line); cats = d["categories"] or []
        if any("biographies" in c for c in cats): continue
        making = not cats or any(c.startswith(MAKING) for c in cats)
        land = any(LANDS.match(c) for c in cats)
        if not (making or land): continue
        t = clean(d["markdown"] or "")
        if len(t) < 150: continue
        out[d["id"]] = {"id": d["id"], "title": d["title"], "vol": d["volume"], "p0": d["page_start"], "p1": d["page_end"], "text": t,
                        "making": making, "untyped": not cats, "land": land, "authors": [c["name"] for c in d["contributors"] or []], "url": d["url"]}
    return out


def cite(a):
    pp = f"p. {a['p0']}" if a["p0"] == a["p1"] else f"pp. {a['p0']}-{a['p1']}"
    return f"Encyclopaedia Britannica, 11th ed. (1910-11), vol. {a['vol']}, s.v. {a['title'].upper()}, {pp} [{a['url']}]"


def pieces(a, size=4500):
    """The article cut at line ends into pieces of about `size` characters."""
    t, out, i = a["text"], [], 0
    while i < len(t):
        j = i + size
        if j < len(t):
            k = max(t.rfind("\n", i + size // 2, j + 600), t.rfind(". ", i + size // 2, j) + 1)
            j = k if k > i else j
        out.append(t[i:j]); i = max(j, i + 1)
    return out


def loose(s):
    s = s.replace("æ", "ae").replace("œ", "oe")
    return re.sub(r"[^a-z0-9]+", "", s.lower())
