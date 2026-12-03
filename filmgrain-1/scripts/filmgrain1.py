"""Filmgrain_1: the Lightroom preset found in the reference JPEGs, rebuilt as a darktable 5.6.1 stack.

Every numeric default below either comes verbatim from the preset (crs: values in the
references' XMP) or from a calibration on this machine; the calibration that set it is named.
"""
import os, sys, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import dt56
from lrcurve import curves
from curvefit import fit_nodes

# ---------------------------------------------------------------- Lightroom preset (verbatim)
LR = dict(
    hsl_hue=dict(red=8, orange=4, yellow=4, green=-2, aqua=22, blue=10, purple=10, magenta=10),
    hsl_sat=dict(red=0, orange=0, yellow=-35, green=1, aqua=0, blue=-3, purple=-8, magenta=-3),
    hsl_lum=dict(red=-2, orange=-3, yellow=-7, green=-4, aqua=0, blue=6, purple=0, magenta=0),
    split=dict(shadow_hue=50, shadow_sat=12, highlight_hue=176, highlight_sat=5, balance=-17),
    calib=dict(shadow_tint=5, red_hue=6, red_sat=-9, green_hue=45, green_sat=-5, blue_hue=-13, blue_sat=0),
    grain=dict(amount=53, size=54, roughness=45),
)
# Lightroom HSL band centres as sRGB HSV hue (the panel's own colour swatches)
LR_BANDS = dict(red=0, orange=30, yellow=60, green=120, aqua=180, blue=240, purple=270, magenta=300)
# colorequal node centres as sRGB HSV hue, measured with tools/calib_hue.py (2026-09-30)
CE_CENTRES = dict(red=2, orange=42, yellow=80, green=140, cyan=180, blue=200, lavender=255, magenta=314)

def _lr_curve_at(values, h):
    """Periodic piecewise-linear interpolation of a per-band Lightroom adjustment at hue h."""
    pts = sorted((LR_BANDS[k], v) for k, v in values.items())
    xs = [p[0] for p in pts] + [pts[0][0] + 360]
    ys = [p[1] for p in pts] + [pts[0][1]]
    return float(np.interp(h % 360, xs, ys))

def hsl_to_colorequal(hue_deg_per_unit=0.3, sat_scale=1.0, lum_scale=1.0):
    hue, sat, bright = {}, {}, {}
    for node, h in CE_CENTRES.items():
        hue[node] = _lr_curve_at(LR['hsl_hue'], h) * hue_deg_per_unit
        # colorequal applies 1 + 2 (p - 1) to saturation (SAT_EFFECT 2), so halve the change
        sat[node] = 1.0 + sat_scale * _lr_curve_at(LR['hsl_sat'], h) / 200.0
        bright[node] = 1.0 + lum_scale * _lr_curve_at(LR['hsl_lum'], h) / 100.0
    return hue, sat, bright

# Lightroom HSL band centres as Lab (D50) hue, from sRGB HSV swatches at S 0.75 / V 0.65 and full
# saturation (averaged): used to place color zones nodes exactly on the bands.
LR_BANDS_LAB = dict(red=36.6, orange=61.2, yellow=99.9, green=135.2, aqua=196.6, blue=299.2, purple=308.5, magenta=326.9)

def hsl_to_colorzones(hue_deg_per_unit=0.3, sat_scale=1.0, lum_scale=1.0):
    """Lightroom's HSL panel as color zones curves: nodes on the Lab hues of the eight bands, so the
    response at each band centre equals the preset's value by construction.
    Saturation: chroma x (1 + s/100). Luminance: lightness x (1 + l/100). Hue: s x deg_per_unit."""
    L, C, H = [], [], []
    for band, h in LR_BANDS_LAB.items():
        x = h / 360.0
        H.append((x, 0.5 + LR['hsl_hue'][band] * hue_deg_per_unit / 360.0))
        C.append((x, 0.5 * (1 + sat_scale * LR['hsl_sat'][band] / 100.0)))
        L.append((x, 0.5 + math.log2(1 + lum_scale * LR['hsl_lum'][band] / 100.0) / 4.0))
    return L, C, H

def lr_curve_nodes(enc='srgb'):
    M, R, G, B = curves()
    return [fit_nodes(lambda u, C=C: C(M(u * 255)) / 255, enc)[0] for C in (R, G, B)]

