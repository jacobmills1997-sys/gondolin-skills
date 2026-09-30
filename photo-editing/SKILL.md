---
name: photo-editing
description: Entry point for editing real photographs with local tools on Gondolin - fixing a blink or a bad expression in a group shot, compositing a face or object between two frames, correcting lighting, white balance, shadows or colour, retouching, and batch work. Routes to GIMP for anything that moves pixels between images and to darktable for tonal and colour grading, and carries the order of operations and the verification discipline that keep the result honest. Use whenever the user asks to fix, retouch, clean up, grade, composite or repair a photo, or names GIMP, darktable, ImageMagick, XMP or a face swap.
allowed-tools: Bash, Read, Write, Edit
---

# photo editing on Gondolin

Parent skill. The two children hold the API detail and the traps:
[[gimp-image-editing]] for compositing, [[darktable-editing]] for grading.
Read this first to pick the tool and the order; then read the child you need.

## RULE 1. Never fix a face with AI image generation

Generation re-renders every face in the frame, so the people stop being themselves. Jacob has
stated this requirement directly. Every face and identity fix moves **real pixels** from
another real frame of the same scene. If no such frame exists, say so rather than generating one.

## RULE 2. Pick the tool by capability, not by habit

| Need | Tool | Why |
|---|---|---|
| Move pixels between images: face swap, blink fix, object removal, clone, heal | **GIMP 3.2** | the only local tool with layers and masks |
| Selective edit confined to a region | **GIMP 3.2** | needs a mask |
| Exposure, white balance, shadow/highlight recovery, contrast, vibrance, local contrast, sharpening | **darktable 5.4** | non-destructive, and an XMP the GUI can reopen |
| Develop a raw before anything else | **darktable 5.4** | the only one with raw headroom |
| Crop, resize, format conversion, inspection crops, contact sheets | **ImageMagick** | fastest path |
| Alignment, tonal statistics, verification | **OpenCV** | a measuring instrument, not an editor |

darktable **cannot composite at all**: no layers, no masks between images, no cloning. That is a
capability fact, not a preference. GIMP can grade but has no non-destructive history to reopen.

## RULE 3. Composite first, grade second

Do all GIMP work, then grade the finished frame in darktable. Never the reverse.

A composite joins pixels from two exposures. Grading afterwards applies **one** transfer curve
to the whole frame, so the transplanted region and its surroundings move together and the seam
stays invisible. Grade first and you have graded two source frames separately, so the seam
reappears the moment either is pushed.

Verified on this session's frame: the face swap survived the grade with no seam at 200%.

## RULE 4. Diagnose before deciding anything

Measure first; a screenshot will not tell you a half-stop or a 5-level cast.

```bash
python3 ~/claudestuff/skills/darktable-editing/scripts/dt_measure.py IMG \
    --neutral "x,y;x,y" --faces "x,y;x,y"
```

Sample **neutral** references that ought to be grey or white (pavement, a white shirt, a badge);
their R-B gap is the colour cast. Read L* p5/p50/p95 for where the tones sit, and check
`magick identify -verbose f.jpg | grep -i quality` before promising detail recovery: a
quality-40 JPEG has very little to give back.

## RULE 5. Verify numerically, and look at 100%

Both are required; neither alone is enough.

- **Numerically.** For a composite, count changed pixels and their containment
  (`verify_edit.py`; a good result is ~10k changed pixels of 12.5M with 99.9% inside the
  intended box). For a grade, every metric must move the right way at once, and
  `skinBlown` is the one that catches over-brightening that all the others call an improvement.
- **At 100% or more.** Crop the seam or the face at full resolution and upscale 200-500%.
  Downscaled views hide exactly the artefacts that matter.

Do not trust a side-by-side of two crops from a large photo to tell you whether a mask worked.
That comparison misled me once in the session that produced these skills; the pixel count
settled it immediately.

## The full pipeline, as actually run

Group photo, one person blinking, flat and cool lighting:

1. **Find a second frame** of the same scene, seconds apart. Confirm the person is good in it.
2. **Align** the donor face with OpenCV ECC, masking out eyes and mouth so the differing
   expression cannot drag the fit. Sanity-check by decomposing the affine: near-uniform scale
   with sub-degree rotation and shear means a trustworthy fit.
3. **Composite** in GIMP: transform the donor layer by the inverse matrix, tone-match per
   channel, feathered elliptical mask kept inside the face silhouette. Export, keep the XCF.
4. **Verify** containment numerically, then inspect the seam at 300-500%.
5. **Grade** the finished frame in darktable via an injected XMP sidecar. Sweep three or four
   variants and pick on the metrics, not on impressions.
6. **Verify** the grade, and leave the `.xmp` beside the JPEG so the GUI can reopen the history.

## Choosing the base frame

When two frames are candidates, the better shot is the one where more **people** look good, not
the one that is technically better. A sharper frame with a blinking front-row subject loses to a
softer frame where everyone's eyes are open, because sharpness is recoverable and a blink is not.

Better still: this toolchain makes the choice partly moot. Pick the frame with the best
composition and sharpness, then transplant the good faces into it from the other frame.

## Self-test

The tooling has a deterministic self-test that needs no photographs:

```bash
python3 ~/claudestuff/skills/photo-editing/scripts/selftest.py            # full, uses GIMP
python3 ~/claudestuff/skills/photo-editing/scripts/selftest.py --no-gimp  # guards only
```

23 checks: a known-affine geometry round trip (the only thing that catches a wrong-direction
matrix, which containment checks cannot), plus every rejection path - negative origins,
zero-size and off-canvas ellipses, fully-excluded patches, NaN and out-of-range module
parameters, wrong blob lengths, and sidecar anchors that would otherwise no-op silently.
**Run it after any change to either child skill's scripts.**

## Provenance

Say plainly which pixels were moved and from where. These are photographs of real people; an
edit that changes who is in the frame, or what happened, is not a retouch.
