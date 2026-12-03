#!/usr/bin/env python3
"""Sky grain fingerprint: flattest bright tiles (mean L* 70-97). Residual = luma minus a 6 px blur.
Reports amplitude, lag-1/2 autocorrelation, skewness, kurtosis (excess), share of power above 0.25 cy/px,
at native size and after scaling the whole image to a common 2250 px width (screen view).
Usage: sky_grain.py IMG [IMG ...]"""
import sys, numpy as np, cv2
def tiles(im, T=96):
    lab = cv2.cvtColor(im.astype(np.float32) / 255, cv2.COLOR_BGR2Lab); L = lab[..., 0]
    Y = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
    G = np.hypot(cv2.Sobel(cv2.GaussianBlur(Y, (0, 0), 5), cv2.CV_32F, 1, 0), cv2.Sobel(cv2.GaussianBlur(Y, (0, 0), 5), cv2.CV_32F, 0, 1))
    H, W = Y.shape; c = []
    for y in range(0, H - T, T):
        for x in range(0, W - T, T):
            m = L[y:y + T, x:x + T].mean()
            if 70 <= m <= 97 and (im[y:y + T, x:x + T] >= 254).mean() < 0.005:
                c.append((G[y:y + T, x:x + T].mean(), y, x))
    c.sort(); return Y, c[:max(6, len(c) // 8)], T
def stats(im):
    Y, sel, T = tiles(im)
    if not sel: return None
    r = Y - cv2.GaussianBlur(Y, (0, 0), 6.0)
    A, A1, A2, SK, KU, HF = [], [], [], [], [], []
    for _, y, x in sel:
        t = r[y:y + T, x:x + T]; t = t - t.mean(); v = t.var(); z = t / np.sqrt(v)
        A.append(np.sqrt(v)); SK.append((z ** 3).mean()); KU.append((z ** 4).mean() - 3)
        A1.append(0.5 * ((t[:, 1:] * t[:, :-1]).mean() + (t[1:, :] * t[:-1, :]).mean()) / v)
        A2.append(0.5 * ((t[:, 2:] * t[:, :-2]).mean() + (t[2:, :] * t[:-2, :]).mean()) / v)
        F = np.abs(np.fft.fft2(t)) ** 2; f = np.fft.fftfreq(T); R = np.hypot(f[:, None], f[None, :]); HF.append(F[R > 0.25].sum() / F.sum())
    return len(sel), np.median(A), np.median(A1), np.median(A2), np.median(SK), np.median(KU), np.median(HF)
print('image                                  view      n   amp   acf1  acf2  skew   exkurt  HF>0.25')
for p in sys.argv[1:]:
    im = cv2.imread(p)
    for view, img in (('native', im), ('2250px', cv2.resize(im, (2250, int(im.shape[0] * 2250 / im.shape[1])), interpolation=cv2.INTER_AREA))):
        s = stats(img)
        if s: print(f'{p.split("/")[-1][:38]:<38} {view:<7} {s[0]:4d} {s[1]:5.2f}  {s[2]:4.2f}  {s[3]:4.2f}  {s[4]:+5.2f}  {s[5]:+5.2f}   {s[6]:.3f}')
