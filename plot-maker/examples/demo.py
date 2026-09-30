"""Worked examples: one chart of each common kind, built the house way.

    python3 scripts/plotkit.py demo /tmp/plotkit-demo

Copy the pattern that matches the data's job. Every chart here passes lint with no warnings;
`plotkit.py selftest` holds them to that. The data is invented.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import plotkit as pk  # noqa: E402


def lines_crossing(out):
    """Ordered series that cross: the hard case for colour. Direct labels, fixed 0-100 axis."""
    fig, ax = pk.figure("report")
    years = [2019, 2020, 2021, 2022, 2023, 2024, 2025]
    series = {"Rural": [73, 65, 62, 43, 70, 67, 79], "Suburban": [17, 25, 21, 43, 23, 25, 15],
              "Urban": [10, 10, 16, 13, 7, 7, 6]}
    for i, (name, vals) in enumerate(series.items()):
        ax.plot(years, vals, **pk.line(i), label=name)
    ax.set_ylim(0, 100)                       # fixed: comparable with every sibling chart
    ax.yaxis.set_major_formatter(pk.FMT_PCT)
    ax.set_ylabel("Share of respondents")
    pk.label_ends(ax, fmt=lambda v: f"{v:.0f}%")
    pk.frame(fig, title="Rural respondents moved first and furthest",
             subtitle="Share answering 'very likely', by where they live. Suburban and rural "
                      "crossed once, in 2022.",
             footer="Source: invented panel survey, n = 2,400 per wave. Margin of error "
                    "+/- 2 points.", legend=None)
    rows = [{"year": y, **{k: v[j] for k, v in series.items()}} for j, y in enumerate(years)]
    return pk.save(fig, Path(out) / "lines_crossing.png", table=rows)


def ranked_bars(out):
    """Ranked magnitude: horizontal bars, long names read on the y axis, values on the bars."""
    fig, ax = pk.figure("report", plot_h=3.6)
    items = [("Direct ask during a live segment", 20327), ("Goal being chased on screen", 15513),
             ("No solicitation in the last five minutes", 13823), ("Merchandise mentioned", 13122),
             ("Goal list read at the start", 11762)]
    names = [n for n, _ in items][::-1]
    vals = [v for _, v in items][::-1]
    bars = ax.barh(names, vals, **pk.bar(1))
    pk.bar_values(ax, bars, fmt=pk.usd_exact)
    pk.grid(ax, "x")
    ax.xaxis.set_major_formatter(pk.FMT_USD)
    ax.set_xlabel("Giving rate, dollars per hour")
    pk.frame(fig, title="A direct ask beat every other kind of appeal",
             footer="Source: invented stream log. Rates are means over each state's minutes.",
             legend=None)
    return pk.save(fig, Path(out) / "ranked_bars.png",
                   table=(["appeal", "usd_per_hour"], [[n, v] for n, v in items]))


def grouped_bars(out):
    """Three cohorts on COLOUR, categories on POSITION, all against one baseline."""
    import numpy as np
    fig, ax = pk.figure("report")
    cats = ["No ask", "Merch mentioned", "Direct ask", "Goal announced", "Goal chased"]
    data = {"All donors": [0, -5, 47, -15, 12], "Small gifts": [0, -4, 15, 2, 28],
            "Large gifts": [0, -6, 68, -26, 2]}
    x = np.arange(len(cats))
    w = 0.26
    for i, (name, vals) in enumerate(data.items()):
        ax.bar(x + (i - 1) * w, vals, w, **pk.bar(i), label=name)
    pk.refline(ax, y=0, label="Each cohort's no-ask baseline", style="-")
    ax.set_xticks(x, cats)
    ax.yaxis.set_major_formatter(pk.FMT_PCT)
    ax.set_ylabel("Change in giving rate")
    pk.frame(fig, title="Large donors answer a direct ask; small donors answer a chased goal",
             footer="Source: invented. Each cohort is compared with its own no-ask rate.")
    rows = [{"appeal": c, **{k: v[j] for k, v in data.items()}} for j, c in enumerate(cats)]
    return pk.save(fig, Path(out) / "grouped_bars.png", table=rows)


def timeline_events(out):
    """Events bunched in time. Time runs DOWN the y axis, where there is room; labels sit to
    the right and are pushed apart, and each marker stays at its true date. (A horizontal
    version of this chart overprinted: six of ten events fall inside seven weeks.)"""
    import datetime as dt
    from matplotlib.dates import DateFormatter, MonthLocator
    fig, ax = pk.figure("report", plot_h=5.2)
    ev = [("2026-03-31", "Order signed"), ("2026-04-03", "Published"), ("2026-06-01", "Hearing"),
          ("2026-07-16", "Rule proposed"), ("2026-07-24", "Comment period opens"),
          ("2026-08-05", "Reply deadline"), ("2026-08-19", "Injunction"),
          ("2026-08-27", "Stay denied"), ("2026-09-04", "Appeal filed"), ("2026-11-03", "Election")]
    dates = [dt.date.fromisoformat(d) for d, _ in ev]
    ax.scatter([0] * len(dates), dates, **pk.dot(0, size=40), label="Event")
    pk.refline(ax, x=0, style="-")
    ax.set_xlim(-0.04, 1)
    ax.set_ylim(dt.date(2026, 11, 15), dt.date(2026, 3, 20))    # inverted: time runs down
    ax.yaxis.set_major_locator(MonthLocator())
    ax.yaxis.set_major_formatter(DateFormatter("%b %Y"))
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.spines["left"].set_visible(False)      # the timeline itself is the axis
    ax.tick_params(axis="y", length=0)
    pk.annotate_points(ax, [0] * len(dates), dates,
                       [f"{d.strftime('%-d %b')}   {t}" for d, (_, t) in zip(dates, ev)],
                       side="right", offset_pts=16)
    pk.frame(fig, title="Six of ten events fell inside seven weeks",
             footer="Source: invented schedule.", legend=None)
    return pk.save(fig, Path(out) / "timeline_events.png",
                   table=(["date", "event"], [[d, t] for d, t in ev]))


def small_multiples(out):
    """The same measure for three places: one panel each, one shared axis, no fourth colour."""
    fig, axes = pk.figure("report", nrows=1, ncols=3, sharey=True, plot_h=2.8)
    months = list(range(1, 13))
    regions = {"North": [3, 4, 4, 5, 7, 9, 12, 12, 10, 8, 5, 4],
               "Coast": [8, 8, 9, 9, 10, 11, 11, 12, 12, 11, 9, 8],
               "Valley": [1, 2, 4, 7, 11, 15, 18, 17, 13, 8, 4, 2]}
    for ax, (name, vals) in zip(axes, regions.items()):
        ax.plot(months, vals, **pk.line(1, dense=True), label="Monthly events")
        ax.set_title(name)
        ax.set_xticks([1, 4, 7, 10], ["Jan", "Apr", "Jul", "Oct"])
    axes[0].set_ylabel("Events per month")
    axes[0].set_ylim(0, 20)
    pk.integer_axis(axes[0])
    pk.frame(fig, title="The valley peaks hardest, and later", legend=None,
             footer="Source: invented. One shared y axis, so panels compare directly.")
    rows = [{"month": m, **{k: v[m - 1] for k, v in regions.items()}} for m in months]
    return pk.save(fig, Path(out) / "small_multiples.png", table=rows)


def heatmap(out):
    """Magnitude over two dimensions: a CET sequential map and a labelled scale."""
    import numpy as np
    fig, ax = pk.figure("report", plot_h=3.4)
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    hours = list(range(8, 22, 2))
    rng = np.random.default_rng(3)
    z = np.clip(rng.normal(20, 6, (len(days), len(hours))) + np.array(hours) * 1.5, 0, None)
    im = ax.imshow(z, cmap=pk.cmap("CET_L20"), aspect="auto")
    ax.set_xticks(range(len(hours)), [f"{h}:00" for h in hours])
    ax.set_yticks(range(len(days)), days)
    ax.grid(False)
    cb = fig.colorbar(im, ax=ax)
    cb.set_label("Visits per hour")
    pk.frame(fig, title="Evenings are busiest every day of the week", legend=None,
             footer="Source: invented door counts. Colour map CET-L20 (Kovesi).")
    rows = [{"day": d, **{f"{h}:00": round(float(z[i, j]), 1) for j, h in enumerate(hours)}}
            for i, d in enumerate(days)]
    return pk.save(fig, Path(out) / "heatmap.png", table=rows)


def social_square(out):
    """The same crossing lines as a 1080x1080 post: bigger type, fewer words."""
    fig, ax = pk.figure("square")
    years = [2019, 2021, 2023, 2025]
    for i, (name, vals) in enumerate({"Rural": [73, 62, 70, 79], "Suburban": [17, 21, 23, 15],
                                      "Urban": [10, 16, 7, 6]}.items()):
        ax.plot(years, vals, **pk.line(i), label=name)
    ax.set_ylim(0, 100)
    ax.set_xticks(years, [str(y) for y in years])
    ax.yaxis.set_major_formatter(pk.FMT_PCT)
    pk.label_ends(ax)
    pk.frame(fig, title="Rural respondents moved first", footer="Source: invented panel survey.",
             legend=None)
    return pk.save(fig, Path(out) / "social_square.png")


ALL = [lines_crossing, ranked_bars, grouped_bars, timeline_events, small_multiples, heatmap,
       social_square]


def build(out):
    Path(out).mkdir(parents=True, exist_ok=True)
    results = {}
    for fn in ALL:
        results[fn.__name__] = fn(out)
    pngs = sorted(str(p) for p in Path(out).glob("*.png") if p.name != "contact.png")
    pk.say(f"contact sheet: {pk.contact(pngs, str(Path(out) / 'contact.png'))}")
    return results


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "plotkit-demo")
