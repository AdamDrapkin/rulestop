# Slips pack

<img src="../../docs/gifs/slips.gif" width="480" alt="A mistake is written in tickets/slips.md: the old price was on an invoice. Closing it with no test is refused: slips/closed-bare. With a test file named in the line, the edit is not stopped.">

<sub>Real output, replayed. The business is made up. The log line, the edits and the captions are written for the picture. The pack looks that the test file is there; it does not run it. The second edit also prints a note about open slips, left out here. Waits are cut.</sub>

Here a mistake is written once in `tickets/slips.md` and stays open until
something would catch it.
An open line keeps its date and its words. It can be added to, moved and closed. The agent can no longer reword it,
correct its date or fix a typo in it; you can, in your own editor. A closed mistake that happens again is set back to open.

    - 2026-01-05 | the wrong branch was pushed | test: tests/test_push.py | closed
    - 2026-01-09 | a price was made up | no check yet | open

## Switch on
From your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

`python3 "$R/scripts/setup.py" --pack slips --mode stop`

Without `--mode stop` it warns. Switch off, yourself: `python3 "$R/scripts/setup.py" --pack-off slips`.
`/rulestop:slips` tells the agent how a slip is logged and closed. Another folder: `"folder"` in `.rulestop/packs.json`.

## A correction is not lost (by phrases)
On with the pack; `"correction": false` for `slips` in `.rulestop/packs.json` turns it off (a project switched on before
this was written has `false` there: change it to `true`). When your message says something
was done wrong ("I told you", "that is wrong", "not what I asked", "you forgot" and the like), the agent is given one
line: write it in `tickets/slips.md`. If its answer then ends with neither that log nor a rule (`RULES.md`,
`CLAUDE.md`, `AGENTS.md`, your own checks) changed, it is noted, or with `--mode stop` sent back once. Words in
quotes, code, pasted text and file names do not count. Your own words, in your own language, go in
`"correction_words"`; they replace ours. "Again" alone is not in the list: "run it again" is no correction.
The line comes in Claude Code. Other tools do not give the pack your message: there no line comes and nothing is sent
back for a correction.

## Your agent asks itself after each message
Off unless you say yes. It costs a little of your plan each time. At setup you are asked, or run it yourself:

`python3 "$R/scripts/setup.py" --every-message`

After each message you type, also one typed while the agent works, it is given one short line: was this a
correction? No list of phrases decides, so it works in your words and your language. On yes it writes the mistake in
`tickets/slips.md` and ends its answer with a line such as `correction 3: yes`. On no it ends with
`correction 3: no` and writes nothing in the log. You see that line. Each yes needs a new line of its own in the slip
log, with words that say what went wrong; a line edited or a rule changed is not enough. One message that holds
several corrections may be written in one line. An answer without the line, or a yes without its new line, is sent
back once with `--mode stop`, and noted when the pack warns. A message is never sent back for twice. While it is on,
the phrase list below is not used.

To switch it off, set `"every_message": false` in `.rulestop/packs.json`, yourself. The record stays on your disk
until you delete `.rulestop/state/slips-messages.jsonl` (and `slips-messages.jsonl.old`, if it is there).

The record is `.rulestop/state/slips-messages.jsonl`, on your computer and ignored by git. It keeps
no words of your messages: the time, the number, the length of the message, a short mark of the session and yes, no or unanswered. A
message is named by its number and time. The record is not read back by any check.

The line comes in Claude Code. Other tools do not give the pack your message, so no line comes there.

## The same kind of mistake again
A line may name its kind: `kind: price`, or several: `kind: price, layout`. A kind must be spelled the same each
time: `price` and `prices` are two kinds. A kind is not taken off an open line, nor changed there. The first of a kind
closes as any slip does. A later one, open or closed, cannot be closed with `no check:`; it needs `test:`, and you are told the date of the first. The slip log itself and
text files (`.md`, `.txt` and the like) are no test.

    - 2026-01-05 | the old price was on an invoice | kind: price | no check: only the owner knows | closed
    - 2026-02-02 | a price was made up | kind: price | test: tests/test_price.py | closed

## The list of slips
Each correction that is heard is also written down with its day, your words and the command that ran before it. At
every start you are shown them as a plain list, newest first: you see for yourself what repeats. It shows the newest
10 and keeps the last 30, in `.rulestop/state/slips-corrections.json`. `drop reminder <number>` takes one off. It asks
nothing and refuses nothing. To have something refused from now on, say it as a rule: tell your agent
`/rulestop:add-check` and what to refuse. It reads this session's record on your computer for the command, and sends
nothing. With `every_message` on, nothing is added to this list.

## It cannot see
- With `every_message`: whether the agent answered truthfully. It can say no to a correction.
- A slash command (such as `/clear`), and a notice Claude Code writes itself (such as a finished background command), are
  not asked about. A message that a script, a schedule or another program sends as your words is asked about.
- A send-back that other checks have used up in the same turn: the message is marked as sent back though nobody saw
  it, and recorded as unanswered.
- More than 10 messages waiting for an answer: the oldest are dropped with no "unanswered" in the record.
- Who switched it on: the agent can run `setup.py --every-message` itself; only the instruction to ask you first
  stands in the way. While it is on, a record or log replaced by a named pipe can make the hook wait.
- A closed line of a kind taken out of the log, or a later line written with an earlier date than the first.
- An open line's `kind:` you want to correct: that edit is refused too when the pack is set to stop (on `warn` it goes through with a note), so correct it yourself.
- An answer you interrupt is not looked at; its message is asked for again with the next one.
- A repeated mistake written down under another word is not seen as a repeat, and an empty file counts as the test.
- A kind the agent leaves out, spells differently or takes off a line by a shell command.
- A correction said in other words, or in a language your list does not have; a message over 3,000 characters.
- Whether what was written is about the correction. With the phrase list, any change to the log or a rule file will
  do.
- Whether the test fails on the old mistake, or is a test at all beyond the rule on text files: an old, unrelated
  test file passes. It looks that the file is there and does not run it.
- Whether a mistake was logged at all.
- Looking back over past corrections: in a script without the letters a to z, only the same message said again is
  put together; the same thing in other words is not.
- Whether words added after an open line's own words change what it means.
- A closed slip whose mistake happens again, unless a correction of yours is heard or the agent reads the log and reopens it.
- Whether two lines are the same mistake. A repeat added as a new line passes.
- A closed line that is rewritten or removed: the pack holds open lines.
- A change to the log made by the shell or a connected tool, until the end of the answer; a line taken out that way is
  not seen.
- A line in another shape, without a date first, is not counted.
