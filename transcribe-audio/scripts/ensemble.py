#!/usr/bin/env python3
"""Align Whisper vs Parakeet word streams; flag disagreements for verification."""
import json, re, difflib

FILLER = {"uh","um","mm","mhm","hmm","ah","er","eh","uhhuh","mmhmm","yeah" }
def norm(w):
    w = re.sub(r"[^\w']", "", w.lower())
    return w

def load(path, key="word"):
    out=[]
    for w in json.load(open(path)):
        n = norm(w[key])
        if n: out.append({"t":w["start"], "raw":w[key].strip(), "n":n})
    return out

wh = [{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
      for b in json.load(open("merged.json")) for w in b["words"] if norm(w["word"])]
# speaker per whisper word
spk={}
for b in json.load(open("merged.json")):
    for w in b["words"]:
        spk[round(w["start"],3)] = b["speaker"]
pk = load("parakeet_words.json")

A=[w["n"] for w in wh]; B=[w["n"] for w in pk]
sm = difflib.SequenceMatcher(a=A, b=B, autojunk=False)
ops = sm.get_opcodes()
agree = sum(i2-i1 for tag,i1,i2,_,_ in ops if tag=="equal")
print(f"whisper {len(A)} words | parakeet {len(B)} words | aligned-equal {agree} "
      f"({agree/len(A)*100:.1f}% of whisper)")

NAMES=json.load(open("speakers.json"))
def ts(s): return f"{int(s//3600):02d}:{int(s%3600//60):02d}:{int(s%60):02d}"

flags=[]
for tag,i1,i2,j1,j2 in ops:
    if tag=="equal": continue
    a=[wh[i]["raw"] for i in range(i1,i2)]
    b=[pk[j]["raw"] for j in range(j1,j2)]
    an=[wh[i]["n"] for i in range(i1,i2)]; bn=[pk[j]["n"] for j in range(j1,j2)]
    # ignore pure filler/disfluency differences
    if all(x in FILLER for x in an) and all(x in FILLER for x in bn): continue
    if not a and all(x in FILLER for x in bn): continue
    if not b and all(x in FILLER for x in an): continue
    t = wh[i1]["t"] if i1 < len(wh) else (pk[j1]["t"] if j1 < len(pk) else 0)
    # context from whisper
    lo=max(0,i1-7); hi=min(len(wh),i2+7)
    ctx=" ".join(wh[i]["raw"] for i in range(lo,hi))
    # severity: proper nouns / digits are what hurt in print
    blob=" ".join(a+b)
    sev = 3 if re.search(r"\d", blob) else (2 if re.search(r"\b[A-Z][a-z]{2,}", " ".join(a+b)) else 1)
    flags.append({"t":t,"ts":ts(t),"speaker":NAMES.get(spk.get(round(t,3),""),"?"),
                  "whisper":" ".join(a),"parakeet":" ".join(b),"sev":sev,"ctx":ctx})

flags.sort(key=lambda f:(-f["sev"], f["t"]))
json.dump(flags, open("disagreements.json","w"), indent=1)
from collections import Counter
c=Counter(f["sev"] for f in flags)
print(f"disagreements: {len(flags)}  (numeric {c[3]}, proper-noun {c[2]}, other {c[1]})")
