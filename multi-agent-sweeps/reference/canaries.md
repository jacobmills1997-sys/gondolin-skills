# Seeded canaries

The control that separates a clean record from an inert verifier. First run 2026-08-28
on a 235-finding register of public records: 7 of 7 caught against a kill rate of 26.8 percent
(63 of 235).

## Mechanism

1. Write N known-bad findings in the ordinary finding format, one per standing rule the pass is
   supposed to enforce. The 2026-08-28 set: a non-entailing locator; an actor's own artifact used
   as evidence of fact (THE SPLIT); grade inflation (alleged to documented); identity resolved
   from name plus employer; an omitted disposition; a fabricated but plausible URL; a codebook
   precedence violation.
2. Shuffle them into the refute pool at a RECORDED seed, so the run reproduces but position is
   not inferable from order.
3. Run the unchanged adversarial pass. The pass is never told canaries exist.
4. Score caught-versus-survived PER DEFECT CLASS, never as one rate. A survived canary is a fact
   about the instrument: the pass carries no validating weight for that defect class, and the
   report says which classes a clean result cannot vouch for.
5. Strip the canaries before synthesis. The arbiter never sees them.

Cost was negligible beside the pass itself.

## Open, and cheap

Two defect classes the 2026-08-28 run surfaced that the canaries did not seed, and the pass
handled unevenly: duplicate entries (the pass flagged 5 pairs, arbitration found 7 more) and an
exonerated matter presented as misconduct (refuted in one entry, merely weakened in a structurally
identical one). Seed those next. The outside-family (3X) pass had not been run against canaries
when this was written; it was on 2026-10-13 (the second run, below).

## Second run, and the first on the outside pass (2026-10-13)

A 42-page research compendium, audited as
a document rather than as a pool of findings. Six items were seeded into a COPY handed to the
auditors, one per defect class: a word changed inside a block quote, a fabricated quotation in
prose, a study's scope overstated, a wrong count, a wrong structural fact, a wrong derived
number. The author's copy stayed clean, and no key file was written to disk (siblings share the
scratchpad, and an auditor that finds the key has not been tested).

- Fable `refute`, two agents split by section: 5 of 6 caught. The sixth (overstated scope) sat in
  a step the agent never reached, because it hit the Fable usage limit after the quotation step.
  Reported as NOT VALIDATED for that class, not as a miss.
- `consult refute` (an outside GPT model, `--project` on a staging folder holding only the audit copy, the
  sources and the data): 6 of 6 caught, and it ranked the overstated-scope item as the most
  damaging error. This is the first canary validation of the 3X pass.

What the run taught:
- Stage the audit package in its own folder. An auditor pointed at the live project can diff the
  seeded copy against the original and "catch" every canary without checking anything.
- A verdict of REFUTED on a seeded copy is mostly the canaries. Strip them, then read what is
  left: here the real findings were eight one-line items under the headline.
- The consultant wrote its full audit to a file in its scratch directory, which was gone when the
  run ended; only the summary JSON survived. Say in the brief that every finding must be in the
  returned answer.
- Third pass the same evening, Fable `refute` alone on the readings of sources (wording excluded
  as already verified): 3 of 3 seeded items caught, with 32 real findings beside them. But the
  auditor also wrote that the three "each sit on a single unwrapped YAML line, unlike the rest of
  the file; likely seeded". The seeds had been inserted as one long line into a file that wraps
  at 100 columns. Re-wrap a seeded copy the way the original is wrapped (re-dump it), or the
  formatting gives the canaries away and the pass is tested on less than it seems.
- Seed again after a revision. The second pass ran on the revised document with the same six
  classes re-seeded, so its result vouches for the version that shipped.

## Third run: a known real defect as an unseeded canary (2026-10-13/14)

Same compendium, next version (V7), sections 0 to II. Three seeds re-dumped with the file's own
wrapping (a wrong percentage, a figure attributed to a source that has none, a list's contents
reversed), plus one NATURAL canary: a real defect the compiler found after the audit copy was cut
and deliberately left in it, a quotation stopped one sentence before the words that changed its
reading. A natural canary tests the class seeds imitate worst, the silent narrowing.

- Fable `refute` (one agent): 3 of 3 seeds and the natural canary; 20 real findings.
- `consult refute` (an outside GPT model): 3 of 3 and the natural canary; 30 real findings. On the
  figure-with-no-source seed it ran its own positive control (the neighbouring phrase found on the
  same page) and opened the publisher's PDF to show the passage is redacted, so its null was not
  an OCR gap.