# Film-like grain (2026-09-30, after the photographer: "too noisy ... make the grain effect look like actual
# film"): two grain instances. A fine layer at darktable's minimum coarseness (ISO 20: grain
# 1/800 of the short side, the finest the module can make) carries the crisp texture; a medium
# layer adds irregular clumps. Midtones bias thins grain toward highlights and shadows, as in
# real Fuji Superia scans (analysis/film_refs/). Strength follows grain_for's resolution rule.
# Layer 1: fine texture everywhere. Layer 2: clumps, masked to Lab L* 0-55 and fading out by L* 90,
# so skies carry only the fine layer and midtones get ~1.6x the grain, as in film (film scans:
# 2.6-3.6x; Lightroom reference: flat; both judges asked for gentler highlights).
# A light unsharp mask after the grain gives film's crisp particle edges (acf1 0.74 -> 0.68).
GRAIN_LAYERS_6140 = ((20.0, 21.0, 15.0, None), (1800.0, 30.0, 30.0, (0.0, 0.0, 0.55, 0.90)))
# Sky texture (2026-09-30, "still missing something compared to the fuji superia 400: sky"): film's
# sky grain is a smooth ground with sparse crisp specks, darker ones dominating (skew -0.14..-0.22,
# excess kurtosis about 0); darktable's simplex grain is flat-topped and symmetric (-0.40, 0.0).
# Two sparse layers in bright tones only: grain blended DARKEN keeps only its dark half, LIGHTEN
# only its light half. They need their own coarseness (ISO 45 / 70): every grain instance at the
# same ISO draws the identical noise field (grain.c hashes only the filename and position).
GRAIN_LAYERS_SKY_6140 = ((20.0, 14.0, 15.0, None), (1800.0, 28.0, 30.0, (0.0, 0.0, 0.55, 0.90)),
                         (45.0, 13.0, 0.0, (0.55, 0.70, 1.0, 1.0), 'darken'),
                         (70.0, 7.5, 0.0, (0.55, 0.70, 1.0, 1.0), 'lighten'))
# Lake sky with these layers and sharpen (0.7, 1.3): amplitude 5.24 / skew -0.16 / excess kurtosis
# -0.05 / fine-detail share 0.325 at 100%; Superia X-TRA 400 sky 5.45 / -0.17 / -0.08 / 0.358
# (tools/sky_grain.py).
# Coarse sky (S12b): particles sized like 35mm grain relative to the frame, so texture survives a
# fit-to-screen view (2250 px: lag-1 autocorrelation 0.29, Superia 0.30-0.60; the others 0.13).
GRAIN_LAYERS_COARSE_SKY_6140 = ((20.0, 12.0, 15.0, None), (20.0, 2.0, 15.0, (0.0, 0.0, 0.55, 0.90)),
                                (1800.0, 28.0, 30.0, (0.0, 0.0, 0.55, 0.90)),
                                (3000.0, 12.0, 0.0, (0.55, 0.70, 1.0, 1.0), 'darken'),
                                (3000.0, 8.0, 0.0, (0.55, 0.70, 1.0, 1.0), 'lighten'))
# Blind sky judging, 2026-09-30 (100% and 2250 px crops against two Superia scans and the Lightroom
# reference, seeded colour-noise control scored 2-3/10): the outside-family judge preferred the
# two-layer GRAIN_LAYERS_6140 twice (Superia 8/10, reference 7/10) over the speck layers (7, 5-6)
# and the coarse sky (6, 6: "soft mottling instead of particle definition"). So the default stays
# GRAIN_LAYERS_6140; the other two remain for grain_layers=... Every candidate loses most of its
# texture at fit-to-screen size: 35mm grain is about twice as large relative to the frame.
GRAIN_SETS = {'two_layer': GRAIN_LAYERS_6140, 'sky_specks': GRAIN_LAYERS_SKY_6140,
              'coarse_sky': GRAIN_LAYERS_COARSE_SKY_6140}
GRAIN_SHARPEN = (0.7, 1.3)          # radius px, amount; applied after the grain
def grain_layers_for(short_side, layers=None):
    """(iso, strength, midtones bias, Lab L mask or None[, blend]) per grain instance for this size."""
    layers = GRAIN_LAYERS_6140 if layers is None else layers
    k = grain_for(short_side)[1] / grain_for(6140)[1]
    return [(l[0], l[1] * k) + tuple(l[2:]) for l in layers]

