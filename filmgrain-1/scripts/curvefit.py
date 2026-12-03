"""Fit darktable rgbcurve nodes (linear domain, monotone Hermite) to a curve defined in an
encoded domain, such as a Lightroom point curve.

rgbcurve interpolates its nodes in the working space's LINEAR values. A curve designed on
gamma-encoded values is reproduced by nodes at x = decode(u), y = decode(C(u)), but the
spline between nodes then runs in linear space, so node placement decides the error.
Greedy insertion: add a node where the encoded-domain error peaks, until 20 nodes.
"""
import numpy as np

def srgb_dec(u):
    u = np.asarray(u, float)
    return np.where(u <= 0.04045, u / 12.92, ((u + 0.055) / 1.055) ** 2.4)

def srgb_enc(x):
    x = np.clip(np.asarray(x, float), 0, None)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)

ENCODINGS = {
    'srgb': (srgb_enc, srgb_dec),
    'g18': (lambda x: np.clip(x, 0, None) ** (1 / 1.8), lambda u: np.clip(u, 0, None) ** 1.8),
    'g22': (lambda x: np.clip(x, 0, None) ** (1 / 2.2), lambda u: np.clip(u, 0, None) ** 2.2),
}

EPS = 1e-6
def hermite_tangents(x, y):
    """darktable monotone_hermite_set, transcribed from src/common/curve_tools.c (5.6.1)."""
    n = len(x)
    delta = np.zeros(n); m = np.zeros(n + 1)
    for i in range(n - 1):
        delta[i] = (y[i + 1] - y[i]) / (x[i + 1] - x[i])
    delta[n - 1] = delta[n - 2]
    m[0] = delta[0]; m[n - 1] = delta[n - 1]
    for i in range(1, n - 1):
        m[i] = (delta[i - 1] + delta[i]) * 0.5
    for i in range(n):
        if abs(delta[i]) < EPS:
            m[i] = 0.0; m[i + 1] = 0.0
        else:
            a = m[i] / delta[i]; b = m[i + 1] / delta[i]
            tau = a * a + b * b
            if tau > 9.0:
                m[i] = 3.0 * a * delta[i] / np.sqrt(tau)
                m[i + 1] = 3.0 * b * delta[i] / np.sqrt(tau)
    return m[:n]

def hermite_eval(x, y, m, xv):
    xv = np.asarray(xv, float)
    n = len(x)
    iv = np.clip(np.searchsorted(x, xv, side='right') - 1, 0, n - 2)
    h = x[iv + 1] - x[iv]
    t = (xv - x[iv]) / h
    t2, t3 = t * t, t * t * t
    return ((2 * t3 - 3 * t2 + 1) * y[iv] + (t3 - 2 * t2 + t) * h * m[iv]
            + (-2 * t3 + 3 * t2) * y[iv + 1] + (t3 - t2) * h * m[iv + 1])

def fit_nodes(C, enc='srgb', max_nodes=20, grid=4096):
    """C: callable on encoded 0..1 -> encoded 0..1. Returns (nodes [(x_lin, y_lin)], max_err_8bit)."""
    E, D = ENCODINGS[enc]
    u = np.linspace(0, 1, grid)                       # evaluation grid, encoded domain
    target = np.clip(C(u), 0, 1)
    xs_u = [0.0, 1.0]
    def build(xs_u):
        xs_u = np.array(sorted(set(xs_u)))
        xl = D(xs_u); yl = D(np.clip(C(xs_u), 0, 1))
        return xl, yl
    while True:
        xl, yl = build(xs_u)
        m = hermite_tangents(xl, yl)
        got = E(np.clip(hermite_eval(xl, yl, m, D(u)), 0, 1))
        err = np.abs(got - target)
        if len(xs_u) >= max_nodes:
            break
        k = int(np.argmax(err))
        if u[k] in xs_u:
            break
        xs_u.append(float(u[k]))
    return list(zip(xl.tolist(), yl.tolist())), float(err.max() * 255)

if __name__ == '__main__':
    import sys, os
    sys.path.insert(0, os.path.dirname(__file__))
    from lrcurve import curves
    M, R, G, B = curves()
    for enc in ('srgb', 'g18', 'g22'):
        errs = []
        for C in (R, G, B):
            f = lambda u, C=C: C(M(u * 255)) / 255
            nodes, e = fit_nodes(f, enc)
            errs.append(round(e, 2))
        print(enc, 'max error per channel (8-bit levels):', errs)