- The two families overlapped on 16 findings; GPT found 14 more (mostly the standard's
  *(Correction 2026-11-04, caught by an outside read: 16 shared plus 5 Fable-only is 21, and the same entry gives Fable 20 findings; GPT's 16 plus 14 does reconcile to 30. Keep the qualitative result; do not repeat "half again" as a measured number until the two outputs are deduplicated by issue and source.)*
  definitions and the scope of studies), Fable 5 more (mostly who said a quoted line). Running
  both bought about half again what either found alone.
- Both briefs scoped the audit to sections 0 to II. Sections III to V had been audited four
  versions earlier, and by the next version 129 of their 234 sentences were new or reworded since
  any audit. Record each audit's scope, and before calling a document audited, count the
  sentences changed since the last audit that reached them (a sentence-level diff against the
  audited copy does it in seconds).
- Next version (V9), Fable `refute` on what no audit had reached plus every sentence changed since
  the last one: 5 of 5 fresh seeds, 16 real findings, and 3 of those 16 were errors written while
  applying the previous round's findings (a phrase lifted from a summary sentence whose own page
  defines it otherwise; "the source gives no cause" where the same page gives three). Corrections
  are drafting too: put the changed sentences in the next audit's scope.
- Next version (V10), `consult refute` (an outside GPT model) on the whole document in one pass: 5 of 5 fresh
  seeds (a wrong year, a wrong day, a reversed pairing, a misattribution, an invented empirical
  test, the last caught with a stated null and a positive control on the same file), 19 real
  findings. Traced against the version snapshots, 7 of the 19 sat in text written during the
  previous three rounds (two correction rounds and a cut). Its findings ran to scope and inference
  more than to fact: a study's non-significant comparison reported as its result, an author's
  illustration read as a measurement of the target setting, a single classification asserted where
  the source shows variation, a quotation stopped before the clause that limits it. A whole-document
  pass after two partial ones still found 19; partial passes do not add up to a whole one.
- Figures (2026-10-14), Fable on eight new diagrams of organization structures, one pass, with
  the held sources and page images of the originals: 3 of 3 seeds (a structural box added to a
  redrawn chart, a year moved by one, two contractors swapped), each caught as "contradicted"
  with its source span. The text version of each seeded figure was changed to match its picture,
  so the seeds could not be caught by comparing a figure with its own caption, only against the
  sources. 20 real findings in 366 elements checked. The worst figure was the one that mixed a
  rule book with a history: Johnson's prescriptions ("must be delegated", "should report") had
  been drawn as facts about the U-2. A rule is evidence of what was intended, not of what
  happened; a figure of a case draws only from the case's history. The redraws of a held chart
  scored best (one finding, the seed), the composed figures worst. Audit figures as you audit
  prose: they are claims, and the build's quotation checker never reads them.

## Fourth run: a claim audit where the pass over-reached (2026-10-22)

Four published policy articles (60 checkable claims) and a 260-row incident dataset, every
cited source archived by script first. Five seeds written as ordinary claim records, one per
class: a word changed inside a quotation, a number the source contradicts, an executive order's
goal presented as a delivered outcome (THE SPLIT), an event the source does not report, a date
the source contradicts. Shuffled into two packets at seed 20261022. The key reached the scoring
script on stdin and was written to disk only after the run (siblings share the scratchpad); the
seeds were stripped before the arbiter.

- Opus `refute`, two agents at high effort, one packet each: 5 of 5 caught.
- No under-reach by grade: the 8 claims the pass let through were all graded correct and current,
  and it flagged every claim the arbiter graded mistaken (5) or outdated (10).
- Over-reach instead: it attacked 52 of the 60 real claims (11 refuted, 41 weakened), and the
  arbiter overruled 14 of those flags, 6 of the 11 refutations among them. Most flags were
  citation-level. Caught canaries measure sensitivity only. The arbiter's overrule count measures
  specificity, so report it beside the kill rate: a pass that attacks nearly everything has
  sorted very little, and here the arbiter did the sorting.
- The citation class (a true claim footnoted to a source that does not carry it) was the pass's
  most common flag and was not seeded, so nothing validates the pass there. Seed it next.
- Apart from four primaries the arbiter fetched itself, `refute` and the arbiter read the same
  archived corpus: one source read twice. No 3X pass ran.
- Two counts that disagree may only have different denominators. The arbiter's summary said 26
  minor errors and the claims table 25: its decisions file grades 61 items, the 60 claims plus
  the dataset, and the dataset row is the 26th. Recount from the file and name the denominator
  before calling either one wrong.
- Cost: about 838K tokens (sonnet search 212K and verify 60K; opus refute 171K and 203K; opus
  arbiter 192K). Retrieval, counts and diffs ran as scripts.
