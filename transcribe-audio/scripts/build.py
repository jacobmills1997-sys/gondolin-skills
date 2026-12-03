#!/usr/bin/env python3
"""build.py [--meta meta.json] [--out out]

Render the deliverables from merged.json, speakers.json and disagreements.json:
transcript.md (speaker-labelled, timestamped), transcript.txt (archive), transcript.srt
(captions with speaker prefix), verification-queue.md (the two-engine disagreements by
severity), attribution-notes.md (flicker merges and short turns to check), low-confidence.md.

meta.json (optional): {"title": "...", "source": "...", "speakers_note": "...", "notes": [{"lo": s, "hi": s, "text": "..."}]}
"""
import argparse, json, os, textwrap
ap = argparse.ArgumentParser()
ap.add_argument("--meta", default="meta.json")
ap.add_argument("--out", default="out")
a = ap.parse_args()
B = json.load(open("merged.json")); N = json.load(open("speakers.json"))
M = json.load(open(a.meta)) if os.path.exists(a.meta) else {}
OUT = a.out; os.makedirs(OUT, exist_ok=True)
def ts(s): return f"{int(s//3600):02d}:{int(s%3600//60):02d}:{int(s%60):02d}"
def srt_ts(s):
    ms = int((s - int(s)) * 1000); return f"{int(s//3600):02d}:{int(s%3600//60):02d}:{int(s%60):02d},{ms:03d}"

with open(f"{OUT}/transcript.md", "w") as f:
    f.write(f"# {M.get('title', 'Transcript')}\n\n")
    if M.get("source"): f.write(f"Source: {M['source']}\n\n")
    if M.get("speakers_note"): f.write(M["speakers_note"] + "\n\n")
    f.write("Machine transcript. Flagged spans are listed in `verification-queue.md`; verify any line "
            "before quoting it in print.\n\n---\n\n")
    for b in B:
        name = N.get(b["speaker"], b["speaker"]); t = "".join(w["word"] for w in b["words"]).strip()
        if not t: continue
        f.write(f"### {name} · [{ts(b['start'])}]\n\n" + "\n".join(textwrap.wrap(t, 100)) + "\n\n")
        for n in M.get("notes", []):
            if n["lo"] < b["start"] < n["hi"]:
                f.write("> **[Transcript note]** " + n["text"] + "\n\n")

with open(f"{OUT}/transcript.txt", "w") as f:
    for b in B:
        t = "".join(w["word"] for w in b["words"]).strip()
        if t: f.write(f"[{ts(b['start'])}] {N.get(b['speaker'], b['speaker'])}: {t}\n\n")

with open(f"{OUT}/transcript.srt", "w") as f:
    i = 0
    for b in B:
        name = N.get(b["speaker"], b["speaker"]); ws = b["words"]
        for k in range(0, len(ws), 14):
            grp = ws[k:k+14]; txt = "".join(w["word"] for w in grp).strip()
            if not txt: continue
            i += 1
            f.write(f"{i}\n{srt_ts(grp[0]['start'])} --> {srt_ts(grp[-1]['end'])}\n{name}: {txt}\n\n")

if os.path.exists("disagreements.json"):
    D = json.load(open("disagreements.json"))
    with open(f"{OUT}/verification-queue.md", "w") as f:
        f.write("# Verification queue\n\nSpans where the two engines disagree. Pure filler differences are "
                "excluded.\n\n**Check these before quoting.** Severity 3 = contains a digit, 2 = contains a "
                "proper noun, 1 = other.\n\n")
        for sev, lab in [(3, "Numeric"), (2, "Proper noun"), (1, "Other wording")]:
            rows = [d for d in D if d["sev"] == sev]
            f.write(f"\n## {lab} ({len(rows)})\n\n| Time | Speaker | Engine A | Engine B |\n|---|---|---|---|\n")
            for d in rows:
                w = d['whisper'].replace('|', '\\|')[:90]; p = d['parakeet'].replace('|', '\\|')[:90]
                f.write(f"| {d['ts']} | {d['speaker']} | {w} | {p} |\n")

ML = json.load(open("attribution_merges.json")) if os.path.exists("attribution_merges.json") else []
rem = []
for i in range(1, len(B) - 1):
    p, c, n = B[i-1], B[i], B[i+1]
    if p["speaker"] == n["speaker"] != c["speaker"] and (c["end"] - c["start"] < 2.5 or len(c["words"]) <= 8):
        rem.append((c["start"], "".join(w["word"] for w in c["words"]).strip(),
                    N.get(c["speaker"], c["speaker"]), N.get(p["speaker"], p["speaker"])))
with open(f"{OUT}/attribution-notes.md", "w") as f:
    f.write("# Speaker-attribution notes\n\nDiarization is acoustic, so turn boundaries in fast exchanges are "
            "approximate. **Check the speaker label before attributing any quote.**\n\n")
    f.write(f"## Auto-merged flicker ({len(ML)})\n\n| Time | Fragment | Was | Now |\n|---|---|---|---|\n")
    for m in ML:
        f.write(f"| {ts(m['t'])} | `{m['text']}` | {N.get(m['from'], m['from'])} | {N.get(m['to'], m['to'])} |\n")
    f.write(f"\n## Left as-is, verify before quoting ({len(rem)})\n\n| Time | Text | Labelled | Flanked by |\n|---|---|---|---|\n")
    for t, txt, sp, fl in rem:
        f.write(f"| {ts(t)} | {txt[:70]} | {sp} | {fl} |\n")

low = [(w["start"], w["word"], w["prob"], N.get(b["speaker"], b["speaker"]))
       for b in B for w in b["words"] if w.get("prob", 1) < 0.45]
with open(f"{OUT}/low-confidence.md", "w") as f:
    f.write(f"# Low-confidence words ({len(low)})\n\nThe engine's own per-word probability below 0.45.\n\n| Time | Speaker | Word | p |\n|---|---|---|---|\n")
    for s, w, p, sp in low: f.write(f"| {ts(s)} | {sp} | `{w.strip()}` | {p:.2f} |\n")

print("built:")
for fn in sorted(os.listdir(OUT)):
    print(f"  {fn:26s} {os.path.getsize(OUT+'/'+fn):>8,} bytes")
