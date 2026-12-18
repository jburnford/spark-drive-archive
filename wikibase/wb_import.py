"""Send the entities of build/wikibase/entities.jsonl to a Wikibase through its MediaWiki API.

    python3 wikibase/wb_import.py --api https://HOST/w/api.php --offline            # plan and payload preview only
    python3 wikibase/wb_import.py --api https://HOST/w/api.php --dry-run            # reads the site, writes nothing
    python3 wikibase/wb_import.py --api https://HOST/w/api.php --stage schema       # properties and classes
    python3 wikibase/wb_import.py --api https://HOST/w/api.php --stage all --limit 25

Run build_entities.py first. Stages add up: schema (properties, classes) < vocabulary (the published graph,
documents, pages) < all (with the London sites).

Signing in, in this order of preference:
    WB_BOT_USER and WB_BOT_PASSWORD   a bot password made at Special:BotPasswords on the Wikibase
    WB_ACCESS_TOKEN                   an OAuth 2 owner-only access token, if the Wikibase issues them
    --no-login                        the connection already carries the credential (a proxy adds it)
Nothing is written without a signed-in user: every write carries assert=user.

State: wikibase/id_map.<host>.tsv, one row per entity created (key, id, sha). It is the crosswalk between the
project's IRIs and the Wikibase's ids and is what makes a second run safe:
    no row             the entity is created
    row, same sha      skipped
    row, other sha     replaced as a whole (clear=true): the tables here are the source, edits made by hand on an
                       imported entity are lost when its source changes
    row, "adopted"     a property that was already on the Wikibase under the same label and datatype: used, never
                       changed
An entity whose statements point to entities not yet created gets those statements in a second pass.
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
ENTITIES = REPO / "build" / "wikibase" / "entities.jsonl"
USER_AGENT = "ghost-acres-wikibase-import/0.1 (python-requests)"
SUMMARY = "Global Ghost Acres import (wikibase/wb_import.py)"
# Wikibase's built-in defaults; replaced by what the site's own value parser returns when it can be asked.
CALENDAR = "http://www.wikidata.org/entity/Q1985727"
GLOBE = "http://www.wikidata.org/entity/Q2"
STAGES = ["schema", "vocabulary", "all"]


def stage_of(rec):
    k = rec["key"]
    if rec["type"] == "property" or k.startswith("class:") or (k.startswith("http") and "/#" not in k
                                                                   and "wikidata.org" not in k):
        return "schema"
    return "all" if k.startswith("london:") else "vocabulary"


def sha(rec):
    return hashlib.sha256(json.dumps(rec, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]


def refs_of(rec):
    """Keys of the entities a record's statements point to (properties used, and item values)."""
    out = set()
    for c in rec["claims"]:
        for x in [c] + c.get("q", []) + [y for r in c.get("refs", []) for y in r]:
            out.add("P:" + x["p"])
            if "item" in x["v"]:
                out.add(x["v"]["item"])
    out.discard(rec["key"])
    return out


