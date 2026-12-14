#!/usr/bin/env python3
"""Approximate London's 1890s streets from the street names printed on the OS five-foot plan,
then place trade-directory entries on them.

The input text layer (EPFL text-spotting of the OS London five-foot plan, 1891-96, with a
correction pass) is for internal use until its terms are recorded, and the directory parses
come from CC BY-NC scans: everything this script writes goes to --out-dir, outside the repo.

Steps
1. Labels: each word outline gives a point on its road and the road's bearing. Words on one
   line (same bearing and height, small gap) are joined into a name; bench marks and F.P./S.P.
   marks are dropped; a lone ROAD/STREET is joined to the collinear name it belongs to.
2. Grid: the Post Office directory gives each street the squares of its own map ("O 11, P 11").
   The grid's origin and cell size are fitted from streets whose name is printed only once in
   London, so no map image is needed.
3. Match: a directory street finds label groups of its name inside its grid squares (PO) or
   near its place (Kelly's suburbs, place centre fitted the same way).
4. Lines: a street's label segments are chained along their common axis into a polyline.
5. Junctions: each "....here is X...." cross street is met where the two lines meet; the order
   of the junctions along the line is checked against the directory's order.
6. Entries: an entry is placed between the junctions that bracket it, on its side of the line.
"""
import argparse, csv, json, math, re, sys, collections
from pathlib import Path

import numpy as np
import pandas as pd
import geopandas as gpd
import shapely
import shapely.ops
import shapely.wkt
from shapely.geometry import LineString, Point
from shapely.ops import nearest_points

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parse_po_directory_street import street_key  # noqa: E402

TYPE_WORDS = {
    "ROAD": "road", "RD": "road", "STREET": "street", "ST": "street", "LANE": "lane", "LA": "lane",
    "PLACE": "place", "PL": "place", "TERRACE": "terrace", "TER": "terrace", "GROVE": "grove",
    "GARDENS": "gardens", "SQUARE": "square", "SQ": "square", "ROW": "row", "COURT": "court",
    "YARD": "yard", "CRESCENT": "crescent", "AVENUE": "avenue", "WALK": "walk", "PARK": "park",
    "HILL": "hill", "GREEN": "green", "VILLAS": "villas", "BUILDINGS": "buildings", "MEWS": "mews",
    "ALLEY": "alley", "PASSAGE": "passage", "RENTS": "rents", "WHARF": "wharf", "GATE": "gate",
    "VALE": "vale", "RISE": "rise", "PARADE": "parade", "COTTAGES": "cottages", "CLOSE": "close",
    "WAY": "way", "QUAY": "quay", "CIRCUS": "circus", "EMBANKMENT": "embankment", "MARKET": "market",
}
KEY_TYPE = {"rd": "road", "st": "street", "la": "lane", "pl": "place", "ter": "terrace",
            "sq": "square", "gdns": "gardens", "cres": "crescent", "av": "avenue", "avn": "avenue",
            "aven": "avenue", "gro": "grove", "yd": "yard", "ct": "court", "bldgs": "buildings",
            "cotts": "cottages", "grn": "green"}
QUALIFIERS = {"north", "south", "east", "west", "upper", "lower", "great", "little", "new", "old",
              "the", "of", "and"}
MARKS = {"FP", "SP", "BM", "LB", "PH", "PO", "WM", "SB", "FB", "GP", "EP", "MH", "TCB", "FA", "CFP",
         "FPC", "FPA", "FR", "MS", "WT", "BP", "LP", "PB", "SL", "GPO", "FAP", "TP", "BS", "FE",
         "IB", "SA", "MP", "CB", "AP", "WP", "ER", "SR", "PC"}


def compact(t):
    return re.sub(r"[^A-Z]", "", str(t).upper())


# ---------------------------------------------------------------- 1. labels
def oriented_boxes(geoms):
    rect = shapely.minimum_rotated_rectangle(geoms)
    out = []
    for r, gm in zip(rect, geoms):
        c = shapely.get_coordinates(r)
        if len(c) < 4:
            out.append((np.nan,) * 5)
            continue
        l0, l1 = math.dist(c[0], c[1]), math.dist(c[1], c[2])
        i = 0 if l0 >= l1 else 1
        ang = math.atan2(c[i + 1][1] - c[i][1], c[i + 1][0] - c[i][0]) % math.pi
        ct = gm.centroid
        out.append((ct.x, ct.y, max(l0, l1), min(l0, l1), ang))
    return np.array(out)


class UF:
    def __init__(self, n):
        self.p = np.arange(n)

    def find(self, a):
        p = self.p
        while p[a] != a:
            p[a] = p[p[a]]
            a = p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[max(ra, rb)] = min(ra, rb)


def pair_ok(L, i, j, max_gap, max_dang=8.0, max_across=0.8):
    d = np.abs(L.ang.values[i] - L.ang.values[j])
    d = np.minimum(d, np.pi - d)
    hmax = np.maximum(L.h.values[i], L.h.values[j])
    hmin = np.minimum(L.h.values[i], L.h.values[j])
    ux, uy = np.cos(L.ang.values[i]), np.sin(L.ang.values[i])
    dx, dy = L.x.values[j] - L.x.values[i], L.y.values[j] - L.y.values[i]
    along = np.abs(dx * ux + dy * uy)
    across = np.abs(-dx * uy + dy * ux)
    gap = along - (L.len.values[i] + L.len.values[j]) / 2
    return (d <= np.radians(max_dang)) & (hmax / hmin <= 1.5) & (across < max_across * hmax) & \
        (gap < max_gap)


