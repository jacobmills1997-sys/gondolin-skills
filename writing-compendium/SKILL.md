---
name: writing-compendium
description: Build a Research Compendium and Writing Guide for a long-form article. Use when starting research for an essay, assembling a source dossier, converting scattered research into a drafting document, or when the user asks for a compendium, sourcing guide, source dossier, writing guide, or "WC". Produces a numbered-citation PDF and HTML from a YAML source of truth, and validates that every citation resolves and every listed source is actually called.
---

# Writing Compendium

A compendium is **reference material for drafting, not an essay**. It sits between finished
research and the first draft: argument scaffolding, primary-source block quotes, annotated
sources, and an explicit bridge to how each piece gets used.

Format decoded from Jacob's own exemplars (`FWCC_Guide.pdf`, `CCC_Dual_Purpose_Compendium_V4.pdf`),
merged with the grading and guard discipline developed on TheModernDSA. Full spec:
`references/format-spec.md`. Do not redesign it; fill it.

## The pipeline

    python3 scripts/wc.py new <DIR> --code FWCC --title "..."   # scaffold
    python3 scripts/wc.py check <DIR>                            # validate (run often)
    python3 scripts/wc.py build <DIR>                            # -> .html and .pdf

`compendium.yaml` is the single source of truth. Sections and sources both live there.
Long prose bodies can live in `sections/*.md` and be pulled in with `body_file:`.

`build` writes the HTML itself, then renders the PDF from that same HTML through the
**pdf-maker** skill (`--theme none`: the compendium's stylesheet is the whole design, nothing
is added). pdf-maker then checks the PDF: pages, words per page, Markdown that leaked through
unrendered, missing images. A non-zero exit from `build` means that check failed, and the lines
above it say where. It is how a bold span wrapped across a YAML line break was caught printing
its asterisks into the TMDSA compendium.

## Non-negotiables

**Citations are numbers, and they are generated.** Never hand-number. Every quote and fact
carries `cite: [n]` pointing at a source `n`; the dossier renders from the same list. This is the
thing that makes a compendium draftable, and it is the piece most research files lack.

**Every source must be called at least once.** `check` fails on any orphan. This enforces a
documented real failure: a published piece shipped with a listed source never cited in the text,
leaving a load-bearing claim uncited.

**Every section needs a Core Claim and an Article Angle.** The claim is one sentence. The angle is
the bridge to drafting, and without it a compendium is just a folder of quotes.

**Grade everything.** `A` primary document or on-record recording, `B` secondary corroborated,
`C` inference, absence of evidence, or single unverified source. An ungraded claim fails `check`.

**Guards are first-class, and they state the line that HOLDS.** A guard comes from an audit, and
its job is to hand the writer the sentence that survives contact with someone holding the same
documents, plus the reason it is the stronger sentence. Write it as a directive with its rationale,
not as a boxed prohibition: "Say X on the page, because that is what makes the comparison
unanswerable," never "Never say Y." Same information, opposite polarity, and only one of the two is
usable while drafting. Where a wording really is fatal, name it inside the positive form as the
trade it makes. Put guards next to the claim they defend, never in a pooled section at the end,
because a pooled guard section is what compression eats first.

**The compendium is written FOR the author, not to justify the research.** The article is the only
public artifact. So the document does not carry corrections of its own past errors, process or
tooling notes, in-progress markers, or concessions addressed to a reader who will never see it.
Those live in the project savestate. Conclusions are stated flat, in the form the evidence carries.
Counter-evidence stays, because it is ammunition rather than apology: a claim that has already
absorbed its own best objection can then be asserted without a hedge attached.

**The first section is a SYNOPSIS of the argument. The document does not explain itself.** No
how-to-use section, no how-to-read-a-section, no notes on what the grades mean or why block quotes
run long or how the highlighted span works. The author commissioned the format and has read the last
one, so orientation material spends the most valuable page in the document telling them something
they already know. Open with the argument at full altitude instead: the thesis in one sentence, the
distinction it turns on, one line per movement saying what that movement establishes, and the spine.
Then someone can read one page and hold the whole piece. This is the same rule as the one above,
applied to the front matter, and it is the last place the habit hides.

**Quotes are verbatim or they are paraphrase.** A `quote` block asserts verbatim. If you have not
checked it against the source, mark `verified: false` and `check` will warn.

**Block quotes carry MORE than you would use. This is the rule that makes the document a writing
tool rather than a summary.** The compendium exists so the WRITER can draft from it, which means
the writer, not the compiler, decides how much of a passage the argument needs. So:

