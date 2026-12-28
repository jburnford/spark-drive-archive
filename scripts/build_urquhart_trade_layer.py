#!/usr/bin/env python3
"""Link the import and export lists of Urquhart's *Dues and Charges on Shipping* (1910) to the commodity vocabulary.

Input : ports/urquhart_1910_ports.jsonl (the `imports` and `exports` fields, as transcribed)
        human_trade/layer1_human/grounding/ (the vocabulary: concepts, gazetteer forms, groups and sectors)
        layer2_llm/urquhart_1910/curated_urquhart_trade_crosswalk.tsv   curated term-to-concept decisions
        layer2_llm/urquhart_1910/curated_urquhart_trade_port_readings.tsv   terms read differently at particular ports
        layer2_llm/urquhart_1910/curated_urquhart_trade_lists.tsv       lists whose end the rule reads wrongly
Output: layer2_llm/urquhart_1910/
          urquhart_trade_items.tsv          one row per port, direction (import or export) and item of the list
          urquhart_trade_terms.tsv          every distinct term, how often it is printed, and the concept it reaches
          urquhart_trade_review_queue.tsv   terms with no concept, most frequent first, with candidate concepts
          URQUHART_TRADE_REPORT.md
        and, read by the same rules and the same crosswalk, the lists of the earlier editions (1st ed. 1869,
        3rd ed. 1875, 7th ed. 1892; ports/urquhart_{year}_ports.jsonl):
          urquhart_{year}_trade_items.tsv          as urquhart_trade_items.tsv, for that edition
          urquhart_{year}_trade_review_queue.tsv   that edition's terms with no concept
        The crosswalk was curated chiefly on the 1910 terms; each row must match a term in at least one edition.
        curated_urquhart_trade_lists.tsv (keyed by 1910 port) applies to 1910 only. Earlier editions link to the
        1910 ports, and through them to the port gazetteer, in ports/urquhart_{year}_links.tsv.

Principles (those of the CUST 4 layer):
  * The book's wording is kept verbatim (`list_as_printed`, `item_as_printed`). Everything else is derived and
    says how.
  * Urquhart names goods broadly ("timber", "grain", "machinery", "general merchandise"). A term may therefore
    reach a single concept of the vocabulary, or one of its commodity groups or sectors when no one concept
    stands for it. `target_level` says which.
  * A term reaches its target by a recorded basis: a curated crosswalk row, the label of one concept, or one
    unambiguous gazetteer form. Nothing is guessed: a term with no basis stays unmapped and goes to the review
    queue.
  * Curated tables are guarded: a row whose concept label no longer matches the vocabulary, or which matches no
    term in the book, stops the build (OE_LENIENT_FIXES=1 lists stale rows instead).
  * This layer never changes the vocabulary.
"""
import csv
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "layer2_llm" / "urquhart_1910"
GROUND = ROOT / "human_trade" / "layer1_human" / "grounding"
PORTS = ROOT / "ports" / "urquhart_1910_ports.jsonl"
SOURCE = ("G. D. Urquhart, Dues and Charges on Shipping in Foreign and Colonial Ports, 14th ed. (1910). "
          "Machine transcription of the page images; not checked by hand.")
EARLIER = {1869: "1st ed. (1869)", 1875: "3rd ed. (1875)", 1892: "7th ed. (1892)"}

STOP = {"and", "or", "of", "the", "in", "for", "other", "all", "kinds", "various", "a", "from", "to"}
# words that end an open list rather than name goods
OPEN_END = {"etc", "etc etc", "and so on", "c", "and c"}
# how a list item may begin without changing what it names
LEAD = re.compile(r"^(?:and|also|other|chiefly|mainly|principally|especially|some|a little|large quantities of|"
                  r"small quantities of|quantities of)\s+", re.I)


def norm_key(s):
    s = unicodedata.normalize("NFKD", (s or "").strip().lower().replace("&", " and "))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))  # "bêche" is "beche"
    s = re.sub(r"[‐-―-]", " ", s)  # hyphens and dashes: "pig-iron" is "pig iron"
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def singular(tok):
    if len(tok) > 4 and tok.endswith("ies"):
        return tok[:-3] + "y"
    if len(tok) > 4 and tok.endswith(("ches", "shes", "sses", "xes")):
        return tok[:-2]
    if len(tok) > 3 and tok.endswith("s") and not tok.endswith(("ss", "us", "is")):
        return tok[:-1]
    return tok


