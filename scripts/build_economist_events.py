#!/usr/bin/env python3
"""Link The Economist's checked events and Qwen's leads to commodities and places, for the working graph.

    python3 scripts/build_economist_events.py events events_checked.tsv      # two-reader events -> layer2_llm/economist/economist_events*.tsv
    python3 scripts/build_economist_events.py leads  leads_02.tsv ...        # Qwen's records    -> layer2_llm/economist/economist_leads*.tsv.gz

Two tiers, never mixed. An event was drafted from the passage by one reader and tested by another. A lead is Qwen's own record: a pointer to a
passage worth reading, not evidence (CLAUDE.md, "Leads are not facts").

Places: curated_economist_event_places.tsv, then curated_economist_places.tsv (dated by curated_economist_dated_places.tsv), then the CUST 4
origins and archive places. A name that none of them settles stays as printed, unlinked, and is listed in build/economist_events_unplaced.tsv.
Goods: every commodity-gazetteer form that names one concept, longest first, in `good`, `older` and `newer`.
"""
import csv, gzip, json, re, sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]; ECO = ROOT / "layer2_llm" / "economist"
csv.field_size_limit(10**9)


def rd(p):
    op = gzip.open if str(p).endswith(".gz") else open
    with op(p, "rt", encoding="utf-8", newline="") as h:
        return list(csv.DictReader((l for l in h if not l.startswith("#")), delimiter="\t"))


nk = lambda s: re.sub(r"\s+", " ", re.sub(r"[^\w& ]+", " ", re.sub(r"^(the|and|in|of|from) ", "", s.lower().strip()))).strip()
year = lambda s: int(re.search(r"(\d{4})\D*$", s).group(1))
places, dated = {}, defaultdict(list)
for r in rd(ROOT / "layer2_llm" / "cust4" / "cust4_origins.tsv"):
    if r["link"] == "place": places.setdefault(nk(r["origin_as_printed"]), (r["place_id"], r["place_label"], "exact", "cust4_origins", r["lat"], r["lon"]))
for r in rd(ROOT / "layer2_llm" / "archive" / "archive_places.tsv"):
    q = r["wikidata_qid"] or r["place_id"]
    if q: places.setdefault(nk(r["place_as_printed"]), (q, r["place_label"], "exact", "archive_places", r["lat"], r["lon"]))
xy = {r["qid"]: (r["lat"], r["lon"]) for r in rd(ECO / "economist_place_coordinates.tsv")}
not_place, by_year = set(), {}
for r in rd(ECO / "curated_economist_places.tsv"):
    if r["qid"] and r["role"] not in ("not_place", "hold") and r["relation"] != "named_for":
        places[nk(r["name_as_printed"])] = (r["qid"], r["wd_label"], r["relation"], "economist_places", *xy.get(r["qid"], ("", "")))
if (ECO / "curated_economist_event_places.tsv").exists():
    for r in rd(ECO / "curated_economist_event_places.tsv"):
        if r["qid"] and r["year"]: by_year[nk(r["name_as_printed"]), int(r["year"])] = (r["qid"], r["wd_label"], r["relation"], "economist_event_places", r["lat"], r["lon"])
        elif r["qid"]: places[nk(r["name_as_printed"])] = (r["qid"], r["wd_label"], r["relation"], "economist_event_places", r["lat"], r["lon"])
        elif r["year"]: by_year[nk(r["name_as_printed"]), int(r["year"])] = None      # another place of the name, with no item found
        else: not_place.add(nk(r["name_as_printed"]))
for r in rd(ECO / "curated_economist_dated_places.tsv"): dated[r["qid"]].append(r)
forms = defaultdict(set)
for r in rd(ROOT / "human_trade/layer1_human/grounding/commodity_gazetteer.tsv"):
    if r["ambiguous_alone"].strip().lower() not in ("true", "1", "yes") and r["form_type"] not in ("source_plant", "latin_binomial"): forms[nk(r["surface_norm"])].add(r["concept_id"])
