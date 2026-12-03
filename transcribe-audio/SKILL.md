---
name: transcribe-audio
description: Transcribe a recording (interview, meeting, panel, voice memo) into a speaker-labelled, timestamped, print-safe transcript on Linux - Whisper large-v3 and NVIDIA Parakeet decoded independently and diffed, pyannote diarization with the speaker count left free, a three-or-more-engine consensus that catches hallucinated insertions, an omission mirror, verified corrections logged one by one, and a verification queue of every span worth listening to. Use whenever the user asks to transcribe, caption, subtitle, diarize or quote from audio or video, or names Whisper, Parakeet, pyannote, NeMo or an .mp3/.wav/.mp4 to be turned into text. Never pass --hotwords to Whisper on long audio.
allowed-tools: Bash, Read, Write, Edit, Grep, Glob
---

# Transcribing audio

Built on a 63-minute interview (September 2026) whose transcript had every number and name checked
against primary sources.
Lessons and measurements: `reference/lessons.md`.

## RULE 1. Two unrelated engines, then diff them; three or more to catch insertions

Whisper has a strong internal language model and smooths unclear audio into fluent, plausible,
WRONG text. Parakeet (TDT, weak language model) will not invent a sentence but mangles rare
proper nouns. They fail in opposite directions, so agreement is near-certain and the
disagreements are the listen-list: two engines gave 95.6 percent word agreement and about 104
number-or-name spans to check instead of 63 minutes of audio.

A two-engine diff finds substitutions and HIDES insertions: the aligner absorbs a hallucinated
span as a deletion on the other side. Nine real defects, three of them whole phantom spans,
survived the two-engine pass. Decode three or four independent ways (large-v3, large-v2,
medium.en, Parakeet), flag every reference word fewer than two others corroborate, and treat a
contiguous run of three or more uncorroborated words as the hallucination signature; re-cut
those spans from the audio and re-decode them. Run the omission mirror too: corroboration of
every reference word is not a completeness result.

## RULE 2. Never `--hotwords` on long audio

Seeding about 30 proper nouns made Whisper regurgitate the list verbatim into passages it could
not hear, deleting three spans including the closing statement (20 seconds became
`I-645, I-645, I-645...`). It fails silently and looks like the hotwords working; only the second
engine caught it. Fix proper nouns afterwards with `correct.py`, from verified sources.

## RULE 3. Diarize with the speaker count free, identify speakers from content

Forcing `num_speakers=2` folded 1.8 minutes of a videographer and a fourth voice into the two
principals. Use `--min`/`--max`. Confirm who each label is from what is said (a
self-introduction, who asks the questions), never from talk time. Check the source first:
`ffmpeg -i IN -af "pan=mono|c0=c0-c1,volumedetect" -f null -`; if L minus R is near silence the
file is dual mono and per-channel speaker separation (the cheapest and most accurate
diarization) is unavailable. Ask whether a multitrack original exists.

## RULE 4. Correct what the engine mis-heard, never what the speaker said

A speaker's slip stays in the transcript, verbatim, and goes in `speaker-slips.md` with a
grade: real error stated flat / hedged approximation ("probably like", "I think") / defensible
compression / wrong to flag. Of ten flags from an automated fact-check, two were real; the flat
list had already shipped. Read the whole surrounding passage before accepting any flag. Every
correction is logged with its reason and source (`corrections.json`), so the change is visible.

## The pipeline

Work in a fresh directory. Steps 1 to 3 run in the pipx and venv environments named; the rest
is plain Python 3.

