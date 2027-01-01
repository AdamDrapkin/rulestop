# Door keeper

<img src="../../docs/gifs/door.gif" width="480" alt="A question about which address to send from is in QUESTIONS.md. The command you set, notify.py, is run with that line. When the next answer ends it is not told again, and the line stays in the list.">

<sub>Real output, replayed. The business is made up. The answer, the list and the captions are written for the picture; what your command was given is what the plugin passed to it. Waits are cut.</sub>

What waits for you is in one list, `QUESTIONS.md`, under `## Open`. When the agent finishes an answer and the list has a
new line, one command of yours is run, with that line's words and nothing else: a desktop notice, or a script of
yours. There is no service, account, address or key of ours in it.

Switch on, from your project folder: `python3 "$R/scripts/setup.py" --pack door` ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)). It is off unless you do.

Then set the command yourself, in your own editor, in `.rulestop/packs.json`. The agent is refused changing that file.
A command typed there does not run until you approve it on this computer: the next answer names the line to run
(`setup.py --approve-command`, in your own terminal).

| System | `"command"` |
|---|---|
| macOS | `"osascript -e 'on run a' -e 'display notification (item 1 of a) with title \"Waiting for you\"' -e 'end run'"` |
| Linux | `"notify-send 'Waiting for you'"` |
| Windows | `"py -3 C:/Users/you/notify.py"`, a script of yours that takes the question as its argument |

Without a command it only keeps the list.

Nothing here reaches your phone by itself: none of the three sends anything there. For that, the command must be a
script of yours that sends the line with a service of your own. None comes with this, and no phone was tried.

- No shell reads the question, so its words are not run as orders by us. A command of yours that hands them to a
  shell would.
- If your command runs a script inside the project, the agent can edit that script. Keep it elsewhere.
- A line you were told about is not told again while it stays in the list, also with an answer written after its
  question mark (a note in brackets may follow the mark). A line that has left the list and is put back is told again. Any other change to a line makes it a
  new one. One case is taken for an answer although it may be a new question: you replace a line with one that keeps
  all of of a question, adds words after it and does not end in a question mark.
- Only the lines under `## Open` or `## Open questions` are read. Another heading with "open" in it, or "Open"
  written without the `##`, is named once at the end of an answer, and nothing under it is sent. A list under any
  other name, such as `## Waiting`, is not noticed.
- At most five lines at the end of one answer, five seconds for each.
- The three commands above are built from each system's own tools and have not been tried as written.

## The shape of an answer

Off unless you write your own rules in `.rulestop/packs.json`, under `door`, and switch the pack on with
`--mode stop` (on `warn` you only see a note):

```json
"shape": {"starts_with": "NEEDS YOU:", "no_table": true, "never": ["\u2014"], "max_words": 200,
          "question_first": true, "open_work": true}
```

Write only the rules you want. An answer that breaks one is sent back once with the rule named, never twice.
`question_first`: a question to you stands in the first three lines, or in the "## Open" list. `open_work`: an
answer that says it waits or will go on, while nothing runs, is sent back.

It cannot see: words inside quotes and code (they never count), a question put without a question mark, and what
still runs in a tool that does not say (`open_work` then stays quiet; Claude Code says). Tried with hand-fed input
only, not in a real session, in any tool.

## No window on your screen

Off unless you write `"no_window": true` for `door` in `.rulestop/packs.json`. A command that would open a browser
you can see is then noted, or refused with `--mode stop`: `open` of a page, an address or a browser, `xdg-open`,
`start chrome`, a browser started without `--headless`, `--headed`, and `headless: false` in a script the command
runs. What you want opened for you goes in `"may_open"`, such as `["*.html"]`.

It cannot see: a window opened by a connected tool, by `npm run` or another program's own settings, by
`playwright codegen`, `open` or `--ui`, by a program's name it does not know, or by a script it cannot read. It
looks at browsers, not at other programs' windows.

## A file meant for one writer

In `.rulestop/packs.json`, for `door`:

```json
"writers": ["REVIEW.md: checker", "verdicts/*: checker, lead"]
```

A change to that file by the file tools is stopped for a role not named on its line (noted, or refused with `--mode
stop`). A shell command is asked about when the file's name stands in it and the command is not wholly a plain read,
and refused where no question can be shown. A command that plainly writes it, such as `rm REVIEW.md`, is refused when
the pack is set to stop. On `warn`, the setting it starts on, every one of these goes through with a note.
The role is the kind a helper was started as. Your own session is named by you: start it with `claude --agent lead`,
or with `RULESTOP_ROLE=lead claude`. A session with no name is treated as not named on any line.

**Not seen. A command like these can change the file, and nothing is said:**

- a name handed on by another command: `rm "$(ls REVIEW.md)"`, `ls REVIEW.md && mv $_ old.md`
- a variable: `x=REVIEW.md y=$x; rm $y`, `rm "$OLDPWD/REVIEW.md"`
- a list: `a=(REVIEW.md); rm "${a[0]}"`
- a pattern another command fills in: `rm $(ls verdicts/*)`
- a script that holds the name inside it, or a command that names no file: `git reset --hard`, `git stash`, `git checkout`
  of a branch, `git clean`
- a connected tool, and a command that cannot be read

Each line is one file or pattern, a colon, and the names. A line with a doubled colon, words after a name (`checker
only`), braces before the colon or two names with no comma is named to you at the end of the next answer. Where its
file is clear, a change to it by the file tools is then stopped for every role when the pack is set to stop. `- REVIEW.md: checker`,
`REVIEW.md = checker`, `REVIEW.md - checker` and `REVIEW.md checker only` are named too, and do nothing until you
write them again. In a command, braces such as `{REVIEW,x}.md` are written out before the names are compared. A brace
range too long to write out (`{1..1000}`) is asked about only where the text round it could spell a listed name.

`cat`, `head`, `tail`, `grep`, `ls`, `wc`, `sha256sum`, `git diff`, `git log` and `git add` of the file pass. Some
commands that only read are asked about too: `stat`, `du`, `md5sum`, `test`, `git blame`, `rg`, `cp` from the file,
`git restore --staged`, `tar`, and a `git commit` that takes the file's name as a path.

## A note when work stands still

Switch on the [Night watch pack](../night-watch/README.md) to have this watch prove itself and to be told when it has died.

`python3 "$R/scripts/watch.py" --project <your project folder>` is run by you, in a terminal of your own, or with
`--once` by your own scheduler. It reads when the session last did anything and whether a ticket
(`tickets/NN-name.md`) is open that does not wait for you. After `"idle_minutes"` (30) it runs your door command
with one sentence. Once that has ended with 0, it does not run again until the session has done something. A command
that failed is tried again after 1, 5, 15 and then every 15 minutes. It starts, stops and sends nothing.

It cannot see: a session that thinks or answers for long without an action, a tool that keeps no record (the record
is written after each action), or whether anything useful is being done. A finished session looks the same as a
stuck one. With several sessions in one folder, one that works hides another that stands. Not tried with a
scheduler or on Windows.

## What it does when it is not sure
A notice is counted as sent only when your command ends 0. One that fails is tried again at later answers, five times
in all for each command line.
