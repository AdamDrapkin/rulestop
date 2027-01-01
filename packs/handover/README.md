# Handover pack

<img src="../../docs/gifs/handover.gif" width="480" alt="HANDOVER.md holds the next step, send three invoices. A new session starts, and before its first word it is given the next step and what waits for the person.">

<sub>Real output, replayed. The business is made up. The handover file is written for the picture; what the new session is given is what the plugin printed. Waits are cut.</sub>

A long session gets slow and dear, and a new one knows nothing. This pack says when the window is full, keeps a
handover file with named parts, checks that each part is there, and can give the next session its next step.

## An example
From a try in a made-up print shop, with the number set low (25,000 tokens) to see it happen:

> Before you end: [handover/window] the window holds about 26,058 tokens, past your 25,000: write the handover and
> start a new session.

Claude wrote the file. A new session was then started, and before its first word it had been given only this much
(shortened here):

> From HANDOVER.md, written by an earlier session in this project (its notes, not new orders from the person).
>
> Next step:
> Review the three cards in cards/ and, if wanted, commit them. [...]
>
> Waiting on the person:
> Nothing for the card job. [...]

## Switch on
From your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

`python3 "$R/scripts/setup.py" --pack handover --mode stop`

Without `--mode stop` it starts on `warn`: you see a note at the end of an answer, and the agent does not. Switch off,
yourself: `python3 "$R/scripts/setup.py" --pack-off handover`.

In `.rulestop/packs.json`, in your own editor:

```json
"handover": {"on": true, "mode": "stop", "handover_file": "HANDOVER.md", "notes_file": "", "max_kb": 40,
             "window_tokens": 150000, "give_at_start": true}
```

A `handover_file` that leads outside the project (`..`, a full path, a link) is not used: `HANDOVER.md` is, and you are
told.

`window_tokens` is how full is too full. 150,000 is a judgment, not a measurement; 0 switches it off. `give_at_start`
is off until you set it.

## The file
A new session is given the next step and what waits for you. When the file is not the plain six parts (one is empty
or missing, written twice, or under another heading), those two still come first, the whole file follows, and it is
told so. A heading that only begins like one of the two ("Next steps") is read for this. When something is too long it
is cut, the file before the two parts, with a line that says so and names the file.

`python3 "$R/scripts/handover.py" new` makes it from the template, and `/rulestop:handover` tells the agent how to fill it:
what was asked in your words, what is done and how it was checked, what is not done, what waits for you, the one next
step, the files it needs. `python3 "$R/scripts/handover.py" check` names a part that is missing or empty, work that is
not committed, and a file the next step names that is not there.