def sing_key(k):
    return " ".join(singular(t) for t in k.split())


def tokens(s):
    return {singular(t) for t in norm_key(s).split() if t not in STOP}


def read_tsv(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def write_tsv(path, cols, rows, comment=None):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        if comment:
            fh.write(f"# {comment}\n")
        w = csv.DictWriter(fh, fieldnames=cols, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


# ---------------------------------------------------------------- vocabulary

def load_vocabulary():
    """-> targets {id: {label, level, group, sector, tier}}, prefLabel index, unambiguous gazetteer forms."""
    t = {}
    with open(GROUND / "commodities_skos.jsonld", encoding="utf-8") as fh:
        graph = json.load(fh)["@graph"]
    for node in graph:
        m = re.fullmatch(r"htc:(grp|sec)/((?:grp|sec)_\w+)/#concept", node.get("@id", ""))
        if not m:
            continue
        lab = node.get("skos:prefLabel")
        lab = lab.get("@value") if isinstance(lab, dict) else lab
        br = (node.get("skos:broader") or {}).get("@id", "")
        sec = re.fullmatch(r"htc:sec/(sec_\w+)/#concept", br)
        cid = "htc:" + m.group(2)
        t[cid] = {"label": lab, "level": "group" if m.group(1) == "grp" else "sector",
                  "group": cid if m.group(1) == "grp" else "", "sector": ("htc:" + sec.group(1)) if sec else cid,
                  "tier": "vocabulary_class"}
    gaz = read_tsv(GROUND / "commodity_gazetteer.tsv")
    for r in gaz:
        if r["form_type"] == "prefLabel" and r["concept_id"] not in t:
            t[r["concept_id"]] = {"label": r["pref_label"], "level": "concept", "group": r["commodity_group"],
                                  "sector": r["macro_sector"], "tier": r["attestation_basis"]}
    # the registry's own spelling of a customs concept is its guard label (as in the CUST 4 crosswalk)
    for r in read_tsv(GROUND / "htc_id_registry.tsv"):
        if r["concept_id"] in t:
            t[r["concept_id"]]["registry_label"] = r["commodity_as_printed"]
    by_label = defaultdict(set)
    for cid, v in t.items():
        if v["level"] == "concept":
            for lab in {v["label"], v.get("registry_label", "")} - {""}:
                by_label[sing_key(norm_key(lab))].add(cid)
    forms, amb = defaultdict(set), set()
    for r in gaz:
        if r["form_type"] in {"prefLabel", "altLabel", "text_form"}:
            k = sing_key(r["surface_norm"])
            forms[k].add(r["concept_id"])
            if r.get("ambiguous_alone", "").strip():
                amb.add(k)
    forms = {k: next(iter(v)) for k, v in forms.items() if len(v) == 1 and k not in amb}
    return t, by_label, forms


def guard_label(targets, cid, label):
    v = targets.get(cid)
    return bool(v) and label in {v["label"], v.get("registry_label")}


def load_crosswalk(targets):
    """curated_urquhart_trade_crosswalk.tsv: match_type, term_key, term_example, action, relation, target_id,
    target_label (guard), rationale.
      match_type  key      term_key equals the normalised term
                  pattern  term_key is a regular expression that must match the whole normalised term
      action      map | split | unspecific | not_commodity | new_concept_needed
                  split: target_id holds the parts the term is read as, separated by " | "
                  unspecific: the term names goods, but none in particular or so loosely that no one concept,
                  group or sector of the vocabulary stands for it ("general merchandise", "oil")
      relation    exact | narrower (the book's term is narrower than the target) | broader | close"""
    path = OUT / "curated_urquhart_trade_crosswalk.tsv"
    keys, patterns, problems = {}, [], []
    if not path.exists():
        return keys, patterns
    for i, r in enumerate(read_tsv(path), 2):
        k = r["term_key"].strip()
        r["_line"], r["_used"] = i, 0
        if r["match_type"] == "key":
            if not k or k != norm_key(k):
                problems.append(f"line {i}: term_key {k!r} is not in normalised form")
            if k in keys:
                problems.append(f"line {i}: duplicate term_key {k!r}")
            keys[k] = r
        elif r["match_type"] == "pattern":
            try:
                r["_rx"] = re.compile(k)
            except re.error as e:
                problems.append(f"line {i}: bad pattern {k!r}: {e}")
            patterns.append(r)
        else:
            problems.append(f"line {i}: unknown match_type {r['match_type']!r}")
        if r["action"] not in {"map", "split", "unspecific", "not_commodity", "new_concept_needed"}:
            problems.append(f"line {i}: unknown action {r['action']!r}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        if r["action"] == "map":
            if not guard_label(targets, r["target_id"], r["target_label"]):
                problems.append(f"line {i}: label guard {r['target_label']!r} != vocabulary "
                                f"{targets.get(r['target_id'], {}).get('label')!r} for {r['target_id']}")
            if r["relation"] not in {"exact", "narrower", "broader", "close"}:
                problems.append(f"line {i}: map needs relation exact|narrower|broader|close")
        elif r["action"] == "split":
            if len([p for p in r["target_id"].split("|") if p.strip()]) < 2 or r["relation"].strip():
                problems.append(f"line {i}: split needs two or more parts in target_id and no relation")
        elif r["target_id"].strip() or r["relation"].strip():
            problems.append(f"line {i}: {r['action']} must not name a target or relation")
    if problems:
        raise SystemExit("curated_urquhart_trade_crosswalk.tsv:\n  " + "\n  ".join(problems))
    return keys, patterns


def load_port_readings(targets, year):
    """curated_urquhart_trade_port_readings.tsv: a term that means something else at one port of one edition."""
    path = OUT / "curated_urquhart_trade_port_readings.tsv"
    out, problems = {}, []
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader((ln for ln in fh if not ln.startswith("#")), delimiter="\t"))
    for r in rows:
        k = (r["urquhart_id"], r["direction"], r["term_key"])
        if not guard_label(targets, r["target_id"], r["target_label"]):
            problems.append(f"{k}: label guard {r['target_label']!r} fails for {r['target_id']}")
        if not r["rationale"].strip() or r["relation"] not in {"exact", "narrower", "broader", "close"}:
            problems.append(f"{k}: needs a relation and a rationale")
        if r["edition"] == str(year):
            out[k] = r
    if problems:
        raise SystemExit("curated_urquhart_trade_port_readings.tsv:\n  " + "\n  ".join(problems))
    return out


def crosswalk_row(xw_keys, xw_sing, xw_patterns, key):
    """The term's own row; else, for a plural term, the row of the same word in the singular ('coals' -> 'coal');
    else the first pattern. A singular term never takes a plural row: 'cottons' (cotton goods) is not 'cotton'."""
    plural = sing_key(key) != key
    return (xw_keys.get(key) or (xw_sing.get(sing_key(key)) if plural else None)
            or next((r for r in xw_patterns if r["_rx"].fullmatch(key)), None))


def load_list_fixes(ports):
    """curated_urquhart_trade_lists.tsv: urquhart_id, direction, list_as_read, rationale. The list as it should
    be read, where the rule that ends a list at its first full stop reads it wrongly. Every word of the curated
    reading must be printed in the entry: a curated reading may drop, join or reorder, never add."""
    path = OUT / "curated_urquhart_trade_lists.tsv"
    out, problems = {}, []
    if not path.exists():
        return out
    by_id = {p["urquhart_id"]: p for p in ports}
    for i, r in enumerate(read_tsv(path), 2):
        p = by_id.get(r["urquhart_id"])
        src = (p or {}).get(r["direction"]) or ""
        if r["direction"] not in {"imports", "exports"} or not src:
            problems.append(f"line {i}: no {r['direction']} list for {r['urquhart_id']}")
        elif set(norm_key(r["list_as_read"]).split()) - set(norm_key(src).split()):
            extra = sorted(set(norm_key(r["list_as_read"]).split()) - set(norm_key(src).split()))
            problems.append(f"line {i}: list_as_read has words not printed in the entry: {extra}")
        if not r["rationale"].strip():
            problems.append(f"line {i}: no rationale")
        out[(r["urquhart_id"], r["direction"])] = r["list_as_read"]
    if problems:
        raise SystemExit("curated_urquhart_trade_lists.tsv:\n  " + "\n  ".join(problems))
    return out


# ---------------------------------------------------------------- reading a list

def end_of_list(text):
    """-> (list text, what follows it). The transcription sometimes runs on from the list into the description
    of the harbour; the list ends at its first full stop."""
    t = re.sub(r"\s+", " ", text or "").strip()
    t = re.sub(r"[¹²³⁴⁵⁶⁷⁸⁹⁰]+", "", t)
    m = re.search(r"(?<!\betc)(?<!\bSt)(?<!\bNo)\.(?=\s+[A-Z(¹]|\s*$)|(?<=\betc\.)(?=\s+[A-Z(])", t)
    if not m:
        return t.strip(" .,;"), ""
    return t[:m.end()].strip(" .,;"), t[m.end():].strip()


def items_of(list_text):
    """Split a list on commas and semicolons; drop the words that only say the list is open."""
    s = re.sub(r"\([^)]*\)", " ", list_text)  # parenthetical notes are not goods
    s = re.sub(r"\s+etc\.?", ",etc", s)
    out, open_end = [], False
    for part in re.split(r"\s*[,;:]\s*|\s+[—–]\s*", s):
        part = part.strip(" .")
        while LEAD.match(part):
            part = LEAD.sub("", part, count=1).strip()
        if not part:
            continue
        if norm_key(part) in OPEN_END:
            open_end = True
            continue
        out.append(part)
    return out, open_end


def main():
    targets, by_label, forms = load_vocabulary()
    unused = build_edition(1910, targets, by_label, forms)
    for year in EARLIER:
        unused &= build_edition(year, targets, by_label, forms)
    if unused:
        msg = "; ".join(f"line {n} {key!r}" for n, key in sorted(unused)[:30])
        if not os.environ.get("OE_LENIENT_FIXES"):
            raise SystemExit(f"curated_urquhart_trade_crosswalk.tsv: rows that match no term in any edition (stale?): {msg}")
        print(f"WARNING stale crosswalk rows: {msg}", file=sys.stderr)


def build_edition(year, targets, by_label, forms):
    latest = year == 1910
    xw_keys, xw_patterns = load_crosswalk(targets)
    xw_sing = {}
    for k, r in xw_keys.items():
        xw_sing.setdefault(sing_key(k), r)
    ports = [json.loads(l) for l in open(ROOT / "ports" / f"urquhart_{year}_ports.jsonl", encoding="utf-8") if l.strip()]
    list_fixes = load_list_fixes(ports) if latest else {}
    source = SOURCE if latest else (f"G. D. Urquhart, Dues and Charges on Shipping in Foreign and Colonial Ports, "
                                    f"{EARLIER[year]}. Machine transcription of the page images; not checked by hand.")
    by_name = defaultdict(list)
    for p in ports:
        for nm in {p.get("port_name"), p.get("name_as_printed")} | set(p.get("other_names") or []):
            if nm and p not in by_name[norm_key(nm)]:
                by_name[norm_key(nm)].append(p)

    def lookup(key):
        """-> (target_id, basis, relation, split_parts) for one normalised term, or None."""
        x = crosswalk_row(xw_keys, xw_sing, xw_patterns, key)
        if x:
            x["_used"] += 1
            if x["action"] == "map":
                return x["target_id"], "curated_crosswalk", x["relation"], None
            if x["action"] == "split":
                return "", "curated_split", "", [p.strip() for p in x["target_id"].split("|") if p.strip()]
            return "", x["action"], "", None
        sk = sing_key(key)
        if len(by_label.get(sk, ())) == 1:
            return next(iter(by_label[sk])), "concept_label", "exact", None
        if sk in forms:
            return forms[sk], "gazetteer_form", "exact", None
        return None

    def read_term(item):
        """-> list of (part_as_read, key, target_id, basis, relation, split_rule). A term the vocabulary does not
        know whole is tried as its parts: 'hides and skins' as 'hides' + 'skins', 'sawn and planed wood' as
        'sawn wood' + 'planed wood'."""
        key = norm_key(item)
        hit = lookup(key)
        if hit and hit[3]:
            out = []
            for p in hit[3]:
                h = lookup(norm_key(p)) or ("", "unmapped", "", None)
                out.append((p, norm_key(p), h[0], h[1], h[2], "curated_split"))
            return out
        if hit:
            return [(item, key, hit[0], hit[1], hit[2], "")]
        words = [LEAD.sub("", w).strip() for w in key.split(" and ")]  # "palm and other oils"
        if len(words) >= 2 and all(words):
            plain = [(w, w) for w in words]
            head = words[-1].split()
            dist = None
            if len(head) >= 2 and all(len(w.split()) == 1 for w in words[:-1]):
                noun = " ".join(head[1:])
                dist = [(f"{w} {noun}", f"{w} {noun}") for w in words[:-1]] + [(words[-1], words[-1])]
            best = None
            for rule, parts in (("split_on_and", plain), ("split_on_and_shared_noun", dist)):
                if not parts:
                    continue
                hits = [lookup(k) for _, k in parts]
                score = sum(h is not None and h[1] not in {"unmapped"} for h in hits)
                if best is None or score > best[0]:
                    best = (score, rule, parts, hits)
            if best and best[0] > 0:
                return [(p, k, (h or ("",))[0], (h or ("", "unmapped"))[1], (h or ("", "", ""))[2], best[1])
                        for (p, k), h in zip(best[2], best[3])]
        return [(item, key, "", "unmapped", "", "")]

    port_readings, port_used = load_port_readings(targets, year), set()
    items, terms = [], {}
    stats = Counter()
    unresolved = []  # "See X" where X is not one port of the book
    for p in ports:
        for direction in ("imports", "exports"):
            printed = (p.get(direction) or "").strip()
            if not printed:
                continue
            stats["lists"] += 1
            flags = []
            if (p["urquhart_id"], direction) in list_fixes:
                list_text, after = list_fixes[(p["urquhart_id"], direction)], ""
                flags.append("list_end_curated")
            else:
                list_text, after = end_of_list(printed)
                if after:
                    flags.append("text_after_list_dropped")
            ref = re.fullmatch(r"(?:see|same as)\s+(.+?)\.?", list_text, re.I)
            if ref:
                # "See Suva": the list is that of the port named, in the same country if the name is shared
                cands = by_name.get(norm_key(ref.group(1)), [])
                cands = [c for c in cands if c.get(direction)] or cands
                same = [c for c in cands if c.get("country") == p.get("country")]
                cands = same if len(cands) > 1 and same else cands
                if len(cands) == 1 and cands[0].get(direction):
                    list_text, _ = end_of_list(cands[0][direction])
                    flags.append("list_of_" + cands[0]["urquhart_id"].split(":", 1)[1])
                else:
                    unresolved.append(f"{p['urquhart_id']} {direction}: {list_text}")
                    list_text = ""
            parts, open_end = items_of(list_text)
            if open_end:
                flags.append("list_open_ended")
            seq = 0
            for item in parts:
                for part_as_read, key, tid, basis, rel, split_rule in read_term(item):
                    seq += 1
                    general = (tid, basis, rel)  # the terms table keeps the general reading
                    here = (p["urquhart_id"], direction[:-1], key)
                    if here in port_readings:
                        port_used.add(here)
                        tid, basis, rel = port_readings[here]["target_id"], "curated_port_reading", port_readings[here]["relation"]
                    v = targets.get(tid, {})
                    items.append({
                        "extraction_layer": "llm_extracted", "urquhart_id": p["urquhart_id"], "port_name": p.get("port_name") or p.get("name_as_printed"),
                        "country": p.get("country") or "", "printed_page": p.get("printed_page") or "",
                        "direction": direction[:-1], "item_seq": seq, "item_as_printed": item,
                        "term_as_read": part_as_read, "term_key": key, "split_rule": split_rule,
                        "target_id": tid, "target_label": v.get("label", ""), "target_level": v.get("level", ""),
                        "target_tier": v.get("tier", ""), "group_id": v.get("group", ""),
                        "group_label": targets.get(v.get("group", ""), {}).get("label", ""),
                        "sector_id": v.get("sector", ""),
                        "sector_label": targets.get(v.get("sector", ""), {}).get("label", ""),
                        "mapping_basis": basis, "mapping_relation": rel,
                        "list_flags": ";".join(flags), "list_as_printed": list_text,
                    })
                    t = terms.setdefault(key, {"term_key": key, "examples": Counter(), "mentions": 0,
                                               "ports": set(), "imports": 0, "exports": 0, "target_id": general[0],
                                               "mapping_basis": general[1], "mapping_relation": general[2]})
                    t["examples"][part_as_read] += 1
                    t["mentions"] += 1
                    t["ports"].add(p["urquhart_id"])
                    t[direction] += 1

    if set(port_readings) - port_used:
        raise SystemExit(f"curated_urquhart_trade_port_readings.tsv: rows that match no item: {sorted(set(port_readings) - port_used)}")
    unused = {(r["_line"], r["term_key"]) for r in list(xw_keys.values()) + xw_patterns if not r["_used"]}

    # ---- candidate concepts for unmapped terms: shared words with a vocabulary label ----
    label_tokens = [(cid, v["label"], tokens(v["label"])) for cid, v in targets.items()]

    def candidates(key, n=4):
        tk = tokens(key)
        if not tk:
            return ""
        scored = []
        for cid, lab, lt in label_tokens:
            if tk & lt:
                j = len(tk & lt) / len(tk | lt)
                scored.append((j, -len(lab), cid, lab))
        scored.sort(reverse=True)
        return " ; ".join(f"{cid} {lab}" for _, _, cid, lab in scored[:n])

    term_rows = []
    for t in sorted(terms.values(), key=lambda t: (-t["mentions"], t["term_key"])):
        v = targets.get(t["target_id"], {})
        term_rows.append({"term_key": t["term_key"], "term_example": t["examples"].most_common(1)[0][0],
                          "mentions": t["mentions"], "ports": len(t["ports"]), "in_imports": t["imports"],
                          "in_exports": t["exports"], "target_id": t["target_id"], "target_label": v.get("label", ""),
                          "target_level": v.get("level", ""), "mapping_basis": t["mapping_basis"],
                          "mapping_relation": t["mapping_relation"]})
    queue = [dict(r, candidates=candidates(r["term_key"])) for r in term_rows if r["mapping_basis"] == "unmapped"]

    OUT.mkdir(parents=True, exist_ok=True)
    item_cols = ["extraction_layer", "urquhart_id", "port_name", "country", "printed_page", "direction", "item_seq", "item_as_printed",
                 "term_as_read", "term_key", "split_rule", "target_id", "target_label", "target_level", "target_tier",
                 "group_id", "group_label", "sector_id", "sector_label", "mapping_basis", "mapping_relation",
                 "list_flags", "list_as_printed"]
    if not latest:
        write_tsv(OUT / f"urquhart_{year}_trade_items.tsv", item_cols, items, source)
        write_tsv(OUT / f"urquhart_{year}_trade_review_queue.tsv",
                  ["term_key", "term_example", "mentions", "ports", "in_imports", "in_exports", "candidates"], queue, source)
        n_goods = sum(1 for r in items if r["mapping_basis"] not in {"not_commodity", "unspecific"})
        n_linked = sum(1 for r in items if r["mapping_basis"] not in {"not_commodity", "unspecific"} and r["target_id"])
        print(f"{year}: lists {stats['lists']:,}  items {len(items):,}  goods {n_goods:,}  linked {n_linked:,} "
              f"({100 * n_linked / max(1, n_goods):.1f}%)  queue {len(queue):,}")
        return unused
    write_tsv(OUT / "urquhart_trade_items.tsv", item_cols, items, SOURCE)
    term_cols = ["term_key", "term_example", "mentions", "ports", "in_imports", "in_exports", "target_id",
                 "target_label", "target_level", "mapping_basis", "mapping_relation"]
    write_tsv(OUT / "urquhart_trade_terms.tsv", term_cols, term_rows, SOURCE)
    write_tsv(OUT / "urquhart_trade_review_queue.tsv",
              ["term_key", "term_example", "mentions", "ports", "in_imports", "in_exports", "candidates"], queue, SOURCE)

    # ---- report ----
    n = len(items)
    basis = Counter(r["mapping_basis"] for r in items)
    level = Counter(r["target_level"] or "-" for r in items if r["target_id"])
    flag_n = Counter(f for r in {(r["urquhart_id"], r["direction"]): r for r in items}.values()
                     for f in r["list_flags"].split(";") if f)
    commodity = [r for r in items if r["mapping_basis"] not in {"not_commodity", "unspecific"}]
    linked = [r for r in commodity if r["target_id"]]
    ports_with = {r["urquhart_id"] for r in items}
    ports_linked = {r["urquhart_id"] for r in linked}
    rep = ["# Urquhart (1910): import and export lists linked to the commodity vocabulary", "",
           f"Source: {SOURCE}", "",
           "Made by `scripts/build_urquhart_trade_layer.py`. See README.md for how a term reaches a concept.", "",
           "## Coverage", "",
           f"- Lists read: {stats['lists']:,} ({sum(1 for p in ports if p.get('imports')):,} import lists, "
           f"{sum(1 for p in ports if p.get('exports')):,} export lists) from {len(ports_with):,} ports.",
           f"- Items: {n:,}, of which {basis['unspecific']:,} name goods too loosely to place (*general merchandise*, "
           f"*oil*) and {basis['not_commodity']:,} name no goods.",
           f"- Items that name goods and reach the vocabulary: {len(linked):,} of {len(commodity):,} "
           f"({100 * len(linked) / max(1, len(commodity)):.1f}%).",
           f"- Ports with at least one item linked: {len(ports_linked):,} of {len(ports_with):,}.",
           f"- Distinct terms: {len(term_rows):,}; in the review queue: {len(queue):,} "
           f"({sum(r['mentions'] for r in queue):,} items).", "",
           "## By basis", "", "| mapping_basis | items | share |", "|---|---:|---:|"]
    for b, c in basis.most_common():
        rep.append(f"| {b} | {c:,} | {100 * c / n:.1f}% |")
    rep += ["", "## Linked items by level of the target", "", "| target_level | items |", "|---|---:|"]
    for b, c in level.most_common():
        rep.append(f"| {b} | {c:,} |")
    rep += ["", "## Lists", "", "| flag | lists |", "|---|---:|"]
    for b, c in flag_n.most_common():
        rep.append(f"| {b} | {c:,} |")
    sect = Counter((r["direction"], r["sector_label"]) for r in linked if r["sector_label"])
    rep += ["", f"Lists that only refer to another port ('See Suva') are read as that port's list "
            f"(flag `list_of_<port>`). Not resolved: {len(unresolved)}" + ("." if not unresolved else ":")]
    rep += [f"- {u}" for u in unresolved]
    rep += ["", "## Linked items by sector", "", "| sector | import items | export items |", "|---|---:|---:|"]
    for s in sorted({s for _, s in sect}, key=lambda s: (-(sect[("import", s)] + sect[("export", s)]), s)):
        rep.append(f"| {s} | {sect[('import', s)]:,} | {sect[('export', s)]:,} |")
    rep += ["", "## Most frequent terms still in the review queue", "", "| term | items | candidates |", "|---|---:|---|"]
    for r in queue[:40]:
        rep.append(f"| {r['term_example']} | {r['mentions']} | {r['candidates'][:120]} |")
    (OUT / "URQUHART_TRADE_REPORT.md").write_text("\n".join(rep) + "\n", encoding="utf-8")

    print(f"items {n:,}  goods {len(commodity):,}  linked {len(linked):,} ({100 * len(linked) / max(1, len(commodity)):.1f}%)"
          f"  terms {len(term_rows):,}  queue {len(queue):,} ({sum(r['mentions'] for r in queue):,} items)")
    for b, c in basis.most_common():
        print(f"  {b:22s} {c:6,}  {100 * c / n:5.1f}%")
    return unused


if __name__ == "__main__":
    main()
