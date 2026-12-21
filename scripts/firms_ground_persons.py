#!/usr/bin/env python3
"""Find Wikidata candidates for the people in the firms pilot (runs on spark, with the snapshot's venv).

Reads a person table (firms_pilot_persons.py) and looks each name up in the local Wikidata snapshot
(/mnt/data/jic823/wikidata/20261109/slim, 2026-11-09): humans (P31 human, checked in the snapshot) whose
English label or alias is the printed name, or the name with middle names cut to initials or left out
("George William MacArthur Reynolds" → "George W. M. Reynolds", "George Reynolds"). A candidate is kept
only if alive and at least 16 in the year of the notice (birth P569, death P570; an item with neither
date is kept and flagged). Its description, occupations (P106), places of birth and death (P19, P20) are
written out for a context check by a reader: a name and dates alone never ground a person.

Writes one row per person row and candidate (or none) to --out.

Usage (on spark):
  /mnt/data/jic823/wikidata/venv/bin/python -I firms_ground_persons.py --persons pilot_persons.tsv \
      --slim /mnt/data/jic823/wikidata/20261109/slim --out pilot_person_candidates.tsv
"""
import argparse
import csv
import json
import re

import duckdb


def variants(name):
    w = name.split()
    out = {name}
    if len(w) >= 3:
        out.add(' '.join([w[0]] + [x[0] + '.' for x in w[1:-1]] + [w[-1]]))
        out.add(w[0] + ' ' + w[-1])
    return out


def year(claims, p):
    for c in claims.get(p, []):
        v = c.get('v')
        if isinstance(v, dict) and 't' in v:
            m = re.match(r'([+-]\d+)', v['t'])
            if m:
                return int(m.group(1))
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--persons', required=True)
    ap.add_argument('--slim', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    rows = list(csv.DictReader(open(a.persons, encoding='utf-8'), delimiter='\t'))
    forms = {}
    for r in rows:
        for v in variants(r['name']):
            forms.setdefault(v, set()).add(r['name'])
    con = duckdb.connect()
    con.sql('set enable_progress_bar=false')
    human = con.sql(f"select label_en from read_parquet('{a.slim}/*.parquet') where qid='Q5'").fetchall()[0][0]
    assert human == 'human', human
    con.execute('create temp table f(form varchar)')
    con.executemany('insert into f values (?)', [(f,) for f in forms])
    hits = con.sql(f"""
        select s.qid, s.label_en, s.description_en, s.aliases, s.claims, f.form
        from read_parquet('{a.slim}/*.parquet') s
        join f on s.label_en = f.form
        where list_contains(s.instance_of, 'Q5')""").fetchall()
    # aliases: a second pass over the alias text, only for forms of two words or more
    alias_hits = con.sql(f"""
        select s.qid, s.label_en, s.description_en, s.aliases, s.claims, f.form
        from read_parquet('{a.slim}/*.parquet') s
        join f on s.aliases is not null and position(('"' || f.form || '"') in s.aliases) > 0
        where list_contains(s.instance_of, 'Q5')""").fetchall()
    by_form = {}
    for q, lab, desc, _al, cl, form in hits + alias_hits:
        by_form.setdefault(form, {})[q] = (lab, desc, json.loads(cl or '{}'))
    need = set()
    for d in by_form.values():
        for _lab, _desc, cl in d.values():
            for p in ('P106', 'P19', 'P20'):
                need.update(c['v'] for c in cl.get(p, []) if isinstance(c.get('v'), str))
    con.execute('create temp table n(q varchar)')
    con.executemany('insert into n values (?)', [(q,) for q in need])
    lab = dict(con.sql(f"select s.qid, s.label_en from read_parquet('{a.slim}/*.parquet') s join n on s.qid = n.q").fetchall())
    cols = list(rows[0].keys()) + ['cand_qid', 'cand_label', 'cand_description', 'born', 'died', 'occupations',
                                    'birthplace', 'deathplace', 'date_check']
    with open(a.out, 'w', encoding='utf-8', newline='') as fo:
        w = csv.DictWriter(fo, cols, delimiter='\t', lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        for r in rows:
            yr = int(r['lg_date'][-4:])
            seen = {}
            for v in variants(r['name']):
                seen.update(by_form.get(v, {}))
            kept = 0
            for q, (label, desc, cl) in seen.items():
                b, dd = year(cl, 'P569'), year(cl, 'P570')
                if (b is not None and b > yr - 16) or (dd is not None and dd < yr):
                    continue
                kept += 1
                w.writerow(dict(r, cand_qid=q, cand_label=label, cand_description=desc or '', born=b or '', died=dd or '',
                                occupations='; '.join((lab.get(c['v']) or c['v']) for c in cl.get('P106', []) if isinstance(c.get('v'), str)),
                                birthplace='; '.join((lab.get(c['v']) or c['v']) for c in cl.get('P19', []) if isinstance(c.get('v'), str)),
                                deathplace='; '.join((lab.get(c['v']) or c['v']) for c in cl.get('P20', []) if isinstance(c.get('v'), str)),
                                date_check='no dates' if b is None and dd is None else 'alive and adult'))
            if not kept:
                w.writerow(dict(r))
    print(len(rows), 'person rows;', len(forms), 'name forms;', len(hits), 'label hits;', len(alias_hits), 'alias hits')


if __name__ == '__main__':
    main()
