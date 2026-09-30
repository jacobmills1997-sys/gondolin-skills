---
name: pdf-maker
description: Make a print-quality PDF from Markdown or HTML with one tested script. Covers reading copies for a tablet, briefs, memos, meeting handouts, source lists and registers built from data. Use whenever the user asks to make, export, turn or render something into a PDF, wants a document "as a PDF I can read", asks for footnotes, a contents page, page numbers, a cover or a page limit in a PDF, or wants an earlier PDF rebuilt after edits. Themes and fonts ship with the skill, so output is identical on any machine, and every build is checked for leaked Markdown, missing images and page budget. Not for editing, merging, splitting or filling existing PDFs.
compatibility: Python 3.9+, WeasyPrint 54+ (needs Pango), markdown-it-py, mdit-py-plugins. poppler-utils and Pillow are optional, for checks and previews. Run scripts/mkpdf.py doctor to see what is missing.
---

# PDF maker

One script, `scripts/mkpdf.py` (paths here are relative to this skill's folder), for every PDF
built from text. The Markdown or HTML is the source of truth. The PDF is a build artifact:
regenerate it, never hand-edit it.

## Quick start

    python3 scripts/mkpdf.py doctor                      # once per machine: what is missing, how to install it
    python3 scripts/mkpdf.py build notes.md               # brief theme; writes notes.pdf next to it
    python3 scripts/mkpdf.py build prep.md --theme reading --title "Prep" --subtitle "Read before Thursday"
    python3 scripts/mkpdf.py build handout.md --theme dense --max-pages 6
    python3 scripts/mkpdf.py preview notes.pdf            # page images plus a contact sheet
    python3 scripts/mkpdf.py themes                       # list themes

## Pick the theme by how the reader will use the document

| Theme | Reader's use | Page | Defaults |
|---|---|---|---|
| `brief` (default) | Read once, front to back: briefs, memos, reports | US Letter, serif body, sans headings | Title block, footer with title and page n of N |
| `dense` | Held in a meeting: reference sheets, handouts | US Letter, tight margins, small type | Bracketed source markers set small; pair with `--max-pages` |
| `reading` | Long reading on a tablet or screen: prep documents, dossiers | A4, which fills an iPad Pro screen | Cover, contents page, each `#` chapter on a new page, chapter name in the header |
| `none` | HTML that already carries its own complete stylesheet (a generated report, a compendium) | Whatever its CSS says | Nothing added but the bundled fonts, the PDF metadata and the checks |

Ask what the reader will do with the PDF if it is not obvious. That decides the theme, and the
theme decides most of the layout.

## Workflow

1. **Get the content right in Markdown first.** Structure with headings, keep one idea per
   paragraph, put sources in footnotes. Layout cannot rescue a disorganized source.
2. **Build, then read the check it prints.** Every `build` runs `check`: page count, words per
   page, Markdown that leaked through unrendered (`**`, `[^1]`, table pipes), missing images,
   fonts. A build that exits 0 with literal asterisks in the PDF is the failure this exists to
   catch, so a FAIL line means fix the source, not ignore it.
3. **Look at it.** Add `--preview`, then read `NAME.preview/contact-1.png` for the whole-document
   view (half-empty pages, orphaned headings, cramped tables) and single `page-N.png` images for
   detail. Do not report a PDF as done without having looked at it.
4. **Fix the source and rebuild.** Never patch the PDF.
5. **Leave the rebuild command where the user will find it**, in a README or a `build.sh` beside
   the source, so the PDF can be regenerated after the next edit. If a copy also goes to a synced
   or shared folder, make that build script do the copy, so the two copies cannot drift apart.

## Source conventions

- **Title.** A single `# Heading` at the top is the document title, and the paragraph directly
  under it becomes the standfirst (the lead). With several `#` headings, they are chapters and the
  title comes from `--title` or front matter. `--title` overrides a `#` title.
- **Front matter** (optional, first lines of the file), any of: `title`, `subtitle`, `author`,
  `date` (`today` works), `label` (kicker such as INTERNAL or DRAFT), `header` (running text on
  every page, such as CONFIDENTIAL), `footer`, `theme`, `paper`, `toc`, `cover`, `break`,
  `endnotes`, `justify`, `base-size`, `max-pages`, `mark-sources`, `lang`. Command-line flags win.

      ---
      title: Shift swap pilot
      label: Internal
      date: today
      ---

- **Memo header.** Front matter `to`, `from`, `cc` and `re` (plus `date`) render a To/From/Date/Re
  block under the title.
- **Footnotes.** `a claim[^src]` plus `[^src]: the source` print at the foot of the page that
  cites them. `--endnotes` collects them in a Notes section instead. A repeated reference prints
  "See note N." A note containing a list, table or code block switches the document to endnotes.
- **Page break.** `<!-- pagebreak -->` on its own line.
- **Also supported:** tables (with `:--:` alignment; the header row repeats on every page), task
  lists `- [ ]` and `- [x]`, definition lists, `~~strikethrough~~`, images (paths relative to the
  source file, SVG included), raw HTML, and bare URLs, which become links.
- **Source markers.** Bracketed citations such as `[EV-0081]` or `[17 U.S.C. 107]` are set small
  and grey with `--mark-sources` (on by default in `dense`).

## Flags worth knowing

| Flag | Does |
|---|---|
| `--cover` / `--toc` | Title page / contents page with page numbers (both default on in `reading`) |
| `--break h1\|h2\|none` | Start a new page at each chapter or section. Sections flow by default, on purpose |
| `--max-pages N` | Page budget. Exit code 3 when the PDF runs over |
| `--paper letter\|a4\|legal\|a5` | Override the theme's paper |
| `--base-size 11` | Body size in points; the whole type scale follows it |
| `--justify` | Justified, hyphenated body text (formal briefs) |
| `--no-em-dash` | Refuse to build while the source has em dashes, and list the lines. For house styles that ban them in audience-facing documents |
| `--css my.css` | Extra stylesheet, applied last. Repeatable |
| `--html-out x.html` | Also write the intermediate HTML, for debugging a layout |
| `--out`, `--force` | Output path; replace a same-named PDF this tool did not make (it refuses by default, so an original PDF is never overwritten by accident) |

Exit codes: 0 ok, 1 input or render error, 2 missing dependency, 3 over the page budget,
4 check failed, 5 refused because of em dashes.

## Documents built from data

A source list, a register or a table of results comes from data, so generate the Markdown or
HTML from the data with a short script and then build that file here. Compute every number at
generation time. Hand-copied figures drift from the data silently, and the document is the one
place nobody re-derives them. Pattern and example: `reference/data-documents.md`.

## Customizing

- Themes are plain CSS in `themes/`, loaded after `themes/fonts.css` and `themes/base.css`. To
  make a new one, copy a theme file; its first line `/* theme: NAME | description */` registers it.
- One-off changes go in a small stylesheet passed with `--css`.
- Before changing a theme, read `reference/layout-lessons.md`. Every rule in the themes that
  looks arbitrary is there because the alternative failed on a real document.

## Troubleshooting

- **Anything missing:** `python3 scripts/mkpdf.py doctor` prints the install command for this OS.
  Where pip refuses with "externally-managed-environment" (recent Ubuntu, Homebrew Python), put the
  packages in `~/.venvs/mkpdf` as doctor shows; `build` finds that environment on its own. On
  Windows, the reliable route is WSL (Ubuntu).
- **Empty boxes in the PDF:** the check lists characters the bundled fonts lack. Replace them, or
  install a font that has them.
- **After changing this skill's code or themes:** run `python3 scripts/mkpdf.py selftest`. It
  builds `examples/sample.md` in every theme and proves footnotes, contents page numbers, leak
  detection, the page budget and the em-dash refusal still work.

If a file named `local.md` exists in this folder, read it as well. It holds machine-specific
additions, such as a house brand library or default flags, that are not part of the shared skill.
