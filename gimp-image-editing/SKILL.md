---
name: gimp-image-editing
description: Drive the locally installed GIMP 3.x headlessly from Python to do real pixel edits - face/eye swaps between two shots of the same scene, compositing, layer masks, tonal matching, batch edits. Use whenever an image edit must preserve actual photographic pixels rather than regenerate them (AI generation changes faces), or whenever GIMP, script-fu, python-fu, layer masks, or headless image compositing come up. Contains the GIMP 3 batch invocation and the API traps that cost real time to find.
allowed-tools: Bash, Read, Write, Edit
---

# GIMP 3.x headless image editing

Local install: GIMP **3.2.4**, `/usr/bin/gimp-console`, Python-Fu via GObject Introspection.
Nothing to install. Verified working 2026-09-02.

## Why this skill exists

AI image generation cannot be used to fix a face: it regenerates every face in the frame.
The only way to keep the real person is to move real pixels from another frame. That is a
GIMP job. The pieces below are the ones that actually work; the traps are the ones that
silently waste an hour.

## RULE 1. The batch invocation

```bash
gimp-console -idfs -c \
  --batch-interpreter python-fu-eval \
  -b "exec(open('/abs/path/script.py').read())" \
  --quit
```

- `--quit` is **mandatory**. Passing `-b "quit()"` instead hangs until timeout: `quit()` is not
  defined in the eval context, GIMP waits on stdin, you kill it at 2 minutes and learn nothing.
- Flags: `-i` no interface, `-d` no data, `-f` no fonts, `-s` no splash, `-c` messages to console.
- `-d` skips loading brushes/gradients/palettes. Fast, but anything needing a brush or gradient
  will fail. Drop `-d` if you need them.
- Pass parameters through **environment variables + a JSON config file**, not through the `-b`
  string. Quoting inside `-b` is a trap.
- Harmless noise on every run, do not chase it: `Welcome to GIMP 3.2.4!`,
  `XMP namespace url not found`, `gimp_flush(): error: Broken pipe` at exit.
- Errors surface as `batch command experienced a calling error` plus a Python traceback.
  Always read the tail of stderr; exit code alone is not enough.

## RULE 2. GIMP 3 is not GIMP 2.10. The API changed.

Most script-fu/python-fu found online is 2.10 and will not run.

| 2.10 style | GIMP 3.2 |
|---|---|
| `pdb.gimp_image_flatten(img)` | `img.flatten()` |
| `Gimp.Context.set_interpolation(...)` | `Gimp.context_set_interpolation(...)` (module level; **`Gimp.Context` does not exist**) |
| `file-jpeg-save` | `file-jpeg-export` |
| `file-png-save` | `file-png-export` |
| `plug-in-gauss` | gone (use GEGL ops) |
| `gimp-drawable-merge-new-filter` | not present in 3.2 |

Other facts worth knowing:
- `Gimp.Drawable.curves_spline` is deprecated but works, and is the reliable way to apply a
  per-channel linear tone map.
- `gimp-drawable-levels` cannot express a slope >1 cleanly, because `high-input` would need to
  exceed 1.0. Use `curves_spline` with several collinear points instead.
- Export procedures take a `GimpExportOptions` argument that can simply be omitted.
- Enums: `Gimp.InterpolationType.{NONE,LINEAR,CUBIC,NOHALO,LOHALO}`,
  `Gimp.TransformResize.{ADJUST,CLIP,CROP,CROP_WITH_ASPECT}`,
  `Gimp.AddMaskType.{BLACK,WHITE,ALPHA,SELECTION,COPY,CHANNEL,ALPHA_TRANSFER}`,
  `Gimp.FillType.{WHITE,BACKGROUND,FOREGROUND,PATTERN,TRANSPARENT,CIELAB_MIDDLE_GRAY}`,
  `Gimp.ChannelOps.{REPLACE,ADD,SUBTRACT,INTERSECT}`.
- Interpolation choice: `LOHALO` when scaling **down**, `NOHALO` when scaling **up**, `CUBIC` general.

**Do not guess an API. Introspect it**, it takes one run:

