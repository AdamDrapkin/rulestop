# Door keeper rules

- command: what only the person can answer is one line under "## Open" in QUESTIONS.md (make the file if it is missing); at the end of an answer each new line runs the person's own command once.
- window: with "no_window": true, a command that would open a browser window on the person's screen is not run.
- writer: a change by the file tools to a file listed under "writers" is stopped for a role not named for it when the pack is set to stop, and a command is then asked about when the file's name stands in it. On warn, the setting it starts on, both go through with a note. Not every change is seen.
- shape: with rules under "shape", an answer that breaks one is sent back once.
- question: with "question_first" in "shape", a question to the person stands in the first three lines or under "## Open".
- waiting: with "open_work" in "shape", an answer does not say it waits or goes on while nothing runs.