- `text` is a deliberately over-long verbatim passage: the whole paragraph, or the sentences either
  side of the interesting one. Err long. Trimming is cheap for the writer; reopening the source is not.
- `recommend` is the span you suggest pulling, and it must be a verbatim substring of `text`. It
  renders highlighted inside the full passage, so the writer sees at a glance what you would take
  and what sits around it.

`check` errors if `recommend` is not found in `text`, and warns if `text` is barely longer than
`recommend`, because a passage with no surrounding context defeats the point. Matching is
whitespace-insensitive, so YAML folding will not break it.

Never silently narrow a quote to the fragment that suits the argument. That is the failure this
rule exists to prevent: the compiler pre-deciding the meaning, and the writer never seeing the
sentence that would have changed it.

## Section anatomy

**MIRROR THE ARTICLE, section for section.** This is the load-bearing convention and violating it
produced the one documented failure of this format (TMDSA V4, rebuilt 2026-07-25). A compendium
organized by MATERIAL, one section per source, gives every source its own drawer, so the framework
that is supposed to explain the evidence ends up filed beside it instead of inside it. Organize by
ARGUMENT. A section that supports no article section is a section that will not be written.

Each section is `core_claim`, then `subs:`, then `angle`. Everything else lives inside subsections.

**Subsection titles are the claim the subsection makes**, never a container name. "Why the nearest
are judged hardest," not "Key facts." The contents page is two-level and renders subsection titles,
so titling them properly turns the contents into an outline of the argument, which is the most
useful page in the exemplars. `check` warns on container titles.

**Inside a subsection, `blocks:` is an ordered list** and the order is the point:
`prose`, `quote`, `quotes`, `table`, `facts`, `callout` (`{label, text}`), `guard`, `guards`,
`safe_form`, `claim`, `angle`.

**EVERY BLOCK QUOTE IS FOLLOWED BY THE PARAGRAPH THAT READS IT.** Name the clause that matters, say
what it licenses the writer to claim, and connect it to the object. A quote followed by a filing
label is inventory, and `check` warns on it. This is the move the exemplars make on every page and
it is what makes a compendium draftable rather than merely complete.

**Where a framework source explains a piece of the record, put the explanation next to the record.**
A theory section is still correct when the article has one, and a mechanism stated after the evidence
is earned rather than assumed. But carry a **mechanism-against-record table** as well: documented
conduct in column one, the mechanism that predicts it in column two, where the evidence sits in
column three. That table is the analogue of the FWCC guide's fourteen-traits table, and it is the
device that fuses theory to object.

The legacy flat fields (`facts`, `quotes`, `notes`, `guards`, `table`, `safe_form` at section level)
still render, after the subsections. Use them for genuine inventory: a dead list, or a register of
what the document does not hold.

## Layout

**Measure against the exemplars, do not tune by feel.** They run 373 to 438 words per page
(`CCC_Dual_Purpose_Compendium_V4.pdf` 38pp/16.6k words, `FWCC_Guide.pdf` 60pp/22.4k). Every
`build` prints the figure (pdf-maker's check line `words: N (M per page)`); read it each time.

An earlier version of this file prescribed the opposite ("information per screen is the metric, not
elegance") at 13.5px/1.15 with 12mm margins and sections flowing rather than breaking. That produced
a real compendium at **668 words per page**, and the author's verdict was that it was unreadable:
"really hard to read visually. too cluttered and ideas and structure are not clear." Air is not
decoration in a reference document. It is how the structure becomes visible.

Current settings: 15px base at 1.52 line height, 18mm page margins, 84ch measure, sections start on
a fresh page, generous space around quotes and headings, and guards styled quiet rather than loud
because a wall of shouting boxes reads as noise.

**Delivery is not only density.** The same review said "its not just word count its how it is
delivered" and "have fully fleshed out ideas not legal code parsing." Prose in the body, developed
paragraph by paragraph, is the format. Bullet inventories with grade prefixes, strings of statute
citations inside sentences, and dozens of boxed prohibitions are what a compendium looks like when
it has been filled rather than written.

## Source classes

Group the dossier by class and say what each source is FOR, not just what it is. Mark held
material `held: true` so a reader knows what can be quoted immediately versus what needs
acquiring. Record the finding aid separately from the citation: an index like Ballotpedia locates
official returns but is never itself the cite.

## When the article structure changes

The compendium mirrors the article's sections. When the outline changes, update
`article_structure` and re-run `check`, which reports sections with no home in the outline.
