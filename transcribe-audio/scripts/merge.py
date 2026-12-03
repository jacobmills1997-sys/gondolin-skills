#!/usr/bin/env python3
"""Assign whisper words to pyannote speaker turns, emit speaker-labeled transcript."""
import json, sys
from bisect import bisect_right

words = []
data = json.load(open("full.json"))
for seg in data["segments"]:
    for w in seg.get("words") or []:
        words.append({"start": w["start"], "end": w["end"],
                      "word": w["word"], "prob": w.get("probability", 1.0)})
if not words:
    sys.exit("no word timestamps in full.json")

turns = json.load(open("diarization.json"))
starts = [t["start"] for t in turns]

def speaker_for(t0, t1):
    """Speaker whose turn overlaps [t0,t1] most; fall back to nearest."""
    best, best_ov = None, 0.0
    i = max(0, bisect_right(starts, t1) - 1)
    for t in turns[max(0, i - 6): i + 7]:
        ov = min(t1, t["end"]) - max(t0, t["start"])
        if ov > best_ov:
            best, best_ov = t["speaker"], ov
    if best:
        return best
    mid = (t0 + t1) / 2
    return min(turns, key=lambda t: min(abs(t["start"] - mid), abs(t["end"] - mid)))["speaker"]

for w in words:
    w["speaker"] = speaker_for(w["start"], w["end"])

# smooth: a lone word flanked by the same other speaker is a flip artifact
for i in range(1, len(words) - 1):
    if words[i-1]["speaker"] == words[i+1]["speaker"] != words[i]["speaker"]:
        if words[i]["end"] - words[i]["start"] < 0.6:
            words[i]["speaker"] = words[i-1]["speaker"]

blocks = []
for w in words:
    if blocks and blocks[-1]["speaker"] == w["speaker"] and w["start"] - blocks[-1]["end"] < 2.0:
        blocks[-1]["words"].append(w); blocks[-1]["end"] = w["end"]
    else:
        blocks.append({"speaker": w["speaker"], "start": w["start"], "end": w["end"], "words": [w]})

# block-level sandwich pass: a very short block flanked by the SAME other speaker is
# almost always a diarization flicker mid-sentence. Merge ONLY the clearest cases and
# log every single one; anything longer is left alone and flagged instead.
merged_log = []
i = 1
while i < len(blocks) - 1:
    p, c, n = blocks[i-1], blocks[i], blocks[i+1]
    dur = c["end"] - c["start"]; nw = len(c["words"])
    txt = "".join(w["word"] for w in c["words"]).strip()
    if p["speaker"] == n["speaker"] != c["speaker"] and nw <= 3 and dur < 1.5:
        merged_log.append({"t": c["start"], "text": txt,
                           "from": c["speaker"], "to": p["speaker"], "dur": round(dur,2)})
        p["words"] += c["words"]; p["end"] = c["end"]
        p["words"] += n["words"]; p["end"] = n["end"]
        del blocks[i:i+2]
        continue
    i += 1
import json as _j
_j.dump(merged_log, open("attribution_merges.json","w"), indent=1)
print(f"merged {len(merged_log)} flicker fragments into surrounding speaker")

json.dump(blocks, open("merged.json", "w"), indent=1)

def ts(s):
    return f"{int(s//3600):02d}:{int(s%3600//60):02d}:{int(s%60):02d}"

NAMES = json.load(open("speakers.json")) if __import__("os").path.exists("speakers.json") else {}
with open("merged.md", "w") as f:
    for b in blocks:
        name = NAMES.get(b["speaker"], b["speaker"])
        text = "".join(w["word"] for w in b["words"]).strip()
        f.write(f"**{name}** [{ts(b['start'])}]\n{text}\n\n")

lowconf = [w for w in words if w["prob"] < 0.55]
print(f"words: {len(words)}  blocks: {len(blocks)}  low-confidence(<0.55): {len(lowconf)}")
for b in blocks[:4]:
    name = NAMES.get(b["speaker"], b["speaker"])
    print(f"  [{ts(b['start'])}] {name}: {''.join(w['word'] for w in b['words']).strip()[:110]}")
