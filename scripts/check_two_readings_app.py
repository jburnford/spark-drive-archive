"""A page for answering cust4_two_readings_to_check.csv: the ledger page image beside the two readings.

Runs on spark, where the page images are (they are not copied anywhere else), and listens on 127.0.0.1 only.
Open it through an SSH tunnel from your own machine:

    ssh -L 8765:localhost:8765 spark
    cd /mnt/data/jic823/oe_trial/repo_cust4chart && python3 scripts/check_two_readings_app.py
    (then open http://localhost:8765 in a browser)

The two readings are shown in the sheet's order, which hides which one is the machine's; the page shows nothing
else that would tell. Each answer is written to the sheet at once (to a temporary file, then renamed) and also
appended to an answers log kept outside the repository copy (OE_CHECK_ANSWERS, default
/mnt/data/jic823/oe_trial/check_answers/two_readings_answers.jsonl). If the sheet is overwritten (a sync from
another machine, or a rerun of compare_cust4_two_readings.py), the log puts the answers back on the next start.

An answer is keyed by the line's record id, the field and the two readings, not by check_no, which changes when
the sheet is regenerated.
"""
import argparse
import csv
import datetime
import io
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHEET = ROOT / "layer2_llm" / "cust4" / "cust4_two_readings_to_check.csv"
ANSWERS = Path(os.environ.get("OE_CHECK_ANSWERS",
                              "/mnt/data/jic823/oe_trial/check_answers/two_readings_answers.jsonl"))
IMAGES = Path(os.environ.get("OE_CUST4_IMAGES", "/mnt/data/jic823/tna_cust_ledgers/page_images"))
CHOICES = ["1", "2", "neither", "both", "illegible", "not found"]
ANSWER_FIELDS = ["which_is_right", "unsure", "figure_on_page", "notes"]
# What the page shows of a row (record_id is sent only as part of the key).
SHOWN = ["check_no", "pounds_at_stake", "stake_note", "year", "tna_ref", "ledger_page", "line_on_image", "line_above", "line_below", "origin",
         "heading", "division", "field", "unit", "reading_1", "reading_2"]
LOCK = threading.Lock()


def key(r):
    return "|".join((r["record_id"], r["field"], r["reading_1"], r["reading_2"]))


def read_sheet(path):
    with open(path, encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh)
        return rd.fieldnames, list(rd)


