#!/usr/bin/env python3
"""Send sections to a model on OpenRouter and append raw answers, with a hard spending cap. Standard library only.

    python3 run_openrouter.py --key-file F --model qwen/qwen4-35b-a3b --prompt P.md --sections S.jsonl --out raw.jsonl --max-usd 2 [--ids FILE]

Only for text already published in the ocr_N repositories: never the ProQuest papers. Same answer format as run_local.py, and resumable:
answered sections are skipped, errors are tried again. The cap counts what earlier runs in --out cost. The key is never printed.
"""
import argparse, json, re, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ap = argparse.ArgumentParser()
for k in ("--key-file", "--model", "--prompt", "--sections", "--out"):
    ap.add_argument(k, required=True)
ap.add_argument("--ids", default=""); ap.add_argument("--workers", type=int, default=8); ap.add_argument("--max-usd", type=float, required=True)
ap.add_argument("--max-tokens", type=int, default=5000); ap.add_argument("--reasoning", default="off", help="off, low, medium or high")
a = ap.parse_args()
KEY = re.search(r"sk-or-[\w-]+", Path(a.key_file).read_text()).group(0)
prompt = Path(a.prompt).read_text(encoding="utf-8")
secs = [json.loads(l) for l in open(a.sections, encoding="utf-8")]
if a.ids:
    ids = set(open(a.ids).read().split()); secs = [s for s in secs if s["section_id"] in ids]
done, spent = set(), 0.0
if Path(a.out).exists():
    for r in map(json.loads, open(a.out, encoding="utf-8")):
        spent += (r.get("usage") or {}).get("cost") or 0
        if not r.get("error"):
            done.add(r["section_id"])
todo = [s for s in secs if s["section_id"] not in done]
print(f"{len(secs)} sections, {len(done)} answered, {len(todo)} to send, ${spent:.4f} spent before", flush=True)
lock, t0, n = threading.Lock(), time.time(), {"ok": 0, "err": 0}


def ask(s):
    global spent
    if spent >= a.max_usd:
        return
    intro = s.get("intro") or f"Review of the year {s['review_year']}, printed {s['issue_date']}."
    body = {"model": a.model, "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": f"{intro}\n\n{s['text']}"}],
            "temperature": 0.2, "max_tokens": a.max_tokens, "response_format": {"type": "json_object"}, "usage": {"include": True},
            "reasoning": {"enabled": False} if a.reasoning == "off" else {"effort": a.reasoning}}
    rec = {"section_id": s["section_id"], "model": a.model}
    for wait in (3, 12, 40, 0):
        try:
            q = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", json.dumps(body).encode(),
                                       {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
            r = json.load(urllib.request.urlopen(q, timeout=240)); c = r["choices"][0]
            rec.pop("error", None)
            rec.update(content=c["message"]["content"], finish=c.get("finish_reason"), usage=r.get("usage"), provider=r.get("provider"))
            if c.get("finish_reason") != "stop":
                rec["error"] = f"cut off at {c.get('finish_reason')}"
            break
        except urllib.error.HTTPError as e:
            rec["error"] = f"HTTP {e.code}: {e.read()[:200].decode(errors='replace')}".replace(KEY, "<key>")
            if e.code not in (408, 429, 500, 502, 503, 504):
                break
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"[:200].replace(KEY, "<key>")
        time.sleep(wait)
    with lock:
        spent += (rec.get("usage") or {}).get("cost") or 0
        out.write(json.dumps(rec, ensure_ascii=False) + "\n"); out.flush()
        n["err" if rec.get("error") else "ok"] += 1; k = sum(n.values())
        if k % 200 == 0 or k == len(todo):
            print(f"{k}/{len(todo)}, errors {n['err']}, ${spent:.4f}, {time.time() - t0:.0f} s", flush=True)


with open(a.out, "a", encoding="utf-8") as out, ThreadPoolExecutor(a.workers) as ex:
    list(ex.map(ask, todo))
print(f"done: {n}, ${spent:.4f} spent" + (" (CAP REACHED)" if spent >= a.max_usd else ""))
