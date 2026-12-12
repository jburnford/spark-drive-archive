"""Put each ship's left-hand cells (number, name, master) back beside its own right-hand cells (tons, build, owners, voyage).

Lloyd's prints every ship on two lines. The first carries the facts (tons, where and when built, owners, port, voyage,
class); the second, in small type, carries notes: under-deck tonnage, surveys, repairs, a second master or owner.
Chandra sometimes gives a second line its own table row only on the right-hand side: from then on the right-hand block
sits one row lower than the names, and each ship is printed beside the facts of a ship above it. The page ends with
rows whose left cells are empty (seen on the page images: 1858 p.504, 1857 p.250; LINK_REVIEW_2026-12-11_continuity.md).

The fix pairs the two halves of a table again, as one would by eye. Each left half is a ship line (an entry number,
or a name or master) or a note line; each right half is a first line (a build year or a class such as "A 1"),
a note line, or empty. The pairing keeps the order of both halves and finds the cheapest match:
  ship with first line 0, note with note or empty 0,
  ship with a right half that is not a first line 2 (a ship printed without a build year, say),
  note with a first line 2,
  a left or right half left unpaired: a note 0.2, a ship or a first line 3.
A table already in step pairs row with row at no cost, so it is left as it is. Nothing is read or changed but the
place of the right-hand cells: every value is still as Chandra read it."""
import re
YEAR = re.compile(r"1[678]\d\d(?: ?\d{1,2} ?mo\.?)?")
CLASS = re.compile(r"(?:A|Æ|AE|E|I)\s?[12Il]?|A\s?1\s?\d?|—\s?A\s?1")
NOTE_WORDS = {"Iron", "Comp", "Steel", "Continued", "See", "Supplem", "Supplement", "Copper", "Felt", "Yellow", "Metal", "Srprs", "Lengthened", "Rebuilt"}
def _parts(x):
    x = re.sub(r"<i>.*?</i>", " ", x)                               # struck-through or italic corrections printed in the margin
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", p)).strip() for p in re.split(r"<br ?/?>| \| |\|", x)]
def left_kind(cells):
    """'ship' if the left half opens an entry (a number, or a name or master), 'note' otherwise."""
    if not cells: return "note"
    if re.search(r"\d", re.sub(r"<[^>]+>", "", cells[0])): return "ship"
    words = re.findall(r"[A-Z][a-z']{2,}", " ".join(p for c in cells[1:] for p in _parts(c)[:1]))
    return "ship" if any(w not in NOTE_WORDS for w in words) else "note"
# the small type of a second line: surveys, repairs, lengthening, sheathing, bulkheads, engines, continued or restored class
NOTEY = re.compile(r"Srprs|Sr ?prs|\bDr?\.? ?p\b|Drp|\blen\b|len\.|[Rr]ebuilt|\bnd\.|lrp|ptx|Klsn|TS ?ds|\bN\.? ?D\b|\bB\.? ?B\b|\bHP\b|H\.P|Blk ?Hds|"
                   r"Cont\.|Rest\.|\bS\. ?S\.|O\. ?M\.|O\. ?A|\bpt\b|\bw\. ?r\.|\br\. ?&|AP ?\d|Hk\.? ?B|Stm\.? ?Co|^&|^Co\.?$|\(t\.s|^\d{1,4}$|^\d{1,2}/\d{2}$|^C\. ?\d$|^\d{1,2} ?mo\.?$")
def kind_build(cells):
    """tons, where and when built: a first line has a build year; a note line has only a number or the small type of a
    second line; a line with a tons and a place but no year (a ship whose year is not printed) is 'weak'."""
    ps = [p for c in cells for p in _parts(c)[:1]]
    if not any(ps): return "empty"
    if YEAR.fullmatch(ps[-1]): return "first"
    words = [p for p in ps[1:] if re.search(r"[A-Za-z]{2}", p)]
    if not words or any(NOTEY.search(p) for p in ps[1:]): return "note"
    return "weak" if re.fullmatch(r"\d{2,5}", ps[0]) else "note"
def kind_owner(cells):
    """owners, port belonging to, voyage, years, class: a first line has a class or an owner's name; a note line the small
    type of a second line (an owner's name run on, a continued class, bulkheads)."""
    ps = [_parts(c)[0] for c in cells]
    if not any(ps): return "empty"
    if CLASS.fullmatch(ps[-1]): return "first"
    if re.search(r"[A-Z][A-Za-z']", ps[0]) and not NOTEY.search(ps[0]): return "first"
    if any(NOTEY.search(p) for p in ps if p): return "note"
    return "weak" if len(ps) > 1 and re.search(r"[A-Za-z]{2}", ps[1]) else "note"