def build_labels(gpkg):
    g = gpd.read_file(gpkg, layer="londonos_claude_corrected",
                      columns=["label_corrected", "ocr_status"])
    g = g[(g.ocr_status != "excluded") & g.label_corrected.notna()].reset_index(drop=True)
    text = g.label_corrected.str.strip()
    c = text.map(compact)
    digits = text.str.count(r"\d")
    keep = (c.str.len() >= 1) & ~c.isin(MARKS) & ~((digits >= 2) & (c.str.len() <= 5))
    g, text, c = g[keep].reset_index(drop=True), text[keep].reset_index(drop=True), \
        c[keep].reset_index(drop=True)
    box = oriented_boxes(g.geometry.values)
    L = pd.DataFrame(box, columns=["x", "y", "len", "h", "ang"])
    L["text"], L["c"] = text, c
    L = L[(L.h < 10) & (L.h > 1.5) & (L.len > 2.5)].reset_index(drop=True)
    print(f"labels: {len(L)} word outlines after dropping marks", file=sys.stderr)

    # words of one name
    pts = shapely.points(L.x.values, L.y.values)
    tree = shapely.STRtree(pts)
    i, j = tree.query(pts, predicate="dwithin", distance=200)
    m = i < j
    i, j = i[m], j[m]
    reach = (L.len.values[i] + L.len.values[j]) / 2 + 40
    near = np.hypot(L.x.values[j] - L.x.values[i], L.y.values[j] - L.y.values[i]) < reach
    i, j = i[near], j[near]
    ok = pair_ok(L, i, j, max_gap=35)
    uf = UF(len(L))
    for a, b in zip(i[ok], j[ok]):
        uf.union(a, b)
    L["grp"] = [uf.find(k) for k in range(len(L))]

    # a lone street word (ROAD) set far from its name: join to the collinear name group
    is_type = L.c.isin(TYPE_WORDS.keys())
    gsize = L.groupby("grp").grp.transform("size")
    lone = np.where(is_type & (gsize == 1))[0]
    lone_set = set(lone.tolist())
    for a in lone:
        cand = tree.query(pts[a], predicate="dwithin", distance=220)
        best, bestd = None, 1e9
        for b in cand:
            if b == a or b in lone_set or L.c.values[b] in TYPE_WORDS:
                continue
            if not pair_ok(L, np.array([a]), np.array([b]), max_gap=150, max_dang=6,
                           max_across=1.2)[0]:
                continue
            d = math.hypot(L.x.values[b] - L.x.values[a], L.y.values[b] - L.y.values[a])
            if d < bestd:
                best, bestd = b, d
        if best is not None:
            L.loc[a, "grp"] = L.grp.values[best]

    groups = []
    for gid, d in L.groupby("grp", sort=False):
        a = d.ang.values[np.argmax(d.len.values)]
        ux, uy = math.cos(a), math.sin(a)
        if ux < -1e-9 or (abs(ux) < 1e-9 and uy < 0):
            ux, uy = -ux, -uy  # read left to right
        p = d.x.values * ux + d.y.values * uy
        order = np.argsort(p)
        words, spans = [], []
        for k in order:  # drop a word that repeats an overlapping longer one ("TASM TASMAN")
            lo, hi = p[k] - d.len.values[k] / 2, p[k] + d.len.values[k] / 2
            cw = d.c.values[k]
            if spans and hi - lo > 0:
                plo, phi, pc = spans[-1]
                ov = min(hi, phi) - max(lo, plo)
                if ov > 0.5 * min(hi - lo, phi - plo) and (cw in pc or pc in cw):
                    if len(cw) > len(pc):
                        spans[-1] = (lo, hi, cw)
                        words[-1] = d.text.values[k]
                    continue
            spans.append((lo, hi, cw))
            words.append(d.text.values[k])
        lo = min(s[0] for s in spans)
        hi = max(s[1] for s in spans)
        mid = (lo + hi) / 2
        # centre on the line through the words
        perp = (-d.x.values * uy + d.y.values * ux).mean()
        cx, cy = mid * ux - perp * uy, mid * uy + perp * ux
        text = " ".join(words)
        groups.append(dict(text=text, c=compact(text), x=cx, y=cy, ux=ux, uy=uy, length=hi - lo,
                           h=float(d.h.mean()), words=len(words),
                           upper=sum(ch.isupper() for ch in text) >= 0.8 * sum(ch.isalpha()
                                                                              for ch in text)))
    G = pd.DataFrame(groups)
    G = G[G.c.str.len() >= 3].reset_index(drop=True)
    G["types"] = G.text.map(lambda t: {TYPE_WORDS[w] for w in re.findall(r"[A-Z]+", t.upper())
                                       if w in TYPE_WORDS})
    print(f"labels: {len(G)} name groups", file=sys.stderr)
    return G


# ---------------------------------------------------------------- 2-3. names and areas
def name_parts(key):
    """'lawrence road' -> ('LAWRENCE', 'road'); 'lothair rd north' -> ('LOTHAIR', 'road')."""
    # A leading word belongs to the name ("West Ferry road", "Old Ford road"); a word after
    # the street word qualifies it ("Lothair rd. north") and is dropped.
    words = [w.strip("'") for w in re.findall(r"[a-z']+", key.lower())]
    words = [w for w in words if w not in ("the", "of", "and")]
    typ, cut = "", len(words)
    for i in range(len(words) - 1, 0, -1):
        t = KEY_TYPE.get(words[i], words[i] if words[i].upper() in TYPE_WORDS else "")
        if t:
            typ, cut = TYPE_WORDS.get(t.upper(), t), i
            break
    stem = words[:cut]
    while not typ and len(stem) > 1 and stem[-1] in QUALIFIERS:
        stem = stem[:-1]
    return compact("".join(stem)), typ


class NameIndex:
    def __init__(self, G, n=5):
        self.G, self.n = G, n
        self.idx = collections.defaultdict(set)
        for k, c in enumerate(G.c.values):
            for s in range(len(c) - n + 1):
                self.idx[c[s:s + n]].add(k)

    def find(self, stem, typ):
        """Label groups naming this street: (index, score). 3 = name and street word,
        2 = whole name, 1 = a fragment of five letters or more."""
        n = self.n
        if len(stem) < 4:
            return []
        if len(stem) < n:
            cand = [k for k, c in enumerate(self.G.c.values) if c.startswith(stem)]
        else:
            cand = self.idx.get(stem[:n], set())
        out = []
        need = max(6, math.ceil(0.7 * len(stem)))
        for k in cand:
            if not self.G.upper.values[k]:
                continue  # the OS sets street names in capitals; mixed case names buildings
            c, types = self.G.c.values[k], self.G.types.values[k]
            nc = self.G.nc.values[k]  # the name without its street word ("LAWREN")
            if typ and types and typ not in types and not (
                    {"street", "road"} & types and typ in ("street", "road") and len(types) > 1):
                continue  # names another kind of street ("LAWRENCE LANE" for Lawrence road)
            if not typ and types and nc.endswith(stem):
                continue  # "CHARING CROSS ROAD" is not Charing Cross
            if nc == stem + "S" and not stem.endswith("S"):
                continue  # "KING'S" (King's Road, King's Cross) is not King street
            # the label's name is this name, give or take a little OCR junk ("DORSET SQUARE
            # FP"), not a longer one ("KENSINGTON PALACE GARDENS" is not Kensington); a name
            # that is all street word ("The Grove") must read just that
            whole = (nc == stem or (stem in nc and len(stem) >= 0.8 * len(nc))
                     or (not nc and re.sub(r"^THE", "", c) == stem))
            if whole:
                out.append((k, 3 if typ and typ in types else 2))
            elif len(stem) > 6 and any(common_prefix(nc[s:], stem) >= need
                                       and len(nc) - s <= len(stem) + 2
                                       for s in range(0, min(4, len(nc) - 4)) if nc[s] == stem[0]):
                # a fragment, or spaced letters misread ("LAWREN N C ROAD")
                out.append((k, 1))
        return out


