#!/usr/bin/env python3
"""Ask the Wikidata vector search for the Urquhart (1910) ports that name and position alone did not link.

Reads ports/urquhart_1910_wikidata_links.tsv (rows not yet linked) and writes, or adds to,
ports/urquhart_1910_vector_search.tsv: the entries the search returns for "<name>, port in <country>", in
order. These are candidates only. scripts/ground_urquhart_ports.py accepts one only if it lies within 20 km
of the position the book prints. Uses the public endpoint of the Wikidata MCP server, which allows 10
requests a minute; results already in the file are not asked for again. Run by hand.
"""
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINKS = ROOT / "ports" / "urquhart_1910_wikidata_links.tsv"
OUT = ROOT / "ports" / "urquhart_1910_vector_search.tsv"
URL = "https://wd-mcp.wmcloud.org/tool/search_items"
FIELDS = ["urquhart_id", "query", "rank", "qid", "label", "description"]


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader((l for l in f if not l.startswith("#")), delimiter="\t"))


def search(query):
    req = urllib.request.Request(URL + "?" + urllib.parse.urlencode({"query": query}), method="POST",
                                 headers={"User-Agent": "port-gazetteer-research/1.0", "Accept": "application/json"})
    for attempt in range(5):
        try:
            text = json.load(urllib.request.urlopen(req, timeout=60)).get("result", "")
            return re.findall(r"^(Q\d+): (.*?)(?: — (.*))?$", text, re.M)
        except urllib.error.HTTPError as e:
            time.sleep(65 if e.code == 429 else 10)       # the limit is counted by the minute
        except Exception:                                 # noqa: BLE001 - retried, then left out
            time.sleep(10)
    return None


def main():
    done = {r["urquhart_id"] for r in rows(OUT)} if OUT.exists() else set()
    todo = [r for r in rows(LINKS) if not r["wikidata_qid"] and r["urquhart_id"] not in done]
    new = not OUT.exists()
    with open(OUT, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter="\t", lineterminator="\n")
        if new:
            f.write("# Wikidata vector-search results for Urquhart (1910) ports: candidates, not links.\n")
            w.writerow(FIELDS)
        for n, r in enumerate(todo):
            name = re.sub(r",?\s+\bOr\b\s+", " or ", r["port_name"])
            other = (" (also " + ", ".join(r["other_names"].split(" | ")) + ")") if r["other_names"] else ""
            place = ", ".join(x for x in (r["section"], r["country"]) if x and "Possessions" not in x)
            query = "%s%s, port in %s" % (name, other, place)
            got = search(query)
            if got is None:
                print("failed:", query, file=sys.stderr)
                continue
            for rank, (qid, label, desc) in enumerate(got or [("", "", "")], 1):
                w.writerow([r["urquhart_id"], query, rank if qid else 0, qid, label, (desc or "").replace("\t", " ")])
            f.flush()
            time.sleep(6.5)
            if n % 50 == 49:
                print("%d of %d" % (n + 1, len(todo)), file=sys.stderr)
    print("asked: %d   in file: %d ports" % (len(todo), len({r["urquhart_id"] for r in rows(OUT)})))


if __name__ == "__main__":
    main()
