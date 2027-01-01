# Tickets pack

<img src="../../docs/gifs/tickets.gif" width="480" alt="The agent is asked to close a ticket and edits its status to resolved. Edit stopped: tickets/proof, nothing is written under Proof.">

<sub>Real output, replayed. The business is made up. The request and the action are written for the picture. Waits are cut.</sub>

Work that is only said in a chat gets lost, redone or called finished. This pack asks for a ticket: one small file
that says what is wanted, who has it and what will show it is done.

The habit of writing work down as tickets comes from [Matt Pocock's skills](https://github.com/mattpocock/skills).
The checks here are our own, and no text of his is copied.

## Switch on
From your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

`python3 "$R/scripts/setup.py" --pack tickets --mode stop`

Without `--mode stop` it starts on `warn`: you see a note, and nothing is held. Switch off, yourself:
`python3 "$R/scripts/setup.py" --pack-off tickets`.

**Two of its notes come on `warn` too**, and also where `start` set the pack up: "work left" (`tickets/work-left`, a
ticket this session claimed is still open) and "old news" (`tickets/old-news`, "it is running" with nothing looked
at). On `warn` they hold nothing. To stop seeing them, switch the pack off with the `--pack-off` line above; that
switches off its other checks as well, and there is no switch for these two alone. To have them hold the answer
instead, use `--mode stop`.

## A ticket
`tickets/01-price-page.md`:

```markdown
Status: claimed
Owner: ann
Limit: one hour
Blocked by: none
Waiting for:

## Goal
A page with the prices.

## Files
pages/prices.md

## Done looks like
The page shows every price.

## May not
Change the prices.

## Thought through
A printed card beats a painted one: it can be redone.

## Proof
```

`Status` is open, claimed or resolved ("done", "finished" and "complete" count as resolved when no other word follows
them on the line, "in progress" as claimed). `Waiting for` is empty, or `person` when only you can go on. Tickets in
`.scratch/*/issues/` are read too. The pack never writes a ticket. An `Owner` of none, nobody, unassigned, TBD or n/a
is no owner. `Blocked by` may be a list on the lines under it: every line there that begins with a number is a
blocker, and so is a line that names a ticket, whatever its label.

## What it does
- **No helper without a ticket.** A helper agent starts only when its order names a ticket (its file, or "ticket 1")
  that is claimed, has an owner and is blocked by no open ticket. A ticket the order gives as the helper's own ("Your
  ticket:", "Do tickets/...") has to be ready, also when a ready one is mentioned beside it. So a resolved ticket is
  set back to claimed before work on it is given again.
- **A job sheet first.** That ticket has a goal, the files, a limit, what done looks like, what it may not do and
  what was thought through (a small order that only reads needs none of that last). The
  refusal names only what is missing. Comments and `{{placeholders}}` do not count as words.
- **No finish without proof.** Setting a ticket to resolved, closed, done or finished needs words under `Proof`, also when
  a connected tool writes it. Sub-headings and the marks of an empty code block are no words.
- **No unfinished ticket out of sight.** `rm`, `mv`, `git rm` and `git mv` may not take a
  ticket that is not resolved and has no proof out of the ticket folders. Renaming it there is let be. So a dropped
  ticket cannot just be deleted: write under `Proof` who said to drop it and why, then remove it.
- **A second opinion, off until you set it.** With `"verdict_before_merge": true` in `.rulestop/packs.json`, a merge
  into the main branch needs `tickets/01-verdict.md`: first line `PASS` and nothing else on it, then a `By:` line that is not the ticket's
  owner. **Names are taken at their word:** nothing checks who wrote the line, and the builder's own session can write
  the file. The ticket is told by a number in the branch name (`ticket-1-sign`), else by the ticket files the branch
  changes, else by what this session claimed. So merge by branch: `gh pr merge 7` and a connected merge tool name no
  branch and are refused when the pack is set to stop (noted on `warn`), unless this session claimed the ticket.
- **No stopping with work left.** A turn that changed a file does not end while a ticket this session claimed is open
  to work on. It is named, at most twice in a row without a change to any file. Set it to resolved, or
  `Waiting for: person`. Off at first: the pack starts on `warn`, which notes it and holds nothing; to have the turn
  go on, switch it on with `--mode stop` (above). A question or request to you, a short answer, a turn that
  changed nothing and a turn that only ran tests are let be.
- **No old news.** "It is running", "it has finished", "it is merged" or "it is live", with nothing looked at since
  you last spoke, is told once to look. Also "online", "completed", "in progress", "done" or "ready", said of a named thing
  (the server, the job, the report). A command that only prints or waits (`echo`, `sleep`) is no look. Whether a look was at
  the thing said cannot be told, so any other look counts and nothing is held for it. It stays quiet when the Honest
  reports pack speaks about the same reply.

## Which helpers need no ticket
A kind that only reads (`free_kinds`: Explore, the Claude Code guide, the status line setup, the money keeper), or an
order of at most `small_order_chars` characters (600) that starts by asking to find, read, list, check, review or explain
and asks for no change. A word such as change, edit or fix counts as asking, also in "change nothing" or "change no files"; after "do not", "don't", "never", "without" or "no need to" it does not.

## It cannot see
- Whether a ticket's words are true, or whether the proof proves anything. "TODO" counts as words.
- **Two agents on one ticket.** A second helper can be started on a ticket that another is working on, and any
  session can write its own name over `Owner`. Nothing checks either: the same work can be done twice, one over the
  other. Give a ticket to one at a time.
- A ticket taken away by `find -delete`, `xargs`, a script, PowerShell, a redirect or `git checkout`, `reset` or
  `clean`.
- An order that names an unfinished ticket that is not ready is refused, also where it only says "see ticket 3" or
  "leave ticket 3 alone". Leave the number out, or finish what that ticket waits for. A helper that only reads is let
  through when another ticket in the order is ready.
- A ticket taken out or moved through a connected tool is not seen.
- A ticket binned with `trash` or emptied with `truncate`.
- Proof, when a shell command holds a "## Proof" line of its own anywhere, also an empty one or one in a commit
  message: that command is not checked. A connected tool that moves a file onto a ticket, or holds its text in a
  field with another name, and `awk` into a new file that is then moved, are not seen.
- A ticket claimed through a connected tool, for the stop at the end of a turn. Any "Waiting for" with the letters
  "person" in it lifts that stop.
- With the second opinion: "@ann" or "the builder, ann" is read as someone other than ann, and with an empty `Owner`
  any name passes.
- A file written whole with Windows line ends can be refused although its proof is there.
- "Status: done by Ann", "done and merged" or "done Review": a word behind "done", "finished" or "complete" is let pass.
- A ticket finished by a script (`python3 -c ...`), or by `sed` over a list from `xargs` or `find`. `sed`, `perl -i`,
  `echo` and a heredoc that name the ticket, also as `tickets/*.md` or after `cd tickets`, are seen, and so is a
  finished file put onto it with `cp` or `mv`.
- A blocker that says "done?", "done - no, reopened" or "finished half of it" counts as finished.
- A helper started by a tool whose name Rulestop does not know, or by a script. Known: Claude Code's Task, Agent, Workflow
  and a message that wakes a finished helper, the other tools' own helper tools, and lines such as `claude -p` or `codex exec`.
- A small order that changes something in words it does not know.
- A ticket claimed before this session, or by a shell command, for the stop at the end of a turn, unless `Owner:` is
  the session's id.
- A verdict given before the last change to the work.
- Other ways onto the main branch, with the second opinion on: `git push origin work:main`, `git fetch . work:main`,
  `git branch -f main`, `git checkout -B main`, `git switch -C main`, `git update-ref`, `rebase`, `reset --hard`,
  `cherry-pick`, files or a patch taken from the branch and then committed, `gh api`, a git alias, `xargs`, a script, a
  website set to merge by itself, and its merge button. To hold those too, protect the branch where the repository lives.
- Work that names no ticket, merged by a session that claimed one: that ticket's verdict is the one read.
- A merge in this project by a session that was started in a folder where Rulestop is not set up.
- Old news without a record of the session: tools other than Claude Code are told nothing. Other words, other
  languages, and "done" said of "it" or "everything", are not looked at.

## Not finished

This part failed its check and is in unfinished.

Each was tried through the project's hook with ticket 3 unready and the line "Ticket: tickets/01-sign.md" in the order.

A helper's order is read as naming ticket 3 when it says:
- `ticket 3` (any capitals), `ticket 03`, `ticket #3`, `Ticket #03`
- the same with two spaces or a line break between the word and the number
- the same before a full stop or a comma, or inside brackets, quotes, code marks or bold around both words: `(ticket 3)`, `"ticket 3"`, `` `ticket 3` ``, `**ticket 3**`
- the words inside other words of the sentence, such as `support ticket 3`
- the file's name: `03-lamp.md`, `tickets/03-lamp.md`, `./tickets/03-lamp.md`, `@tickets/03-lamp.md`, in code marks, or as the target of a link

Not read (tried, the helper started):
- marks or a sign between the word and the number: ``ticket `3` ``, `**Ticket** 3`, `ticket-3`, `ticket_3`, `ticket: 3`, `ticket no. 3`, `ticket number 3`
- the plural and lists: `tickets 3`, `tickets 1 and 3`, `tickets 1, 3`
- the number alone: `#3`, `Ticket: #3`
- the file's name without `.md`: `03-lamp`, `tickets/03-lamp`, `tickets/03`

This list is what was tried, not every form there is. Shell commands that take a ticket away were not retried here.

- Taking an unfinished ticket away is not always seen: a git command run from inside the ticket folder passes with nothing said.
- A delete made by a search tool, by a list handed on to a delete or move command, or by a short program also passes.
