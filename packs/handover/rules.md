# Handover rules

- notes: after commits, the notes file named in "notes_file" is brought up to date.
- done: with "handover_file" named, "done" comes with a line saying what is not done or not checked.
- size: the named files stay under "max_kb" kilobytes, because every session reads them again.
- window: past "window_tokens" the handover is written and a new session started.
- parts: the handover file has what was asked, what is done and how it was checked, what is not done, what waits for the person, the one next step and the files.
- uncommitted: work that is not committed is named in the handover.
- next-step: every file the next step names is there.
- git: a commit, a push and a finished file that the handover names are there in git or in the folder.
- taken: before a conversation writes over a handover that another one saved, it is told once.
- decision: with "decisions_said_back" on, a decision the person typed that no file holds is written into the decisions file.
- kept: with "kept_current" files named, a session that changed work files and none of them is told once.
