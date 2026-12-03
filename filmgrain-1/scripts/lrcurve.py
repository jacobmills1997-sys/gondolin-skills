"""Lightroom point-curve evaluation, reproducing the DNG SDK's spline (dng_spline_solver).

The SDK's solver: slopes start as the weighted average of neighbouring secant slopes, the end
slopes are extrapolated, then a tridiagonal system makes the curve C2-continuous; segments
are cubic Hermite. Lightroom point curves are given in 0..255 on its curve axis.
"""
import numpy as np

class DngSpline:
    def __init__(self, pts):
        pts = sorted(pts)
        self.X = np.array([p[0] for p in pts], float)
        self.Y = np.array([p[1] for p in pts], float)
        self.S = self._solve()

    def _solve(self):
        X, Y = self.X, self.Y
        n = len(X)
        S = np.zeros(n)
        if n < 2:
            return S
        A = X[1] - X[0]
        B = (Y[1] - Y[0]) / A
        S[0] = B
        for j in range(2, n):
            C = X[j] - X[j - 1]
            D = (Y[j] - Y[j - 1]) / C
            S[j - 1] = (B * C + D * A) / (A + C)
            A, B = C, D
        S[n - 1] = 2.0 * B - S[n - 2]
        S[0] = 2.0 * S[0] - S[1]
        if n > 2:
            E = np.zeros(n); F = np.zeros(n); G = np.zeros(n)
            F[0] = 0.5
            E[n - 1] = 0.5
            G[0] = 0.75 * (S[0] + S[1])
            G[n - 1] = 0.75 * (S[n - 2] + S[n - 1])
            for j in range(1, n - 1):
                A = (X[j + 1] - X[j - 1]) * 2.0
                E[j] = (X[j + 1] - X[j]) / A
                F[j] = (X[j] - X[j - 1]) / A
                G[j] = 1.5 * S[j]
            for j in range(1, n):
                A = 1.0 - F[j - 1] * E[j]
                if j != n - 1:
                    F[j] /= A
                G[j] = (G[j] - G[j - 1] * E[j]) / A
            for j in range(n - 2, -1, -1):
                G[j] = G[j] - F[j] * G[j + 1]
            S = G
        return S

    def __call__(self, x):
        x = np.asarray(x, float)
        X, Y, S = self.X, self.Y, self.S
        out = np.empty_like(x)
        lo = x <= X[0]; hi = x >= X[-1]
        out[lo] = Y[0]; out[hi] = Y[-1]
        mid = ~(lo | hi)
        xm = x[mid]
        j = np.clip(np.searchsorted(X, xm) - 1, 0, len(X) - 2)
        h = X[j + 1] - X[j]
        t = (xm - X[j]) / h
        t2, t3 = t * t, t * t * t
        out[mid] = ((2 * t3 - 3 * t2 + 1) * Y[j] + (t3 - 2 * t2 + t) * h * S[j]
                    + (-2 * t3 + 3 * t2) * Y[j + 1] + (t3 - t2) * h * S[j + 1])
        return out

# The Filmgrain_1 preset's curves, verbatim from the references' XMP (identical in all 10)
MASTER = [(0, 28), (38, 48), (86, 78), (135, 130), (188, 185), (255, 255)]
RED = [(0, 0), (32, 8), (48, 20), (68, 45), (78, 61), (116, 123), (140, 156), (172, 192), (255, 255)]
GREEN = [(0, 0), (31, 10), (47, 21), (83, 68), (102, 100), (116, 123), (172, 193), (185, 205), (255, 255)]
BLUE = [(0, 0), (26, 8), (45, 20), (78, 61), (104, 105), (115, 123), (133, 149), (172, 191), (231, 238), (255, 255)]

def curves():
    return DngSpline(MASTER), DngSpline(RED), DngSpline(GREEN), DngSpline(BLUE)

if __name__ == '__main__':
    M, R, G, B = curves()
    xs = np.array([0, 8, 16, 28, 40, 64, 96, 128, 160, 192, 224, 255], float)
    print('x        : ' + ' '.join(f'{v:6.0f}' for v in xs))
    print('master   : ' + ' '.join(f'{v:6.1f}' for v in M(xs)))
    for nm, C in (('R', R), ('G', G), ('B', B)):
        print(f'{nm} alone  : ' + ' '.join(f'{v:6.1f}' for v in C(xs)))
    for nm, C in (('R', R), ('G', G), ('B', B)):
        print(f'{nm}(M(x)) : ' + ' '.join(f'{v:6.1f}' for v in C(M(xs))))
    for nm, C in (('R', R), ('G', G), ('B', B)):
        print(f'M({nm}(x)) : ' + ' '.join(f'{v:6.1f}' for v in M(C(xs))))
