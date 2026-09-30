---
name: darktable-editing
description: Drive the locally installed darktable headlessly to grade a photo - exposure, white balance, shadow/highlight recovery, contrast, vibrance, local contrast, sharpening - by writing XMP sidecars with encoded iop module parameters and exporting with darktable-cli. Use whenever a photo needs tonal or colour correction, lighting cleanup, or batch grading, or whenever darktable, darktable-cli, XMP sidecars, or iop params come up. Contains the param encoding, the modversion trap, and the measurement loop that makes this verifiable instead of guesswork.
allowed-tools: Bash, Read, Write, Edit
---

# darktable headless grading

Local install: **darktable 5.4.1**, `/usr/bin/darktable-cli`. Verified working 2026-09-02.
For compositing, layers and masks use [[gimp-image-editing]] instead; darktable cannot composite.

## What already exists (surveyed 2026-09-02, nothing does the whole job)

Check this list before building; do not re-survey from scratch.

| Project | What it actually does | Useful here |
|---|---|---|
| `w1ne/darktable-mcp` | library management: ratings, film rolls, viewing | no editing |
| `YaddyVirus/darktable-mcp` | its own Pillow/rawpy processing, writes XMP for interop | does not drive darktable's engine |
| `wmakeev/darkroom-xmp-tools` | edits params in existing XMPs, JavaScript | right idea, wrong language, still needs the structs |
| `dtlapse` (PyPI) | timelapse exposure ramping | **its `XCoder` is the correct codec**, reused below |
| `ungive/darktable-python` | read-only library/DB inspection, early stage | no param writing |
| Lua API | styles, export, history stack, ratings | **cannot set iop params** |

So: the codec comes from dtlapse's approach, the struct definitions come from darktable's own
source, and the modversions come from the installed build. That is the whole reuse story.
Lua API manual and other docs: <https://www.darktable.org/resources/>

## RULE 1. The invocation

```bash
darktable-cli IMAGE [SIDECAR.xmp] OUTPUT.jpg \
  --core --configdir /scratch/dtcfg --library :memory: \
  --conf plugins/imageio/format/jpeg/quality=95
```

- **Always pass `--configdir` pointing at a scratch dir.** Never touch the user's
  `~/.config/darktable`. A stale lock there stops darktable dead.
- `--library :memory:` for exports, so concurrent runs cannot deadlock on the DB.
- A JPEG round-trip with no sidecar is **effectively lossless** (measured mean abs diff 0.03),
  and output dimensions are preserved exactly. darktable will not silently recrop or rescale;
  verify anyway with an NCC check at identical coordinates.
- Export takes roughly 6 s for a 12 MP frame, so a 4-variant sweep is cheap. Sweep, do not guess.

## RULE 2. Never hand-write an XMP. Start from one darktable generated.

A hand-rolled sidecar fails **silently**, logging only:
`found auto_presets_applied but there was no history`, and the export comes out unedited.

The required scaffolding is easy to get wrong: `darktable:xmp_version`,
`darktable:iop_order_version`, `darktable:raw_params`, a `darktable:masks_history` element,
`blendop_version="14"` and the matching default `blendop_params`. Registering the XML
namespaces matters too: generic `ns0:`/`ns1:` prefixes are rejected.

Get a real one instead, then inject into it:

```bash
darktable-cli work/img.jpg work/_probe.jpg \
  --core --configdir $CFG --library $CFG/lib.db --conf write_sidecar_files=TRUE
# writes work/img.jpg.xmp with the base stack (colorin, colorout, gamma, flip)
```

`scripts/dt_apply.py` does this, appends modules to the history `rdf:Seq`, bumps
`history_end`, and strips the now-stale `history_basic_hash` / `history_current_hash`.

## RULE 3. Param encoding

`darktable:params` is either **raw hex of the little-endian C struct**, or
**`gz` + 2-digit factor + base64(zlib)** for anything long.

