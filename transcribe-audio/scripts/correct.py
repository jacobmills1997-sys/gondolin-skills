#!/usr/bin/env python3
"""Apply VERIFIED ASR corrections at word level to merged.json. Logs every change to
corrections.json. Corrects what the engine mis-heard, never what the speaker said: a speaker's
slip stays in the transcript and goes in speaker-slips.md instead.

Fill RULES from the verification pass. Each rule: (tokens to match, replacement tokens, reason,
optional (t_lo, t_hi) time guard in seconds). Match is case-insensitive on punctuation-stripped
tokens. Example: (["Jonson"], ["Johnson"], "name checked against the official page", None).
"""
import json, re

B = json.load(open("merged.json"))
log = []

RULES = [
    # (["heard"], ["Correct"], "why, with the source that settled it", None),
]

def clean(s): return re.sub(r"[^\w'-]", "", s).strip()

for b in B:
    ws = b["words"]
    for pat, rep, why, guard in RULES:
        i = 0
        while i <= len(ws) - len(pat):
            if guard and not (guard[0] <= ws[i]["start"] <= guard[1]):
                i += 1; continue
            if all(clean(ws[i+k]["word"]).lower() == pat[k].lower() for k in range(len(pat))):
                span = ws[i:i+len(pat)]
                old = "".join(w["word"] for w in span).strip()
                lead = " " if span[0]["word"].startswith(" ") else ""
                trail = re.sub(r"^[\w'-]+", "", span[-1]["word"].strip())
                new_words = []
                for k, r in enumerate(rep):
                    new_words.append({"start": span[0]["start"], "end": span[-1]["end"],
                                      "word": (lead if k == 0 else " ") + r + (trail if k == len(rep)-1 else ""),
                                      "prob": min(w.get("prob", 1) for w in span),
                                      "speaker": span[0].get("speaker")})
                ws[i:i+len(pat)] = new_words
                log.append({"t": span[0]["start"], "old": old,
                            "new": "".join(w["word"] for w in new_words).strip(), "why": why})
                i += len(new_words)
            else:
                i += 1

log.sort(key=lambda x: x["t"])
json.dump(B, open("merged.json", "w"), indent=1)
json.dump(log, open("corrections.json", "w"), indent=1)
def ts(s): return f"{int(s//3600):02d}:{int(s%3600//60):02d}:{int(s%60):02d}"
print(f"applied {len(log)} corrections")
for c in log: print(f"  [{ts(c['t'])}] {c['old']!r} -> {c['new']!r}")
