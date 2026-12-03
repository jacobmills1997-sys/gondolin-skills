# How Filmgrain_1 was calibrated and verified (2026-09-29 to 2026-09-30)

No before/after pair exists (the unedited originals of the references are gone), so nothing
here is a pixel match to Lightroom. Every setting is either verbatim from the preset, measured
on a synthetic chart or flat field, or chosen by blind judging against the references.

## Instruments

- Synthetic chart (256-step grey ramp + hue wheel, 16-bit, sRGB-tagged TIFF): curve and hue
  tests. An untagged 16-bit PNG is read as linear light, so tag test images.
- Flat fields at the references' pixel sizes: grain size and strength.
- `grain_stats.py`: grain on the flattest tiles only (high-pass sigma 6, clipped tiles dropped).
- `tone_stats.py`: L* percentiles, mean chroma, tint of near-neutral shadows and highlights.
- Judges: two blind Fable subagents per round (different letter orders, the letter key never
  shown), and a vision model from an outside family at the milestone, with a seeded control.

## Grain versus output size

darktable's grain is frame-relative: feature size in px is proportional to
short_side * (1 + iso / 2665) (`grain.c`). Lightroom's is not.

| Reference shoot | short side | fits darktable iso / strength | lag-1 autocorrelation | amplitude (8-bit, high-pass) |
|---|---|---|---|---|
| interview, raw | 4863 | 2800 / 27.6 | 0.865 (refs 0.867-0.869) | 5.86 (refs 5.83-5.89) |
| event, camera JPEG | 2620-2832 | ~3700 / 33.6 | 0.722 at 2637 (refs 0.697-0.743) | 7.47 (refs ~7.5) |

Two points give size ~ short_side^0.73 and strength ~ short_side^-0.32 (`grain_for`). Below
2637 px both are held (frame-relative, as a downscaled full-size export). Above 4864 px size
follows the fit and strength is held at 27.6 rather than extrapolated: at equal viewing size the
extrapolated grain measured ~15% weaker than the references. After the hold, judges measured
grain strength and size matched at equal viewing size. At matched size darktable's grain
spectrum matches Lightroom's (bands 0.46 / 1.00 / 0.48 / 0.18 vs 0.66 / 1.00 / 0.61 / 0.15).
Reference grain is monochrome (chroma/luma 0.05-0.11); colour speckle seen on candidates was
the camera's own chroma noise, fixed by chroma-only `nlmeans`.

## Judge rounds

| Round | Question | Result |
|---|---|---|
| 1 | sigmoid contrast 1.10 / 1.25 / 1.40 | both judges: 1.40 > 1.25 > 1.10 |
| 2 | green primary rotation x1.0 / x0.4 / x0 | judges split (x0 vs x1.0); sets differed 1-3 levels. x1.0 kept: it is the preset's value and matches the references' mean chroma (14.6 vs 14.9) |
| milestone | outside-family judge, round-3 look vs a darktable-default control | look 8/10, control 4/10 ("clearly closer"); verdict: remaining differences slight |

Calibrated between rounds by measurement: shadow split-tone chroma and hue (references'
near-neutral shadow a*/b* +0.3 / +2.9; result +0.3 / +3.2), shadow lift, chroma noise,
grain strength hold, exposure targets.

## Open items (small)

- Outside judge (single-layer grain): grain slightly conspicuous on bright skin. Superseded by the
  film mode, whose grain falls toward the highlights.
- Outside judge and one Fable read: ease the lower-midtone transition in hard-lit faces
  (brilliance_shadows 0.07 to ~0.10, untested).
- Softening amount is an estimate; edge-width measurements on these crops were dominated by
  scene content and could not settle it.
- Degrees per Lightroom unit for HSL hue and calibration (0.3) are estimates.
- JPEG input is untested (the stack includes a scene-referred tone mapper).

## Colour loss, found by the photographer 2026-09-30 (and fixed)

"Interesting, but the coloring is really off ... So much color was lost." On the lake the
sky kept 31% of its chroma (C* 14.3 to 4.5) and the whole frame 69%. Consulted blind (outside
model family and a Fable subagent, same evidence, no hypothesis), then settled by fixed-exposure
ablation:

