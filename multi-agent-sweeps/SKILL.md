---
name: multi-agent-sweeps
description: The house standard for research and evidence work done with subagents - the tier table (tier 0 scripts; haiku slice and extract; sonnet reader and verify; opus refute and arbiter; Fable refute-deep as the one-at-a-time specialist; an outside-family consult as tier 3X), each role with a model AND an effort, the fan-out ceilings, the pipeline, four structural fixes learned from recorded failures, seeded canaries, and the harness limits that kill large sweeps. Use BEFORE any Agent fan-out, any Workflow script, or whenever the user says multi-agent sweep, source sweep, fan out, agent fleet, arbiter, refute pass, or verify pass; also when asked to compile material already collected, which is a script job and not an agent job.
allowed-tools: Agent, Workflow, Bash, Read, Grep, Glob, Write, Edit
---

# Multi-agent sweeps

The seven agents this skill dispatches (`slice`, `extract`, `reader`, `verify`, `refute`,
`refute-deep`, `arbiter`) are in this skill's `agents/` folder. Copy them to `~/.claude/agents/`
so every project can use them as a `subagent_type`. A project may keep its own copies in
`.claude/agents/`; those win inside that project.

The dates and numbers below are from real runs on one machine. Model names and prices change:
treat the table as a starting point and measure your own.

Tier 3X (an outside model family) is optional. It needs a `consult` command of your own around
another vendor's model; without one, skip those rows and the rest of the pipeline still works.

## The tier table

Every Agent call names BOTH `model` and `effort` from this table. Tier numbers
describe allocated capability, not authority: the arbiter is the only role that proposes grades,
whatever tier contributed the evidence.

| tier | role | model | effort | in flight | what it does |
|---|---|---|---|---|---|
| O | the orchestrator (this session) | fable | the session's | 1 | writes briefs, stamps the corpus, dispatches, reads the arbiter. Never does tier 0 to 2 work itself; locators move by script, never retyped (four of ten retyped locators 404'd on 2026-11-04) |
| 0 | *(scripts)* | none | none | n/a | API pulls, scraping, `pdftotext`, archival, hashing, dedup, diffing, counting, reformatting, exact-text comparison |
| 1 | `slice` | haiku | low | up to 10 | locate-and-slice: returns line ranges, a script cuts the text |
| 1 | `extract` | haiku | low | up to 10 | schema extraction and literal classification; reports configured-vs-found. Interpretive classification is reader work |
| 2 | `reader` | sonnet | medium | up to 10, 14 searches each | reads ONE document on its own terms, follows its citations; verbatim text by `curl`, never WebFetch |
| 2 | `verify` | sonnet | low | up to 10 | re-opens a locator and reports what is there. The claim is withheld from it; hash, diff and count run as a script inside its Bash |
| 3 | `refute` | opus | high | at most 3, bounded packets | adversarial on a pool of findings: builds the strongest case each is wrong |
| 3 | `arbiter` | opus | high | exactly one, never parallel | synthesis, grading, conflict resolution; emits DECISIONS; proposes rows |
| 4 | `refute-deep` | fable | high | exactly one Fable subagent alive at a time; never in a fan-out | the specialist: difficult source interpretation, attribution, composite figures, a contradiction that survived ordinary refutation and the mechanical checks; whole-document and figure audits. Produces objections and source-grounded resolutions, never grades |
| 3X | `consult blind` | gpt-6-astra | xhigh | one, sequential, FIRST | solves COLD; the finding is withheld (the `consult` skill) |
| 3X | `consult refute` | gpt-6-astra | xhigh (test high) | one, after blind | outside adversarial pass on a stated finding |
| 3X | `consult judge` | gpt-6-astra | low to medium | one | blind visual examination of images |

**Where Fable belongs and where it does not.** Its validated runs are document and figure audits
(5 of 6, 3 of 3 plus a natural canary, 5 of 5, 3 of 3 on figures; `reference/canaries.md`) and a
script review where it probed the installed software. So it gets the specialist lane, dispatched
automatically when a packet meets that contract, with no renewed instruction naming it. It does not
belong at tiers 1 or 2 (ten to a hundred times the price with no measured gain), in any fan-out
(three parallel Fable agents lost two at HTTP 429; its allowance is shared with the orchestrator's
own session), as the default `refute` on a claim pool (the only canary-validated claim-pool refute
ran on opus, and a Fable refute attacking a Fable-orchestrated draft is the common-mode error the
cross-model standard names), or as the arbiter (no Fable arbiter run exists: measure first, see "What to measure next"). It never substitutes for 3X: on the same
document the two families overlapped on 16 findings and each found more the other missed.

**Models change.** Each agent file names its model and effort in its frontmatter; change them there.
Aliases float to the newest model of each class; pin a full model ID when a run must be reproducible.

## Tier 0 is the most important row

**Never spend a token on what a script does deterministically.** Retrieval is deterministic,
never agentic, wherever an API or a bulk file exists. An agent sweeping the web is a sample with
unknown recall; an API pull is exhaustive, auditable and free, and it gives a countable
denominator. On 2026-08-28, deterministic retrieval opened 485 of 485 targets with no search
budget while eight parallel searching agents had starved each other.

