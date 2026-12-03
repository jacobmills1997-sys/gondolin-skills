#!/usr/bin/env python3
"""diarize.py AUDIO.wav [--min N] [--max N] [--out diarization.json]

pyannote speaker diarization with the speaker count left FREE (bounded by --min/--max).
Never force num_speakers: forcing 2 on a two-principal interview folded 1.8 minutes of a
videographer and a fourth voice into the principals (2026-09-17). Confirm who each label is
from CONTENT afterwards (a self-introduction, who asks the questions), never from talk time.

Needs the gated model accepted on Hugging Face and the token file named below (path only; the
value is never printed). GPU if available; 63 minutes took 73 s on the RTX 5070 Ti.
"""
import argparse, json, time
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("audio")
ap.add_argument("--min", type=int, default=2)
ap.add_argument("--max", type=int, default=5)
ap.add_argument("--out", default="diarization.json")
ap.add_argument("--token-file", required=True, help="file holding your Hugging Face token")
ap.add_argument("--model", default="pyannote/speaker-diarization-community-1")
a = ap.parse_args()

import torch
from pyannote.audio import Pipeline

tok = Path(a.token_file).read_text().strip()
t0 = time.time()
pipe = Pipeline.from_pretrained(a.model, token=tok)
dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
pipe.to(dev)
print(f"loaded on {dev} in {time.time()-t0:.1f}s", flush=True)
t1 = time.time()
out = pipe(a.audio, min_speakers=a.min, max_speakers=a.max)
ann = getattr(out, "speaker_diarization", out)  # pyannote 4.x result object
turns = [{"start": round(s.start, 3), "end": round(s.end, 3), "speaker": lbl}
         for s, _, lbl in ann.itertracks(yield_label=True)]
json.dump(turns, open(a.out, "w"), indent=1)
tot = {}
for t in turns:
    tot[t["speaker"]] = tot.get(t["speaker"], 0) + t["end"] - t["start"]
print(f"diarized in {time.time()-t1:.0f}s: {len(turns)} turns, {len(tot)} speakers -> {a.out}")
for k, v in sorted(tot.items(), key=lambda x: -x[1]):
    print(f"  {k}: {v/60:.1f} min ({v/sum(tot.values())*100:.1f}%)")