def common_prefix(a, b):
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def fit_axis(vals):
    """Robust line v = a + b*index from (index, value) pairs: Theil-Sen."""
    idx = np.array([v[0] for v in vals], float)
    val = np.array([v[1] for v in vals], float)
    slopes = []
    for a in range(len(idx)):
        dd = idx[a + 1:] - idx[a]
        ok = dd != 0
        slopes.extend(((val[a + 1:] - val[a])[ok] / dd[ok]).tolist())
    b = float(np.median(slopes))
    a = float(np.median(val - b * idx))
    resid = val - (a + b * idx)
    return a, b, resid


GRID_RE = re.compile(r"([A-Y])\s*(\d{1,2})\b")


def parse_grid(ref):
    return [(ord(a) - 65, int(b)) for a, b in GRID_RE.findall(ref or "") if 1 <= int(b) <= 15]


def fit_grid(po_streets, names, G):
    """Fit x = x0 + col*w and y = y0 + row*h from streets named once on the map."""
    xs, ys = [], []
    for (key, district), ref in po_streets.items():
        cells = parse_grid(ref)
        if len(cells) != 1:
            continue
        stem, typ = name_parts(key)
        if len(stem) < 7:
            continue
        hits = [k for k, s in names.find(stem, typ) if s >= 2]
        if not hits:
            continue
        px, py = G.x.values[hits], G.y.values[hits]
        if np.hypot(px - px.mean(), py - py.mean()).max() > 400:
            continue  # the name is printed in more than one place
        col, row = cells[0]
        xs.append((col + 0.5, px.mean()))
        ys.append((row - 0.5, py.mean()))
    x0, w, rx = fit_axis(xs)
    y0, h, ry = fit_axis(ys)
    inl = (np.abs(rx) < abs(w)) & (np.abs(ry) < abs(h))
    print(f"grid: {len(xs)} calibration streets, cell {w:.0f} m x {h:.0f} m, "
          f"{inl.mean():.0%} within one cell of the fit; median miss "
          f"{np.median(np.abs(rx)):.0f} m E, {np.median(np.abs(ry)):.0f} m N", file=sys.stderr)
    return dict(x0=x0, w=w, y0=y0, h=h, n=len(xs), inlier_share=float(inl.mean()),
                median_dx=float(np.median(np.abs(rx))), median_dy=float(np.median(np.abs(ry))))


def cell_box(grid, col, row, margin=0.35):
    x1, x2 = grid["x0"] + (col - margin) * grid["w"], grid["x0"] + (col + 1 + margin) * grid["w"]
    y1 = grid["y0"] + (row - 1 - margin) * grid["h"]
    y2 = grid["y0"] + (row + margin) * grid["h"]
    return min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)


def label_name(text):
    """A label's name without its street word. Words after the street word are dropped, as
    for directory names (name_parts): OCR junk or a qualifier ("KING STREET TRETET" is KING)."""
    words = re.findall(r"[A-Za-z']+", text)
    at = [i for i, w in enumerate(words) if w.upper() in TYPE_WORDS]
    if at and at[0] > 0:
        words = words[:at[0]]
    return compact(" ".join(w for w in words if w.upper() not in TYPE_WORDS))


# ---------------------------------------------------------------- 4. lines
def street_line(G, ks):
    """Chain a street's label segments along their common axis."""
    segs = []
    for k in ks:
        x, y, ux, uy, ln = (G.x.values[k], G.y.values[k], G.ux.values[k], G.uy.values[k],
                            G.length.values[k])
        segs.append(((x - ux * ln / 2, y - uy * ln / 2), (x + ux * ln / 2, y + uy * ln / 2)))
    pts = np.array([p for s in segs for p in s])
    ctr = pts.mean(axis=0)
    if len(segs) == 1:
        (a, b), = segs
        ext = 40.0
        d = np.subtract(b, a) / max(np.hypot(*np.subtract(b, a)), 1e-6)
        return LineString([tuple(np.subtract(a, d * ext)), tuple(np.add(b, d * ext))])
    _, _, vt = np.linalg.svd(pts - ctr)
    ax = vt[0]
    order = sorted(range(len(segs)), key=lambda s: np.dot(np.mean(segs[s], axis=0) - ctr, ax))
    coords = []
    for s in order:
        a, b = segs[s]
        if np.dot(np.subtract(b, a), ax) < 0:
            a, b = b, a
        coords.extend([tuple(a), tuple(b)])
    # run a little past the end labels
    first, last = np.array(coords[0]), np.array(coords[-1])
    coords.insert(0, tuple(first - ax * 40))
    coords.append(tuple(last + ax * 40))
    return LineString(coords)


LINK_M = 600.0


def clusters(G, cand):
    """Label groups chained by neighbours at most LINK_M apart (one street per chain)."""
    cand = np.array(list(cand))
    xy = np.c_[G.x.values[cand], G.y.values[cand]]
    near = np.hypot(*(xy[:, None, :] - xy[None, :, :]).transpose(2, 0, 1)) <= LINK_M
    label = -np.ones(len(cand), int)
    for a in range(len(cand)):
        if label[a] >= 0:
            continue
        label[a] = a
        stack = [a]
        while stack:
            b = stack.pop()
            for c in np.where(near[b] & (label < 0))[0]:
                label[c] = a
                stack.append(c)
    return [cand[label == lab].tolist() for lab in np.unique(label)]


def pick_cluster(G, found):
    """The chain with the best name evidence; (labels, number of chains)."""
    if not found:
        return [], 0
    score = dict(found)
    cl = clusters(G, score.keys())
    cl.sort(key=lambda c: (sum(score[k] for k in c), len(c)), reverse=True)
    return cl[0], len(cl)


