---
name: filmgrain-1
description: Apply the Filmgrain_1 look, a Lightroom film preset (point curve plus per-channel RGB curves with near-true blacks, muted yellows, teal-leaning greens, warm split-toned shadows, soft film grain) rebuilt for darktable 5.6.1, to raw photos headlessly or as a darktable GUI style. Use when the user says Filmgrain_1, filmgrain, "the film look", "the profile picture look", "the grain preset", asks to make new photos match the earlier Lightroom-edited set, or wants Lightroom-style film grain in darktable. Judged against real Fujifilm film, not Lightroom. Grain size and strength depend on the export size; the scripts set them.
allowed-tools: Bash, Read, Write, Edit
---

# Filmgrain_1

A Lightroom Classic preset, recovered verbatim from the develop settings embedded in 10 finished
JPEGs, rebuilt module by module for **darktable 5.6.1** and tuned by measurement and blind
judging. Parent skills: [[photo-editing]] (tool choice, order of operations) and
[[darktable-editing]] (param encoding, sidecars, traps). Preset and mapping:
`reference/preset.md`. Evidence: `reference/calibration.md`. Machine-specific paths (the
references, the training set, the development project): `local.md`, if present.

**The target is Fujifilm film, not Lightroom.** The preset is where the look started; where film
and the preset disagree, judge against real Fuji scans (grain metrics in RULE 4 and RULE 6). The
photographer, 2026-10-01: "we dont have to match lightroom. looking at fujifilm grain is a better metric."

Status: a blind judge from an outside model family scored it 8/10 against the references, and
a plain darktable render 4/10 (2026-09-30). A second consult round (colour grading and layering)
moved split toning after the curves, reshaped the shadow lift and changed the HSL carrier; see
calibration.md. Open: sky grain variant (RULE 4), small items in calibration.md.

## RULE 1. Headless: one command per batch, raws only

```bash
python3 ~/.claude/skills/filmgrain-1/scripts/apply.py RAW [RAW ...] --out DIR
#   --ev auto|EV     exposure: auto (default) or a number, darktable EV
#   --width PX       max output size; grain is sized for what is exported (0 = full res)
#   --keep-xmp       write the darktable sidecar next to each JPEG
#   --strip          strip EXIF (including GPS) from the JPEGs
#   --wb SPEC        white balance (RULE 3): asshot (default) | X,Y[,R][:S] a neutral in the main
#                    light as frame fractions, strength S 0-1 (default 0.5) | auto[:S] (experimental)
#   --params JSON    override filmgrain1.DEFAULTS, e.g. '{"contrast": 1.3}'
```

It copies each raw into a scratch folder (never writes beside the original), lets darktable
write its own default sidecar, picks exposure, builds the stack and exports. About 25 s per
50 MP frame. The scratch folder is deleted afterwards unless `--keep-work`.

Raw files only. The stack contains a scene-referred tone mapper (`sigmoid`); on a JPEG it would
tone-map twice. JPEG input is untested.

## RULE 2. Never run many darktable processes at once

Each darktable-cli needs 1.5-2 GB on a 50 MP raw, because at the default resource level it may
take half of RAM before tiling. 32 at once OOM-killed the terminal and the session running this
work on 2026-09-30. `dt56.export` holds a machine-wide slot (file locks in
`~/.cache/filmgrain1/dtslots`, `DT_MAX_PROCS`, default 2) and waits for 6 GB free. Every render
goes through it; do not call darktable-cli around it.

## RULE 3. Exposure and white balance stay per photo; never push colour into the shoulder

The preset never set them: the originals range from -0.18 to +0.88 EV, with custom white
balance. `--ev auto` bisects on the rendered look:

- **Face found:** the lit side of the brightest main face (L* 75th percentile) to L* 65. With
  several faces, exposure keeps rising while the darkest face's median is under L* 30, never
  letting the lit face pass L* 80: a sunlit face beside a shaded one otherwise left the second
  near black (2026-09-30 selfie, +0.22 EV to +1.18 EV). That case also switches the tone
  equalizer to its deeper shape (`face_rescue_lift`, bands -7..-2 EV); `info['shadow_lift']`
  carries it and `apply.py` renders with it.
- **No face:** start at darktable's default +0.7 EV, brighten by at most 1 EV toward a median
  L* of 50, then back off until the *coloured* highlights (pixels with C* > 8 at +0.7 EV, a
  fixed mask) sit at or below L* 90: a sky may not go white. Then the **highlight hold**: a
  second tone equalizer instance takes `landscape_hold` (-0.5 EV) off its 0 EV band, which holds
  snow, white cloud and pale sky down and leaves mid-tones alone (`info['highlight_hold']`,
  rendered by `apply.py`). The exposure probes run without it, so it only ever darkens.

