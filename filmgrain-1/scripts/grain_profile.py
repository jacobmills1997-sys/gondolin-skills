#!/usr/bin/env python3
"""Grain profile of an image, from its flattest tiles: strength per brightness band, colour
grain, clumping (autocorrelation at 1 and 2 px), distribution shape (kurtosis), and the
residual's colour: per-channel correlation (1.0 = monochrome grain).
Usage: grain_profile.py IMG [IMG ...]"""
import sys, numpy as np, cv2
BANDS = [(0, 40), (40, 80), (80, 120), (120, 160), (160, 200), (200, 245)]
def profile(path, T=64, hp=6.0, keep=0.10):
    im = cv2.imread(path)[:, :, ::-1].astype(np.float32)
    Y = 0.2126 * im[..., 0] + 0.7152 * im[..., 1] + 0.0722 * im[..., 2]
    res = im - cv2.GaussianBlur(im, (0, 0), hp)                 # per-channel residual
    rY = 0.2126 * res[..., 0] + 0.7152 * res[..., 1] + 0.0722 * res[..., 2]
    Ys = cv2.GaussianBlur(Y, (0, 0), 4.0)
    G = np.hypot(cv2.Sobel(Ys, cv2.CV_32F, 1, 0), cv2.Sobel(Ys, cv2.CV_32F, 0, 1))
    H, W = Y.shape; tiles = []
    for y in range(T, H - 2 * T, T):
        for x in range(T, W - 2 * T, T):
            t = im[y:y + T, x:x + T]
            if (t >= 250).mean() > 0.01 or (t <= 2).mean() > 0.01: continue
            tiles.append((G[y:y + T, x:x + T].mean(), y, x, Y[y:y + T, x:x + T].mean()))
    tiles.sort()
    out = {}
    for lo, hi in BANDS:
        sel = [t for t in tiles if lo <= t[3] < hi]
        sel = sel[:max(3, int(len(sel) * keep))] if len(sel) >= 3 else []
        if not sel: out[(lo, hi)] = None; continue
        amps, chs, a1, a2, ku, cc = [], [], [], [], [], []
        for _, y, x, _m in sel:
            r = rY[y:y + T, x:x + T]; r = r - r.mean(); v = r.var()
            amps.append(np.sqrt(v))
            rc = res[y:y + T, x:x + T].reshape(-1, 3); rc = rc - rc.mean(0)
            chroma = rc - rc.mean(1, keepdims=True)                # deviation from the channel mean
            chs.append(np.sqrt((chroma ** 2).mean()) / max(np.sqrt(v), 1e-6))
            a1.append(0.5 * ((r[:, 1:] * r[:, :-1]).mean() + (r[1:, :] * r[:-1, :]).mean()) / v)
            a2.append(0.5 * ((r[:, 2:] * r[:, :-2]).mean() + (r[2:, :] * r[:-2, :]).mean()) / v)
            ku.append(((r / np.sqrt(v)) ** 4).mean())
            c = np.corrcoef(rc.T); cc.append((c[0, 1] + c[0, 2] + c[1, 2]) / 3)
        out[(lo, hi)] = (len(sel), np.median(amps), np.median(chs), np.median(a1), np.median(a2), np.median(ku), np.median(cc))
    return Y.shape, out
for p in sys.argv[1:]:
    shape, out = profile(p)
    print(f'{p.split("/")[-1]}  {shape[1]}x{shape[0]}')
    print('   band     n   amp   colour/luma  acf1  acf2  kurtosis  RGB-corr')
    for (lo, hi), v in out.items():
        if v: print(f'   {lo:3d}-{hi:<3d} {v[0]:3d}  {v[1]:5.2f}  {v[2]:6.2f}      {v[3]:5.2f} {v[4]:5.2f}  {v[5]:5.2f}    {v[6]:5.2f}')