```python
pdb = Gimp.get_pdb()
p = pdb.lookup_procedure('gimp-item-transform-matrix')
for a in p.get_arguments(): print(a.name, a.value_type.name)
print([x for x in dir(Gimp) if x.startswith('context_set_')])
```

`scripts/gimp_probe.py` does this for a list of names.

## RULE 3. Calling a PDB procedure

Object methods exist for most things (`img.insert_layer`, `lay.transform_matrix`,
`img.select_ellipse`, `mask.edit_fill`). For the rest use this helper, which is the part
people get wrong, because a failed procedure returns a status instead of raising:

```python
def run(name, **kw):
    proc = Gimp.get_pdb().lookup_procedure(name)
    cfg = proc.create_config()
    for k, v in kw.items(): cfg.set_property(k, v)
    res = proc.run(cfg)
    if res.index(0) != Gimp.PDBStatusType.SUCCESS:
        raise RuntimeError(f'{name}: {res.index(0)} {[res.index(i) for i in range(1, res.length())]}')
    return res
```

Property names use hyphens (`run-mode`), so they must go through `set_property`, not kwargs.

## The face-swap / composite workflow

Two shots of the same scene, seconds apart. Someone blinked in the one you want to keep.
Move that person's face from the other frame.

### Step 1. Find the geometry outside GIMP (OpenCV), not by eye

`pip install --user opencv-python-headless` if `cv2` is missing.

Eyeballing landmarks is unreliable, especially with closed eyes. Use ECC:

```python
cc, W = cv2.findTransformECC(target_patch, source_patch, W_init,
                             cv2.MOTION_AFFINE, criteria, mask, 5)
```

- **Mask out the regions that legitimately differ** (eye band, mouth band) so the changed
  expression does not drag the fit. Let hair, brow ridge, nose, jaw, ears and glasses frames
  drive it.
- Seed `W_init` from a global fit when doing a second face in the same pair; identity works
  for the first.
- **Sanity-check by decomposing the affine.** Near-uniform scale, rotation under ~1 degree and
  shear under ~1 degree means a trustworthy fit (camera moved slightly). Large shear means it is
  overfitting or the subject moved: tighten the patch and re-run.
- Reference numbers from a good run: `cc = 0.947`, scaleX 1.0730 / scaleY 1.0724, rot 0.19 deg,
  shear 0.39 deg. A weaker but still usable run: `cc = 0.906`, shear 2.1 deg.
- Verify visually before compositing: warp the source into the target frame and look at both a
  side-by-side and an amplified absdiff heat map. The face interior should be blue except at
  eyes and mouth.

### Step 2. Tonal match, measured on skin only

Compute a per-channel linear map from source to target over the mask area, but:

- **Exclude clipped pixels.** A channel that is 20% clipped at 255 has an artificially small
  spread, and naive mean/std matching then returns a bogus gain (~0.77 observed) that visibly
  flattens the face.
- **Exclude eyes, mouth, glasses, brows and shadows**; keep mid-tone skin only
  (`130 < value < 248` in both images).
- If clipping exceeds ~10% of the region, use **offset only** (gain 1.0) and keep the source's
  own contrast. Typical honest offsets are 4 to 12 levels.

### Step 3. Composite in GIMP, in this order

Order is not optional:

1. `Gimp.file_load` base and source.
2. `Gimp.Layer.new_from_drawable(src_layer, img)`, `img.insert_layer(...)`, `set_offsets(0, 0)`.
3. `Gimp.context_set_interpolation(...)`, `Gimp.context_set_transform_resize(ADJUST)`,
   then `lay = lay.transform_matrix(*m)`.
   **Feed the inverse matrix**: ECC gives target->source, GIMP needs source->target.
   `transform_matrix` returns the transformed item, so reassign it.
4. Tone match with `curves_spline` per channel.
5. **Only now** create the mask. `TransformResize.ADJUST` resizes the layer, so a mask created
   before the transform is the wrong size.
   `mask = lay.create_mask(AddMaskType.BLACK)`, `lay.add_mask(mask)`,
   `img.select_ellipse(REPLACE, x, y, w, h)`, `Gimp.Selection.feather(img, r)`,
   `mask.edit_fill(FillType.WHITE)`, `Gimp.Selection.none(img)`.
