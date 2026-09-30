# Format spec

Decoded from Jacob's own exemplars, `FWCC_Guide.pdf` (60pp, April 2026) and
`CCC_Dual_Purpose_Compendium_V4.pdf` (38pp, May 2026), then merged with the grading and guard
discipline developed on TheModernDSA. Do not redesign this; fill it.

## What the document is

A **Research Compendium & Writing Guide**. In the FWCC guide's own words: "designed as reference
material, not as an essay. Each section combines argument scaffolding, primary-source block
quotes, annotated secondary sources, and suggested article angles."

It sits between finished research and a first draft. Its job is to make drafting mechanical.

## Front matter

Project code in letterspaced caps (FWCC, CCC, TMDSA), title, subtitle, a one-line thesis, target
article length, version, compile date. Then **"Article structure this compendium supports"**,
which lists the article's sections. This is the load-bearing convention: the compendium mirrors
the article, so a section that supports nothing is a section that will not be written.

**Section 0 is a synopsis of the argument, added 2026-08-01 after a compendium shipped with a
how-to-use section and the author cut it.** Thesis in a sentence, the distinction the argument turns
on, one line per movement saying what it establishes, then the spine. Not an explanation of the
document's own conventions. The author set the format and has read the previous ones; front matter
that teaches the format back to them burns the first page of the deliverable.

## Section anatomy

Sections take roman numerals; subsections take letters, in the order they render.

**Corrected 2026-07-25.** The original version of this spec described a fixed slot order (Core Claim,
Key Facts, Block Quotes, Analytical Notes, Guards, Article Angle) and called it the anatomy decoded
from the exemplars. That was a misreading. The exemplars have Core Claim and Article Angle as
bookends and **bespoke, claim-titled subsections in between**: "The framing: war as relief metaphor
from day one," "Addressing the Griffin Caveat," "The 14 Traits Mapped to Xi's China." The slot order
mechanized the bookends and let the middle, where all the thinking happens, collapse into graded
bullets. A compendium built that way is a database.

- **X.A Core Claim** — one sentence. The thesis for the section.
- **X.B onward** — subsections (`subs:`), each titled with the claim it makes, each holding an
  ordered `blocks:` list: `prose`, `quote`, `quotes`, `table`, `facts`, `callout` (`{label, text}`),
  `guard`, `guards`, `safe_form`, `claim`, `angle`.
- **X.last Article Angle** — framings and hooks for drafting.

Two rules govern the middle, and both are enforced by `check`:

1. **Every block quote is followed by prose that reads it.** Name the clause that matters, say what
   it licenses, connect it to the object. The exemplars do this on every page.
2. **Subsection titles state claims, not containers.** The contents page is two-level and renders
   them, so this is what makes the contents an outline of the argument.

Guards stay first-class and sit next to the claim they defend, inside the subsection. Analytical
notes still name **where the interpretive leap from source to thesis lies**, which is the part most
research files omit; put that in the reading paragraph or in the section-level `notes`.

Legacy flat fields still render after the subsections, for genuine inventory. `body_file` pulls a
long prose body from `sections/*.md`.

## Citation system

Bracketed numerals mapping to the dossier, exactly as in the exemplars: `[1]`, `[3a]`, `[7]-[32]`.
Numbers are assigned once in `sources` and referenced everywhere else. Never hand-number in prose.

## Source Dossier

Closes the document. Grouped by class, and each entry gives citation, URL, and a note on **what
the source provides and how to cite it effectively** rather than merely what it is. Held material
is marked so a reader knows what can be quoted immediately. Grade every source.

Record finding aids separately from citations. An index that locates official records is never
itself the citation for what it locates.

## Design conventions

From the FWCC guide: blue-bordered boxes for primary-source block quotes, peach-bordered boxes for
analytical call-outs and critical caveats, shaded tables for structured reference data. The
stylesheet in `scripts/wc.py` implements these, plus grade chips and a HELD chip.

## What this project added to the exemplars

Grading on every claim and source, guards as a first-class block, and a validator. The exemplars
have none of these, and they are what makes a claim hard to attack.

## Versioning

Bump `meta.version` with a reason, as the CCC exemplar does: "V4 — restructured for the article
draft". A compendium is rebuilt when the outline moves, not patched.

---

# Pragmatic Papers citation style (decoded from the live site, 2026-07-23)

Source: `https://pragmaticpapers.com/articles/the-price-of-the-bleeding-edge`, read from the
rendered markup rather than from description.

## Inline

A bracketed numeral with a **space before the bracket**, sitting **before the sentence's terminal
punctuation**. From the live article:

    ...resolved into their academic and practical components." [1] This detachment of...
    ...before they asphyxiated [3] . This led to a strong tradition of...
    Figure 2 [2] shows a histogram I compiled of Orbital...
    ...I compiled 29 Orbital-Vehicle-related fatalities from 1950 to 2026 (see Figure 3 [2] ).

Note the third and fourth forms: a citation can attach to a **figure** as well as to a claim.

## The Sources block

Heading is **`Sources`**, not References and not Bibliography. It is an ordered list, so **numbering
comes from list position**, and inline `[n]` maps to the nth entry. Anchor ids run `footnote-1`,
`footnote-2` and so on.

    <h2>Sources</h2>
    <ol class="list-inside list-decimal font-serif">
      <li><span id="footnote-1" class="mr-1">Paper Reactor, Admiral Hyman Rickover, 1953</span>
          <a href="URL" target="_blank" rel="noopener noreferrer">URL</a></li>

Entry form is **`Title, Attribution, year`**, followed by the **bare URL rendered visibly** as the
link text. Not author-date, not Chicago, not a full academic citation. Short and descriptive.

## The consequence for compendium design

**The dossier is not the bibliography.** The published article for this piece carries three sources
against a compendium dossier that can run to thirty or more. The dossier is the working superset;
the article cites the load-bearing subset.

So sources carry `article_facing: true` and a `short:` field in house form, and `wc.py bib` emits
the published block, renumbered 1..n over only that subset, in plain text or in the site's own HTML
structure. Everything else stays in the dossier where it belongs.

## Two defects observed in the live article, recorded because they are the known failure mode

The bibliography entry reads "Orbital Launch **Faliures** and Fatalities Dataset", and every `href`
carries a trailing space inside the attribute. Both are the proofreading layer the profile flags:
errors land in numbers, defined terms and citations rather than in prose, and a read-aloud pass
catches none of them. The separate checking pass exists for exactly this.

## Block quotes: over-long by design (added 2026-07-25)

The compendium is a tool for the WRITER, so the writer decides how much of a passage the argument
needs. Two fields:

    quotes:
      - text: >-
          The sentence before, which sets up the point. The span you would actually use.
          The sentence after, which may change the meaning enough to include.
        recommend: The span you would actually use.
        attribution: Author, Work, page
        cite: 1
        grade: A
        verified: true

`text` renders in full; `recommend` renders highlighted inside it, under a legend explaining that
the surrounding text is there to be judged. `check` errors if `recommend` is not a verbatim
substring of `text` (whitespace-insensitive, so YAML folding is fine) and warns when `text` is
barely longer than `recommend`.

Rationale: the compiler pre-trimming a quote to the fragment that suits the argument is how a
writer ends up never seeing the clause that would have changed the reading. Err long.

## Layout density (revised 2026-07-25)

13.5px base, 1.15 line height, 12mm page margins, `.page` padding 26/30/34px. Sections FLOW: the
old `h2{break-before:page}` was the single largest source of dead whitespace and is gone. Measured
on a live compendium: 23 pages to 10, same content. Keep information-per-screen as the metric.