A request to compile, index or reformat material already held is a tier 0 job. Nine extraction
agents on a "sources already collected" PDF cost about 4M tokens (2026-09-10). If agents are genuinely needed for such a job, state the rough cost
and ask first.

**Prepare and freeze by script before any dispatch:** archive originals, record hashes, counts and
the newest dateline, build immutable item IDs, copy every locator mechanically. A 404, a bot wall or
a partial parse is an access failure and never becomes a substantive null.

## The pipeline

```
  orchestrator (Fable, 1)   briefs, corpus stamp, dispatch; locators copied by script
        |
  collectors (tier 0, deterministic)
        |
  slice / extract   (tier 1, haiku low, up to 10 at once)
        |
  reader / verify   (tier 2, sonnet medium / low, up to 10 at once)
        |
  refute (tier 3, opus high, at most 3) ---- consult blind, then consult refute (3X, one at a time)
        |                                          |
  refute-deep (tier 4, Fable high, ONE, only for packets that meet the specialist contract)
        |                                          |
  arbiter (tier 3, opus high, EXACTLY ONE)  <------+
```

Tier 3X sits beside `refute`, not after it, and does not replace it. Where the two disagree, the
disagreement is information and the arbiter reports it. 3X is sequential and low volume; if a
problem seems to want ten consults it wants one and better tier-1 inputs. Rate
limits are real: tier 1 and 2 fan out to the ceilings above, tier 3 stays narrow (five parallel opus
agents all died; three worked), and heavy in-family work pauses new fan-out.

`refute-deep` takes a packet in one of two ways: classed specialist before dispatch (it then
replaces the ordinary opus pass for that packet, so nothing is audited twice by default), or
handed only the unresolved interpretive problem and the originals after an opus pass. Its output
reaches the arbiter as evidence. Never run it while another Fable subagent is alive, and not on a
day the orchestrator's own context is already large.

Pilot every new step on ONE item before any fan-out. Stamp the corpus (counts and newest
dateline) before dispatching. Give every helper file a unique name; the scratchpad is shared.
Keep agent outputs out of any directory a running consult reads with `--project` (a Fable design
written into the staged package would have leaked a conclusion to a blind read, 2026-11-04).

## Moving a role up or down inside a session

The default direction is down. The rule is cause-based:

1. **Repair the instrument first.** Missing originals, altered or retyped URLs, truncation, WebFetch
   paraphrase, failed coverage checks and malformed output never justify a model upgrade. Fix
   retrieval or packaging and re-run the affected items.
2. **Raise effort for a demonstrated reasoning failure in the same task.** Haiku low to medium for a
   literal schema with missed conditions; sonnet low to medium for contextual verification; sonnet
   medium to high for difficult qualifications. Retry only the failed scope, with a fresh control.
3. **Raise model when the task changes or the same defect survives the bounded retry.** Interpretive
   extraction becomes sonnet reading; cross-document judgement becomes opus refutation; difficult
   scope, attribution or composite-figure work becomes Fable `refute-deep`. Model escalation cannot
   supply missing identification evidence.
4. **Lower effort or model only after a matched pilot passes** (full coverage, every applicable canary
   caught, clean controls, no new unsupported assertions) and a second disjoint packet confirms it.
5. **xhigh and max only for a named unresolved reasoning problem.** Volume calls for segmentation, not
   more effort. Do not promote the arbiter to Fable; hand the evidence question to `refute-deep`.
6. **A tier 3 or 4 agent that dies at 429 is resumed with SendMessage once the limit lifts**, never
   relaunched in parallel; the rest of the pass runs sequentially.
7. **Never raise `refute` effort on an over-reach signal.** 52 of 60 claims attacked and 14 flags
   overruled is a specificity problem the arbiter sorts; more effort does not fix it.

## Four structural fixes, from recorded failures

**FIX 1. The verifier does not evaluate claims.** An adversarial pass told to "default to REFUTED
when uncertain" returned an empty kill list across 173 findings: "an adversarial pass that
refutes nothing has not been run, it has been performed." Exhortation is proven insufficient, so
`verify` is handed a LOCATOR and asked what is at it, never a claim and whether it is true, and a
script compares what it returned with the claim ledger afterwards. Agreement bias has nothing to
attach to.

