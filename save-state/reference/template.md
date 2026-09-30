<!-- Template for SAVESTATE.md. `savestate.py new` copies everything from the first heading
down and fills in the date. Replace every double-brace placeholder. Delete any section or row
that does not apply rather than leaving it empty: an empty heading reads as "nothing to report"
when the truth is "not considered". -->

# Save state: {{project}}

Last updated: {{YYYY-MM-DD HH:MM timezone}}. This session: {{one line on what it was for}}.
Previous save: {{savestates/SAVESTATE-....md, or "none"}}.

**Status: {{where things stand right now, in one line}}**

## Resume here

### Next actions, in order
1. {{a concrete action someone can start without re-deriving anything: the command, the file, the person}}
2. {{...}}

### Waiting on the user
- {{the decision}}. Options: {{A}} or {{B}}. Recommendation: {{which one, and why}}.

### State
| Piece | Where | Status | Verified how |
|---|---|---|---|
| {{piece of work}} | `{{path}}` | {{done, in progress, blocked}} | {{command, count or source; or "not verified"}} |

### Settled, do not re-propose
- {{decision}}. Decided {{YYYY-MM-DD}} by {{who}}: "{{their words}}". Why: {{reason}}.

### Traps
- {{a non-obvious fact that cost time}}. {{how to avoid it next time}}.

### Load next session
- Read, in order: {{files}}.
- Skills and tools: {{names}}.
- Check the live state first: {{what may have changed since this was written, and how to check it}}.

## This session, {{YYYY-MM-DD}}

### What was asked, verbatim and in order
- "{{the request, in the user's words}}"

### What was done
- {{result}}. Evidence: {{path, count, commit, URL}}.

### Decisions and the reasoning behind them
- {{decision}}: {{why, including what was rejected and why}}.

### Wrong turns and corrections
- {{what was believed or done}}. {{what showed it was wrong}}. {{what changed as a result}}.

### Not verified, or at risk
- {{claim or result not yet checked}}. Check with: {{how}}.

### Only the user can carry this forward
- {{an attachment that exists only in the chat, a credential, a decision made outside the session}}.