DEFAULTS = dict(
    ev=0.7,                 # darktable scene-referred default; auto-exposure may replace it
    contrast=1.40,          # sigmoid middle-grey contrast; round 1: both judges 1.40 > 1.25 > 1.10
    white=100.0,            # sigmoid display white target, %; >100 lets highlights reach white
    skew=0.0,
    hue_preservation=100.0,  # sigmoid; lower lets bright colours drift as film does (a taste option, round 2)
    work='prophoto',        # LR applies its point curves in ProPhoto primaries (see traps)
    curve_enc='srgb',
    calib_deg_per_unit=0.15, # LR calibration hue units to primary rotation degrees. Half of the first
                            # guess (0.3): the photographer picked it 'by a wide margin' on the B/C sheet, 2026-09-30
    calib_green_scale=1.0,  # extra factor on the green primary's rotation (LR Green Hue +45)
    calib_sat_scale=0.5,    # factor on the calibration saturation (purity) changes; 0.5 chosen with the above
    white_fulcrum=0.0,      # colorbalancergb white fulcrum, EV above display white (default 0)
    hsl_deg_per_unit=0.3,   # LR HSL hue units to colorequal degrees (guess)
    hsl_sat_scale=1.0, hsl_lum_scale=1.0,
    hsl_module='colorzones', # 'colorzones' (LCh curves, nodes on the band centres, after the tone curve) or 'colorequal'
    split_shadow_H=79.0, split_highlight_H=173.0,   # after the curves (split_position 'display'), 8-frame means:
    split_shadow_C=0.112, split_highlight_C=0.005,  # near-neutral shadow a*/b* +0.55/+2.91 (refs +0.34/+2.87),
                                                    # highlight a* -2.68 (refs -2.55), darkest 1% B/G 0.72 (refs
                                                    # 0.61-0.77; before the curves 0.96). work/arb2/split, 2026-09-30.
                                                    # Scene position ('scene'), 2026-09-29: H 82, C 0.065 / 0.015.
    vibrance=0.15, saturation=0.05,                 # LR Vibrance +19..+23, Saturation +5..+12
    dehaze=-0.08,
    brilliance_shadows=0.07, # LR Shadows +19: +3 L* on L* 15-40, black floor +0.1 (calib_shadows.py)
    split_mask_C=(0.0, 0.0, 8.0, 16.0),  # split toning only on near-neutral pixels: full to C* 8, none from C* 16
                             # (Lab chroma at its input). Unmasked, it put up to +24 b* on blue shadow patches and
                             # +6 b* on a blue-grey iris and shaded skin (work/splitmask, work/eyes/ablate); the
                             # references' near-neutral shadow tint is what it was calibrated on. None = unmasked.
    split_position='display', # 'display': own colorbalancergb instance after rgbcurve (the references' blacks carry
                             # the split tint, which only a post-curve tint reproduces); 'scene': in the main instance
    shadow_lift=(0, 0, 0, 0.1, 0.3, 0.4, 0.3, 0.1, 0),  # tone equalizer, EV per band -8..0 EV: LR Shadows +19.
                             # Lifts the lower mids, leaves the black floor: L* p2 on flower 7.9 -> 5.1, cafe
                             # 7.1 -> 4.6 (refs 1.5-7.5). The deeper 2026-09-30 morning shape floated blacks
                             # (valley p2 14.4). Consult round 2, work/arb2.
    face_rescue_lift=(0, 0.3, 0.6, 0.9, 0.9, 0.6, 0.2, 0, 0),  # used instead when auto_ev finds a second face in
                             # shade (the selfie: shaded face L* 14.8 -> 24.2 with it, work/lift); None disables
    highlight_hold=0.0,      # EV on the 0 EV band of a second tone equalizer: snow, white cloud, pale sky. Per photo:
                             # auto_ev returns landscape_hold for scenes without faces (info['highlight_hold'])
    hold_mask=(2.0, 100.0, 5),  # its mask: smoothing diameter %, edges refinement, filter diffusion (EIGF). With the
                             # shadow lift's soft mask (5, 1, 1) sky within 40 px of snow darkened 5 L* more than far
                             # sky (a halo); with this, 0.2; darktable's guided filter also removed it but cost fine
                             # snow detail (work/snow/hold_mask.py, 2026-10-01)
    landscape_hold=-0.5,     # the look lifts bright neutrals into the tone mapper's shoulder: snowfields kept 68-70% of
                             # a plain darktable render's relief (L* DoG 6-24 px); with -0.5, 92-102%, back within ~1 L*
                             # of the plain render, mids and shaded snow unmoved (work/snow, 2026-10-01). Lit skin reads
                             # near -1 EV on this band's scale, so portraits keep 0. None disables
    chroma_nr=True,          # LR ColorNoiseReduction 25: nlmeans chroma only; chroma/luma 0.24 -> 0.11 (ref 0.10)
    nr_strength=50.0,
    soften=True,             # Adobe: grain "At sizes of 25 or greater, blue [blur] is added"; amount undocumented
    soften_sigma=1.41,       # px at a 6140 px short side, scaled with frame size (soften_params); an estimate
    soften_radius=None, soften_opacity=None,   # explicit overrides
    grain_iso=None, grain_strength=None,   # None: grain_for(short_side), fitted to the references
    grain_mb=8.0,           # midtones bias: 0-15 keeps amplitude closest to LR's flat response
    grain_layers=None,      # [(iso, strength, midtones_bias[, mask_L]), ...]: explicit grain instances
    grain_set='two_layer',  # film mode layers when grain_layers is None: 'two_layer', 'sky_specks', 'coarse_sky'
                            # (GRAIN_SETS; the blind sky judges split between two_layer and coarse_sky)
    grain_mode='film',      # 'film': grain_layers_for (two layers, tone-dependent); 'single': grain_for (Lightroom-matched)
    grain_sharpen=GRAIN_SHARPEN,  # unsharp mask after the grain (film mode); None to skip
    short_side=4864,        # export short side in px; grain size and strength depend on it
    full_short_side=None,   # source short side in px (blur radius is in full-resolution pixels)
    grain=True,
    wb_xy=None,             # colour calibration custom illuminant x/y from auto_wb; None = darktable's as-shot default
)

