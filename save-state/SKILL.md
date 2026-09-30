---
name: save-state
description: Save and resume work across sessions with a SAVESTATE.md file, so a new session, a different model or a colleague picks up exactly where the work stopped, with nothing re-derived and nothing settled re-argued. Use when the user says save state, savestate, checkpoint, handoff, wrap up, or we will pick this up later; before a long background job, a model switch or the end of a session; and at the start of a session when the user says read save state, resume, load the save, where were we, or pick this up. Records status, next actions, decisions in the user's own words, wrong turns and corrections, traps, and what is verified versus assumed.
---

# Save state

A save state is the file a cold reader resumes from: the next session, a different model, or a
colleague who never saw the conversation. It has one job. Nobody re-derives what is known,
re-argues what is settled, or repeats a mistake already made.

Helper: `scripts/savestate.py` (paths are relative to this skill's folder; run it from the
project directory). Template: `reference/template.md`. A filled example: `reference/example.md`.

## Save

Triggered by "save state", "checkpoint", "wrap up", before a long background job, before a model
switch, and at the end of any session with work worth keeping.

1. **Follow the project's convention.** `python3 scripts/savestate.py find` lists the save files
   and names the convention in use: one living `SAVESTATE.md`, dated files
   (`savestate-2026-03-12.md`), or a `RESUME.md` that points at the save. Keep whatever exists.
   The steps below are the default for a project without one.
2. **Print the mechanical facts, do not type them.** `python3 scripts/savestate.py snapshot`
   gives the time, the git branch and commit, uncommitted changes, and the files changed since
   the last save.
3. **Keep the previous save.** `python3 scripts/savestate.py archive` copies it into
   `savestates/` and prints the path to link as "Previous save". For a first save,
   `python3 scripts/savestate.py new` writes the template with the date filled in.
4. **Write it.** Rewrite "Resume here" so it is the complete current state on its own. Write
   "This session" fresh, covering only what happened since the last save. Delete sections that
   do not apply; never leave a placeholder or an empty heading.
5. **Lint it.** `python3 scripts/savestate.py check SAVESTATE.md` fails on leftover
   placeholders and anything that looks like a secret, and warns on relative dates, a missing
   status line, a missing Next section, and a file too long to read in one pass. Fix all of it.
6. **Tell the user in three lines:** where the file is, the status line, the first next action,
   and anything only they can carry forward.

## Resume

Triggered by "read save state", "resume", "where were we", "pick this up", or a new session in a
project that has a save.

1. `python3 scripts/savestate.py find`, then read the newest save. If it is flagged large, read
   "Resume here" first and the rest only as needed. If it names another file to read first, read
   that first.
2. Load what "Load next session" lists: files, skills, tools.
3. **Verify before acting.** A save state is a claim about the past. Check whatever you are about
   to rely on: the git commit and branch, the files named in State, deadlines against today's
   date, and anything outside the project that may have moved (a pull request, a published page,
   a running job, a reply someone owed).
4. **Report back in a few lines:** what you loaded, where things stand, anything that changed
   since the save, the next action you propose, and any decision waiting on the user. Then carry
   on, unless the save says the user decides first.

## What a good save contains

- **Status first.** One bold line: where things stand. A reader who stops there is not misled.
- **Next actions a stranger can start.** Ordered, concrete: the command, the file, the person.
  "Continue the analysis" is not an action.
- **The user's direction in their own words.** Quote the instructions that set scope or
  direction. A paraphrase is where drift enters.
- **Settled means settled.** Record who decided what, when, and why, under "do not re-propose",
  so the next session does not reopen it.
- **Wrong turns and corrections are content, not embarrassment.** What was believed, what showed
  it was wrong, what changed. Include your own errors plainly. A save without them sends the next
  reader down the same wrong turn.
- **Verified versus assumed, with evidence.** Say how each claim was checked (command, count,
  source), or say it was not. "Done" with no evidence is an assumption.
- **Traps.** The non-obvious facts that cost time: a tool that exits 0 on failure, an export that
  silently drops rows.
- **Pointers, not copies.** Link the file that holds the detail; do not paste it.
- **Absolute dates.** "Tomorrow" means nothing to a reader three weeks later. Write 2026-03-13.
- **What only the user can carry forward.** Attachments that exist only in the chat,
  credentials, decisions made elsewhere. Name them.
- **No secrets.** Say where a password or token is stored, never the value.

## Size and scope

- "Resume here" stays short enough to read in one pass, roughly 150 lines. Past about 60 KB the
  lint warns: archive the older sessions and keep the live file to the current state plus the
  latest session.
- One save per body of work. A project with separate strands can keep one save each, with the
  entry point naming them.
- A handoff to another person is a save written for a reader with none of the context: expand
  abbreviations, link every file, and say who decides what.

## What to avoid

- A conclusions-only summary. The reasoning, the rejected options and the corrections are what
  stop the next reader repeating the work.
- Narrating the session in order. Organize by what the reader needs: state first, history last.
- Restating what the last save already said. Link it.
