# Save state: newsletter-migration

Last updated: 2026-03-12 18:40 PDT. This session: moved the subscriber list and rebuilt the
welcome sequence on the new platform. Previous save: savestates/SAVESTATE-2026-03-10-1715.md.

**Status: list imported and verified (4,812 of 4,812); welcome sequence built but NOT sent to a
test inbox yet. Nothing has gone to real subscribers.**

## Resume here

### Next actions, in order
1. Send the welcome sequence to the test inbox: `python3 tools/send_test.py --sequence welcome`.
   Check all three emails arrive and the unsubscribe link resolves.
2. Re-run the bounce import once the old platform's export finishes (queued 2026-03-12 18:05;
   they said up to 24 hours): `python3 tools/import_bounces.py exports/bounces.csv`.
3. Only after 1 and 2: schedule the announcement for the date in "Waiting on the user".

### Waiting on the user
- Announcement date. Options: Tue 2026-03-17 or Thu 2026-03-19. Recommendation: Thursday,
  because the bounce import in step 2 may not land before Monday and a send on dirty data
  hurts deliverability for weeks.

### State
| Piece | Where | Status | Verified how |
|---|---|---|---|
| Subscriber import | `exports/subscribers.csv` | done | row count 4,812 = old platform's dashboard figure; 20-row spot check of tags |
| Welcome sequence | platform, "Welcome v2" | built | not verified: no test send yet |
| Bounce list | `exports/bounces.csv` | blocked | export still processing on the old platform |
| DNS (SPF, DKIM) | registrar | done | `dig TXT` output saved in `notes/dns.txt` |

### Settled, do not re-propose
- Keep the old platform live until 2026-04-01. Decided 2026-03-10 by the user: "Nobody gets cut
  off mid-month, even if we pay twice." Why: the paid tier bills monthly and three partners
  still post through it.
- Double opt-in stays off for imported subscribers. Decided 2026-03-11 by the user: "They already
  confirmed once. Asking again loses a third of them."

### Traps
- The old platform's CSV export silently drops subscribers whose name contains a comma unless
  you choose "quote all fields". The first export was 4,797 rows, 15 short; nothing warned.
- The new platform's API returns 200 on a duplicate import and skips the row. Count after every
  import; never trust the response code.

### Load next session
- Read, in order: this file, then `notes/dns.txt` if touching email authentication.
- Check the live state first: has the bounce export finished (old platform, Exports page)? Has
  anyone edited "Welcome v2" in the platform since 18:40?

## This session, 2026-03-12

### What was asked, verbatim and in order
- "Import the list and make sure nobody falls through."
- "Rebuild the welcome emails but don't send anything real."
- "Save state, I'll pick the date tomorrow."

### What was done
- Imported 4,812 subscribers with tags. Evidence: platform count 4,812; `exports/subscribers.csv`
  4,812 data rows.
- Rebuilt the three-email welcome sequence as "Welcome v2", copy unchanged from the old platform.

### Decisions and the reasoning behind them
- Re-exported with "quote all fields" rather than patching the 15 missing rows by hand: a patch
  would fix this list and leave the next export broken in the same way.

### Wrong turns and corrections
- I first reported the import as complete at 4,797 rows. The old dashboard said 4,812. The gap
  was the comma bug above; the re-export fixed it. The earlier "complete" was wrong.

### Not verified, or at risk
- Welcome sequence rendering in Outlook: not tested. Check with the test send in step 1.

### Only the user can carry this forward
- The announcement copy is in the user's email draft, not in this project. It needs pasting in
  before step 3.
