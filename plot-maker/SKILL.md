---
name: plot-maker
description: The house plotting standard as a Python library, with a lint that runs on every chart. Use whenever the user asks for a plot, chart, graph, figure, histogram, timeline, heatmap or small multiples, for reports, analysis, slides or social posts; when existing charts need fixing or restyling; or when charts are called unclear, cluttered, overlapping or ugly. Replaces library defaults and generic chart styling with black axis chrome, a measured three-slot palette from the colorcet skill, layout bands measured from the real text, labels that never overprint or rotate, and a table twin for every chart. The lint fails charts with overlapping or clipped text, rotated labels, grey data series, dual value axes, white marker rings or look-alike series.
compatibility: Python 3.9+, matplotlib 3.6+, numpy. Requires the colorcet skill installed beside it (same skills folder). Pillow is optional, for contact sheets.
---

# plot-maker

One library, `scripts/plotkit.py` (paths relative to this skill's folder). Colour comes from the
**colorcet** skill next to it; read that skill for any colour decision beyond the defaults.
**Never use library defaults or generic chart styling.** Every chart goes through
`pk.figure` → draw → `pk.frame` → `pk.save`.

## A chart, start to finish

```python
import sys; sys.path.insert(0, "<plot-maker>/scripts")
import plotkit as pk

fig, ax = pk.figure("report")            # report | wide | slide | square | portrait
for i, (name, ys) in enumerate(series.items()):
    ax.plot(xs, ys, **pk.line(i), label=name)       # slot colour + marker shape
ax.set_ylim(0, 100)                                  # fixed when charts get compared
pk.frame(fig, title="The finding, as a sentence",
         footer="Source: ... Method: ... Caveat: ...")
pk.save(fig, "plots/finding.png", table=df)          # lint, PNG, CSV twin
```

`save` raises `PlotCheckError` on any lint FAIL, after writing the PNG so it can be opened.
**Then look at the image** (read the PNG). A clean lint is necessary, not sufficient: three
defects once shipped past correct-looking code and were caught only by looking. For a set:
`python3 scripts/plotkit.py contact plots/*.png --out plots/contact.png`, then read it.

## First decide the form: it follows the data's job

| The data | Form | Kit |
|---|---|---|
| Ordered subgroups or time, a few series | connected scatter (line + markers) | `pk.line(i)`, `pk.label_ends(ax)` |
| Ranked magnitude | horizontal bars, sorted | `ax.barh`, `pk.bar(i)`, `pk.bar_values`, `pk.grid(ax, "x")` |
| Several cohorts across categories | cohort on COLOUR, category on POSITION | grouped `ax.bar` with `pk.bar(i)` |
| Daily counts with real zero days | columns, not a line through the zeros | `ax.bar` on dates |
| A schedule or dated events | timeline, time down the y axis when events bunch | `pk.annotate_points(..., side="right")` |
| More than three series, or measures on different scales | small multiples, shared axis | `pk.figure(ncols=..., sharey=True)` |
| Magnitude over two dimensions | heatmap with a CET map and a labelled scale | `pk.cmap("CET_L20")`, colorbar |
| Ordered categories (tiers, stages) | ordinal steps | `pk.ordinal(n)` |

**Never a dual value axis.** Two measures of different scale become two panels, or both get
indexed to a common base. On a dual axis the crossover is an artefact of the chosen scales.

## The rules the kit carries

- **Palette:** three house slots (Angband `#640032`, Telperion `#006496`, Laurelin `#db7e00`),
  fixed order, never cycled, with markers `o s ^`. A fourth series means a second panel.
- **Chrome:** white surface; axes, ticks, tick labels and axis labels **black**. Only the grid
  (`#cccccc`) is recessive. Top and right spines off.
- **Grey never carries data.** Reference marks (chance rates, thresholds, prior periods) use
  `pk.refline` / `pk.refbar`, which are grey and tagged as reference.
- **Labels are wrapped, never rotated.** Too long for the axis: horizontal bars. Too many
  dated events for the width: run time down the y axis.
- **Every encoding has a key:** a legend in its own band (`frame(legend="auto")`, reference marks
  included) or direct labels (`pk.label_ends`, then `legend=None`). Name the items that matter
  on the plot itself.
- **Labels never overprint.** `label_ends` and `annotate_points` push labels apart in final
  screen positions, with leader lines; the mark always stays at its true value.
- **Fixed axes** for panels or charts meant to be compared. Nothing zoomed to its own range.
- **A table twin** of every chart (`save(table=...)`, add `table_md=True` for a Markdown copy):
  the accessible version and the fastest audit of any number.
- **Charts read data files**; numbers are computed, not typed. Where a series can be reconciled
  against a known total, check it in code and state it in the footer.

Why each rule exists, with the failure that produced it: `reference/lessons.md`.

## Two kinds of chart

- **Working charts** (analysis for the person asking): utility and discernment over polish.
  No prose on the figure; the title and labels make it self-explanatory, and the explanation
  goes in a README beside the plots. Label every mark that matters, stack clustered events so
  they can be counted, legend every encoding.
- **Published or shared charts** (reports, briefs, articles, posts): the title states the
  finding; the footer names the source, method, caveats and any integrity check, so the chart
  is auditable from its own face. Social posts use the `wide`, `square` or `portrait` presets,
  fewer words and bigger type.

## Kit reference

| Call | Does |
|---|---|
| `pk.figure(preset, nrows, ncols, sharex, sharey, plot_h)` | figure + axes in house style; `report` grows to fit its text bands |
| `pk.line(i, dense=False, **override)` / `pk.bar(i)` / `pk.dot(i)` | slot styles; `dense=True` spaces markers along long series |
| `pk.refline(ax, y=... or x=..., label=...)`, `pk.refbar(...)` | reference marks, grey, excluded from series checks |
| `pk.label_ends(ax, fmt=None)` | direct labels at line ends, de-overlapped, legible text colour |
| `pk.annotate_points(ax, xs, ys, texts, side="right"/"above")` | event and outlier labels with leader lines; refuses when they cannot fit |
| `pk.bar_values(ax, bars, fmt=pk.count or pk.usd_exact)` | exact values on bars |
| `pk.grid(ax, "x")`, `pk.integer_axis(ax)` | value-axis grid only; whole-number ticks for counts |
| `pk.FMT_USD`, `FMT_PCT`, `FMT_COUNT`; `pk.usd`, `usd_exact`, `pct`, `count` | axis formatters round; labels stay exact |
| `pk.cmap(name)`, `pk.ordinal(n)`, `pk.text_color(hex)` | colour via the colorcet skill |
| `pk.frame(fig, title, subtitle, footer, legend="auto"/None/pairs)` | measured bands, then freezes the layout; call it last |
| `pk.save(fig, path, table=None, table_md=False, formats=("png",), strict=True)` | lint + write; raises on FAIL |
| `pk.lint(fig)` | the checks alone |

`python3 scripts/plotkit.py presets | demo DIR | contact PNG... | doctor | selftest`.
`examples/demo.py` holds a worked chart for each form above; copy the closest one.

## What the lint checks

FAIL: text overlapping text, text off the image, rotated tick labels, a grey data series,
white marker rings, two series that look identical, two value axes on one plot.
WARN: more than three series colours in a panel, no legend or direct labels for two or more
series, a legend inside the plot area, matplotlib's default colours, text under 7 pt or under
4.5:1 contrast, a caption that mentions a dashed or dotted line that is not drawn.
NOTE: colours outside the house palette (check them with the colorcet skill).

After changing this skill: `python3 scripts/plotkit.py selftest` builds every demo chart
clean and proves each check still catches the failure it exists for.

If a file named `local.md` exists in this folder, read it too: machine-specific notes (where
earlier chart projects live, brand colours for organisation graphics, house rules for
published text).