one = {f: next(iter(c)) for f, c in forms.items() if len(c) == 1 and len(f) > 2}
label = {r["concept_id"]: r["pref_label"] for r in rd(ROOT / "human_trade/layer1_human/grounding/commodity_gazetteer.tsv")}
# a name that fits several headings of one substance goes to the substance, as in build_graph.py ("silk", "wool", "rubber")
sys.path.insert(0, str(ROOT / "scripts"))
from build_graph import BROAD_SUBSTANCES, ck  # noqa: E402
VOC = ROOT / "human_trade/layer1_human/grounding"
sub_label, sub_of = {}, {}
_ext = json.load(open(VOC / "commodities_skos_extended.jsonld", encoding="utf-8"))
for n in _ext["@graph"] if isinstance(_ext, dict) else _ext:
    if n.get("@id", "").startswith("htc:sub/"):
        lab = n.get("skos:prefLabel"); sub_label["htc:" + n["@id"].split("/")[1]] = lab.get("@value") if isinstance(lab, dict) else lab or ""
sub_name = {}
for i, lab in sorted(sub_label.items()):
    if lab.endswith("(substance group)") and ck(lab[:-18].strip()) not in BROAD_SUBSTANCES: sub_name.setdefault(nk(lab[:-18]), (i, lab[:-18].strip()))
label.update({i: lab for i, lab in sub_name.values()})
if "livestock" in sub_name: sub_name["live stock"] = sub_name["livestock"]
for r in rd(ECO / "curated_economist_event_goods.tsv"): one[nk(r["form"])] = r["concept_id"]      # words the gazetteer leaves open
# "cotton goods", "silk mills", "iron manufacture": the record is about something made of the material, not the material itself
MADE = re.compile(r"^(goods|cloths?|yarns?|twist|threads?|manufactur\w*|mills?|factor(?:y|ies)|spinn\w*|weav\w*|piece|stockings|hosiery|hose|shirtings?|prints?|velvets?|ribbons?|stuffs|fabrics?|wares?|articles|machinery|industry|works|ships?|shipbuilding|rails|bridges)$")
ROLE = {"source": "source", "sources": "source", "market": "market", "markets": "market", "works": "works", "route": "route", "place": "place", "source of labour": "place"}


# words round a name that leave the place itself clear: "neighbourhood of Charleroi", "Essen district", "ports of Brittany". The link is then `near`.
ROUND = re.compile(r"^(?:chiefly|mainly|especially|particularly|notably|also|above all|recent developments mainly in|and|the|near|around|ports? of|rice ports? of|(?:the )?(?:neighbourhood|coast|state|province|interior|banks|shore|south|north|east|west|parts) of(?: the)?|(?:north|south) (?:and )?(?:north |south )?(?:east|west)(?:ern)?|northern|southern|eastern|western|central|north|south|east|west) (?=\w)")
AFTER = re.compile(r" (?:and (?:its |the )?(?:neighbourhood|districts?|dependencies|surroundings)|districts?|region|coast|basin|coalfields?|mines|oilfields?|fisheries|consular district|frontier)$")


def place_of(name, y):
    k = nk(name)
    if not k or k in not_place: return None
    if (k, y) in by_year and not by_year[k, y]: return None
    hit = by_year.get((k, y)) or places.get(k); near = False
    while not hit:
        k2 = nk(AFTER.sub("", ROUND.sub("", k)))
        if k2 == k or not k2: return None
        k, near = k2, True
        hit = by_year.get((k, y)) or places.get(k)
    q, lab, rel, how, la, lo = hit
    for d in dated.get(q, []):
        if int(d["from_year"]) <= y <= int(d["to_year"]): q, lab, rel = d["qid_then"], d["wd_label_then"], d["relation"]
    return q, lab, "near" if near else rel, how, la, lo


def split_places(text):
    """'Belgium (source); India (market)' -> [(name, role)]; a role after a list covers the whole list."""
    out = []
    for part in re.split(r";", text):
        m = re.match(r"\s*(.*?)\s*\(([^)]*)\)\s*(.*)$", part); role = "place"; body = part
        if m:
            role = next((ROLE[w] for w in re.findall(r"[a-z]+(?: of labour)?", m[2].lower()) if w in ROLE), "place"); body = m[1] + (" " + m[3] if m[3] else "")
        whole = body.strip()
        names = [whole] if nk(whole) in places else [n for n in re.split(r",| and (?=[A-Z])| to (?=[A-Z])|\bbetween |\bfrom ", whole)]
        out += [(n.strip(" .:"), role) for n in names if n and re.search(r"[A-Z]", n)]
    return out