```python
def decode(b): return zlib.decompress(base64.b64decode(b[4:])) if b.startswith('gz') \
                      else binascii.unhexlify(b)
def encode(raw):
    c = zlib.compress(raw, 9)
    return f'gz{min(99,max(1,len(raw)//len(c)+1)):02d}'+base64.b64encode(c).decode() \
           if len(c) < len(raw) else binascii.hexlify(raw).decode()
```

Struct field names, order, ranges and defaults come from `src/iop/<module>.c` in darktable's
source, where the introspection comments carry them:

```c
float contrast;  // $MIN: -1.0 $MAX: 1.0 $DEFAULT: 0. $DESCRIPTION: "contrast"
```

**Verify the struct before trusting it**: decode a blob from a shipped style and check the
known defaults land in the right slots. For `colorbalancergb` the tell-tales are
`shadows_weight=1.0` at [12], `highlights_weight=1.0` at [14], `mask_grey_fulcrum=0.1845` at
[28], `grey_fulcrum=0.1845` at [30], `saturation_formula=1` (int) at [32]. If those line up,
the field map is right.

## RULE 4. modversion comes from the INSTALLED build, not GitHub master

Master runs ahead of the release. Observed here: `hazeremoval` is modversion **2** in the
installed 5.4.1 but **3** on master. A wrong modversion makes darktable run legacy conversion
on garbage or drop the module.

The authoritative local source is the shipped styles:

```bash
python3 scripts/dt_probe_modules.py     # dumps operation, modversion, sample params
```

Verified for 5.4.1: `exposure` 6, `colorbalancergb` 5, `bilat` 3, `hazeremoval` 2,
`sharpen` 1, `filmicrgb` 6, `sigmoid` 3, `diffuse` 2, `colorequal` 4, `atrous` 2.

`/usr/share/darktable/styles/*.dtstyle` is also a library of **valid, version-correct example
blobs** to harvest and adapt, including `examples_*` presets for local contrast, dehaze,
sharpening and saturation.

## RULE 5. Grade against measurements, not vibes

Screenshots lie about a half-stop. Track this metric set before and after every variant:

| Metric | Catches |
|---|---|
| L* percentiles p5 / p50 / p95 | shadow depth, midtone placement, highlight roll-off |
| R-B on **neutral** patches (pavement, white shirt) | colour cast; 0 is neutral, negative is cool |
| `crushR` = % of red at 0 | shadow crush |
| `clipR` = % of red at 255 | highlight clipping |
| **`skinBlown`** = % of face pixels with R >= 250 | blown skin, the one that catches over-brightening |
| Laplacian variance | acutance, so sharpening can target the original rather than exceed it |

`scripts/dt_measure.py` prints all of it in one line per image.

### The colorbalancergb contrast trap

`contrast` pivots on `grey_fulcrum` (0.1845 linear). On a frame where most pixels sit **below**
that fulcrum, a positive contrast pushes them all down: measured `crushR` going
**1.33% to 7.10%** at only `contrast=0.06`, while the midtone median still rose. The median
looked fine and the shadows were dying.

Fixes, in order of preference:
1. Lift the black point with `exposure(black=-0.004)`. A negative black lifts. This alone took
   `crushR` to 0.00% and L* p5 from 3.5 to 9.4.
2. `shadows_Y` and `brilliance_shadows` positive to open shadows without desaturating them.
3. Leave `contrast` at 0 on a dark-backdrop scene; it is rarely what such an image needs.

### Protecting skin

Brightening a group photo blows faces before anything else looks wrong. `highlights_Y=-0.05`
plus `brilliance_highlights=-0.05` pulled `skinBlown` from 23.2% back to 8.7%, **below the
original 10.8%**, while keeping the shadow recovery.

## Worked example: flat, cool, under-canopy group photo

Diagnosis from measurement: neutrals cool by 5 to 17 levels (blue cast, strongest in
highlights, so a gain-type cast), L* p5 = 3.5 with 1.33% crushed red, highlights with headroom.