**FIX 2. A zero kill rate is an alarm, not a pass.** The arbiter reports the refute pass's kill
rate under INSTRUMENT HEALTH, reports a near-zero rate as instrument failure, and does the
demoting itself (precedent: nine rows demoted on the arbiter's own authority). The converse is
no better: a pass that flags nearly everything has sorted nothing, so report how many of its
flags the arbiter overruled beside the kill rate (52 of 60 flagged, 14 overruled, 2026-10-22;
`reference/canaries.md`).

**FIX 3. Stamp the corpus before fan-out.** A corpus moved underneath a sweep (1,569 to 1,608
documents mid-run) and the report cited both numbers, leaving every null in that window soft.
Record counts and the newest dateline before dispatching; carry the stamp into every null.

**FIX 4. Seeded canaries, because a kill rate cannot validate itself.** Zero kills looks identical
whether the record is clean or the verifier is inert. Raised by the outside consultant on its
first run (2026-08-27); built and run 2026-08-28: seven known-bad findings, one per standing
rule, shuffled into the refute pool at a recorded seed and stripped before synthesis, 7 of 7
caught against a 26.8 percent kill rate. Mechanism in `reference/canaries.md`. A pass with no
canaries is reported as UNVALIDATED, never as clean. The pass is never told canaries exist, the
key never touches the shared scratchpad until the run ends, seeds are re-wrapped like the file
they sit in, and matched VALID controls sit beside the bad seeds so specificity is measured too.

## Rules every agent carries

1. **THE SPLIT.** An actor's own artifact (an administration document, an organisation's
   statement, a vendor's page, a listing) is unimpeachable evidence of what the actor INTENDS or
   CLAIMS and unreliable evidence of FACT. The two never share a column.
2. **Name the corpus behind a null**, plus the control that proves the instrument was working
  .
3. **A partial parse exits 0.** Report configured-vs-found, never rows-found alone.
4. **Follow a held document's own citations.** The repeated miss is footnotes nobody read.
5. **Recompute from the tool that owns the number.** Never from a grep, a summary, or another
   agent.
6. **Class, not individuals.** Identity is never resolved from a name plus an employer; follow
   the project's affiliation standard where one exists.
7. **Grade it hardest when it agrees with you.**
8. **Convergence counts only when the route differs.** Two agents reaching one conclusion over
   overlapping material is one source read twice, across model families too: read the outside
   consultant's stated route, not its verdict.

## Hard limits

- No subagent writes the project's evidence file. The arbiter PROPOSES rows; the write is the user's.
- No subagent commits or pushes. Ever. No AI attribution anywhere a collaborator can see.
- Subagent output dies at 64K tokens: packets near 45K characters, commentary fields of one or
  two sentences, incremental writes (append-as-you-go JSONL for anything at tier 3 or 4). Agents
  append prose after JSON: parse with a balanced-bracket scanner.
- The arbiter emits DECISIONS (`{idx, action, overrides}`) applied by a script; it never
  re-emits the corpus.
- Tier 3X sends material off your machine to another vendor. Ask the user before sending
  private or unpublished material. Stage a `--project` package in its own folder; never point it
  at a tree that holds private files.
- In `blind` mode the conclusion is withheld, and that is easy to break by accident. Reread the
  brief and ask whether the answer could be inferred from it.
- Parallel Bash calls share one working directory: absolute paths in anything that runs beside
  another call.

## What to measure next (the cells that rest on price or a single run)

Cheapest test first; each reuses a seeded set that already exists. Record resolved model ID,
effort, tokens, wall time, canaries caught per class, false flags, and the arbiter's overrules.

1. **Arbiter, opus high vs Fable high:** replay the 2026-10-22 arbitration from the saved refute
   outputs on Fable high, one agent, incremental DECISIONS; diff the DECISIONS files. About 200K.
   No escalation rule until this has run.
2. **`refute`, opus medium vs high:** one 2026-10-22 packet at medium; canaries per class and the
   overrule count with the same opus arbiter. About 200K.
3. **`refute-deep`, Fable high vs opus high on the same difficult-source packet** (a scope
   qualification, an attribution issue, a composite-figure error, hidden seeds, matched valid
   claims): count source-verified resolutions per completed packet. Only if Fable earns the lane,
   compare Fable medium with high.
4. **`verify`, haiku low vs sonnet low:** the ten 2026-11-04 locators copied by script plus three
   seeds (a one-character quote change, a 404, a 200 that resolves elsewhere). Under 100K.
5. **`reader`, sonnet low vs medium:** two held documents re-read at low; compare the AGAINST
   section and citation resolution with the medium reads on disk.
6. **`extract`, haiku low vs medium:** one packet with two seeded misfiled rows and the
   configured-vs-found control.
7. **`consult refute`, high vs xhigh:** one seeded document audit at high. Zero Claude tokens.
8. **Fan-out ceilings:** replay a passing workload at 1, 2, then 4 workers per tier and watch
   throttling; never repeat the five-opus or parallel-Fable pattern on purpose.

Thin everywhere: no haiku outcome is recorded at all (the 4M-token run names no model and was a
tier 0 violation); no Fable arbiter, no Fable claim-pool refute, no opus medium, no haiku verify
exists; the Fable subagent pool and the session pool are assumed to be one.

## Running it

- Invoke a roster agent with the Agent tool, `subagent_type` set to its name, `model` and `effort`
  set from the table, and a prompt that names the locator, the schema or the finding. A Workflow
  script (`workflow-authoring` skill) orchestrates many of them deterministically; this skill
  decides what each stage is allowed to do.
- Keep the project's own rules (its hard rules, grading scheme, disclosure boundaries) in the
  project's `CLAUDE.md`; agents read it. This skill never overrides a project rule.
- Record the run: seed, corpus stamp, kill rate per defect class, canaries caught, overrules, what
  the arbiter personally re-opened. Keep it with the project so the next session has it.

Lessons from runs: `reference/lessons.md` (added 2026-11-08).