# ---------------------------------------------------------------- directory streets
def load_po(path):
    rows = list(csv.DictReader(open(path), delimiter="\t"))
    streets = collections.OrderedDict()
    for r in rows:
        if not r["street_key"]:
            continue
        k = (r["street_key"], r["district"])
        s = streets.setdefault(k, dict(key=r["street_key"], area=r["district"],
                                       ref=r["map_ref"], src="po1895", rows=[]))
        if r["map_ref"] and not s["ref"]:
            s["ref"] = r["map_ref"]
        s["rows"].append(r)
    return streets


def load_kelly(path):
    rows = list(csv.DictReader(open(path), delimiter="\t"))
    streets = collections.OrderedDict()
    for r in rows:
        if not r["street_key"] or r["kind"] not in ("entry", "cross_street"):
            continue
        place = r["place"].strip(" ,•").upper()
        k = (r["street_key"], place)
        s = streets.setdefault(k, dict(key=r["street_key"], area=place, ref="", src="kelly1896",
                                       rows=[]))
        s["rows"].append(r)
    return streets


def cross_key(name):
    name = re.sub(r"\s*\.+\s*$", "", name or "").strip(" .")
    return street_key(name) if name else ""


# ---------------------------------------------------------------- OpenStreetMap
# OSM is today's street map (ODbL). A way is used for an 1890s street only where the period
# record agrees: a label of the street's name lies on it, or it meets two or more of the
# directory's own cross streets. Renamed, rebuilt and new streets are left out.
OSM_SKIP = {"proposed", "construction", "platform", "bus_guideway", "raceway", "abandoned",
            "disused", "elevator", "escalator"}
OSM_LINK_M = 30.0
OSM_PLACE_FULL_M = 2500  # a Kelly's place keeps a whole OSM street up to this extent
LABEL_ON_LINE_M = 25.0
LABEL_BEARING_DEG = 20.0


def load_osm(pbf, cache):
    if cache.exists():
        return gpd.read_parquet(cache)
    g = gpd.read_file(pbf, layer="lines", columns=["name", "highway"],
                      where="highway IS NOT NULL AND name IS NOT NULL",
                      bbox=(-0.55, 51.25, 0.35, 51.75))
    g = g[~g.highway.isin(OSM_SKIP)].to_crs(27700)
    g = g[g.geometry.geom_type.isin(["LineString", "MultiLineString"])]
    g["key"] = g["name"].map(street_key)
    g = g[g.key != ""].reset_index(drop=True)
    g[["name", "highway", "key", "geometry"]].to_parquet(cache)
    print(f"osm: {len(g)} named ways", file=sys.stderr)
    return g


def longest_line(geom, route=False, snap=15.0):
    """The longest piece of a (multi)line. With `route`, for a whole OSM street kept in a
    Kelly's place: the longest route through its pieces (split ways, dual carriageways),
    ends joined within `snap` m, falling back to the longest piece."""
    if geom is None or geom.is_empty:
        return None
    if geom.geom_type == "LineString":
        return geom
    parts = [p for p in getattr(geom, "geoms", []) if p.geom_type == "LineString" and p.length > 0]
    if not parts:
        return None
    best_part = max(parts, key=lambda p: p.length)
    if len(parts) == 1 or not route:
        return best_part
    # nodes: part ends, clustered within `snap`
    ends = [Point(p.coords[0]) for p in parts] + [Point(p.coords[-1]) for p in parts]
    tree = shapely.STRtree(ends)
    i, j = tree.query(ends, predicate="dwithin", distance=snap)
    uf = UF(len(ends))
    for a, b in zip(i, j):
        uf.union(a, b)
    n = len(parts)
    adj = collections.defaultdict(list)
    for k, p in enumerate(parts):
        u, v = uf.find(k), uf.find(k + n)
        if u != v:
            adj[u].append((v, k, False))
            adj[v].append((u, k, True))
    if not adj:
        return best_part
    import heapq

    def dijkstra(src):
        dist, prev = {src: 0.0}, {}
        h = [(0.0, src)]
        while h:
            d, u = heapq.heappop(h)
            if d > dist[u]:
                continue
            for v, k, rev in adj[u]:
                nd = d + parts[k].length
                if nd < dist.get(v, float("inf")):
                    dist[v], prev[v] = nd, (u, k, rev)
                    heapq.heappush(h, (nd, v))
        return dist, prev

    start = uf.find(max(range(n), key=lambda k: parts[k].length))
    d0, _ = dijkstra(start)
    a = max(d0, key=d0.get)
    d1, prev = dijkstra(a)
    b = max(d1, key=d1.get)
    if d1[b] <= best_part.length:
        return best_part
    seq, node = [], b
    while node != a:
        u, k, rev = prev[node]
        seq.append((k, rev))
        node = u
    coords = []
    for k, rev in reversed(seq):
        c = list(parts[k].coords)[::-1] if rev else list(parts[k].coords)  # walk the piece u -> v
        coords.extend(c[1:] if coords and Point(c[0]).distance(Point(coords[-1])) < 1e-6 else c)
    line = LineString(coords)
    return line if line.length > best_part.length else best_part


def osm_components(osm):
    """Named ways joined into streets: same name and street word, ends within OSM_LINK_M."""
    comps = collections.defaultdict(list)
    for nk, d in osm.groupby(osm.key.map(name_parts)):
        geoms = list(d.geometry.values)
        tree = shapely.STRtree(geoms)
        i, j = tree.query(geoms, predicate="dwithin", distance=OSM_LINK_M)
        uf = UF(len(geoms))
        for a, b in zip(i, j):
            uf.union(a, b)
        parts = collections.defaultdict(list)
        for a, gm in enumerate(geoms):
            parts[uf.find(a)].append(gm)
        for ps in parts.values():
            merged = shapely.union_all(ps)
            if merged.geom_type == "MultiLineString":
                merged = shapely.ops.linemerge(merged)
            comps[nk].append(merged)
    return comps


def local_bearing(ln, pt):
    p = ln.project(pt)
    a, b = ln.interpolate(max(p - 8, 0)), ln.interpolate(min(p + 8, ln.length))
    return math.atan2(b.y - a.y, b.x - a.x)


