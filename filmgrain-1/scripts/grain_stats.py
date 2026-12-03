#!/usr/bin/env python3
"""Measure the grain (fine luminance noise) of a finished image, using only its flat regions.

Usage: grain_stats.py IMG [IMG...] [--tile 96] [--keep 0.06] [--json out.json]

Why flat regions: in a textured area, image detail and grain share the same frequencies and
cannot be separated. In a near-uniform patch (sky, wall, bokeh) whatever varies at the pixel
scale is grain plus sensor noise, so its statistics are the grain's fingerprint.

Reported per image:
  amp      std of the high-passed luma residual, 8-bit sRGB levels (grain strength)
  amp@L    the same, split by patch brightness (grain is weaker near black and white)
  chroma   std of the residual in the two colour-difference channels / std in luma
           (about 0 = monochrome grain, about 1 = colour noise)
  f50      median frequency of the residual power spectrum, cycles/pixel (grain size:
           lower = coarser)
  f50_ss   f50 expressed in cycles per image short side (size relative to the frame)
  acf1     lag-1 autocorrelation of the residual (clumping: higher = coarser, softer grain)
"""
import sys, json, argparse
import numpy as np, cv2

ap = argparse.ArgumentParser()
ap.add_argument('images', nargs='+')
ap.add_argument('--tile', type=int, default=96)
ap.add_argument('--keep', type=float, default=0.06, help='fraction of flattest tiles kept')
ap.add_argument('--hp', type=float, default=6.0, help='high-pass gaussian sigma, px')
ap.add_argument('--json', default='')
a = ap.parse_args()

def luma(rgb):  # on gamma-encoded values, 0..255
    return 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]

def radial_psd(tile):
    t = tile - tile.mean()
    # remove a plane so a gentle gradient does not leak into low frequencies
    h, w = t.shape
    yy, xx = np.mgrid[0:h, 0:w]
    A = np.c_[xx.ravel(), yy.ravel(), np.ones(h * w)]
    coef, *_ = np.linalg.lstsq(A, t.ravel(), rcond=None)
    t = t - (A @ coef).reshape(h, w)
    win = np.outer(np.hanning(h), np.hanning(w))
    F = np.fft.fftshift(np.abs(np.fft.fft2(t * win)) ** 2)
    fy = np.fft.fftshift(np.fft.fftfreq(h))
    fx = np.fft.fftshift(np.fft.fftfreq(w))
    R = np.sqrt(fy[:, None] ** 2 + fx[None, :] ** 2)
    bins = np.linspace(0, 0.5, 26)
    idx = np.digitize(R.ravel(), bins) - 1
    p = np.bincount(idx, weights=F.ravel(), minlength=len(bins))[:len(bins) - 1]
    n = np.bincount(idx, minlength=len(bins))[:len(bins) - 1]
    return 0.5 * (bins[1:] + bins[:-1]), p / np.maximum(n, 1)

def analyse(path):
    bgr = cv2.imread(path, cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if bgr is None:
        sys.exit(f'cannot read {path}')
    rgb = bgr[..., ::-1].astype(np.float32)
    H, W = rgb.shape[:2]
    Y = luma(rgb)
    # colour-difference channels scaled like luma, so ratios are meaningful
    Cb = rgb[..., 2] - Y
    Cr = rgb[..., 0] - Y
    hp = lambda c: c - cv2.GaussianBlur(c, (0, 0), a.hp)
    rY, rCb, rCr = hp(Y), hp(Cb), hp(Cr)
    # flatness: variation left after smoothing away the grain, per tile
    Ys = cv2.GaussianBlur(Y, (0, 0), 4.0)
    gx = cv2.Sobel(Ys, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(Ys, cv2.CV_32F, 0, 1, ksize=3)
    G = np.sqrt(gx * gx + gy * gy)
    T = a.tile
    cand = []
    for y0 in range(T, H - 2 * T, T):          # skip the outer ring: vignette, borders
        for x0 in range(T, W - 2 * T, T):
            sl = (slice(y0, y0 + T), slice(x0, x0 + T))
            tile = rgb[sl]
            if tile.max() >= 250 or tile.min() <= 3:
                continue                         # clipped patches carry no grain
            cand.append((float(G[sl].mean()), y0, x0, float(Y[sl].mean())))
    if not cand:
        return None
    cand.sort()
    keep = cand[:max(8, int(len(cand) * a.keep))]
    amps, chs, acfs, lum, psds = [], [], [], [], []
    for g, y0, x0, m in keep:
        sl = (slice(y0, y0 + T), slice(x0, x0 + T))
        ry = rY[sl]
        amps.append(float(ry.std()))
        chs.append(float(np.sqrt(0.5 * (rCb[sl].var() + rCr[sl].var())) / max(ry.std(), 1e-6)))
        c = ry - ry.mean()
        acfs.append(float(0.5 * ((c[:, 1:] * c[:, :-1]).mean() + (c[1:, :] * c[:-1, :]).mean()) / c.var()))
        lum.append(m)
        f, p = radial_psd(Y[sl])
        psds.append(p)
    P = np.mean(psds, axis=0)
    band = f >= 0.02                     # ignore the DC-ish bins that plane removal leaves
    cp = np.cumsum(P[band]) / P[band].sum()
    f50 = float(np.interp(0.5, cp, f[band]))
    fc = float((f[band] * P[band]).sum() / P[band].sum())
    lum = np.array(lum); amps = np.array(amps)
    by = {}
    for lo, hi in [(0, 60), (60, 120), (120, 180), (180, 250)]:
        m = (lum >= lo) & (lum < hi)
        if m.sum() >= 2:
            by[f'{lo}-{hi}'] = round(float(np.median(amps[m])), 2)
    ss = min(H, W)
    return dict(image=path.split('/')[-1], size=f'{W}x{H}', tiles=len(keep),
                amp=round(float(np.median(amps)), 2), amp_by_L=by,
                chroma=round(float(np.median(chs)), 2), f50=round(f50, 4),
                f50_ss=round(f50 * ss, 0), fc=round(fc, 4), acf1=round(float(np.median(acfs)), 3),
                psd=[round(float(v), 3) for v in P], psd_f=[round(float(v), 3) for v in f])

rows = []
for p in a.images:
    r = analyse(p)
    if r is None:
        print(f'{p}: no usable flat tiles'); continue
    rows.append(r)
    print(f"{r['image']:<34} {r['size']:>10} tiles={r['tiles']:<4} amp={r['amp']:<5} "
          f"chroma={r['chroma']:<5} f50={r['f50']:<7} f50_ss={r['f50_ss']:<6} acf1={r['acf1']:<6} "
          f"ampByL={r['amp_by_L']}")
if a.json:
    json.dump(rows, open(a.json, 'w'), indent=1)
