"""Read the Chandra OCR of the 1889-90 Lloyd's Register (HTML tables inside markdown, one file per run of 100
pages) into one row of cells per table row, in book order."""
import glob, re, html, json, collections
def tables(s):
    for m in re.finditer(r"<table.*?</table>", s, re.S):
        t = m.group(0); head = " ".join(re.sub(r"<[^>]+>", " ", h) for h in re.findall(r"<thead>.*?</thead>", t, re.S))
        body = re.sub(r"<thead>.*?</thead>", "", t, flags=re.S)
        rows = [[html.unescape(re.sub(r"<br\s*/?>", " | ", c)).strip() for c in re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", r, re.S)]
                for r in re.findall(r"<tr[^>]*>(.*?)</tr>", body, re.S)]
        yield m.start(), head, rows
if __name__ == "__main__":
    out = []; W = collections.Counter(); nt = 0
    for f in sorted(glob.glob("p*/HECROS1890/HECROS1890.md")):
        s = open(f, encoding="utf-8").read(); chunk = f.split("/")[0]
        for pos, head, rows in tables(s):
            pre = s[max(0, pos - 300):pos].upper()
            sec = "sail" if re.search(r"SAILING|VOILES", pre) else "steam" if re.search(r"STEAM|VAPEUR", pre) else "?"
            nt += 1
            for r in rows:
                W[(sec, len(r))] += 1; out.append({"chunk": chunk, "table": nt, "sec": sec, "cells": r})
    json.dump(out, open("chandra_rows.json", "w", encoding="utf-8"), ensure_ascii=False)
    print(nt, "tables", len(out), "rows"); print(sorted(W.items(), key=lambda x: -x[1])[:25])
