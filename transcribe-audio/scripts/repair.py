#!/usr/bin/env python3
"""Repair hallucinated spans in merged.json that a 3-engine re-decode of the SOURCE AUDIO has
confirmed. Appends to corrections.json. Fill R from the consensus pass: each entry is
(window_lo_s, window_hi_s, "tokens to match", "replacement tokens or empty", why). The window
keeps a common phrase from matching elsewhere. Example from a real run:
(1180, 1192, "It was a long time It was a long time It was a long time It was a long time", "for me",
 "repetition hallucination; 3/3 engines read 'That was a 12-year project for me.'")
"""
import json, re
B = json.load(open("merged.json")); L = json.load(open("corrections.json"))
def norm(s): return re.sub(r"[^\w']", "", s).lower()

R = [
    # (lo, hi, "heard tokens", "replacement or ''", "why; which engines agreed"),
]
for lo, hi, src, dst, why in R:
    pat = [norm(x) for x in src.split()]; dstw = dst.split(); hit = False
    for b in B:
        ws = b["words"]
        for i in range(len(ws) - len(pat) + 1):
            if not (lo <= ws[i]["start"] <= hi): continue
            if [norm(w["word"]) for w in ws[i:i+len(pat)]] != pat: continue
            span = ws[i:i+len(pat)]
            lead = " " if span[0]["word"].startswith(" ") else ""
            new = [{"start": span[0]["start"], "end": span[-1]["end"], "word": (lead if k == 0 else " ") + t,
                    "prob": min(w.get("prob", 1) for w in span), "speaker": span[0].get("speaker")}
                   for k, t in enumerate(dstw)]
            ws[i:i+len(pat)] = new
            L.append({"t": span[0]["start"], "old": src, "new": dst or "(removed)", "why": why})
            print(f"  FIXED [{int(span[0]['start']//60):02d}:{span[0]['start']%60:05.2f}] {src[:52]!r} -> {dst or '(removed)'!r}")
            hit = True; break
        if hit: break
    if not hit: print(f"  ** NOT FOUND: {src[:60]!r}")
L.sort(key=lambda x: x["t"])
json.dump(B, open("merged.json", "w"), indent=1); json.dump(L, open("corrections.json", "w"), indent=1)
print(f"total corrections logged: {len(L)}")
