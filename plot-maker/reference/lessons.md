# Plotting lessons

Layout, readability, form and honesty. Colour lessons live in the colorcet skill
(`reference/lessons.md` there). Each entry is here because a real chart failed without it.

## Layout

**Look at the rendered file. Always.** Three defects shipped past correct-looking code in one
session: a legend printed through the footer, a legend printed through a three-line
subtitle, and a timeline whose labels overprinted where six events fell inside seven weeks.
A colour validator checks colour, not layout. `pk.save` lints layout, and then you still look.

**Measure the layout; never guess it.** `tight_layout` double-counts axes-attached legends
and collapses the plots. Anything under a subtitle must be positioned from the subtitle's real
rendered height, because text wraps to another line the moment it gets longer. `pk.frame`
measures title, subtitle, legend and footer, gives each its band, and gives the axes the rest.

**Never rotate labels.** Rotated category labels are slow to read and were refused outright
("dont rotate the keys"). In order: wrap them (the kit does this), show fewer, use horizontal
bars so long names sit on the y axis, drop to fewer columns of panels. Rotation is not on the
list.

**When events bunch, give them room.** A horizontal timeline with six of eleven events inside
seven weeks overprinted even with labels alternating above and below. Time now runs down the y
axis, labels are pushed apart by a greedy pass with leader lines, and the marker always sits
at the true date: only the label text moves. `annotate_points` refuses when the labels cannot
physically fit, and says which way to turn the axis.

**Stack clustered events so they can be counted.** Thirteen of twenty-four callouts fell inside
one segment; drawn on one line they were an unreadable smear, stacked they were countable.

## Readability

**Axis chrome is black.** Spines, ticks, tick labels and axis labels are read, not decoration.
Grey chrome was rejected ("axis, ticks and values should be black not grey"). Only the grid
stays recessive.

**Every encoding needs a key.** A chart came back with "there is no legend for what this is."
Legend every colour, marker and reference mark, or label the series directly. In a context
where one series is the obvious default (the organisation's own line on its own graphic), that
one entry may be left out of the legend; everything else stays.

**Self-explanatory, without prose on the figure.** For working analysis charts the requested
form was "should only be plots": no paragraphs on the image. The same reader then pushed back
that the plot itself was not self-explanatory: the title, axis labels, units and direct labels
must carry the meaning, and the explanation goes in a README beside the plots. Published charts
carry a source-and-method footer instead (below).

**Name the things that matter on the plot.** The top three segments were asked to carry their
names on the plot, and another chart to "add to plot 7 the times they were at": label the
peaks, events and outliers the reader will ask about, with the values or times.

**Name the specific method, never the family.** A chart captioned "ODE" and "Monte Carlo" was
sent back: those are families. "Bass diffusion model (Bass, 1969)", "nonparametric bootstrap",
"parametric (Poisson) surrogate test". The family name hides the assumptions that decide whether
the method even applies. Can't name it specifically? The method has not been thought through.

**Totals where counts matter.** "add total numbers to the legend": when series are counts,
put each series' total in its legend entry or label.

**Utility and discernment over polish.** The standing instruction is maximum utility and
discernment, not aesthetic appeal. And the other half: charts that do not earn their place get
deleted ("these plots are useless. delete them."). Ask which single chart is worth showing before
making ten.

## Colour and position

**Colour for identity, position for category.** A per-cohort three-panel chart painted its bars
with a grey ordinal ramp, which erased the cohort colours so all three panels looked identical,
and it highlighted a different category in each panel, so the eye went somewhere else each
time and comparison across cohorts became misleading. The rebuild: one chart, cohort on colour
(slots 1 to 3), category on position, ordered by meaning (increasing urgency), so the shape of
the bars is the finding.

**Compare like with like.** Cohorts running at very different scales ($5,409, $8,401 and
$13,810 an hour) were each expressed as a percentage of their own baseline; raw dollars made
them incomparable.

## Form and scales

**Form follows the data's job.** A report of ordered-subgroup percentages was connected scatters
throughout, which is not a house preference for lines. Ranked magnitude gets a bar; a schedule
gets a timeline; daily counts with real zero days get columns, because a line draws continuity
through days on which nothing happened.

**Fixed axes.** Nothing is zoomed to its own range. Panels that look flat as a result are the
price of any two panels being honestly comparable.

**Never a dual value axis.** Two series three orders of magnitude apart (peaks of 22,583 and
87) went into two panels, never two axes: on a dual-axis time series the crossover point is an
artefact of whichever scales the author picked, the easiest way to lie with data.

**Log scales are tested per chart, not assumed.** Log earned its place once: gift sizes from
$1 to $5,001, skew 10.2, where the modal spikes at $10, $25, $100 and $250 are invisible on a
linear axis. It was rejected for a rate series whose log-linear fit was only R^2 0.19 (log would
also have compressed the spikes the chart existed to show), for a cumulative series (log
flattens the front-loading it was there to show), for bars (bar length needs a zero baseline),
and for bounded percentages.

**Continuity is not free.** A line implies values between the points. Categories get points or
bars; a single category gets a point, never a line.

## Honesty

**A chart must never contradict its own caption.** A subtitle once promised a dashed reference
line that was never drawn, and a caption pointed at a category the chart had folded into its
residual bucket. If the text names it, the plot shows it. The lint catches the dashed and dotted
cases; the rest is on you.

**Small denominators are not rates.** "20 percent in 2026" off a lifetime total of five is one
post. Set a denominator floor, name the exclusion on the chart's own face, and keep the excluded
rows in the table twin with a status column.

**Read the data, do not type it.** Charts read their data files, so a chart that disagrees with
its corpus is impossible rather than merely unlikely. A series built from rows collected
through an API capped at 10,000 was silently truncated and showed a false peak; the fix read the
source's own daily aggregation, which summed exactly to the published total.

**State the integrity check on the chart.** Where a series can be reconciled against a known
total, check it in code and say so in the footer. It turns "trust me" into "re-run this".

**Derive nothing the source printed.** A residual computed as 100 minus the other categories
came out 38 where the source printed 37: rounding and excluded "don't know" answers do not
sum to 100. Transcribe printed values; never compute them.

**A table twin of every chart.** CSV for machine reading and audit, Markdown when it must drop
into a document. It is also the accessible version for any series whose colour sits under 3:1.