```python
mods = [
  I.exposure(black=-0.004),                                   # stop the shadow crush
  I.colorbalancergb(vibrance=0.10, saturation_global=0.03,
                    shadows_Y=0.06, brilliance_shadows=0.20,  # open shadows
                    highlights_Y=-0.05, brilliance_highlights=-0.05,  # protect skin
                    highlights_H=40.0, highlights_C=0.02),    # warm the highlights: WB fix
  I.bilat(detail=0.15),                                       # gentle local contrast
  I.sharpen(2.0, 0.15, 0.5),                                  # restore acutance
]
```

Result: shadows L* p5 3.5 to 9.0, midtones 31.4 to 36.9, neutral R-B -17.2 to +0.1,
crushed red 1.33% to 0.01%, blown skin 10.8% to 8.8%, acutance 364 to 414.

A **gain-type cast** (scaling with brightness, as a wrong white balance does) is corrected in
the `highlights_*` group, which is multiplicative. An additive cast belongs in `global_*`.
`_H` is hue in degrees (40 is orange), `_C` is how much of it to add; keep `_C` near 0.02.

Sharpening a quality-40 JPEG: aim to **match** the original Laplacian variance, not beat it.
Amount 0.30 already overshot 364 to 514 and starts amplifying compression artefacts.
Check `magick identify -verbose f.jpg | grep -i quality` first; a low-quality JPEG has little
to recover and raw would be far better input.

## Scripts

- `scripts/dt_iop.py` - param builders: `exposure`, `colorbalancergb` (all 33 fields by name),
  `bilat`, `sharpen`; plus the codec.
- `scripts/dt_apply.py` - generate the base sidecar, inject modules, export.
- `scripts/dt_measure.py` - the metric suite above.
- `scripts/dt_probe_modules.py` - dump modversions and sample blobs from the installed styles.

```bash
python3 scripts/dt_probe_modules.py                 # confirm modversions for THIS build
python3 scripts/dt_measure.py in.jpg                # diagnose before deciding anything
# edit a stack, sweep 3-4 variants, measure each, then emit the winner
python3 scripts/dt_measure.py in.jpg out.jpg        # confirm every metric moved the right way
```


## RULE 6. darktable-cli's exit code proves nothing

Probed on 5.4.1 with sidecars built by these scripts:

| Fault injected | exit | stderr | output |
|---|---|---|---|
| modversion 99 | 0 | silent | pixel-identical to the no-edit render |
| unknown operation | 0 | one `cannot get iop-order` line | pixel-identical to no-edit |
| wrong param length (8 B for the 24 B exposure struct) | 0 | silent | **garbage** (mean abs diff 95.6) |

So a zero exit, a written file, and even a plausible-looking image are all compatible with the
edit never having applied. Two guards close this:

1. **Length-check every blob before encoding.** `dt_iop.SIZES` maps `(op, modversion)` to the
   exact byte count: exposure v6 = 24, sharpen v1 = 12, bilat v3 = 20, colorbalancergb v5 = 132.
2. **Compare the export against the no-edit render.** `base_sidecar()` returns that render
   alongside the base sidecar; if a non-empty module stack leaves the pixels identical, the
   stack did not apply. `export()` raises on that.

## RULE 7. Never point workdir at the image's own directory

darktable's GUI convention keeps an **edited** history at `<image>.xmp`. Treating whatever sits
there as a pristine base silently carries all of its modules into the next stack, so a
"no sharpen" variant still sharpens. On this machine `p5.jpg.xmp` is exactly such a file:
`history_end="8"`, carrying exposure, colorbalancergb, bilat and sharpen.

`base_sidecar()` now refuses that directory outright, copies the image into a scratch workdir,
and snapshots darktable's own output to `<name>.base.xmp`. Pristine by construction beats
trying to detect contamination after the fact, which a history-length heuristic gets wrong:
that file has exactly 8 entries, the same as a legitimately deep base.

## Self-test

`python3 ~/claudestuff/skills/photo-editing/scripts/selftest.py` exercises every guard above
plus a known-affine geometry round trip. Run it after any change to these scripts.
