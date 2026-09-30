# The colorcet lessons

Worked out once, at real cost, while designing the house palette against Peter Kovesi's
*Good Colour Maps: How to Design Them* (arXiv:1509.03700, and colorcet.com). Each one is here
because something failed without it.

## 1. Lightness is the primary channel. Hue is secondary.

Kovesi's central finding: *"The most important factor in designing a colour map is to ensure
that the magnitude of the incremental change in perceptual lightness of the colours is
uniform."* A categorical palette separated mainly by hue has almost no lightness increment
between slots, so it survives on screen and dies in print.

**No standard colour-vision check catches that**, which is why greyscale is a first-class view
here and not an afterthought. Two measured cases:

- A theme-derived palette the house one replaced had a worst case of **dE 1.1**: blue and
  crimson printed as the same grey, and every colour-difference check had passed it.
- A widely used default blue / orange / aqua palette (`#2a78d6`, `#eb6834`, `#199e70`) passed a
  popular validator whose checks (CVD separation, a normal-vision floor, contrast, chroma, a
  lightness band) include no greyscale test. Measured here: orange and aqua are **dE 1.7**
  apart in greyscale, and all three sit within 0.1 of each other in lightness. It shipped on
  real charts.

The house slots are spaced about 0.18 apart in OKLab lightness, across the range that still
clears 3:1 contrast on white.

## 2. Build a stimulus and look at it.

Kovesi's sine-ramp image exists because numbers alone do not tell you whether a colour map
works. `cet.py diagnostic` is the categorical analogue: it draws the **actual marks at their
actual size** (2.2 pt lines, 7.5 pt markers, bars, a scatter cluster) and repeats them under
protanopia, deuteranopia, tritanopia and greyscale. Run it after any palette change. It is what
caught the palette the house one replaced.

## 3. Test the hard case, not the easy one.

The diagnostic plots series whose values cross and run close together. Where lines are far
apart, position alone identifies them and colour is redundant. The palette only does work where
they converge.

## 4. Do not fix separation by turning up chroma.

Kovesi's rainbow warning applies to categorical palettes too: *"the vivid colours may make you
segment regions in your data on the basis of the colours in the map rather than the structure
in your data."* Chroma is capped (the check warns above 0.20; the designer stays at 0.16).
Separation comes from lightness.

## 5. dE is optimistic for thin marks.

From the same paper: CIELAB-family spaces are *"only designed to be perceptually uniform at very
low spatial frequencies."* A 2 pt line and a 7 pt marker are high spatial frequency, so every dE
number **overstates** what a reader gets. Two consequences, both adopted: marks are drawn at
2.2 pt and 7.5 pt rather than the minimum, and a pair near a threshold is treated as failing it.
That is why the pass mark is 15 while a common validator's target is 8.

## 6. Hue adjacency is a separate requirement from dE. This is where a first attempt failed.

Slot 1 was originally a dark violet, `#290088`, hue 280. That palette **scored better** than the
final one (worst case 18.8 against 17.3) and cleared every threshold, because a large lightness
gap carried the separation. In use it failed anyway: against slot 2's hue of 241 the two are
only **39 degrees** apart, and both read as "dark blue-ish".

Why the measurement missed it: **where two series run close together in VALUE they occupy the
same screen position, so lightness cannot separate them and hue must do all the work.** dE
folds lightness and hue into one number and cannot express that. Slot 1 moved out of the blue
family, for a cost of 1.5 dE. **Rule: check hue adjacency as well as dE, weighted by how often
the series cross.** The check fails a pair under 40 degrees and warns under 60. `selftest` keeps
that violet palette as a regression case: it must keep failing on hue while scoring 18.8.

The same failure, from the other direction: two brand colours, a periwinkle and a purple, sat
side by side in a campaign graphic and were called hard on the eyes next to each other. Same
hue family, adjacent on the page.

## 7. A validator's own coherence band can create a defect it cannot see.

The house palette carries one deliberate, documented failure against a popular validator: slot
1 sits outside the lightness band of 0.43 to 0.77 that the validator enforces for its own
reference palette's visual coherence. Obeying the band drops the worst case from 17.3 to 12.1
and puts two similar blues on screen, which is precisely the near-isoluminance Kovesi warns
against. Contrast against the surface, which is what darkness actually risks, passes
comfortably. **Do not "fix" this failure.** This skill does not enforce a lightness band.

## 8. Know what does not transfer, and do not stretch it to fit.

Kovesi's results on perceptual flat spots hiding features, and on diverging-map symmetry, govern
**continuous** maps. Nothing in a categorical palette encodes magnitude by colour, so those
findings are out of scope for the three slots. They apply the moment a chart uses a sequential
or diverging scale: then use a CET map (`reference/maps.md`) and test anything new with `ramp`.

## 9. Marker rings were tested and rejected.

A white ring around markers is the standard device for separating overlapping marks. At three
series and this mark size it read as visual noise and made the chart more confusing, so there
is none. A tested negative, not an oversight.

## 10. Grey cannot carry a series, and one colour must mean one thing.

A chart once drew its main series in `#52514e`, a warm grey with chroma 0.005. It fails outright
as "reads as grey", and the same grey family was simultaneously de-emphasising the reference
bars, so one colour meant two different things. Greys are reference-only: chance baselines,
thresholds, gridlines. The lightest grey that may carry a reference mark is about 3.5:1 on the
surface; anything lighter is chrome only.

## 11. Ordered steps need real steps.

Three alpha levels of one grey were indistinguishable as an ordinal ramp. `cet.ordinal()` takes
equal lightness steps from a sequential CET map, only within the part that stays visible on the
page, and refuses to return steps closer than dE 10.

## How the numbers are computed

Colour difference is Euclidean distance in OKLab, times 100. Colour-vision deficiency uses the
Vienot 1999 / Brettel LMS projections; greyscale is Rec. 709 relative luminance. This reproduces
every separation figure recorded when the house palette was designed, to the decimal, and
`python3 scripts/cet.py selftest` fails if it ever stops doing so.
