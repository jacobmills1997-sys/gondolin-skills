#!/usr/bin/env python3
"""plotkit: the house plotting standard as a library, plus a lint that runs on every save.

Library defaults are the enemy here: grey axis chrome, a hue-only palette that merges in
print, rotated labels, legends dropped over the data, text that overprints when a subtitle
wraps. Every one of those shipped on a real chart at least once. This module makes the house
standard the path of least resistance and makes the failures loud:

    import sys; sys.path.insert(0, "<plot-maker>/scripts")
    import plotkit as pk
    fig, ax = pk.figure("report")
    ax.plot(x, y, **pk.line(0), label="Series A")
    pk.frame(fig, title="What the chart shows", footer="Source: ...")
    pk.save(fig, "plots/chart.png", table=df)   # lint, PNG, CSV twin

Colour comes from the colorcet skill (sibling folder): the house palette, CET maps and the
colour measurements all live there, once.

Layout is measured, never guessed. Title, subtitle, legend and footer get bands sized from
their rendered heights, the axes get the rest through constrained layout, and then the layout
is frozen so labels can be de-overlapped in final screen positions. Labels are wrapped, never
rotated.

CLI: python3 plotkit.py selftest | demo DIR | contact PNG... | presets | doctor
"""

from __future__ import annotations

import csv
import math
import os
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parent.parent


def _load_cet():
    env = os.environ.get("COLORCET_SKILL")
    for cand in ([Path(env) / "scripts"] if env else []) + [SKILLS / "colorcet" / "scripts"]:
        if (cand / "cet.py").is_file():
            sys.path.insert(0, str(cand))
            import cet
            return cet
    raise ImportError("plot-maker needs the colorcet skill beside it (skills/colorcet/scripts/cet.py) "
                      "or COLORCET_SKILL pointing at that skill's folder")


cet = _load_cet()

try:
    import matplotlib  # noqa: E402
except ImportError:
    sys.exit("plot-maker needs matplotlib and numpy: python3 -m pip install --user matplotlib numpy "
             "Pillow  (Debian/Ubuntu: sudo apt install python3-matplotlib python3-numpy python3-pil)")

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import to_hex  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

# --------------------------------------------------------------------------- tokens

SLOTS = list(cet.HOUSE)
SLOT_NAMES = list(cet.HOUSE_NAMES)
MARKERS = list(cet.MARKERS)
SURFACE = "#ffffff"
INK = "#000000"          # titles, labels, ticks, spines: black, never grey
INK_SOFT = "#3a3a3a"     # footer and leader lines
GRID = "#cccccc"         # the only recessive element
REFERENCE = "#6b6b6b"    # chance baselines, thresholds, null marks: reference only, 5.3:1
LINE_W, MARKER_SIZE = 2.2, 7.5
FONT = ["DejaVu Sans"]   # ships with matplotlib, so every machine renders the same text
REF_GID = "pk-reference"

BASE_SIZES = {"title": 15.0, "subtitle": 10.5, "panel": 11.0, "label": 10.0, "tick": 9.5,
              "legend": 10.0, "annotation": 9.0, "footer": 8.5}

PRESETS = {
    # name: width, height (None = grows to fit), dpi, type scale, plot height per row (in)
    "report":   dict(width=8.0, height=None, dpi=200, scale=1.0, plot_h=3.4,
                     note="documents and reports; height grows with the text bands"),
    "wide":     dict(width=8.0, height=4.5, dpi=200, scale=1.1, plot_h=None,
                     note="1600x900, 16:9: X, LinkedIn, slides at small size"),
    "slide":    dict(width=13.333, height=7.5, dpi=150, scale=1.6, plot_h=None,
                     note="2000x1125 presentation slide"),
    "square":   dict(width=5.4, height=5.4, dpi=200, scale=1.05, plot_h=None,
                     note="1080x1080, Instagram feed"),
    "portrait": dict(width=5.4, height=6.75, dpi=200, scale=1.05, plot_h=None,
                     note="1080x1350, Instagram 4:5"),
}

PAD = 0.14    # inches around the frame
GAP = 0.08    # inches between stacked header elements


class PlotCheckError(Exception):
    pass


def say(msg: str = "") -> None:
    try:
        print(msg, flush=True)
    except BrokenPipeError:
        sys.stdout = open(os.devnull, "w")


# --------------------------------------------------------------------------- style

