---
name: consult
description: Consult an outside model family (GPT-6 Astra) as an adversarial second opinion, to break out of a reasoning loop or to run an external refutation pass on a stated finding. Use when stuck, when circling the same file or argument, when a conclusion feels locked in, when a refutation pass returned a suspiciously low kill rate, or when the user says consult, second opinion, outside read, or cross-check. Also use proactively before committing to a load-bearing conclusion.
allowed-tools: Bash, Read, Grep, Glob
---

# consult — the cross-family adversarial pass

`~/claudestuff/bin/consult` runs GPT-6 Astra over a brief you construct. Two modes.
Read `~/claudestuff/docs/CROSS_MODEL_STANDARD.md` before first use in a session.

```bash
build-the-brief | ~/claudestuff/bin/consult blind     # cold solve, finding WITHHELD
build-the-brief | ~/claudestuff/bin/consult refute    # adversarial pass on a STATED finding
~/claudestuff/bin/consult health                      # divergence rate, instrument check
```

Expect several minutes at the default `xhigh` effort (1-3 min was measured on GPT-5.6 Sol,
the default until 2026-09-20; Astra is not yet timed). It is sequential and low volume by
design. Never fan out consults in parallel.

## Which mode

**`blind` is the default and the stronger of the two.** Use it whenever the question is
"am I locked into a frame." It is the structural fix; `refute` is the exhortation fix,
and this project has a recorded failure showing exhortation is not enough (173 findings,
zero kills). Reach for `refute` only when you need an outside read on a finding that is
already fixed and stated, typically before it gets graded.

## Building the brief — this is the part that determines whether it works

The consultant has no transcript, no filesystem, no corpus, and no web. The brief IS the
problem as far as it knows.

Required sections:

```
GOAL            one sentence
CONSTRAINTS     hard limits, standing rules, scope decisions already made
RAW EVIDENCE    verbatim. Actual error text, actual file spans, actual command output,
                actual quoted primary with its locator. Never your summary of it.
WHAT WAS TRIED  and what actually happened, factually
QUESTION        what you want decided
```

For `refute` only, add:

```
FINDING         the stated claim, exactly as it would be graded
PROVENANCE      per evidence item: pulled primary / broadcast / press summary / agent output
```

### The three rules that make a brief work

1. **Raw artifacts, never your summary.** Your summary is written from inside the frame
   you are trying to escape, so summarising is how the frame gets transmitted intact.
   Paste the span. Paste the error. Paste the quote with its locator.
2. **In `blind` mode, withhold your conclusion and your reasoning.** This is the whole
   mechanism and it is easy to violate by accident. Do not include your hypothesis, do
   not phrase the question so the answer is implied, do not say "I think X, is that
   right." Before sending, reread the brief and ask whether someone could infer your
   answer from it. If they could, rewrite it.
3. **Include the documents.** A document not in the brief is a document the consultant
   does not know the contents of, and it will correctly say so. If a primary is
   load-bearing, paste the relevant span with its locator rather than describing it.

## Reading the result

`divergence` is the signal, and the three values mean different things:

- **CONVERGENT** — same destination. Check the `route` field. Same answer by a different
  route is real corroboration; same answer by the same route is one read, twice.
- **DIVERGENT** — different answer. Do not adopt it. Go to arbitration below.
- **REFRAMED** — it thinks the question is wrong. This is the highest-value result and
  the reason the mechanism exists. Take it seriously even when it is inconvenient.

Also read `restatement` first, before anything else. If its restatement of the problem
does not match yours, that mismatch is usually the finding, whatever the verdict says.

## Arbitration: the consultant does not win

Its output is a decision-ready disagreement, never a verdict to adopt. Resolve in order:

1. **Mechanically.** Use `cheapest_test` / `what_to_pull`. If a deterministic retrieval
   or a command settles it, run that. This is usually available and always preferred.
2. **Escalate to Jacob** with both positions stated in one screen, plus the test that
   would settle it and why it has not been run.
3. **Never silently adopt it.** Swapping which model's frame you are inside is not
   escaping a frame. Two models agreeing over overlapping material is still one read.

## Hard limits

- The consultant runs `--sandbox read-only` and gets no corpus, filesystem, or web
  access. That is deliberate: it honours the standing rule that retrieval is
  deterministic and never agentic. If it needs a document, put the document in the brief.
- It never writes, edits, commits, or pushes. Advisory only.
- Nothing it produces carries an AI byline into any repo or collaborator-visible text.
- Anything sent leaves this machine and reaches OpenAI. **Named individuals need no
  confirmation** (set 2026-08-31): Anthropic receives the same names anyway, so gating
  only OpenAI was incoherent. Confirm with Jacob before sending unpublished research.

## After every consult

`consult health` reports the divergence rate. A consultant that never diverges has not
been run, it has been performed. Under 10% across 10+ consults is an instrument failure,
and the first thing to check is whether `blind` briefs are leaking the conclusion.
