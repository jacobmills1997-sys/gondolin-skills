#!/usr/bin/env python3
"""Tone and colour summary per image: L* percentiles, mean chroma, and the tint of near-neutral
shadows and highlights (mean a*, b* of pixels with C* < 12), on a 1000 px downscale."""
import sys, cv2, numpy as np
def stats(p):
    im = cv2.imread(p); h, w = im.shape[:2]; s = 1000 / max(h, w)
    im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab).reshape(-1, 3)
    L, a, b = lab[:, 0], lab[:, 1], lab[:, 2]; C = np.hypot(a, b)
    q = lambda v: np.percentile(L, v)
    def tint(lo, hi):
        m = (L >= lo) & (L < hi) & (C < 12)
        return (a[m].mean(), b[m].mean(), m.mean() * 100) if m.sum() > 50 else (np.nan, np.nan, 0)
    sh, hl = tint(8, 30), tint(70, 95)
    mid = (L > 25) & (L < 75)
    return (f'L* p2={q(2):5.1f} p10={q(10):5.1f} p50={q(50):5.1f} p90={q(90):5.1f} p98={q(98):5.1f} | '
            f'C*mid={C[mid].mean():5.1f} | shadowTint a={sh[0]:+5.2f} b={sh[1]:+5.2f} ({sh[2]:4.1f}%) | '
            f'hiTint a={hl[0]:+5.2f} b={hl[1]:+5.2f} ({hl[2]:4.1f}%)')
for p in sys.argv[1:]:
    print(f'{p.split("/")[-1][:24]:<24} {stats(p)}')