def labels_on(G, found, geom):
    """How many of the street's period labels lie on this line, running its way."""
    n = 0
    for k, _ in found:
        pt = Point(G.x.values[k], G.y.values[k])
        if geom.distance(pt) > LABEL_ON_LINE_M:
            continue
        ln = longest_line(geom) if geom.geom_type != "LineString" else geom
        if ln is None:
            continue
        d = abs(local_bearing(ln, pt) - math.atan2(G.uy.values[k], G.ux.values[k])) % math.pi
        if math.degrees(min(d, math.pi - d)) <= LABEL_BEARING_DEG:
            n += 1
    return n


def load_osm_places(pbf, cache):
    """OpenStreetMap place nodes (town, suburb, village ...) with their names, in BNG."""
    if cache.exists():
        return pd.read_parquet(cache)
    P = pyogrio.read_dataframe(pbf, layer="points", columns=["name", "place"],
                               where="place IS NOT NULL AND name IS NOT NULL").to_crs(27700)
    P["x"], P["y"] = P.geometry.x, P.geometry.y
    P = pd.DataFrame(P[["name", "place", "x", "y"]])
    P.to_parquet(cache)
    return P


PLACE_RANK = {"town": 0, "village": 1, "suburb": 2, "hamlet": 3, "quarter": 4, "neighbourhood": 5,
              "locality": 6}


def place_anchor(name, P, near):
    """Where a directory's place lies today, from OSM place nodes: "EAST HAM" -> East Ham.
    Of same-named nodes (Plaistow, Essex and Plaistow, Kent) the one nearest `near` wins.
    A joint place ("NEW AND OLD BRENTFORD") takes the mean of its parts' nodes."""
    idx = collections.defaultdict(list)
    for r in P.itertuples():
        idx[r.name.upper()].append((PLACE_RANK.get(r.place, 9), r.x, r.y))
    pts = []
    for part in re.split(r"\s+AND\s+|,|&", name.upper()):
        part = part.strip(" .•")
        for v in (part, re.sub(r"^(NEW|OLD|UPPER|LOWER|GREAT|LITTLE)\s+", "", part)):
            if v in idx:
                pts.append(min(idx[v], key=lambda c: (math.hypot(c[1] - near[0], c[2] - near[1]) // 3000,
                                                      c[0]))[1:])
                break
    if not pts:
        return None
    return float(np.mean([p[0] for p in pts])), float(np.mean([p[1] for p in pts]))


