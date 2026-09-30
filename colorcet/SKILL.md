---
name: colorcet
description: Colour for data visualisation done by measurement, after Peter Kovesi's colorcet work (Good Colour Maps, arXiv:1509.03700). Use whenever colours are chosen or judged for any chart, plot, heatmap, map, dashboard or data graphic, in any tool; when picking a sequential, diverging, cyclic or colour-blind-safe colour map; when checking a palette for colour-vision deficiency or greyscale print; when designing a categorical palette, including one built around brand colours; or when the user mentions colorcet, Kovesi, CET maps, palettes or colour blindness. Measures OKLab separation under normal vision, protanopia, deuteranopia, tritanopia and greyscale, hue adjacency, chroma and contrast, and ships the house three-slot palette and the CET maps.
compatibility: Python 3.9+. matplotlib and numpy for the diagnostic image, ramp test, colour maps and palette design; the check itself is pure Python. The colorcet package is optional (it unlocks every CET map beyond the bundled set).
---

# colorcet: colour by measurement

Every colour decision in a data graphic answers one question: **can the reader still tell the
marks apart, for every reader and in print?** Judging that by eye on one screen is how bad
palettes ship. This skill measures it. Script: `scripts/cet.py` (paths relative to this skill's
folder). Other skills import it: `sys.path.insert(0, "<this skill>/scripts"); import cet`.

## The rules

1. **Lightness is the primary channel; hue is secondary.** Kovesi: *"The most important factor
   in designing a colour map is to ensure that the magnitude of the incremental change in
   perceptual lightness of the colours is uniform."* A palette separated mainly by hue dies in
   greyscale, and no standard colour-vision check notices.
2. **Test all five views**: normal vision, protanopia, deuteranopia, tritanopia, greyscale
   print. The worst case across all five is the number that counts, and it must be **15 or
   more** (OKLab dE x 100). Near a threshold counts as failing it: thin lines are harder to
   separate than any colour-difference number says.
3. **Check hue adjacency separately.** Where two series cross or run close, they share a screen
   position, so lightness cannot separate them and hue does all the work. Two colours under
   **60 degrees** apart in hue are weak there; under 40 they read as one family. dE cannot see
   this: a rejected palette once scored *higher* and failed in use for exactly this reason.
4. **Never buy separation with chroma.** Vivid colour makes readers segment by colour instead
   of by the data. Chroma is capped.
5. **Grey never carries a series.** Below about 0.06 chroma a colour reads as grey and cannot
   hold identity. Grey is for chrome, reference and baseline marks only.
6. **Three categorical slots is the ceiling.** Split into panels before adding a fourth colour.
   Add marker shape as a non-colour channel.
7. **Build a stimulus and look at it.** Numbers do not tell you whether a palette works; the
   rendered marks do. Run `diagnostic` after any palette change.

Full reasoning, the measured failures behind each rule, and what does not transfer:
`reference/lessons.md`. Read it before overriding any rule.

## The house palette

Three slots, fixed order, dark to light, never cycled or reordered:

| slot | hex | name | OKLab L | chroma | hue |
|---|---|---|---|---|---|
| 1 | `#640032` | Angband | 0.326 | 0.132 | 360 |
| 2 | `#006496` | Telperion | 0.481 | 0.111 | 241 |
| 3 | `#db7e00` | Laurelin | 0.680 | 0.157 | 62 |

Markers `o`, `s`, `^` in the same order. Worst case across all five views: dE 17.3. `cet.HOUSE`,
`cet.HOUSE_NAMES`, `cet.MARKERS`. Slot 3 sits at exactly 3.00:1 on white, so charts that lean on
it also get direct labels or a table twin.

## Commands

    python3 scripts/cet.py check "#hex,#hex,#hex" [--surface "#fff"] [--pairs all|adjacent]
    python3 scripts/cet.py diagnostic ["#hex,..."] --out palette_diagnostic.png
    python3 scripts/cet.py design [--n 3] [--keep "#brand"] [--surface "#fff"]
    python3 scripts/cet.py maps
    python3 scripts/cet.py ramp CET_L20 CET_D1A --out ramp_test.png
    python3 scripts/cet.py ordinal 5 [--map CET_L20]
    python3 scripts/cet.py selftest

- **check**: per-slot lightness, chroma, hue and contrast; per-pair separation in all five views
  and hue gap; PASS, WARN or FAIL per rule. Exit 4 on FAIL. Use `--pairs adjacent` only when
  just neighbours ever touch (a stacked bar); otherwise any two marks can sit side by side.
- **diagnostic**: crossing lines, adjacent bars and a scatter cluster, drawn at real size under
  the five views. Read the image; every series must stay separable in every column.
- **design**: searches for palettes that pass everything: lightness levels spread first, hue
  searched for the best worst case, chroma capped. `--keep` pins brand colours and fills the
  rest around them. It proposes; choosing and naming the slots is judgment.
- **maps / ramp / ordinal**: continuous colour, below.

## Continuous data: use a CET map

Magnitude, differences from a midpoint, and angles need a continuous map, never the categorical
slots. `cet.cmap("CET_L20")` returns a matplotlib colormap; 28 maps ship with the skill and every
colorcet name works when the package is installed. Which map for which job:
`reference/maps.md`. Before adopting a map that is not listed there, run `ramp` on it: Kovesi's
sine-ramp test shows the flat spots where a map hides features.

**Ordered categories** (tiers, levels, stages) get `cet.ordinal(n)`: equal lightness steps from
a sequential map, restricted to the part that stays visible on the page. It refuses steps that
cannot be told apart instead of returning them.

## When this skill is judging someone else's colours

A brand palette, a client's chart or a library default: run `check`, then `diagnostic`, and
report the numbers. A palette that fails can still be used with direct labels, marker shapes
and a table twin carrying the identity, but say so; do not quietly accept it.

If a file named `local.md` exists in this folder, read it too. It holds machine-specific notes
(brand palettes already measured, where the house palette's full history lives).