def write_sheet(path, cols, rows):
    if "unsure" not in cols:  # sheets written before the not-sure mark
        cols = list(cols)
        cols.insert(cols.index("which_is_right") + 1, "unsure")
    buf = io.StringIO()
    w = csv.DictWriter(buf, cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    tmp = path.with_suffix(".csv.tmp")
    tmp.write_text(buf.getvalue(), encoding="utf-8")
    os.replace(tmp, path)


def logged_answers():
    """The latest logged answer for each key."""
    out = {}
    if ANSWERS.exists():
        for line in ANSWERS.read_text(encoding="utf-8").splitlines():
            if line.strip():
                a = json.loads(line)
                out[a["key"]] = a
    return out


def restore_from_log(path):
    """Put logged answers back into the sheet where it has lost them or holds an older one."""
    cols, rows = read_sheet(path)
    log, changed = logged_answers(), 0
    for r in rows:
        a = log.get(key(r))
        if a and any((r.get(f) or "") != a.get(f, "") for f in ANSWER_FIELDS):
            for f in ANSWER_FIELDS:
                r[f] = a.get(f, "")
            changed += 1
    if changed:
        write_sheet(path, cols, rows)
    return changed


def image_for(row):
    """The row's page image, only if it lies under the image directory."""
    p = Path(row.get("image_on_spark") or "")
    try:
        p = p.resolve(strict=True)
        p.relative_to(IMAGES.resolve())
    except (OSError, ValueError):
        return None
    return p if p.is_file() else None


class Handler(BaseHTTPRequestHandler):
    sheet = SHEET

    def log_message(self, fmt, *args):
        pass

    def send(self, code, body, ctype="application/json; charset=utf-8", cache=False):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "private, max-age=3600" if cache else "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            return self.send(200, PAGE, "text/html; charset=utf-8")
        if self.path == "/api/rows":
            with LOCK:
                _, rows = read_sheet(self.sheet)
            out = [{**{c: r.get(c, "") for c in SHOWN + ANSWER_FIELDS}, "key": key(r),
                    "has_image": bool(image_for(r))} for r in rows]
            return self.send(200, json.dumps(out))
        if self.path.startswith("/image/"):
            k = self.path[len("/image/"):]
            from urllib.parse import unquote
            k = unquote(k)
            with LOCK:
                _, rows = read_sheet(self.sheet)
            row = next((r for r in rows if key(r) == k), None)
            p = image_for(row) if row else None
            if not p:
                return self.send(404, '{"error": "no image"}')
            ctype = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png"}.get(p.suffix.lower(),
                                                                                            "application/octet-stream")
            return self.send(200, p.read_bytes(), ctype, cache=True)
        self.send(404, '{"error": "not found"}')

    def do_POST(self):
        if self.path != "/api/answer":
            return self.send(404, '{"error": "not found"}')
        try:
            a = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            return self.send(400, '{"error": "not JSON"}')
        which = (a.get("which_is_right") or "").strip()
        fig, notes = (a.get("figure_on_page") or "").strip(), (a.get("notes") or "").strip()
        unsure = "yes" if a.get("unsure") and which else ""
        if which not in CHOICES + [""]:
            return self.send(400, json.dumps({"error": f"which_is_right must be one of {CHOICES} or empty"}))
        if which == "neither" and not fig:
            return self.send(400, '{"error": "give the figure on the page when neither reading is right"}')
        with LOCK:
            cols, rows = read_sheet(self.sheet)
            row = next((r for r in rows if key(r) == a.get("key")), None)
            if not row:
                return self.send(409, '{"error": "row no longer on the sheet; reload"}')
            row.update({"which_is_right": which, "unsure": unsure, "figure_on_page": fig, "notes": notes})
            write_sheet(self.sheet, cols, rows)
            ANSWERS.parent.mkdir(parents=True, exist_ok=True)
            with open(ANSWERS, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"key": key(row), "which_is_right": which, "unsure": unsure,
                                     "figure_on_page": fig, "notes": notes,
                                     "at": datetime.datetime.now().isoformat(timespec="seconds")}) + "\n")
        self.send(200, '{"ok": true}')


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>CUST 4: two readings to check</title>
<style>
:root { --bg:#f7f6f2; --panel:#fff; --ink:#1d1d1b; --muted:#6b6a64; --line:#dcdad2; --accent:#2f5d8a;
        --band: rgba(255, 196, 0, .22); --band-edge: rgba(200, 140, 0, .8); }
* { box-sizing: border-box; }
body { margin:0; font: 14px/1.4 system-ui, sans-serif; color:var(--ink); background:var(--bg); height:100vh;
       display:grid; grid-template-columns: 1fr 420px; grid-template-rows: auto 1fr; }
header { grid-column: 1 / 3; display:flex; gap:16px; align-items:center; padding:8px 14px;
         border-bottom:1px solid var(--line); background:var(--panel); }
header h1 { font-size:15px; margin:0; font-weight:600; }
#progress { color:var(--muted); }
#bar { flex:1; height:6px; background:var(--line); border-radius:3px; overflow:hidden; max-width:300px; }
#bar div { height:100%; background:var(--accent); width:0; }
#viewer { position:relative; overflow:hidden; background:#3a3a38; cursor:grab; }
#viewer.dragging { cursor:grabbing; }
#stage { position:absolute; left:0; top:0; transform-origin:0 0; }
#stage img { display:block; user-select:none; -webkit-user-drag:none; }
/* the line is marked at the viewer's two edges only, so nothing lies across the writing; the marks follow
   zoom and drag and stay in view whatever part of the page is shown */
#band { display:none; }
.mark { position:absolute; width:12px; background:var(--band-edge); border-radius:4px; pointer-events:none;
        z-index:1; display:none; }
