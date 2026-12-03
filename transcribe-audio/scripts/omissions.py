#!/usr/bin/env python3
"""MIRROR of consensus.py: find text the other engines have that the REFERENCE LACKS.
Plus a speech-coverage audit. Includes controls."""
import json, re, difflib, sys
from collections import defaultdict

def norm(w): return re.sub(r"[^\w']","",w.lower()).strip("'")
FILL={"uh","um","mm","mhm","hmm","ah","er","eh","yeah","okay","ok","right","so","and","the","a","you","know","i","mean","like","well","but","oh"}

def load_ct2(p):
    d=json.load(open(p))
    return [{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
            for s in d["segments"] for w in (s.get("words") or []) if norm(w["word"])]

REF_SRC = sys.argv[1] if len(sys.argv)>1 else "merged.json"
ref=[{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
     for b in json.load(open(REF_SRC)) for w in b["words"] if norm(w["word"])]
others={"large-v2":load_ct2("v_large-v2/full.json"),
        "medium.en":load_ct2("v_medium_en/full.json"),
        "parakeet":[{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
                    for w in json.load(open("parakeet_words.json")) if norm(w["word"])]}

# collect spans present in an engine but ABSENT from reference
cand=[]
A=[w["n"] for w in ref]
for name,ws in others.items():
    Bn=[w["n"] for w in ws]
    sm=difflib.SequenceMatcher(a=A,b=Bn,autojunk=False)
    for tag,i1,i2,j1,j2 in sm.get_opcodes():
        if tag not in ("insert","replace"): continue
        extra=[ws[j] for j in range(j1,j2)]
        if tag=="replace" and (i2-i1)>=(j2-j1): continue   # substitution, not omission
        if tag=="replace": extra=extra[(i2-i1):]           # surplus beyond the swap
        content=[w for w in extra if w["n"] not in FILL]
        if len(content)<2: continue
        cand.append({"eng":name,"t0":extra[0]["t"],"t1":extra[-1]["t"],
                     "text":" ".join(w["raw"] for w in extra),
                     "ncontent":len(content)})
# cluster by time: an omission is real if >=2 engines report content at the same place
cand.sort(key=lambda c:c["t0"])
groups=[]
for c in cand:
    for g in groups:
        if c["t0"] <= g["t1"]+2.0 and c["t1"] >= g["t0"]-2.0:
            g["items"].append(c); g["t0"]=min(g["t0"],c["t0"]); g["t1"]=max(g["t1"],c["t1"]); break
    else:
        groups.append({"t0":c["t0"],"t1":c["t1"],"items":[c]})
conf=[g for g in groups if len({i["eng"] for i in g["items"]})>=2]
print(f"candidate omission spans: {len(groups)}   corroborated by >=2 engines: {len(conf)}")

# speech-coverage: pyannote speech with no reference words
turns=json.load(open("diarization.json"))
gaps=[]
for t in turns:
    if t["end"]-t["start"] < 1.0: continue
    if not any(t["start"]-0.3 <= w["t"] <= t["end"]+0.3 for w in ref):
        gaps.append(t)
print(f"pyannote speech turns >=1.0s with NO reference word: {len(gaps)}")
json.dump({"omissions":conf,"gaps":gaps}, open("omission_report.json","w"), indent=1)
def ts(s): return f"{int(s//60):02d}:{s%60:05.2f}"
for g in sorted(conf,key=lambda x:-max(i["ncontent"] for i in x["items"]))[:14]:
    best=max(g["items"],key=lambda i:i["ncontent"])
    engs=",".join(sorted({i["eng"] for i in g["items"]}))
    print(f"  [{ts(g['t0'])}] {engs:28s} {best['text'][:120]!r}")
for g in gaps[:10]:
    print(f"  GAP [{ts(g['start'])}-{ts(g['end'])}] {g['end']-g['start']:.1f}s {g['speaker']}")
