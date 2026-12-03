#!/usr/bin/env python3
"""4-way consensus over the whole transcript. Flags every reference word that the
other three engines do not corroborate."""
import json, re, difflib
from collections import Counter

FILL={"uh","um","mm","mhm","hmm","ah","er","eh","yeah","you","know","like","i","mean","so","and","the","a"}
UNITS={"zero":0,"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,
 "ten":10,"eleven":11,"twelve":12,"thirteen":13,"fourteen":14,"fifteen":15,"sixteen":16,
 "seventeen":17,"eighteen":18,"nineteen":19,"twenty":20,"thirty":30,"forty":40,"fifty":50,
 "sixty":60,"seventy":70,"eighty":80,"ninety":90,"hundred":100,"thousand":1000,"million":10**6}
def norm(w):
    w=re.sub(r"[^\w']","",w.lower()).strip("'")
    return UNITS.get(w) and str(UNITS[w]) or w

def load_ct2(p):
    d=json.load(open(p))
    return [{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"]),"p":w.get("probability",1.0)}
            for s in d["segments"] for w in (s.get("words") or []) if norm(w["word"])]

ref=[]
for b in json.load(open("merged.json")):
    for w in b["words"]:
        if norm(w["word"]):
            ref.append({"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"]),
                        "p":w.get("prob",1.0),"spk":b["speaker"]})

others={
 "large-v2": load_ct2("v_large-v2/full.json"),
 "medium.en": load_ct2("v_medium_en/full.json"),
 "parakeet": [{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"]),"p":1.0}
              for w in json.load(open("parakeet_words.json")) if norm(w["word"])],
}

# align each engine to ref; alt[i][engine] = list of that engine's tokens matched to ref word i
alt=[{} for _ in ref]
A=[w["n"] for w in ref]
for name,ws in others.items():
    Bn=[w["n"] for w in ws]
    sm=difflib.SequenceMatcher(a=A,b=Bn,autojunk=False)
    for tag,i1,i2,j1,j2 in sm.get_opcodes():
        if tag=="equal":
            for k in range(i2-i1): alt[i1+k][name]=[ws[j1+k]["raw"]]
        else:
            chunk=[ws[j]["raw"] for j in range(j1,j2)]
            for i in range(i1,i2):
                alt[i][name]=chunk if (i2-i1)==1 else (chunk if i==i1 else [])
    print(f"  aligned {name}: {sum(1 for t,i1,i2,_,_ in sm.get_opcodes() if t=='equal' for _ in range(i2-i1))}/{len(ref)} equal")

flags=[]
for i,w in enumerate(ref):
    votes=[]
    for name in others:
        got=alt[i].get(name)
        votes.append(norm(" ".join(got)) if got else "")
    agree=sum(1 for v in votes if v==w["n"])
    if agree>=2: continue                 # corroborated by majority
    if w["n"] in FILL and all(v in FILL or v=="" for v in votes): continue
    flags.append({"i":i,"t":w["t"],"ref":w["raw"],"p":w["p"],"spk":w["spk"],
                  "alts":{n:" ".join(alt[i].get(n) or []) for n in others},"agree":agree})
json.dump(flags,open("consensus_flags.json","w"),indent=1)
c=Counter(f["agree"] for f in flags)
print(f"\nref words: {len(ref)}")
print(f"flagged  : {len(flags)}  (0 engines agree: {c[0]}, only 1 agrees: {c[1]})")
