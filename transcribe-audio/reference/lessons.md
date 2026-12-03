# Transcribing audio: lessons

Worked out on a 63-minute interview (2026-09-17).

**The method: several engines, then diff them. That matters more than model choice.** Whisper
has a strong internal language model and smooths unclear audio into fluent, plausible, WRONG
text; Parakeet (TDT/CTC, weak LM) will not invent a sentence but mangles rare proper nouns. They
fail in opposite directions: agreement is near-certain, disagreements are the listen-list. Two
engines gave 95.6 percent word agreement and about 104 spans to check instead of 63 minutes.
Alignment is `difflib.SequenceMatcher` over normalised word streams.

**A two-engine diff hides INSERTIONS.** The pairwise aligner absorbs a hallucinated span as a
deletion on the other side and grades it low-severity wording. Nine real defects survived the
two-engine pass, including three hallucinated spans (13 phantom words; a four-fold repetition
loop replacing two words; an inserted clause). Decode the file three or four independent ways
(large-v3, large-v2, medium.en, Parakeet), align each to the reference, flag every word fewer
than two of three others corroborate, and treat contiguous runs of three or more uncorroborated
words as the hallucination signature; re-cut those spans and re-decode them. Many words sharing
one identical start timestamp at p near 0.00 is the same signature in the word-timing data.

**Never pass `--hotwords` to Whisper on long audio.** Seeding about 30 proper nouns made it
regurgitate the hotword list verbatim into passages it could not hear, deleting three spans
including the closing statement (20 seconds became `I-645, I-645, I-645...`). It fails silently
and looks like the hotwords working; only the second engine caught it.

**GPU.** `whisper-ctranslate2` (pipx, Python 3.14) ships CUDA 13 while the wheel links
`libcublas.so.12`. One-time fix: `pipx inject whisper-ctranslate2 nvidia-cublas-cu12
nvidia-cudnn-cu12`, then export `LD_LIBRARY_PATH` to the venv's `nvidia/cublas/lib` and
`nvidia/cudnn/lib`. large-v3 on the RTX 5070 Ti: 63 minutes in 90 seconds (CPU on the 9950X3D:
about 16 minutes, a fine fallback). Torch 2.13+cu130 reports `sm_120`; pyannote diarizes 63
minutes in 73 seconds on GPU.

**Parakeet.** NeMo will not install on Python 3.14 (numpy metadata build failure); WhisperX caps
at `<3.14`. The working venv is `~/.venvs/asr313` (python3.13, torch 2.14, `nemo_toolkit[asr]`
3.0). `nvidia/parakeet-tdt-0.6b-v3` does 63 minutes in 14 seconds. Two traps: a full file OOMs at
11.6 GiB, so feed silence-aligned chunks of about 5.5 minutes cut with `ffmpeg silencedetect`;
and `change_attention_model("rel_pos_local_attn", ...)` throws a CUDA illegal memory access on
this GPU, so use plain full attention on short chunks.

**Diarization.** Never force `num_speakers` (forcing 2 folded two extra voices into the
principals); use `min_speakers`/`max_speakers`. Gated pyannote repos need the HF token
(kept in a file) AND a licence click per repo; `model_info()`
succeeding proves nothing. Confirm speaker identity from content, never talk time. Check the
source first: `ffmpeg -af "pan=mono|c0=c0-c1,volumedetect"`; if L minus R is near silence the
file is dual mono and channel separation is unavailable. Ask whether a multitrack original exists.

**Fact-checking a transcript over-flags.** Of ten flagged "speaker slips", two were real. Four
were hedged approximations ("probably like", "I think"), three defensible compressions, one a
misread of a cross-border ethnic-continuity claim as a demographic ranking. Read the whole
surrounding passage before accepting a flag and grade findings real / hedged / defensible.

**Spot-checking a quote from a long video: fetch only its span.** `yt-dlp -x --audio-format wav
--download-sections "*1:25:50-1:26:12" URL` pulls just those seconds (repeat the flag, one per
quote); convert to 16 kHz mono and decode each clip with Whisper large-v3. YouTube's
auto-captions come from a different recogniser, so the comparison is a two-engine check without
decoding the whole stream. On 2026-10-23 four slide quotes from a two-hour NASA broadcast matched
the captions word for word. Neither the clip nor the captions says who is speaking. A video frame
at the same timestamp (`--download-sections` on the video format, then `ffmpeg -ss`) shows who is
on screen, which is evidence and not proof; where the speaker stays inferred, attribute the quote
to the organisation or the event.
