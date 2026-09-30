#!/usr/bin/env python3
"""cet: colour for data visualisation, done the way Kovesi's colorcet work says to.

Peter Kovesi, *Good Colour Maps: How to Design Them* (arXiv:1509.03700) and colorcet.com.
The central finding, and the reason this file exists: "The most important factor in designing
a colour map is to ensure that the magnitude of the incremental change in perceptual
lightness of the colours is uniform." Lightness is the primary channel; hue is secondary.

Everything here is measured, not eyeballed. Colour difference is Euclidean distance in OKLab
x 100 (dE), simulated for protanopia, deuteranopia and tritanopia (Vienot 1999 / Brettel LMS
projections) and for greyscale print. That method reproduces, to the decimal, every
separation figure recorded for the house palette when it was designed, and `selftest` holds
it to those numbers.

Commands:
  check HEX,HEX,...     measured verdict on a categorical palette (default: the house palette)
  diagnostic [HEX,...]  render real marks at real size under all five views, then LOOK at it
  design                search OKLCH for categorical palettes that pass every check
  maps                  list the bundled CET colour maps and the job each one is for
  ramp NAME [NAME...]   Kovesi's sine-ramp test image for a continuous map (flat spots)
  ordinal N             N distinguishable steps from a sequential map, for ordered categories
  selftest              prove the numbers still match the documented ones

Library (import cet): HOUSE, HOUSE_NAMES, MARKERS, oklab, oklch, simulate, delta_e,
contrast, check_palette, cmap, ordinal, sineramp, diagnostic.

Exit codes: 0 pass (warnings allowed), 1 usage error, 2 missing dependency, 4 check failed.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
MAPS_FILE = SKILL_DIR / "data" / "cet_maps.json"

# The house categorical palette: three slots, fixed order, dark to light, never cycled and
# never reordered. Designed from scratch against Kovesi. Three is the ceiling: split the
# panel rather than add a fourth. Marker shape is a third, non-colour channel.
HOUSE = ["#640032", "#006496", "#db7e00"]
HOUSE_NAMES = ["Angband", "Telperion", "Laurelin"]
MARKERS = ["o", "s", "^"]
SURFACE = "#ffffff"

MODES = ["normal", "protan", "deutan", "tritan", "grey"]
MODE_LABEL = {"normal": "normal vision", "protan": "protanopia", "deutan": "deuteranopia",
              "tritan": "tritanopia", "grey": "greyscale print"}

# Thresholds. dE is optimistic for thin marks (CIELAB-family spaces are uniform only at very
# low spatial frequency; a 2px line is high frequency), so a pair near a threshold is treated
# as failing it: the pass mark sits well above the floor.
DE_PASS, DE_FAIL = 15.0, 10.0          # worst case across all five views
HUE_PASS, HUE_FAIL = 60.0, 40.0        # OKLCH hue gap; a 39-degree pair failed in real use
CHROMA_FAIL, CHROMA_WARN = 0.06, 0.10  # below the floor a colour reads as grey
CHROMA_CAP = 0.20                      # above it, vivid colour segments the data by itself
CONTRAST_MARK = 3.0                    # WCAG 1.4.11 non-text contrast against the surface
DL_WARN = 0.10                         # adjacent slots closer in lightness are near-isoluminant
MAX_SLOTS = 3


class CetError(Exception):
    def __init__(self, msg: str, code: int = 1):
        super().__init__(msg)
        self.code = code


def say(msg: str = "") -> None:
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w")


# --------------------------------------------------------------------------- colour maths

def _hex(h: str) -> str:
    h = h.strip().lower()
    if not h.startswith("#"):
        h = "#" + h
    if len(h) == 4:
        h = "#" + "".join(c * 2 for c in h[1:])
    if len(h) != 7 or any(c not in "0123456789abcdef" for c in h[1:]):
        raise CetError(f"not a hex colour: {h}")
    return h


def _to_lin(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _from_lin(c: float) -> float:
    return 12.92 * c if c <= 0.0031308 else 1.055 * (max(c, 0.0) ** (1 / 2.4)) - 0.055


def hex_to_linear(h: str) -> tuple[float, float, float]:
    h = _hex(h)
    return tuple(_to_lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5))


def linear_to_hex(r: float, g: float, b: float) -> str:
    def byte(c):
        return max(0, min(255, int(round(_from_lin(c) * 255))))
    return "#%02x%02x%02x" % (byte(r), byte(g), byte(b))


def _oklab_lin(r: float, g: float, b: float) -> tuple[float, float, float]:
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def _oklab_to_lin(L: float, a: float, b: float) -> tuple[float, float, float]:
    l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s = (L - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def oklab(h: str) -> tuple[float, float, float]:
    return _oklab_lin(*hex_to_linear(h))


def oklch(h: str) -> tuple[float, float, float]:
    L, a, b = oklab(h)
    return L, math.hypot(a, b), math.degrees(math.atan2(b, a)) % 360


def oklch_to_hex(L: float, C: float, H: float) -> str | None:
    """The colour at (L, C, H), or None if it is outside the sRGB gamut."""
    a, b = C * math.cos(math.radians(H)), C * math.sin(math.radians(H))
    rgb = _oklab_to_lin(L, a, b)
    if any(c < -1e-4 or c > 1 + 1e-4 for c in rgb):
        return None
    return linear_to_hex(*rgb)


def max_chroma(L: float, H: float, cap: float = 0.4) -> float:
    lo, hi = 0.0, cap
    for _ in range(24):
        mid = (lo + hi) / 2
        if oklch_to_hex(L, mid, H) is None:
            hi = mid
        else:
            lo = mid
    return lo


# Vienot 1999 / Brettel dichromat projections in LMS space.
_M_LMS = [[17.8824, 43.5161, 4.11935], [3.45565, 27.1554, 3.86714], [0.0299566, 0.184309, 1.46709]]


def _inv3(m):
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


_M_RGB = _inv3(_M_LMS)
_SIM = {"protan": [[0, 2.02344, -2.52581], [0, 1, 0], [0, 0, 1]],
        "deutan": [[1, 0, 0], [0.494207, 0, 1.24827], [0, 0, 1]],
        "tritan": [[1, 0, 0], [0, 1, 0], [-0.395913, 0.801109, 0]]}


def _mul(m, v):
    return [sum(m[i][j] * v[j] for j in range(3)) for i in range(3)]


def simulate(h: str, mode: str) -> str:
    """How a colour reads under a colour-vision deficiency, or in greyscale print."""
    if mode == "normal":
        return _hex(h)
    lin = hex_to_linear(h)
    if mode == "grey":
        y = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
        return linear_to_hex(y, y, y)
    if mode not in _SIM:
        raise CetError(f"unknown view '{mode}'; use one of {', '.join(MODES)}")
    return linear_to_hex(*_mul(_M_RGB, _mul(_SIM[mode], _mul(_M_LMS, lin))))


def delta_e(a: str, b: str, mode: str = "normal") -> float:
    """OKLab distance x 100 between two colours as seen in the given view."""
    return 100 * math.dist(oklab(simulate(a, mode)), oklab(simulate(b, mode)))


def luminance(h: str) -> float:
    r, g, b = hex_to_linear(h)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def hue_gap(h1: float, h2: float) -> float:
    d = abs(h1 - h2) % 360
    return min(d, 360 - d)


# --------------------------------------------------------------------------- palette check

def check_palette(colors: list[str], surface: str = SURFACE, pairs: str = "all") -> dict:
    """Measure a categorical palette against every rule. Returns a report dict.

    pairs="all" when any two marks can sit side by side (small multiples, scatter, legends);
    pairs="adjacent" when only neighbours in the given order ever touch (a stacked bar).
    """
    cols = [_hex(c) for c in colors]
    surface = _hex(surface)
    if len(cols) < 1:
        raise CetError("give at least one colour")
    slots = []
    for c in cols:
        L, C, H = oklch(c)
        slots.append({"hex": c, "L": L, "C": C, "H": H, "contrast": contrast(c, surface)})
    idx_pairs = ([(i, j) for i in range(len(cols)) for j in range(i + 1, len(cols))]
                 if pairs == "all" else [(i, i + 1) for i in range(len(cols) - 1)])
    rows = []
    for i, j in idx_pairs:
        des = {m: delta_e(cols[i], cols[j], m) for m in MODES}
        chromatic = slots[i]["C"] >= 0.05 and slots[j]["C"] >= 0.05
        rows.append({"i": i, "j": j, "de": des,
                     "hue_gap": hue_gap(slots[i]["H"], slots[j]["H"]) if chromatic else None})

    findings: list[tuple[str, str]] = []

    def add(level, msg):
        findings.append((level, msg))

    if rows:
        worst = min(((r["de"][m], r, m) for r in rows for m in MODES), key=lambda t: t[0])
        v, r, m = worst
        where = f"slots {r['i'] + 1}-{r['j'] + 1}, {MODE_LABEL[m]}"
        if v < DE_FAIL:
            add("FAIL", f"worst-case separation dE {v:.1f} ({where}); below {DE_FAIL:g} two series "
                        f"merge for some readers or in print")
        elif v < DE_PASS:
            add("WARN", f"worst-case separation dE {v:.1f} ({where}); under {DE_PASS:g}, so thin "
                        f"lines are at risk: add markers or direct labels")
        else:
            add("PASS", f"worst-case separation dE {v:.1f} ({where}), threshold {DE_PASS:g}")
        gaps = [(r["hue_gap"], r) for r in rows if r["hue_gap"] is not None]
        if gaps:
            g, r = min(gaps, key=lambda t: t[0])
            where = f"slots {r['i'] + 1}-{r['j'] + 1}"
            if g < HUE_FAIL:
                add("FAIL", f"hue adjacency {g:.0f} deg ({where}); where series cross, lightness cannot "
                            f"separate them and these read as the same colour family")
            elif g < HUE_PASS:
                add("WARN", f"hue adjacency {g:.0f} deg ({where}); fine if these two never cross or "
                            f"run close, weak if they do")
            else:
                add("PASS", f"hue adjacency {g:.0f} deg minimum ({where}), threshold {HUE_PASS:g}")
    for k, s in enumerate(slots, 1):
        if s["C"] < CHROMA_FAIL:
            add("FAIL", f"slot {k} {s['hex']} has chroma {s['C']:.3f}: it reads as grey and cannot "
                        f"carry a series. Grey is for chrome and reference marks only")
        elif s["C"] < CHROMA_WARN:
            add("WARN", f"slot {k} {s['hex']} chroma {s['C']:.3f} is close to reading as grey")
        if s["C"] > CHROMA_CAP:
            add("WARN", f"slot {k} {s['hex']} chroma {s['C']:.3f} is vivid; separation should come "
                        f"from lightness, not saturation")
        if s["contrast"] < CONTRAST_MARK:
            add("WARN", f"slot {k} {s['hex']} is {s['contrast']:.2f}:1 on {surface}; below "
                        f"{CONTRAST_MARK:g}:1 give it direct labels and a table twin")
    Ls = sorted(s["L"] for s in slots)
    if len(Ls) > 1:
        dl = min(b - a for a, b in zip(Ls, Ls[1:]))
        if dl < DL_WARN:
            add("WARN", f"two slots sit {dl:.3f} apart in lightness; near-isoluminant pairs vanish in "
                        f"greyscale and under low contrast")
    if len(slots) > MAX_SLOTS:
        add("WARN", f"{len(slots)} slots; the house ceiling is {MAX_SLOTS}. Split into panels "
                    f"(small multiples) before adding colours")
    order = [s["L"] for s in slots]
    if len(order) > 1 and order != sorted(order):
        add("NOTE", "slots are not ordered dark to light; the house convention fixes that order")
    verdict = "FAIL" if any(l == "FAIL" for l, _ in findings) else (
        "WARN" if any(l == "WARN" for l, _ in findings) else "PASS")
    return {"surface": surface, "slots": slots, "pairs": rows, "findings": findings,
            "verdict": verdict, "pair_mode": pairs}


def report_text(rep: dict) -> str:
    out = [f"palette check: {len(rep['slots'])} colour(s) on {rep['surface']}  "
           f"(pairs: {rep['pair_mode']})",
           "  slot  hex       L      C      H    contrast"]
    for k, s in enumerate(rep["slots"], 1):
        out.append(f"  {k:<4}  {s['hex']}  {s['L']:.3f}  {s['C']:.3f}  {s['H']:3.0f}  {s['contrast']:5.2f}:1")
    if rep["pairs"]:
        out.append("  pair       normal protan deutan tritan   grey  hue gap")
        for r in rep["pairs"]:
            d = r["de"]
            hg = "  -" if r["hue_gap"] is None else f"{r['hue_gap']:4.0f}"
            out.append(f"  {r['i'] + 1}-{r['j'] + 1}      " + " ".join(f"{d[m]:6.1f}" for m in MODES)
                       + f"   {hg}")
    for level, msg in rep["findings"]:
        out.append(f"  {level:<5} {msg}")
    out.append(f"  verdict: {rep['verdict']}")
    return "\n".join(out)


# --------------------------------------------------------------------------- design search

def design(n: int = 3, surface: str = SURFACE, keep: list[str] | None = None, top: int = 5,
           chroma_cap: float = 0.16, hue_step: int | None = None, L_lo: float = 0.32,
           L_hi: float | None = None) -> list[dict]:
    """Search OKLCH for categorical palettes that pass every check, best worst-case first.

    Lightness levels are fixed first and spread evenly (lightness is the primary channel);
    hue is then searched to maximise the worst case across all five views, subject to the
    hue-adjacency floor. Chroma is capped, never used to buy separation. `keep` pins
    colours (a brand colour, say) and fills the remaining slots around them.
    """
    try:
        import numpy as np
    except ImportError:
        raise CetError("design needs numpy", 2)
    surface = _hex(surface)
    keep = [_hex(k) for k in (keep or [])]
    if n < 2 or n > 5:
        raise CetError("design searches 2 to 5 slots (the house ceiling is 3)")
    free = n - len(keep)
    if free < 1:
        raise CetError("nothing to search: every slot is kept")
    light_surface = luminance(surface) > 0.5
    if L_hi is None:
        # the lightest level that still clears about 3:1 against a light surface (the house
        # palette's lightest slot sits at 0.680 and exactly 3.00:1)
        L_hi = 0.675 if light_surface else 0.92
        if not light_surface:
            L_lo = 0.55
    kept_L = [oklch(k)[0] for k in keep]
    levels = list(np.linspace(L_lo, L_hi, n))
    for kl in kept_L:  # the kept colours take the nearest levels
        levels.pop(int(np.argmin([abs(x - kl) for x in levels])))
    step = hue_step or {1: 3, 2: 3, 3: 4, 4: 8, 5: 12}[free]
    hues = list(range(0, 360, step))

    def views(h):
        return [oklab(simulate(h, m)) for m in MODES]

    cand = []  # per free slot: list of (hex, H, views)
    for L in levels:
        opts = []
        for H in hues:
            C = min(chroma_cap, max_chroma(L, H))
            if C < CHROMA_WARN:
                continue
            hx = oklch_to_hex(L, C, H)
            if hx and contrast(hx, surface) >= (CONTRAST_MARK - 0.1 if light_surface else 1.0):
                opts.append((hx, H, views(hx)))
        if not opts:
            raise CetError(f"no usable colour at lightness {L:.2f} on {surface}")
        cand.append(opts)
    kept = [(k, oklch(k)[2], views(k)) for k in keep]

    V = [np.array([o[2] for o in opts]) for opts in cand]            # (k, 5, 3)
    Hs = [np.array([o[1] for o in opts], dtype=float) for opts in cand]
    KV = [np.array(k[2]) for k in kept]
    KH = [k[1] for k in kept]

    def pair_de(a, b):   # a (i,5,3), b (j,5,3) -> worst over views (i,j)
        return (np.linalg.norm(a[:, None] - b[None, :], axis=-1).min(axis=-1)) * 100

    def pair_hue(a, b):
        d = np.abs(a[:, None] - b[None, :]) % 360
        return np.minimum(d, 360 - d)

    shape = [len(v) for v in V]
    worst = np.full(shape, np.inf)
    gap = np.full(shape, np.inf)
    for i in range(free):
        for j in range(i + 1, free):
            de, hg = pair_de(V[i], V[j]), pair_hue(Hs[i], Hs[j])
            idx = [None] * free
            idx[i], idx[j] = slice(None), slice(None)
            sl = tuple(s if s is not None else np.newaxis for s in idx)
            worst = np.minimum(worst, de[sl])
            gap = np.minimum(gap, hg[sl])
        for kv, kh in zip(KV, KH):
            de = (np.linalg.norm(V[i] - kv[None], axis=-1).min(axis=-1)) * 100
            d = np.abs(Hs[i] - kh) % 360
            hg = np.minimum(d, 360 - d)
            sl = tuple(slice(None) if k == i else np.newaxis for k in range(free))
            worst = np.minimum(worst, de[sl])
            gap = np.minimum(gap, hg[sl])
    for a in range(len(KV)):
        for b in range(a + 1, len(KV)):
            worst = np.minimum(worst, 100 * float(np.linalg.norm(KV[a] - KV[b], axis=-1).min()))
    score = np.where(gap >= HUE_PASS, worst, -1.0)
    flat = np.argsort(score, axis=None)[::-1]
    pool, seen = [], set()
    for f in flat:
        if len(pool) >= top * 20 or score.flat[f] <= 0:
            break
        pick = np.unravel_index(f, shape)
        pal = sorted(keep + [cand[s][pick[s]][0] for s in range(free)], key=lambda h: oklch(h)[0])
        # one result per combination of hue families, so the options genuinely differ
        sig = tuple(round(oklch(h)[2] / 20) % 18 for h in pal)
        if sig in seen:
            continue
        seen.add(sig)
        pool.append({"palette": pal, "worst": float(score.flat[f]), "report": check_palette(pal, surface)})
    rank = {"PASS": 0, "WARN": 1, "FAIL": 2}
    pool.sort(key=lambda r: (rank[r["report"]["verdict"]], -r["worst"]))
    return pool[:top]


# --------------------------------------------------------------------------- colour maps

_MAPS: dict | None = None


def _maps() -> dict:
    global _MAPS
    if _MAPS is None:
        _MAPS = json.loads(MAPS_FILE.read_text(encoding="utf-8"))["maps"]
    return _MAPS


def map_colors(name: str) -> list[str]:
    """256 hex colours of a CET map: bundled subset first, then the colorcet package."""
    for key, m in _maps().items():
        if name == key or name in m["aliases"]:
            return list(m["colors"])
    try:
        import colorcet
        from matplotlib.colors import to_hex
        cm = colorcet.cm[name]
        return [to_hex(cm(i / 255)) for i in range(256)]
    except Exception:
        raise CetError(f"no colour map '{name}'. Bundled: {', '.join(_maps())}. "
                       f"Install the colorcet package for all of Kovesi's maps.")


def cmap(name: str = "CET_L20", reverse: bool = False):
    """A matplotlib colormap for a CET map (CET_L20 is the general-purpose sequential)."""
    from matplotlib.colors import ListedColormap
    cols = map_colors(name)
    return ListedColormap(cols[::-1] if reverse else cols, name=name + ("_r" if reverse else ""))


def ordinal(n: int, name: str = "CET_L20", surface: str = SURFACE, min_contrast: float = 2.0,
            dark_L: float = 0.35, min_de: float = DE_FAIL) -> list[str]:
    """n steps from a sequential map for ORDERED categories, dark to light.

    Steps are equal in OKLab lightness across the part of the map that stays visible on the
    surface. Three alpha levels of one grey were once indistinguishable; these are real steps.
    """
    cols = map_colors(name)
    usable = [c for c in cols if contrast(c, surface) >= min_contrast and oklch(c)[0] >= dark_L]
    if len(usable) < n:
        raise CetError(f"{name} has too little usable range on {surface} for {n} steps")
    Ls = [oklch(c)[0] for c in usable]
    lo, hi = min(Ls), max(Ls)
    targets = [lo + (hi - lo) * k / (n - 1) for k in range(n)] if n > 1 else [(lo + hi) / 2]
    steps = [min(usable, key=lambda c: abs(oklch(c)[0] - t)) for t in targets]
    gaps = [delta_e(a, b) for a, b in zip(steps, steps[1:])]
    if gaps and min(gaps) < min_de:
        raise CetError(f"{n} steps from {name} are only dE {min(gaps):.1f} apart (need {min_de:g}). "
                       f"Use fewer steps or a map with more lightness range (CET_L20, CET_L16, "
                       f"CET_CBL2); pass min_de=0 only if the steps are also labelled.", 4)
    return steps


def sineramp(rows: int = 256, cols: int = 512, amp: float = 12.5, wavelen: int = 8, p: float = 2):
    """Kovesi's sine-on-a-ramp test image, values in [0, 1].

    A sine wave on a ramp, its amplitude fading from full at the top to zero at the bottom.
    Through a good map the ripple stays equally visible across the whole width; a flat spot
    shows as a band where it disappears. After P. Kovesi's MATLAB sineramp (2013-2014).
    """
    import numpy as np
    cols = int(cols / wavelen) * wavelen
    fx = amp * np.sin(2 * np.pi * np.arange(cols) / wavelen)
    A = (np.arange(rows, 0, -1) / (rows - 1)) ** p
    im = A[:, None] * fx[None, :] + (np.arange(cols) / cols)[None, :] * (255 - 2 * amp)
    im = im - im.min(axis=1, keepdims=True)
    return im / im.max(axis=1, keepdims=True)


# --------------------------------------------------------------------------- pictures

def _mpl():
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        return plt
    except ImportError:
        raise CetError("this command needs matplotlib", 2)


def diagnostic(colors: list[str] | None = None, out: str = "palette_diagnostic.png",
               surface: str = SURFACE, names: list[str] | None = None) -> str:
    """Render the palette as REAL marks at REAL size under all five views.

    Kovesi's test images exist because numbers alone do not tell you whether a map works.
    Rows: crossing lines (the hard case: where series run close, position cannot tell them
    apart and colour must), adjacent bars, and a cluster of small scatter marks.
    """
    plt = _mpl()
    import numpy as np
    cols = [_hex(c) for c in (colors or HOUSE)]
    names = names or ([f"{HOUSE_NAMES[i]} (slot {i + 1})" for i in range(len(cols))]
                      if colors is None else [f"slot {i + 1} {c}" for i, c in enumerate(cols)])
    lines = [[73, 65, 62, 43, 70, 67, 79], [17, 25, 21, 43, 23, 25, 15], [10, 10, 16, 13, 7, 7, 6],
             [40, 52, 30, 45, 55, 48, 60], [60, 35, 50, 20, 40, 30, 45]]
    rng = np.random.default_rng(7)
    fig, axes = plt.subplots(3, len(MODES), figsize=(3.1 * len(MODES), 8.2), facecolor=surface)
    for c_idx, mode in enumerate(MODES):
        seen = [simulate(c, mode) for c in cols]
        ax = axes[0, c_idx]
        for i, c in enumerate(seen):
            vals = lines[i % len(lines)]
            ax.plot(range(len(vals)), vals, color=c, linewidth=2.2, marker=MARKERS[i % 3],
                    markersize=7.5, markeredgewidth=0, label=names[i])
        ax.set_ylim(0, 100)
        ax.set_title(MODE_LABEL[mode], loc="left", fontsize=10)
        ax = axes[1, c_idx]
        x = np.arange(4)
        w = 0.8 / len(seen)
        for i, c in enumerate(seen):
            ax.bar(x + i * w, [3 + i, 5 - i, 4, 2 + (i % 2)], width=w, color=c, linewidth=0)
        ax = axes[2, c_idx]
        for i, c in enumerate(seen):
            pts = rng.normal(loc=(i * 0.6, (i % 2) * 0.6), scale=0.45, size=(30, 2))
            ax.scatter(pts[:, 0], pts[:, 1], s=16, color=c, marker=MARKERS[i % 3], linewidths=0)
        for r in range(3):
            a = axes[r, c_idx]
            a.set_facecolor(surface)
            a.set_xticks([])
            a.set_yticks([])
            for s in ("top", "right"):
                a.spines[s].set_visible(False)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.01, 0.965), ncol=len(cols),
               frameon=False, fontsize=9)
    fig.suptitle("Can every series still be told apart? Real marks, real size, five views.",
                 x=0.01, ha="left", fontsize=12)
    fig.tight_layout(rect=[0, 0, 1, 0.925])
    fig.savefig(out, dpi=150)
    plt.close(fig)
    return out


def render_ramps(names: list[str], out: str = "ramp_test.png") -> str:
    """Each map through Kovesi's sine-ramp, beside its greyscale lightness profile."""
    plt = _mpl()
    import numpy as np
    from matplotlib.colors import to_rgb
    im = sineramp()
    fig, axes = plt.subplots(len(names), 2, figsize=(11, 1.9 * len(names) + 0.4), squeeze=False)
    for r, name in enumerate(names):
        cols = map_colors(name)
        rgb = np.array([to_rgb(c) for c in cols])[(im * 255).astype(int)]
        grey = np.array([oklch(c)[0] for c in cols])[(im * 255).astype(int)]
        axes[r, 0].imshow(rgb, aspect="auto")
        axes[r, 1].imshow(grey, cmap="gray", vmin=0, vmax=1, aspect="auto")
        axes[r, 0].set_title(f"{name}: look for bands where the ripple vanishes", loc="left", fontsize=9)
        axes[r, 1].set_title("OKLab lightness of the same image", loc="left", fontsize=9)
        for a in axes[r]:
            a.set_xticks([])
            a.set_yticks([])
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    plt.close(fig)
    return out