| cause | evidence | status |
|---|---|---|
| auto exposure +2.0 EV (98th percentile to L* 97) into the per-channel tone-mapper shoulder | both reads, independently; lake at +0.7 EV: sky C* 4.5 to 10.3 | fixed: colour-aware cap (RULE 3) |
| calibration (`primaries`) at 0.3 deg/unit with purity 1 + sat/100 | ablation at +1.0 EV: removing it restores 14-22% of chroma; half strength about half of that | open: the photographer's call, sheet `Filmgrain_1_renders/colour_fix_compare.jpg` |
| Lightroom curves, dehaze -10, HSL | 3-8% each | kept: part of the preset |
| colorbalancergb white fulcrum (one read's suspect) | +2 EV fulcrum changed nothing | ruled out |

Lesson: matching the references' mean chroma across different scenes and a good contact-sheet
score hid a failure that one full-size landscape shows at a glance. Look at full frames of
each scene type before calling colour done.

## Grain, revised 2026-09-30 (film-like)

The photographer: the grain "doesn't look as good as the reference images, too noisy", and asked
to add real Fujifilm film as a reference. Seven Fuji Superia scans from Wikimedia Commons (X-TRA 400,
X-TRA 800, 200, Reala; CC licences, analysis only, not included here) were profiled with
`grain_profile.py` alongside the references and the renders:

| | strength by tone | kurtosis | lag-1 autocorr. | colour |
|---|---|---|---|---|
| Superia X-TRA 400 (~20 MP scans) | peaks in midtones, ~0.6-0.8x in shadows, much lower in bright sky | 2.5-3.4 | 0.43-0.74 | mostly monochrome |
| Lightroom reference (35 MP) | flat | 2.9-3.0 | 0.87 | monochrome |
| first darktable grain (50 MP) | flat, slightly rising to highlights | 2.62 | 0.89 | monochrome |
| film mode (50 MP) | 6.0 highlights, 9.1 midtones, 5.9 shadows | 2.8-3.0 | 0.65-0.77 | monochrome |

Two blind rounds, 100% crops of sky, hair and shadow against both reference kinds, seeded control
(old grain plus per-channel colour noise):

| round | outside-family judge (film / reference) | Fable subagent (film / reference) |
|---|---|---|
| 1: fine layers (no mask) vs first grain | 7 / 8 vs 6 / 6 | 6 / 6 vs 4 / 8 |
| 2: film mode vs first grain | 8 / 8 vs 5 / 6 | 7 / 6 vs 4 / 7 |

Both caught the control (lowest scores). Fable's caveat: at fit-to-screen the film mode's sky
grain is about 57% of the Lightroom reference's (film-accurate), while its shadows are stronger.
Not possible in darktable's grain module and left undone: a Gaussian noise source (its simplex
noise is flat-topped) and a small colour-grain component.

## Shaded faces (2026-09-30)

A sunlit face reached the L* 65 target at +0.22 EV and left a second, shaded face near black
(L* 8-15); the preset's curve toe roughly halves L* at the bottom. Fixed with the multi-face
exposure rule (RULE 3) and a tone-equalizer lift standing in for Shadows +19.

## Consult round 2: colour grading and layering (2026-09-30)

After picking half-strength calibration "by a wide margin", the photographer asked for "another
round of consult on the color grading and layering". Two blind reads (outside model family, Fable
subagent; same brief with the stack dump and measurements, no hypothesis). Each point was settled
by a render test where one existed, grain off, exposure fixed:

| point raised | test | result | status |
|---|---|---|---|
| Shadows +19 carried twice; black floor floats | tone-equalizer shapes, 5 frames | old shape (bands -7..-2 EV, up to +0.9 EV): L* p2 valley 14.4, flower 7.9, cafe 7.1. New shape (-5..-1 EV, up to +0.4 EV): 10.2, 5.1, 4.6 (refs 1.5-7.5). Shaded selfie face -3 L* | adopted; the old shape stays as a per-photo rescue for a second face in shade (RULE 3) |
| split toning belongs after the curves | position test, then an 8-frame strength/hue sweep | the refs' darkest 1% carry the split tint (blue/green 0.61-0.77); before the curves ours stayed cyan (0.96) whatever the tint. After the curves, C 0.112 at hue 79: near-neutral shadow a*/b* +0.55/+2.91 (refs +0.34/+2.87), darkest 1% blue/green 0.72 | adopted |
| vibrance, saturation, brilliance are extra | all three off | midtone C* 19.0 to 16.5 (cafe), 17.3 to 14.7 (flower); refs 19-21. Shaded face -2.6 L* | kept |
| calibration's chroma loss is an interaction with the curves | calibration off / half / full x curves on / off, 4 frames | the curves do not amplify it (cafe high-chroma: -1.9% with curves, -12.8% without) | ruled out; half strength stays the photographer's choice |
| HSL: colorequal's net response is not the preset's | net response on a chart | sky blues desaturated to 0.78, cyan boosted 1.27 | fixed: `colorzones` (LCh, after the curves) |
| curve composition order | black endpoint | master then channels gives (7, 9, 9) at black, matching the refs' floor (L* 2-5) | confirmed as built |
| sigmoid hue preservation 30-50% (film-like hue drift) | none | taste | open (`hue_preservation`) |

