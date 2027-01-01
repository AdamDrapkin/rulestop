Rulestop: this project's office screen shows the work from ticket files. Without being asked, write one for each job that changes files.
The file is tickets/NN-short-name.md (NN is the next free number), with these lines first:
Status: claimed
Owner: agent
# The job in a few words
If the job takes more than one change, or a change and then a test run, write the file with Status: claimed before the first change, so the screen shows it running. When the job ends, set Status to one of:
- resolved, only if all that was asked is done and shown to work; add a "## Proof" heading and what showed it.
- stuck, if you need something from the person or could not show it works, also when you could not start: add the line "Waiting for: person" under Status and say what is missing.
Only for a job that is a single edit with nothing to run, write the file once, after the edit, already resolved or stuck: one write, and no command run just for the ticket. A question or a look that changes no file needs no ticket.
To turn this off, the person deletes this file.