```bash
S=~/.claude/skills/transcribe-audio/scripts
ffmpeg -i IN.mp3 -ac 1 -ar 16000 full.wav                                   # 0. mono 16 kHz

# 1. Whisper large-v3, word timestamps, VAD on, condition_on_previous_text on (76% more commas,
#    59% more periods than off at equal agreement; reads better for quoting). GPU: 63 min in 90 s.
whisper-ctranslate2 full.wav --model large-v3 --device cuda --compute_type float16 \
    --word_timestamps True --vad_filter True --condition_on_previous_text True \
    --beam_size 5 --output_format json --output_dir .                       # -> full.json
#    alternates for the consensus pass, each into its own folder:
whisper-ctranslate2 full.wav --model large-v2  --device cuda --compute_type float16 --word_timestamps True --vad_filter True --output_format json --output_dir v_large-v2
whisper-ctranslate2 full.wav --model medium.en --device cuda --compute_type float16 --word_timestamps True --vad_filter True --output_format json --output_dir v_medium_en

# 2. Parakeet, in the 3.13 venv, on silence-aligned chunks (a full hour OOMs at 11.6 GiB)
python3 $S/chunk_audio.py full.wav                                          # -> chunk_NN.wav, cuts.txt
~/.venvs/asr313/bin/python $S/pk_chunks.py                                 # -> parakeet_words.json, parakeet.txt

# 3. Diarization, speaker count free (same venv has torch and pyannote)
~/.venvs/asr313/bin/python $S/diarize.py full.wav --token-file HF.txt --min 2 --max 5           # -> diarization.json

# 4. Words to speakers, flicker fragments merged and logged
echo '{"SPEAKER_00":"NAME_A","SPEAKER_01":"NAME_B"}' > speakers.json        # after identifying from content
python3 $S/merge.py                                                         # -> merged.json, merged.md, attribution_merges.json

# 5. Two-engine diff: the verification queue
python3 $S/ensemble.py                                                      # -> disagreements.json

# 6. Three-plus-engine consensus and the omission mirror
python3 $S/consensus.py                                                     # -> consensus_flags.json
python3 $S/omissions.py                                                     # -> omission_report.json
python3 $S/single_word.py                                                   # negation / modal / number flips

# 7. Verify the queue against sources and the audio; fill RULES in correct.py and R in repair.py
python3 $S/correct.py && python3 $S/repair.py                               # -> merged.json updated, corrections.json

# 8. Deliverables
python3 $S/build.py --meta meta.json                                        # -> out/transcript.md .txt .srt, queues
```

Re-cut a suspect span for re-decode: `ffmpeg -ss LO -to HI -i full.wav -ac 1 -ar 16000 cut.wav`,
then decode it with each engine; slowing to 0.65x (`-af atempo=0.65`) helps on fast speech.

## Environment

Three tools, set up once (Linux; an NVIDIA GPU helps but Whisper also runs on CPU):

- `ffmpeg`, and `whisper-ctranslate2` (`pipx install whisper-ctranslate2`).
- A Python 3.13 virtual environment for Parakeet and pyannote, at `~/.venvs/asr313` in the commands
  above: `python3.13 -m venv ~/.venvs/asr313`, then `~/.venvs/asr313/bin/pip install torch
  "nemo_toolkit[asr]" pyannote.audio`.
- A Hugging Face token saved in a file; pass its path to `diarize.py --token-file`.

## Environment traps (all hit once)

- `whisper-ctranslate2` under pipx on Python 3.14 ships CUDA 13 while the wheel links
  `libcublas.so.12`. One-time fix: `pipx inject whisper-ctranslate2 nvidia-cublas-cu12
  nvidia-cudnn-cu12`, then export `LD_LIBRARY_PATH` to the venv's `nvidia/cublas/lib` and
  `nvidia/cudnn/lib`. CPU is a fine fallback (about 16 minutes for an hour); GPU buys iteration
  speed, not accuracy.
- NeMo and WhisperX do not install on Python 3.14. The working venv is `~/.venvs/asr313`
  (torch 2.14, `nemo_toolkit[asr]` 3.0, pyannote).
- Parakeet full-file decode with `change_attention_model("rel_pos_local_attn", ...)` raised a
  CUDA illegal memory access on this GPU. Chunks with default attention are correct and fast.
- Gated pyannote models need a Hugging Face token (kept in a file,
  never pasted) AND a licence click per repo; `model_info()` succeeding proves nothing.
- `merge.py` reassigns single-word speaker fragments; fine for video, fatal for print attribution
  if unchecked: `attribution-notes.md` lists every merge, read it before attributing a quote.
- Four Whisper-family decodes are correlated votes; a fifth buys nothing. More slowed passes and
  any blanket fact-check used to CORRECT the transcript were deliberately not run.

## Deliverable shape

`transcript.md` to read, `transcript.txt` to grep, `transcript.srt` for an edit, and beside them
`speaker-slips.md` (read before quoting), `corrections-applied.md`, `verification-queue.md`,
`attribution-notes.md`, `consensus-flags.md`, `low-confidence.md`, with `raw/` holding every
engine's output. A reader who quotes from the transcript can see what was heard, what was
changed, and why.