6. `gimp-xcf-save` the layered version, then `img.flatten()`, then `file-jpeg-export`
   at quality 0.95.

### Mask geometry

- Keep the ellipse **inside the face silhouette**: never let the feather reach the background
  or a different depth plane, where registration is poor.
- Cover the whole face (mid-forehead to below the chin, cheek to cheek) rather than just the
  eyes. A whole coherent face reads as natural; a partial patch shows a seam.
- **Enclose glasses completely.** A boundary crossing a frame can break the frame line. Widen
  the ellipse until the whole frame is inside, then reduce the feather if space is tight.
- Feather 12 to 16 px at 4000 px wide. Keep the outer hairline, ears and jaw from the base
  image so no edge has to match the background.

## RULE 4. Verify numerically, never by eyeballing a side-by-side

Two adjacent crops of a large photo are genuinely hard to compare, and it is easy to
conclude the mask failed when it did not. Count the pixels:

```python
d = cv2.absdiff(orig, result).max(axis=2)
print('changed:', int((d > 12).sum()))
ys, xs = np.where(d > 12); print('bbox', xs.min(), xs.max(), ys.min(), ys.max())
```

Then confirm the fraction inside the intended box. A good result: ~10k changed pixels out of
12.5M, **99.9% inside the face box**. Anything outside that is JPEG recompression noise.
Also dump the change map as an image: it should be one face-shaped blob on black.

## Scripts

- `scripts/gimp_probe.py` - introspect procedure signatures and enums before writing anything.
- `scripts/align_faces.py` - ECC alignment plus skin-only tonal match; writes the config JSON.
  All box arguments are **X Y W H**, and `--exclude` boxes are patch-local.
- `scripts/gimp_composite.py` - the GIMP-side script; reads `$SWAP_CFG`, does transform, tone
  match, feathered mask, XCF plus JPEG export.
- `scripts/verify_edit.py` - changed-pixel count, bbox, containment fraction, change map.

Worked example, both directions of a swap between two frames:

```bash
python3 scripts/align_faces.py --target p3.jpg --source p2.jpg \
    --patch 1850 1380 320 360 --guess 220 162 \
    --exclude 60 165 160 45 --exclude 70 225 130 55 \
    --ellipse 1908 1496 146 182 --feather 16 \
    --out p5.jpg --cfg cfg1.json
SWAP_CFG=$PWD/cfg1.json gimp-console -idfs -c --batch-interpreter python-fu-eval \
    -b "exec(open('$PWD/scripts/gimp_composite.py').read())" --quit
python3 scripts/verify_edit.py p3.jpg p5.jpg --box 1900 1490 160 190
```

## Tool choice: GIMP vs darktable vs ImageMagick

Gondolin has darktable 5.4.1 (`darktable-cli` is scriptable). Pick by what the job needs:

- **GIMP** - anything with layers, masks, or pixels moved between images. The only one of the
  three that can composite. Use it for face swaps, cloning, healing, selective edits.
- **darktable** (see [[darktable-editing]]) - single-image tonal and color development: exposure, white balance, local
  contrast, denoise, sharpening, lens and perspective correction. **No layers, no compositing,
  no cloning between images**, so it cannot do a face swap. Use it to grade the finished frame
  after GIMP, or to develop raws before compositing.
  Its real advantage is raw headroom, which a quality-40 JPEG does not have, and pushing such a
  file can amplify JPEG artifacts. Check `magick identify -verbose f.jpg | grep -i quality`
  before assuming there is anything to recover.
- **ImageMagick** - crops, resizes, format conversion, contact sheets, and the measurement
  work around an edit. Fastest path for inspection crops and grid overlays.
- **OpenCV** - the measuring instrument, not an editor: alignment, tonal statistics, verification.

Typical pipeline: darktable (develop, only if raw) -> GIMP (composite) -> darktable (final grade).

## Inspection habits that pay for themselves