# --------------------------------------------------------------------------- selftest

# Separations recorded when the house palette was designed (normal, protan, deutan, tritan,
# grey), and the rejected first attempt, whose better score hid a 39-degree hue clash.
DOCUMENTED = {
    ("#640032", "#006496"): (26.1, 26.0, 18.9, 31.6, 17.3),
    ("#640032", "#db7e00"): (38.5, 40.7, 38.2, 36.9, 36.1),
    ("#006496", "#db7e00"): (33.4, 25.1, 32.6, 44.8, 18.8),
}
DOCUMENTED_LCH = {"#640032": (0.326, 0.132, 360), "#006496": (0.481, 0.111, 241),
                  "#db7e00": (0.680, 0.157, 62)}
REJECTED_VIOLET = ["#290088", "#006496", "#db7e00"]


def selftest() -> int:
    fails = []
    for (a, b), want in DOCUMENTED.items():
        got = tuple(round(delta_e(a, b, m), 1) for m in MODES)
        if got != want:
            fails.append(f"dE {a} vs {b}: got {got}, documented {want}")
    for h, (L, C, H) in DOCUMENTED_LCH.items():
        gL, gC, gH = oklch(h)
        if (round(gL, 3), round(gC, 3), round(gH) % 360) != (L, C, H % 360):
            fails.append(f"OKLCH {h}: got {gL:.3f} {gC:.3f} {gH:.0f}")
    rep = check_palette(HOUSE)
    if rep["verdict"] == "FAIL":
        fails.append("the house palette fails its own check")
    # The rejected violet scored HIGHER on dE and still failed in use; the hue check must see it.
    rv = check_palette(REJECTED_VIOLET)
    rv_worst = min(r["de"][m] for r in rv["pairs"] for m in MODES)
    if round(rv_worst, 1) != 18.8:
        fails.append(f"rejected violet worst dE {rv_worst:.1f}, documented 18.8")
    if not any(l == "FAIL" and "hue adjacency" in m for l, m in rv["findings"]):
        fails.append("the hue-adjacency check did not catch the rejected violet (39 degrees)")
    grey_series = check_palette(["#52514e", "#eb6834", "#199e70"])
    if not any(l == "FAIL" and "reads as grey" in m for l, m in grey_series["findings"]):
        fails.append("a grey series (#52514e) was not failed")
    if round(contrast("#199e70", "#fcfcfb"), 2) != 3.32 or round(contrast("#1baf7a", "#fcfcfb"), 2) != 2.74:
        fails.append("contrast ratios no longer match the recorded 3.32:1 and 2.74:1")
    for name in _maps():
        if len(map_colors(name)) != 256:
            fails.append(f"map {name} is not 256 colours")
    steps = ordinal(5)
    if len(set(steps)) != 5 or min(delta_e(a, b) for a, b in zip(steps, steps[1:])) < DE_FAIL:
        fails.append(f"ordinal(5) steps are not distinguishable: {steps}")
    try:
        import numpy  # noqa: F401
        have_numpy = True
    except ImportError:
        have_numpy = False
        say("  note: numpy absent, so design() was not exercised")
    if have_numpy:
        # A skipped check must not read as a pass: any error here is a failure.
        try:
            found = design(3, top=1)
            if not found or found[0]["report"]["verdict"] == "FAIL":
                fails.append("design() found no passing three-slot palette on white")
        except CetError as e:
            fails.append(f"design() raised: {e}")
    if fails:
        say("SELFTEST FAILED")
        for f in fails:
            say(f"  - {f}")
        return 4
    say("SELFTEST PASSED: documented separations reproduced to 0.1, hue check catches the "
        "rejected violet, grey series fails, contrast, maps, ordinal and design all verified")
    return 0