def osm_pass(streets, lines, G, osm):
    comps = osm_components(osm)
    pending = []
    stats = collections.Counter()
    for s in streets:
        area = s.get("_area")
        rec = s["_rec"]
        if area is None:
            continue
        cands = []
        for c in comps.get(name_parts(s["key"]), []):
            if not c.intersects(area):
                continue
            # A Kelly's place is a fitted circle, which can cut a long street short (Stratford
            # High Street, Bow Bridge to Broadway). Keep the whole OSM street there when it is
            # no longer than OSM_PLACE_FULL_M end to end; grid squares (PO) still clip.
            x0, y0, x1, y1 = c.bounds
            whole = s.get("_area_kind") == "place" and math.hypot(x1 - x0, y1 - y0) <= OSM_PLACE_FULL_M
            clipped = c if whole else c.intersection(area.buffer(150))
            if clipped.is_empty:
                continue
            cands.append((labels_on(G, s["_found"], clipped), clipped, whole))
        if not cands:
            rec["osm_check"] = "no_osm_way"
            stats["no_osm_way"] += 1
            continue
        cands.sort(key=lambda c: (c[0], c[1].length), reverse=True)
        n_lab, geom, whole = cands[0]
        if n_lab >= 1:
            ln = longest_line(geom, route=whole)
            if ln is not None:
                lines[(s["src"], s["key"], s["area"])] = ln
                rec.update(source="osm_labels", osm_check=f"labels:{n_lab}", length_m=round(ln.length))
                stats["osm_labels"] += 1
                continue
        pending.append((s, [(c[1], c[2]) for c in cands]))

    # no label on the way: accept it if it meets two or more of the directory's cross streets
    by_name = collections.defaultdict(list)
    for (src, key, area), ln in lines.items():
        by_name[name_parts(key)].append(ln)
    for s, geoms in pending:
        rec = s["_rec"]
        crosses = {cross_key(r.get("name") or r.get("after_cross_street") or "")
                   for r in s["rows"] if r["kind"] == "cross_street"}
        crosses.discard("")
        crosses.discard(s["key"])
        best = (0, None, False)
        for gm, whole in geoms:
            met = sum(1 for ck in crosses
                      if any(gm.distance(l2) <= OSM_LINK_M for l2 in by_name.get(name_parts(ck), [])))
            if met > best[0]:
                best = (met, gm, whole)
        if best[0] >= 2:
            ln = longest_line(best[1], route=best[2])
            if ln is not None:
                lines[(s["src"], s["key"], s["area"])] = ln
                rec.update(source="osm_junctions", osm_check=f"junctions:{best[0]}",
                           length_m=round(ln.length))
                stats["osm_junctions"] += 1
                continue
        rec["osm_check"] = f"rejected:labels0,junctions{best[0]}"
        stats["osm_rejected"] += 1
    print("osm:", dict(stats), file=sys.stderr)
    return comps


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--text", required=True, help="EPFL OS text gpkg")
    ap.add_argument("--po", required=True, help="po_london_1895_street.tsv")
    ap.add_argument("--kelly", help="kellys_suburban_north_1896_p1.tsv")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--labels-cache", help="parquet of label groups (rebuilt if missing)")
    ap.add_argument("--osm", help="OpenStreetMap extract (.osm.pbf): lines for streets the "
                                  "labels confirm")
    ap.add_argument("--curated-lines", default=str(Path(__file__).resolve().parent.parent /
                                                   "industry_sites/london/curated_street_lines.tsv"),
                    help="street lines drawn by hand where neither the labels nor OSM's names give "
                         "the 1890s alignment (WKT, EPSG:27700, with a rationale)")
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    cache = Path(args.labels_cache) if args.labels_cache else out / "label_groups.parquet"
    if cache.exists():
        G = pd.read_parquet(cache)
        G["types"] = G.types.map(set)
    else:
        G = build_labels(args.text)
        G2 = G.copy()
        G2["types"] = G2.types.map(sorted)
        G2.to_parquet(cache)
    G["nc"] = G.text.map(label_name)
    names = NameIndex(G)

    po = load_po(args.po)
    grid = fit_grid({k: s["ref"] for k, s in po.items()}, names, G)
    streets = list(po.values())
    if args.kelly:
        streets += list(load_kelly(args.kelly).values())

    # Kelly's places: centre from streets of that place named once on the map
    place_pts = collections.defaultdict(list)
    for s in streets:
        if s["src"] != "kelly1896":
            continue
        stem, typ = name_parts(s["key"])
        if len(stem) < 7:
            continue
        hits = [k for k, sc in names.find(stem, typ) if sc >= 2]
        if hits:
            px, py = G.x.values[hits], G.y.values[hits]
            if np.hypot(px - px.mean(), py - py.mean()).max() <= 400:
                place_pts[s["area"]].append((px.mean(), py.mean()))
    places = {}
    for p, v in place_pts.items():
        if len(v) >= 3:
            a = np.array(v)
            mx, my = np.median(a[:, 0]), np.median(a[:, 1])
            d = np.hypot(a[:, 0] - mx, a[:, 1] - my)
            places[p] = (mx, my, float(min(max(np.percentile(d, 90) * 2.0, 1500), 3500)), len(v))
    # Check each fitted centre against where the place lies (OSM place node). A centre fitted
    # from a few same-named streets elsewhere ("EAST HAM" fitted at Bow, because the five-foot
    # plan barely reaches East Ham) is replaced by the node, with a tighter radius.
    place_check = {}
    if args.osm:
        P = load_osm_places(args.osm, out / "osm_places.parquet")
        centre = (float(np.median([v[0] for v in places.values()])),
                  float(np.median([v[1] for v in places.values()])))
        for p in {s["area"] for s in streets if s["src"] == "kelly1896"}:
            fit = places.get(p)
            anc = place_anchor(p, P, fit[:2] if fit else centre)
            if anc is None:
                place_check[p] = "fitted_unchecked" if fit else "none"
            elif fit and math.hypot(fit[0] - anc[0], fit[1] - anc[1]) <= ANCHOR_AGREE_M:
                place_check[p] = "fitted_checked"
            else:
                place_check[p] = "moved_to_osm_place" if fit else "osm_place"
                places[p] = (anc[0], anc[1], ANCHOR_RADIUS_M, fit[3] if fit else 0)
        print("places:", dict(collections.Counter(place_check.values())),
              "moved:", sorted(k for k, v in place_check.items() if v == "moved_to_osm_place"))

    # match and draw
    lines = {}
    recs = []
    for s in streets:
        stem, typ = name_parts(s["key"])
        found = names.find(stem, typ)
        area = None
        if s["src"] == "po1895":
            cells = parse_grid(s["ref"])
            if cells:
                boxes = [cell_box(grid, c, r) for c, r in cells]
                found = [(k, sc) for k, sc in found
                         if any(b[0] <= G.x.values[k] <= b[1] and b[2] <= G.y.values[k] <= b[3]
                                for b in boxes)]
                area = "grid"
        else:
            pl = places.get(s["area"])
            if pl:
                found = [(k, sc) for k, sc in found
                         if math.hypot(G.x.values[k] - pl[0], G.y.values[k] - pl[1]) <= pl[2]]
                area = "place"
            else:
                found = []
        if area is None and s["src"] == "po1895":
            found = [f for f in found if f[1] >= 2]  # no grid ref: whole names only
        best = max((sc for _, sc in found), default=0)
        ks, chains = pick_cluster(G, found)
        # A line drawn from labels uses one chain (labels at most LINK_M apart), so it never
        # joins namesakes across the squares; every label inside the squares still counts
        # when checking an OpenStreetMap line (osm_pass reads s["_found"]).
        if area is None and chains > 1:
            ks = []  # no grid ref and the name is printed in more than one place
        rec = dict(src=s["src"], street_key=s["key"], area=s["area"], map_ref=s["ref"],
                   area_check=area or "none", labels=len(ks), chains=chains, best_score=best,
                   label_text=" | ".join(sorted({G.text.values[k] for k in ks}))[:200],
                   source="", osm_check="")
        if ks:
            ln = street_line(G, ks)
            lines[(s["src"], s["key"], s["area"])] = ln
            rec["length_m"] = round(ln.length)
            rec["source"] = "labels"
        # where the street may lie, for the OpenStreetMap pass
        if area == "grid":
            s["_area"] = shapely.union_all([shapely.box(b[0], b[2], b[1], b[3]) for b in boxes])
        elif area == "place":
            s["_area"] = Point(pl[0], pl[1]).buffer(pl[2])
        elif ks:
            s["_area"] = lines[(s["src"], s["key"], s["area"])].buffer(300)
        s["_area_kind"] = area
        s["_found"] = found
        s["_rec"] = rec
        recs.append(rec)

    if args.osm:
        OSM_BY_NAME.update(osm_pass(streets, lines, G, load_osm(args.osm, out / "osm_named_ways.parquet")))
    if args.curated_lines and Path(args.curated_lines).exists():
        cur = pd.read_csv(args.curated_lines, sep="\t", dtype=str).fillna("")
        rec_by_key = {(s["src"], s["key"], s["area"]): s["_rec"] for s in streets}
        for r in cur.itertuples():
            k = (r.src, r.street_key, r.area)
            if k not in rec_by_key:
                print("curated line for a street not in the directories:", k, file=sys.stderr)
                continue
            ln = shapely.wkt.loads(r.wkt_27700)
            lines[k] = ln
            rec_by_key[k].update(source="curated", osm_check="curated", length_m=round(ln.length))
    R = pd.DataFrame(recs)

    # junctions and order check
    jrows, order_rows = [], []
    # streets are looked up by name and street word, so "Shaftesbury av." meets
    # "Shaftesbury avenue"
    line_index = collections.defaultdict(list)
    for (src, key, area), ln in lines.items():
        line_index[name_parts(key)].append((area, ln))

    key_now = None

    def cross_line(ckey, ln):
        """The cross street's line and where the two streets meet. Lines drawn from a few
        labels are short, so both are run on along their end bearings (up to EXTEND m)."""
        best = None
        cn = name_parts(ckey)
        for area, l2 in line_index.get(cn, []):
            d = ln.distance(l2)
            if d < 1e-6:
                pt = ln.intersection(l2)
                pt = pt if pt.geom_type == "Point" else nearest_points(ln, l2)[0]
                cand = (0.0, pt, "crossing")
            else:
                e1, e2 = extend(ln, EXTEND), extend(l2, EXTEND)
                ip = e1.intersection(e2)
                if not ip.is_empty and ip.geom_type == "Point" and crossing_angle(e1, e2, ip) > 20:
                    cand = (max(ln.distance(ip), l2.distance(ip)), ip, "extended")
                elif d < 60:
                    a, b = nearest_points(ln, l2)
                    cand = (d, Point((a.x + b.x) / 2, (a.y + b.y) / 2), "near")
                else:
                    continue
            if cand[0] > JUNCTION_GAP_M and not run_on_follows_street(ln, cand[1], key_now):
                continue
            if cand[0] <= EXTEND and (best is None or cand[0] < best[0]):
                best = cand
        return best

    placed = []
    for s in streets:
        k = (s["src"], s["key"], s["area"])
        ln = lines.get(k)
        if ln is None:
            continue
        key_now = s["key"]
        seq = []  # (position in list, cross key, side)
        for n, r in enumerate(s["rows"]):
            if r["kind"] == "cross_street":
                nm = r.get("name") or r.get("after_cross_street") or ""
                seq.append((n, cross_key(nm), r.get("side", "")))
        jpos = {}
        for n, ck, side in seq:
            if not ck or ck == s["key"] or ck in jpos:
                continue
            hit = cross_line(ck, ln)
            if hit is None:
                continue
            d, pt, how = hit
            # a junction beyond the drawn line: run the line on to it, so entries can be
            # placed there
            ln_ext = extend(ln, EXTEND)
            jpos[ck] = (pt, d, how)
            jrows.append(dict(src=s["src"], street_key=s["key"], area=s["area"], cross=ck,
                              x=round(pt.x, 1), y=round(pt.y, 1), gap_m=round(d, 1), how=how))
        if jpos:
            ln = trim_to(extend(ln, EXTEND), ln, [v[0] for v in jpos.values()])
            lines[k] = ln
        jpos = {ck: (ln.project(v[0]), v[0], v[1]) for ck, v in jpos.items()}
        # order: within each side the junctions should run one way along the line; a list
        # with no side labels runs out along one side and back along the other (one turn)
        by_side = collections.defaultdict(list)
        for n, ck, side in seq:
            if ck in jpos:
                by_side[side].append(jpos[ck][0])
        for side, pos in by_side.items():
            if len(pos) >= 3:
                tau = kendall(pos)
                turn = best_turn(pos) if not side else tau
                order_rows.append(dict(src=s["src"], street_key=s["key"], area=s["area"],
                                       side=side, n=len(pos), tau=round(tau, 2),
                                       tau_one_turn=round(turn, 2)))
        placed.extend(place_entries(s, ln, jpos))

    R.to_csv(out / "street_matches.tsv", sep="\t", index=False)
    pd.DataFrame(jrows).to_csv(out / "junctions.tsv", sep="\t", index=False)
    O = pd.DataFrame(order_rows)
    O.to_csv(out / "junction_order.tsv", sep="\t", index=False)
    P = pd.DataFrame(placed)
    P.to_csv(out / "entries_placed.tsv", sep="\t", index=False)
    feats = [dict(type="Feature", geometry=shapely.geometry.mapping(ln),
                  properties=dict(src=k[0], street_key=k[1], area=k[2]))
             for k, ln in lines.items()]
    json.dump(dict(type="FeatureCollection", name="streets_1890s_from_labels",
                   crs={"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::27700"}},
                   features=feats), open(out / "streets_1890s_from_labels.geojson", "w"))
    json.dump(dict(grid=grid, places={k: dict(x=v[0], y=v[1], radius=v[2], n=v[3],
                                              check=place_check.get(k, ""))
                                      for k, v in places.items()}),
              open(out / "calibration.json", "w"), indent=1)

    for src in R.src.unique():
        r = R[R.src == src]
        drawn = r.source != ""
        print(f"{src}: {len(r)} streets; drawn {int(drawn.sum())} ({drawn.mean():.0%}): "
              f"{r.source[drawn].value_counts().to_dict()}", file=sys.stderr)
    if len(O):
        print(f"junction order: {len(O)} street sides with 3+ junctions; consistent "
              f"(|tau|>=0.6, one turn allowed where sides are unlabelled) on "
              f"{(O.tau_one_turn.abs() >= 0.6).mean():.0%}", file=sys.stderr)
    if len(P):
        print("entries placed:", P.precision.value_counts().to_dict(), file=sys.stderr)
    if LOO_ERR:
        e = np.array(LOO_ERR)
        print(f"house-number placement, junction left out ({len(e)}): median {np.median(e):.0f} m, "
              f"80% within {np.percentile(e, 80):.0f} m, 90% within {np.percentile(e, 90):.0f} m",
              file=sys.stderr)


