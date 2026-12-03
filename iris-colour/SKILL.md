---
name: iris-colour
description: Optional, user-invoked retouch. Recolour a person's irises in a finished photo to the eye colour measured in a reference photo of the same person, on the photo's own pixels (lightness, texture, pupil and catchlight kept; only colour moves inside a soft iris mask), composited by GIMP through feathered ellipses and checked for containment. Invoke with /iris-colour, giving the photo to fix and one or more reference photos where the eyes look right.
disable-model-invocation: true
allowed-tools: Bash, Read, Write, Edit
---

# iris-colour (user-invoked)

An optional step after a grade, for when a person's eye colour comes out wrong and the photographer
wants it corrected. It exists because of a real case (2026-09-30): blue-grey irises in a low-sun
selfie rendered olive. The cause was the light and the look's amplification of warm, low-chroma
tones, not a fault one global setting could undo (see [[filmgrain-1]] calibration.md).

**First check whether the light explains the colour.** On that selfie, forcing the reference's
daylight blue (absolute mode, strength 0.5-1.0) looked wrong to the photographer: "makes me look like
im from arakis and this is probably a artifact from the red and orange late sunset light." The
measurement agreed: carried into the sunset light against the white of the eye, the reference eye
colour came out at a*/b* +13.4/+16.9, and the iris already sat at +12.3/+18.7. So the default is
`--mode relative`, which keeps the scene's light and writes nothing when the iris already matches
(planned shift under 3 a*b*). Use `--mode absolute` only when the photographer wants the
daylight colour regardless of the light, and show it to them before keeping it. Load the parents
first: [[photo-editing]] (RULE 2 sends masked regional edits to GIMP) and [[gimp-image-editing]]
(composite guards).

## RULE 1. The colour comes from a reference of the same person

Never pick an eye colour by hand, by memory or by guess, and never generate one. The target colour
is measured from the irises in `--ref` photos where the eyes look right (several references are
pooled by median). The photographer chooses the references; this skill only measures them.

## RULE 2. Real pixels, lightness untouched

Only a* and b* change, inside a soft mask; L* stays, so the iris texture, pupil, catchlight and grain
are the photo's own. The variation inside the iris is kept and rescaled to the reference's spread.
GIMP composites the recoloured layer through one feathered ellipse per iris and saves an `.xcf` with
the layer mask, so the edit can be inspected and adjusted by hand.

## RULE 3. Verify before showing anyone

The script runs `gimp-image-editing/scripts/verify_edit.py` (every changed pixel must lie in the
eye boxes; threshold 18 levels because re-encoding moves untouched pixels by up to 15) and measures
each iris before and after. Then look at `OUT.iris_sheet.png` at 400% and at the face at 100%: a
grey or blue halo on the lids means the mask learnt skin.

## Use

```bash
python3 ~/.claude/skills/iris-colour/scripts/iris_match.py PHOTO.jpg --ref GOOD1.jpg [--ref GOOD2.jpg] \
    --out PHOTO_eyes.jpg [--face N] [--ref-face N] [--strength 0.8] [--mode absolute|relative]
```

- `--face N` picks the face left to right (0 = leftmost); default the largest. Same for `--ref-face`.
- `--mode relative` (default) measures the reference iris against the reference's sclera and
  re-bases it on the target's sclera, which keeps the target's light: in warm light the iris stays
  warm. If the planned shift is under `--min-shift` (3 a*b*), it reports that the iris already
  matches and writes only `OUT.iris.json`. `--mode absolute` uses the reference colour as measured.
- `--strength` 0-1, default 0.8. In absolute mode on the 2026-09-30 sunset selfie: 0.5 warm grey,
  0.8 blue-grey, 1.0 teal-blue, all rejected by the photographer as unnatural in that light.
- Eyes whose iris body is darker than L* 20 are skipped (`--min-iris-L`, `--all-eyes` to force): a
  shaded eye has too little contrast and the mask spilled over the whole eye opening.
- Never overwrites the input. Writes `OUT`, `OUT.xcf`, `OUT.iris.json` (pupils, radii, colours
  before, goal and after, verification), `OUT.iris_sheet.png` and `OUT.iris_changes.png`.

## How it finds the iris

1. YuNet face and eye points (model from [[filmgrain-1]]'s `faces.py`, SHA-256 checked).
2. Pupil in two stages: the darkest iris-sized disc within 1.4 R0 of the eye point (YuNet can miss by
   about one iris radius), then the darkest pupil-sized disc within 0.6 R0 of that (lashes pulled the
   first stage 8 px sideways). R0 = 0.040 x face-box width.
3. Limbus radius where lightness rises fastest within 25 degrees of horizontal (lids cover the rest).
4. Mask: Mahalanobis similarity in L*a*b* to the iris body sampled at 0.35-0.75 R within 25 degrees
   of horizontal, a hard gate on anything more than 10 L* brighter than the body, a radial limit at
   the limbus, and a small blur.

## Traps found building it

- EXIF Orientation: OpenCV applies it, GIMP does not. The script refuses rotated files; make an
  upright copy with `magick IN -auto-orient COPY`.
- Under warm light the lids and the iris share a* and b*; only lightness separates them. A body
  sample that reaches the lids teaches the mask skin and leaves a pale halo.
- With a small edit, JPEG re-encoding noise elsewhere in the frame can exceed the default 12-level
  verify threshold and fail containment for pixels the edit never touched.
- Pooled reference colour carries the reference's own grade (the Filmgrain_1 references have
  cyan-tinted whites); that is the look the photographer accepted, so it is the target.
