# gondolin-skills

Claude Code skills from my own setup, published as they are. Each folder is one skill: a
`SKILL.md` that Claude reads, plus the scripts, reference notes and data it uses.

## The skills

| Skill | What it does | Needs |
|---|---|---|
| [colorcet](colorcet/) | Colour decisions by measurement, after Peter Kovesi's colorcet work. Checks a palette under three kinds of colour blindness and greyscale print, designs palettes that pass, and ships 28 CET colour maps with a guide to picking one. | Python 3, numpy; matplotlib for the diagnostic images |
| [plot-maker](plot-maker/) | A matplotlib charting library with a lint on every save: black axis chrome, the colorcet house palette, spacing measured from the real text so nothing overprints, and a data table beside every chart. | matplotlib, numpy, Pillow; **colorcet installed beside it** |
| [pdf-maker](pdf-maker/) | Markdown or HTML to a print-quality PDF with one script. Themes for briefs, meeting handouts and tablet reading copies; footnotes, contents pages and fonts included; every build is checked. | weasyprint, markdown-it-py, mdit-py-plugins |
| [save-state](save-state/) | Save and resume long work across sessions through a `SAVESTATE.md`: status, next actions, decisions, wrong turns, and what is verified versus assumed. | Python 3.9+ |
| [writing-compendium](writing-compendium/) | Builds a research compendium and writing guide for a long article from a YAML source list, with numbered citations and a check that every citation resolves. | PyYAML; **pdf-maker installed beside it** |
| [photo-editing](photo-editing/) | Entry point for editing real photographs. Routes pixel work to GIMP and tonal work to darktable, and carries the order of operations and the checks. | **gimp-image-editing and darktable-editing beside it** |
| [gimp-image-editing](gimp-image-editing/) | Drives GIMP 3 headlessly from Python for real pixel edits: face swaps between two frames, compositing, layer masks, tonal matching. | GIMP 3.x, opencv-python-headless, Pillow |
| [darktable-editing](darktable-editing/) | Drives darktable headlessly to grade photos by writing XMP sidecars and exporting with `darktable-cli`, with a measurement loop to verify each change. | darktable, opencv-python-headless, numpy |
| [filmgrain-1](filmgrain-1/) | A film look for darktable: tone curves, colour and film-like grain sized to the export, applied to raw photos by script or as a darktable style. | darktable 5.6.1, numpy, OpenCV, ImageMagick |
| [iris-colour](iris-colour/) | Optional retouch: recolours irises to match a reference photo of the same person, keeping the real pixels. Run it by typing `/iris-colour`. | GIMP 3.x, numpy, OpenCV; **gimp-image-editing and filmgrain-1 beside it** |
| [multi-agent-sweeps](multi-agent-sweeps/) | How to run research with many Claude subagents: which model and effort for each job, how many at once, and how to test whether the checkers work. | Claude Code; **copy `multi-agent-sweeps/agents/*.md` to `~/.claude/agents/`**. The outside-model steps are optional |
| [transcribe-audio](transcribe-audio/) | Turns a recording into a speaker-labelled transcript by running several speech engines and listing every spot where they disagree. | Linux, ffmpeg, whisper-ctranslate2, a Python 3.13 environment with NeMo and pyannote, a Hugging Face token |
| [consult](consult/) | Asks an outside model family for an adversarial second opinion to break a reasoning loop. | **Reference only:** it calls a `consult` wrapper around the Codex CLI that is not in this repo |

Some notes mention my own machine and projects. They are examples, not requirements.

## Install

Claude Code loads personal skills from `~/.claude/skills/<name>/SKILL.md`. Clone once and
link the skills you want, so a `git pull` updates them:

    git clone https://github.com/jacobmills1997-sys/gondolin-skills.git ~/gondolin-skills
    mkdir -p ~/.claude/skills
    ln -s ~/gondolin-skills/plot-maker ~/gondolin-skills/colorcet ~/.claude/skills/

Or all of them:

    for d in ~/gondolin-skills/*/; do ln -sfn "${d%/}" ~/.claude/skills/; done

Copying the folders works too. Start a new session and the skills are picked up. For one
project only, put them in that project's `.claude/skills/` instead.

## Python packages

    python3 -m pip install --user weasyprint markdown-it-py mdit-py-plugins matplotlib numpy Pillow pyyaml opencv-python-headless

Install only what your skills need (the table above). If pip refuses with
"externally-managed-environment", use your distribution's packages (Debian/Ubuntu:
`python3-weasyprint python3-markdown-it python3-mdit-py-plugins python3-matplotlib
python3-numpy python3-pil python3-yaml python3-opencv`) or a virtual environment.
`python3 pdf-maker/scripts/mkpdf.py doctor` prints the commands for a private environment
that pdf-maker finds on its own.

Check they work:

    python3 ~/gondolin-skills/pdf-maker/scripts/mkpdf.py selftest
    python3 ~/gondolin-skills/colorcet/scripts/cet.py selftest
    python3 ~/gondolin-skills/plot-maker/scripts/plotkit.py selftest
    python3 ~/gondolin-skills/photo-editing/scripts/selftest.py --no-gimp

## Making them the defaults

Claude Code also offers generic skills that cover some of the same ground, and a skill is
chosen by its description, so a generic one can win. To route the work here, add this to
`~/.claude/CLAUDE.md`:

    ## Skills
    - Charts and plots: the `plot-maker` skill. Colour decisions: the `colorcet` skill.
    - Making a PDF from Markdown, HTML or text: the `pdf-maker` skill.
    - "save state", "checkpoint", "read save state": the `save-state` skill.

Then switch off the built-in chart skill by adding this key to `~/.claude/settings.json`:

    "skillOverrides": { "dataviz": "off" }

## Personal notes and sensitive data

- Each skill reads a `local.md` in its own folder when one exists. That is the place for
  your house style, brand colours or default flags. Mine are not published.
- None of these skills hold keys, account details or other sensitive data. Keep yours out
  of them too: store it in a private folder outside any repo or sync, and have the skill
  (or its `local.md`) name the file.

## Third-party material

Fonts in `pdf-maker/fonts/`: Roboto and Liberation Serif under the SIL Open Font License
1.1, Roboto Condensed under the Apache License 2.0. Colour maps in `colorcet/data/`: Peter
Kovesi's CET maps, CC BY 4.0. Licence texts and credits are in those folders.
