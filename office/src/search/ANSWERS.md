# Search: the engine, and answers later

- `collect({ project, home, now })` makes flat entries with the office's own readers. It writes nothing and blanks what
  looks like a key or token (a guess by shape and by the word before it, not a guarantee).
- `buildIndex` and `search` find words, small spelling mistakes, endings, days and agent names. Every word asked for has
  to be found, so a question the records do not answer gives nothing, and `searched` says what was looked at.
- `where.view`: agents, needs, doing, planned, stuck, finished, unsure, next, handovers, budget, spend, decisions, rules,
  progress, helpers, stopped, records. `where.ref`: the agent's id, the file (with line) or `card/entry`.
- `answerer()` gives null. A later answerer gets the question and the hits only, runs the person's own tool only when
  they have said yes to that, cites the hit ids it used, and gives null when the hits do not answer.