# Grain vs output short side, fitted to the references (work/grain2/res_sweep.py, 2026-09-30).
# darktable grain size in pixels is proportional to short_side * (1 + iso / 2665) (grain.c: zoom).
# Lightroom's is not frame-relative: Jamie (short side 4863) matches darktable iso 2800 / strength
# 27.6 (acf1 0.865 vs 0.867, amp 5.86 vs 5.85); Ohio (2620-2832) needs iso ~3700 / strength ~33.6
# (acf1 0.715, amp 7.5). Two points fit size ~ short_side^0.73 and strength ~ short_side^-0.32.
# Above 4864 (the 50 MP Pixel frames, 6140) strength is held at the Jamie value instead of
# extrapolated: extrapolated grain measured ~15% weaker than the references at equal viewing size
# (round-1 judge 2), and holding it is the no-extrapolation choice.
GRAIN_SS0, GRAIN_ISO0, GRAIN_S0, GRAIN_ALPHA, GRAIN_GAMMA = 4864.0, 2800.0, 27.6, 0.73, -0.32
GRAIN_SS_MIN = 2637.0   # smallest reference short side: below it both are held, so grain stays
                        # frame-relative (as when a full-size export is downscaled), not extrapolated
def grain_for(short_side):
    """(iso, strength) for darktable grain on an export whose short side is short_side px."""
    r = max(short_side, GRAIN_SS_MIN) / GRAIN_SS0
    size = (1 + GRAIN_ISO0 / 2665.0) * r ** (GRAIN_ALPHA - 1)
    return 2665.0 * (size - 1), GRAIN_S0 * min(r, 1.0) ** GRAIN_GAMMA

def soften_params(full_short_side, sigma_at_6140=1.41):
    """blurs radius and opacity for a gaussian of sigma_at_6140 px scaled to this frame.
    blurs: sigma = (radius - 1) / (2 sqrt 2), radius >= 4 (sigma 1.06); below that, blend down."""
    sigma = sigma_at_6140 * full_short_side / 6140.0
    if sigma >= 1.06:
        return int(round(1 + 2 * math.sqrt(2) * sigma)), 100.0
    return 4, round(100.0 * sigma / 1.06, 1)

