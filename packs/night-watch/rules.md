# Night watch rules

- still: a session that did nothing for the idle minutes, with a ticket open that waits for nobody, is told once through the person's own command (scripts/watch.py).
- proof: the watch plants a fault and follows it to the end: by hand with --prove, by itself at its start and once a day.
- dead: a watch that was started, was not stopped and has not looked for five minutes is named by the doctor and at a session's start.