def goods_of(text):
    """[(concept or substance, printed form, 'names' | 'made_of')], longest form first."""
    if re.search(r"[,;:()]", text): return [g for part in re.split(r"[,;:()]", text) for g in goods_of(part)]
    w, i, got = nk(text).split(), 0, []
    sing = lambda s: re.sub(r"ies$", "y", s) if s.endswith("ies") else re.sub(r"(?<=[^s])s$", "", s)
    while i < len(w):
        for n in range(min(5, len(w) - i), 0, -1):
            f = " ".join(w[i:i + n]); c = one.get(f) or one.get(sing(f)) or one.get(f + "s") or (sub_name.get(f) or sub_name.get(sing(f)) or (None,))[0]
            if c:
                nxt = w[i + n] if i + n < len(w) else ""
                got.append((c, f, "made_of" if MADE.match(nxt) and not MADE.match(w[i + n - 1]) else "names")); i += n; break
        else: i += 1
    return got


def set_aside(r):
    """Why a lead is probably not worth a reader's time (market talk, one season's crop, a forecast), or ''.

    A filter for the reader, not a judgement of the lead: nothing is dropped. Made on 60 leads read against their passages, then tried
    on 44 others graded before the labels were seen: 7 of the 8 it set aside were noise; 9 of the 36 it kept were noise too."""
    swap = r["older"] and r["newer"]
    if r["status"] == "expected": return "forecast"
    if r["certainty"] == "opinion": return "opinion"
    if "no_relation" in r["doubts"]: return "no relation named"
    if r["type"] == "change":
        if r["span"] == "passing": return "passing"
        if not swap and not r["cause"] and r["span"] == "season": return "one season, no cause"
        if not swap and not r["cause"] and not r["extent"] and r["relation"] in ("expanded", "declined", "persisted"): return "bare rise or fall"
    if r["type"] == "opening" and not r["good"]: return "no good named"
    return ""


def main():
    tier, files = sys.argv[1], sys.argv[2:]
    rows = [r for f in files for r in (csv.DictReader(open(f, encoding="utf-8", newline=""), delimiter="\t", **({"quoting": csv.QUOTE_NONE} if tier == "events" else {})))]
    head = "id volume_id issue_date scan_page type relation good older newer where when extent cause span status certainty said_by summary quote review_status".split()
    if tier == "leads": head += ["doubts", "set_aside"]
    out, rp, rg, un, st = [], [], [], Counter(), Counter()
    for r in rows:
        i = ("event:" + r["id"]) if tier == "events" else ("lead:" + r["lead_id"]); y = year(r["issue_date"]); where = r["where"] if tier == "events" else r["places"]
        x = {k: r.get(k, "") for k in head}; x.update(id=i, where=where, review_status="checked_two_readers" if tier == "events" else "qwen_lead_unread"); out.append(x)
        seen = set()
        for n, role in split_places(where):
            p = place_of(n, y); st["place mentions"] += 1
            if not p:
                if nk(n) not in not_place: un[n] += 1
                continue
            st["place mentions linked"] += 1
            if (p[0], role) not in seen: seen.add((p[0], role)); rp.append([i, p[0], p[1], role, n, p[2], p[3], p[4], p[5]])
        sg = set()
        for side in ("good", "older", "newer"):
            for c, f, how in goods_of(r[side]):
                if (c, side) not in sg: sg.add((c, side)); rg.append([i, c, label[c], side, how, f]); st["goods " + how] += 1; st["goods to a substance"] += c.startswith("htc:sub_")
        if tier == "leads" and not sg: x["doubts"] = (x["doubts"] + " no_commodity_linked").strip()      # often off the subject: bonds, coin, population
        if tier == "leads": x["set_aside"] = set_aside(r); st["set aside"] += bool(x["set_aside"])
        st["records"] += 1; st["records with a commodity"] += bool(sg); st["records with a place"] += bool(seen)
    ext, op = (".tsv", open) if tier == "events" else (".tsv.gz", lambda p, m, **k: gzip.open(p, m, **k))
    def put(name, h, rs):
        with op(ECO / f"economist_{tier}{name}{ext}", "wt", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n"); w.writerow(h); w.writerows(rs)
    put("", head, [[x[k] for k in head] for x in out]); put("_places", "id place_id place_label role as_stated relation basis lat lon".split(), rp); put("_goods", "id concept_id pref_label side relation form".split(), rg)
    (ROOT / "build").mkdir(exist_ok=True)
    with open(ROOT / "build" / "economist_events_unplaced.tsv", "w") as f: f.writelines(f"{n}\t{c}\n" for n, c in un.most_common())
    print(dict(st), len(un), "names unplaced")


if __name__ == "__main__":
    main()
