#!/usr/bin/env python3
"""Send sections to Qwen4 on spark (~/spark-qwen4, llama.cpp behind a memory watchdog) and append raw answers. Standard library only.

    python3 run_local.py --prompt P.md --sections S.jsonl --out raw.jsonl [--workers 1] [--limit N] [--ids FILE]

Run it on spark. Resumable: a section already answered in --out is skipped; errors are kept as records and tried again next time.
The watchdog may stop the server when memory is short or Pagefind is indexing. The runner never overrides it: it waits and asks
systemd to start the service again, which the watchdog allows or refuses by its own rules, and gives up after --patience hours.
"""
import argparse, json, subprocess, sys, threading, time, urllib.error, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ap = argparse.ArgumentParser()
for k, d in (("--prompt", None), ("--sections", None), ("--out", None), ("--port", 18435), ("--workers", 1), ("--patience", 6.0),
             ("--key-file", str(Path.home() / "spark-qwen4" / "key")), ("--limit", 0),
             ("--ids", ""), ("--effort", "off"), ("--max-tokens", 5000)):
    ap.add_argument(k, default=d, type=type(d) if d is not None else str, required=d is None)
a = ap.parse_args()
KEY = Path(a.key_file).read_text().strip()
prompt = open(a.prompt, encoding="utf-8").read()
secs = [json.loads(l) for l in open(a.sections, encoding="utf-8")]
if a.ids:
    ids = set(open(a.ids).read().split()); secs = [s for s in secs if s["section_id"] in ids]
done = set()
try:
    for l in open(a.out, encoding="utf-8"):
        r = json.loads(l)
        if not r.get("error"):
            done.add(r["section_id"])
except FileNotFoundError:
    pass
todo = [s for s in secs if s["section_id"] not in done]
todo = todo[:a.limit] if a.limit else todo
print(f"{len(secs)} sections, {len(done)} answered, {len(todo)} to send", flush=True)
lock, starting, t0, tally = threading.Lock(), threading.Lock(), time.time(), {"ok": 0, "err": 0, "out": 0}


def up():
    try:
        return urllib.request.urlopen(f"http://127.0.0.1:{a.port}/health", timeout=5).status == 200
    except (OSError, urllib.error.URLError):
        return False


def ready():
    """Wait for the server, starting the service when the watchdog permits."""
    end = time.time() + a.patience * 3600
    with starting:
        while not up():
            if time.time() > end:
                sys.exit("server not available; run again later to go on")
            state = subprocess.run(["systemctl", "--user", "is-active", "spark-qwen4"], capture_output=True, text=True).stdout.strip()
            if state not in ("active", "activating"):
                subprocess.run(["systemctl", "--user", "reset-failed", "spark-qwen4"], capture_output=True)
                subprocess.run(["systemctl", "--user", "start", "spark-qwen4"])
                time.sleep(20)
                if not up() and subprocess.run(["systemctl", "--user", "is-active", "-q", "spark-qwen4"]).returncode:
                    print(time.strftime("%H:%M"), "watchdog refused the start; trying again in 5 min", flush=True); time.sleep(280)
            time.sleep(5)


def ask(s):
    ready()
    intro = s.get("intro") or f"Review of the year {s['review_year']}, printed {s['issue_date']}."
    msg = f"{intro}\n\n{s['text']}"
    body = {"messages": [{"role": "system", "content": prompt}, {"role": "user", "content": msg}], "temperature": 0.2, "top_p": 0.8,
            "max_tokens": a.max_tokens, "cache_prompt": True, "response_format": {"type": "json_object"},
            "chat_template_kwargs": {"enable_thinking": a.effort != "off", "reasoning_effort": a.effort}}
    rec = {"section_id": s["section_id"]}
    try:
        q = urllib.request.Request(f"http://127.0.0.1:{a.port}/v1/chat/completions", json.dumps(body).encode(),
                                   {"Content-Type": "application/json", "Authorization": "Bearer " + KEY})
        r = json.load(urllib.request.urlopen(q, timeout=1500)); c = r["choices"][0]
        rec.update(content=c["message"]["content"], finish=c["finish_reason"], usage=r.get("usage"))
        if c["finish_reason"] != "stop":
            rec["error"] = "cut off at " + c["finish_reason"]
    except Exception as e:
        rec["error"] = f"{type(e).__name__}: {e}"[:300]
    with lock:
        out.write(json.dumps(rec, ensure_ascii=False) + "\n"); out.flush()
        tally["err" if rec.get("error") else "ok"] += 1
        tally["out"] += (rec.get("usage") or {}).get("completion_tokens", 0)
        n = tally["ok"] + tally["err"]
        if n % 20 == 0 or n == len(todo):
            el = time.time() - t0
            print(f"{n}/{len(todo)} errors {tally['err']} {el:.0f}s, {tally['out'] / el:.0f} tokens/s, left {el / n * (len(todo) - n) / 60:.0f} min", flush=True)


with open(a.out, "a", encoding="utf-8") as out, ThreadPoolExecutor(a.workers) as ex:
    list(ex.map(ask, todo))