PAIR = {("ship", "first"): 0, ("ship", "weak"): 1, ("ship", "note"): 2, ("ship", "empty"): 2.5,
        ("note", "first"): 2, ("note", "weak"): 1, ("note", "note"): 0, ("note", "empty"): 0}
SKIP_L = {"ship": 3, "note": 0.2}
SKIP_R = {"first": 3, "weak": 1.5, "note": 0.2, "empty": 0}
def _cost(L, R, steps):
    return sum(PAIR[(L[i], R[j])] if i is not None and j is not None else SKIP_L[L[i]] if j is None else SKIP_R[R[j]] for i, j in steps)
def _align(L, R):
    """cheapest order-keeping pairing of left kinds L with right kinds R: [(i or None, j or None)]"""
    n, m = len(L), len(R); INF = float("inf")
    D = [[INF] * (m + 1) for _ in range(n + 1)]; B = [[None] * (m + 1) for _ in range(n + 1)]
    D[0][0] = 0
    for i in range(n + 1):
        for j in range(m + 1):
            d = D[i][j]
            if d == INF: continue
            if i < n and j < m:
                c = d + PAIR[(L[i], R[j])] + (0 if i == j else 0.01)            # in a tie, keep rows as they are
                if c < D[i + 1][j + 1]: D[i + 1][j + 1] = c; B[i + 1][j + 1] = "p"
            if i < n:
                c = d + SKIP_L[L[i]]
                if c < D[i + 1][j]: D[i + 1][j] = c; B[i + 1][j] = "l"
            if j < m:
                c = d + SKIP_R[R[j]]
                if c < D[i][j + 1]: D[i][j + 1] = c; B[i][j + 1] = "r"
    i, j = n, m; steps = []
    while i or j:
        b = B[i][j]
        steps.append((i - 1 if b in "pl" else None, j - 1 if b in "pr" else None))
        if b == "p": i -= 1; j -= 1
        elif b == "l": i -= 1
        else: j -= 1
    return steps[::-1]
def when_col(rows, nleft):
    """the build-year column: the right-hand column holding the most years"""
    w = len(rows[0]); best = max(range(nleft + 1, w), key=lambda k: sum(bool(YEAR.fullmatch(_parts(r[k])[0])) for r in rows))
    return best if sum(bool(YEAR.fullmatch(_parts(r[best])[0])) for r in rows) >= 2 else None
def realign(rows, nleft=3):
    """rows: table rows (lists of cells), all the same length. Returns (rows, moved_build, moved_owner): the realigned
    rows, and how many ship lines now sit beside a different build block / owner block than before."""
    n = len(rows)
    if n < 3 or len({len(r) for r in rows}) != 1 or len(rows[0]) <= nleft + 3: return rows, 0, 0
    wc = when_col(rows, nleft)
    if wc is None: return rows, 0, 0
    if sum(bool(re.fullmatch(r"\d{2,5}", _parts(r[nleft])[0])) for r in rows) < 2: return rows, 0, 0   # the tons column is not where it should be
    w = len(rows[0])
    L = [left_kind(r[:nleft]) for r in rows]
    # only a table that shows drift: one row per ship on the left (few note rows), and a foot of rows with nothing on
    # the left but something on the right, where the right-hand block ran on past the last name
    foot = 0
    for r in reversed(rows):
        if not "".join(r[:nleft]).strip(" |") and "".join(r[nleft:]).strip(" |"): foot += 1
        else: break
    if not foot or sum(k == "note" for k in L[:n - foot]) > 0.2 * (n - foot): return rows, 0, 0
    blocks = [(nleft, wc + 1, kind_build), (wc + 1, w, kind_owner)]
    # where each left row's cells of each block now come from
    src = []; moved = []
    for a, b, kind in blocks:
        R = [kind(r[a:b]) for r in rows]
        steps = _align(L, R)
        if _cost(L, R, [(i, i) for i in range(n)]) - _cost(L, R, steps) < 3: steps = [(i, i) for i in range(n)]     # not clearly better: leave it
        m = {i: j for i, j in steps if i is not None}
        extra = [j for i, j in steps if i is None]                   # right halves no left row takes: kept as rows of their own
        src.append((a, b, m, extra, steps)); moved.append(sum(1 for i, j in m.items() if L[i] == "ship" and j != i))
    if not any(moved): return rows, 0, 0
    # rebuild: one row per left row, then rows for the leftover right halves of each block, each placed after the left
    # row whose own block came just before it, so the order of the page is kept
    out = []
    for i in range(n):
        row = list(rows[i][:nleft])
        for a, b, m, extra, steps in src:
            j = m.get(i); row += list(rows[j][a:b]) if j is not None else [""] * (b - a)
        out.append(row)
    for k, (a, b, m, extra, steps) in enumerate(src):
        for j in extra:
            row = [""] * w; row[a:b] = rows[j][a:b]; out.append(row)
    return out, moved[0], moved[1]
