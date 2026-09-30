# Which colour map for which job

Kovesi's CET maps are perceptually uniform: equal steps in the data give equal steps in
perceived colour, with no flat spots that hide features and no false edges that invent them.
All of these ship in `data/cet_maps.json`; `python3 scripts/cet.py maps` lists them and
`cet.cmap(name)` returns one for matplotlib. Any other colorcet name works if the colorcet
package is installed.

## Pick by what the colour encodes

| The colour shows | Use | Notes |
|---|---|---|
| Magnitude, general purpose | `CET_L20` (gouldian) | Black-blue-green-orange-yellow. The default sequential. |
| Magnitude where zero or empty should vanish into a white page | `CET_L17` (worb) or `CET_L18` | Start at white. Low values disappear on purpose. |
| Magnitude, one hue, quiet | `CET_L12` (blues) | Short lightness range: few distinguishable steps. |
| Magnitude on a dark background | `CET_L3` (fire), `CET_L8` (bmy) | Dark to bright. |
| Magnitude without colour at all | `CET_L1` (grey) | When hue must stay free for something else. |
| Difference from a meaningful midpoint (zero, 50%, a baseline) | `CET_D1A` | Blue-white-red with the widest lightness range. `CET_D1` is the gentler coolwarm. |
| Difference, avoiding red/blue politics | `CET_D13` | Blue-white-green. |
| Cycles: angle, hour of day, phase, direction | `CET_C2`, `CET_C6` | The ends meet. Never use a linear map for a cyclic quantity. |
| Overlay on relief or hillshade | `CET_I1` | Isoluminant: lightness is left to the other layer. Poor on its own. |
| Reading values off by hue band | `CET_R3` | Kovesi's uniform rainbow. It still segments data into hue bands; use only when that is the point. Never as a default. |

## Colour-vision-deficiency-safe versions

For anything read by a general audience, prefer these where they fit the job:

| Job | Protanopia / deuteranopia safe | Tritanopia safe |
|---|---|---|
| Magnitude | `CET_CBL2` (black-blue-white), `CET_CBL1` | `CET_CBTL1` |
| Difference from a midpoint | `CET_CBD1` (blue-white-yellow), `CET_CBD2` | `CET_CBTD1` |
| Cycles | `CET_CBC1` | |

## Rules that come with continuous colour

- **Diverging maps need a real midpoint, centred.** Use symmetric limits or a two-slope norm so
  the neutral colour sits exactly on the midpoint value. A diverging map on data with no
  meaningful centre invents one.
- **Never sample a continuous map for unordered categories.** Categories get the three house
  slots (or panels). **Ordered** categories get `cet.ordinal(n)`.
- **Label the scale.** A colour bar with units, or direct value labels; colour alone does not
  carry a number.
- **Test anything new.** `python3 scripts/cet.py ramp NAME` renders Kovesi's sine-ramp through
  the map beside its lightness profile. The ripple should stay equally visible across the full
  width; a band where it vanishes is a flat spot that will hide features in your data.
