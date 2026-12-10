"""One reading of the vocabulary's curated concept relations, shared by every join across sources.

The vocabulary keeps a concept for each heading a source prints; curated_concept_relations.tsv (and the ledger and
journal tiers' own narrower_kind_of) say when two headings are the same goods (same_commodity_as) or when one heading
includes another's goods (a joint heading combines its parts; a heading has narrower kinds). Joins that compare
concept identifiers directly miss those links: the soap industry's tallow (htc:0022) is not the ledger's 'Tallow and
Stearine' (htc:0030) by identifier, nor is 'Oil Coco-nut' (htc:0965) 'Cocoa-nut Oil' (htc:0625). This module answers
those questions the same way for the end-use network, the Urquhart port joins and the site.

  series(c)      the concepts that are the same goods as c (same_commodity_as, followed both ways and transitively)
  includes(c)    the concepts whose goods heading c includes: its narrower kinds and the parts it combines, and their
                 series, followed down transitively (not c's own series)
  relation(a, b) 'same_concept' | 'same_commodity' | 'includes_kind' (b's goods are within heading a) | None
"""
import json
from collections import defaultdict
from pathlib import Path

GROUND = Path(__file__).resolve().parent.parent / "human_trade" / "layer1_human" / "grounding"
FILES = ["commodities_concepts.jsonl", "ledger_attested_concepts.jsonl", "document_attested_concepts.jsonl",
         "journal_attested_concepts.jsonl"]


class ConceptSeries:
    def __init__(self, concepts):
        self.label = {c["concept_id"]: c.get("skos_prefLabel", "") for c in concepts}
        same, down = defaultdict(set), defaultdict(set)
        for c in concepts:
            cid = c["concept_id"]
            for t in c.get("same_commodity_as") or []:
                same[cid].add(t)
                same[t].add(cid)
            for t in (c.get("has_narrower_kinds") or []) + (c.get("combines_concepts") or []):
                down[cid].add(t)
            for t in c.get("narrower_kind_of") or []:
                down[t].add(cid)
        self._series = {}
        for cid in set(same) | set(self.label):
            if cid in self._series:
                continue
            group, todo = set(), [cid]
            while todo:
                x = todo.pop()
                if x not in group:
                    group.add(x)
                    todo.extend(same.get(x, ()))
            g = frozenset(group)
            for x in g:
                self._series[x] = g
        self._down = down
        self._includes = {}

    def series(self, cid):
        return self._series.get(cid, frozenset([cid]))

    def includes(self, cid):
        if cid not in self._includes:
            out, todo = set(), [t for s in self.series(cid) for t in self._down.get(s, ())]
            while todo:
                x = todo.pop()
                for y in self.series(x):
                    if y not in out:
                        out.add(y)
                        todo.extend(self._down.get(y, ()))
            self._includes[cid] = frozenset(out - self.series(cid))
        return self._includes[cid]

    def relation(self, a, b):
        if a == b:
            return "same_concept"
        if b in self.series(a):
            return "same_commodity"
        if b in self.includes(a):
            return "includes_kind"
        return None


def load(ground=GROUND):
    concepts = []
    for f in FILES:
        p = ground / f
        if p.exists():
            with open(p, encoding="utf-8") as fh:
                concepts.extend(json.loads(line) for line in fh if line.strip())
    return ConceptSeries(concepts)
