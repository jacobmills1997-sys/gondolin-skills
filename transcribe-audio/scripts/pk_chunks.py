#!/usr/bin/env python3
"""pk_chunks.py [--chunks DIR] [--model nvidia/parakeet-tdt-0.6b-v3]

NVIDIA Parakeet TDT over the silence-aligned chunks from chunk_audio.py (chunk_NN.wav plus
cuts.txt). Writes parakeet_words.json (word timestamps shifted to file time) and parakeet.txt.
Run inside the Python 3.13 venv (~/.venvs/asr313): NeMo does not install on 3.14.

Default attention on short chunks is the correct, fast configuration (63 minutes in 14 s on the
RTX 5070 Ti). Do NOT switch to change_attention_model("rel_pos_local_attn", ...) for a
full-file decode: it raised a CUDA illegal memory access on this GPU (2026-09-17).
"""
import argparse, glob, json, os, time
ap = argparse.ArgumentParser()
ap.add_argument("--chunks", default=".")
ap.add_argument("--model", default="nvidia/parakeet-tdt-0.6b-v3")
a = ap.parse_args()
import torch, nemo.collections.asr as nemo_asr
m = nemo_asr.models.ASRModel.from_pretrained(a.model)
m = m.to(torch.device("cuda" if torch.cuda.is_available() else "cpu")).eval()
cuts = [float(x) for x in open(os.path.join(a.chunks, "cuts.txt"))]
files = sorted(glob.glob(os.path.join(a.chunks, "chunk_*.wav")))
assert len(files) == len(cuts), f"{len(files)} chunks but {len(cuts)} cuts"
words, texts = [], []
t0 = time.time()
for i, f in enumerate(files):
    off = cuts[i]
    with torch.inference_mode():
        out = m.transcribe([f], batch_size=1, timestamps=True)[0]
    for w in out.timestamp["word"]:
        words.append({"start": round(w["start"] + off, 3), "end": round(w["end"] + off, 3), "word": w["word"]})
    texts.append(out.text)
    print(f"  chunk {i:02d} @{off:7.1f}s  {len(out.timestamp['word']):5d} words", flush=True)
json.dump(words, open(os.path.join(a.chunks, "parakeet_words.json"), "w"), indent=1)
open(os.path.join(a.chunks, "parakeet.txt"), "w").write("\n".join(texts))
print(f"PARAKEET {len(words)} words in {time.time()-t0:.0f}s -> parakeet_words.json, parakeet.txt")
