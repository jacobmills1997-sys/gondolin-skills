"""plotkit selftest: the demo charts must be clean, and every planted defect must be caught.

A lint that has never been shown a failing chart is not a lint. Each case below is a failure
that shipped on a real chart at least once.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import plotkit as pk


def _planted():
    """(name, builder, expected level, expected text in the finding)."""
    import numpy as np
    x = np.arange(6)

    def overlap():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="A")
        ax.text(2, 2, "Peak one", fontsize=10)
        ax.text(2.05, 2.02, "Peak two", fontsize=10)
        return fig, dict(legend=None)

    def grey_series():
        fig, ax = pk.figure("report")
        ax.plot(x, x, color="#52514e", linewidth=2.2, label="net")
        ax.plot(x, x[::-1], **pk.line(1), label="small")
        return fig, {}

    def rotated():
        fig, ax = pk.figure("report")
        ax.bar(x, x + 1, **pk.bar(0), label="n")
        ax.set_xticks(x, [f"Item {i}" for i in x], rotation=45)
        return fig, {}

    def twin():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="count")
        ax2 = ax.twinx()
        ax2.plot(x, x ** 3, **pk.line(1), label="dollars")
        return fig, {}

    def four_colours():
        fig, ax = pk.figure("report")
        for i, c in enumerate(pk.SLOTS + ["#2e7d32"]):
            ax.plot(x, x + i, color=c, linewidth=2.2, label=f"s{i}")
        return fig, {}

    def white_rings():
        fig, ax = pk.figure("report")
        ax.plot(x, x, color=pk.SLOTS[0], marker="o", markeredgecolor="white",
                markeredgewidth=1.5, label="A")
        return fig, {}

    def no_key():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="A")
        ax.plot(x, x[::-1], **pk.line(1), label="B")
        return fig, dict(legend=None)

    def off_edge():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="A")
        fig.text(0.97, 0.5, "a note that runs off the page", fontsize=10)
        return fig, {}

    def default_colour():
        fig, ax = pk.figure("report")
        ax.plot(x, x, color="#1f77b4", linewidth=2.2, label="A")
        return fig, {}

    def identical():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="Region A")
        ax.plot(x, x + 1, **pk.line(0), label="Region B")
        return fig, {}

    def broken_promise():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="A")
        return fig, dict(subtitle="The dashed line is the target.")

    def inside_legend():
        fig, ax = pk.figure("report")
        ax.plot(x, x, **pk.line(0), label="A")
        ax.plot(x, x[::-1], **pk.line(1), label="B")
        ax.legend()
        return fig, dict(legend=None)

    return [
        ("overlapping labels", overlap, "FAIL", "overlaps"),
        ("grey data series", grey_series, "FAIL", "grey"),
        ("rotated tick labels", rotated, "FAIL", "rotated"),
        ("dual value axis", twin, "FAIL", "twinx"),
        ("four colours in one panel", four_colours, "WARN", "three is the ceiling"),
        ("white marker rings", white_rings, "FAIL", "white rings"),
        ("no legend or labels", no_key, "WARN", "nothing says what"),
        ("text off the image", off_edge, "FAIL", "off the edge"),
        ("matplotlib default colour", default_colour, "WARN", "default colour cycle"),
        ("two series that look identical", identical, "FAIL", "look identical"),
        ("caption promises a dashed line", broken_promise, "WARN", "dashed"),
        ("legend over the data", inside_legend, "WARN", "legend inside"),
    ]


def _layout_cases():
    """Bands must hold when the text is long: the documented overprints."""
    import numpy as np
    x = np.arange(8)

    def long_header():
        fig, ax = pk.figure("report")
        for i in range(3):
            ax.plot(x, x * (i + 1), **pk.line(i), label=f"A fairly long series name {i + 1}")
        return fig, dict(title="A title long enough that it has to wrap onto a second line in the "
                               "report width",
                         subtitle="A three-line subtitle: " + "words that keep going " * 12,
                         footer="Source: a footer that is also long. " * 6)

    def crowded_events():
        fig, ax = pk.figure("report", plot_h=2.6)
        xs = [1, 1.2, 1.3, 1.5, 1.6, 1.65, 1.8, 6]
        ax.scatter(xs, [0] * len(xs), **pk.dot(0), label="event")
        ax.set_xlim(0, 7)
        ax.set_ylim(-0.2, 1.5)
        pk.annotate_points(ax, xs, [0] * len(xs), [f"E{i}" for i in range(len(xs))], side="above")
        return fig, dict(title="Crowded events", legend=None)

    def social_bands():
        fig, ax = pk.figure("square")
        for i in range(3):
            ax.plot(x, x + i * 3, **pk.line(i), label=f"Series {i + 1}")
        return fig, dict(title="Square post", subtitle="Short dek for a phone screen.",
                         footer="Source: invented.")

    return [("long title, subtitle, legend and footer", long_header),
            ("eight events bunched together", crowded_events),
            ("square social preset", social_bands)]


def run() -> int:
    fails = []
    tmp = Path(tempfile.mkdtemp(prefix="plotkit-selftest-"))
    pk.say(f"selftest in {tmp}")
    import demo
    for fn in demo.ALL:
        try:
            findings = fn(tmp)
            bad = [f"{l} {m}" for l, m in findings if l in ("FAIL", "WARN")]
            if bad:
                fails.append(f"demo {fn.__name__} is not clean: {bad[0]}")
        except Exception as e:  # noqa: BLE001
            fails.append(f"demo {fn.__name__} raised {type(e).__name__}: {e}")
    pk.say("\n-- planted defects: each must be caught --")
    for name, build, level, needle in _planted():
        fig, kw = build()
        pk.frame(fig, **kw)
        found = pk.lint(fig)
        pk.plt.close(fig)
        if not any(l == level and needle in m for l, m in found):
            fails.append(f"planted '{name}' was not caught (expected {level} '{needle}'); got {found}")
        else:
            pk.say(f"  caught: {name}")
    pk.say("\n-- layout under stress: must be clean --")
    for name, build in _layout_cases():
        fig, kw = build()
        pk.frame(fig, **kw)
        found = [f for f in pk.lint(fig) if f[0] == "FAIL"]
        pk.plt.close(fig)
        if found:
            fails.append(f"layout case '{name}': {found[0][1]}")
        else:
            pk.say(f"  clean: {name}")
    pk.say("")
    if fails:
        pk.say("SELFTEST FAILED")
        for f in fails:
            pk.say(f"  - {f}")
        return 4
    pk.say(f"SELFTEST PASSED: {len(demo.ALL)} demo charts clean, {len(_planted())} planted defects "
           f"caught, {len(_layout_cases())} layout stress cases clean")
    return 0