EXTEND = 400
# A junction found only by running both lines on is trusted up to this far from the drawn
# street. Farther, the straight run-on leaves the street (King Street NW was run 150 m across
# the blocks to Queen Street; Caledonian Road 395 m to a Frederick Street that does not meet it)
# and house numbers were spread along it.
JUNCTION_GAP_M = 80
OSM_BY_NAME = {}   # name -> OSM street geometries (filled by osm_pass)


def run_on_follows_street(ln, pt, key):
    """A junction farther than JUNCTION_GAP_M is kept only when the straight run-on from the
    nearer end of the line to it lies along an OpenStreetMap way of the same street name
    (a straight road such as the Old Kent Road), within 25 m all the way."""
    ways = OSM_BY_NAME.get(name_parts(key), [])
    if not ways:
        return False
    a, b = Point(ln.coords[0]), Point(ln.coords[-1])
    end = a if a.distance(pt) < b.distance(pt) else b
    seg = LineString([end, pt])
    return any(w.buffer(25).contains(seg) for w in ways)
ANCHOR_AGREE_M = 2000   # a fitted place centre this close to its OSM place node is kept
ANCHOR_RADIUS_M = 1800  # search radius around an OSM place node used instead.0


def extend(ln, dist):
    """The line run on along the bearing of its first and last segments."""
    c = list(ln.coords)
    a, b = np.array(c[0]), np.array(c[1])
    y, z = np.array(c[-2]), np.array(c[-1])
    da = (a - b) / max(np.linalg.norm(a - b), 1e-6)
    dz = (z - y) / max(np.linalg.norm(z - y), 1e-6)
    return LineString([tuple(a + da * dist)] + c + [tuple(z + dz * dist)])


def crossing_angle(l1, l2, pt):
    def bearing(ln):
        p = ln.project(pt)
        a, b = ln.interpolate(max(p - 5, 0)), ln.interpolate(min(p + 5, ln.length))
        return math.atan2(b.y - a.y, b.x - a.x)
    d = abs(bearing(l1) - bearing(l2)) % math.pi
    return math.degrees(min(d, math.pi - d))