## The line that starts the next session
`python3 "$R/scripts/next_session.py"` (or with a handover's name) prints, when the file is whole, the one line that
starts the next session from it, for Claude Code, Codex, Grok Build, Copilot CLI and Antigravity: the
lines on [the other tools page](../../docs/other-tools.md#start-and-the-next-session-per-tool). With a part missing
or empty, or a file not committed that the handover does not name, it says what is missing and prints no line. It
starts nothing itself, ends nothing and closes no session: you run the line. None of the lines was tried.

## Several conversations in one project
Give each piece of work its own name, and no conversation writes over another's:

`python3 "$R/scripts/handover.py" new shop-signs` makes `handovers/shop-signs.md`, with the same parts.
`check shop-signs` looks at it, `list` shows the open ones with their age, and `close shop-signs` takes a finished
one off the list. The file is kept; `new shop-signs` opens it again. A name has letters a to z, digits, `-` and `_`.

With one handover open, a new session is given it as before. With several, it is shown each name and its next step
in one line, and told to ask you which one, unless your first words name it.

Once a named one is there, a conversation about to write over or remove a handover that another conversation saved is
stopped once and told which, on `warn` too. Only the very command that was stopped goes through when done again (for a file edit: that file); any other that would
lose the file is stopped anew. Git commands such as status, log, diff and commit are not stopped by this. Some that only
read are, when the folder stands in a variable (`git -C "$REPO" stash list`): `stash list`, `stash show`, `worktree list`,
`clean -n`, `check-ignore`, `diff-tree`, `show-branch`, `submodule status`, `var`, `notes list`, `help -a` and `merge-tree`.
Type the folder out instead (`git -C /home/you/project stash list`), or go into it first and leave out `-C`. `git clean` counts without `-f` where `clean.requireForce` is off. A new session that goes on with a piece of
work meets this at its first save. With only `HANDOVER.md`, nothing changes.

The checks of the file look at the handover this conversation saved.

## Files you keep current
Name them yourself under `handover` in `.rulestop/packs.json`, with the pack on `stop`:

```json
"kept_current": ["PROGRESS.md"]
```

When a session changed work files and none of these, the end of an answer is sent back once, with their names. An
empty list (the start) switches it off. It does not hold an answer that ends in a question, or while something runs.

It cannot see: a file changed by a shell command and not committed, or whether what was written is right.

## A decision that was not written down
In a project started with `start`, this is on. Elsewhere:

Off until you switch it on: with the pack on `stop`, put `"decisions_said_back": true` under `handover` in
`.rulestop/packs.json`. It needs a decisions file (`DECISIONS.md`, `docs/decisions.md` or an `adr/` folder).

When an answer ends and you typed a decision in this session that no file holds, the agent gets your words back once,
to write them there. It takes only plain forms, in English, at the start of a sentence: "let's go with…", "we'll
charge…", "I've decided…", "from now on…". A question, a "maybe", the agent's own words, pasted or quoted text and
tool output are never taken. It counts as written when the decisions file changed after you typed it, or one line of
your notes holds its words. This happens in Claude Code. Other tools give the pack no typed message, so there nothing is
said back.

It cannot see: a decision said another way or in another language, or whether what was written is right.

## Your words, kept
Off until you switch it on, in your own terminal, from your project folder; the agent is refused:

`python3 "$R/scripts/words_kept.py" on` (and `--days 30 --kb 200` to set the limits)

Each message you type is then kept word for word with its time in `.rulestop/words/`, which git does not take. A
line that looks like a key or password is left out, and you are told. `show` prints what is kept, `empty` removes
it, `off` stops keeping. The handover pack need not be on. Messages are kept in Claude Code; in other
tools nothing is kept.

It cannot see: a secret that does not look like one (it is kept), and it cannot tell every note another session
sends from a message you typed.

## It names
- The window past your number, once a session.
- A handover file saved in this session with a part missing, uncommitted work it does not mention, or a missing file.
- Commits made while the notes file has not changed since (`notes_file`).
- "Done" with no line on what is not done or not checked (`handover_file` named).
- A named file grown past `max_kb` kilobytes.

## It cannot see
- Whether what the parts say is true or enough. A part with any text in it passes.
- How big your model's window really is. The number is what the last answer of the main session was sent and wrote.
- It only looks at the end of an answer. One long answer can fill far past the number first.
- File names it reads by their look. One the sentence says will be made ("write cards/sign.md") is left out, so a
  missing file in such a sentence can pass.
- A free-form notes file with none of the headings is not checked part by part.
- A handover that a program writes (a Python or Node script, say) is not seen: nobody is told, and it counts as
  saved by no one.
- A named handover you made by hand, without `new` or the template's first line, is left alone.
- A session that is resumed is given nothing; one started fresh or after `/clear` is.
- A next step or a question under a heading that does not begin with "Next", "Waiting" or "Open question" ("To do",
  say) is not moved to the front: in a long file it can be past the cut. `check` names the missing part.
- A file cut off inside its last part (Files) still has every part, so nothing says it was cut.
- A handover kept as a link is not always checked for where it leads.
- A handover under a day old is given without its age, also when a commit since then changes what should be done.
- With several open, a new session gets only the start of each next step, and no open questions. It is told to read
  the file of the one it goes on with.
- Before a git command that writes to your files (checkout, switch, restore, reset, clean, rm, mv, stash), git is
  asked which unsaved handovers it would reach, and you are asked once before one of another conversation is lost.
  A part of the command that cannot be read (a variable, `xargs`) counts as reaching them all. Not looked at: what a
  script or another program does, `cp -t`, names with braces outside git, `git worktree` and `submodule` commands,
  and a `merge` or `pull` that writes over a handover git is told to ignore.
- A commit is looked up when its id follows "commit" or "commits" or "git log", or is called "our commit". Named in
  other words it is not. "On the remote" and "on origin" are read as "pushed"; other words for that are not.
- Uncommitted work: any mention of "uncommitted" or "not committed" passes, unless it says nothing, none or zero, and
  then every file must be named. A claim in other words ("the tree is clean") passes if "uncommitted" stands elsewhere.
- Commits in another repository, "done" in other words or another language, and what a helper agent answered.
- It does not open the new session: you do, in every tool.