def stack(base_xmp, p=None):
    """Return (modules, iop_order_list) for one image's base sidecar. base_xmp=None leaves out
    colorin (the working-profile override), as a GUI style must."""
    q = dict(DEFAULTS); q.update(p or {})
    c = LR['calib']; k = math.radians(q['calib_deg_per_unit'])
    hue, sat, bright = hsl_to_colorequal(q['hsl_deg_per_unit'], q['hsl_sat_scale'], q['hsl_lum_scale'])
    mods = [dt56.colorin_workprofile(base_xmp, q['work'])] if base_xmp else []
    if base_xmp and q.get('wb_xy'):          # per-photo white balance (auto_wb); a style cannot carry it
        mods.append(dt56.colorcal_custom(base_xmp, *q['wb_xy']))
    mods += [
        dt56.exposure(ev=q['ev'], black=0.0, compensate_bias=True, compensate_hilite=True),
        dt56.primaries(red_hue=c['red_hue'] * k, red_purity=1 + q['calib_sat_scale'] * c['red_sat'] / 100,
                       green_hue=c['green_hue'] * k * q['calib_green_scale'],
                       green_purity=1 + q['calib_sat_scale'] * c['green_sat'] / 100,
                       blue_hue=c['blue_hue'] * k, blue_purity=1 + q['calib_sat_scale'] * c['blue_sat'] / 100),
        dt56.colorbalancergb(**(dict(shadows_C=q['split_shadow_C'], shadows_H=q['split_shadow_H'],
                                  highlights_C=q['split_highlight_C'], highlights_H=q['split_highlight_H'])
                             if q['split_position'] == 'scene' else {}),
                             vibrance=q['vibrance'], saturation_global=q['saturation'],
                             brilliance_shadows=q['brilliance_shadows'], white_fulcrum=q['white_fulcrum']),
        dt56.hazeremoval(strength=q['dehaze'], distance=0.2),
    ]
    if q['hsl_module'] == 'colorequal':
        mods.append(dt56.colorequal(sat=sat, hue=hue, bright=bright))
    elif q['hsl_module'] == 'colorzones':
        Lz, Cz, Hz = hsl_to_colorzones(q['hsl_deg_per_unit'], q['hsl_sat_scale'], q['hsl_lum_scale'])
        mods.append(dt56.colorzones(L=Lz, C=Cz, h=Hz))
    if q['shadow_lift']:
        mods.append(dt56.toneequal(bands=q['shadow_lift']))
    if q['highlight_hold']:             # landscapes (auto_ev): hold snow and white cloud below the shoulder
        b, f, it = q['hold_mask']
        mods.append(dt56.toneequal(bands=(0,) * 8 + (q['highlight_hold'],), blending=b, feathering=f, iterations=it,
                                   prio=1 if q['shadow_lift'] else 0, name='highlight hold'))
    if q['chroma_nr']:
        mods.append(dt56.nlmeans(radius=2.0, strength=q['nr_strength'], luma=0.0, chroma=1.0))
    if q['soften']:
        r, o = soften_params(q['full_short_side'] or q['short_side'], q['soften_sigma'])
        if q['soften_radius'] is not None: r = q['soften_radius']
        if q['soften_opacity'] is not None: o = q['soften_opacity']
        mods.append(dt56.blurs(radius=r, opacity=o))
    mods += [
        dt56.sigmoid(contrast=q['contrast'], skew=q['skew'], white=q['white'], base_primaries=1,
                     hue_preservation=q['hue_preservation']),
        dt56.rgbcurve(lr_curve_nodes(q['curve_enc']), independent=True),
    ]
    n_grain = 0; after = {'rgbcurve': 'sigmoid'}
    layers = q['grain_layers']
    if q['grain'] and layers is None and q['grain_mode'] == 'film':
        layers = grain_layers_for(q['short_side'], GRAIN_SETS[q['grain_set']])
    if q['grain'] and layers:
        for k, layer in enumerate(layers):
            iso, strength, mb = layer[:3]; mask = layer[3] if len(layer) > 3 else None
            bm = {'darken': dt56.BLEND_DARKEN, 'lighten': dt56.BLEND_LIGHTEN}.get(layer[4]) if len(layer) > 4 else None
            mods.append(dt56.grain(iso=iso, strength=strength, midtones_bias=mb, prio=k,
                                   name='' if k == 0 else f'grain layer {k + 1}' + (f' ({layer[4]})' if bm else ''),
                                   mask_L=mask, blend_cst=2, blend_mode=bm))
        n_grain = len(layers)
        if q['grain_sharpen']:
            mods.append(dt56.sharpen(radius=q['grain_sharpen'][0], amount=q['grain_sharpen'][1], threshold=0.0))
            after['sharpen'] = 'grain'
    elif q['grain']:
        iso, strength = grain_for(q['short_side'])
        if q['grain_iso'] is not None: iso = q['grain_iso']
        if q['grain_strength'] is not None: strength = q['grain_strength']
        mods.append(dt56.grain(iso=iso, strength=strength, midtones_bias=q['grain_mb']))
    placed = []
    if q['split_position'] == 'display':        # split toning on display-referred values, after the curves
        mods.append(dt56.colorbalancergb(shadows_C=q['split_shadow_C'], shadows_H=q['split_shadow_H'],
                                         highlights_C=q['split_highlight_C'], highlights_H=q['split_highlight_H'],
                                         prio=1, name='split toning',
                                         **(dict(blend_cst=2, mask_C=tuple(q['split_mask_C'])) if q['split_mask_C'] else {})))
        placed.append(('colorbalancergb', 1, 'rgbcurve'))
    instances = {'grain': n_grain} if n_grain > 1 else {}
    if q['highlight_hold'] and q['shadow_lift']:
        instances['toneequal'] = 2
    order = dt56.custom_order(after=after, instances=instances or None, placed=placed)
    return mods, order