def trim_to(ext, ln, pts):
    """The extended line cut back to the drawn line plus the junctions found on it."""
    ps = [ext.project(ln.interpolate(0)), ext.project(ln.interpolate(ln.length))]
    ps += [ext.project(p) for p in pts]
    lo, hi = max(min(ps) - 20, 0), min(max(ps) + 20, ext.length)
    return shapely.ops.substring(ext, lo, hi)


def best_turn(pos):
    """Best order score when the list may turn once (out on one side, back on the other)."""
    best = abs(kendall(pos))
    for cut in range(2, len(pos) - 1):
        a, b = pos[:cut], pos[cut:]
        ta = kendall(a) if len(a) >= 2 else 0
        tb = kendall(b) if len(b) >= 2 else 0
        if ta * tb <= 0:  # the two runs go opposite ways
            score = (abs(ta) * len(a) + abs(tb) * len(b)) / len(pos)
            best = max(best, score)
    return best


def kendall(pos):
    n = len(pos)
    s = 0
    for a in range(n):
        for b in range(a + 1, n):
            s += np.sign(pos[b] - pos[a])
    return s / (n * (n - 1) / 2)


def place_entries(s, ln, jpos):
    """Each entry between the junctions that bracket it on its side, else on the line's middle."""
    out = []
    rows = s["rows"]
    side_lists = collections.defaultdict(list)
    for n, r in enumerate(rows):
        if r["kind"] in ("entry", "cross_street"):
            side_lists[r.get("side", "")].append((n, r))
    for side, items in side_lists.items():
        # sign of the side: the line runs left->right or bottom->top; the label of the side
        # says which way to step off it
        spans = []
        cur, start = None, []
        for n, r in items:
            if r["kind"] == "cross_street":
                ck = cross_key(r.get("name") or r.get("after_cross_street") or "")
                if start:
                    spans.append((cur, ck, start))
                cur, start = ck, []
            else:
                start.append(r)
        if start:
            spans.append((cur, None, start))
        number_pos = house_number_scale(items, jpos, ln.length)
        for a, b, ents in spans:
            pa = jpos.get(a, (None,))[0] if a else None
            pb = jpos.get(b, (None,))[0] if b else None
            for i, r in enumerate(ents):
                num = house_number(r.get("house_no", ""))
                if number_pos is not None and num is not None:
                    pos = number_pos(num)
                    prec = "house_number"
                elif pa is not None and pb is not None:
                    pos = pa + (pb - pa) * (i + 1) / (len(ents) + 1)
                    prec = "between_junctions"
                elif pa is not None or pb is not None:
                    p0 = pa if pa is not None else pb
                    pos = p0
                    prec = "at_junction"
                else:
                    pos = ln.length / 2
                    prec = "street"
                pt = ln.interpolate(pos)
                pt = offset_side(ln, pos, side, pt)
                out.append(dict(src=s["src"], row_id=r.get("row_id", ""), street_key=s["key"],
                                area=s["area"], side=side, name=r.get("name", ""),
                                trade=r.get("trade", ""), house_no=r.get("house_no", ""),
                                x=round(pt.x, 1), y=round(pt.y, 1), precision=prec))
    return out


LOO_ERR = []


def house_number(text):
    m = re.match(r"\s*(\d{1,4})", text or "")
    return int(m.group(1)) if m else None


def house_number_scale(items, jpos, length):
    """House number -> distance along the line, from the junctions found on this side.
    A "....here is X...." line sits between two numbered entries, so each junction found
    fixes a house number at a point. Piecewise between anchors (which copes with a street
    numbered up one side and back down the other); run on past the end anchors at their
    rate. None when fewer than two anchors."""
    anchors = {}
    for i, (n, r) in enumerate(items):
        if r["kind"] != "cross_street":
            continue
        ck = cross_key(r.get("name") or r.get("after_cross_street") or "")
        if ck not in jpos:
            continue
        before = next((house_number(rr.get("house_no", "")) for _, rr in reversed(items[max(0, i - 3):i])
                       if rr["kind"] == "entry" and house_number(rr.get("house_no", "")) is not None),
                      None)
        after = next((house_number(rr.get("house_no", "")) for _, rr in items[i + 1:i + 4]
                      if rr["kind"] == "entry" and house_number(rr.get("house_no", "")) is not None),
                     None)
        if before is not None and after is not None and abs(after - before) <= 20:
            num = (before + after) / 2
        else:
            num = before if before is not None else after
        if num is not None:
            anchors[num] = jpos[ck][0]
    if len(anchors) < 2:
        return None
    nums = np.array(sorted(anchors))
    pos = np.array([anchors[k] for k in nums])
    # leave-one-out: each inner anchor predicted from its neighbours (placement error)
    for i in range(1, len(nums) - 1):
        others_n = np.delete(nums, i)
        others_p = np.delete(pos, i)
        LOO_ERR.append(abs(float(np.interp(nums[i], others_n, others_p)) - pos[i]))

    def f(num):
        if num <= nums[0] or num >= nums[-1]:
            i, j = (0, 1) if num <= nums[0] else (-2, -1)
            rate = (pos[j] - pos[i]) / (nums[j] - nums[i])
            p = pos[i] + rate * (num - nums[i])
        else:
            p = float(np.interp(num, nums, pos))
        return min(max(p, 0.0), length)
    return f


SIDE_VEC = {"NORTH": (0, 1), "SOUTH": (0, -1), "EAST": (1, 0), "WEST": (-1, 0)}


def offset_side(ln, pos, side, pt, dist=12.0):
    v = [0.0, 0.0]
    for w in re.split(r"[-\s]", (side or "").upper()):
        if w in SIDE_VEC:
            v[0] += SIDE_VEC[w][0]
            v[1] += SIDE_VEC[w][1]
    if v == [0.0, 0.0]:
        return pt
    a = ln.interpolate(max(pos - 5, 0))
    b = ln.interpolate(min(pos + 5, ln.length))
    tx, ty = b.x - a.x, b.y - a.y
    n = math.hypot(tx, ty) or 1
    nx, ny = -ty / n, tx / n  # left normal
    if nx * v[0] + ny * v[1] < 0:
        nx, ny = -nx, -ny
    return Point(pt.x + nx * dist, pt.y + ny * dist)


if __name__ == "__main__":
    main()