Full auto-exposed set, 8 frames: near-neutral shadow a*/b* +0.23/+1.65 before, +0.35/+2.86 after
(refs +0.34/+2.87). Balance -17 and calibration shadow tint +5 have no direct darktable control;
calibrating the split tint to the references' measured shadows absorbs them.

## Sky grain (2026-09-30)

The photographer, on the two-layer film grain: "much better but still missing somththing compared
to the fuji superia 400: sky". Sky tiles, `sky_grain.py`, lake frame (8140 px) against three
Superia X-TRA 400 scans (5390-5608 px):

| | 100%: amp / lag-1 / skew / HF share | fit to 2250 px: amp / lag-1 |
|---|---|---|
| Superia X-TRA 400 | 2.2-5.5 / 0.54-0.70 / -0.14..-0.20 / 0.19-0.36 | 2.7-3.4 / 0.30-0.60 |
| Lightroom reference (3949 px) | 7.4 / 0.71 / 0.00 / 0.15 | 6.1 / 0.44 |
| two_layer, sharpen 1.0 / 0.6 (the version seen) | 5.9 / 0.64 / -0.05 / 0.25 | 3.5 / 0.13 |
| two_layer, sharpen 0.7 / 1.3 (default now) | 6.3 / 0.62 / -0.05 / 0.28 | 3.7 / 0.13 |
| sky_specks | 5.2 / 0.58 / -0.17 / 0.32 | 3.0 / 0.13 |
| coarse_sky | 4.5 / 0.71 / -0.12 / 0.20 | 3.4 / 0.29 |

The measurable gap is size at viewing scale: 35mm grain is about 1/2000-1/3600 of the frame
width, the fine layer about 1/5800, so fit to screen it becomes pixel hiss. Adding a coarse sky
layer at low strength on top of the fine one barely helps (lag-1 0.14-0.18 at screen); the coarse
field has to carry the sky. Judged blind (results in SKILL.md RULE 4): the outside-family judge
ranked two_layer first twice, the Fable judge ranked coarse_sky first. The disagreement is 100%
crispness against fit-to-screen structure, which only the viewer's use settles. Grain strength
on skin and bright walls did not rise with coarse_sky (face L* 70-85 residual at 100%: 5.9, two_layer 7.5).
Not possible with darktable's grain module: a colour component in the grain (Superia carries
chroma at 0.36-0.47 of the luma amplitude, red channel noisiest); the module changes Lab L only.


## Split toning on near-neutral pixels only (2026-09-30, the photographer's option A)

The photographer on the round-2 selfie: "The first is color accurate, yours is not" (blue eyes in
the reference, olive in the render), and round-2 faces "too ruddy". An ablation on the selfie (EV
fixed, grain off) put split toning at +5.4 C* and +6 b* on the lit iris and +7 b* on shaded skin;
the outside read's 2x2 put the round-1-to-2 split change at +3.3 C* on shaded skin (the HSL module swap +1.4).
The tint was calibrated on near-neutral shadows only (pixels with output C* < 12), so it now
carries a Lab chroma mask, full to C* 8 and none from C* 16:

| test | result |
|---|---|
| synthetic chart, exaggerated tint | patches at C* 0-4 get the identical tint masked or not; C* 12 about half; C* 20-30 none (unmasked: up to +24 b* on blue) |
| selfie, full size | iris b* +28.8 to +23.0, C* 35.0 to 29.6 (equal to split off); shaded cheeks b* -6 to -7; sunlit snow unchanged; sky C* 31.7 to 34.8 |
| 8 frames, near-neutral shadow a*/b* | masked +0.77/+3.11, unmasked +0.40/+2.86, references +0.34/+2.87: the shift is selection (warm pixels the mask no longer tints stay under C* 12); true neutrals get the same tint |
| 8 frames, midtone chroma (L* 25-75) | up to +2.4 where blue water or sky had been pulled toward grey by the yellow tint |

Evidence: `work/splitmask/` and `work/eyes/ablate/` in the development project.

## White balance per photo and the camera's look table (2026-09-30, options B and C)