def apply(scale: float = 1.0) -> None:
    """House rcParams. figure() calls this; call it directly only for non-plotkit figures."""
    s = {k: v * scale for k, v in BASE_SIZES.items()}
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": FONT,
        "text.parse_math": False,          # a $ in a label is money, not math mode
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "text.color": INK, "axes.labelcolor": INK, "axes.edgecolor": INK,
        "xtick.color": INK, "ytick.color": INK, "xtick.labelcolor": INK, "ytick.labelcolor": INK,
        "axes.titlecolor": INK, "axes.titlelocation": "left", "axes.titlesize": s["panel"],
        "axes.titleweight": "bold", "axes.titlepad": 8,
        "axes.labelsize": s["label"], "xtick.labelsize": s["tick"], "ytick.labelsize": s["tick"],
        "legend.fontsize": s["legend"], "font.size": s["label"],
        "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
        "xtick.major.size": 3.0, "ytick.major.size": 3.0, "xtick.minor.size": 0, "ytick.minor.size": 0,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
        "grid.linestyle": "-", "axes.axisbelow": True,
        "axes.prop_cycle": matplotlib.cycler(color=SLOTS),
        "lines.linewidth": LINE_W, "lines.markersize": MARKER_SIZE, "lines.markeredgewidth": 0,
        "lines.solid_capstyle": "round", "patch.linewidth": 0,
        "scatter.edgecolors": "none",
        "legend.frameon": False, "legend.handlelength": 1.8, "legend.borderpad": 0.0,
        "legend.columnspacing": 1.8, "legend.labelspacing": 0.45,
        "figure.dpi": 100, "savefig.dpi": 200,
    })


def line(i: int, dense: bool = False, markers: bool = True, **override) -> dict:
    """Style for series i: house slot colour plus its marker shape, a non-colour channel.
    Keyword overrides replace single settings: pk.line(0, linewidth=0) for a points-only panel."""
    _check_slot(i)
    d = dict(color=SLOTS[i], linewidth=LINE_W, marker=MARKERS[i] if markers else None,
             markersize=MARKER_SIZE, markeredgewidth=0, zorder=3 + i)
    if dense and markers:
        d["markevery"] = 0.1   # dense series: markers along the line, not on every point
    d.update(override)
    return d


def bar(i: int, **override) -> dict:
    _check_slot(i)
    return {**dict(color=SLOTS[i], edgecolor="none", linewidth=0, zorder=3), **override}


def dot(i: int, size: float = 28, **override) -> dict:
    _check_slot(i)
    return {**dict(color=SLOTS[i], marker=MARKERS[i], s=size, linewidths=0, zorder=3 + i), **override}


def _check_slot(i: int) -> None:
    if not 0 <= i < len(SLOTS):
        raise ValueError(f"series slot {i}: the house palette has {len(SLOTS)} slots. Split the "
                         f"chart into panels (small multiples) instead of adding colours.")


def refline(ax, y=None, x=None, label=None, style="--"):
    """A reference mark (threshold, chance rate, zero): grey, dashed, excluded from series checks."""
    kw = dict(color=REFERENCE, linewidth=1.2, linestyle=style, zorder=2, label=label or "_ref")
    art = ax.axhline(y, **kw) if y is not None else ax.axvline(x, **kw)
    art.set_gid(REF_GID)
    return art


def refbar(ax, x, height, width=0.8, label=None, horizontal=False, **kw):
    """Reference bars (expected by chance, prior period): grey, tagged as reference."""
    fn = ax.barh if horizontal else ax.bar
    bars = fn(x, height, width, color=REFERENCE, edgecolor="none", label=label or "_ref", zorder=2, **kw)
    for b in bars:
        b.set_gid(REF_GID)
    return bars


def text_color(hex_color: str, bg: str = SURFACE) -> str:
    """The series colour for TEXT: same hue, darkened only as far as 4.5:1 needs.
    Slot 3 is 3.00:1 on white, fine for a line and too faint for a label."""
    if cet.contrast(hex_color, bg) >= 4.5:
        return hex_color
    L, C, H = cet.oklch(hex_color)
    while L > 0.05:
        L -= 0.01
        c = C
        while c > 0 and cet.oklch_to_hex(L, c, H) is None:
            c -= 0.005
        h = cet.oklch_to_hex(L, max(c, 0), H)
        if h and cet.contrast(h, bg) >= 4.5:
            return h
    return INK


def integer_axis(ax, axis: str = "y") -> None:
    """Whole-number ticks for counts: no 2.5 events."""
    from matplotlib.ticker import MaxNLocator
    (ax.yaxis if axis == "y" else ax.xaxis).set_major_locator(MaxNLocator(integer=True))


