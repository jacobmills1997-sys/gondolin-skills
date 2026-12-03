#!/usr/bin/env python3
"""Single-word / meaning-changing disagreement scan. The omission detector required
>=2 content words, so this class was excluded by construction."""
import json,re,difflib,sys
def norm(w): return re.sub(r"[^\w']","",w.lower()).strip("'")
NEG={"not","no","never","none","cannot","cant","dont","doesnt","didnt","wont","wouldnt",
     "isnt","arent","wasnt","werent","shouldnt","couldnt","nor","without","nothing"}
MODAL={"can","could","may","might","must","shall","should","will","would","always","must"}
def meaningful(a,b):
    if a in NEG or b in NEG: return "NEGATION"
    if (a in MODAL)!=(b in MODAL): return "MODAL"
    if re.search(r"\d",a) or re.search(r"\d",b): return "NUMBER"
    return None
def load(p):
    d=json.load(open(p))
    return [{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
            for s in d["segments"] for w in (s.get("words") or []) if norm(w["word"])]
REF=sys.argv[1] if len(sys.argv)>1 else "merged.json"
ref=[{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
     for b in json.load(open(REF)) for w in b["words"] if norm(w["word"])]
eng={"large-v2":load("v_large-v2/full.json"),"medium.en":load("v_medium_en/full.json"),
     "parakeet":[{"t":w["start"],"raw":w["word"].strip(),"n":norm(w["word"])}
                 for w in json.load(open("parakeet_words.json")) if norm(w["word"])]}
A=[w["n"] for w in ref]; cand=[]
for name,ws in eng.items():
    sm=difflib.SequenceMatcher(a=A,b=[w["n"] for w in ws],autojunk=False)
    for tag,i1,i2,j1,j2 in sm.get_opcodes():
        if tag=="equal": continue
        rs=[ref[i] for i in range(i1,i2)]; os_=[ws[j] for j in range(j1,j2)]
        rn=" ".join(w["n"] for w in rs); on=" ".join(w["n"] for w in os_)
        kind=meaningful(rn,on)
        if not kind: continue
        t=rs[0]["t"] if rs else (os_[0]["t"] if os_ else 0)
        cand.append({"t":t,"ref":" ".join(w["raw"] for w in rs),
                     "alt":" ".join(w["raw"] for w in os_),"kind":kind,"eng":name,
                     "rn":rn,"on":on})
# cluster by TIME WINDOW, not exact timestamp: engines disagree on timing by ~0.5s
cand.sort(key=lambda c:c["t"]); groups=[]
for c in cand:
    for g in groups:
        if abs(c["t"]-g["t"])<=1.5 and (c["on"]==g["on"] or c["rn"]==g["rn"]):
            g["eng"].add(c["eng"]); g["alts"].add(c["alt"]); break
    else:
        groups.append({"t":c["t"],"ref":c["ref"],"alts":{c["alt"]},"kind":c["kind"],"eng":{c["eng"]},"on":c["on"],"rn":c["rn"]})
out=[{"t":g["t"],"ref":g["ref"],"alt":" / ".join(sorted(g["alts"])),"kind":g["kind"],
      "eng":sorted(g["eng"])} for g in groups if len(g["eng"])>=2]
out.sort(key=lambda x:x["t"])
json.dump(out,open("single_word_flags.json","w"),indent=1)
def ts(s): return f"{int(s//60):02d}:{s%60:05.2f}"
print(f"meaning-changing disagreements corroborated by >=2 engines: {len(out)}")
for h in out:
    print(f"  [{ts(h['t'])}] {h['kind']:8s} ref={h['ref'][:40]!r} vs {h['alt'][:40]!r} ({','.join(e[:4] for e in h['eng'])})")
