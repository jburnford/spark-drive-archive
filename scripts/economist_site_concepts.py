"""What the ontology says about each commodity concept, for the Economist site's commodity pages and list.

A concept's preferred label is the heading a source printed (often the customs ledger's: 'Bark Peruvian',
'Caoutchouc'), which a reader may not search for. The ontology also gives:

  - the vocabulary's own alternative labels (skos_altLabels: 'rubber' for Caoutchouc);
  - its Wikidata anchor, with the item's label ('natural rubber');
  - the plants or animals that yield the goods (source_taxa: Cinchona, Q160090);
  - the v5 industry ontology's material, where the crosswalk says the heading is the same goods
    ('Cinchona bark (Peruvian bark)');
  - the other headings for the same goods (concept_series: same_commodity_as, and headings that share a v5 material),
    narrower kinds (concept_series.includes), and the sorts the vocabulary files under a customs heading
    (subsumed_in_customs_id: Calisaya Bark under Bark Peruvian).

Names from the ontology are shown with the heading and matched by the list's filter; they do not tag articles.
"""
import csv
import json
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import concept_series  # noqa: E402

REPO = os.path.dirname(HERE)
V5 = os.path.join(REPO, 'industry_ontology', 'curated')


def squash(s):
    return re.sub(r'[^a-z0-9]', '', (s or '').lower())


def load():
    concepts = {}
    for f in concept_series.FILES:
        p = concept_series.GROUND / f
        if p.exists():
            with open(p, encoding='utf-8') as fh:
                for line in fh:
                    if line.strip():
                        c = json.loads(line)
                        concepts[c['concept_id']] = c
    series = concept_series.ConceptSeries(list(concepts.values()))
    mat_label = {}
    with open(os.path.join(V5, 'curated_v5_materials.tsv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            mat_label[r['material_id']] = r['material_label']
    material = defaultdict(list)   # concept -> v5 materials it is the same goods as
    with open(os.path.join(V5, 'curated_v5_material_commodity_crosswalk.tsv'), encoding='utf-8') as fh:
        for r in csv.DictReader(fh, delimiter='\t'):
            if r['relation'] == 'same_goods' and r['material_id'] in mat_label:
                material[r['concept_id']].append(r['material_id'])
    by_material = defaultdict(set)
    for cid, ms in material.items():
        for m in ms:
            by_material[m].add(cid)

    filed_under = defaultdict(set)   # customs heading -> document or journal concepts the vocabulary files under it
    for cid, c in concepts.items():
        if c.get('subsumed_in_customs_id'):
            filed_under[c['subsumed_in_customs_id']].add(cid)

    info = {}

    def get(cid):
        if cid in info:
            return info[cid]
        c = concepts.get(cid) or {}
        pref = c.get('skos_prefLabel', '')
        wd = c.get('wikidata_anchor') or {}
        names = list(c.get('skos_altLabels') or [])
        if wd.get('wd_label'):
            names.append(wd['wd_label'])
        names += [mat_label[m] for m in material.get(cid, [])]
        seen, aka = {squash(pref)}, []
        for n in names:
            if n and squash(n) not in seen:
                seen.add(squash(n))
                aka.append(n)
        taxa, tseen = [], set()
        for t in c.get('source_taxa') or []:
            if t.get('taxon_name') and t['taxon_name'] not in tseen:
                tseen.add(t['taxon_name'])
                taxa.append((t['taxon_name'], t.get('qid') or ''))
        same = set(series.series(cid))
        for m in material.get(cid, []):
            same |= by_material[m]
        same.discard(cid)
        info[cid] = {
            'aka': aka,
            'taxa': taxa,
            'qid': wd.get('qid') or '',
            'wd_label': wd.get('wd_label') or '',
            'materials': [mat_label[m] for m in material.get(cid, [])],
            'same': same,
            'kinds': set(series.includes(cid)) | filed_under.get(cid, set()),
            'customs': c.get('subsumed_in_customs_id') or '',
        }
        return info[cid]
    return get
