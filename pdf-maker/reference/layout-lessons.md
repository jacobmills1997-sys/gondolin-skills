# Layout lessons

Why the themes look the way they do. Each rule came from a real document that failed without it.
Read this before changing a theme, so a fix for one document does not reintroduce an old failure.

## Sections flow; they do not each start a page

Forcing a page break before every section cost six half-empty pages on one brief and five on a
meeting handout, and pushed an 11-page document past its length. A generous margin above each
heading plus `break-after: avoid` separates sections without spending paper. The `reading` theme
breaks at chapters (`#`), never at sections (`##`). `--break h2` exists for the rare document that
really needs it.

## Density: measure it, do not tune by feel

The check prints words per page. Reference documents that people found comfortable ran about
370 to 440 words per page. A version tuned for "maximum information per screen" (small type,
1.15 line height, 12 mm margins) reached 668 words per page, and the reader's verdict was that it
was hard to read and the structure was not visible. Air is how structure becomes visible.

Rough targets: `reading` 350 to 450, `brief` 450 to 550, `dense` 550 to 700. Above the range,
raise `--base-size` or cut. Well below it, check for half-empty pages in the contact sheet.

## Bold is a signal, so tone it

Briefs lean on bold, sometimes 160 bold spans in 4,000 words. Rendered as heavy black, every third
line reads like a headline. The themes use near-black at weight 700, which keeps bold ranked
above the prose without shouting.

## Break long strings with overflow-wrap, never word-break: break-all

`break-all` split an identifier across a line (`common._VO` / `LATILE`), so it could not be copied
out of the page. `overflow-wrap: break-word` breaks only what would otherwise overflow, which in
practice means long URLs.

## Tables

The header row repeats on every page a table crosses (`thead { display: table-header-group }`),
and a row never splits across pages (`tr { break-inside: avoid }`). A long table then reads
correctly from any page.

## Verbatim quotation gets its own treatment

Block quotes are the one element with a shaded background and a left bar, so a reader can tell a
quoted primary source from the author's own words at a glance. Do not reuse that style for
callouts or summaries.

## Fonts ship with the skill, under their own names

Relying on system fonts means the same file renders differently on another machine, or silently
falls back to a default serif. The bundled fonts load by file under private family names
(`MK Sans`, `MK Serif`, `MK Condensed`), so a differently versioned installed copy is never
picked up.

The page-margin boxes (running header and footer) inherit from the root element, not from
`body`. Fonts set only on `body` leave the footer in the engine's default font, so the themes set
the family on `html` and name it again in every margin box.

## Running header and footer text

The builder writes the header and footer text into hidden spans that set named strings
(`string(mk-footer)`, `string(mk-header)`, `string(mk-chapter)`). They are hidden with
`visibility: hidden`: plain clipping left their text in the PDF's text layer, invisible but
present, which garbled copy and paste, search and screen readers, while `display: none` stops
the strings being set at all.

On a document with a cover, the string spans come after the cover. The cover is a named page,
and anything placed before a named page gets a page of its own: a blank page 1.

## Every class the builder emits starts with mk-

HTML input keeps its own classes, so the builder's must never share a name with them. Before
the prefix, base.css styled `.cover` (its own page) and `.src` (no wrapping). A register or a
compendium using those same names for its own purposes inherited both: an extra page after its
cover block, and a source paragraph that could not wrap, so four of its six sentences ran off
the edge of the page and out of the PDF without an error. The selftest now builds exactly that
document and counts the sentences.

## Page footnotes

Notes print at the foot of the page that cites them (CSS `float: footnote`). A repeated reference
prints "See note N." rather than the same text under a new number. A note that holds a list,
table or code block cannot float, so the document falls back to endnotes and says so.

## Check the output, not the exit code

A converter that succeeds while printing literal asterisks into the PDF is a common silent
failure: a hand-rolled Markdown converter did exactly that, and the rebuilt PDFs went out with the
asterisks until someone read the page, because its regexes could not see emphasis that wrapped a
line break. This builder uses a real CommonMark parser, and still
checks the extracted text for leaked markers after every build, subtracting anything that sits
inside code in the source so that `**kwargs` in an example is not a false alarm.