Why the hold exists: the look lifts bright neutrals 4-5 L* into the tone mapper's shoulder (snow
at the same exposure: plain darktable L* 83, the look 87.5), which flattened snowfields: "the
Snowfeilds in the landscape shots have lost almost all their detail" (2026-10-01). With it,
snowfield relief (L* band-pass 6-24 px) went 0.54-0.55 to 0.71-0.72 on two peaks and 0.41 to 0.62
on a valley summit (plain darktable 0.73-0.74 and 0.60); mid-tones moved under 0.4 L* on average,
snow chroma not at all. Exposure is the wrong lever: a cap on bright near-neutral areas also caught
clouds and pale sky and took a flower frame from +1.34 to +0.63 EV. Frames with faces get no hold:
lit skin reads near -1 EV on the tone equalizer's scale, within the band's reach. Evidence:
calibration.md, "Snowfield detail".

Why the cap exists: the stack brightens upper mids (the Lightroom channel curves lift them)
and its tone mapper squeezes channels toward white near the top. The first rule pushed the
98th percentile to L* 97 and turned landscape skies white: lake sky chroma 14.3 to 4.5 at
+2.0 EV (2026-09-30; two outside reads and a fixed-exposure ablation agree). The stack needs
**less** exposure than darktable's default for the same brightness, not more.

Faces use OpenCV's YuNet model, fetched once into `~/.cache/filmgrain1/` and checked by
SHA-256; offline, the scene rule applies. Judge exposure by eye afterwards.

**White balance** defaults to darktable's as-shot. The look amplifies whatever cast the light
leaves (its curves are steep in the mid-darks), so a warm-lit face or a blue-grey eye goes orange;
the references had custom white balance per photo. `--wb X,Y[,R][:S]` names a neutral in the
main light (frame fractions; R of the short side, default 0.005): `auto_wb` solves colour
calibration's custom illuminant on darktable's plain render so that patch reads a* = b* = 0, in
2-4 renders, then moves strength S of the way from as-shot (0 reproduces darktable's default
exactly, checked pixel for pixel), and runs before exposure. On the 2026-09-30 selfie, sunlit
snow at S 1.0 took iris chroma 29.6 to 16.9 and lit-skin chroma 28.7 to 20.5. Pick a neutral
lit by the same light as the subject: sunlit snow, a white wall, a grey card. `auto` finds bright,
low-chroma, uniform patches outside faces, skipping regions touching the top edge and patches
already bluish (sky- or shade-lit). Tested on 8 frames it chose sunlit snow well but picked a
haze band on the selfie and missed a cafe's white wall, so review the `.wb.png` it writes.

## RULE 4. Grain: film-like, two layers, sized for the export

The first version matched Lightroom's grain exactly (size and strength fitted to both reference
shoots, `grain_mode='single'`, `grain_for`). On 50 MP landscapes it read as mottled noise in big
skies. The default is film-like (`grain_mode='film'`, `grain_set='two_layer'`), checked against
real Fuji Superia 400 scans and the references:

| layer | coarseness | strength at 6140 px | midtones bias | mask |
|---|---|---|---|---|
| fine | ISO 20 (darktable's finest: 1/800 of the short side) | 21 | 15 | none |
| clumps | ISO 1800 | 30 | 30 | Lab L* 0-55 full, fading out by L* 90 |

plus an unsharp mask after the grain (radius 0.7, amount 1.3) for crisp particle edges. Skies get
only the fine layer; midtones carry about 1.5x the grain, as film does (film scans: 2-3.6x;
Lightroom's grain is flat). Strength scales with the export's short side; coarseness is
frame-relative. Every grain instance at the same ISO draws the identical noise field, so extra
layers need their own ISO.

Two sky variants exist (`--params '{"grain_set": "coarse_sky"}'` or `"sky_specks"`). Blind sky
judging (100% and 2250 px crops against two Superia scans and the Lightroom reference, seeded
colour-noise control caught every time) split on them:

| set | outside-family judge (Superia / reference) | Fable judge | fit-to-screen texture (lag-1 autocorr., Superia 0.30-0.60) |
|---|---|---|---|
| two_layer (default) | 8 / 7, twice: "defined granules" | 5 / 4: "even, dither-like fuzz" | 0.13 (vanishes) |
| sky_specks | 7 / 5-6 | 6 / 3 | 0.13 |
| coarse_sky | 6 / 6: "soft mottling instead of particle definition" | 7 / 5: at screen size "numerically indistinguishable from the Superia scan" | 0.29 |

The split is about viewing size. On a 50 MP frame, 35mm-sized grain spans more pixels, so at 100%
it looks softer than a 20 MP film scan at 100%; fit to screen, finer grain averages away. Pick by
how the photos will be seen. In every set the texture is quieter than the Lightroom reference at
screen size.

## RULE 5. GUI: import a style, set the working profile, set exposure

`styles/Filmgrain_1_<N>px.dtstyle`, one per export short side, and a `_landscape` variant of each (make
others with `scripts/make_dtstyle.py OUT --short-side N [--params '{"highlight_hold": -0.5}']`). In darktable:

1. Lighttable, styles module, import the `.dtstyle`.
2. Darkroom: in **input color profile** set **working profile: ProPhoto RGB**. The style cannot
   carry it: it lives in the same module as the camera's input profile, which differs per camera.
3. Apply the style, then set exposure per photo.
4. Landscapes (no people): use `Filmgrain_1_<N>px_landscape.dtstyle` instead. It adds the
   highlight hold (RULE 3): a second tone equalizer instance, speculars (0 EV) -0.5 EV, masking:
   smoothing diameter 2, edges refinement 100, filter diffusion 5.

The style also carries the custom module order (`rgbcurve` after `sigmoid`). darktable's GUI
applies styles by replacing the default instance (`common/styles.c`, `append = FALSE`) and
writes the style's module order. **`darktable-cli --style` does neither**: it appends a second
`sigmoid` and keeps the default order (style vs sidecar route differed by 6.5 levels). Headless
work goes through `apply.py`. The GUI behaviour was read from the 5.6.1 source, not tested in
the GUI.

## RULE 6. Verify, do not trust

After a batch:

```bash
python3 scripts/tone_stats.py OUT/*.jpg     # L* percentiles, mean chroma, shadow/highlight tint
python3 scripts/grain_stats.py OUT/x.jpg    # grain on flat tiles: amp, chroma ratio, acf1
```

Reference targets: near-neutral shadow a*/b* about +0.3 / +2.9, mean chroma about 15 (L* 15-90),
grain chroma/luma about 0.10 (monochrome), grain lag-1 autocorrelation 0.87 at a 4863 px short
side. A plain darktable render of the same frames is the control: the look should read clearly
different from it. For outside eyes use `consult judge` with a seeded control, and send 100% crops for
grain (the API downsamples full frames).

## Local tools, not just global curves

The preset's curves stay global because Lightroom's are. Corrections on top are local:
`toneequal` (tone equalizer, edge-aware exposure per luminance band) stands in for the preset's
Shadows +19 (bands -5 to -1 EV, up to +0.4 EV, black floor untouched) and, per photo, lifts a
shaded second face (bands -7 to -2 EV, up to +0.9 EV). Its luminance estimate (RGB euclidean
norm, camera RGB) places a red-lit face about 0.8 EV above its luminance: test band placement on
the photo, not on a grey ramp alone. The grain layers use parametric masks on Lab L*.
`dt56.blend_params(mask_L=...)` writes parametric masks for any module. Drawn masks (ellipses
around detected faces) are the next step if a scene needs more.

The highlight hold (RULE 3) is a second `toneequal` instance with an edge-following mask:
smoothing diameter 2%, edges refinement 100, filter diffusion 5 (`hold_mask`). The shadow lift's
soft mask (5, 1, 1) haloed: sky within 40 px of snow went 5 L* darker than far sky; with this
mask, 0.2. darktable's guided filter (refinement 500) also removed the halo but cost fine snow
detail. The tone equalizer clamps luminance to -8..0 EV and its euclidean norm reads a neutral
+0.79 EV (no division by the square root of 3), so snow and white cloud sit on the 0 EV band.

Eye colour is not part of the look. If a person's eyes come out the wrong colour, the optional, user-invoked
[[iris-colour]] skill recolours the irises from a reference photo of the same person (`/iris-colour`).

Order matters as much as values. Split toning runs as its own `colorbalancergb` instance after
the curves (`dt56.custom_order(placed=...)`): the references' blacks carry the split tint, and a
tint applied before the curves' toe cannot reach them. It is masked to near-neutral pixels
(`split_mask_C`, Lab chroma at its input: full to C* 8, none from C* 16, `dt56.blend_params(mask_C=...)`):
unmasked, it put up to +24 b* of yellow on blue shadow patches and +6 b* on a blue-grey iris and
shaded skin; masked, coloured pixels behave as with no split toning and neutrals as with it. HSL (`colorzones`, darktable's default
position) also runs after the curves; its net response was checked on a chart, since node values
alone do not show what overlapping bands do.

## Scripts

- `apply.py`: the batch command (RULE 1).
- `filmgrain1.py`: the stack (`stack`, `DEFAULTS`), `grain_layers_for`, `grain_for`, `soften_params`, `auto_ev`.
- `dt56.py`: darktable 5.6.1 param builders (length-checked), sidecar writer with custom module
  order, export with the process cap, blend opacity.
- `lrcurve.py`: Lightroom point curves via the DNG SDK spline. `curvefit.py`: 20-node rgbcurve fit.
- `make_dtstyle.py`: the GUI style. `faces.py`: YuNet face boxes.
- `grain_stats.py`, `grain_profile.py`, `tone_stats.py`: the measurements above (grain_profile: strength per tone band,
  clumping, kurtosis, colour). `sky_grain.py`: sky grain at 100% and fit to 2250 px (amplitude,
  autocorrelation, skew, kurtosis, fine-detail share). `v50_order.txt`: darktable's module order.