#mark-l { left:0; } #mark-r { right:0; }
#tools { position:absolute; right:10px; top:10px; display:flex; gap:6px; flex-wrap:wrap; z-index:2; }
#tools button { background:rgba(255,255,255,.92); }
#noimg { position:absolute; inset:0; display:none; align-items:center; justify-content:center; color:#eee; }
aside { overflow:auto; padding:14px; background:var(--panel); border-left:1px solid var(--line); }
dl { display:grid; grid-template-columns: 96px 1fr; gap:3px 10px; margin:0 0 12px; }
dt { color:var(--muted); } dd { margin:0; }
.where { font-size:12px; color:var(--muted); border-left:3px solid var(--line); padding-left:8px; margin:2px 0; }
.where b { color:var(--ink); font-weight:600; }
.target { border-left-color: var(--band-edge); }
.readings { display:grid; grid-template-columns:1fr 1fr; gap:10px; margin:14px 0; }
.reading { border:2px solid var(--line); border-radius:8px; padding:10px; text-align:center; cursor:pointer;
           background:#fff; }
.reading .n { color:var(--muted); font-size:12px; }
.reading .v { font: 600 22px/1.3 ui-monospace, Menlo, Consolas, monospace; word-break:break-all; }
.reading.on { border-color:var(--accent); background:#eef3f8; }
.choices { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:10px; }
button { font:inherit; border:1px solid var(--line); background:#fff; border-radius:6px; padding:5px 10px;
         cursor:pointer; }
button:hover { border-color:var(--accent); }
button.on { background:var(--accent); color:#fff; border-color:var(--accent); }
kbd { font: 11px ui-monospace, monospace; border:1px solid var(--line); border-radius:3px; padding:0 3px;
      color:var(--muted); background:#faf9f6; }
button.on kbd { color:#fff; background:transparent; border-color:rgba(255,255,255,.5); }
label { display:block; color:var(--muted); margin-top:8px; }
input, textarea { width:100%; font:inherit; padding:5px 7px; border:1px solid var(--line); border-radius:6px; }
textarea { height:58px; resize:vertical; }
.nav { display:flex; gap:6px; margin-top:12px; flex-wrap:wrap; }
#status { min-height:20px; margin-top:8px; color:var(--muted); }
#status.err { color:#a3261b; }
.saved { color:#2c6e3f; }
.help { color:var(--muted); font-size:12px; margin-top:14px; border-top:1px solid var(--line); padding-top:8px; }
.filters { display:flex; gap:10px; align-items:center; color:var(--muted); }
</style></head>
<body>
<header>
  <h1>CUST 4: which reading is on the page?</h1>
  <span id="progress"></span><div id="bar"><div></div></div>
  <span class="filters"><label style="margin:0"><input type="checkbox" id="only-open" style="width:auto"> unanswered only</label>
  <span>Go to check <input id="goto" style="width:70px" inputmode="numeric"></span></span>
</header>
<main id="viewer">
  <div id="stage"><img id="img" alt="ledger page"><div id="band"></div></div><div class="mark" id="mark-l"></div><div class="mark" id="mark-r"></div>
  <div id="tools">
    <button id="z-line" title="Zoom to the line (L)">Line <kbd>L</kbd></button>
    <button id="z-fit" title="Whole page (F)">Page <kbd>F</kbd></button>
    <button id="z-in">+</button><button id="z-out">&minus;</button>
    <button id="t-band" title="Show or hide the band (H)">Band <kbd>H</kbd></button>
  </div>
  <div id="noimg">No page image for this row on this machine.</div>
</main>
<aside>
  <div id="row"></div>
  <div class="readings">
    <div class="reading" data-a="1"><div class="n">Reading 1 <kbd>1</kbd></div><div class="v" id="r1"></div></div>
    <div class="reading" data-a="2"><div class="n">Reading 2 <kbd>2</kbd></div><div class="v" id="r2"></div></div>
  </div>
  <div class="choices">
    <button data-a="neither">Neither <kbd>N</kbd></button>
    <button data-a="both">Both (same figure) <kbd>B</kbd></button>
    <button data-a="illegible">Illegible <kbd>I</kbd></button>
    <button data-a="not found">Line not found <kbd>X</kbd></button>
    <button data-a="">Clear</button>
  </div>
  <div class="choices">
    <button id="unsure" title="Both readings look possible; your choice is the more plausible">Not sure <kbd>S</kbd></button>
    <span style="color:var(--muted); font-size:12px; align-self:center">set before choosing, or after: it is saved with the answer</span>
  </div>
  <label for="fig">Figure on the page (needed for "neither")</label>
  <input id="fig" autocomplete="off">
  <label for="notes">Notes</label>
  <textarea id="notes"></textarea>
  <div class="nav">
    <button id="prev">&larr; Previous</button><button id="next">Next &rarr;</button>
    <button id="next-open">Next unanswered <kbd>U</kbd></button>
  </div>
  <div id="status"></div>
  <div class="help">The orange bars at the two edges of the image pane mark roughly where the line falls, from its place in the list of lines read
  on this image; use the lines above and below to find it. Scroll to zoom, drag to move; the zoom and
  the columns in view are kept for the next row.
  Choosing 1, 2, both, illegible or not found saves and moves on; for "neither", type the figure and press
  Enter (a figure that matches one of the readings, also as a fraction written as a decimal, 1 1/4 as 1.25,
  is saved as that reading); a figure or note typed and not
  yet saved is saved when you move to another row. Where both readings look possible, choose the more plausible and mark it Not sure (S): it still
  counts, and the report also gives the result without such answers. Arrow keys move between rows. Answers are saved to the sheet at once.</div>
</aside>
<script>
let rows = [], i = 0, view = {s: 1, x: 0, y: 0}, band = true;
// zoom kept from row to row: a multiple of the page-width fit, and the horizontal place as a share of the width
let keep = {z: 1, fx: 0};
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));

async function load() {
  const wanted = location.hash.slice(1);  // read before show() rewrites it
  rows = await (await fetch("/api/rows")).json();
  const asked = wanted ? rows.findIndex(r => String(r.check_no) === wanted) : -1;
  const first = rows.findIndex(r => !r.which_is_right);
  show(asked >= 0 ? asked : first < 0 ? 0 : first);
}
function progress() {
  const done = rows.filter(r => r.which_is_right).length;
  $("progress").textContent = `${done} of ${rows.length} answered`;
  $("bar").firstElementChild.style.width = (100 * done / Math.max(rows.length, 1)) + "%";
}
function lineFrac(r) {
  const m = /(\d+)\s+of\s+(\d+)/.exec(r.line_on_image || "");
  if (!m) return null;
  const k = +m[1], n = +m[2];
  // lines read sit between the page's heading and its foot; a rough place, not a measurement
  return {top: 0.10 + 0.84 * (k - 1) / n, h: Math.max(0.84 / n, 0.012)};
}
function show(k) {
  if (!rows.length) { $("row").textContent = "The sheet is empty."; return; }
  i = Math.max(0, Math.min(rows.length - 1, k));
  const r = rows[i];
  $("row").innerHTML = `<dl>
    <dt>Check</dt><dd><b>${esc(r.check_no)}</b> of ${rows.length}</dd>
    <dt>Ledger</dt><dd>${esc(r.tna_ref)}, page ${esc(r.ledger_page)} (${esc(r.year)})</dd>
    <dt>Origin</dt><dd>${esc(r.origin)}</dd>
    <dt>Heading</dt><dd>${esc(r.heading)}</dd>
    <dt>Column</dt><dd><b>${esc(r.division)}</b>, ${r.field === "value" ? "value (£ s d)" : "quantity"}${r.unit ? " &middot; " + esc(r.unit) : ""}</dd>
    <dt>On image</dt><dd>line ${esc(r.line_on_image || "?")}</dd>
    <dt>At stake</dt><dd>${r.pounds_at_stake ? "about £" + Math.round(+r.pounds_at_stake).toLocaleString() : (r.stake_note || "not weighed (no value on the line)")}</dd></dl>
    <div class="where">above: ${esc(r.line_above) || "&mdash;"}</div>
    <div class="where target"><b>this line: ${esc(r.origin)}${r.heading ? ": " + esc(r.heading) : ""}</b></div>
    <div class="where">below: ${esc(r.line_below) || "&mdash;"}</div>`;
  $("r1").textContent = r.reading_1; $("r2").textContent = r.reading_2;
  $("fig").value = r.figure_on_page || ""; $("notes").value = r.notes || "";
  dirty = false;
  mark(r.which_is_right); $("unsure").classList.toggle("on", !!r.unsure);
  $("status").textContent = r.which_is_right ? "Answered: " + r.which_is_right : ""; $("status").className = "";
  progress();
  const img = $("img");
  if (r.has_image) {
    $("noimg").style.display = "none"; img.style.display = "";
    img.onload = () => { placeBand(); zoomLine(); };
    img.src = "/image/" + encodeURIComponent(r.key);
  } else { img.removeAttribute("src"); img.style.display = "none"; lineMark = null; placeMarks();
           $("noimg").style.display = "flex"; }
  history.replaceState(null, "", "#" + r.check_no);
}
function mark(a) {
  document.querySelectorAll("[data-a]").forEach(el => el.classList.toggle("on", !!a && el.dataset.a === a));
}
function placeBand() {
  const f = lineFrac(rows[i]), b = $("band"), h = $("img").naturalHeight;
  lineMark = (f && band && $("img").style.display !== "none") ? {top: f.top * h, h: f.h * h} : null;
  placeMarks();
}
let lineMark = null;
function placeMarks() {
  for (const id of ["mark-l", "mark-r"]) {
    const m = $(id);
    if (!lineMark) { m.style.display = "none"; continue; }
    m.style.display = "block"; m.style.top = (view.y + lineMark.top * view.s) + "px";
    m.style.height = Math.max(6, lineMark.h * view.s) + "px";
  }
}
function apply() { $("stage").style.transform = `translate(${view.x}px,${view.y}px) scale(${view.s})`; placeMarks(); }
function fit() {
  const v = $("viewer").getBoundingClientRect(), img = $("img");
  if (!img.naturalWidth) return;
  view.s = Math.min(v.width / img.naturalWidth, v.height / img.naturalHeight);
  view.x = (v.width - img.naturalWidth * view.s) / 2; view.y = (v.height - img.naturalHeight * view.s) / 2; apply();
}
function zoomLine() {
  const v = $("viewer").getBoundingClientRect(), img = $("img"), f = lineFrac(rows[i]);
  if (!img.naturalWidth) return;
  if (!f) return fit();
  view.s = v.width / img.naturalWidth * keep.z;  // page width fills the pane, times the zoom kept
  view.x = Math.min(0, keep.fx * img.naturalWidth * view.s);
  view.y = v.height / 2 - (f.top + f.h / 2) * img.naturalHeight * view.s; apply();
}
function remember() {
  const v = $("viewer").getBoundingClientRect(), img = $("img");
  if (!img.naturalWidth) return;
  keep.z = Math.max(1, view.s / (v.width / img.naturalWidth));
  keep.fx = keep.z > 1 ? view.x / (img.naturalWidth * view.s) : 0;
}
function zoomAt(factor, cx, cy) {
  view.x = cx - (cx - view.x) * factor; view.y = cy - (cy - view.y) * factor; view.s *= factor; apply(); remember();
}
async function answer(a) {
  const r = rows[i], fig = $("fig").value.trim(), notes = $("notes").value.trim();
  const unsure = $("unsure").classList.contains("on") && a !== "";
  if (a === "neither" && !fig) { mark("neither"); $("fig").focus();
    $("status").textContent = "Type the figure on the page, then press Enter."; $("status").className = ""; return false; }
  const res = await fetch("/api/answer", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({key: r.key, which_is_right: a, unsure, figure_on_page: fig, notes})});
  const out = await res.json();
  if (!res.ok) { $("status").textContent = out.error || "Not saved."; $("status").className = "err"; return false; }
  Object.assign(r, {which_is_right: a, unsure: unsure ? "yes" : "", figure_on_page: fig, notes}); mark(a); progress();
  dirty = false;
  $("unsure").classList.toggle("on", unsure);
  $("status").innerHTML = '<span class="saved">Saved' + (unsure ? " (not sure)" : "") + '.</span>';
  return true;
}
// A figure or note typed but not yet saved. Leaving the row saves it: with the answer already given, or, for a
// figure on a row not yet answered, as the reading it matches (else "neither").
let dirty = false;
const norm = s => String(s || "").replace(/[\s,]/g, "");
// A figure as a number where it is a whole number, a decimal or a fraction (1 1/4, 1.25); null for compound
// figures (2.14.3) and anything else, which are matched as written.
function asNumber(s) {
  const t = String(s || "").replace(/,/g, "").trim().replace(/\s+/g, " ");
  let m;
  if ((m = /^(\d+) (\d+)\/(\d+)$/.exec(t)) && +m[3]) return +m[1] + m[2] / m[3];
  if ((m = /^(\d+)\/(\d+)$/.exec(t)) && +m[2]) return m[1] / m[2];
  if (/^\d+(\.\d+)?$/.test(t)) return parseFloat(t);
  return null;
}
function sameFigure(a, b) {
  if (norm(a) === norm(b)) return true;
  const x = asNumber(a), y = asNumber(b);
  // a fraction written as a decimal to two places (5/12 as .42) is the same figure
  return x !== null && y !== null && Math.abs(x - y) < 0.006;
}
function choiceFor(fig) {
  const r = rows[i];
  return sameFigure(fig, r.reading_1) ? "1" : sameFigure(fig, r.reading_2) ? "2" : "neither";
}
async function keepTyped() {
  if (!dirty) return true;
  const r = rows[i], fig = $("fig").value.trim();
  const ok = await answer(r.which_is_right || (fig ? choiceFor(fig) : ""));
  if (!ok) { $("status").textContent = "Not saved: " + $("status").textContent; $("status").className = "err"; }
  return ok;
}
async function go(j) { if (j >= 0 && await keepTyped()) show(j); }
["fig", "notes"].forEach(id => $(id).addEventListener("input", () => { dirty = true;
  $("status").textContent = "Not saved yet: press Enter in the figure box or choose an answer (moving on also saves it).";
  $("status").className = ""; }));
window.addEventListener("beforeunload", e => { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
function nextOpen(from) {
  for (let k = 1; k <= rows.length; k++) { const j = (from + k) % rows.length; if (!rows[j].which_is_right) return j; }
  return -1;
}
function step(d) {
  if ($("only-open").checked) go(d > 0 ? nextOpen(i) : prevOpen(i));
  else go(Math.max(0, Math.min(rows.length - 1, i + d)));
}
function prevOpen(from) {
  for (let k = 1; k <= rows.length; k++) { const j = (from - k + rows.length) % rows.length; if (!rows[j].which_is_right) return j; }
  return -1;
}
async function answerAndMove(a) {
  if (await answer(a)) { const j = nextOpen(i); if (j >= 0) setTimeout(() => show(j), 250);
    else $("status").innerHTML = '<span class="saved">Saved. Every row is answered.</span>'; }
}
document.querySelectorAll("[data-a]").forEach(el => el.addEventListener("click", () => answerAndMove(el.dataset.a)));
$("unsure").onclick = async () => {
  $("unsure").classList.toggle("on");
  const r = rows[i];
  if (r.which_is_right) await answer(r.which_is_right);  // already answered: save the mark with it, stay here
};
$("prev").onclick = () => step(-1); $("next").onclick = () => step(1);
$("next-open").onclick = () => go(nextOpen(i));
$("z-fit").onclick = () => { fit(); keep = {z: 1, fx: 0}; }; $("z-line").onclick = zoomLine;
$("t-band").onclick = () => { band = !band; placeBand(); };
const centre = () => { const v = $("viewer").getBoundingClientRect(); return [v.width / 2, v.height / 2]; };
$("z-in").onclick = () => zoomAt(1.25, ...centre()); $("z-out").onclick = () => zoomAt(0.8, ...centre());
$("viewer").addEventListener("wheel", e => { e.preventDefault(); const v = $("viewer").getBoundingClientRect();
  zoomAt(e.deltaY < 0 ? 1.15 : 1 / 1.15, e.clientX - v.left, e.clientY - v.top); }, {passive: false});
let drag = null;
$("viewer").addEventListener("pointerdown", e => { if (e.target.closest("#tools")) return;
  drag = [e.clientX - view.x, e.clientY - view.y]; $("viewer").classList.add("dragging"); });
window.addEventListener("pointermove", e => { if (drag) { view.x = e.clientX - drag[0]; view.y = e.clientY - drag[1]; apply(); } });
window.addEventListener("pointerup", () => { if (drag) remember(); drag = null; $("viewer").classList.remove("dragging"); });
$("goto").addEventListener("keydown", e => { if (e.key === "Enter") {
  const j = rows.findIndex(r => String(r.check_no) === e.target.value.trim()); if (j >= 0) { go(j); e.target.blur(); } } });
$("fig").addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault();
  const fig = $("fig").value.trim(); answerAndMove(fig ? choiceFor(fig) : "neither"); } });
document.addEventListener("keydown", e => {
  if (e.target.matches("input, textarea")) { if (e.key === "Escape") e.target.blur(); return; }
  const map = {"1": "1", "2": "2", n: "neither", b: "both", i: "illegible", x: "not found"};
  const k = e.key.toLowerCase();
  if (map[k] !== undefined) { e.preventDefault(); answerAndMove(map[k]); }
  else if (e.key === "ArrowRight") step(1); else if (e.key === "ArrowLeft") step(-1);
  else if (k === "u") $("next-open").click(); else if (k === "s") $("unsure").click(); else if (k === "l") zoomLine(); else if (k === "f") fit();
  else if (k === "h") $("t-band").click();
});
window.addEventListener("resize", zoomLine);
load();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sheet", type=Path, default=SHEET)
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    if not args.sheet.is_file():
        raise SystemExit(f"{args.sheet}: no such sheet")
    Handler.sheet = args.sheet
    restored = restore_from_log(args.sheet)
    _, rows = read_sheet(args.sheet)
    done = sum(1 for r in rows if (r.get("which_is_right") or "").strip())
    print(f"{args.sheet.name}: {len(rows)} rows, {done} answered" + (f" ({restored} restored from the log)" if restored else ""), flush=True)
    print(f"answers log: {ANSWERS}", flush=True)
    print(f"open http://localhost:{args.port} (through: ssh -L {args.port}:localhost:{args.port} spark)", flush=True)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
