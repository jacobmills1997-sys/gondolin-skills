# Filmgrain_1: the Lightroom preset and its darktable mapping

Source: the Lightroom Classic 15.5.1 develop settings embedded (XMP, `crs:` namespace) in 10
finished reference JPEGs, extracted 2026-09-29. 89 settings, including all four point curves,
are identical in all 10: that is the preset. The rest vary per photo.

## Preset, verbatim

| Group | Setting | Value |
|---|---|---|
| Point curve (master) | ToneCurvePV2012 | (0,28) (38,48) (86,78) (135,130) (188,185) (255,255) |
| Red curve | ToneCurvePV2012Red | (0,0) (32,8) (48,20) (68,45) (78,61) (116,123) (140,156) (172,192) (255,255) |
| Green curve | ToneCurvePV2012Green | (0,0) (31,10) (47,21) (83,68) (102,100) (116,123) (172,193) (185,205) (255,255) |
| Blue curve | ToneCurvePV2012Blue | (0,0) (26,8) (45,20) (78,61) (104,105) (115,123) (133,149) (172,191) (231,238) (255,255) |
| Basic | Highlights / Shadows / Whites / Blacks | -8 / +19 / +4 / +3 |
| Presence | Dehaze | -10 |
| HSL hue | Red, Orange, Yellow, Green, Aqua, Blue, Purple, Magenta | +8, +4, +4, -2, +22, +10, +10, +10 |
| HSL saturation | same order | 0, 0, -35, +1, 0, -3, -8, -3 |
| HSL luminance | same order | -2, -3, -7, -4, 0, +6, 0, 0 |
| Split toning | shadows hue / sat | 50 / 12 |
| | highlights hue / sat | 176 / 5 |
| | balance | -17 |
| Calibration | shadow tint | +5 |
| | red primary hue / sat | +6 / -9 |
| | green primary hue / sat | +45 / -5 |
| | blue primary hue / sat | -13 / 0 |
| Effects | grain amount / size / roughness | 53 / 54 / 45 (amount 49 on one photo) |
| Detail | colour noise reduction / detail / smoothness | 25 / 50 / 50 (Lightroom's defaults) |

## Per photo in the originals (not part of the look)

Exposure (-0.18 to +0.88), Contrast (-32 or -40), Vibrance (-12 to +23), Saturation (+2 to +12),
white balance, crop, parametric regions, lens profile, vignette (-20 on one shoot only),
sharpening (0 or 3: essentially unsharpened, against Lightroom's raw default of 40).
The two reference shoots differ in source: one edited from camera JPEGs (~4000 px), one from
raws (7295 px).

## Mapping to darktable 5.6.1

| Lightroom | darktable | How the numbers were set |
|---|---|---|
| Point + RGB curves | `rgbcurve`, independent channels, 20 nodes each, placed **after** `sigmoid` (custom module order) | Curves evaluated with the DNG SDK spline (`lrcurve.py`), nodes fitted in linear space (`curvefit.py`). Chart render error: max 1.95 / 0.42 / 0.44 levels (R/G/B) |
| Curve working space | working profile ProPhoto RGB (`colorin`) | Lightroom applies curves in ProPhoto primaries. ProPhoto vs darktable's default Rec2020 changes the look by mean dE 1.0-1.4 |
| Base tone + Contrast -32/-40 | `sigmoid` contrast 1.40 | Blind judge rounds: 1.40 beat 1.25 and 1.10 with both judges |
| Shadows +19 | `toneequal` bands -5..-1 EV (+0.1..+0.4 EV) plus `colorbalancergb` brilliance_shadows 0.07; a second face in shade switches to bands -7..-2 EV (+0.3..+0.9) | lifts lower mids, keeps the black floor (L* p2 in the refs' 1.5-7.5 range); the deeper shape floated blacks on landscapes (consult round 2) |
| Highlights -8, Whites +4, Blacks +3 | not mapped separately | small; sigmoid and the curves cover the range |
| Dehaze -10 | `hazeremoval` -0.08 | estimate |
| HSL | `colorzones` (LCh curves, after the tone curve) | nodes on the preset's band centres measured in Lab (red 37, orange 61, yellow 100, green 135, aqua 197, blue 299, purple 309, magenta 327 deg); hue 0.3 deg per Lightroom unit (estimate), chroma x(1 + sat/100), lightness x(1 + lum/100). The first carrier, `colorequal`, measured net: sky blues desaturated to 0.78, cyan boosted 1.27 |
| Split toning (with balance -17, calibration shadow tint +5) | second `colorbalancergb` instance after `rgbcurve`: shadows C 0.112 at hue 79, highlights C 0.005 at hue 173 | set to the references' near-neutral shadow tint (+0.3 / +2.9) and black tint (darkest 1% blue/green 0.6-0.8); before the curves the blacks stayed cyan |
| Calibration primaries | `primaries` | 0.3 deg of rotation per Lightroom unit (estimate); directions verified on a chart (positive = red to orange, green to teal, blue to purple, as in Lightroom) |
| Colour NR 25 | `nlmeans`, chroma only, strength 50 | chroma/luma residual 0.24 to 0.11 on a night shot (references 0.10) |
| Grain size 54 blur | `blurs` gaussian, sigma 1.41 px at a 6140 px short side, scaled with frame | Adobe: "At sizes of 25 or greater, blue [blur] is added". Amount undocumented: estimate |
| Grain 53 / 54 / 45 | two `grain` instances (fine everywhere, clumps masked to shadows/midtones) + `sharpen` after them | film-like by request; the Lightroom-matched single layer (`grain_for`) stays available. See calibration.md |
| Vibrance / Saturation | `colorbalancergb` vibrance 0.15, saturation 0.05 | per photo in the originals; a middle value. Mean chroma of the results 14.4 vs references 14.9 |
