#!/usr/bin/env python3
"""chunk_audio.py AUDIO [--target 330] [--outdir .] [--noise -35] [--min-silence 0.4]

Cut a long recording into silence-aligned chunks of about --target seconds (default 5.5 min)
for Parakeet, which OOMs on a full hour at 11.6 GiB. Writes chunk_NN.wav (16 kHz mono) and
cuts.txt (the start offset of each chunk, one per line), the two files pk_chunks.py reads.

Cut points are the midpoints of ffmpeg silencedetect silences, chosen nearest to each
multiple of --target; where no silence falls within 45 s of the ideal point, the ideal point
is used and reported, so a cut inside a word is visible rather than silent.
"""
import argparse, re, subprocess, sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("audio")
ap.add_argument("--target", type=float, default=330.0)
ap.add_argument("--outdir", default=".")
ap.add_argument("--noise", default="-35")        # dB threshold for silencedetect
ap.add_argument("--min-silence", default="0.4")  # seconds
a = ap.parse_args()
out = Path(a.outdir); out.mkdir(parents=True, exist_ok=True)

probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", a.audio],
                       capture_output=True, text=True, check=True)
dur = float(probe.stdout.strip())
det = subprocess.run(["ffmpeg", "-nostats", "-i", a.audio, "-af", f"silencedetect=noise={a.noise}dB:d={a.min_silence}",
                      "-f", "null", "-"], capture_output=True, text=True)
starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", det.stderr)]
ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", det.stderr)]
mids = [(s + e) / 2 for s, e in zip(starts, ends) if e > s]
print(f"{a.audio}: {dur/60:.1f} min, {len(mids)} silences at {a.noise} dB >= {a.min_silence}s")

cuts = [0.0]
t = a.target
forced = 0
while t < dur - 60:  # keep cutting while at least a minute remains, so no chunk runs far past --target
    near = [m for m in mids if abs(m - t) <= 45 and m > cuts[-1] + 60]
    if near:
        c = min(near, key=lambda m: abs(m - t))
    else:
        c = t; forced += 1; print(f"  no silence within 45 s of {t:.0f}s: cutting at {c:.0f}s")
    cuts.append(round(c, 3))
    t = c + a.target
with open(out / "cuts.txt", "w") as f:
    f.write("\n".join(f"{c:.3f}" for c in cuts) + "\n")
for i, c in enumerate(cuts):
    nxt = cuts[i + 1] if i + 1 < len(cuts) else dur
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{c:.3f}", "-to", f"{nxt:.3f}", "-i", a.audio,
                    "-ac", "1", "-ar", "16000", str(out / f"chunk_{i:02d}.wav")], check=True)
lens = [(cuts[i + 1] if i + 1 < len(cuts) else dur) - cuts[i] for i in range(len(cuts))]
print(f"wrote {len(cuts)} chunks to {out}/ ({min(lens)/60:.1f} to {max(lens)/60:.1f} min each, {forced} forced cut(s)); cuts.txt written")