def grid(ax, axis: str = "y") -> None:
    """Gridlines on the value axis only: axis="x" for horizontal bars."""
    ax.grid(False)
    ax.grid(True, axis=axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def cmap(name: str = "CET_L20", reverse: bool = False):
    """A CET colour map (see the colorcet skill's reference/maps.md for which one)."""
    return cet.cmap(name, reverse)


def ordinal(n: int, name: str = "CET_L20") -> list[str]:
    return cet.ordinal(n, name)


# --------------------------------------------------------------------------- formatters

def usd(v, _=None) -> str:
    v = float(v)
    if abs(v) >= 1e6:
        return f"${v / 1e6:,.1f}M".replace(".0M", "M")
    if abs(v) >= 1e3:
        return f"${v / 1e3:,.0f}k"
    return f"${v:,.0f}"


def usd_exact(v, _=None) -> str:
    """Dollars to the unit, for data labels: an axis may round, a label may not."""
    return f"${float(v):,.0f}"


def pct(v, _=None, digits: int = 0) -> str:
    return f"{float(v):.{digits}f}%"


def count(v, _=None) -> str:
    return f"{int(round(float(v))):,}"


FMT_USD, FMT_PCT, FMT_COUNT = FuncFormatter(usd), FuncFormatter(pct), FuncFormatter(count)


# --------------------------------------------------------------------------- figure + frame

def figure(preset: str = "report", nrows: int = 1, ncols: int = 1, sharex=False, sharey=False,
           plot_h: float | None = None, **subplot_kw):
    """A figure in a preset size with house style. Returns (fig, ax) or (fig, axes array).

    Comparable panels should share their value axis (sharey=True): nothing is zoomed to its
    own range, so any two panels can be compared honestly.
    """
    if preset not in PRESETS:
        raise ValueError(f"unknown preset '{preset}'; one of {', '.join(PRESETS)}")
    p = PRESETS[preset]
    apply(p["scale"])
    ph = plot_h or p["plot_h"]
    height = p["height"] or (nrows * ph + 1.6)
    fig = plt.figure(figsize=(p["width"], height), layout="constrained")
    axes = fig.subplots(nrows, ncols, sharex=sharex, sharey=sharey, squeeze=True, **subplot_kw)
    fig._pk = {"preset": preset, "p": p, "plot_h": ph, "nrows": nrows, "ncols": ncols,
               "jobs": [], "framed": False, "scale": p["scale"]}
    return fig, axes


def _state(fig):
    if not hasattr(fig, "_pk"):
        raise ValueError("this figure was not made by plotkit.figure()")
    return fig._pk


def _wrap_to(fig, text: str, size: float, width_in: float, **kw) -> str:
    """Wrap text to a width in inches, measured with the real renderer, not guessed."""
    r = fig.canvas.get_renderer()
    words = text.split()
    lines, cur = [], ""
    probe = fig.text(0, 0, "", fontsize=size, **kw)
    for w in words:
        trial = (cur + " " + w).strip()
        probe.set_text(trial)
        if probe.get_window_extent(r).width / fig.dpi <= width_in or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    probe.remove()
    return "\n".join(lines)


def _height_in(fig, artist) -> float:
    r = fig.canvas.get_renderer()
    return artist.get_window_extent(r).height / fig.dpi


def frame(fig, title: str | None = None, subtitle: str | None = None, footer: str | None = None,
          legend="auto", legend_ncol: int | None = None):
    """Title, subtitle, legend and footer in measured bands; the axes get the rest.

    legend="auto" collects every labelled series (reference marks included: they are an
    encoding too) into one legend under the subtitle. Pass None when every series is
    labelled directly (label_ends), or a list of (handle, label) pairs.
    Call this last, after drawing; it freezes the layout so pending labels can be placed.
    """
    st = _state(fig)
    p, sc = st["p"], st["scale"]
    W = p["width"]
    textw = W - 2 * PAD
    fig.canvas.draw()
    items = []
    if title:
        t = fig.text(0, 0, _wrap_to(fig, title, BASE_SIZES["title"] * sc, textw, fontweight="bold"),
                     fontsize=BASE_SIZES["title"] * sc, fontweight="bold", color=INK, ha="left", va="top")
        items.append(("title", t))
    if subtitle:
        t = fig.text(0, 0, _wrap_to(fig, subtitle, BASE_SIZES["subtitle"] * sc, textw),
                     fontsize=BASE_SIZES["subtitle"] * sc, color=INK, ha="left", va="top", linespacing=1.35)
        items.append(("subtitle", t))
    leg = None
    if legend is not None:
        if legend == "auto":
            found: dict = {}
            direct = st.get("direct", set())
            for ax in fig.axes:
                for h, lab in zip(*ax.get_legend_handles_labels()):
                    if id(h) in direct or not lab or lab.startswith("_"):
                        continue
                    # Prefer a sample that shows the line, not a points-only panel's marker.
                    if lab not in found or (_linewidth(found[lab]) == 0 and _linewidth(h) > 0):
                        found[lab] = h
            pairs = [(h, lab) for lab, h in found.items()]
        else:
            pairs = list(legend)
        if pairs:
            ncol = legend_ncol or len(pairs)
            while True:
                ordered = _row_major(pairs, ncol)
                leg = fig.legend([h for h, _ in ordered], [l for _, l in ordered], loc="upper left",
                                 ncol=ncol, fontsize=BASE_SIZES["legend"] * sc, frameon=False)
                w = leg.get_window_extent(fig.canvas.get_renderer()).width / fig.dpi
                if w <= textw or ncol == 1:
                    break
                leg.remove()
                ncol -= 1
    foot = None
    if footer:
        foot = fig.text(0, 0, _wrap_to(fig, footer, BASE_SIZES["footer"] * sc, textw),
                        fontsize=BASE_SIZES["footer"] * sc, color=INK_SOFT, ha="left", va="bottom",
                        linespacing=1.35)

    head = PAD + sum(_height_in(fig, t) + GAP for _, t in items)
    if leg is not None:
        head += _height_in(fig, leg) + GAP
    head += GAP if items or leg is not None else 0
    foot_h = (PAD + _height_in(fig, foot) + GAP * 2) if foot is not None else PAD

    if p["height"] is None:      # grows: keep the requested plot height per row
        H = head + foot_h + st["nrows"] * st["plot_h"] + 0.35
        fig.set_size_inches(W, H)
    H = fig.get_size_inches()[1]
    if head + foot_h > 0.55 * H:
        raise PlotCheckError(f"title, subtitle, legend and footer take {head + foot_h:.1f} of "
                             f"{H:.1f} inches: shorten them or use a taller preset")

    y = H - PAD
    for _, t in items:
        t.set_position((PAD / W, y / H))
        y -= _height_in(fig, t) + GAP
    if leg is not None:
        leg.set_bbox_to_anchor((PAD / W, y / H), transform=fig.transFigure)
        y -= _height_in(fig, leg) + GAP
    if foot is not None:
        foot.set_position((PAD / W, PAD / H))

    # Tick labels that would collide are wrapped, never rotated.
    for ax in fig.axes:
        _wrap_category_ticks(fig, ax)

    fig.get_layout_engine().set(rect=(0, foot_h / H, 1, 1 - (head + foot_h) / H))
    fig.canvas.draw()
    fig.set_layout_engine("none")      # freeze: positions are final from here
    for job in st["jobs"]:
        job()
    st["jobs"].clear()
    st["framed"] = True
    fig.canvas.draw()
    return fig


def _linewidth(h) -> float:
    try:
        return float(h.get_linewidth())
    except (AttributeError, TypeError, ValueError):
        return 1.0


def _row_major(pairs, ncol):
    """matplotlib fills legend columns top to bottom; reorder so entries read left to right
    in slot order when the legend wraps onto more than one row."""
    n = len(pairs)
    if ncol >= n or ncol <= 1:
        return pairs
    rows = -(-n // ncol)
    grid = [pairs[r * ncol:(r + 1) * ncol] for r in range(rows)]
    out = []
    for c in range(ncol):
        for r in range(rows):
            if c < len(grid[r]):
                out.append(grid[r][c])
    return out


def _wrap_category_ticks(fig, ax) -> None:
    for axis, get, setl in (("x", ax.get_xticklabels, ax.set_xticklabels),):
        labs = [t.get_text() for t in get()]
        if not labs or not any(" " in s for s in labs):
            continue
        ticks = ax.get_xticks()
        n = max(1, len(ticks))
        pos = ax.get_position()
        per = pos.width * fig.get_size_inches()[0] / n * 0.92
        size = plt.rcParams["xtick.labelsize"]
        wrapped = [_wrap_to(fig, s, size, per) if s else s for s in labs]
        if wrapped != labs:
            ax.set_xticks(ticks)
            setl(wrapped)


# --------------------------------------------------------------------------- labels

def _spread(ys, gap, lo, hi):
    """Greedy de-overlap on one axis: keep order, keep each label as close to its point as
    possible, never closer than gap to its neighbour, all inside [lo, hi]."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    pos = [ys[i] for i in order]
    for k in range(1, len(pos)):
        pos[k] = max(pos[k], pos[k - 1] + gap)
    if pos and pos[-1] > hi:
        pos[-1] = hi
        for k in range(len(pos) - 2, -1, -1):
            pos[k] = min(pos[k], pos[k + 1] - gap)
    if pos and pos[0] < lo:
        shift = lo - pos[0]
        pos = [v + shift for v in pos]
    out = [0.0] * len(ys)
    for k, i in enumerate(order):
        out[i] = pos[k]
    return out


def label_ends(ax, fmt=None, room: float = 0.2):
    """Label each series at its last point, instead of a legend. Labels are pushed apart
    vertically in final screen space with leader lines when they move; x headroom is added
    on the right so labels sit inside the plot area."""
    fig = ax.figure
    lines = [l for l in ax.get_lines() if l.get_gid() != REF_GID and l.get_label()
             and not l.get_label().startswith("_") and len(l.get_xdata()) > 1]
    if not lines:
        return
    x0, x1 = ax.get_xlim()
    lo = min(float(min(ax.convert_xunits(l.get_xdata()))) for l in lines)
    hi = max(float(max(ax.convert_xunits(l.get_xdata()))) for l in lines)
    ticks = [t for t in ax.get_xticks() if lo - 1e-9 <= t <= hi + 1e-9]
    ax.set_xlim(x0, x1 + (x1 - x0) * room)
    # The headroom is for labels, not data: no ticks and no axis line past the last point.
    ax.set_xticks(ticks)
    ax.spines["bottom"].set_bounds(x0, hi)
    size = BASE_SIZES["annotation"] * _state(fig)["scale"]
    _state(fig).setdefault("direct", set()).update(id(l) for l in lines)

    def job():
        r = fig.canvas.get_renderer()
        pts = []
        for l in lines:
            xs = ax.convert_xunits(l.get_xdata())
            ys = ax.convert_yunits(l.get_ydata())
            k = max(i for i in range(len(xs)) if ys[i] == ys[i])   # last non-NaN
            pts.append((float(xs[k]), float(ys[k]), l))
        disp = [ax.transData.transform((x, y)) for x, y, _ in pts]
        gap = size * 1.35 * fig.dpi / 72
        bb = ax.get_window_extent(r)
        ys = _spread([d[1] for d in disp], gap, bb.y0 + gap / 2, bb.y1 - gap / 2)
        inv = ax.transData.inverted()
        for (x, y, l), d, ny in zip(pts, disp, ys):
            tx, ty = inv.transform((d[0] + 8, ny))
            text = l.get_label() + (f"  {fmt(y)}" if fmt else "")
            ax.text(tx, ty, text, va="center", ha="left", fontsize=size,
                    color=text_color(to_hex(l.get_color())))
            if abs(ny - d[1]) > gap * 0.25:
                lx, ly = inv.transform((d[0] + 6, ny))
                ax.plot([x, lx], [y, ly], color=INK_SOFT, linewidth=0.7, zorder=2, gid=REF_GID,
                        label="_leader")
    _state(fig)["jobs"].append(job)


def annotate_points(ax, xs, ys, texts, side: str = "right", offset_pts: float = 10):
    """Labels for events or outliers. The point stays at its true position; only the label
    moves, pushed apart along the free axis with a leader line back to the point.
    side="right": labels to the right, spread vertically. side="above": spread horizontally."""
    fig = ax.figure
    size = BASE_SIZES["annotation"] * _state(fig)["scale"]
    xs = [float(v) for v in ax.convert_xunits(list(xs))]
    ys = [float(v) for v in ax.convert_yunits(list(ys))]

    def job():
        r = fig.canvas.get_renderer()
        disp = [ax.transData.transform((x, y)) for x, y in zip(xs, ys)]
        bb = ax.get_window_extent(r)
        inv = ax.transData.inverted()
        off = offset_pts * fig.dpi / 72
        if side == "right":
            gap = size * 1.35 * fig.dpi / 72
            if gap * len(xs) > bb.height:
                raise PlotCheckError(f"{len(xs)} labels need {gap * len(xs) / fig.dpi:.1f} in of height "
                                     f"and the plot has {bb.height / fig.dpi:.1f}: raise plot_h or label fewer")
            new = _spread([d[1] for d in disp], gap, bb.y0 + gap / 2, bb.y1 - gap / 2)
            for (x, y), d, ny, s in zip(zip(xs, ys), disp, new, texts):
                tx, ty = inv.transform((d[0] + off, ny))
                ax.text(tx, ty, s, va="center", ha="left", fontsize=size, color=INK)
                lx, ly = inv.transform((d[0] + off - 3, ny))
                ax.plot([x, lx], [y, ly], color=INK_SOFT, linewidth=0.7, zorder=2, gid=REF_GID, label="_leader")
        else:
            probe = [ax.text(0, 0, s, fontsize=size) for s in texts]
            widths = [t.get_window_extent(r).width for t in probe]
            for t in probe:
                t.remove()
            gap = max(widths) + 6 if widths else 10
            if gap * len(xs) > bb.width:
                raise PlotCheckError(f"{len(xs)} labels side by side need {gap * len(xs) / fig.dpi:.1f} in "
                                     f"and the plot is {bb.width / fig.dpi:.1f} in wide. Run the axis "
                                     f"vertically (time down the y axis) with side='right', or label fewer")
            new = _spread([d[0] for d in disp], gap, bb.x0 + gap / 2, bb.x1 - gap / 2)
            for (x, y), d, nx, s in zip(zip(xs, ys), disp, new, texts):
                tx, ty = inv.transform((nx, d[1] + off))
                ax.text(tx, ty, s, va="bottom", ha="center", fontsize=size, color=INK)
                lx, ly = inv.transform((nx, d[1] + off - 2))
                ax.plot([x, lx], [y, ly], color=INK_SOFT, linewidth=0.7, zorder=2, gid=REF_GID, label="_leader")
    _state(fig)["jobs"].append(job)


def bar_values(ax, bars, fmt=count, inside: bool = False):
    """Value labels on bars, at the end of each bar (outside unless inside=True). Use an
    exact formatter (count, usd_exact): the axis carries the rounding, the label the number."""
    size = BASE_SIZES["annotation"] * _state(ax.figure)["scale"]
    horiz = getattr(bars, "orientation", "vertical") == "horizontal"
    labels = [fmt(b.get_width() if horiz else b.get_height()) for b in bars]
    ax.bar_label(bars, labels=labels, padding=3 if not inside else -3, fontsize=size, color=INK,
                 label_type="edge")
    # Headroom so labels on the longest bar stay inside the axes.
    if horiz:
        x0, x1 = ax.get_xlim()
        ax.set_xlim(x0, x1 + (x1 - x0) * 0.12)
    else:
        y0, y1 = ax.get_ylim()
        ax.set_ylim(y0, y1 + (y1 - y0) * 0.08)


# --------------------------------------------------------------------------- lint

def _hexa(c):
    try:
        return to_hex(c, keep_alpha=False), (c[3] if isinstance(c, (tuple, list)) and len(c) == 4 else 1.0)
    except (ValueError, TypeError):
        return None, 0.0


TAB10 = {"#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2",
         "#7f7f7f", "#bcbd22", "#17becf"}


def _data_colours(ax):
    """(hex, kind, artist) for every artist carrying data identity, reference marks excluded."""
    out = []
    for l in ax.get_lines():
        if l.get_gid() == REF_GID or not l.get_visible():
            continue
        xd, yd = l.get_xdata(), l.get_ydata()
        if len(xd) == 2 and l.get_transform() != ax.transData:
            continue   # axhline / axvline: a reference by construction
        if len(xd) == 2 and (xd[0] == xd[1] or yd[0] == yd[1]) and l.get_linestyle() != "-":
            continue   # a dashed straight segment drawn as a reference
        h, _ = _hexa(l.get_color())
        if h:
            out.append((h, "line", l, str(l.get_label())))
    for c in getattr(ax, "containers", []):
        for pch in getattr(c, "patches", []):
            if pch.get_gid() == REF_GID or not pch.get_visible():
                continue
            h, a = _hexa(pch.get_facecolor())
            if h and a >= 0.5:
                out.append((h, "bar", pch, str(c.get_label())))
    for coll in ax.collections:
        if coll.get_gid() == REF_GID or coll.get_array() is not None:
            continue   # colour-mapped: continuous, judged by its map, not as a series
        fc = coll.get_facecolor()
        if len(fc) and len({tuple(x) for x in fc}) == 1 and fc[0][3] >= 0.5:
            h, _ = _hexa(tuple(fc[0]))
            if h:
                out.append((h, "mark", coll, str(coll.get_label())))
    return out


def _texts(fig):
    out = list(fig.texts)
    for leg in fig.legends:
        out += list(leg.get_texts())
    for ax in fig.axes:
        out += [ax.title, ax._left_title, ax._right_title, ax.xaxis.label, ax.yaxis.label]
        out += list(ax.texts)
        if ax.get_legend():
            out += list(ax.get_legend().get_texts())
        for axis in (ax.xaxis, ax.yaxis):
            lo, hi = sorted(axis.get_view_interval())
            for tick in axis.get_major_ticks():
                if lo - 1e-9 <= tick.get_loc() <= hi + 1e-9:
                    for lab in (tick.label1, tick.label2):
                        if lab.get_visible():
                            out.append(lab)
    return [t for t in out if t.get_visible() and t.get_text().strip()]


def lint(fig) -> list[tuple[str, str]]:
    """Everything that has gone wrong on a real chart and can be detected from the figure."""
    findings: list[tuple[str, str]] = []

    def add(level, msg):
        findings.append((level, msg))

    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    W, H = fig.get_size_inches() * fig.dpi
    texts = _texts(fig)
    boxes = [(t, t.get_window_extent(r)) for t in texts]

    def name(t):
        s = t.get_text().replace("\n", " ")
        return f"'{s[:40]}'"

    for t, b in boxes:
        if b.x0 < -1 or b.y0 < -1 or b.x1 > W + 1 or b.y1 > H + 1:
            add("FAIL", f"text {name(t)} runs off the edge of the image")
        if t.get_fontsize() < 7:
            add("WARN", f"text {name(t)} is {t.get_fontsize():.1f} pt; under 7 pt is unreadable")
        c, _ = _hexa(t.get_color())
        if c and cet.contrast(c, SURFACE) < 4.5:
            add("WARN", f"text {name(t)} in {c} is {cet.contrast(c, SURFACE):.1f}:1; text needs 4.5:1")
    overl = 0
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i][1], boxes[j][1]
            w = min(a.x1, b.x1) - max(a.x0, b.x0)
            h = min(a.y1, b.y1) - max(a.y0, b.y0)
            if w > 1.5 and h > 1.5:
                overl += 1
                if overl <= 6:
                    add("FAIL", f"text {name(boxes[i][0])} overlaps {name(boxes[j][0])}")
    if overl > 6:
        add("FAIL", f"... {overl - 6} more overlapping text pairs")

    for ax in fig.axes:
        rot = [t for t in ax.get_xticklabels() + ax.get_yticklabels()
               if t.get_visible() and t.get_text() and t.get_rotation() % 360 not in (0.0,)]
        if rot:
            add("FAIL", f"rotated tick labels ({name(rot[0])}): wrap them, use horizontal bars, or "
                        f"show fewer; never rotate")
        leg = ax.get_legend()
        if leg is not None and leg.get_visible():
            add("WARN", "legend inside the plot area can cover data; use frame(legend='auto'), "
                        "which gives it its own band, or label_ends()")
    series_axes = []
    for ax in fig.axes:
        data = _data_colours(ax)
        if data:
            series_axes.append(ax)
        cols = []
        for h, kind, art, lab in data:
            if h not in cols:
                cols.append(h)
            L, C, _ = cet.oklch(h)
            if C < cet.CHROMA_FAIL:
                add("FAIL", f"a {kind} carrying data is grey ({h}): grey is for reference marks only. "
                            f"Use a house slot, or refline()/refbar() if it IS a reference")
            if h in TAB10:
                add("WARN", f"{h} is matplotlib's default colour cycle; use pk.line(i)/pk.bar(i)")
            if kind == "line" and art.get_marker() not in (None, "None", "") and art.get_markeredgewidth() > 0:
                ec, _ = _hexa(art.get_markeredgecolor())
                if ec and cet.luminance(ec) > 0.9:
                    add("FAIL", "white rings around markers: tested and rejected, they read as noise")
        looks = {}
        for h, kind, art, lab in data:
            if lab.startswith("_") or kind != "line":
                continue
            key = (h, str(art.get_marker()), str(art.get_linestyle()))
            if key in looks and looks[key] != lab:
                add("FAIL", f"series '{looks[key]}' and '{lab}' look identical ({h}, same marker): "
                            f"a reader cannot tell them apart")
            looks.setdefault(key, lab)
        cols = [c for c in dict.fromkeys(cols)]
        if len(cols) > 3:
            add("WARN", f"{len(cols)} series colours in one panel; three is the ceiling. Split into panels")
        off = [c for c in cols if c not in SLOTS]
        if off and not any(c in TAB10 for c in off):
            add("NOTE", f"colours outside the house palette ({', '.join(off[:4])}); "
                        f"check them: python3 <colorcet>/scripts/cet.py check \"{','.join(off[:3])}\"")
        labelled = [a for h, k, a, lab in data if not lab.startswith("_")]
        has_legend = bool(fig.legends) or ax.get_legend() is not None
        if len(cols) >= 2 and not has_legend and len(ax.texts) < len(cols):
            add("WARN", "two or more series and no legend or direct labels: nothing says what "
                        "each colour is")
        if len(cols) >= 2 and not labelled and has_legend:
            add("NOTE", "series have no labels; the legend may be empty")
    # dual y axis: two axes in the same place, both carrying data
    for i, a in enumerate(series_axes):
        for b in series_axes[i + 1:]:
            pa, pb = a.get_position(), b.get_position()
            if all(abs(u - v) < 1e-3 for u, v in zip(pa.bounds, pb.bounds)):
                add("FAIL", "two value axes on one plot (twinx): the crossover is an artefact of the "
                            "scales. Use two panels, or index both series to a common base")
    # a caption must not promise a mark that is not drawn
    words = " ".join(t.get_text().lower() for t in fig.texts)
    styles = {l.get_linestyle() for ax in fig.axes for l in ax.get_lines()}
    if "dashed" in words and "--" not in styles:
        add("WARN", "the text mentions a dashed line and none is drawn")
    if "dotted" in words and ":" not in styles:
        add("WARN", "the text mentions a dotted line and none is drawn")
    return findings


# --------------------------------------------------------------------------- save

def _write_table(path: Path, table, md: bool) -> list[Path]:
    rows, header = None, None
    if hasattr(table, "to_csv"):
        table.to_csv(path.with_suffix(".csv"), index=False)
        written = [path.with_suffix(".csv")]
        if md:
            header = list(table.columns)
            rows = table.astype(str).values.tolist()
    else:
        if isinstance(table, tuple) and len(table) == 2:
            header, rows = table
        elif table and isinstance(table[0], dict):
            header = list(table[0].keys())
            rows = [[d.get(k, "") for k in header] for d in table]
        else:
            raise ValueError("table must be a DataFrame, a list of dicts, or (header, rows)")
        with open(path.with_suffix(".csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(header)
            w.writerows(rows)
        written = [path.with_suffix(".csv")]
    if md and header is not None:
        lines = ["| " + " | ".join(map(str, header)) + " |", "|" + "---|" * len(header)]
        lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
        path.with_suffix(".md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        written.append(path.with_suffix(".md"))
    return written


def save(fig, path, table=None, table_md: bool = False, formats=("png",), strict: bool = True):
    """Frame (if not done), lint, write the image(s) and the table twin.

    Writes first, then raises PlotCheckError on any FAIL when strict, so the failing image
    can still be opened and looked at. A clean lint is necessary, not sufficient: look at
    the PNG before calling it done.
    """
    st = _state(fig)
    if not st["framed"]:
        frame(fig)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    findings = lint(fig)
    written = []
    for ext in formats:
        out = path.with_suffix("." + ext)
        fig.savefig(out, dpi=st["p"]["dpi"], facecolor=SURFACE)
        written.append(out)
    if table is not None:
        written += _write_table(path, table, table_md)
    w, h = fig.get_size_inches() * st["p"]["dpi"]
    say(f"wrote  {', '.join(str(p) for p in written)}  [{st['preset']}, {w:.0f}x{h:.0f}px]")
    if table is None:
        say("  note  no table twin: pass table= so every number can be checked against its source")
    for level, msg in findings:
        say(f"  {level:<5} {msg}")
    fails = [m for l, m in findings if l == "FAIL"]
    if not findings:
        say("  lint ok. Now look at the image.")
    plt.close(fig)
    if fails and strict:
        raise PlotCheckError(f"{len(fails)} lint failure(s) in {path.name}: {fails[0]}")
    return findings


# --------------------------------------------------------------------------- contact sheet

def contact(pngs, out="contact.png", cols: int = 3, width: int = 700) -> str:
    """Tile chart images into one sheet for a quick look at a whole set."""
    from PIL import Image
    ims = []
    for p in pngs:
        im = Image.open(p).convert("RGB")
        ims.append(im.resize((width, int(im.height * width / im.width))))
    rows = math.ceil(len(ims) / cols)
    cell_h = max(i.height for i in ims)
    gap = 10
    sheet = Image.new("RGB", (cols * width + (cols + 1) * gap, rows * cell_h + (rows + 1) * gap), (150, 150, 150))
    for k, im in enumerate(ims):
        r_, c_ = divmod(k, cols)
        sheet.paste(im, (gap + c_ * (width + gap), gap + r_ * (cell_h + gap)))
    sheet.save(out)
    return out


# --------------------------------------------------------------------------- CLI

def _cli(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="plotkit.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("presets")
    sub.add_parser("doctor")
    d = sub.add_parser("demo")
    d.add_argument("outdir")
    c = sub.add_parser("contact")
    c.add_argument("pngs", nargs="+")
    c.add_argument("--out", default="contact.png")
    c.add_argument("--cols", type=int, default=3)
    sub.add_parser("selftest")
    a = ap.parse_args(argv)
    if a.cmd == "presets":
        for k, p in PRESETS.items():
            size = f"{p['width']}x{p['height']} in" if p["height"] else f"{p['width']} in wide"
            say(f"{k:9s} {size:16s} {p['dpi']} dpi  {p['note']}")
        return 0
    if a.cmd == "doctor":
        say(f"matplotlib {matplotlib.__version__}; colorcet skill at {Path(cet.__file__).parent.parent}")
        try:
            import PIL
            say(f"Pillow {PIL.__version__} (contact sheets)")
        except ImportError:
            say("Pillow missing: contact sheets unavailable (pip install --user Pillow)")
        from matplotlib import font_manager
        path = font_manager.findfont("DejaVu Sans", fallback_to_default=False)
        say(f"font DejaVu Sans: {path}")
        return 0
    if a.cmd == "contact":
        say(f"wrote {contact(a.pngs, a.out, a.cols)}")
        return 0
    if a.cmd == "demo":
        sys.path.insert(0, str(HERE.parent / "examples"))
        import demo
        demo.build(a.outdir)
        return 0
    if a.cmd == "selftest":
        sys.path.insert(0, str(HERE))
        sys.path.insert(0, str(HERE.parent / "examples"))
        import plotkit_selftest
        return plotkit_selftest.run()
    return 1


if __name__ == "__main__":
    sys.exit(_cli())