def find_neutral(im, lab, exclude=(), min_frac=0.0004):
    """Mask of the best near-neutral patch in a plain render: bright (L* 55-92), unclipped, C* < 14,
    locally uniform, outside face boxes; the largest-and-brightest connected region. None if none."""
    import cv2
    L, C = lab[..., 0], np.hypot(lab[..., 1], lab[..., 2])
    mu = cv2.blur(L, (7, 7)); sd = np.sqrt(np.maximum(cv2.blur(L * L, (7, 7)) - mu * mu, 0))
    cand = (L > 55) & (L < 92) & (im.max(axis=2) < 245) & (C < 14) & (sd < 3.0)
    for x, y, w, h in exclude:
        cand[max(0, y - h // 5):y + h + h // 5, max(0, x - w // 5):x + w + w // 5] = False
    cand = cv2.morphologyEx(cand.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lbl, st, _ = cv2.connectedComponentsWithStats(cand)
    best, score = None, 0.0
    for k in range(1, n):
        if st[k, cv2.CC_STAT_AREA] < min_frac * L.size: continue
        if st[k, cv2.CC_STAT_TOP] == 0: continue          # touches the top edge: sky (2026-09-30: picked pale sky)
        m = lbl == k
        if np.median(lab[..., 2][m]) < -4.0: continue    # bluish under the as-shot light: sky- or shade-lit, not the main light
        sc = st[k, cv2.CC_STAT_AREA] * float(L[m].mean())
        if sc > score: best, score = m, sc
    return best

def auto_wb(img, base_xmp, cfgdir, neutral=None, strength=0.5, ev=0.7, probe=None, workdir=None,
            tol=0.6, iters=4, width=1200, debug_png=None):
    """Per-photo white balance from a neutral in the main light (2026-09-30, the photographer's
    option B). The neutral is solved on darktable's plain render, before the look's own tints:
    colour calibration's custom illuminant x/y is found (secant steps) that puts the patch at
    a* = b* = 0, then the result moves only `strength` of the way from darktable's as-shot
    default, so warm light can stay warm. neutral = (cx, cy, r) as fractions of the frame (r of
    the short side), or None to pick the patch with find_neutral (faces excluded).
    Returns (wb_xy or None, info); None keeps darktable's as-shot white balance."""
    import tempfile, shutil, cv2
    raw, ill, x0, y0, t0 = dt56.colorcal_read(base_xmp)
    default = np.array(dt56.illuminant_xy(ill, x0, y0, t0), dtype=float)
    tmp = tempfile.mkdtemp(prefix='autowb_', dir=workdir or os.path.dirname(base_xmp))
    expo = dt56.exposure(ev=ev, black=-0.0002441, compensate_bias=True, compensate_hilite=True)
    def render(xy, tag):
        mods = [expo] + ([dt56.colorcal_custom(base_xmp, *xy)] if xy is not None else [])
        x = dt56.write_xmp(base_xmp, mods, os.path.join(tmp, tag + '.xmp')); out = os.path.join(tmp, tag + '.jpg')
        dt56.export(img, x, out, cfgdir, width=width, height=width, hq=False)
        im = cv2.imread(out); return im, cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
    try:
        im, lab = render(None, 'default')
        h, w = im.shape[:2]
        if neutral is None:
            faces_ = []
            if probe:
                try:
                    boxes, shape = main_faces(probe, min_rel=0.0, min_frac=0.02)
                    sy, sx = h / shape[0], w / shape[1]
                    faces_ = [(int(bx * sx), int(by * sy), int(bw * sx), int(bh * sy)) for bx, by, bw, bh, _ in boxes]
                except Exception: pass
            m = find_neutral(im, lab, exclude=faces_)
            if m is None:
                return None, dict(rule='as shot (no neutral patch found)')
            rule = 'auto neutral'
        else:
            cx, cy, r = neutral; yy, xx = np.mgrid[0:h, 0:w]
            m = (xx - cx * w) ** 2 + (yy - cy * h) ** 2 <= (r * min(h, w)) ** 2
            rule = 'given neutral'
        if debug_png:                       # the probe with the chosen patch outlined, for review
            dbg = im.copy(); cn, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
            cv2.drawContours(dbg, cn, -1, (255, 0, 255), 2); cv2.imwrite(debug_png, dbg)
        ys, xs = np.nonzero(m)
        ab = lambda lab_: np.array([np.median(lab_[..., 1][m]), np.median(lab_[..., 2][m])])
        f0 = ab(lab); before = f0.copy(); xy = default.copy(); d = 0.006
        J = np.column_stack([(ab(render(xy + [d, 0], 'px')[1]) - f0) / d, (ab(render(xy + [0, d], 'py')[1]) - f0) / d])
        f = f0
        for it in range(iters):
            xy = xy - np.linalg.solve(J, f); f = ab(render(xy, f'it{it}')[1])
            if np.abs(f).max() < tol: break
        wb = default + strength * (xy - default)
        cct = lambda v: 449 * ((v[0] - 0.3320) / (0.1858 - v[1])) ** 3 + 3525 * ((v[0] - 0.3320) / (0.1858 - v[1])) ** 2 + 6823.3 * ((v[0] - 0.3320) / (0.1858 - v[1])) + 5520.33
        info = dict(rule=rule, strength=strength, patch=dict(px=int(m.sum()), cx=round(xs.mean() / w, 4), cy=round(ys.mean() / h, 4),
                    L=round(float(np.median(lab[..., 0][m])), 1), ab_before=[round(float(v), 2) for v in before],
                    ab_neutral=[round(float(v), 2) for v in f]),
                    default_xy=[round(float(v), 5) for v in default], neutral_xy=[round(float(v), 5) for v in xy],
                    wb_xy=[round(float(v), 5) for v in wb], cct=dict(default=round(cct(default)), neutral=round(cct(xy)), wb=round(cct(wb))))
        return (float(wb[0]), float(wb[1])), info
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

def _measure_render(path, boxes, ref_shape):
    """L* p98, p50 of a render, and the lit-side L* (p75) of the brightest main face."""
    import cv2, faces
    im = cv2.imread(path)
    L = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab)[:, :, 0]
    face = None
    if boxes:
        sy, sx = im.shape[0] / ref_shape[0], im.shape[1] / ref_shape[1]
        scaled = [(int(x * sx), int(y * sy), int(w * sx), int(h * sy), sc) for x, y, w, h, sc in boxes]
        vals = faces.face_L(im, scaled, 75)
        face = max(vals) if vals else None
    return float(np.percentile(L, 98)), float(np.percentile(L, 50)), face

def main_faces(probe_path, min_rel=0.5, min_frac=0.04):
    """Faces worth exposing for: height >= min_frac of the frame and >= min_rel of the largest."""
    import cv2, faces
    im = cv2.imread(probe_path)
    b = [f for f in faces.detect(im) if f[3] >= min_frac * im.shape[0]]
    if not b: return [], im.shape[:2]
    big = max(f[3] for f in b)
    return [f for f in b if f[3] >= min_rel * big], im.shape[:2]

def auto_ev(img, base_xmp, cfgdir, p=None, probe=None, face_target=65.0, base_ev=0.7,
            median_target=50.0, max_lift=1.0, colour_cap=90.0, p98_cap=92.0, colour_min_c=8.0,
            dark_face_min=30.0, face_max=80.0, lo=-1.0, hi=3.0, iters=7, workdir=None, probe_hq=False):
    """Exposure on the rendered look (600 px probes, grain off).
    Faces: bisect until the brightest main face's lit side (L* p75) reaches face_target; with
    several faces, keep raising while the darkest one's median is under dark_face_min, never
    letting the brightest one's lit side pass face_max (the 2026-09-30 selfie: a sunlit face hit
    the target at +0.22 EV and left the shaded one near black).
    No faces: start at darktable's default (base_ev), brighten by at most max_lift toward a
    median L* of median_target, then lower until the COLOURED highlights sit at or below
    colour_cap: the L* p98 of the pixels that have C* > colour_min_c at base_ev (a fixed pixel
    mask, so a sky cannot escape the cap by fading as exposure rises). White clouds and snow do
    not count; a pale sky does. If under 5% of the frame is coloured, the whole-frame L* p98
    is capped at p98_cap instead.
    Why: the stack brightens upper mids and its tone mapper squeezes channels toward white near
    the top, so a whole-frame p98 target near white turned landscape skies white (2026-09-30:
    lake sky C* 14.3 -> 4.5 at +2.0 EV; both consultants and the fixed-exposure ablation agree).
    A shaded second face also switches the tone equalizer to face_rescue_lift; info['shadow_lift']
    then carries it and the caller must render with it. Without faces, info['highlight_hold'] carries
    landscape_hold (snowfield detail), unless the caller set highlight_hold; the probes never include
    it, so the exposure is the one chosen without it and the hold only darkens the brightest areas.
    Returns (ev, info)."""
    import tempfile, shutil, cv2
    q = dict(p or {}); q['grain'] = False; q['highlight_hold'] = 0.0
    rescue_lift = q.get('face_rescue_lift', DEFAULTS['face_rescue_lift']); rescued = False
    parent = workdir or os.path.dirname(base_xmp)
    tmp = tempfile.mkdtemp(prefix='autoev_', dir=parent)
    try:
        boxes, shape = main_faces(probe) if probe else ([], None)
    except Exception as e:          # no model (offline) or no OpenCV DNN: expose for the scene
        print(f'auto_ev: face detection unavailable ({e}); using the scene rule', flush=True)
        boxes, shape = [], None
    cache = {}
    def measure(ev):
        ev = round(ev, 4)
        if ev not in cache:
            q['ev'] = ev
            mods, order = stack(base_xmp, q)
            x = dt56.write_xmp(base_xmp, mods, os.path.join(tmp, 'probe.xmp'), iop_order_list=order)
            out = os.path.join(tmp, 'probe.jpg')
            dt56.export(img, x, out, cfgdir, width=600, height=600, hq=probe_hq)
            p98, p50, face = _measure_render(out, boxes, shape)
            face_min = None
            if boxes:
                import faces as _f
                im = cv2.imread(out)
                sy, sx = im.shape[0] / shape[0], im.shape[1] / shape[1]
                sb = [(int(x * sx), int(y * sy), int(w * sx), int(h * sy), c) for x, y, w, h, c in boxes]
                face_min = min(_f.face_L(im, sb, 50))
            lab = cv2.cvtColor(cv2.imread(out).astype(np.float32) / 255, cv2.COLOR_BGR2Lab)
            cache[ev] = dict(p98=p98, p50=p50, face=face, face_min=face_min, L=lab[..., 0], C=np.hypot(lab[..., 1], lab[..., 2]))
        return cache[ev]
    def bisect(a, b, too_bright):       # largest ev in [a, b] that is not too bright
        if too_bright(measure(a)): return a
        if not too_bright(measure(b)): return b
        for _ in range(iters):
            m = 0.5 * (a + b)
            if too_bright(measure(m)): b = m
            else: a = m
        return a
    try:
        if boxes:
            ev = bisect(lo, hi, lambda r: r['face'] is not None and r['face'] >= face_target)
            rule = 'face'
            if len(boxes) > 1 and measure(ev)['face_min'] < dark_face_min:
                # a second face in shade: switch to the deeper shadow lift (unless the caller fixed one),
                # then brighten until it reads, never past blowing the lit one
                if rescue_lift and 'shadow_lift' not in (p or {}):
                    q['shadow_lift'] = tuple(rescue_lift); cache.clear(); rescued = True
                ev = bisect(ev, hi, lambda r: r['face_min'] >= dark_face_min or r['face'] >= face_max)
                rule = 'faces (shaded face lifted)'
        else:
            mask = measure(base_ev)['C'] > colour_min_c
            if mask.mean() >= 0.05:
                over = lambda r: np.percentile(r['L'][mask], 98) > colour_cap
                cap_name = 'colour cap'
            else:
                over = lambda r: r['p98'] > p98_cap
                cap_name = 'highlight cap'
            ev = bisect(base_ev, base_ev + max_lift, lambda r: r['p50'] >= median_target or over(r))
            rule = 'median' if ev > base_ev else 'default'
            if over(measure(ev)):
                ev = bisect(lo, ev, over)
                rule = cap_name
        r = measure(ev)
        colour_p98 = float(np.percentile(r['L'][measure(base_ev)['C'] > colour_min_c], 98)) if not boxes else None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    info = dict(rule=rule, p98=round(r['p98'], 1), p50=round(r['p50'], 1),
                colour_p98=None if colour_p98 is None else round(colour_p98, 1),
                face=None if r['face'] is None else round(r['face'], 1), n_faces=len(boxes),
                face_min=None if r['face_min'] is None else round(r['face_min'], 1))
    if rescued:
        info['shadow_lift'] = q['shadow_lift']      # the caller must render with it
    hold = (p or {}).get('landscape_hold', DEFAULTS['landscape_hold'])
    if not boxes and hold and 'highlight_hold' not in (p or {}):
        info['highlight_hold'] = hold               # the caller must render with it
    return ev, info