- Crop at full resolution and upscale 300 to 500 percent to judge a seam. Downscaled views hide
  everything that matters.
- Overlay a labelled coordinate grid on a zoomed crop to read landmark positions directly:
  draw lines every 30 px of a 3x view (10 source px) and annotate with source coordinates.
- Draw the proposed mask ellipse on the target and look at it **before** running the composite.
  Catching a boundary that clips a glasses frame costs one command; fixing it afterwards costs a
  full round trip.


## RULE 5. EXIF orientation: cv2 rotates, GIMP does not

`cv2.imread` silently applies EXIF Orientation. `Gimp.file_load` in NONINTERACTIVE mode does
**not**, and `file-jpeg-export` then strips the tag. Probed on a real Orientation=6 JPEG: cv2
reports the rotated frame, GIMP the stored one. Every coordinate measured with OpenCV would
land in a frame GIMP never sees, and the composite still reports success.

Any phone photo can carry Orientation != 1, so this is routine, not exotic. `align_faces.py`
now refuses such a file and tells you to normalise first:

```bash
magick in.jpg -auto-orient in.jpg
```

The cv2-based scripts all read with `IMREAD_IGNORE_ORIENTATION` so everything lives in the
stored frame.

## RULE 6. An empty selection fills the WHOLE mask

This is the worst silent failure in the toolchain and it is counter-intuitive. GIMP's rule is
**no selection means the whole drawable**. So if `select_ellipse` produces an empty selection
(zero or negative size, or an ellipse entirely off-canvas), `mask.edit_fill(WHITE)` paints the
*entire* layer mask white, the whole warped source layer becomes visible, and the export logs
success. You get the wrong person's whole frame pasted over the base image, with a zero exit code.

Probed on 3.2.4: `select_ellipse(REPLACE, 10, 10, 0, 0)` returns True with an empty selection,
`feather` returns True, `edit_fill` returns True, and the mask reads 1.0 everywhere.

Always check before filling:

```python
non_empty, x1, y1, x2, y2 = Gimp.Selection.bounds(img)[:5]
if not non_empty: raise RuntimeError('empty selection')
```

## RULE 7. libgimp wrappers return False; they do not raise

A PDB calling error comes back as `False` from the Python wrapper, with at most a
`GIMP-Error` line on stderr. `select_ellipse` with a negative width does exactly this. Wrap
every call:

```python
def ok(v, what):
    if v is False: raise RuntimeError(f'GIMP call failed: {what}')
    return v
```

## RULE 8. ECC's inputMask belongs to the SOURCE, not the template

`cv2.findTransformECC(T, S, ..., inputMask, ...)` applies `inputMask` to `S`, the input image,
not to `T`. Exclusion boxes authored in the target-patch frame are therefore applied in the
wrong frame: at the reference scale of 1.073 an eye band at rows 165-210 lands nearer 177-225
in the source patch, leaving part of the eye inside the fit.

Fit twice: once to learn the residual, then warp the mask into the source frame and refit.

```python
cc, Wm = cv2.findTransformECC(T, S, np.eye(2,3,np.float32), MOTION_AFFINE, crit, maskT, 5)
maskS = cv2.warpAffine(maskT, Wm, (W,H), flags=cv2.INTER_NEAREST,
                       borderMode=cv2.BORDER_CONSTANT, borderValue=0)
cc, Wm = cv2.findTransformECC(T, S, Wm.copy(), MOTION_AFFINE, crit, maskS, 5)
```

Also warp the source with `BORDER_CONSTANT`, not `BORDER_REFLECT`, and keep a coverage mask:
reflected pixels are invented, they do not exist in the GIMP layer, and fitting tone on them
trains the correction on pixels the composite never contains.

## What verification cannot tell you

`verify_edit.py` cannot catch a **wrong-direction** transform. A backwards matrix produces a
change that is just as localized as a correct one, so containment looks perfect. Only a
synthetic round trip with a known affine catches it:
`python3 ~/claudestuff/skills/photo-editing/scripts/selftest.py`.

## Drawing graphics natively: text, shapes, filters (verified 3.2.4, 2026-09-20)

