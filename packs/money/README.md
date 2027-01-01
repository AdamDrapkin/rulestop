# Money pack

<img src="../../docs/gifs/money.gif" width="480" alt="The agent is asked to get a helper for client emails. Starting the helper is refused: money/no-budget, no budget line covers it; ask for one or the person adds it.">

<sub>Real output, replayed. The business is made up. The request and the action are written for the picture. Waits are cut.</sub>

An agent spends without knowing what it has spent, and a job that was meant to be small runs on. This pack reads what
was really used from Claude Code's or Codex's own records, and has each job get a limit that somebody other than the agent approved.

## An example
From a try in a made-up print shop. Job J-2 had a limit of 90,000 tokens, and Claude went to start a helper agent:

> Action stopped: money/past-limit: job J-2 has used 90,991 tokens of 90,000 tokens. What to do: Stop here, or the
> person approves a new job line or changes this one.

At the end of that answer:

> Before you end: [money/past-limit] job J-2 has used 117,639 tokens of 90,000 tokens. Fix: Stop this job: write what
> is done and what is not, then close it with `python3 "$R/scripts/budget.py" close J-2`. More needs a new line the
> person approves.

And the table afterwards:

```
job | what for | used | limit | share | until | approved by | state
J-2 | price cards for the three products, one helper each | 145,220 tokens | 90,000 tokens | 161% | 2026-12-23 | you | closed
```