# --------------------------------------------------------------------------- CLI

def _split(s: str) -> list[str]:
    return [x for x in (p.strip() for p in s.replace(" ", ",").split(",")) if x]


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="cet.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("check", help="measured verdict on a categorical palette")
    a.add_argument("colors", nargs="?", help="comma-separated hex colours (default: house palette)")
    a.add_argument("--surface", default=SURFACE)
    a.add_argument("--pairs", choices=["all", "adjacent"], default="all")
    a = sub.add_parser("diagnostic", help="render real marks under five views")
    a.add_argument("colors", nargs="?")
    a.add_argument("--surface", default=SURFACE)
    a.add_argument("--out", default="palette_diagnostic.png")
    a = sub.add_parser("design", help="search for categorical palettes that pass")
    a.add_argument("--n", type=int, default=3)
    a.add_argument("--surface", default=SURFACE)
    a.add_argument("--keep", help="comma-separated colours to pin (brand colours)")
    a.add_argument("--top", type=int, default=5)
    a.add_argument("--chroma-cap", type=float, default=0.16)
    sub.add_parser("maps", help="list bundled CET maps")
    a = sub.add_parser("ramp", help="sine-ramp test image for continuous maps")
    a.add_argument("names", nargs="+")
    a.add_argument("--out", default="ramp_test.png")
    a = sub.add_parser("ordinal", help="N steps for ordered categories")
    a.add_argument("n", type=int)
    a.add_argument("--map", default="CET_L20")
    a.add_argument("--surface", default=SURFACE)
    sub.add_parser("selftest", help="verify against the documented numbers")
    args = p.parse_args(argv)
    try:
        if args.cmd == "check":
            rep = check_palette(_split(args.colors) if args.colors else HOUSE, args.surface, args.pairs)
            say(report_text(rep))
            return 4 if rep["verdict"] == "FAIL" else 0
        if args.cmd == "diagnostic":
            out = diagnostic(_split(args.colors) if args.colors else None, args.out, args.surface)
            say(f"wrote {out}. Look at it: every series must stay separable in every column.")
            return 0
        if args.cmd == "design":
            res = design(args.n, args.surface, _split(args.keep) if args.keep else None, args.top,
                         args.chroma_cap)
            if not res:
                say("no palette passed; relax --chroma-cap or reduce --n")
                return 4
            for k, r in enumerate(res, 1):
                say(f"#{k}  {','.join(r['palette'])}   worst dE {r['worst']:.1f}   "
                    f"verdict {r['report']['verdict']}")
            say("Check the favourite with `diagnostic`, then name the slots. Choosing among these "
                "is judgment: hue families, meaning, and how often the series will cross.")
            return 0
        if args.cmd == "maps":
            for key, m in _maps().items():
                say(f"{key:10s} {m['note']}   ({', '.join(a for a in m['aliases'] if a != key)})")
            say("Any other CET or colorcet name works too if the colorcet package is installed.")
            return 0
        if args.cmd == "ramp":
            say(f"wrote {render_ramps(args.names, args.out)}. The ripple should be equally "
                f"visible across the full width; bands where it vanishes are flat spots.")
            return 0
        if args.cmd == "ordinal":
            steps = ordinal(args.n, args.map, args.surface)
            say(",".join(steps))
            for a_, b_ in zip(steps, steps[1:]):
                say(f"  {a_} -> {b_}  dE {delta_e(a_, b_):.1f}")
            return 0
        if args.cmd == "selftest":
            return selftest()
    except CetError as e:
        say(f"error: {e}")
        return e.code
    return 1


if __name__ == "__main__":
    sys.exit(main())