GIMP can draw a whole poster headlessly, no SVG stage. Worked example with a reusable
`Poster` class: `~/Documents/DigitalGroundGame/CTA/2026_Defend2026/assets/src/gimp_build.py`
(+ `build.sh`). Payoff over SVG + ImageMagick: the `.xcf` keeps LIVE text layers, one named
layer per element, and non-destructive filters, so a person can retype or nudge by hand.
For flat vector-style art it is NOT less code than SVG; choose it for the editable xcf,
filters/texture, or anything photo-based.

- **Fonts: drop `-f`.** RULE 1's `-idfs` disables fonts and every text call fails. Use `-ids`.
  Startup is a few seconds slower. Names are GIMP's, not fontconfig's: list them with
  `[f.get_name() for f in Gimp.fonts_get_list('Roboto')]` -> `'RobotoCond Black'`, `'Roboto Bold'`.
  `Gimp.Font.get_by_name()` returns None on a miss, it does not raise. Check it.
- **Text:** `tl = Gimp.TextLayer.new(img, s, font, size, Gimp.Unit.pixel())`, then
  `img.insert_layer(tl, None, 0)`, `tl.set_color(Gegl.Color.new('#ffc31d'))`,
  `tl.set_letter_spacing(px)`. Also `set_justification`, `set_line_spacing`, `set_markup`.
- **Text is placed by layer top-left, not baseline.** To place by baseline (and match an SVG
  layout 1:1): `ok, w, h, ascent, descent = Gimp.text_get_extents_font(s, size, font)`, then
  `set_offsets(x, baseline - ascent)`. For right/centre anchoring read `tl.get_width()` AFTER
  setting letter spacing. This reproduced an rsvg-rendered layout with no visible drift.
- **Colours are `Gegl.Color.new('#rrggbb')`** (`gi.require_version('Gegl','0.4')`), for
  `Gimp.context_set_foreground` and `set_color` alike.
- **Shapes = selection + fill.** `img.select_rectangle / select_ellipse / select_round_rectangle /
  select_polygon(op, [x0,y0,x1,y1,...])`, then `layer.edit_fill(FillType.FOREGROUND)`, then
  `Gimp.Selection.none(img)`. Build compound shapes with `ChannelOps.ADD` (a 12-wedge sunburst
  is one layer, one fill). `Gimp.context_set_antialias(True)` first. RULE 6 applies with full
  force: check `Gimp.Selection.bounds(img)[1]` before every fill or an empty selection floods
  the layer.
- **Non-destructive GEGL filters:** `flt = Gimp.DrawableFilter.new(layer, 'gegl:noise-hsv', 'name')`,
  set props on `flt.get_config()` via `set_property('value-distance', 0.09)`, then
  `layer.append_filter(flt)`. It survives `gimp-xcf-save` (reopen: `layer.get_filters()`) and is
  baked in by `flatten()`. List an op's props: `[p.name for p in flt.get_config().list_properties()]`.
  `layer.merge_filter(flt)` makes it destructive. Grain calibration on a flat ground:
  value-distance 0.035 -> stddev 1.0/255 (invisible), 0.09 -> 2.5/255 (subtle print grain).
- **Logos/PNGs with transparent padding:** `src.autocrop(src.get_layers()[0])` on the loaded
  image before `Layer.new_from_drawable`. There is no `plug-in-autocrop-layer` in 3.2.
- **Stacking:** `img.lower_item(l)`, `raise_item`, `lower_item_to_bottom`, `raise_item_to_top`.
- **Export without losing the layered image:** `flat = img.duplicate(); flat.flatten()`, export
  `flat`. Flattening `img` itself after the xcf save is also fine, but duplicate is safer if
  anything else still needs the layers.
- **Stale-output trap:** a GIMP script that dies mid-run leaves the previous PNG in place and
  the wrapper exits 0. Have the wrapper check the output is newer than the script (`-nt`).
- Verify what eyes cannot: grain by patch stddev (`magick -crop ... -format
  '%[fx:standard_deviation*255]'`), live text by reopening the xcf and testing
  `isinstance(l, Gimp.TextLayer)`.
