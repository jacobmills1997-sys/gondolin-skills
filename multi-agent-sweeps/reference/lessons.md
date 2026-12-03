# Lessons from runs of the standard

One entry per recorded failure or verified method, and how to apply it.

- **"Multi-agent" means dispatch, tier 0 included.** When the user asks for a multi-agent job, the
  orchestrator does not run the scripts itself: an agent runs them. Orchestrator work is briefs,
  corpus stamps, packet compilation, dispatch, reading the arbiter, and the final ledger write.
- **Specify the locator unit in every reader brief.** Three readers numbered article paragraphs, one
  numbered lines of its text file, one counted body paragraphs. 27 of 127 claims then failed the blind
  verify at the stated line while the quotes were verbatim. Say "the 1-based line number in text.txt"
  and nothing else.
- **A `<p>`-only extractor loses body text on some sites.** Two independent extractors dropped the same
  sentence; it was in the raw HTML three times. Before calling a quote absent, grep the HTML. A reader
  may also append its own bracketed note to a "verbatim" field; compare after stripping.
- **Amended records can be counted twice.** Some public APIs return superseded filings beside their
  amendments (FEC Schedule E needs `most_recent=True`). Naive sums ran 10 to 39 percent high. Same-key
  duplicates can remain even then; report both figures as bounds.
- **A missing name is a controlled null only if the instrument could have shown it.** A subcontractor
  paid through another vendor never appears as a payee. Search memo and purpose fields too.
- **Seeded controls go stale as evidence lands.** Three of seven matched-valid controls were wrong by
  the time the refute pass ran. Build controls from the arbiter's amended rows, or expect the
  false-flag count to overstate the specificity problem.
- **Forbid bot-wall workarounds in so many words.** An agent told not to "route around" paywalls still
  changed its user agent at a Cloudflare wall. Every research brief carries: "At any Cloudflare,
  DataDome, Anubis or 403 wall, record the URL and status and move on; never change the user agent or
  fetch a cached copy." Treat any datum obtained past a wall as tainted. Hand walled sites to the user.
- **Blind consult: strip the framework and the handoff from the package.** Both carried a working
  conclusion; only raw reads and records kept the read blind. Recompile the package at send time, or it
  misses the last collectors' reports.
- **Arbiter in two passes works.** Pass 1 drafts rows from raw reports with the orchestrator's readings
  withheld; refute attacks the drafts with canaries; pass 2 rules on every flag and reports overrules.
