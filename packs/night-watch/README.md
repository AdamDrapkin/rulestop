# Night watch

A watch can see a fault and reach nobody with its message, be tried only with made-up lines in
the one form its maker expected, and die with nothing watching it. So this one follows a planted fault to the end on a
copy of your real record, and says when it has died.

Switch on, from your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

```sh
python3 "$R/scripts/setup.py" --pack night-watch
```

It tells you through the [Door keeper's](../door/README.md) command, so that pack is on too, with your `"command"` in
`.rulestop/packs.json` and your yes to it (`setup.py --approve-command`, in your own terminal). `"idle_minutes"` (30)
goes under `"door"`, beside `"command"`. Then start the watch yourself, in a terminal of your own:

```sh
python3 "$R/scripts/watch.py" --project <your project folder>
```

With `--once` it looks one time and ends, for your own scheduler. It starts nothing by itself.

## What it watches

A session that did nothing for the idle minutes while a ticket (`tickets/NN-name.md`) is open that does not wait for
you. A ticket waits for you only when its `Waiting for` line begins with the word `person` (or `the person`). Any
other words there are told. A ticket behind another is quiet only while the other one exists, is not finished or cancelled, and is itself told or waits for you; tickets that only block each other are told. Where two tickets carry one number and one of them is finished or cancelled, that number holds nothing. A project's other git worktrees are read too, for tickets whose file name the project's own
folder does not have. Your command runs with one sentence. Once it has ended with 0, it does not run again until the session has done
something.

A command that fails or does not end in time has told nobody. The watch tries it again at a later look: after 1 minute,
then 5, then 15, then every 15 minutes while the same stillness lasts. So a command that sends and then ends with an
error sends you the sentence again each time. The same can happen once if the watch is stopped while the command runs.

An `"idle_minutes"` that is not a whole number above 0 (`"10"` in quotes, `10.0`) is not used: 30 is, and `--prove`
and the running watch's own proof say so.

A time in the record that is more than 5 minutes ahead of the clock is left out, and the watch goes on from the last
true one. `--prove` and the daily proof say how many such lines there are.

A helper agent that started and then said nothing is **not** watched. The record holds when a helper started and
when it ended, and no word of it in between, so a busy helper and a stuck one cannot be told apart.

## Prove it

```sh
python3 "$R/scripts/watch.py" --project <your project folder> --prove
```

It copies your record to a temporary folder, moves the clock past your idle minutes and runs the same look the watch
runs. It checks that the look stays quiet before the limit and finds the stillness after it, and it really runs your
approved command, with one sentence that begins `Test from the watch:`. Where no ticket is standing, it plants one in
the temporary folder. It prints what held and what did not, and ends with 1 when anything did not: a line of the
record that cannot be read, no line with a time that is not ahead of the clock, no command, no yes, a command that is
not there, ends with an error or does not end within 20 seconds. Your record and the memory of what was told are not changed.

A command that ends with 0 is not proof that the sentence reached you. Look that it did.

## It keeps proving

The running watch does the same when it starts and once a day, with one difference: it does **not** run your command
for it. It proves the look, and that the command has your yes and its program is there. Only `--prove`, run by you,
sends the test sentence. A proof that fails is printed and told through your command. Once that message has gone out it
is not sent again for the same failure. One that did not go out is sent again at the next proof.

## Who watches the watch

The watch writes down when it last looked. `doctor.py` says when that was, and says `not running` when the watch was
started, was not stopped with Ctrl+C and has not looked for five minutes. A look that ended in an error does not count. In Claude Code a new session says the
same, only then (tried by calling its start program, not in a real session). A last look that carries a time more than 5 minutes ahead of the clock counts as
not running too. A note of the last look that is empty, cut or otherwise makes no sense is said to be unreadable.
A watch that was never started is not mentioned. To end the warning, start the watch and stop it with Ctrl+C.

## What it does not do

- It wakes nobody by itself. It sends only through your command.
- It stops while the computer sleeps, and it does not start again after a restart.
- After a sleep it may be named as not running until its next look.
- It sees actions only: long thinking looks like standing still, and with several sessions in one folder one that
  works hides another that stands.
- Its own death is noticed only when you run the doctor or start a session.
- A `Waiting for` line that begins with `person` is always taken as waiting for you, whatever follows:
  "person: none needed" and "person detection job in CI" are quiet too.
- A `Blocked by` line that begins with `none` or `nothing` names no blocker. Else a number counts only when it stands
  alone (`2`, `3, 2`, `2 and 3 (why)`), as `#2` or as `ticket 2`: "2 days of CI", "issue 2" and a file name are not
  read. A `#2` that means something else, a pull request say, still counts when a ticket 2 is beside it. A list under
  an empty `Blocked by:` line is read; one under a `## Blocked by` heading is not.
- Only files named like `01-name.md` in the ticket folder itself, or in `.scratch/*/issues`, are read: a ticket in a
  folder below, or named `T-01.md`, is not looked at, and nothing says so.
- A status that begins with `resolved`, `done`, `closed`, `finished` or `completed` is taken as finished, whatever
  follows: `done except tests` is not told.
- `--once` and the doctor say nothing about an `"idle_minutes"` that cannot be used; `--prove` and the running
  watch's own proof do.
- A ticket whose status is `cancelled` or `blocked` is told like any open one.
- A worktree's copy of a ticket the project's folder also has is not read: one claimed again in a worktree only, after
  it was resolved in the main folder, is not seen. A ticket file left in an old worktree under a name the main folder
  no longer has is counted and can bring a needless message.

Tried on Linux with made-up records and stand-in commands. Not tried on macOS or Windows, with a scheduler, through a
real sleep or restart, or with a command that reaches a phone.
