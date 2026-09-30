# House rules the validator enforces

**Every source is called at least once.** A published piece shipped with a listed source never
cited in the text, leaving a claim about a million separated children uncited. `check` fails on
any orphan.

**Every claim is graded.** A = primary document or on-record recording with a date. B = secondary,
corroborated. C = inference, absence of evidence, or a single unverified source. Ungraded facts
and quotes fail.

**Quotes are verbatim or they are not quotes.** Set `verified: false` until checked against the
source itself; `check` warns until it is true. Verify against the source, never against a summary
of the source, and never against a search-engine snippet.

**Guards sit beside the claim they defend.** Not pooled at the end. An objection and its rebuttal
travel as one unit under compression, and a pooled guard section is the first thing a word limit
eats, which orphans every rebuttal from its objection.

**No em dashes in audience-facing fields.** `safe_form` and `angle` are paste-ready, so `check`
warns on em dashes there. The rest of the compendium is internal and exempt.

**Effect, not intent** — except where the subject states its own purpose in its own adopted text.
Quoting a published strategy is citation, not mind-reading. Imputing motive to people is the thing
the rule actually bars.

**Class, not individuals.** Formation-level claims. Quoting a public figure's public words is
legitimate; characterizing a named person is not.

**State the range on a borrowed framework.** When a framework comes from a field studying an
extreme (genocide, war, collapse), say on first use what transfers and what does not.
