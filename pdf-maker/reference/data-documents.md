# Documents built from data

For a source list, a register, a results table or anything else whose content lives in a data
file. The rule: **a script turns the data into Markdown or HTML, and mkpdf turns that into the
PDF.** Nothing in between is typed by hand.

## Why the numbers are generated, never written

A briefing whose counts were hand-maintained drifted to "90 rows, 60 assertable" against a real
108 and 78, understated one corpus by a third, and named 17 collectors when there were 20. Three
separate sessions noted "fix this first" and fixed it by editing the numbers, which is the thing
that had already failed. Once the numbers were computed from the data at generation time, the
drift could not recur. So:

- Counts, totals, dates of the latest entry: computed from the data every build.
- Prose that does not change with the data: a template file the script never edits.
- If a number has a definition (what counts as "confirmed"), import or reuse the code that
  defines it rather than re-implementing it in the document script.

## Markdown route (simplest)

Emit Markdown and let the theme do the styling. Good for lists and tables.

```python
import json
from pathlib import Path

rows = json.loads(Path("sources.json").read_text())
out = ["# Annotated sources", "",
       f"{len(rows)} sources, newest first.", ""]
for i, r in enumerate(sorted(rows, key=lambda r: r["date"], reverse=True), 1):
    out.append(f"{i}. **{r['title']}**. {r['outlet']}, {r['date']}. {r['summary']} {r['url']}")
Path("sources.md").write_text("\n".join(out) + "\n")
```

    python3 make_sources.py && python3 <skill>/scripts/mkpdf.py build sources.md

Escape data that could be read as Markdown: a title containing `*` or `_` or a leading `#` will
be interpreted. The build's leak check catches the visible cases, but escaping at generation
(`text.replace("*", "\\*")`) is cheaper than finding them.

## HTML route (custom layout)

When each entry needs its own layout (a numbered gutter, badges, two-line metadata), write HTML
with your own classes and a `<style>` block. mkpdf injects the theme first, so your styles win,
and it still adds the page size, running footer, page numbers and the check.

```python
import html, json
from pathlib import Path

rows = json.loads(Path("register.json").read_text())
esc = lambda s: html.escape(str(s or ""))
items = "".join(
    f'<div class="e"><span class="n">{i}</span><p class="t">{esc(r["name"])}</p>'
    f'<p class="m">{esc(r["summary"])}</p></div>'
    for i, r in enumerate(rows, 1))
Path("register.html").write_text(f"""<!doctype html><html><head><title>Register</title>
<style>
  .e {{ break-inside: avoid; margin: 0 0 9pt; padding-left: 26pt; position: relative; }}
  .n {{ position: absolute; left: 0; width: 20pt; text-align: right; color: #666; }}
  .t {{ font-weight: 700; margin: 0; }}
  .m {{ margin: 0; }}
</style></head><body><h1>Register</h1><p>{len(rows)} entries.</p>{items}</body></html>""")
```

    python3 make_register.py && python3 <skill>/scripts/mkpdf.py build register.html --theme brief

Always `html.escape` data going into HTML. `--toc` and `--cover` apply to Markdown input only;
in HTML, write the cover and contents yourself (see `themes/base.css` for the `.mk-cover` page
and the `nav.mk-toc` leader pattern you can reuse).

Class names starting with `mk-` belong to the builder; use any others freely. When your HTML
carries a complete design of its own, build with `--theme none`: then nothing is added except
the bundled fonts (`MK Sans`, `MK Serif`, `MK Condensed`, available to your CSS by name), the PDF
metadata and the check.

## Keep the generator with the output

Put the generator script next to the PDF it makes, and make it the only way the PDF is produced.
The next person to update the document should run one command, not reconstruct the pipeline.