## Switch on
From your project folder ([`$R` is set as shown here](../../docs/turn-off.md#run-a-command-yourself)):

`python3 "$R/scripts/setup.py" --pack money --mode stop`

Without `--mode stop` it starts on `warn`: you see notes, nothing is stopped. Switch off, yourself:
`python3 "$R/scripts/setup.py" --pack-off money`.

## A job
1. Ask: `python3 "$R/scripts/budget.py" ask --for "the new menu page" --tokens 500000 --until 2030-01-31`. The agent may
   run this; `/rulestop:budget` tells it how.
2. Approve, in your own terminal: `python3 "$R/scripts/budget.py" approve J-1`. The agent is refused this.
3. Work. At four fifths you see a note, and when the answer ends the agent is told to finish the part in hand. At the limit, or past the date, helper agents and paid
   actions are refused.
4. Close: `python3 "$R/scripts/budget.py" close J-1`. The table keeps used against limit.

`budget.py` alone shows every job. `budget.py used` shows tokens by session, helper agent, job, model and day; each message
is counted once, and no model is asked. Dollars appear only when you put prices in `.rulestop/prices.json`
(`budget.py prices` makes the form, empty, with the page to look them up). On a subscription plan they are a yardstick,
not a bill.

**Helper agents, each under its job.** What a Claude Code helper used is put under the job its order names: a line of the
book ("J-2"), or a ticket ("ticket 12", "tickets/12-cards.md") and then the line named at that ticket's top. An order that
names none, or two, is shown as "no job" and is not shared out. A helper that names another approved line counts under that
line only; one with no job still counts toward every open limit, so leaving the name out frees nothing. A named line takes a
helper's use only while that line is approved, in its date, not closed, covers helpers and has room for it. What it has no
room for, the whole of the answer that passes its limit included, counts toward every open limit; so does the use of a
line in dollars whose price is not known.

Each use is judged by what its line was when it was used: closing a job, its date passing, or a later change to its
limit, date or `covers` moves no earlier use to another line or off one. A change you make by hand counts from when
Rulestop next looks at the book.

A line written by hand in `.rulestop/budget.json` with `"max_uses"` or `"amount"`, and `"covers"`, also works, as before.
A use of a `"max_uses"` line that was let through counts against other sessions at once, for up to 15 minutes while the
record does not have it yet, so two sessions cannot both take the last one; nor can two helpers started together in one
session (Claude Code). A call refused before it ran (by Rulestop, another hook, a permission rule, auto mode or you, or a helper kind that
is not there) is no use of a line.

`"max_uses"` is a whole number and `"amount"` a number, written without quotes. A line with no figure that can be read is
no limit: the helper or paid action it covers is named, or refused on stop, and it is named too where another line lets
the action go. A `budget.json` that is not a list of lines is not read at all, and nothing is written over it. The costs
of several paid runs in one result are added.

## What was decided before, and a second round of fixes
`ask ... --kind page` files a job with others like it. `budget.py history J-7` shows the last ten decisions of J-7's
kind (approved or refused, by whom, why, and what was used); `--all` shows every one, `--kind page` names the kind
without a job, and without either it shows every kind. A job asked without a kind is of the kind "job". A refusal is kept
when the money keeper answers `REFUSE J-7` and a reason, or you run `budget.py refuse J-7 --why "..."` yourself. It is
all the same `.rulestop/budget.json`; a line deleted by hand is gone from the history too.

A checked job often needs fixes. `ask ... --tokens 500000 --fixes 150000` asks for both at once: one approval covers the
limit and a second round of 150,000 more. The round is opened with `budget.py fixes J-7`, once, while the job is open;
until then the limit is 500,000. A third round needs a new line. The money keeper's maximum counts both together.

## A reason for each paid call
Some tools cost money every time they are called. Name them; the list is empty at the start.

```json
"money": {"on": true, "mode": "stop", "money_tools": ["mcp__search__look_up", "mcp__maps__*"]}
```

A call to one needs a `reason`, `why`, `objective` or `purpose` of ten characters or more in the call, or, where the
tool takes none, a line logged in the last ten minutes with the command the refusal names:

> Action stopped: money/no-reason: mcp__search__look_up costs money for each call, and no reason is given.

It misses: a paid tool you did not name, a paid call made by a command or a script, and whether the reason is a good
one. One logged line covers that tool for ten minutes, however often it is called.

## A check of your own before a paid command
`./check-price.sh; claude -p "..."` pays whatever your check says, and so does `./check-price.sh | tail && claude -p "..."`.
Such a line is named, or refused on stop. `./check-price.sh && claude -p "..."` passes, and so does a line that looks at the
answer. A check is your test command, or a program whose file (or `make`/`npm run` target) is named check, verify, guard or
gate.

It misses: a check by another name, one fed to a shell with `<<`, and a line with `case` or a function in it.
`check || claude -p` passes, because it uses the answer.

## How a figure is paid
Off at the start. With `"say_how_paid": true` for the money pack in `.rulestop/packs.json`, every money figure in an answer
has to say whether it is the plan's allowance or real dollars. On stop, an answer without it is sent back once:

> Before you end: [money/how-paid] the answer gives $4.20 and does not say how that is paid.

The words may stand in the figure's own sentence, in the next one ("That is real dollars"), at the head of its table, above
its list, or once for all figures. Where you do not know, "It is not known whether that is the plan's allowance or real dollars" counts. Figures in code and in quotes are left alone.

It cannot tell your agents' costs from other money: "the invoice total is $480" is sent back too (6 of 6 made-up ones were),
so leave it off where answers are about your own prices. It does not judge whether what is said is true, it reads English
only, and it misses a figure in words ("ten dollars") and one in pounds without the sign.

## The money keeper
`setup.py --role money-keeper` copies an agent that asks four things of a job: is it asked for anywhere, is it done
twice, is there a cheaper way, when does it stop. To let it approve, set `"keeper_up_to_tokens"` (or
`"keeper_up_to_dollars"`) for the money pack in `.rulestop/packs.json`. It starts at 0: only you approve.

## It names
A helper agent or a paid action with no approved line, near or past its limit, or past its date; a paid command that runs
whatever your own check before it says. At the end of an answer: a job waiting, near or past its limit, and, when switched
on, a money figure that does not say how it is paid.

## When a record is missing or changed
Not known is not counted as zero. With no `budget.json`, an unreadable one, or no session record at all, the helper or
paid action is refused in stop mode, and only named in warn mode. A record that is still there but was cut down or
edited is not noticed: it counts what it holds.

## Whose use can be counted
| Tool | Can its tokens be counted? | A helper agent's use under its job |
|---|---|---|
| Claude Code | Yes, from its session files on this computer. | Yes, when the helper's first order names a budget line or a ticket. |
| Codex | Yes, from its session files on this computer. | Counted, always as "no job": its helper's order is not read. |
| Copilot CLI | No. Its record is read only for how full the window is. | No |
| Grok Build | No. Its hooks are told no token counts, by its own hook page. | No |
| Cursor's old command line | No. Nothing here reads a count. | No |
| Antigravity | No. Nothing here reads a count. | No |
| OpenClaw | No. Nothing here reads a count. | No |
| Hermes Agent | No. Nothing here reads a count. | No |
| OpenCode | No. Nothing here reads a count. | No |

"No" means that Rulestop does not count it; whether the tool keeps a count somewhere else was not looked into. In those tools
a hand-written line with `"max_uses"` still counts helper starts and paid calls, from Rulestop's own record. A job with a
limit in tokens is "not known" there, and on stop its helpers and paid actions are refused. If the same folder also has
Claude Code or Codex records, the job counts those alone, so the other tool's use is missing.
When such a tool's checks have run here since the job was approved, a paid action under it in Claude Code, and `budget.py`,
say that some use is not counted; inside that other tool nothing says so.

## It cannot see
- Every cost, where one result holds both names: with a `total_cost_usd` in it, its `cost_usd` figures are taken for the
  same cost said again and are not added, another program's included.
- A change made by hand to a job line that Rulestop had not yet looked at since its yes, on a book from before this
  version: earlier uses are judged by the line as it is.
- What several runs cost when one of them continues another and reports the total of both: they are added, so it counts
  too much. The same output printed twice counts twice.
- Two paid commands started together under an `"amount"` line: a cost is known only when the command has ended.
- A broken line that covers nothing you do is not named until something it covers is done.
- Of hand lines: one use counts against every line that covers it, so two lines of 1 use allow one, not two; `"since"` is
  not applied to this session's own record.
- Claude Code use of a session started in a sub-folder of the project.
- A figure written `C$20`, `CHF 30`, `500 JPY`, `CAD 20` or `$.05`, when asked how it is paid.
- Your account, your bill or what is left of your plan. Only the records Claude Code and Codex keep on this computer for this
  project: not other projects or computers, not claude.ai, not calls your own code makes, not records already deleted.
  Their forms are their makers' own and may change. For the other tools, see [the table](#whose-use-can-be-counted).
- It looks before a helper or paid action and at the end of an answer, not in between, and it stops no work that costs
  nothing. What a helper pays for is counted and its next paid action is refused past the limit when the pack is set to stop (on `warn` it is named), but the tokens a helper
  spends on its own unpaid work are not stopped, so one helper can still run far past the limit, and so can a long
  answer: in a try, a job with a limit of 150,000 tokens had used 336,425 when it was closed. The count of a helper's
  paid uses is read from Claude Code's helper records and was tried with made-up records only.
- A helper started by a tool whose name Rulestop does not know, or by a script. It knows each tool's own helper tools, a
  message that wakes a finished helper, and another agent's command line (`claude -p`, `codex exec`).
- Which job your own session's work belongs to. A job counts all of it since its approval, so two open jobs count the same
  work; only a helper whose order names another approved line is left out. A job is read from the helper's first order: a
  later message that gives it other work does not move it, and "leave J-2 alone" reads as J-2. A Codex helper's order is
  not read, so it is "no job". Cache reads are counted, and are most of the number.
- Who is at the keyboard. The approve command is refused inside Claude Code; a script written to run it, or to write
  the file, can get round that.
- In Claude Code, what the agent tells the money keeper. The agent writes the request to it, and its approval has not been seen to work in a
  real session: in two tries it gave no approving line.
- Paid calls it does not know: the lists are `paid_tools` and `paid_commands` in `.rulestop/packs.json`.