**B.** `auto_wb` solves colour calibration's custom illuminant so a neutral in the main light reads
a* = b* = 0 on darktable's plain render, then moves `strength` of the way from as-shot. Strength 0
reproduces darktable's default exactly (custom illuminant at darktable's applied x/y: mean pixel
difference 0.000 on daylight, black-body and custom branches). On the selfie with sunlit snow as the
neutral (look with A on): iris C* 29.6 (A alone) to 23.3 at strength 0.5 and 16.9 at 1.0; lit-skin
C* 28.7 to 20.5; sky b* -34 to -44. The iris still reads olive-grey at every strength: white balance
alone does not make it blue. Automatic neutral picking was reliable only on snow scenes (it chose a
haze band on the selfie and lost a cafe's white wall to the sky rule), so `--wb auto` is experimental.

**C.** The phone's DNG look table (ProfileLookTable, 72 hue x 64 sat x 32 value, applied offline as the
DNG SDK does) is not the cause of the olive iris: same hue (54 deg), chroma 13.3 to 15.5. It cuts
lit-skin chroma about 30% and turns the sky bluer. darktable's lut3d cannot host it in its proper,
scene-linear place (input clipped to 0-1, no DOMAIN_MAX), so it is not in the stack. Detail and the
open questions are in the development notes (not published).

**D.** Eye colour is a per-photo retouch, not part of the look: the user-invoked [[iris-colour]] skill.
Evidence for all three: `work/wb/`, `work/looktable/`, `work/iris/` in the development project.

## Snowfield detail: the highlight hold on landscapes (2026-10-01)

The photographer: "the Snowfeilds in the landscape shots have lost almost all their detail.
Denerally though round 3 is better." Three frames: a valley under a snow summit (+1.70 EV, the
median rule lifting a dark floor) and two snow peaks (+0.70 EV). Detail is the standard deviation
of an L* band-pass on snow masks eroded past the snow/rock edges (12, 36, 72 px): lines DoG 1-4 px,
drifts 2-12 px, relief 6-24 px (what survives at screen size). Uneroded masks measured mostly the
edges. Grain swamps the 1-4 px band, so the ablations below are grain-off renders.

Cause: the look puts bright neutrals 4-5 L* higher than plain darktable at the same exposure
(peak: 83.3 vs 87.5), into the tone mapper's shoulder; on the valley the summit sat at L* 93.

Rejected: an exposure cap on bright near-neutral areas (L* > 70, C* < 12). The mask took clouds
and pale sky as well as snow; on a flower frame, clouds alone pulled +1.34 to +0.63 EV (median L*
47.5 to 30.9), and on the valley the cap was set by clouds.

Kept: a tone equalizer cut on its 0 EV band, after the exposure is chosen, frames without faces
only. Strength (grain off; L* p50 / lines / drifts / relief):

| | plain darktable | round 3 | hold -0.25 | hold -0.5 |
|---|---|---|---|---|
| peak A snowfield | 80.9 / 0.49 / 0.81 / 0.74 | 85.9 / 0.27 / 0.52 / 0.52 | 83.8 / 0.30 / 0.60 / 0.59 | 81.3 / 0.33 / 0.68 / 0.68 |
| peak B snowfield | 83.3 / 0.49 / 0.79 / 0.73 | 87.5 / 0.29 / 0.52 / 0.50 | 85.0 / 0.33 / 0.60 / 0.59 | 82.4 / 0.38 / 0.69 / 0.68 |
| valley summit | 91.3 / 1.08 / 1.12 / 0.60 | 93.6 / 0.52 / 0.69 / 0.41 | 92.1 / 0.60 / 0.82 / 0.51 | 90.3 / 0.70 / 0.97 / 0.61 |

A shaded snow patch (L* 51 plain) sits near -1 EV on the tone equalizer's scale and did not move.
The remaining loss in lines is the look's softening and dehaze (both from Lightroom).

Mask, as its own instance at -0.5 (sky change 5-40 px from the snow edge, peak B / peak A, L*; drifts on peak B):

| mask (diameter %, edges refinement, diffusion) | sky near snow | drifts |
|---|---|---|
| soft 5 / 1 / 1 (the shadow lift's; first try) | -5.04 / -3.60 (far sky -1.1 / -0.1): halo | 0.69 |
| medium 3 / 7 / 3 | -3.85 / -2.57 | 0.70 |
| strong 2 / 20 / 5 | -2.02 / -1.14 | 0.70 |
| **2 / 100 / 5 (kept)** | **-0.17 / +0.21** | **0.69** |
| guided filter 2 / 500 / 5 | +0.08 / +0.36 | 0.67 (lines 0.38 to 0.35) |

Round 4, delivered (grain on), relief round 3 to round 4: peak A 0.55 to 0.72, peak B 0.54 to
0.71, valley summit 0.41 to 0.62. Snow L* 86-88 to 81-82, snow chroma 2.7-3.6 in both. Exposures
equal round 3's; the frames with faces carry no hold (sidecars identical; two pixel-identical, the
third 0.4% of pixels within 6 levels, darktable's run-to-run noise). Clouds and a pale sunset sky
went about 5 L* darker; mid-tones moved under 0.4 L* on average. The photographer: "4 is much better."
Scripts: the development project's `work/snow/` (`hold_full.py`, `hold_mask.py`, `review_sheets.py`).