class Site:
    def __init__(self, api, offline, sleep):
        self.api, self.offline, self.sleep = api, offline, sleep
        self.s = requests.Session()
        self.s.headers["User-Agent"] = USER_AGENT
        self.token = None
        self.calendar, self.globe = CALENDAR, GLOBE

    def call(self, params, post=False, tries=6):
        params = dict(params, format="json", formatversion="2")
        for attempt in range(tries):
            try:
                r = self.s.post(self.api, data=params, timeout=120) if post else \
                    self.s.get(self.api, params=params, timeout=120)
            except requests.RequestException as e:
                wait = 5 * (attempt + 1)
                print(f"  network error ({e.__class__.__name__}); retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if r.status_code in (429, 502, 503, 504):
                wait = int(r.headers.get("Retry-After", 10 * (attempt + 1)))
                print(f"  HTTP {r.status_code}; retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if r.status_code != 200:
                sys.exit(f"HTTP {r.status_code} from {self.api}: {r.text[:300]}")
            d = r.json()
            code = d.get("error", {}).get("code")
            if code in ("maxlag", "ratelimited", "readonly"):
                wait = 10 * (attempt + 1)
                print(f"  {code}; retrying in {wait}s", file=sys.stderr)
                time.sleep(wait)
                continue
            if code == "badtoken" and post:
                self.token = None
                params["token"] = self.csrf()
                continue
            return d
        sys.exit("gave up after repeated errors")

    def login(self, no_login):
        user, pw, tok = os.environ.get("WB_BOT_USER"), os.environ.get("WB_BOT_PASSWORD"), \
            os.environ.get("WB_ACCESS_TOKEN")
        if user and pw:
            lt = self.call({"action": "query", "meta": "tokens", "type": "login"})["query"]["tokens"]["logintoken"]
            d = self.call({"action": "login", "lgname": user, "lgpassword": pw, "lgtoken": lt}, post=True)
            if d.get("login", {}).get("result") != "Success":
                sys.exit(f"login failed: {d.get('login', d)}")
        elif tok:
            self.s.headers["Authorization"] = "Bearer " + tok
        elif not no_login:
            return None
        info = self.call({"action": "query", "meta": "userinfo", "uiprop": "rights|groups"})["query"]["userinfo"]
        if info.get("anon") or not info.get("id"):
            sys.exit("the Wikibase does not recognise the credential (still anonymous)")
        return info

    def csrf(self):
        if not self.token:
            self.token = self.call({"action": "query", "meta": "tokens"})["query"]["tokens"]["csrftoken"]
        return self.token

    def calibrate(self):
        """Ask the site's value parser for its calendar model and globe, so no constant is taken on trust."""
        d = self.call({"action": "wbparsevalue", "datatype": "time", "values": "1800"})
        self.calendar = d["results"][0]["value"]["calendarmodel"]
        d = self.call({"action": "wbparsevalue", "datatype": "globe-coordinate", "values": "51.5, -0.1"})
        self.globe = d["results"][0]["value"]["globe"]

    def find_property(self, label):
        d = self.call({"action": "wbsearchentities", "search": label, "language": "en", "type": "property",
                       "limit": "20", "strictlanguage": "1"})
        return [(m["id"], m.get("datatype")) for m in d.get("search", []) if m.get("label") == label]

    def edit(self, data, new=None, entity_id=None):
        p = {"action": "wbeditentity", "data": json.dumps(data, ensure_ascii=False), "token": self.csrf(),
             "summary": SUMMARY, "bot": "1", "assert": "user", "maxlag": "5"}
        if new:
            p["new"] = new
        else:
            p.update(id=entity_id, clear="1")
        d = self.call(p, post=True)
        if "error" in d:
            return None, d["error"]
        time.sleep(self.sleep)
        return d["entity"]["id"], None


class Importer:
    def __init__(self, args):
        self.args = args
        self.site = Site(args.api, args.offline, args.sleep)
        host = urlparse(args.api).netloc
        self.map_path = HERE / f"id_map.{host}.tsv"
        self.ids, self.shas = {}, {}
        if self.map_path.exists():
            for r in csv.DictReader(open(self.map_path, encoding="utf-8"), delimiter="\t"):
                self.ids[r["key"]], self.shas[r["key"]] = r["id"], r["sha"]
        if not ENTITIES.exists():
            sys.exit("run python3 wikibase/build_entities.py first")
        keep = STAGES[: STAGES.index(args.stage) + 1]
        self.all = {}
        for line in open(ENTITIES, encoding="utf-8"):
            rec = json.loads(line)
            self.all[rec["key"]] = rec
        self.recs = {k: r for k, r in self.all.items() if stage_of(r) in keep}
        self.datatype = {k[2:]: r["datatype"] for k, r in self.all.items() if r["type"] == "property"}
        self.writes = 0

    def save_map(self):
        tmp = self.map_path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, delimiter="\t", lineterminator="\n")
            w.writerow(["key", "id", "sha"])
            for k in self.all:                      # file order, so the table diffs cleanly
                if k in self.ids:
                    w.writerow([k, self.ids[k], self.shas.get(k, "")])
        tmp.replace(self.map_path)

    # ---------------------------------------------------------------- payloads
    def snak(self, x):
        p, v = x["p"], x["v"]
        pid = self.ids.get("P:" + p, "P?" + p)
        if "item" in v:
            q = self.ids.get(v["item"], "Q0")
            dv = {"value": {"entity-type": "item", "numeric-id": int(q[1:]), "id": q}, "type": "wikibase-entityid"}
        elif "str" in v or "url" in v:
            dv = {"value": v.get("str", v.get("url")), "type": "string"}
        elif "text" in v:
            dv = {"value": {"text": v["text"], "language": v["lang"]}, "type": "monolingualtext"}
        elif "qty" in v:
            dv = {"value": {"amount": f"{v['qty']:+d}", "unit": "1"}, "type": "quantity"}
        elif "year" in v or "date" in v:
            stamp = f"+{v['year']:04d}-00-00T00:00:00Z" if "year" in v else f"+{v['date']}T00:00:00Z"
            dv = {"value": {"time": stamp, "timezone": 0, "before": 0, "after": 0,
                            "precision": 9 if "year" in v else 11, "calendarmodel": self.site.calendar},
                  "type": "time"}
        elif "coord" in v:
            dv = {"value": {"latitude": v["coord"][0], "longitude": v["coord"][1], "altitude": None,
                            "precision": 0.000001, "globe": self.site.globe}, "type": "globecoordinate"}
        else:
            sys.exit(f"unknown value {v}")
        return {"snaktype": "value", "property": pid, "datavalue": dv}

    def grouped(self, xs):
        snaks, order = {}, []
        for x in xs:
            s = self.snak(x)
            if s["property"] not in snaks:
                order.append(s["property"])
            snaks.setdefault(s["property"], []).append(s)
        return snaks, order

    def payload(self, rec, ready):
        """(data, complete): statements whose targets are not all in `ready` are left for the second pass."""
        data = {"labels": {l: {"language": l, "value": v} for l, v in rec["labels"].items()},
                "descriptions": {l: {"language": l, "value": v} for l, v in rec["descriptions"].items()},
                "aliases": {l: [{"language": l, "value": a} for a in vs] for l, vs in rec["aliases"].items()},
                "claims": []}
        if rec["type"] == "property":
            data["datatype"] = rec["datatype"]
        complete = True
        for c in rec["claims"]:
            need = {"P:" + x["p"] for x in [c] + c.get("q", []) + [y for r in c.get("refs", []) for y in r]}
            need |= {x["v"]["item"] for x in [c] + c.get("q", []) + [y for r in c.get("refs", []) for y in r]
                     if "item" in x["v"]}
            if not need <= ready:
                complete = False
                continue
            st = {"mainsnak": self.snak(c), "type": "statement", "rank": "normal"}
            if c.get("q"):
                st["qualifiers"], st["qualifiers-order"] = self.grouped(c["q"])
            if c.get("refs"):
                st["references"] = []
                for ref in c["refs"]:
                    snaks, order = self.grouped(ref)
                    st["references"].append({"snaks": snaks, "snaks-order": order})
            data["claims"].append(st)
        return data, complete

    def created_already(self, rec, err):
        """A create whose answer was lost on the way back is sent again and refused: the item is there. Its id is
        taken when the site's label and description are the ones just sent (the description holds the key), and
        the entity is then completed in the second pass."""
        m = re.search(r"\[\[(?:Item|Property):([QP]\d+)\|", err.get("info", ""))
        if not m or m.group(1) in self.ids.values():
            return None
        d = self.site.call({"action": "wbgetentities", "ids": m.group(1), "props": "labels|descriptions"})
        e = d.get("entities", {}).get(m.group(1), {})
        same = all(e.get("labels", {}).get(l, {}).get("value") == v for l, v in rec["labels"].items()) and \
            all(e.get("descriptions", {}).get(l, {}).get("value") == v for l, v in rec["descriptions"].items())
        if same:
            print(f"  {m.group(1)} was created by a request whose answer was lost; taken for {rec['key']}")
        return m.group(1) if same else None

    # ---------------------------------------------------------------- plan
    def order(self):
        """Dependencies first. Where statements point at each other in a circle, the entity with the fewest
        missing targets goes first and is completed in the second pass."""
        pending = {k: refs_of(r) & set(self.recs) for k, r in self.recs.items() if k not in self.ids}
        missing = {k: refs_of(r) - set(self.recs) - set(self.ids) for k, r in self.recs.items()}
        gaps = {k: v for k, v in missing.items() if v}
        if gaps:
            k = next(iter(gaps))
            sys.exit(f"{len(gaps)} entities point outside this stage and the id map, e.g. {k} -> {sorted(gaps[k])[:3]}; "
                     "run the earlier stage first")
        done, out = set(self.ids), []
        props = [k for k in pending if self.recs[k]["type"] == "property"]
        for k in props:                      # properties carry their own statements only in the second pass
            out.append(k)
            done.add(k)
            del pending[k]
        wanted_by = {}
        for k, need in pending.items():
            for n in need:
                wanted_by.setdefault(n, set()).add(k)
        while pending:
            ready = [k for k, need in pending.items() if need <= done]
            if not ready:       # a circle: start with the entity most others wait for (an industry, a concept)
                ready = [max(pending, key=lambda k: (len(wanted_by.get(k, set()) & pending.keys()),
                                                     -len(pending[k] - done), k))]
            for k in ready:
                out.append(k)
                done.add(k)
                del pending[k]
        return out

    def run(self):
        a = self.args
        user = None
        if not a.offline:
            user = self.site.login(a.no_login)
            self.site.calibrate()
            print(f"site: {a.api}  signed in as: {user['name'] if user else '(nobody)'}  "
                  f"calendar: {self.site.calendar}  globe: {self.site.globe}")
        writing = not (a.offline or a.dry_run)
        if writing and not user:
            sys.exit("no credential: set WB_BOT_USER and WB_BOT_PASSWORD, or WB_ACCESS_TOKEN, or pass --no-login")
        create = self.order()
        update = [k for k in self.recs if k in self.ids and self.shas.get(k) not in (sha(self.recs[k]), "adopted")]
        print(f"stage {a.stage}: {len(self.recs)} entities; to create {len(create)}, to complete or replace "
              f"{len(update)}, unchanged {len(self.recs) - len(create) - len(update)}")
        if not writing:
            self.preview(create)
            return
        ready = set(self.ids)
        for i, k in enumerate(create, 1):
            if a.limit and self.writes >= a.limit:
                print(f"stopped at --limit {a.limit}")
                break
            rec = self.recs[k]
            if rec["type"] == "property":
                found = self.site.find_property(rec["labels"]["en"])
                if found:
                    pid, dt = found[0]
                    if dt != rec["datatype"]:
                        sys.exit(f"property {rec['labels']['en']!r} exists as {pid} with datatype {dt}, "
                                 f"not {rec['datatype']}: rename one of them")
                    self.ids[k], self.shas[k] = pid, "adopted"
                    ready.add(k)
                    self.save_map()
                    print(f"  adopted existing property {pid} for {rec['labels']['en']!r}")
                    continue
            data, complete = self.payload(rec, ready)
            eid, err = self.site.edit(data, new=rec["type"])
            if err:
                eid, complete = self.created_already(rec, err), False
            if not eid:
                self.save_map()
                sys.exit(f"could not create {k}: {err.get('code')}: {err.get('info')}")
            self.ids[k], self.shas[k] = eid, sha(rec) if complete else "partial"
            ready.add(k)
            self.writes += 1
            if self.writes % 25 == 0:
                self.save_map()
                print(f"  {i}/{len(create)} created, last {eid}", flush=True)
        self.save_map()
        ready = set(self.ids)
        todo = [k for k in self.recs if k in self.ids and self.shas.get(k) not in (sha(self.recs[k]), "adopted")]
        for i, k in enumerate(todo, 1):
            if a.limit and self.writes >= a.limit:
                print(f"stopped at --limit {a.limit}")
                break
            rec = self.recs[k]
            data, complete = self.payload(rec, ready)
            if not complete:
                continue                       # its targets are not created yet (a later stage or a later run)
            eid, err = self.site.edit(data, entity_id=self.ids[k])
            if err:
                self.save_map()
                sys.exit(f"could not update {k} ({self.ids[k]}): {err.get('code')}: {err.get('info')}")
            self.shas[k] = sha(rec)
            self.writes += 1
            if self.writes % 25 == 0:
                self.save_map()
                print(f"  {i}/{len(todo)} completed, last {eid}", flush=True)
        self.save_map()
        left = sum(1 for k in self.recs if self.shas.get(k) not in (sha(self.recs[k]), "adopted"))
        print(f"{self.writes} edits made; {left} entities still to do; id map: {self.map_path.relative_to(REPO)}")

    def preview(self, create):
        """Write the first payloads as they would be sent, with every key known so far resolved."""
        out = REPO / "build" / "wikibase" / "payload_preview.jsonl"
        ready = set(self.ids) | set(self.recs)
        with open(out, "w", encoding="utf-8") as f:
            for k in create[: self.args.preview]:
                data, _ = self.payload(self.recs[k], ready)
                f.write(json.dumps({"key": k, "new": self.recs[k]["type"], "data": data}, ensure_ascii=False) + "\n")
        deferred, done = 0, set(self.ids)
        for k in create:
            if self.recs[k]["type"] != "property" and not (refs_of(self.recs[k]) <= done | {k}):
                deferred += 1
            done.add(k)
        props = sum(1 for k in create if self.recs[k]["type"] == "property")
        edits = len(create) + deferred + sum(1 for k in create if self.recs[k]["type"] == "property"
                                             and self.recs[k]["claims"])
        print(f"nothing written. {props} properties and {len(create) - props} items to create; {deferred} items need "
              f"a second edit; about {edits} edits in all, {edits * (self.args.sleep + 0.6) / 3600:.1f} h at "
              f"{self.args.sleep + 0.6:.1f}s an edit")
        print(f"first {min(self.args.preview, len(create))} payloads: {out.relative_to(REPO)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--api", required=True, help="the Wikibase's api.php, e.g. https://HOST/w/api.php")
    ap.add_argument("--stage", choices=STAGES, default="schema")
    ap.add_argument("--offline", action="store_true", help="no network at all: plan and payload preview")
    ap.add_argument("--dry-run", action="store_true", help="read the site, write nothing")
    ap.add_argument("--no-login", action="store_true", help="the connection already carries the credential")
    ap.add_argument("--limit", type=int, default=0, help="stop after this many edits")
    ap.add_argument("--sleep", type=float, default=0.5, help="seconds to wait after each edit")
    ap.add_argument("--preview", type=int, default=40, help="payloads to write in a dry run")
    Importer(ap.parse_args()).run()
