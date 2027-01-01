# Tickets rules

- start: a helper agent is started only when its order names a ticket that is claimed, has an owner and waits on no open ticket.
- job-sheet: that ticket has a goal, the files, a limit, what done looks like, what it may not do and what was thought through.
- proof: a ticket is set to resolved only with words under Proof, and an unresolved one is not moved out or removed.
- verdict: with verdict_before_merge on, work is merged into the main branch only with a PASS by someone who is not the ticket's owner.
- work-left: a turn does not end while a ticket this session claimed is open to work on.
- old-news: "it is running, finished, merged or live" is said after a look in the same turn.
