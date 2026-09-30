# Bundled fonts

Shipped with the skill so a PDF looks the same on every machine instead of depending on
whatever the system happens to have installed. `themes/fonts.css` loads them by file, under their own
family names (`MK Sans`, `MK Condensed`, `MK Serif`), so a different installed version of the
same font can never be picked up by accident.

| Files | Family | License |
|---|---|---|
| `Roboto-Regular.ttf`, `-Italic.ttf`, `-Bold.ttf`, `-BoldItalic.ttf` | Roboto 3.015 | SIL Open Font License 1.1, `LICENSE-Roboto-OFL.txt` |
| `RobotoCondensed-Regular.ttf`, `-Bold.ttf`, `-Black.ttf` | Roboto Condensed 3.008 | Apache License 2.0, `LICENSE-RobotoCondensed-Apache-2.0.txt` |
| `LiberationSerif-Regular.ttf`, `-Italic.ttf`, `-Bold.ttf`, `-BoldItalic.ttf` | Liberation Serif 2.x | SIL Open Font License 1.1, `LICENSE-LiberationSerif.txt` |

Every family needs its bold italic file. Without one the engine does not fake it: bold italic
text printed as plain italic and silently lost its bold. Roboto Condensed has no italic here, so
italic words inside a heading print upright.

Glyphs these fonts lack (arrows, box-drawing, CJK, emoji) fall back to system fonts
automatically. `mkpdf.py check` lists every font embedded in a PDF, so a fallback shows up
there rather than as a surprise in print.
