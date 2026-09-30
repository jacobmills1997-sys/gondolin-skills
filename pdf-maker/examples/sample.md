# Branch Hours Review

A fictional brief that exercises every feature the builder supports. `mkpdf.py selftest` builds
it in each theme and checks the output, so keep the marked sentences intact when editing.

## Summary

Weekday evening visits fell for three years running while Saturday mornings grew. This brief
sets out the counts, **what they do and do not
support**, and a staffing change to test for one quarter. It states *one claim with
**a bold phrase inside italics*** to prove nested emphasis renders.

This sentence makes a claim that needs its source.[^first] A second note supports the
counts table.[^second] The first note is cited again here.[^first]

> "Hours should follow the people who use the building, not the other way around."
> A quotation, set as a block so it reads as verbatim evidence.

## Where the numbers came from

Door counters at all four branches, exported monthly. Bracketed markers such as [EV-0081]
and [17 U.S.C. 107] point at the underlying records; `--mark-sources` sets them small.
A bare link also works: https://example.org/branch-hours/2026/door-counts.csv

| Branch | Weekday evening | Saturday morning | Change |
|:-------|----------------:|-----------------:|:------:|
| Central | 1,240 | 2,015 | +62% |
| Eastside | 610 | 1,122 | +84% |
| Harbor | 455 | 498 | +9% |
| `North-02` | 380 | 741 | +95% |

Definitions used in the counts:

Evening
: Entries between 17:00 and 20:00, Monday to Thursday.

Morning
: Entries between 09:00 and 12:00 on Saturday.

## What to test

1. Move one evening shift per branch to Saturday.
2. Keep Central's evening hours as a control.
   - Two-space indented items nest correctly.
   - So does a second one.
3. Review after one quarter.

- [x] Counts exported and checked against the monthly totals
- [ ] Staff consulted on the shift swap
- [ ] ~~Close Harbor on Mondays~~ (dropped: no evidence for it)

<!-- pagebreak -->

## Appendix: reproducing the counts

The export script is short. Code keeps its markers verbatim, so the leak check has to tell
these apart from a real leak:

```python
def total(rows, **kwargs):
    # sum the door counts for one branch
    return sum(r["count"] for r in rows)
```

![A small bar figure](figure.svg)

[^first]: The footnote text lands at the foot of the page that cites it. Door counter
    exports, January 2024 to December 2026.
[^second]: Monthly totals, with the known outage in March 2025 excluded.
